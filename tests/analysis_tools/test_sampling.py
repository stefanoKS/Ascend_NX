import math
import unittest

from analysis_tools import evaluate
from analysis_tools.sampling import continuity, curve_comb, deviation, examine, face_map
from analysis_tools.selection import Pick
from core.model import Document
from FreeCAD import Vector
import Part


def chosen(shape):
    return Pick("Test", "Example", shape)


class Checks(unittest.TestCase):
    def test_surface_signs_trim_and_draft(self):
        d = Document()
        self.addCleanup(d.close)
        uid = d.create("cylinder", "Stock", diameter=20, height=8)
        bore = d.create("hole", "Bore", target=uid, plane=uid + ".Top", x=0, y=0, diameter=6)
        faces = d.active.shapes[bore].Faces
        outer = next(
            i
            for i, f in enumerate(faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius == 10
        )
        inner = next(
            i
            for i, f in enumerate(faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius == 3
        )
        lid = next(
            i
            for i, f in enumerate(faces, 1)
            if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).z > 0.9
        )
        r = evaluate(d, "surface_curvature", bore + f":Face{outer}", samples=9)
        self.assertEqual(r.values["Convex samples"], 81)
        self.assertAlmostEqual(r.values["Maximum curvature"], 0.1)
        r = evaluate(d, "surface_curvature", bore + f":Face{inner}", samples=5)
        self.assertAlmostEqual(r.values["Minimum curvature"], -1 / 3)
        self.assertEqual(r.values["Concave samples"], 25)
        r = evaluate(d, "draft_analysis", bore + f":Face{lid}", reverse=True, samples=9)
        self.assertLess(r.values["Negative samples"], 81)
        self.assertAlmostEqual(r.values["Minimum draft"], -90)
        for p, _, _ in r.markers:
            self.assertGreaterEqual(math.hypot(*p[:2]), 3)
        r = evaluate(d, "draft_analysis", bore + f":Face{outer}", samples=4)
        self.assertEqual(r.values["Neutral samples"], 16)
        with self.assertRaisesRegex(ValueError, "samples"):
            evaluate(d, "draft_analysis", bore + f":Face{outer}", samples=1000)

    def test_comb_spline_and_deviation(self):
        edge = Part.makeCircle(8)
        result = curve_comb(chosen(edge), 13)
        self.assertEqual(len(result.paths), 14)
        self.assertAlmostEqual(result.values["Minimum curvature"], 1 / 8)
        self.assertAlmostEqual(result.values["Smallest radius"], 8)
        s = Part.BSplineCurve()
        s.interpolate([Vector(), Vector(3, 6, 0), Vector(10, 6, 0), Vector(20, -4, 0)])
        result = curve_comb(chosen(s.toShape()), 25)
        self.assertGreater(
            result.values["Maximum curvature"], result.values["Minimum curvature"] + 0.01
        )
        result = deviation(chosen(edge), chosen(Part.makeCircle(10)), 16)
        self.assertAlmostEqual(result.values["Sampled maximum"], 2)
        self.assertAlmostEqual(result.values["Mean"], 2)

    def test_gap_normal_angle_and_open_boundaries(self):
        cube = Part.makeBox(10, 10, 10)
        out = continuity(chosen(cube.Faces[0]), chosen(cube.Faces[2]), 11)
        self.assertAlmostEqual(out.values["Maximum normal angle"], 90)
        self.assertAlmostEqual(out.values["Maximum seam gap"], 0)
        a = Part.makePlane(10, 10)
        b = Part.makePlane(10, 10, Vector(10.125, 0, 0))
        out = continuity(chosen(a), chosen(b))
        self.assertAlmostEqual(out.values["Maximum seam gap"], 0.125)
        self.assertAlmostEqual(out.values["Principal curvature jump"], 0)
        self.assertEqual(examine(chosen(cube)).values["Orientation mismatches"], 0)
        shell = Part.makeShell(cube.Faces[:-1])
        test = examine(chosen(shell))
        self.assertEqual(test.values["Open shells"], 1)
        self.assertEqual(test.values["Free boundary edges"], 4)
        self.assertEqual(len(test.paths), 4)
        self.assertEqual(face_map(chosen(a), n=5).values["Flat samples"], 25)
