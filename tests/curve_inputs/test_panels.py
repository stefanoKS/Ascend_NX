"""Qt picks, named values, cancellation, edit and regeneration in a single workspace."""

from math import pi, sqrt, dist
import unittest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.design import index
from core.frames import ABS
from modeling.curves import endpoint
from verification.actions import undo_redo, roundtrip
from ui.window import Window


class Panels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.resize(1440, 900)
        self.w.show()
        self.w.view.orient(ABS)
        self.app.processEvents()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self, op, **fields):
        self.w.command(op)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for key, value in fields.items():
            self.assertTrue(p.set_value(key, value), key)
        return p

    def click(self, button):
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def tap(self, xyz):
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project(xyz).toPoint())
        self.app.processEvents()
        menu = getattr(self.w, "popup", None)
        if menu and menu.isVisible():
            first = next(a for a in menu.actions() if not a.isSeparator())
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
            self.app.processEvents()

    def commit(self, p):
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def edit(self, uid):
        self.w.select(uid)
        return self.task("edit")

    def test_axis_limits_and_direct_dimensions(self):
        stop = self.d.add("plane", "End", mode="offset", plane="ABS.YZ", distance=12)
        self.w.sync()
        before = self.d.state()
        p = self.task(
            "curve_line", method="At angle", angle=30, end_limit="Until plane", end_plane=stop
        )
        self.assertTrue(p.change, p.feedback.text())
        self.assertNotIn("length", p.proposed)
        self.assertIn("angle", p.dimensions.segments)
        p.dimensions.boxes["angle"][1].setText("Turn = 60 deg")
        p.dimensions.boxes["limit_offset"][1].setText("3 mm")
        self.assertEqual(self.d.state(), before)
        self.assertTrue(p.change, p.feedback.text())
        u = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[u].Length, 27)
        undo_redo(self.d, before)
        self.w.sync()
        edit = self.edit(u)
        self.assertEqual(edit.value("angle"), "Turn")
        edit.set_value("end_plane", "ABS.XY")
        self.assertFalse(edit.ok.isEnabled())
        edit.set_value("end_plane", stop)
        edit.set_value("end_limit", "Original")
        self.assertIn("length", edit.dimensions.segments)
        self.click(edit.cancel)
        self.assertAlmostEqual(self.d.active.shapes[u].Length, 27)

    def test_coordinates_follow_frame_when_limits_shift(self):
        frame = self.d.add("csys", "Rotated", offset=(5, 6, 7), angles=(0, 0, 90))
        self.w.sync()
        p = self.task(
            "curve_line",
            frame=frame,
            x=2,
            x2=12,
            z2=0,
            reverse=True,
            start_limit="Offset",
            start_offset=2,
        )
        self.assertTrue(p.change, p.feedback.text())
        dims = p.dimensions.segments
        self.assertLess(dist(dims["x"][0], (5, 8, 7)), 1e-6)
        self.assertLess(dist(dims["x2"][0], (5, 18, 7)), 1e-6)
        self.assertLess(dist(dims["start_offset"][0], (5, 16, 7)), 1e-6)
        u = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[u].Length, 8)

    def test_point_datums_and_reopen(self):
        refs = [
            self.d.add("point", name, xyz=pt)
            for name, pt in zip(["A", "B", "C"], [(10, 0, 0), (0, 10, 0), (-10, 0, 0)])
        ]
        self.w.sync()
        p = self.task("curve_arc", method="Three points")
        for key, uid in zip(("start_ref", "origin", "end_ref"), refs):
            self.w.select(uid)
            self.assertEqual(p.value(key), uid)
        self.assertEqual(p.dimensions.segments, {})
        u = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[u].Length, 10 * pi)
        self.d.edit(refs[1], xyz=(0, 20, 0))
        self.assertAlmostEqual(self.d.active.shapes[u].Curve.Radius, 12.5)
        self.w.sync()
        e = self.edit(u)
        self.assertEqual(e.value("origin"), refs[1])
        e.set_value("origin", refs[0])
        self.assertFalse(e.ok.isEnabled())
        self.click(e.cancel)
        roundtrip(self.d)

    def test_place_three_points_from_view(self):
        p = self.task("curve_circle", method="Three points")
        self.click(p.curve_buttons["start_ref"])
        v = self.w.view
        v.scale = 5
        for key, pt in zip(
            ("start_ref", "origin", "end_ref"), [(20, 0, 0), (0, 20, 0), (-20, 0, 0)]
        ):
            self.assertEqual(p.pick_curve_point, key)
            self.tap(pt)
        self.assertEqual(p.pick_curve_point, "")
        uid = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Curve.Radius, 20, delta=0.3)

    def test_signed_elliptic_limits(self):
        p = self.task("ellipse", major=10, minor=4, trim=True)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(set(p.dimensions.segments), {"major", "minor", "rotation", "start", "end"})
        p.dimensions.boxes["rotation"][1].setText("Tilt = 90 deg")
        p.dimensions.boxes["end"][1].setText("Stop = -90 deg")
        uid = self.commit(p)
        e = self.d.active.shapes[uid]
        self.assertLess(dist(endpoint(e)[0], (0, 10, 0)), 1e-7)
        self.assertLess(dist(endpoint(e, True)[0], (4, 0, 0)), 1e-7)
        edit = self.edit(uid)
        self.assertEqual(edit.value("end"), "Stop")
        edit.set_value("trim", False)
        self.assertNotIn("end", edit.proposed)
        self.assertNotIn("end", edit.dimensions.segments)
        self.commit(edit)
        self.assertTrue(self.d.active.shapes[uid].isClosed())

    def test_tangent_pair_and_live_radius(self):
        a = self.d.create("curve_line", "Base", x2=10, z2=0)
        b = self.d.create("curve_line", "Wall", x=10, x2=10, y2=10, z2=0)
        self.w.sync()
        self.w.select(a)
        p = self.task("curve_arc", method="Two tangents", radius=2)
        self.assertEqual(p.value("source"), a)
        self.w.select(b)
        self.assertTrue(p.change, p.feedback.text())
        p.set_value("size_by", "Diameter")
        p.set_value("diameter", 6)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(list(p.dimensions.segments), ["diameter"])
        p.dimensions.boxes["diameter"][1].setText("Tool = 8 mm")
        u = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[u].Length, 2 * pi)
        edit = self.edit(u)
        self.assertEqual(edit.value("second"), b)
        self.assertEqual(edit.value("diameter"), "Tool")
        self.assertNotIn("radius", edit.proposed)
        self.click(edit.cancel)

    def test_common_tangent_reselect(self):
        a = self.d.create("curve_circle", "Pulley", radius=3)
        b = self.d.create("curve_circle", "Idler", radius=3, x=10)
        self.w.sync()
        p = self.task("curve_line", method="Common tangent")
        self.w.select(a)
        self.w.select(b)
        self.assertTrue(p.change, p.feedback.text())
        self.assertNotIn("start_ref", p.proposed)
        p.set_value("crossed", True)
        uid = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 8)
        edit = self.edit(uid)
        edit.set_value("method", "Two points")
        self.assertNotIn("source", edit.proposed)
        self.assertNotIn("second", edit.proposed)
        self.click(edit.cancel)

    def test_live_edge_token(self):
        shaft = self.d.create("cylinder", "Shaft", diameter=30, height=10)
        self.w.sync()
        view = self.w.view
        view.orient(ABS)
        view.scale = 6
        p = self.task("curve_line", method="Tangent to circle", x=30, z=10)
        self.click(p.curve_buttons["source"])
        self.tap((0, 15, 10))
        self.assertTrue(p.change, p.feedback.text())
        u = self.commit(p)
        data = index(self.d.design[self.d.target]["features"])[u]["args"]
        self.assertEqual(data["source"], shaft)
        self.assertTrue(data["source_key"])
        self.assertAlmostEqual(self.d.active.shapes[u].Length, sqrt(675))
        edit = self.edit(u)
        self.assertTrue(edit.change, edit.feedback.text())
        self.assertEqual(edit.proposed["source_key"], data["source_key"])
        self.click(edit.cancel)
