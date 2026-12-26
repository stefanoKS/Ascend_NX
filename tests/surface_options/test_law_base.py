"""Law Extension from an actual base pick through editing the native feature."""

from math import hypot, pi
from pathlib import Path
from tempfile import TemporaryDirectory

import Part
from FreeCAD import Vector
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.design import index, packed_shape
from core.frames import ABS
from core.model import Document
from tests.command_windows.test_host import WindowCase
from .test_thicken_options import body


class LawBase(WindowCase):
    def part(self, shape=None):
        self.w.resize(1400, 850)
        self.owner = body(self.d, shape if shape is not None else Part.makePlane(20, 10))
        self.w.sync()
        self.w.select(self.owner)
        self.w.view.orient(ABS)
        self.pump()
        self.before = self.state()

    def state(self):
        return self.d.state(), self.d.depth

    def tap(self, xyz, name=None, shift=False):
        view = self.w.view
        pos = view.project(xyz).toPoint()
        modifiers = Qt.ShiftModifier if shift else Qt.NoModifier
        QTest.mousePress(view, Qt.LeftButton, modifiers, pos)
        QTest.mouseRelease(view, Qt.LeftButton, modifiers, pos)
        self.pump()
        popup = getattr(self.w, "popup", None)
        if popup and popup.isVisible():
            action = next(a for a in popup.actions() if a.data() == self.owner + ":" + name)
            QTest.mouseClick(popup, Qt.LeftButton, pos=popup.actionGeometry(action).center())
            self.pump()

    def rule(self, key, *, angle=None, boundary=False):
        p = self.w.editor
        self.click(p.law_curve_step.more)
        dialog = p.law_curve_step.options_dialog
        box = dialog.rule
        row = box.findData(key)
        self.assertGreaterEqual(row, 0)
        self.assertFalse(box.itemIcon(row).isNull())
        box.showPopup()
        self.pump()
        view = box.view()
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualRect(view.model().index(row, 0)).center())
        self.pump()
        if angle is not None:
            dialog.modifiers["tangent_angle"].setValue(angle)
        if boundary:
            self.click(dialog.modifiers["boundary_only"])
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(self.w.intent.rule.currentData(), key)

    def shape(self, p):
        self.assertTrue(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def reopen(self, uid):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "extension.FCStd"
        self.d.save(path)
        self.w.replace(Document.open(path))
        self.d = self.w.doc
        self.w.select(uid)
        self.w.view.orient(ABS)
        self.pump()
        return index(self.d.design[self.d.target]["features"])[uid]["args"]

    def test_disconnected_pick_preserves_preview_reverse_and_parent_after_reopen(self):
        self.part()
        p = self.open("law_extension")
        self.click(p.law_curve_step.target)
        self.tap((0, 5, 0))
        marks = ((self.owner, "seed", (), (1,)),)
        self.assertEqual(self.w.view.selection_marks, marks)
        self.assertGreater(p.collector.overlay.points[0][1], p.collector.overlay.points[1][1])
        view = self.w.view
        # A valid selection mark can still be completely obscured by a
        # coincident preview edge. Inspect the actual on-screen stroke.
        pixels = view.grab().toImage()
        at = (view.project((0, 5, 0)) * pixels.devicePixelRatio()).toPoint()
        ink = pixels.pixelColor(at)
        self.assertGreater(ink.red(), 220)
        self.assertLess(ink.green(), 125)
        self.assertAlmostEqual(self.shape(p).Area, 55)
        self.assertEqual(p.dimensions.segments["distance"][:2], ((0, 10, 0), (-3, 10, 0)))
        before = p.change
        self.tap((20, 5, 0))
        self.assertIs(p.change, before)
        self.assertIn("connected", self.w.prompt.text())
        self.assertTrue(p.ok.isEnabled())
        self.assertEqual(self.w.view.selection_marks, marks)
        self.assertEqual(p.value("edges"), [["U min"]])
        self.click(self.w.intent.reverse)
        self.assertFalse(p.value("reverse"))
        self.assertLess(p.collector.overlay.points[0][1], p.collector.overlay.points[1][1])
        self.assertEqual(p.dimensions.segments["distance"][:2], ((0, 0, 0), (-3, 0, 0)))
        self.assertLess(self.shape(p).distToShape(Part.Vertex(-8, 10, 0))[0], 1e-6)
        self.assertGreater(self.shape(p).distToShape(Part.Vertex(-8, 0, 0))[0], 1)
        self.assertEqual(self.before, self.state())
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.d.undo()
        self.assertEqual(self.before, self.state())
        self.d.redo()
        saved = self.reopen(uid)
        self.assertEqual(saved["base_collections"][0]["seed"], "U min")
        self.assertTrue(saved["reverse_base"])
        p = self.open("edit")
        self.assertEqual(self.w.view.selection_marks, marks)
        self.assertTrue(self.w.intent.reverse.isChecked())
        self.assertAlmostEqual(self.shape(p).Area, 55)
        self.click(p.cancel)
        self.d.revise(self.owner, brep=packed_shape(Part.makePlane(20, 12)))
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 66)
        self.assertLess(self.d.active.shapes[uid].distToShape(Part.Vertex(-8, 12, 0))[0], 1e-6)
        valid = self.state()
        with self.assertRaisesRegex(ValueError, "surface side"):
            self.d.revise(self.owner, brep=packed_shape(Part.makeBox(20, 12, 1)))
        self.assertEqual(self.state(), valid)
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 66)

    def test_preselected_edge_hover_redefinition_and_rejected_face(self):
        body(self.d, Part.makePlane(10, 10, Vector(30, 0, 2)))
        self.part()
        self.w.set_filter("edge")
        self.tap((0, 5, 0))
        self.assertEqual(self.w.view.selected, self.owner + ":Edge1")
        p = self.open("law_extension")
        self.assertEqual(p.value("edges"), [["U min"]])
        self.assertAlmostEqual(self.shape(p).Area, 55)
        self.click(p.law_face_step.target)
        changed = p.change
        self.tap((35, 5, 2))
        self.assertIs(p.change, changed)
        self.assertFalse(p.value("supports"))
        self.assertIn("support face", self.w.prompt.text())
        self.click(p.law_curve_step.target)
        self.rule("Connected")
        view = self.w.view
        # The default offscreen desktop can be smaller than the test window.
        # Deliver movement to the view even when its global cursor is clipped.
        for xyz in ((10, 5, 0), (0, 5, 0)):
            local = view.project(xyz)
            self.app.sendEvent(view, QMouseEvent(QEvent.MouseMove, local, view.mapToGlobal(local),
                                                 Qt.NoButton, Qt.NoButton, Qt.NoModifier))
        self.pump()
        self.assertIn((self.owner, "candidate", (), (2, 3, 4)), view.selection_marks)
        self.assertEqual(p.value("edges"), [["U min"]])
        self.tap((0, 5, 0))
        self.assertAlmostEqual(self.shape(p).Area, 330)
        self.assertEqual(len(p.proposed["base_collections"]), 1)
        self.assertEqual(self.w.intent.total.text(), "4 · 60 mm")
        self.click(p.cancel)
        self.assertFalse(view.selection_marks)
        self.assertEqual(self.state(), self.before)

    def test_reverse_partial_chain_and_stale_options_do_not_apply(self):
        self.part()
        p = self.open("law_extension")
        self.tap((0, 5, 0))
        self.rule("Chain")
        self.tap((0, 5, 0))
        self.assertTrue(p.collector.pending_chain)
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        p.apply_now(True)
        self.assertEqual(self.before, self.state())
        self.tap((0, 5, 0))
        self.assertTrue(p.collector.pending_chain)
        self.click(self.w.intent.reverse)
        self.tap((20, 5, 0))
        self.assertEqual(p.value("edges"), [["U min"], ["V max"], ["U max"]])
        self.assertIn((self.owner, "related", (), (4, 3)), self.w.view.selection_marks)
        self.assertAlmostEqual(self.shape(p).Area, 220)
        self.click(self.w.intent.back)
        self.assertEqual(p.value("edges"), [])
        self.click(p.law_curve_step.more)
        options = p.law_curve_step.options_dialog
        options.rule.setCurrentIndex(options.rule.findData("Connected"))
        self.click(p.law_face_step.target)
        self.click(options.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.edge_rule.currentData(), "Chain")
        self.assertIs(self.w.intent.source_row(), p.law_face_step)
        self.click(p.cancel)
        self.assertFalse(self.w.view.selection_marks)
        self.assertEqual(self.before, self.state())
        self.click(self.open("thicken").cancel)
        self.assertEqual(self.before, self.state())

    def test_sheet_boundary_member_removal_and_joined_parent_edit(self):
        self.part()
        p = self.open("law_extension")
        self.rule("Connected", boundary=True)
        self.tap((0, 5, 0))
        self.assertTrue(p.proposed["base_collections"][0]["boundary_only"])
        self.assertAlmostEqual(self.shape(p).Area, 330)
        self.tap((20, 5, 0), shift=True)
        self.assertEqual([r["rule"] for r in p.proposed["base_collections"]], ["Single"] * 3)
        self.assertAlmostEqual(self.shape(p).Area, 275)
        self.click(p.law_curve_step.clear)
        self.rule("Single")
        self.tap((0, 5, 0))
        p.set_value("join_source", True)
        self.assertAlmostEqual(self.shape(p).Area, 255)
        self.assertIn(self.owner, self.w.scene_ids)
        self.click(self.w.intent.result)
        uid = p.change.uid
        self.assertNotIn(self.owner, self.w.scene_ids)
        self.assertFalse(p.accepts_pick(uid + ":Edge1"))
        self.click(p.ok)
        self.reopen(uid)
        self.assertNotIn(self.owner, self.w.scene_ids)
        initial = self.state()
        p = self.open("edit")
        self.assertIn(self.owner, self.w.scene_ids)
        self.click(p.law_curve_step.clear)
        self.assertIn(self.owner, self.w.scene_ids)
        self.tap((10, 10, 0))
        self.assertEqual(p.value("edges"), [["V max"]])
        self.assertAlmostEqual(self.shape(p).Area, 310)
        self.click(p.cancel)
        self.assertEqual(initial, self.state())
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 255)

    def test_face_loop_picks_top_bore_without_growing_outer_perimeter(self):
        self.part(Part.makeBox(20, 10, 5).cut(Part.makeCylinder(2, 5, Vector(10, 5, 0))))
        p = self.open("law_extension")
        p.set_value("reference", "Vector")
        p.set_value("length_law", "Constant")
        self.rule("Loop")
        self.tap((6, 5, 5), "Face3")
        self.assertIn((self.owner, "candidate", (3,), ()), self.w.view.selection_marks)
        self.tap((12, 5, 5), "Edge14")
        self.assertTrue(p.collector.pending_chain)
        self.assertFalse(p.ok.isEnabled())
        self.tap((12, 5, 5), "Edge10")
        self.assertAlmostEqual(self.shape(p).Area, 12 * pi, places=5)
        self.assertEqual(p.proposed["base_collections"][0]["face"], "Top")
        self.assertEqual(self.w.view.selection_marks, ((self.owner, "seed", (), (10,)),))
        self.click(self.w.intent.back)
        self.rule("Perimeter")
        self.tap((6, 5, 5), "Face3")
        self.assertAlmostEqual(self.shape(p).Area, 180)
        self.assertEqual(set(p.collector.chosen), {"Edge2", "Edge7", "Edge8", "Edge9"})
        self.click(p.cancel)
        self.assertEqual(self.before, self.state())

    def test_tangent_replays_saved_angle_and_rejects_a_new_branch(self):
        def line(y):
            return Part.makePolygon([Vector(), Vector(10, 0, 0), Vector(20, y, 0), Vector(20, 9, 0)])

        self.part(line(.5))
        p = self.open("law_extension")
        p.set_value("length_law", "Constant")
        self.rule("Tangent", angle=3)
        self.tap((5, 0, 0))
        self.assertAlmostEqual(self.shape(p).Area, 3 * (10 + hypot(10, .5)))
        self.assertIn((self.owner, "related", (), (2,)), self.w.view.selection_marks)
        uid = p.change.uid
        self.click(p.ok)
        saved = self.reopen(uid)
        self.assertEqual(saved["base_collections"][0]["angle_deg"], 3)
        p = self.open("edit")
        self.assertEqual(self.w.intent.rule.currentData(), "Tangent")
        self.assertEqual(p.collector.selection_options()[0][-1], 3)
        self.click(p.cancel)
        self.d.revise(self.owner, brep=packed_shape(line(1)))
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 30)
        before = self.state()
        fork = Part.makeCompound([line(.5), Part.makeLine(Vector(10, 0, 0), Vector(20, -.5, 0))])
        with self.assertRaisesRegex(ValueError, "Branch"):
            self.d.revise(self.owner, brep=packed_shape(fork))
        self.assertEqual(before, self.state())
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 30)

    def test_clearing_selected_curve_edges_never_falls_back_to_the_whole_path(self):
        self.part(Part.makePolygon([Vector(), Vector(8, 0, 0), Vector(8, 12, 0)]))
        p = self.open("law_extension")
        self.tap((4, 0, 0))
        self.assertAlmostEqual(self.shape(p).Area, 44)
        p.fields["edges"].clear()
        self.assertFalse(p.value("target"))
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.change)
        self.rule("Feature")
        self.tap((4, 0, 0))
        self.assertAlmostEqual(self.shape(p).Area, 110)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)
