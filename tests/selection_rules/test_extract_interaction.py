"""U15. Pointed edits on a drilled plate, measured on the exact B-rep."""

from math import pi

import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QMenu

from core.frames import ABS, Frame
from tests.command_windows.test_host import WindowCase
from .test_sweep_regions import args, reopen


TOP = (4, 5, 10)
BOTTOM = (4, 5, 0)
FRONT = (15, 0, 10)
RIGHT = (30, 10, 10)
RIM = (15, 13, 10)
CAP = 600 - 9 * pi
WALLS = 1000 + 60 * pi


class ExtractInteraction(WindowCase):
    def setUp(self):
        super().setUp()
        d = self.d
        self.stock = d.create("block", "Stock", length=30, width=20, height=10)
        self.owner = d.create("hole", "Drilling", target=self.stock, x=15, y=10, diameter=6)
        self.other = d.create("block", "Other", x=40, length=10, width=10, height=5)
        self.before = d.state(), d.depth
        self.w.resize(1500, 930)
        self.w.sync()
        self.w.select(self.owner)
        self.v = self.w.view
        self.orient(ABS)

    def orient(self, frame):
        self.v.orient(frame)
        self.v.fit()
        self.pump()

    def detail(self, xyz, body=None, edge=False):
        owner = body or self.owner
        shape = self.d.active.shapes[owner]
        objects = shape.Edges if edge else shape.Faces
        index = next(i for i, item in enumerate(objects, 1)
                     if item.distToShape(Part.Vertex(*xyz))[0] < 1e-7)
        return owner + (":Edge" if edge else ":Face") + str(index)

    def press(self, xyz, button=Qt.LeftButton, mod=Qt.NoModifier):
        pos = self.v.project(xyz).toPoint()
        self.assertTrue(self.v.rect().contains(pos))
        QTest.mouseMove(self.v, pos)
        QTest.mousePress(self.v, button, mod, pos)
        QTest.mouseRelease(self.v, button, mod, pos)
        self.pump()
        menu = getattr(self.w, "popup", None)
        return menu if menu and menu.isVisible() else None

    def hit(self, xyz, *, body=None, edge=False, shift=False):
        menu = self.press(xyz, mod=Qt.ShiftModifier if shift else Qt.NoModifier)
        if menu:
            uid = self.detail(xyz, body, edge)
            action = next(a for a in menu.actions() if a.data() == uid)
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
            self.pump()

    def action(self, xyz, key, edge=False):
        menu = self.press(xyz, Qt.RightButton)
        self.assertIsNone(menu.findChild(QMenu, "extract_geometry_rules"))
        title = self.detail(xyz, edge=edge).partition(":")[2]
        family = "edge_member" if edge else "extract_member"
        sub = next(s for s in menu.findChildren(QMenu, family) if title in s.title())
        item = next(a for a in sub.actions() if a.objectName() == key)
        self.assertFalse(item.icon().isNull())
        return menu, sub, item

    def choose(self, menu, sub, item):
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

    def preview(self, p, count, value, *, edge=False):
        self.assertTrue(p.change, p.feedback.text())
        shape = p.change.model.parts[self.d.target].shapes[p.change.uid]
        shape.check(True)
        self.assertTrue(shape.isValid())
        self.assertEqual(len(shape.Edges if edge else shape.Faces), count)
        self.assertAlmostEqual(shape.Length if edge else shape.Area, value)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_preselected_face_region_invalid_boundary_review_edit_and_reopen(self):
        w, d = self.w, self.d
        w.set_filter("face")
        self.hit(TOP)
        self.assertEqual(self.v.selected, self.detail(TOP))
        p = self.open("extract_geometry/Region")
        self.assertEqual(p.value("face"), ["Top"])
        self.assertIs(w.intent.source_row(), p.boundary_step)
        self.hit(BOTTOM)
        self.preview(p, 6, CAP + WALLS)
        before = p.change, p.proposed, self.v.selection_marks
        for point, owner in ((TOP, self.owner), ((45, 5, 5), self.other)):
            self.hit(point, body=owner)
            self.assertEqual((p.change, p.proposed, self.v.selection_marks), before)
            self.assertEqual(p.value("boundary_faces"), ["Bottom"])
            self.assertEqual(p.value("target"), self.owner)
        self.click(p.boundary_step.more)
        dlg = p.boundary_step.options_dialog
        choices = dlg.candidates
        top = next(choices.item(i) for i in range(choices.count())
                   if choices.item(i).data(Qt.UserRole) == "Top")
        choices.setCurrentItem(top)
        QTest.keyClick(choices, Qt.Key_Space)
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertTrue(dlg.isVisible())
        self.assertIn("separate", dlg.problem.text())
        self.assertEqual((p.change, p.proposed, self.v.selection_marks), before)
        self.click(dlg.actions.button(QDialogButtonBox.Cancel))
        self.click(p.fields["cross_inner"])
        self.preview(p, 5, CAP + 1000)
        self.click(p.fields["hide_original"])
        uid = p.change.uid
        self.click(w.intent.result)
        self.assertIn(uid, w.scene_ids)
        self.assertNotIn(self.owner, w.scene_ids)
        self.assertFalse(self.v.selection_marks)
        self.click(p.ok)
        self.assertEqual(d.depth, self.before[1] + 1)
        w.select(uid)
        edit = self.open("edit")
        self.assertIn(self.owner, w.scene_ids)
        self.assertNotIn(uid, w.scene_ids)
        self.click(edit.cancel)
        self.assertNotIn(self.owner, w.scene_ids)
        d.undo()
        self.assertEqual((d.state(), d.depth), self.before)
        d.redo()
        fresh = reopen(self, d)
        self.assertEqual(args(fresh, uid)["boundary_faces"], ["Bottom"])
        self.assertFalse(args(fresh, uid)["cross_inner"])
        fresh.revise(self.stock, length=36)
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 720 - 9 * pi + 1120)
        before = fresh.state(), fresh.depth
        with self.assertRaises(ValueError):
            fresh.revise(uid, boundary_faces=["Top"])
        self.assertEqual((fresh.state(), fresh.depth), before)

    def test_reseed_under_pointer_global_menu_background_and_review_guard(self):
        p = self.open("extract_geometry/Connected faces")
        self.hit(TOP)
        self.preview(p, 7, 2 * CAP + WALLS)
        self.assertEqual({m[1] for m in self.v.selection_marks}, {"seed", "related"})
        menu = self.press((35, 5, 10), Qt.RightButton)
        self.assertIsNotNone(menu.findChild(QMenu, "extract_geometry_rules"))
        QTest.keyClick(menu, Qt.Key_Escape)
        self.orient(Frame(y=(0, -1, 0), z=(0, 0, -1)))
        picked = self.action(BOTTOM, "replace_Faces")
        picked[2].hover()
        n = int(self.detail(BOTTOM).split("Face")[1])
        self.assertEqual(self.v.selection_marks, ((self.owner, "candidate", (n,), ()),))
        self.choose(*picked)
        self.assertEqual(p.value("face"), ["Bottom"])
        self.assertEqual(self.w.intent.rule.currentData(), "Faces")
        self.preview(p, 1, CAP)
        self.click(self.w.intent.result)
        before = p.change, p.proposed
        self.press(TOP)
        self.press(BOTTOM, mod=Qt.ShiftModifier)
        self.assertEqual((p.change, p.proposed), before)
        self.assertFalse(self.v.selection_marks)
        self.click(self.w.intent.result)
        self.hit(TOP)
        self.preview(p, 2, 2 * CAP)
        self.click(p.cancel)
        self.assertFalse(self.v.selection_marks)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_shift_related_and_seed_convert_to_individual_faces(self):
        for point, remaining in ((BOTTOM, "Top"), (TOP, "Bottom")):
            p = self.open("extract_geometry/Connected faces")
            self.hit(TOP)
            self.hit(point, shift=True)
            self.preview(p, 6, CAP + WALLS)
            self.assertEqual(p.value("extract"), "Faces")
            self.assertIn(remaining, p.value("face"))
            self.assertEqual(len(p.value("face")), 6)
            self.click(p.cancel)
            self.w.select(self.owner)

    def test_region_stops_exclude_end_caps_and_isolate_the_bore(self):
        side = Frame(x=(0, 1, 0), y=(0, 0, 1), z=(1, 0, 0))
        self.orient(side)
        p = self.open("extract_geometry/Region")
        self.hit((30, 10, 5))
        self.assertEqual(p.value("face"), ["Right"])
        self.orient(ABS)
        self.hit(TOP)
        self.hit(BOTTOM)
        self.preview(p, 4, 1000)
        self.assertEqual({m[1]:len(m[2]) for m in self.v.selection_marks},
                         {"seed": 1, "related": 3, "stop": 2})
        self.orient(side)
        before = p.change, p.proposed, self.v.selection_marks
        self.hit((18, 10, 5))
        self.assertIn("touch the selected region", self.w.prompt.text())
        self.assertEqual((p.change, p.proposed, self.v.selection_marks), before)
        self.orient(ABS)
        self.hit(BOTTOM, shift=True)
        self.assertEqual(p.value("boundary_faces"), ["Top"])
        self.preview(p, 6, CAP + WALLS)
        self.click(p.cancel)

    def test_sheet_seed_and_adjacent_side_can_be_separated(self):
        sheet = self.d.create("extract_geometry", "Corner", target=self.owner, extract="Faces",
                              face=["Top", "Front"], hide_original=True)
        self.before = self.d.state(), self.d.depth
        self.w.sync()
        self.w.select(sheet)
        self.orient(ABS)
        p = self.open("extract_geometry/Adjacent faces")
        self.hit(TOP, body=sheet)
        self.preview(p, 2, CAP + 300)
        self.hit(TOP, body=sheet, shift=True)
        self.preview(p, 1, 300)
        self.assertEqual(p.value("target"), sheet)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_edit_one_of_two_face_seeds_keeps_the_other(self):
        p = self.open("extract_geometry/Faces")
        self.hit(TOP)
        self.hit(BOTTOM)
        self.preview(p, 2, 2 * CAP)
        self.choose(*self.action(BOTTOM, "replace_Adjacent only"))
        self.preview(p, 6, CAP + WALLS)
        self.assertEqual(p.value("extract"), "Faces")
        self.assertIn("Top", p.value("face"))
        self.assertNotIn("Bottom", p.value("face"))
        before = p.change, p.proposed, self.v.selection_marks
        self.click(p.source_step.more)
        dlg = p.source_step.options_dialog
        dlg.rule.setCurrentIndex(dlg.rule.findData("Equal radius"))
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertTrue(dlg.isVisible())
        self.assertIn("cylindrical", dlg.problem.text())
        self.assertEqual((p.change, p.proposed, self.v.selection_marks), before)
        self.click(dlg.actions.button(QDialogButtonBox.Cancel))
        self.click(p.cancel)

    def test_named_rule_and_its_compatible_seed_are_accepted_together(self):
        p = self.open("extract_geometry/Faces")
        self.hit(TOP)
        self.click(p.source_step.more)
        dlg = p.source_step.options_dialog
        dlg.rule.setCurrentIndex(dlg.rule.findData("Equal radius"))
        choices = dlg.candidates
        for token in ("Top", "Unique Cylinder"):
            choice = next(choices.item(i) for i in range(choices.count())
                          if choices.item(i).data(Qt.UserRole) == token)
            choices.setCurrentItem(choice)
            QTest.keyClick(choices, Qt.Key_Space)
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.value("extract"), "Equal radius")
        self.assertEqual(p.value("face"), ["Unique Cylinder"])
        self.preview(p, 1, 60 * pi)
        self.click(p.cancel)

    def test_retarget_one_edge_collection_reject_overlap_keep_hole_rim(self):
        p = self.open("extract_geometry/Edges")
        self.hit(FRONT, edge=True)
        self.choose(*self.action(FRONT, "replace_Connected", edge=True))
        p.edge_rule.setCurrentIndex(p.edge_rule.findData("Single"))
        self.hit(RIM, edge=True)
        self.preview(p, 13, 240 + 6 * pi, edge=True)
        self.choose(*self.action(RIGHT, "replace_Single", edge=True))
        self.preview(p, 2, 20 + 6 * pi, edge=True)
        before = p.change, p.proposed, self.v.selection_marks
        self.choose(*self.action(RIGHT, "replace_Body edges", edge=True))
        self.assertIn("already", self.w.prompt.text())
        self.assertEqual((p.change, p.proposed, self.v.selection_marks), before)
        self.choose(*self.action(RIGHT, "replace_Connected", edge=True))
        self.choose(*self.action(FRONT, "remove_intent", edge=True))
        self.preview(p, 1, 6 * pi, edge=True)
        self.click(p.cancel)

    def test_chain_direction_replaces_only_the_supported_segment(self):
        p = self.open("extract_geometry/Edges")
        self.hit(RIM, edge=True)
        p.edge_rule.setCurrentIndex(p.edge_rule.findData("Chain"))
        self.assertEqual(self.w.intent.rule.currentData(), "Chain")
        self.hit(TOP)
        self.assertFalse(p.change or p.ok.isEnabled())
        self.hit(FRONT, edge=True)
        self.assertFalse(p.change or p.ok.isEnabled())
        self.hit(RIGHT, edge=True)
        self.preview(p, 3, 50 + 6 * pi, edge=True)
        self.click(self.w.intent.reverse)
        self.preview(p, 5, 100 + 6 * pi, edge=True)
        self.click(self.w.intent.back)
        self.preview(p, 1, 6 * pi, edge=True)
        self.hit(TOP)
        self.assertFalse(p.change)
        p.set_value("extract", "Faces")
        self.assertFalse(self.v.selection_marks)
        p.set_value("extract", "Edges")
        self.assertEqual(self.w.filter.currentData(), "face")
        self.preview(p, 1, 6 * pi, edge=True)
        self.click(p.cancel)

    def test_preselected_edge_expansion_individual_edit_undo_and_reopen(self):
        self.w.set_filter("edge")
        self.hit(FRONT, edge=True)
        p = self.open("extract_geometry")
        self.preview(p, 1, 30, edge=True)
        self.choose(*self.action(FRONT, "replace_Connected", edge=True))
        self.preview(p, 12, 240, edge=True)
        self.assertEqual({m[1]: len(m[3]) for m in self.v.selection_marks},
                         {"seed": 1, "related": 11})
        self.hit(RIGHT, edge=True, shift=True)
        self.preview(p, 11, 220, edge=True)
        self.assertEqual(self.w.intent.rule.currentData(), "Single")
        self.hit(RIM, edge=True)
        self.preview(p, 12, 220 + 6 * pi, edge=True)
        uid = p.change.uid
        self.click(p.apply)
        self.click(p.cancel)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.d.redo()
        fresh = reopen(self, self.d)
        self.assertEqual(len(args(fresh, uid)["edges"]), 12)
        self.assertAlmostEqual(fresh.active.shapes[uid].Length, 220 + 6 * pi)

    def test_delayed_shift_removes_collection_and_cancel_invalidates_menu(self):
        p = self.open("extract_geometry/Connected faces")
        self.hit(TOP)
        # Hover in the clear centre of the plate, away from the floating dialog.
        pos = self.v.project((24, 9, 10)).toPoint()
        self.w.selection.delay.delay = 25
        QTest.mouseMove(self.v, self.v.project((21, 9, 10)).toPoint())
        self.pump()
        QTest.mouseMove(self.v, pos)
        for _ in range(30):
            QTest.qWait(10)
            if self.w.selection.delay.armed:
                break
        self.assertIsNotNone(self.w.selection.delay.armed)
        QTest.mouseClick(self.v, Qt.LeftButton, Qt.ShiftModifier, pos)
        self.pump()
        menu = self.w.popup
        all_faces = next(a for a, _ in menu.candidates if "All of Intent" in a.text())
        menu.hover_candidate(all_faces)
        self.assertEqual(len(self.v.selection_marks[0][2]), 7)
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(all_faces).center())
        self.pump()
        self.assertFalse(p.change or p.ok.isEnabled() or self.v.selection_marks)
        self.hit(TOP)
        menu, _, stale = self.action(BOTTOM, "replace_Faces")
        menu.close()
        self.click(p.cancel)
        following = self.open("block")
        before = following.change, self.v.selection_marks
        stale.trigger()
        self.pump()
        self.assertEqual((following.change, self.v.selection_marks), before)
        self.click(following.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
