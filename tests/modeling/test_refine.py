"""P06 constrained chain edits, fit residuals and linked curve regeneration."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.model import Document
from core.units import Quantities
from modeling.curves import endpoint
from modeling.kernel import build
from modeling.refine import deviation, report


def make(op, source=None, **args):
    q = Quantities("mm", {"Tol": ("length", "1 mm")})
    return build(op, dict(source="edge", **args), q, {}, {"edge": source})


def peak(edge):
    a, b = edge.ParameterRange
    return max(edge.curvatureAt(a + (b - a) * i / 150) for i in range(151))


class CurveEdits(unittest.TestCase):
    def test_tangent_chain_and_closed_loop(self):
        for closed in (True, False):
            pts = [Vector(), Vector(20, 0, 0), Vector(20, 15, 0), Vector(0, 15, 0)]
            path = Part.makePolygon(pts + pts[: int(closed)])
            before = path.Length
            result = make("smooth_chain", path, tolerance="Tol")
            self.assertEqual(result.isClosed(), closed)
            edges = result.OrderedEdges
            self.assertEqual(len(edges), 8 if closed else 5)
            for first, second in zip(edges, edges[1:] + edges[: int(closed)]):
                a, ta = endpoint(first, True)
                b, tb = endpoint(second)
                self.assertLess((a - b).Length, 1e-7)
                self.assertAlmostEqual(ta.dot(tb), 1)
            self.assertLess(deviation(result, path), 1)
            self.assertLess(result.Length, before)
            self.assertAlmostEqual(path.Length, before)
            self.assertIn("tangent segments", report("smooth_chain", path, result))

    def test_smoothing_preserves_ends_tangents_and_reduces_spikes(self):
        points = [[0, 0, 0], [4, 0, 0], [8, 4, 0], [12, 0, 0], [16, 0, 0], [20, 3, 0], [24, 0, 0]]
        source = make("studio_spline", points=points)
        for path in (source, source.reversed()):
            result = make("smooth_spline", path, strength=0.7, tolerance="Tol")
            original, smoothed = path, result.OrderedEdges[0]
            self.assertLess(peak(smoothed), peak(original))
            self.assertLessEqual(deviation(path, result), 1)
            for last in (True, False):
                p, t = endpoint(original, last)
                y, d = endpoint(smoothed, last)
                self.assertLess((p - y).Length, 1e-6)
                self.assertAlmostEqual(t.dot(d), 1)

    def test_requested_degree_pole_count_and_bidirectional_error(self):
        path = make("studio_spline")
        result = make("rebuild_spline", path, degree=4, pole_count=10, tolerance=".005 mm")
        edge = result.OrderedEdges[0]
        self.assertEqual((edge.Curve.Degree, edge.Curve.NbPoles), (4, 10))
        self.assertLess(deviation(path, result), 0.005)
        self.assertIn("sampled max error", report("rebuild_spline", path, result))
        for last in (True, False):
            a, b = endpoint(path, last), endpoint(edge, last)
            for old, new in zip(a, b):
                self.assertLess((old - new).Length, 1e-6)
        with self.assertRaisesRegex(ValueError, "Sampled error"):
            make("rebuild_spline", path, degree=3, pole_count=4, tolerance=".00001 mm")

    def test_invalid_edits(self):
        path = make("studio_spline")
        for op, settings in (
            ("smooth_spline", dict(strength=0)),
            ("smooth_spline", dict(strength=1.2)),
            ("smooth_chain", dict(tolerance=1)),
            ("rebuild_spline", dict(degree=5, pole_count=4)),
            ("rebuild_spline", dict(tolerance="30 deg")),
        ):
            with self.subTest(op=op, settings=settings), self.assertRaises(ValueError):
                make(op, path, **settings)
        with self.assertRaises(ValueError):
            make("smooth_spline", Part.makeLine(Vector(), Vector(2, 4, 0)))

    def test_native_curve_parent_and_cancel(self):
        d = Document()
        self.addCleanup(d.close)
        parent = d.create("studio_spline", "Spine")
        before = d.state()
        args = dict(source=parent, degree=3, pole_count=9, tolerance="0.1 mm")
        change = d.plan_feature("rebuild_spline", "Refit", args)
        self.assertEqual(before, d.state())
        child = d.commit(change)
        d.undo()
        self.assertEqual(before, d.state())
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Curve.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            opened.revise(parent, points=[[0, 0, 0], [12, 6, 4], [26, 10, 19]])
            curve = opened.active.shapes[child].OrderedEdges[0]
            self.assertAlmostEqual(endpoint(curve, True)[0].z, 19)
            prior = opened.depth, opened.state()
            with self.assertRaisesRegex(ValueError, "Refit"):
                opened.revise(child, pole_count=3)
            self.assertEqual((opened.depth, opened.state()), prior)
