"""U15 · Select an actual edge or its parent collection in Edge Blend and Chamfer."""

from math import pi

import Part
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QMenu

from core.frames import ABS
from core.model import Document
from tests.mate_options.test_values import Panel
from tests.selection_rules.test_sweep_regions import args, reopen
from tests.selection_rules.test_topology import face
from tests.tool_icons.test_selection_art import contrast
from tests.tool_icons.test_tools import pixels, tone_mask
from ui.commands.modeling.edge_art import ART, artwork


class EdgeIntent(Panel):
    def setUp(self):
        doc = Document()
        self.addCleanup(doc.close)
        self.stock = doc.create("block", "Stock", length=30, width=20, height=10)
        self.body = doc.create("hole", "Bore", target=self.stock, x=15, y=10, diameter=6)
        self.show(doc)
        self.w.resize(1500, 940)
        self.v = self.w.view
        self.v.orient(ABS)
        self.app.processEvents()
        self.before = doc.state(), doc.depth

    def start(self, kind="chamfer", rule="Connected"):
        p = self.panel(kind, self.body)
        self.click(p.edge_step.select)
        self.w.intent.rule.setCurrentIndex(self.w.intent.rule.findData(rule))
        p.set_value("radius" if kind == "fillet" else "distance", 1)
        self.v.fit()
        self.app.processEvents()
        return p

    def edge(self, at):
        for i, e in enumerate(self.d.active.shapes[self.body].Edges, 1):
            if e.distToShape(Part.Vertex(*at))[0] < 1e-7:
                return f"Edge{i}"
        self.fail(at)

    def press(self, at, button=Qt.LeftButton, mod=Qt.NoModifier, *, uid=None):
        pos = self.v.project(at).toPoint()
        QTest.mousePress(self.v, button, mod, pos)
        QTest.mouseRelease(self.v, button, mod, pos)
        self.app.processEvents()
        menu = getattr(self.w, "popup", None)
        if button == Qt.LeftButton and menu and menu.isVisible():
            uid = uid or self.body + ":" + self.edge(at)
            action = next(a for a, _ in menu.candidates if a.data() == uid)
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
            self.app.processEvents()
        return menu

    def volume(self, p):
        self.assertTrue(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid].Volume

    def member_action(self, at, key, index=1):
        menu = self.press(at, Qt.RightButton)
        title = f"{self.edge(at)} ({index})"
        sub = next((s for s in menu.findChildren(QMenu, "edge_member") if title in s.title()), None)
        self.assertTrue(sub, [a.text() for a in menu.actions()])
        self.assertIsNone(menu.findChild(QMenu, self.w.editor.kind + "_rules"))
        self.assertFalse(sub.icon().isNull())
        action = next(a for a in sub.actions() if a.objectName() == key)
        self.assertFalse(action.icon().isNull())
        return menu, sub, action

    def activate(self, menu, sub, action):
        for _ in menu.actions():
            if menu.activeAction() is sub.menuAction():
                break
            QTest.keyClick(menu, Qt.Key_Down)
        self.assertIs(menu.activeAction(), sub.menuAction())
        QTest.keyClick(menu, Qt.Key_Right)
        self.app.processEvents()
        self.assertTrue(sub.isVisible())
        QTest.mouseClick(sub, Qt.LeftButton, pos=sub.actionGeometry(action).center())
        self.app.processEvents()

    def test_shift_removes_only_the_clicked_connected_member(self):
        p = self.start()
        self.press((15, 0, 10))
        self.assertEqual(len(p.collector.result), 12, self.w.prompt.text())
        self.assertEqual(p.edge_step.count.text(), "(12)")
        edges = set(p.collector.result)
        self.press((30, 10, 10), mod=Qt.ShiftModifier)
        self.assertEqual(set(p.collector.result), edges - {self.edge((30, 10, 10))},
                         self.w.prompt.text())
        self.assertEqual(self.w.intent.rule.currentData(), "Single")
        self.assertEqual(len(p.proposed["edges"]), 11)
        self.assertNotIn("edge_rule", p.proposed)
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_input_rim_stays_pickable_and_result_restores_live_dimension(self):
        for kind, field in (("chamfer", "distance"), ("fillet", "radius")):
            with self.subTest(kind=kind):
                p = self.start(kind, "Single")
                self.press((15, 13, 10))
                original = self.volume(p)
                self.assertNotIn(field, p.dimensions.segments)
                self.click(self.w.intent.result)
                box, edit, _ = p.dimensions.boxes[field]
                self.assertTrue(box.isVisible())
                edit.selectAll()
                QTest.keyClicks(edit, "0.75")
                self.app.processEvents()
                self.assertEqual(p.value(field), "0.75")
                self.assertGreater(self.volume(p), original)
                self.click(self.w.intent.result)
                self.assertFalse(box.isVisible())
                self.assertIn(self.body, self.w.scene_ids)
                self.click(p.cancel)
                self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_selection_first_keeps_both_picked_seeds_for_edge_blend(self):
        self.w.set_filter("edge")
        self.v.fit()
        self.press((15, 0, 10))
        self.press((15, 20, 10), mod=Qt.ControlModifier)
        self.assertEqual(len(self.w.gestures.picks.current()), 2)
        self.w.command("fillet")
        self.app.processEvents()
        p = self.w.editor
        self.assertEqual(len(p.collector.chosen), 2, self.w.prompt.text())
        self.assertEqual(self.w.intent.rule.currentData(), "Tangent")
        p.set_value("radius", 1)
        self.assertAlmostEqual(self.volume(p), 6000-90*pi - 60*(1-pi/4), 5)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_shared_edge_requires_a_collection_choice(self):
        p = self.start()
        self.press((15, 0, 10))
        self.press((15, 20, 10))
        before = self.volume(p)
        self.assertEqual(tuple(map(len, p.collector.memberships)), (12, 12))
        self.press((30, 10, 10), mod=Qt.ShiftModifier)
        self.assertIn("collection", self.w.prompt.text())
        self.assertEqual(tuple(map(len, p.collector.memberships)), (12, 12))
        self.activate(*self.member_action((30, 10, 10), "remove_intent", index=1))
        self.assertEqual(p.collector.chosen, (self.edge((15, 20, 10)),))
        self.assertAlmostEqual(self.volume(p), before, 5)
        self.activate(*self.member_action((30, 10, 10), "remove_intent"))
        self.assertFalse(p.change or p.ok.isEnabled() or p.apply.isEnabled())
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_legacy_single_seed_is_not_an_explicit_exclusion(self):
        d = self.d
        rounded = d.create("fillet", "Rounded", target=self.body, edges=[[0, 0, 5]], radius=3)
        uid = d.create("chamfer", "Legacy", target=rounded, edges=[[15, 0, 10]], distance=1)
        self.w.sync()
        p = self.panel("edit", uid)
        self.assertAlmostEqual(self.volume(p), d.active.shapes[uid].Volume, 6)
        self.assertNotIn("edge_intents", p.proposed)
        self.click(p.cancel)
        before = d.state(), d.depth
        for rules in ([], ["Wrong"], ["Single", "Connected"], "Single"):
            with self.assertRaisesRegex(ValueError, "selection rule"):
                d.revise(uid, edge_intents=rules)
            self.assertEqual((d.state(), d.depth), before)

    def test_right_click_uses_the_pointed_member_for_a_new_seed(self):
        p = self.start("fillet")
        self.press((15, 0, 10))
        self.assertEqual(len(p.collector.result), 12, self.w.prompt.text())
        choice = self.member_action((30, 10, 10), "replace_Single")
        choice[2].hover()
        self.assertEqual(self.v.selection_marks,
                         ((self.body, "candidate", (), (int(self.edge((30, 10, 10))[4:]),)),))
        self.assertEqual(len(p.collector.result), 12)
        self.activate(*choice)
        self.assertEqual(p.collector.chosen, (self.edge((30, 10, 10)),))
        self.assertEqual(self.w.intent.rule.currentData(), "Single")
        self.assertAlmostEqual(self.volume(p), 6000 - 90*pi - 20*(1-pi/4), 5)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_edit_before_a_later_consuming_feature_restores_the_input(self):
        d = self.d
        first = d.create("chamfer", "First", target=self.body, edges=[[15, 0, 10]], distance=1)
        last = d.create("fillet", "Last", target=first, edges=[[15, 20, 0]], radius=1)
        d.revise(self.stock, height=12)
        self.w.sync()
        before = d.state(), d.depth
        p = self.panel("edit", first)
        self.click(p.edge_step.select)
        self.v.fit()
        self.assertIn(self.body, self.w.scene_ids)
        self.assertNotIn(last, self.w.scene_ids)
        self.assertEqual(p.collector.chosen, (self.edge((15, 0, 12)),))
        self.press((15, 20, 12))
        self.assertEqual(len(p.collector.result), 2, self.w.prompt.text())
        self.assertAlmostEqual(self.volume(p), 7200 - 108*pi - 30, 5)
        self.assertIn(self.body, self.w.scene_ids)
        self.click(p.cancel)
        self.assertIn(last, self.w.scene_ids)
        self.assertNotIn(self.body, self.w.scene_ids)
        self.assertEqual((d.state(), d.depth), before)

    def test_mixed_tangent_and_single_replay_after_corner_change(self):
        d = self.d
        bore = self.body
        self.body = d.create("fillet", "Rounded", target=bore, edges=[[0, 0, 5]], radius=3)
        self.w.sync()
        before = d.state(), d.depth
        p = self.start(rule="Tangent")
        self.press((15, 0, 10))
        self.assertEqual(len(p.collector.result), 3)
        self.press((15, 13, 10))
        self.assertEqual(len(p.collector.result), 4, self.w.prompt.text())
        self.activate(*self.member_action((15, 13, 10), "replace_Single", index=2))
        self.assertEqual(p.proposed["edge_intents"], ["Tangent", "Single"])
        self.assertNotIn("edge_rule", p.proposed)
        # Each R3 quarter arc loses integral (pi/2)*(3-s)*(1-s) ds, 0..1.
        # The bore loses integral 2*pi*(3+s)*(1-s) ds over the same inset.
        loss = 90*(1-pi/4)
        one = 6000 - 90*pi - loss - (44/2 + 4*pi)
        two = 6000 - 90*pi - 2*loss - (58/2 + 14*pi/3)
        self.assertAlmostEqual(self.volume(p), one, 5)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.depth, before[1]+1)
        self.assertEqual(len(args(d, uid)["edge_refs"]), 2)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        for project in (d, reopen(self, d)):
            self.assertEqual(args(project, uid)["edge_intents"], ["Tangent", "Single"])
            project.revise(self.body, edges=[[0, 0, 5], [30, 0, 5]])
            self.assertAlmostEqual(project.active.shapes[uid].Volume, two, 5)
            valid = project.state(), project.depth
            with self.assertRaisesRegex(ValueError, "supports"):
                project.revise(bore, x=16)
            self.assertEqual((project.state(), project.depth), valid)
        self.w.sync()
        p = self.panel("edit", uid)
        self.assertEqual([len(group) for group in p.collector.memberships], [5, 1])
        self.assertAlmostEqual(self.volume(p), two, 5)
        self.click(p.cancel)

    def test_excluded_member_cannot_silently_return_in_a_tangent_detail(self):
        d = self.d
        self.body = d.create("fillet", "Rounded", target=self.body, edges=[[0, 0, 5]], radius=3)
        self.w.sync()
        for kind in ("chamfer", "fillet"):
            self.w.cancel()
            with self.subTest(kind=kind):
                p = self.start(kind, rule="Tangent")
                self.press((15, 0, 10))
                original = self.volume(p)
                self.assertEqual(len(p.collector.result), 3)
                self.click(p.show_dims)
                self.press((0, 10, 10), mod=Qt.ShiftModifier)
                self.assertEqual(len(p.collector.result), 2)
                if p.change:
                    self.assertGreater(self.volume(p), original + .01)
                else:
                    self.assertFalse(p.ok.isEnabled())
                    self.assertIn("tangent", p.feedback.text().lower())
                self.activate(*self.member_action((15, 0, 10), "replace_Tangent"))
                self.assertAlmostEqual(self.volume(p), original, 6)
                self.click(p.cancel)

    def test_stale_menu_invalid_body_and_preview_preserve_the_original_edge(self):
        d = self.d
        spare = d.create("block", "Spare", length=8, width=8, height=10, x=38)
        self.w.sync()
        before = d.state(), d.depth
        p = self.start(rule="Single")
        self.press((15, 0, 10))
        first = self.volume(p)
        self.assertAlmostEqual(first, 6000-90*pi-15)
        selected = p.value("edges")
        other = next(f"{spare}:Edge{i}" for i, edge in enumerate(d.active.shapes[spare].Edges, 1)
                     if edge.distToShape(Part.Vertex(42, 0, 10))[0] < 1e-7)
        self.press((42, 0, 10), uid=other)
        self.assertEqual((p.value("target"), p.value("edges")), (self.body, selected))
        self.assertAlmostEqual(self.volume(p), first)
        menu, _, stale = self.member_action((15, 0, 10), "remove_intent")
        QTest.keyClick(menu, Qt.Key_Escape)
        self.app.processEvents()
        self.assertEqual(p.value("edges"), selected)
        self.click(self.w.intent.result)
        self.assertTrue(p.collector.show_result)
        self.assertFalse(self.v.selection_marks)
        self.assertNotIn(self.body, self.w.scene_ids)
        stale.trigger()
        self.assertEqual(p.value("edges"), selected)
        self.click(self.w.intent.result)
        self.assertIn(self.body, self.w.scene_ids)
        self.press((15, 20, 10))
        self.assertEqual(len(p.collector.chosen), 2)
        self.assertAlmostEqual(self.volume(p), first-15)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.start("fillet")
        stale.trigger()
        self.assertFalse(p.change or p.value("edges"))
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_chain_is_one_reversible_group_and_does_not_replace_the_bore(self):
        p = self.start(rule="Single")
        self.press((15, 13, 10))
        self.click(p.edge_step.more)
        dialog = p.edge_step.options_dialog
        dialog.rule.setCurrentIndex(dialog.rule.findData("Chain"))
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(self.w.filter.currentData(), "face")
        top = face(self.d.active.shapes[self.body], "Top")
        self.press((10, 10, 10), uid=self.body + ":" + top)
        self.assertEqual(self.w.filter.currentData(), "edge")
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        self.press((15, 0, 10))
        self.assertEqual(p.collector.first, self.edge((15, 0, 10)))
        self.press((15, 13, 10))
        self.assertTrue(p.collector.pending_chain)
        self.assertFalse(p.ok.isEnabled() or p.change)
        self.assertEqual(len(p.value("edges")), 1)
        self.press((15, 20, 10))
        expected = 6000-90*pi - (40-2/3) - 10*pi/3
        self.assertAlmostEqual(self.volume(p), expected, 5)
        first, segment = p.collector.memberships
        self.assertEqual(tuple(map(len, (first, segment))), (1, 3))
        self.click(self.w.intent.reverse)
        self.assertEqual(p.collector.memberships[0], first)
        self.assertEqual(set(segment) ^ set(p.collector.memberships[1]),
                         {self.edge((0, 10, 10)), self.edge((30, 10, 10))})
        self.assertAlmostEqual(self.volume(p), expected, 5)
        self.click(self.w.intent.back)
        self.assertEqual(p.collector.memberships, (first,))
        self.assertAlmostEqual(self.volume(p), 6000-90*pi - 10*pi/3, 5)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_shift_delay_can_remove_the_whole_intent(self):
        p = self.start()
        self.press((15, 0, 10))
        self.press((15, 13, 10))
        self.assertEqual(tuple(map(len, p.collector.memberships)), (12, 1))
        pos = self.v.project((30, 10, 10)).toPoint()
        self.w.selection.delay.delay = 25
        QTest.mouseMove(self.v, self.v.project((22, 10, 10)).toPoint())
        QTest.mouseMove(self.v, pos)
        for _ in range(30):
            QTest.qWait(10)
            if self.w.selection.delay.armed:
                break
        self.assertIsNotNone(self.w.selection.delay.armed)
        QTest.mouseClick(self.v, Qt.LeftButton, Qt.ShiftModifier, pos)
        self.app.processEvents()
        menu = self.w.popup
        choice = next(a for a, _ in menu.candidates if "All of Intent" in a.text())
        self.assertFalse(choice.icon().isNull())
        menu.hover_candidate(choice)
        self.assertEqual(sum(len(indices) for *_, indices in self.v.selection_marks), 12)
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(choice).center())
        self.app.processEvents()
        self.assertEqual(p.collector.result, (self.edge((15, 13, 10)),))
        self.assertAlmostEqual(self.volume(p), 6000-90*pi - 10*pi/3, 5)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_command_methods_have_distinct_live_art_and_retain_the_input(self):
        for kind, key in (("fillet", "blend_type"), ("chamfer", "chamfer_type")):
            p = self.start(kind, "Single")
            self.press((15, 0, 10))
            initial = p.value("edges")
            for language, theme in (("ja", "dark"), ("en", "light")):
                self.w.appearance.apply(language, theme)
                self.app.processEvents()
                self.assertFalse(p.pick_loop.icon().isNull())
                self.assertEqual(p.value("edges"), initial)
                self.assertEqual(self.w.intent.rule.count(), 10)
                box = p.fields[key]
                self.assertEqual(box.iconSize(), QSize(21, 21))
                for i in range(box.count()):
                    plate = artwork(box.itemData(i), theme == "dark")
                    self.assertEqual(box.itemIcon(i).cacheKey(), plate.cacheKey())
                box.showPopup()
                self.app.processEvents()
                view = box.view()
                index = box.model().index(1, 0)
                QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualRect(index).center())
                self.app.processEvents()
                self.assertEqual(p.value(key), box.itemData(1))
                self.assertTrue(p.fields["distance2" if kind == "chamfer" else "end_radius"].isVisible())
            self.click(p.cancel)
        for dark, color in ((False, "#f2f6fa"), (True, "#233542")):
            for size, scale in ((16, 1), (21, 1), (16, 1.5), (21, 2)):
                masks = set()
                for key in ART:
                    image = pixels(artwork(key, dark).pixmap(QSize(size, size), scale))
                    self.assertGreaterEqual(contrast(image, QColor(color).getRgb()[:3]), 8)
                    if dark:
                        image.invertPixels()
                    masks.add(tone_mask(image))
                self.assertEqual(len(masks), len(ART))
