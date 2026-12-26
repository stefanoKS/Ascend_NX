"""U18 · pointed edits on a 20 mm sketch and independently picked continuations."""

import Part
from FreeCAD import Vector
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu

from core.design import packed_shape
from core.frames import ABS
from core.geometry_datums import edge_token
from tests.command_windows.test_host import WindowCase
from tests.extents.test_section_intent import sketch
from tests.selection_rules.test_sweep_regions import args, reopen
from . import test_curve_interaction as interaction


LEAD = (6, 0, 0)
TURN = (10, 3, 0)
END = (7, 6, 0)
TAIL = (1, 6, 0)


class CompositeMembers(WindowCase):
    choose = interaction.CurveInteraction.choose
    line = interaction.CurveInteraction.line

    def setUp(self):
        super().setUp()
        self.v = self.w.view
        self.w.resize(1470, 920)
        self.rail = sketch(self.d, "Rail", (2, 0, 10, 0), (10, 0, 10, 6), (10, 6, 4, 6))
        self.keys = [edge_token(self.d.active.shapes[self.rail], f"Edge{i}") for i in (1, 2, 3)]

    def start(self, rule="Single", tail=False):
        if tail:
            self.tail = self.line("Tail", 4, 6, -1, 6)
        self.before = self.d.state(), self.d.depth
        self.w.sync()
        self.w.select("")
        self.v.orient(ABS)
        p = self.open("composite")
        self.v.fit()
        self.pump()
        if rule != "Single":
            self.choose(self.w.intent.rule, rule)
        return p

    def press(self, xyz, button=Qt.LeftButton, mod=Qt.NoModifier):
        pos = self.v.project(xyz).toPoint()
        self.assertTrue(self.v.rect().contains(pos))
        QTest.mouseMove(self.v, pos)
        QTest.mousePress(self.v, button, mod, pos)
        QTest.mouseRelease(self.v, button, mod, pos)
        self.pump()
        menu = getattr(self.w, "popup", None)
        return menu if menu and menu.isVisible() else None

    def action(self, xyz, key):
        menu = self.press(xyz, Qt.RightButton)
        self.assertIsNone(menu.findChild(QMenu, "composite_rules"))
        sub = menu.findChild(QMenu, "composite_member")
        self.assertIsNotNone(sub)
        item = next(a for a in sub.actions() if a.objectName() == key)
        self.assertFalse(item.icon().isNull())
        return menu, sub, item

    def trigger(self, menu, sub, item):
        for _ in menu.actions():
            if menu.activeAction() is sub.menuAction():
                break
            QTest.keyClick(menu, Qt.Key_Down)
        self.assertIs(menu.activeAction(), sub.menuAction())
        QTest.keyClick(menu, Qt.Key_Right)
        self.pump()
        self.assertTrue(sub.isVisible())
        QTest.mouseClick(sub, Qt.LeftButton, pos=sub.actionGeometry(item).center())
        self.pump()

    def preview(self, p, count, length):
        self.assertTrue(p.change, p.feedback.text())
        shape = p.change.model.parts[self.d.target].shapes[p.change.uid]
        shape.check(True)
        self.assertTrue(shape.isValid())
        self.assertEqual(len(shape.Edges), count)
        self.assertAlmostEqual(shape.Length, length)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        return shape

    def check_labels(self, p, *indices):
        rows = p.fields["sections"].list
        self.assertEqual([rows.item(i).text() for i in range(rows.count())],
                         [self.w.title_for(f"{self.rail}:Edge{i}") for i in indices])

    def test_feature_shift_keeps_exact_references_undo_reopen_and_edit_parent(self):
        p = self.start("Feature")
        self.press(LEAD)
        self.preview(p, 3, 20)
        self.assertEqual(p.value("sections"), [self.rail])
        self.press(END, mod=Qt.ShiftModifier)
        self.preview(p, 2, 14)
        self.assertEqual(self.w.intent.rule.currentData(), "Single")
        self.assertEqual(self.v.selection_marks, ((self.rail, "seed", (), (1, 2)),))
        self.assertEqual(p.proposed["section_keys"], self.keys[:2])
        self.check_labels(p, 1, 2)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.w.select(uid)
        edit = self.open("edit")
        self.check_labels(edit, 1, 2)
        self.click(edit.cancel)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.d.redo()
        fresh = reopen(self, self.d)
        saved = args(fresh, uid)
        self.assertEqual(saved["sections"], [self.rail, self.rail])
        self.assertEqual(saved["section_keys"], self.keys[:2])
        self.assertAlmostEqual(fresh.active.shapes[uid].Length, 14)
        original = args(fresh, self.rail)["elements"]
        fresh.revise(self.rail, elements=[dict(original[0], x=1), *original[1:]])
        self.assertAlmostEqual(fresh.active.shapes[uid].Length, 15)
        before = fresh.state(), fresh.depth
        with self.assertRaises(ValueError):
            fresh.revise(self.rail, elements=[dict(original[0], x=7), *original[1:]])
        self.assertEqual((fresh.state(), fresh.depth), before)

    def test_preselect_over_cylinder_seam_then_reedit_consumed_path_and_cancel(self):
        # The two longitudinal seams and the rail's middle edge project onto
        # the same six millimetres. One of the rail's endpoints has a fork.
        base, axis = Vector(10, 0, -5), Vector(0, 1, 0)
        half = Part.makeCylinder(4, 6, base, axis, 180)
        other = half.copy()
        other.rotate(base, axis, 180)
        imported = self.d.create("imported", "Seam", brep=packed_shape(half.fuse(other)))
        self.line("Fork", 10, 0, 16, 0)
        edge = self.rail + ":Edge2"

        def pick_rail():
            menu = self.press(TURN)
            offered = {a.data(): a for a, _ in menu.candidates}
            self.assertEqual(len(offered), 3)
            self.assertEqual(sum(k.startswith(imported + ":Edge") for k in offered), 2)
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(offered[edge]).center())
            self.pump()

        p = self.start("Connected")
        pick_rail()
        self.assertIn("Branch", self.w.prompt.text())
        self.assertFalse(p.change or p.value("sections"))
        self.click(p.cancel)
        self.w.select("")
        self.w.set_filter("edge")
        pick_rail()
        self.assertEqual(self.v.selected, edge)
        p = self.open("composite")
        self.preview(p, 1, 6)
        self.assertEqual(p.proposed["section_keys"], self.keys[1:2])
        self.check_labels(p, 2)
        self.trigger(*self.action(TURN, "replace_Feature"))
        self.preview(p, 3, 20)
        uid = p.change.uid
        self.click(p.ok)
        self.assertNotIn(self.rail, self.w.scene_ids)
        self.before = self.d.state(), self.d.depth
        self.w.select(uid)
        p = self.open("edit")
        self.assertIn(self.rail, self.w.scene_ids)
        self.assertNotIn(uid, self.w.scene_ids)
        self.press(END, mod=Qt.ShiftModifier)
        self.preview(p, 2, 14)
        self.assertEqual(p.proposed["sections"], [self.rail, self.rail])
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.assertIn(uid, self.w.scene_ids)
        self.assertNotIn(self.rail, self.w.scene_ids)

    def test_reverse_feature_then_single_shift_preserves_wire_order_and_direction(self):
        p = self.start("Feature")
        self.press(TURN)
        QTest.mouseClick(p.reverse_row, Qt.LeftButton, pos=QPoint(7, p.reverse_row.height() // 2))
        self.pump()
        self.assertTrue(p.reverse_row.isChecked())
        self.choose(self.w.intent.rule, "Single")
        self.press(END, mod=Qt.ShiftModifier)
        shape = self.preview(p, 2, 14)
        self.assertEqual(p.proposed["section_keys"], [self.keys[1], self.keys[0]])
        self.assertEqual(p.proposed["reversed_rows"], [1, 2])
        self.check_labels(p, 2, 1)
        self.assertEqual(tuple(shape.OrderedEdges[0].firstVertex(True).Point), (10, 6, 0))
        self.assertEqual(tuple(shape.OrderedEdges[-1].lastVertex(True).Point), (2, 0, 0))
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_member_rule_targets_the_pointed_curve_review_and_stale_menu(self):
        p = self.start("Connected")
        self.press(LEAD)
        self.preview(p, 3, 20)
        menu = self.press((6, 3, 0), Qt.RightButton)
        self.assertIsNotNone(menu.findChild(QMenu, "composite_rules"))
        QTest.keyClick(menu, Qt.Key_Escape)
        choice = self.action(TURN, "replace_Single")
        choice[2].hover()
        self.assertEqual(self.v.selection_marks, ((self.rail, "candidate", (), (2,)),))
        self.trigger(*choice)
        self.preview(p, 1, 6)
        self.assertEqual(p.proposed["section_keys"], self.keys[1:2])
        self.assertEqual(self.w.intent.rule.currentData(), "Single")
        menu, _, stale = self.action(TURN, "replace_Connected")
        QTest.keyClick(menu, Qt.Key_Escape)
        self.pump()
        stale.trigger()
        self.preview(p, 1, 6)
        self.click(self.w.intent.result)
        before = p.change, p.proposed
        stale.trigger()
        self.assertIsNone(self.press(TURN, mod=Qt.ShiftModifier))
        self.assertIsNone(self.press(LEAD))
        self.assertEqual((p.change, p.proposed), before)
        self.assertTrue(p.collector.show_result)
        self.assertFalse(self.v.selection_marks)
        self.click(self.w.intent.result)
        self.trigger(*self.action(TURN, "replace_Connected"))
        self.preview(p, 3, 20)
        menu, _, stale = self.action(TURN, "remove_member")
        QTest.keyClick(menu, Qt.Key_Escape)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.w.select("")
        next_panel = self.open("composite")
        stale.trigger()
        self.assertFalse(next_panel.value("sections"))
        self.assertFalse(self.v.selection_marks)
        self.click(next_panel.cancel)

    def test_overlapping_growth_and_invalid_replacement_preserve_an_independent_seed(self):
        p = self.start("Feature", tail=True)
        self.press(LEAD)
        self.choose(self.w.intent.rule, "Single")
        self.press(TAIL)
        self.preview(p, 4, 25)
        before = p.change, p.proposed, self.v.selection_marks, dict(p.edge_options)
        self.press(TURN)
        self.assertIn("already selected", self.w.prompt.text())
        for action, error in (("replace_Connected", "already selected"), ("replace_Single", "gap")):
            self.trigger(*self.action(TURN, action))
            self.assertIn(error, self.w.prompt.text())
            self.assertEqual((p.change, p.proposed, self.v.selection_marks, p.edge_options), before)
        self.trigger(*self.action(END, "replace_Single"))
        self.preview(p, 2, 11)
        self.assertEqual(p.proposed["sections"], [self.rail, self.tail])
        self.assertEqual(p.proposed["section_keys"], [self.keys[2], ""])
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_shift_delay_offers_one_segment_or_its_collection_and_preserves_tail(self):
        p = self.start("Feature", tail=True)
        self.press(LEAD)
        self.press(TAIL)
        self.preview(p, 4, 25)
        self.w.selection.delay.delay = 25
        QTest.mouseMove(self.v, self.v.project((6, 3, 0)).toPoint())
        QTest.mouseMove(self.v, self.v.project(TURN).toPoint())
        for _ in range(30):
            QTest.qWait(10)
            if self.w.selection.delay.armed:
                break
        self.assertIsNotNone(self.w.selection.delay.armed)
        menu = self.press(TURN, mod=Qt.ShiftModifier)
        self.assertEqual(len(menu.candidates), 2)
        all_members = next(a for a, _ in menu.candidates if "All of Intent" in a.text())
        menu.hover_candidate(all_members)
        self.assertEqual(self.v.selection_marks, ((self.rail, "candidate", (), (1, 2, 3)),))
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(all_members).center())
        self.pump()
        self.preview(p, 1, 5)
        self.assertEqual(p.proposed["sections"], [self.tail])
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_middle_removal_leaves_repairable_gap_and_cancel_keeps_history(self):
        p = self.start("Feature")
        self.press(LEAD)
        self.trigger(*self.action(TURN, "remove_member"))
        self.assertFalse(p.change or p.ok.isEnabled() or p.apply.isEnabled())
        self.assertIn("gap", p.feedback.text())
        self.assertEqual(p.proposed["section_keys"], [self.keys[0], self.keys[2]])
        self.check_labels(p, 1, 3)
        self.press(TURN)
        self.click(p.fields["sections"].order_buttons[0])
        self.preview(p, 3, 20)
        self.assertEqual(p.proposed["section_keys"], self.keys)
        self.check_labels(p, 1, 2, 3)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_cut_at_interior_of_closed_sketch_keeps_cyclic_order_and_direction(self):
        rect = self.d.create("sketch", "Rim", plane="ABS.XY", elements=[
            dict(type="rectangle", x=16, y=0, width=10, height=6)])
        p = self.start("Feature")
        self.press((21, 0, 0))
        self.assertTrue(self.preview(p, 4, 32).isClosed())
        self.press((26, 3, 0), mod=Qt.ShiftModifier)
        shape = self.preview(p, 3, 26)
        self.assertFalse(shape.isClosed())
        self.assertEqual(tuple(shape.OrderedEdges[0].firstVertex(True).Point), (26, 6, 0))
        self.assertEqual(tuple(shape.OrderedEdges[-1].lastVertex(True).Point), (26, 0, 0))
        self.assertEqual(p.proposed["section_keys"],
                         [edge_token(self.d.active.shapes[rect], f"Edge{i}") for i in (3, 4, 1)])
        self.click(p.cancel)

    def test_face_filter_shift_requires_one_selected_edge_and_retains_exact_supports(self):
        stock = self.d.create("block", "Plate", x=16, length=10, width=6, height=5)
        p = self.start("Perimeter")
        menu = self.press((21, 3, 5))
        if menu:
            top = next(a for a in menu.actions() if a.data() == stock + ":Face6")
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(top).center())
            self.pump()
        self.assertTrue(self.preview(p, 4, 32).isClosed())
        self.assertEqual(self.v.pick_filter, "face")
        before = p.change, p.proposed, self.v.selection_marks
        for denied in ((21, 3, 5), (26, 6, 5)):
            self.press(denied, mod=Qt.ShiftModifier)
            self.assertEqual((p.change, p.proposed, self.v.selection_marks), before)
            self.assertEqual(self.v.pick_filter, "face")
        self.choose(self.w.filters.subtype, "Cylinder")
        self.press((26, 3, 5), mod=Qt.ShiftModifier)
        self.assertEqual((p.change, p.proposed, self.v.selection_marks), before)
        self.choose(self.w.filters.subtype, "")
        self.press((26, 3, 5), mod=Qt.ShiftModifier)
        self.assertFalse(self.preview(p, 3, 26).isClosed())
        selected = before[1]["section_keys"]
        self.assertEqual(p.proposed["section_keys"], [selected[3], selected[0], selected[1]])
        self.assertEqual(p.proposed["sections"], [stock] * 3)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_pending_endpoint_and_ambiguous_branch_cannot_commit_or_replace_prior_rows(self):
        self.line("Fork", 10, 0, 16, 0)
        p = self.start()
        self.press(LEAD)
        self.preview(p, 1, 8)
        self.choose(self.w.intent.rule, "Connected")
        self.press(END)
        self.assertIn("Branch", self.w.prompt.text())
        self.assertEqual(p.proposed["section_keys"], self.keys[:1])
        self.choose(self.w.intent.rule, "Chain")
        self.press(TURN)
        self.press(TURN)
        self.assertIn("different end", self.w.prompt.text())
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled() or self.w.intent.result.isEnabled())
        self.assertEqual(p.proposed["section_keys"], self.keys[:1])
        self.press(LEAD, mod=Qt.ShiftModifier)
        self.assertTrue(p.collector.pending_chain)
        self.click(self.w.intent.back)
        self.assertTrue(p.ok.isEnabled() and self.w.intent.result.isEnabled())
        self.preview(p, 1, 8)
        self.press(TURN)
        self.press(END)
        self.preview(p, 3, 20)
        self.click(self.w.intent.back)
        self.preview(p, 1, 8)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
