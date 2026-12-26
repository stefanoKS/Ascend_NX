"""Interactive Bridge Curve controls, picked edges and expressions in the 3D task."""

import unittest
from math import dist, sqrt, pi

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from ui.view import ISO
from verification.actions import roundtrip, undo_redo
from . import test_panels, test_studio_ui


class BridgeUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_panels.Panels.setUp
    tearDown = test_panels.Panels.tearDown
    click = test_panels.Panels.click
    tap = test_panels.Panels.tap
    task = test_panels.Panels.task
    commit = test_panels.Panels.commit
    edit = test_panels.Panels.edit
    drag = test_studio_ui.StudioUI.drag

    def arcs(self):
        a = self.d.create("curve_arc", "A", radius=5, start=-90, end=0)
        b = self.d.create("curve_arc", "B", radius=3, x=4, y=10, start=0, end=90)
        self.w.sync()
        self.w.view.scale = 15
        return a, b

    def test_sliders_named_dimensions_and_grips(self):
        a, b = self.arcs()
        before = self.d.state()
        p = self.task("bridge", source=a, second=b)
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("sampled min R", p.feedback.text())
        self.assertLessEqual(p.scroll.widget().width(), p.scroll.viewport().width())
        self.assertEqual(set(p.handles.ends), {"influence", "end_influence"})
        anchor, pole, _ = p.handles.ends["influence"]
        tip = tuple(2 * x - y for x, y in zip(pole, anchor))
        self.drag(pole, tip)
        self.assertAlmostEqual(float(p.value("influence")), 2, delta=0.05)
        slider = p.station_sliders["finish_pct"]
        QTest.keyClick(slider, Qt.Key_PageUp)
        self.assertEqual(float(p.value("finish_pct")), 5)
        p.dimensions.boxes["begin_pct"][1].setText("Along = 50")
        self.assertFalse(p.station_sliders["begin_pct"].isEnabled())
        p.set_value("end_continuity", "G2")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(before, self.d.state())
        uid = self.commit(p)
        e = self.d.active.shapes[uid]
        self.assertLess(dist(e.valueAt(0), (5 / sqrt(2), -5 / sqrt(2), 0)), 1e-6)
        self.assertAlmostEqual(e.curvatureAt(1), 1 / 3)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(p.value("begin_pct"), "Along")
        self.assertEqual(p.station_sliders["begin_pct"].value(), 500)
        p.set_value("begin_pct", "20 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.handles.ends)
        p.set_value("begin_pct", 25)
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        roundtrip(self.d)

    def test_pick_solid_edge_change_midpoint_and_cancel(self):
        u = self.d.create("block", "Anchor", length=50, width=15, height=10)
        b = self.d.create("curve_line", "Right", x=70, y=20, z=10, x2=85, y2=20, z2=10)
        self.w.sync()
        self.w.view.orient(ISO)
        self.w.view.scale = 5
        p = self.task("bridge", second=b)
        self.click(p.curve_buttons["source"])
        self.tap((27, 0, 10))
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["source"], u)
        key = p.proposed["source_key"]
        self.assertTrue(key)
        p.set_value("begin_pct", 50)
        p.set_value("shape_control", "Depth and skew")
        p.set_value("parameter", 50)
        p.dimensions.boxes["depth"][1].setText("8 mm")
        self.assertTrue(p.change, p.feedback.text())
        uid = self.commit(p)
        self.assertLess(dist(self.d.active.shapes[uid].valueAt(0.5), (47.5, 10, 18)), 1e-6)
        before = self.d.state()
        p = self.edit(uid)
        self.assertEqual(p.proposed["source_key"], key)
        p.set_value("shape_control", "Through point")
        self.assertNotIn("depth", p.proposed)
        self.assertFalse(p.ok.isEnabled())
        p.set_value("origin", "ABS.O")
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        self.assertFalse(p.handles.isVisible())
        self.assertEqual(before, self.d.state())
        roundtrip(self.d)

    def test_reference_ends_conic_recovery_and_legacy(self):
        a, b = self.arcs()
        uid = self.d.create("bridge", "Earlier", source=a, second=b, continuity="G2")
        pt = self.d.add("point", "East", xyz=(10, 0, 0))
        north = self.d.add("point", "North", xyz=(0, 10, 0))
        self.w.sync()
        old = self.d.active.shapes[uid].Length
        p = self.edit(uid)
        self.assertEqual(p.value("end_continuity"), "Same")
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[uid].Length, old)
        for key, value in dict(
            start_type="Point",
            end_type="Point",
            continuity="G1",
            shape_control="Conic",
        ).items():
            self.assertTrue(p.set_value(key, value), key)
        for ref in (pt, north, "ABS.Y", "ABS.X"):
            self.w.select(ref)
        self.assertEqual(p.value("start_ref"), pt)
        self.assertEqual(p.value("end_ref"), north)
        self.assertEqual(p.value("axis"), "ABS.Y")
        self.assertEqual(p.value("axis2"), "ABS.X")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("flip_end", True)
        self.assertTrue(p.change, p.feedback.text())
        self.assertFalse(p.handles.ends)
        self.assertNotIn("source", p.proposed)
        self.assertNotIn("influence", p.proposed)
        p.dimensions.boxes["ratio"][1].setText(str(sqrt(2) - 1))
        before = self.d.state()
        self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 5 * pi, places=6)
        undo_redo(self.d, before)
        roundtrip(self.d)
