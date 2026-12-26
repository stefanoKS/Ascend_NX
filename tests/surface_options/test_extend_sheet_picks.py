"""Extend Sheet selects free sides of the retained input, never preview topology."""

from math import hypot, pi
from pathlib import Path
from tempfile import TemporaryDirectory

from FreeCAD import Vector
import Part
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.design import index, packed_shape
from core.frames import ABS
from core.model import Document
from modeling.surfaces import _sew
from tests.command_windows.test_host import WindowCase
from .test_thicken_options import body


class SheetBoundaries(WindowCase):
    def state(self):
        return self.d.state(), self.d.depth

    def part(self, sheet=None):
        if sheet is None:
            # Six 10 mm free sides and one internal seam at x = 10.
            sheet = _sew([Part.makePlane(10, 10), Part.makePlane(10, 10, Vector(10, 0, 0))])
        self.w.resize(1400, 850)
        self.owner = body(self.d, sheet)
        self.w.sync()
        self.w.select(self.owner)
        self.w.view.fit()
        self.w.view.orient(ABS)
        self.pump()
        self.before = self.state()

    def tap(self, x, y, *, shift=False):
        view = self.w.view
        at = view.project((x, y, 0)).toPoint()
        modifier = Qt.ShiftModifier if shift else Qt.NoModifier
        QTest.mousePress(view, Qt.LeftButton, modifier, at)
        QTest.mouseRelease(view, Qt.LeftButton, modifier, at)
        self.pump()

    def choose(self, box, key):
        row = box.findData(key)
        self.assertGreaterEqual(row, 0)
        box.showPopup()
        self.pump()
        view = box.view()
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualRect(view.model().index(row, 0)).center())
        self.pump()
        self.assertEqual(box.currentData(), key)

    def rule(self, key, angle=None):
        step = self.w.editor.edge_step
        self.click(step.more)
        dialog = step.options_dialog
        self.choose(dialog.rule, key)
        if angle is not None:
            dialog.modifiers["tangent_angle"].setValue(angle)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(self.w.intent.rule.currentData(), key)

    def area(self, p, expected):
        self.assertTrue(p.change, p.feedback.text())
        shape = p.change.model.parts[self.d.target].shapes[p.change.uid]
        self.assertTrue(shape.isValid())
        self.assertAlmostEqual(shape.Area, expected)
        self.assertTrue(p.ok.isEnabled())

    def reopen(self, uid):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "extended.FCStd"
        self.d.save(path)
        self.w.replace(Document.open(path))
        self.d = self.w.doc
        self.w.select(uid)
        self.w.view.orient(ABS)
        self.pump()
        return index(self.d.design[self.d.target]["features"])[uid]["args"]

    def test_whole_rim_default_is_visible_and_recomputes_after_native_reopen(self):
        self.part()
        p = self.open("extend_sheet")
        view = self.w.view
        self.assertEqual(p.active, "edges")
        self.assertEqual(p.edge_step.select.text(), "All free edges")
        self.assertEqual(p.edge_step.count.text(), "(6)")
        self.assertEqual(self.w.intent.total.text(), "All 6 free edges")
        self.assertEqual(view.selection_marks, ((self.owner, "seed", (), (1, 2, 4, 5, 6, 7)),))
        self.assertEqual(len(p.collector.directions.arrows), 6)
        # Inspect the rendered rim and the arrow pointing outward to its right.
        image = view.grab().toImage()
        edge = view.project((20, 5, 0))
        ratio = image.devicePixelRatio()
        ink = image.pixelColor((edge * ratio).toPoint())
        self.assertGreater(ink.red(), 210)
        self.assertLess(ink.green(), 130)
        arrow = image.pixelColor(((edge + QPointF(8, 0)) * ratio).toPoint())
        self.assertLess(arrow.red(), 45)
        self.assertGreater(arrow.blue(), 90)
        self.area(p, 200 + 6 * 10 * 5)
        self.assertEqual(self.before, self.state())
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.assertFalse(view.selection_marks)
        self.d.undo()
        self.assertEqual(self.before, self.state())
        self.d.redo()
        self.assertEqual(self.reopen(uid)["edges"], [])
        self.d.revise(self.owner, brep=packed_shape(Part.makePlane(22, 10)))
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 220 + 64 * 5)
        valid = self.state()
        with self.assertRaises(ValueError):
            self.d.revise(self.owner, brep=packed_shape(Part.makeBox(22, 10, 2)))
        self.assertEqual(self.state(), valid)

    def test_bad_seam_preserves_first_pick_and_connected_never_collects_it(self):
        self.part()
        p = self.open("extend_sheet")
        self.tap(0, 5)
        self.area(p, 250)
        self.assertEqual(p.dimensions.segments["distance"][:2], ((0, 5, 0), (-5, 5, 0)))
        first = p.change
        self.tap(10, 5)
        self.assertIs(p.change, first)
        self.assertIn("free boundary", self.w.prompt.text())
        self.assertEqual(self.w.view.selection_marks, ((self.owner, "seed", (), (1,)),))
        self.assertEqual(p.value("edges"), [["0", "5", "0"]])
        self.click(p.edge_step.clear)
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.dimensions.segments)
        self.assertFalse(self.w.view.selection_marks)
        self.tap(0, 5)
        quick = self.w.active_selection
        self.assertTrue(quick.isVisible())
        self.click(quick.buttons["Connected"])
        self.area(p, 500)
        self.assertEqual(set(p.collector.chosen), {"Edge1", "Edge2", "Edge4", "Edge5", "Edge6", "Edge7"})
        self.click(self.w.intent.back)
        self.area(p, 250)
        self.assertEqual(p.value("edges"), [["0", "5", "0"]])
        self.click(p.cancel)
        self.assertTrue(self.w.intent.isHidden())
        self.assertFalse(self.w.view.selection_marks)
        self.assertEqual(self.state(), self.before)
        self.w.select(self.owner)
        p = self.open("extend_sheet")
        self.tap(0, 5, shift=True)
        self.area(p, 450)
        self.assertNotIn("Edge1", p.collector.chosen)
        self.click(p.cancel)

    def test_invalid_preselection_does_not_fall_back_to_every_edge(self):
        self.part()
        self.w.set_filter("edge")
        self.tap(10, 5)
        p = self.open("extend_sheet")
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.value("edges"), [])
        self.tap(0, 5)
        self.area(p, 250)
        self.click(p.edge_step.more)
        draft = p.edge_step.options_dialog
        self.choose(draft.rule, "Connected")
        self.click(p.input_rows.rows["end_plane"].pick)
        self.click(draft.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.active, "end_plane")
        self.assertEqual(p.edge_rule.currentData(), "Single")
        self.assertTrue(p.collector.directions.isHidden())
        self.click(p.edge_step.target)
        self.area(p, 250)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_hole_rejects_curved_rim_without_losing_straight_side_or_outer_loop(self):
        hole = Part.Face(Part.Wire(Part.makeCircle(2, Vector(10, 5, 0))))
        self.part(Part.makePlane(20, 10).cut(hole))
        p = self.open("extend_sheet")
        self.assertFalse(p.ok.isEnabled())
        self.tap(0, 5)
        self.area(p, 250 - 4 * pi)
        valid = p.change
        self.tap(10, 7)
        self.assertIs(p.change, valid)
        self.assertIn("straight boundary", self.w.prompt.text())
        self.click(p.edge_step.clear)
        self.rule("Loop")
        self.tap(5, 5)
        self.tap(0, 5)
        self.area(p, 500 - 4 * pi)
        self.assertEqual(len(p.value("edges")), 4)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_stale_rule_and_review_cannot_add_a_valid_second_side(self):
        self.part()
        p = self.open("extend_sheet")
        self.tap(0, 5)
        self.choose(p.fields["extension_output"], "Strip only")
        self.area(p, 50)
        self.click(self.w.intent.result)
        self.assertIn(self.owner, self.w.scene_ids)
        self.assertFalse(self.w.view.selection_marks)
        proposal = p.change
        self.tap(20, 5)
        self.assertIs(p.change, proposal)
        self.click(self.w.intent.result)
        self.click(p.edge_step.more)
        draft = p.edge_step.options_dialog
        self.choose(draft.rule, "Connected")
        self.tap(20, 5)
        self.area(p, 100)
        self.click(draft.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.edge_rule.currentData(), "Single")
        self.assertEqual(len(p.value("edges")), 2)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_tangent_angle_changes_exact_area_for_a_shallow_corner(self):
        points = [(0, 0), (10, 0), (20, 1), (20, 10), (0, 10), (0, 0)]
        self.part(Part.Face(Part.makePolygon([Vector(x, y, 0) for x, y in points])))
        p = self.open("extend_sheet")
        # The second edge turns through atan(1/10), just over 5.71 degrees.
        for degrees, extra in ((.5, 0), (6, hypot(10, 1))):
            self.rule("Tangent", degrees)
            self.tap(5, 0)
            self.area(p, 195 + (10 + extra) * 5)
            self.assertEqual(len(p.value("edges")), 2 if extra else 1)
            self.click(p.edge_step.clear)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_face_and_whole_body_growth_only_use_free_sides(self):
        self.part()
        p = self.open("extend_sheet")
        for rule in ("Face edges", "Perimeter", "Outer edges of faces", "Body edges", "Feature"):
            self.rule(rule)
            face = rule not in ("Body edges", "Feature")
            self.tap(5 if face else 0, 5)
            self.area(p, 350 if face else 500)
            if rule == "Outer edges of faces":
                self.tap(15, 5)
                self.area(p, 500)
            self.assertNotIn("Edge3", p.collector.chosen)
            self.click(p.edge_step.clear)
        self.rule("Chain")
        self.tap(5, 5)
        self.tap(0, 5)
        self.tap(10, 5)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.collector.first, "Edge1")
        self.tap(5, 10)
        self.area(p, 300)
        valid = p.change
        self.click(self.w.intent.reverse)  # The other route crosses the seam.
        self.assertIs(p.change, valid)
        self.assertFalse(p.collector.reversed)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_plane_offset_and_strip_review_cannot_lose_a_good_selection(self):
        self.part()
        p = self.open("extend_sheet")
        self.tap(20, 5)
        self.choose(p.fields["end_plane"], "ABS.YZ")
        p.fields["limit_offset"].setText("26 mm")
        self.pump()
        self.area(p, 260)
        valid = p.change
        for x, y in ((5, 0), (0, 5)):
            self.tap(x, y)
            self.assertIs(p.change, valid)
            self.assertIn("end plane", self.w.prompt.text())
        self.choose(p.fields["extension_output"], "Strip only")
        self.area(p, 60)
        self.click(self.w.intent.result)
        self.assertIn(self.owner, self.w.scene_ids)
        self.assertIn(p.change.uid, self.w.scene_ids)
        self.assertFalse(self.w.view.selection_marks)
        self.assertTrue(p.collector.directions.isHidden())
        valid = p.change
        self.tap(5, 0)
        self.tap(20, 5, shift=True)
        self.assertIs(p.change, valid)
        self.click(self.w.intent.result)
        self.assertEqual(self.w.view.selection_marks, ((self.owner, "seed", (), (6,)),))
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_joined_edit_restores_consumed_parent_and_undo_restores_saved_side(self):
        self.part(Part.makePlane(20, 10))
        self.w.set_filter("edge")
        self.tap(0, 5)
        p = self.open("extend_sheet")
        self.area(p, 250)
        uid = p.change.uid
        self.click(p.ok)
        self.assertNotIn(self.owner, self.d.active.outputs)
        self.assertEqual(self.reopen(uid)["edges"], [["U min"]])
        before = self.state()
        p = self.open("edit")
        self.assertIn(self.owner, self.w.scene_ids)
        self.assertNotIn(uid, self.w.scene_ids)
        self.click(p.edge_step.target)
        self.click(p.edge_step.clear)
        self.tap(20, 5)
        self.assertEqual(p.value("edges"), [["U max"]])
        self.assertEqual(p.dimensions.segments["distance"][:2], ((20, 5, 0), (25, 5, 0)))
        self.click(p.ok)
        self.assertEqual(self.d.depth, before[1] + 1)
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.XMax, 25)
        self.d.undo()
        self.assertEqual(self.state(), before)
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.XMin, -5)
