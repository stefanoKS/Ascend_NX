"""B0 wall options through the real offscreen work-part commands and viewport."""

from math import radians
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.cad_values import bounds
from core.design import index, packed_shape
from verification.actions import undo_redo
from . import test_window
from .test_nx_walls import at, reopen, rounded, slope


class WallPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_window.WallWorkflow.setUp
    tearDown = test_window.WallWorkflow.tearDown
    task = test_window.WallWorkflow.task
    click = test_window.WallWorkflow.click
    point = test_window.WallWorkflow.point
    type_callout = test_window.WallWorkflow.type_callout

    def preview(self, t):
        self.assertTrue(t.change, t.feedback.text())
        return t.change.model.parts[self.d.target].shapes[t.change.uid]

    def test_first_opening_switches_solid_and_closed_body_pick(self):
        d = self.d
        extra = d.create("block", "Other", x=50, length=20, width=20, height=15)
        self.w.sync()
        self.w.select(self.block)
        state = d.state()
        t = self.task("Shell")
        self.assertEqual(t.fields["closed"].currentText(), "Open")
        self.click(t.pick_faces)
        self.w.select(extra + ":Face6")
        self.assertEqual(t.value("target"), extra)
        self.assertEqual(t.value("face"), ["Top"])
        self.assertAlmostEqual(self.preview(t).Volume, 6000 - 16 * 16 * 13)
        t.set_value("closed", True)
        self.assertTrue(t.pick_body.isVisible())
        self.click(t.pick_body)
        self.w.select(self.block)
        self.assertEqual(t.value("target"), self.block)
        self.assertEqual(t.proposed["face"], [])
        self.assertAlmostEqual(self.preview(t).Volume, 12000 - 36 * 26 * 6)
        self.click(t.cancel)
        self.assertEqual(state, d.state())

    def test_linked_thickness_set_view_edit_apply_and_reopen(self):
        d = self.d
        before = d.state()
        t = self.task("Shell")
        t.add_local("Right")
        t.local.group.setCurrentIndex(1)
        t.add_local("Left")
        self.type_callout("wall2_thickness", "Side = 3 mm")
        self.assertEqual(t.dimensions.boxes["wall1_thickness"][1].text(), "Side = 3 mm")
        self.assertEqual(t.proposed["overrides"][0]["thickness"], "Side")
        self.assertEqual(t.proposed["overrides"][1]["thickness"], "Side")
        self.assertAlmostEqual(self.preview(t).Volume, 12000 - 34 * 26 * 8)
        self.assertEqual(d.state(), before)
        uid = t.change.uid
        self.click(t.apply)
        self.assertEqual(d.meta["parameters"]["Side"], ["length", "3 mm"])
        self.click(t.cancel)
        undo_redo(d, before)
        self.w.sync()
        self.w.select(uid)
        t = self.task("edit")
        self.assertEqual(t.value("overrides")[1]["set_owner"], "Right")
        t.local.rows[0][1]["thickness"].setText("4 mm")
        self.assertEqual(t.value("overrides")[1]["thickness"], "4 mm")
        self.assertAlmostEqual(self.preview(t).Volume, 12000 - 32 * 26 * 8)
        t.local.remove("Right")
        self.assertNotIn("set_owner", t.value("overrides")[0])
        self.click(t.cancel)
        reopen(self, d, lambda other: self.assertAlmostEqual(
            other.active.shapes[uid].Volume, 12000 - 34 * 26 * 8))

    def test_local_grip_switch_visible_fields_and_formulas(self):
        t = self.task("Shell")
        t.add_local("Right")
        t.grip.setCurrentIndex(t.grip.findData("Right"))
        self.w.view.adjusted.emit(3.0)
        self.assertEqual(t.value("overrides")[0]["thickness"], "3")
        self.assertEqual(t.value("thickness"), 2)
        self.assertAlmostEqual(self.preview(t).Volume, 12000 - 35 * 26 * 8)
        t.show_dims.setChecked(False)
        self.assertIsNone(self.w.view.handle)
        t.show_dims.setChecked(True)
        self.assertIsNotNone(self.w.view.handle)
        t.local.rows[0][1]["thickness"].setText("1 mm + 2 mm")
        self.w.view.adjusted.emit(5.0)
        self.assertEqual(t.value("overrides")[0]["thickness"], "1 mm + 2 mm")

    def test_preselected_edge_infers_wall_and_angle_leader(self):
        self.w.select(self.block + ":Edge2")
        t = self.task("Draft Faces")
        self.assertEqual(t.value("reference"), "Edge")
        self.assertEqual(t.value("direction"), "ABS.Z")
        self.assertEqual(t.value("face"), ["Left"])
        self.assertAlmostEqual(self.preview(t).Volume, 12000 + 1500 * slope(3))
        self.click(t.fields["stations"].new)
        self.type_callout("station1_angle", "8 deg")
        self.assertAlmostEqual(self.preview(t).Volume, 12000 + 750 * (slope(3) + slope(8)))
        self.assertEqual(t.proposed["stations"][0]["angle"], "8 deg")

    def test_shell_handle_drag_reverse_and_cancel(self):
        state = self.d.state()
        t = self.task("Shell")
        view = self.w.view
        view.repaint()
        self.app.processEvents()
        grip = view.handle
        self.assertEqual(grip.kind, "translate")
        start = grip.knob.toPoint()
        end = (grip.knob + grip._per_mm).toPoint()
        QTest.mousePress(view, Qt.LeftButton, pos=start)
        QTest.mouseMove(view, end)
        QTest.mouseRelease(view, Qt.LeftButton, pos=end)
        self.app.processEvents()
        thickness = float(t.value("thickness"))
        self.assertAlmostEqual(thickness, 3, delta=.2)
        self.assertLess(self.preview(t).Volume, 12000)
        view.repaint()
        self.app.processEvents()
        QTest.mouseDClick(view, Qt.LeftButton, pos=view.handle.knob.toPoint())
        self.app.processEvents()
        self.assertTrue(t.value("outward"))
        self.assertAlmostEqual(bounds(self.preview(t)).XMax, 40 + thickness)
        t.set_value("tolerance", "4 mm")
        self.assertFalse(t.ok.isEnabled())
        self.assertIsNone(t.change)
        self.click(t.cancel)
        self.assertEqual(state, self.d.state())
        self.assertIsNone(view.handle)

    def test_tangent_modes_and_stale_picks(self):
        d = self.d
        uid = d.create("imported", "Round", brep=packed_shape(rounded()))
        self.w.sync()
        self.w.select(uid)
        t = self.task("Shell")
        self.assertTrue(t.fields["tangent_edges"].isVisible())
        t.set_value("tangent_edges", "Extend tangent face")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("outward", True)
        self.assertAlmostEqual(bounds(self.preview(t)).ZMax, 10)
        t.set_value("tangent_edges", "Extend shelf face")
        self.assertAlmostEqual(bounds(self.preview(t)).ZMax, 12)
        t.set_value("target", self.block)
        t.set_value("closed", True)
        self.assertNotIn("tangent_edges", t.proposed)
        self.assertNotIn("patches", t.proposed)
        self.click(t.cancel)
        self.w.select(uid)
        t = self.task("Draft Faces")
        t.set_value("reference", "Tangent to Face")
        self.assertFalse(t.fields["parting"].isVisible())
        self.assertEqual(len(self.preview(t).Faces), 7)
        self.w.view.adjusted.emit(radians(6))
        self.assertAlmostEqual(float(t.value("angle")), 6)
        self.assertLess(self.preview(t).Volume, d.active.shapes[uid].Volume)

    def test_station_point_pick_declarations_and_cancel_bad_edit(self):
        d = self.d
        point = d.add("point", "Gate", xyz=(40, 15, 0))
        self.w.sync()
        self.w.select(self.block)
        before = d.state()
        t = self.task("Draft Faces")
        t.set_value("reference", "Edge")
        t.set_value("direction", "ABS.Z")
        t.set_value("edge_seed", at(d.active.shapes[self.block], (40, 15, 0)))
        stations = t.fields["stations"]
        self.click(stations.pick)
        self.w.select(point)
        self.assertEqual(t.proposed["point_refs"], [point])
        stations.rows[0][-1].setText("Peak = 7 deg")
        self.click(stations.new)
        self.assertFalse(t.ok.isEnabled())
        stations.rows[1][1].setCurrentIndex(1)
        stations.rows[1][2].setText("Station = 6 mm")
        self.assertTrue(self.preview(t).isValid())
        self.assertEqual(d.state(), before)
        uid = t.change.uid
        self.click(t.ok)
        undo_redo(d, before)
        args = index(d.design[d.target]["features"])[uid]["args"]
        self.assertEqual(args["stations"][0]["angle"], "Peak")
        self.assertEqual(args["stations"][1]["location"], "Station")
        self.w.sync()
        self.w.select(uid)
        before = d.state()
        t = self.task("edit")
        self.assertEqual(t.value("stations"), args["stations"])
        t.fields["stations"].rows[1][2].setText("50 mm")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("reference", "Plane")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertNotIn("point_refs", t.proposed)
        self.assertNotIn("stations", t.proposed)
        self.click(t.cancel)
        self.assertEqual(before, d.state())
        reopen(self, d, lambda other: self.assertAlmostEqual(
            other.active.shapes[uid].Volume, d.active.shapes[uid].Volume))

    def test_picked_parting_face_and_signed_ledge(self):
        t = self.task("Draft Faces")
        t.set_value("reference", "Stationary and Parting")
        self.click(t.pick_parting)
        self.point((18, 12, 10))
        self.assertEqual(t.value("end_plane"), self.block + ".Top")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("parting_offset", "BreakHeight = -5 mm")
        self.assertAlmostEqual(self.preview(t).Volume, 12000 - 1125 * slope(3))
        t.set_value("reverse_side", True)
        self.assertAlmostEqual(self.preview(t).Volume, 12000 + 375 * slope(3))
        t.set_value("angle_tolerance", "4 deg")
        self.assertFalse(t.ok.isEnabled())
        self.click(t.cancel)
        self.assertNotIn("BreakHeight", self.d.meta["parameters"])

    def test_local_stationary_plane_and_linked_angle_set(self):
        d = self.d
        t = self.task("Draft Faces")
        t.add_local("Right")
        t.local.group.setCurrentIndex(1)
        t.add_local("Left")
        t.local.rows[0][1]["angle"].setText("Slope = 5 deg")
        plane = t.local.stationary["Left"]
        plane.setCurrentIndex(plane.findData(self.block + ".Top"))
        self.assertEqual(t.proposed["point_refs"], [self.block + ".Top"])
        shape = self.preview(t)
        self.assertAlmostEqual(shape.Volume, 12000)
        self.assertAlmostEqual(bounds(shape).XMin, -10 * slope(5))
        self.assertAlmostEqual(t.locations["wall2_angle"][0][2], 10)
        uid = t.change.uid
        self.click(t.ok)
        d.revise(self.block, height=12)
        self.assertAlmostEqual(bounds(d.active.shapes[uid]).XMin, -12 * slope(5))
        self.w.sync()
        self.w.select(uid)
        t = self.task("edit")
        self.assertEqual(t.local.stationary["Left"].currentData(), self.block + ".Top")
        t.set_value("parting", True)
        self.assertNotIn("point_refs", t.proposed)
        self.assertNotIn("stationary_plane", t.proposed["overrides"][1])
        self.click(t.cancel)
        reopen(self, d, lambda other: self.assertAlmostEqual(
            bounds(other.active.shapes[uid]).XMin, -12 * slope(5)))

    def test_extra_edge_and_face_sets(self):
        t = self.task("Draft Faces")
        t.set_value("direction", "ABS.Z")
        t.set_value("reference", "Edge")
        self.click(t.pick_station)
        self.point((40, 15, 10))
        self.assertEqual(t.value("edge_seed"), at(self.d.active.shapes[self.block], (40, 15, 10)))
        t.add_local("Left")
        self.click(t.pick_more_edges)
        self.w.select(self.block + ":Edge4")
        self.assertEqual(t.value("more_edges"), [at(self.d.active.shapes[self.block], (0, 15, 0))])
        t.local.rows[0][1]["angle"].setText("6")
        self.assertAlmostEqual(self.preview(t).Volume, 12000 + 1500 * (slope(3) - slope(6)))
        self.assertFalse(t.fields["stations"].isVisible())
