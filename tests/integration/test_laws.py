"""C013/C017/C018/C022/C028. Curve results must remain associative and editable."""

import math
import tempfile
import unittest
from pathlib import Path

import FreeCAD  # noqa: F401
from PySide6.QtWidgets import QApplication

from core.model import Document
from ui.window import Window


class Curves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_law_expressions_units_invalid_and_undo(self):
        d = self.d
        d.parameter("Amplitude", "length", "0.5 in")
        uid = d.create(
            "law_curve", "Parametric", x_law="20*t", y_law="Amplitude*sin(360*t)", z_law="15*t^2"
        )

        def check(v):
            e = d.active.shapes[uid].Edges[0]
            self.assertLess(math.dist(e.valueAt(0.25), (5, v, 15 / 16)), 1e-5)

        check(12.7)
        d.parameter("Amplitude", "length", "8 mm")
        check(8)
        d.undo()
        check(12.7)
        old = d.state()
        for x in ("1/(t-0.5)", "cos(5 mm)", "t<<2", "__import__('os')", "1e10000", "lambda:1"):
            with self.assertRaises(ValueError, msg=x):
                d.revise(uid, x_law=x)
        self.assertEqual(d.state(), old)

    def test_path_text_reopen_in_view_and_downstream(self):
        d = self.d
        path = d.create("curve_circle", "Track", radius=32)
        w = Window(d)
        try:
            w.show()
            w.command("text_curve")
            e = w.editor
            e.set_value("path", path)
            e.set_value("text", "A-8")
            e.set_value("height", "4 mm")
            self.app.processEvents()
            self.assertTrue(e.ok.isEnabled(), e.feedback.text())
            letters = e.change.uid
            e.ok.click()
            self.app.processEvents()
            self.assertTrue(all(w.isClosed() for w in d.active.shapes[letters].Wires))
            center = d.active.shapes[letters].BoundBox.Center
            d.revise(path, radius=40)
            self.assertGreater((d.active.shapes[letters].BoundBox.Center - center).Length, 7)
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / "text.FCStd"
                d.save(file)
                other = Document.open(file)
                try:
                    self.assertEqual(other.state(), d.state())
                    self.assertAlmostEqual(
                        other.active.shapes[letters].Length, d.active.shapes[letters].Length
                    )
                    with self.assertRaisesRegex(ValueError, "fit"):
                        other.revise(letters, height=400)
                finally:
                    other.close()
            d.revise(letters, path="", text="AB")
            raised = d.create(
                "extrude",
                "Raised text",
                section=letters,
                plane="ABS.XY",
                start=0,
                end=2,
                output="Solid",
                boolean="New",
            )
            self.assertEqual(len(d.active.shapes[raised].Solids), 2)
        finally:
            w.cancel()
            d.saved = d.state()
            w.close()
            w.deleteLater()

    def test_two_projections_and_associative_spine(self):
        d = self.d
        a = d.create("curve_line", "Plan", x2=20, y2=10, z2=0)
        b = d.create("curve_line", "Elevation", x2=20, y2=0, z2=30)
        u = d.create(
            "combined_projection", "Space", source=a, axis="ABS.Z", second=b, axis2="ABS.Y"
        )
        self.assertAlmostEqual(d.active.shapes[u].Length, math.sqrt(1400))
        d.revise(b, z2=15)
        self.assertAlmostEqual(d.active.shapes[u].Length, math.sqrt(725))
        with self.assertRaisesRegex(ValueError, "independent"):
            d.revise(u, axis2="ABS.Z")
        p = d.create("curve_circle", "Root", radius=2)
        q = d.create("curve_circle", "Tip", radius=4, x=3, z=4)
        c = d.create("spine_curve", "Center path", sections=[p, q])
        self.assertAlmostEqual(d.active.shapes[c].Length, 5)
        d.revise(q, x=0)
        self.assertAlmostEqual(d.active.shapes[c].Length, 4)

    def test_shadow_solid_hole_and_smooth_outline(self):
        d = self.d
        a = d.create("block", "Block", length=25, width=20, height=4)
        bore = d.create("cylinder", "Drill", diameter=8, x=10, y=10, z=-2, height=8)
        part = d.create("boolean", "Through", target=a, tool=bore, boolean="Subtract")
        silhouette = d.create("shadow_curve", "Shadow", target=part, plane="ABS.XY")
        self.assertAlmostEqual(d.active.shapes[silhouette].Length, 90 + 8 * math.pi)
        self.assertEqual(len(d.active.shapes[silhouette].Wires), 2)
        self.assertIn(part, d.active.outputs)
        sphere = d.create("sphere", "Ball", diameter=20)
        d.revise(silhouette, plane="ABS.YZ")
        self.assertAlmostEqual(d.active.shapes[silhouette].Length, 48)
        circle = d.create("shadow_curve", "Outline", target=sphere, plane="ABS.XY")
        self.assertAlmostEqual(d.active.shapes[circle].Length, 20 * math.pi)
