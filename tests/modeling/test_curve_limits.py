"""Retaining curve branches and extending oriented curves through G2."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
from PySide6.QtCore import QPointF

from core.model import Document
from core.units import Quantities
from modeling.curve.curve_limits import nearest_on_view
from modeling.curves import _curvature, endpoint
from modeling.kernel import build


class Limits(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Extra": ("length", "0.25 in")})
        self.shapes = {
            "line": Part.makeLine(Vector(-10, 0, 0), Vector(10, 0, 0)),
            "cross": Part.makeLine(Vector(0, -10, 0), Vector(0, 10, 0)),
            "circle": Part.makeCircle(5),
            "arc": Part.makeCircle(5, Vector(), Vector(0, 0, 1), 0, 90),
        }

    def make(self, op, **args):
        return build(op, args, self.q, {}, self.shapes)

    def test_branches_on_both_orientations_and_legacy_distances(self):
        original = self.shapes["line"]
        for edge in (original, original.reversed()):
            self.shapes["source"] = edge
            for x, lo, hi in ((-7, -10, -5), (0, -5, 5), (8, 5, 10)):
                result = self.make(
                    "trim_curve", source="source", tool="circle", keep_point=[x, 0, 0]
                )
                self.assertAlmostEqual(result.BoundBox.XMin, lo)
                self.assertAlmostEqual(result.BoundBox.XMax, hi)
                self.assertAlmostEqual(result.Length, hi - lo)
                self.assertAlmostEqual(
                    endpoint(result.OrderedEdges[0])[1].dot(endpoint(edge)[1]), 1
                )
        interval = self.make("trim_curve", source="line", start=2, end=15)
        self.assertAlmostEqual(interval.Length, 13)

    def test_closed_seam_and_compound_boundary(self):
        args = dict(source="circle", tool="cross", keep_point=[5, 0, 0])
        result = self.make("trim_curve", **args)
        self.assertAlmostEqual(result.Length, 5 * pi)
        self.assertAlmostEqual(result.BoundBox.XMin, 0)
        self.shapes["both"] = Part.makeCompound([self.shapes[k] for k in ("line", "cross")])
        quadrant = self.make("trim_curve", source="circle", tool="both", keep_point=[-4, 3, 0])
        self.assertAlmostEqual(quadrant.Length, 2.5 * pi)
        self.assertAlmostEqual(quadrant.BoundBox.XMax, 0)
        self.assertAlmostEqual(quadrant.BoundBox.YMin, 0)

    def test_screen_pick_near_end_and_ambiguous_projection(self):
        def xy(p):
            return QPointF(p[0] * 10, p[1] * 10)

        def xz(p):
            return QPointF(p[0] * 10, p[2] * 10)

        p = nearest_on_view(self.shapes["line"], xy, QPointF(99, 2))
        self.assertAlmostEqual(p[0], 9.9, places=5)
        self.assertAlmostEqual(p[1], 0)
        with self.assertRaisesRegex(ValueError, "12 pixels"):
            nearest_on_view(self.shapes["line"], xy, QPointF(0, 15))
        with self.assertRaisesRegex(ValueError, "Several"):
            nearest_on_view(self.shapes["circle"], xz, QPointF(20, 0))

    def test_reject_full_overlap_boundary_and_ambiguous_markers(self):
        self.shapes["remote"] = Part.makeLine(Vector(100, 0, 0), Vector(110, 0, 0))
        for name, tool, point in (
            ("line", "remote", [1, 0, 0]),
            ("line", "line", [7, 0, 0]),
            ("line", "circle", [5, 0, 0]),
            ("circle", "line", [0, 0, 0]),
            ("line", "circle", [2, 0]),
        ):
            with self.subTest(tool=tool), self.assertRaises(ValueError):
                self.make("trim_curve", source=name, tool=tool, keep_point=point)

    def test_curve_continuity_length_and_direction_at_either_end(self):
        self.shapes["spline"] = self.make("studio_spline")
        for source in ("line", "arc", "spline"):
            for reverse in (False, True):
                for mode in ("Tangent", "Curvature"):
                    result = self.make(
                        "extend_curve",
                        source=source,
                        distance="Extra",
                        reverse=reverse,
                        continuation=mode,
                    )
                    first, second = result.OrderedEdges
                    a, t = endpoint(first, True)
                    b, d = endpoint(second)
                    self.assertAlmostEqual((first if reverse else second).Length, 6.35)
                    self.assertAlmostEqual(
                        (second if reverse else first).Length, self.shapes[source].Length
                    )
                    self.assertLess((a - b).Length, 1e-7)
                    self.assertAlmostEqual(t.dot(d), 1)
                    if mode == "Curvature":
                        self.assertLess(
                            (_curvature(first, True) - _curvature(second, False)).Length, 1e-7
                        )
                    else:
                        self.assertIsInstance((first if reverse else second).Curve, Part.Line)
        for source, distance in (("circle", 1), ("arc", 32), ("arc", 25), ("line", -1)):
            with self.assertRaises(ValueError):
                self.make(
                    "extend_curve", source=source, distance=distance, continuation="Curvature"
                )

    def test_persistent_branch_updates_with_boundary_and_rolls_back(self):
        d = Document()
        self.addCleanup(d.close)
        source = d.create("curve_line", "Stock", x=-10, x2=10, z2=0)
        tool = d.create("curve_circle", "Boundary", radius=5)
        before = d.state()
        args = dict(source=source, tool=tool, keep_point=[8, 0, 0])
        preview = d.plan_feature("trim_curve", "Right branch", args)
        self.assertEqual(before, d.state())
        uid = d.commit(preview)
        d.undo()
        self.assertEqual(before, d.state())
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Keep.FCStd"
            d.save(path)
            loaded = Document.open(path)
            self.addCleanup(loaded.close)
            loaded.revise(tool, radius=6)
            self.assertAlmostEqual(loaded.active.shapes[uid].Length, 4)
            prior = loaded.depth, loaded.state()
            with self.assertRaisesRegex(ValueError, "intersection"):
                loaded.revise(tool, radius=8)
            self.assertEqual((loaded.depth, loaded.state()), prior)
