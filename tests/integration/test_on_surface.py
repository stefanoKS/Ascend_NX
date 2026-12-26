"""C014, C024 and C029 · picks use the true face and survive radius changes."""

import math
import tempfile
import unittest
from pathlib import Path

import FreeCAD  # noqa: F401  Load the embedded runtime.
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from core.frames import ABS
from ui.window import Window


class OnFace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_cylinder_projection_geodesic_spline_arc_offset_edit_and_save(self):
        d = self.d
        c = d.create("cylinder", "Support", diameter=20, height=30)
        face = "Unique Cylinder"
        curve = d.create("curve_on_surface", "Across barrel", target=c, face=face)
        original = d.active.shapes[curve].Length
        self.assertAlmostEqual(original, math.hypot(18, 6 * math.pi), places=5)
        offset = d.create(
            "offset_in_face", "Along face", source=curve, target=c, face=face, distance=2
        )
        self.assertAlmostEqual(d.active.shapes[offset].Length, original, places=5)

        def point(key):
            e = d.active.shapes[key].Edges[0]
            return e.valueAt((e.FirstParameter + e.LastParameter) / 2)

        first = point(offset)
        d.revise(offset, reverse=True)
        self.assertGreater((point(offset) - first).Length, 3.9)
        d.revise(c, diameter=24)
        self.assertAlmostEqual(
            d.active.shapes[curve].Length, math.hypot(18, 7.2 * math.pi), places=5
        )
        for name in ("Projection", "Spline", "Circle", "Arc"):
            uid = d.create("curve_on_surface", name, target=c, face=face, curve_type=name)
            shape = d.active.shapes[uid]
            for p in shape.Edges[0].discretize(Number=30):
                self.assertAlmostEqual(math.hypot(p.x, p.y), 12.0, places=5)
            if name == "Projection":
                self.assertGreater(shape.Length, d.active.shapes[curve].Length)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "develop.FCStd"
            d.save(path)
            other = Document.open(path)
            try:
                self.assertEqual(other.state(), d.state())
                self.assertAlmostEqual(
                    other.active.shapes[offset].Length, d.active.shapes[offset].Length
                )
            finally:
                other.close()

    def test_short_seam_wrap_unwrap_and_trim_guard(self):
        d = self.d
        c = d.create("cylinder", "Support", diameter=20, height=30)
        opts = dict(target=c, face="Unique Cylinder")
        u = d.create(
            "curve_on_surface", "Across seam", **opts, u_start=95, u_end=5, v_start=50, v_end=50
        )
        self.assertAlmostEqual(d.active.shapes[u].Length, math.tau, places=5)
        original = d.state()
        with self.assertRaises(ValueError):
            d.revise(u, v_end=145)
        self.assertEqual(d.state(), original)
        line = d.create("curve_line", "Developed", x=5, y=7, x2=15, y2=12, z2=0)
        wrapped = d.create("wrap_curve", "Wrapped", **opts, source=line)
        unwrapped = d.create(
            "wrap_curve", "Unwrapped", **opts, source=wrapped, wrap_action="Unwrap"
        )
        for key in (line, wrapped, unwrapped):
            self.assertAlmostEqual(d.active.shapes[key].Length, math.hypot(10, 5), places=5)
        for p in d.active.shapes[unwrapped].Vertexes:
            self.assertLess(p.distToShape(d.active.shapes[line])[0], 1e-5)
        with self.assertRaisesRegex(ValueError, "face"):
            d.revise(wrapped, station=28)
        d.undo()
        self.assertNotIn(unwrapped, d.active.shapes)

    def test_spherical_path_and_trimmed_opening(self):
        d = self.d
        c = d.create("sphere", "Ball", diameter=10)
        u = d.create("curve_on_surface", "Shortest", target=c, face="Unique Sphere")
        e = d.active.shapes[u].Edges[0]
        a, b = (p.Point for p in e.Vertexes)
        self.assertAlmostEqual(e.Length, 5 * a.getAngle(b), places=4)
        box = d.create("block", "Face", length=20, width=20, height=3)
        hole = d.create("cylinder", "Opening", diameter=4, height=6, x=10, y=10, z=-1)
        plate = d.create("boolean", "Trim", target=box, tool=hole, boolean="Subtract")
        with self.assertRaisesRegex(ValueError, "opening|boundaries"):
            d.create(
                "curve_on_surface",
                "Across hole",
                target=plate,
                face="Top",
                u_start=10,
                u_end=90,
                v_start=50,
                v_end=50,
            )

    def test_click_on_true_surface_followed_by_cancel(self):
        d = self.d
        d.create("block", "Box", length=50, width=30, height=6)
        state = d.state()
        w = Window(d)
        try:
            w.show()
            self.app.processEvents()
            w.view.orient(ABS)
            w.view.fit()
            w.command("curve_on_surface")
            self.app.processEvents()
            e = w.editor
            for tag, p in (("start", (5, 5, 6)), ("end", (36, 20, 6))):
                e.pick_station(tag)
                self.app.processEvents()
                point = w.view.project(p).toPoint()
                QTest.mouseClick(w.view, Qt.LeftButton, pos=point)
                self.app.processEvents()
                self.assertIsNone(e.curve_station, w.prompt.text())
            self.assertTrue(e.ok.isEnabled(), e.feedback.text())
            shape = e.change.model.parts[d.target].shapes[e.change.uid]
            self.assertAlmostEqual(shape.Length, math.hypot(31, 15), delta=0.3)
            self.assertAlmostEqual(shape.BoundBox.Center.z, 6)
            w.cancel()
            self.assertEqual(state, d.state())
        finally:
            w.cancel()
            d.saved = d.state()
            w.close()
            w.deleteLater()
