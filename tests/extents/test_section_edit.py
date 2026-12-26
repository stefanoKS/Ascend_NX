"""Mouse editing changes a single picked collection and never another input."""
from math import pi

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu

from tests.selection_rules import test_sweep_regions as base
from .test_section_intent import sketch


class MemberEdits(base.Panel):
    open_project = base.RegionPicks.open_project
    camera = base.RegionPicks.camera
    pick = base.RegionPicks.pick
    preview = base.RegionPicks.preview

    def start(self, *, extra=False, revolve=False):
        d = self.open_project()
        self.rail = sketch(d, "Rail", (2, 0, 10, 0), (10, 0, 10, 6), (10, 6, 4, 6))
        if extra:
            self.other = sketch(d, "Spare", (-8, 0, -4, 0))
        self.w.sync()
        p = (self.panel("revolve", output="Sheet", axis="ABS.Y", end=180) if revolve
             else self.panel("extrude", output="Sheet", end=2))
        self.v = self.camera(scale=13)
        self.original = d.state(), d.depth
        p.collector.choose_rule("Connected")
        self.pick((6, 0, 0))
        self.assertEqual(p.edge_hover.count, 3)
        if extra:
            self.pick((-6, 0, 0))
            self.assertEqual(p.edge_hover.count, 4)
        return p

    def menu_at(self, p, point):
        self.app.processEvents()
        pos = self.v.project(point).toPoint()
        QTest.mouseClick(self.v, Qt.RightButton, pos=pos)
        self.app.processEvents()
        menu = self.w.popup
        self.assertIsInstance(menu, QMenu)
        return menu

    def local(self, p, name, point=(10, 3, 0)):
        menu = self.menu_at(p, point)
        sub = menu.findChild(QMenu, "section_member")
        self.assertTrue(sub, [a.text() for a in menu.actions()])
        matches = [a for a in sub.actions() if a.objectName() == name]
        self.assertEqual(len(matches), 1, [a.objectName() for a in sub.actions()])
        self.assertTrue(matches[0].isEnabled(), matches[0].toolTip())
        self.assertFalse(matches[0].icon().isNull())
        return menu, matches[0]

    def trigger(self, menu, action):
        menu.close()
        action.trigger()
        self.app.processEvents()

    def test_right_click_uses_member_as_seed_updates_scene_and_reopens(self):
        p = self.start(extra=True)
        self.assertAlmostEqual(self.preview(p).Area, 48)
        menu, tangent = self.local(p, "replace_Tangent")
        self.assertIsNone(menu.findChild(QMenu, "extrude_rules"))
        tangent.hover()
        self.app.processEvents()
        self.assertEqual(p.edge_hover.count, 4)
        self.assertEqual((self.d.state(), self.d.depth), self.original)
        self.trigger(menu, tangent)
        self.assertEqual(self.w.intent.rule.currentData(), "Tangent")
        self.assertEqual(p.value("extent_rule"), "Tangent")
        self.assertEqual(set(p.edge_hover.member_ids), {self.rail+":Edge2", self.other+":Edge1"})
        self.assertAlmostEqual(self.preview(p).Area, 20)
        rows = p.proposed["section_intents"]
        self.assertEqual([x["rule"] for x in rows], ["Tangent", "Connected"])
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.depth, self.original[1]+1)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), self.original)
        self.d.redo()
        project = base.reopen(self, self.d)
        self.assertEqual(base.args(project, uid)["section_intents"], rows)
        self.assertAlmostEqual(project.active.shapes[uid].Area, 20)

    def test_shift_click_drops_one_and_convert_remainder_to_single(self):
        p = self.start()
        pos = self.v.project((7, 6, 0)).toPoint()
        QTest.mouseClick(self.v, Qt.LeftButton, Qt.ShiftModifier, pos)
        self.app.processEvents()
        self.assertEqual(set(p.edge_hover.member_ids), {self.rail+":Edge1", self.rail+":Edge2"})
        self.assertAlmostEqual(self.preview(p).Area, 28)
        self.assertNotIn("section_rule", p.proposed)
        self.assertEqual(len(p.proposed["section_keys"]), 2)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.original)

    def test_after_preview_can_pick_another_edge_and_edit_after_consumption(self):
        d = self.open_project()
        a = sketch(d, "Rail", (2, 0, 10, 0), (10, 0, 10, 6))
        self.w.sync()
        p = self.panel("extrude", output="Sheet", end=2)
        v = self.v = self.camera(scale=13)
        p.collector.choose_rule("Single")
        self.pick((6, 0, 0))
        self.assertAlmostEqual(self.preview(p).Area, 16)
        self.assertIn(a, self.w.scene_ids)
        self.assertEqual([i.pickable for i in v.scene.items if i.preview], [False])
        self.pick((10, 3, 0))
        self.assertAlmostEqual(self.preview(p).Area, 28)
        uid = p.change.uid
        self.click(p.ok)
        self.assertNotIn(a, self.w.scene_ids)
        self.assertIn(uid, self.w.scene_ids)
        old = d.state(), d.depth
        p = self.panel("edit", uid)
        self.click(p.extent_rows["section_keys"].select)
        self.camera(scale=13)
        self.assertIn(a, self.w.scene_ids)
        self.trigger(*self.local(p, "remove_intent"))
        self.assertAlmostEqual(self.preview(p).Area, 16)
        self.click(p.cancel)
        self.assertNotIn(a, self.w.scene_ids)
        self.assertEqual((d.state(), d.depth), old)

    def test_remove_collection_requires_a_new_selection(self):
        p = self.start()
        self.trigger(*self.local(p, "remove_intent"))
        self.assertFalse(p.value("section_keys") or p.ok.isEnabled() or p.change)
        self.assertEqual(p.active, "section_keys")
        self.assertEqual((self.d.state(), self.d.depth), self.original)
        self.click(p.cancel)

    def test_shift_delay_distinguishes_the_member_from_all_of_intent(self):
        p = self.start(extra=True)
        pos = self.v.project((7, 6, 0)).toPoint()
        self.w.selection.delay.delay = 25
        # Move onto the edge from open space even if an earlier case left the
        # real pointer on the same pixel on a previous window.
        QTest.mouseMove(self.v, self.v.project((7, 9, 0)).toPoint())
        QTest.mouseMove(self.v, pos)
        for _ in range(30):
            QTest.qWait(10)
            if self.w.selection.delay.armed:
                break
        self.assertIsNotNone(self.w.selection.delay.armed)
        QTest.mouseClick(self.v, Qt.LeftButton, Qt.ShiftModifier, pos)
        self.app.processEvents()
        menu = self.w.popup
        self.assertEqual(len(menu.candidates), 2)
        all_members = next(a for a, _ in menu.candidates if "All of Intent" in a.text())
        self.assertFalse(all_members.icon().isNull())
        menu.hover_candidate(all_members)
        self.assertEqual(sum(len(ids) for *_, ids in self.v.selection_marks), 3)
        self.assertEqual(p.edge_hover.count, 4)
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(all_members).center())
        self.app.processEvents()
        self.assertEqual(p.edge_hover.member_ids, (self.other + ":Edge1",))
        self.assertAlmostEqual(self.preview(p).Area, 8)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.original)

    def test_selecting_a_face_keeps_one_collection_with_four_members(self):
        d = self.open_project()
        part = d.create("block", "Stock", length=16, width=10, height=4)
        self.w.sync()
        idx = next(i for i, f in enumerate(d.active.shapes[part].Faces, 1)
                   if f.normalAt(0, 0).z > .99)
        p = self.panel("extrude", end=2)
        self.v = self.camera(scale=12)
        p.collector.choose_rule("Face edges")
        self.w.select(f"{part}:Face{idx}")
        self.assertEqual(p.edge_hover.count, 4)
        self.assertEqual(len(p.value("section_keys")), 1)
        self.assertEqual(p.proposed["section_intents"][0]["rule"], "Face edges")
        self.assertAlmostEqual(self.preview(p).Volume, 320)
        p.set_value("output", "Sheet")
        self.trigger(*self.local(p, "replace_Single", (6, 0, 4)))
        self.assertEqual(p.edge_hover.count, 1)
        self.assertAlmostEqual(self.preview(p).Area, 32)
        self.click(p.cancel)

    def test_cancel_menu_or_stale_after_direction_never_retargets(self):
        p = self.start()
        keys = p.value("section_keys")
        menu, action = self.local(p, "replace_Single")
        QTest.keyClick(menu, Qt.Key_Escape)
        self.app.processEvents()
        self.assertEqual((p.value("section_keys"), p.edge_hover.count), (keys, 3))
        self.click(p.extent_rows["direction"].select)
        action.trigger()
        self.app.processEvents()
        self.assertEqual((p.value("section_keys"), p.edge_hover.count), (keys, 3))
        self.assertIn("changed", self.w.prompt.text().lower())
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.original)

    def test_revolve_about_y_keeps_only_the_vertical_edge(self):
        p = self.start(revolve=True)
        self.trigger(*self.local(p, "replace_Single"))
        self.assertEqual(p.edge_hover.member_ids, (self.rail+":Edge2",))
        self.assertAlmostEqual(self.preview(p).Area, 60*pi)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.original)

    def test_empty_space_keeps_general_rules_only(self):
        p = self.start()
        menu = self.menu_at(p, (12, 8, 0))
        self.assertIsNone(menu.findChild(QMenu, "section_member"))
        self.assertIsNotNone(menu.findChild(QMenu, "extrude_rules"))
        menu.close()
        self.click(p.cancel)
