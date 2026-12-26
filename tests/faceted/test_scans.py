"""Point sampling and finite reference fits in real part units."""

from math import cos, dist, pi, sin
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
import numpy as np

from core.frames import ABS
from core.model import Document
from core.units import Quantities
from faceted.fields import DEFAULTS
from faceted.kernel import build
from faceted.scans import load_xyz


class ScanFits(unittest.TestCase):
    def setUp(self):
        self.frames = {
            "local": ABS.offset((20, 10, 5), (0.35, -0.2, 0.6)),
            "band": ABS.offset((0, 0, 25.4), (0, 0, 0)),
        }
        self.shapes = {}
        self.q = Quantities("mm", {})

    def make(self, op, **args):
        return build(op, args, self.q, self.frames, self.shapes)

    def test_xyz_unit_assignment_bounds_and_section_sampling(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "scan.csv"
            path.write_text("x,y,z\n0,1,0\n1,0,1\n1,3,1.01\n-2,4,1.02\n1,1,2\n")
            points = load_xyz(path)
            path.write_text("1 2 3 4\n")
            with self.assertRaisesRegex(ValueError, "three coordinates"):
                load_xyz(path)
        shape, info = self.make(
            "point_cloud",
            points=points,
            units="in",
            plane="band",
            slice_cloud=True,
            width=1.2,
            stride=2,
        )
        self.assertEqual((info["points"], info["in_band"], info["total"]), (2, 3, 5))
        self.assertLess(dist(info["low"], (-50.8, 0, 25.4)), 1e-8)
        self.assertLess(dist(info["high"], (25.4, 101.6, 25.908)), 1e-8)
        self.assertEqual(len(shape.Vertexes), 2)
        with self.assertRaisesRegex(ValueError, "No samples"):
            self.make("point_cloud", points=points, slice_cloud=True, offset=200)
        with self.assertRaises(ValueError):
            self.make("point_cloud", points=[[0, 0, float("nan")]])

    def test_orthogonal_plane_and_measured_residual(self):
        data = [[i, j, 4 + i / 3 - j / 5] for i in range(-4, 5) for j in range(-4, 5)]
        self.shapes["scan"], _ = self.make("point_cloud", points=data, frame="local")
        plane, report = self.make(
            "reverse_engineering", source="scan", frame="local", surface="Plane"
        )
        expected = Vector(*self.frames["local"].vector((-1 / 3, 0.2, 1))).normalize()
        self.assertAlmostEqual(plane.normalAt(0, 0).dot(expected), 1)
        self.assertLess(report["maximum"], 1e-8)
        data[30][2] += 0.05
        self.shapes["scan"], _ = self.make("point_cloud", points=data)
        plane, report = self.make("reverse_engineering", source="scan")
        actual = [plane.distToShape(Part.Vertex(Vector(*p)))[0] for p in data]
        self.assertAlmostEqual(max(actual), report["maximum"])
        self.assertAlmostEqual(np.sqrt(np.mean(np.square(actual))), report["rms"])
        with self.assertRaisesRegex(ValueError, "Maximum"):
            self.make("reverse_engineering", source="scan", tolerance=0.001)

    def test_free_cylinder_fit_and_ambiguous_cube_rejection(self):
        data = [
            [3 + 5 * cos(i * pi / 8), 2 + 5 * sin(i * pi / 8), z]
            for i in range(16)
            for z in (-6, 0, 6)
        ]
        self.shapes["scan"], _ = self.make("point_cloud", points=data, frame="local")
        wall, report = self.make(
            "reverse_engineering", source="scan", surface="Cylinder", margin=1.5
        )
        self.assertAlmostEqual(wall.Surface.Radius, 5)
        self.assertAlmostEqual(wall.Area, 2 * pi * 5 * 15)
        self.assertAlmostEqual(abs(Vector(*report["axis"]).dot(Vector(*self.frames["local"].z))), 1)
        self.assertLess(report["maximum"], 1e-7)
        self.shapes["cube"], _ = self.make(
            "point_cloud", points=[[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        )
        with self.assertRaisesRegex(ValueError, "Ambiguous|stable"):
            self.make("reverse_engineering", source="cube", surface="Cylinder")

    def test_unordered_height_patch_and_smoothing_tolerance(self):
        data = np.asarray(DEFAULTS["point_cloud"]["points"], dtype=float)
        np.random.default_rng(27).shuffle(data)
        self.shapes["scan"], _ = self.make("point_cloud", points=data.tolist(), frame="local")
        patch, report = self.make("rapid_surface", source="scan", frame="local")
        self.assertIsInstance(patch.Surface, Part.BSplineSurface)
        self.assertLess(report["maximum"], 1e-7)
        self.assertLess(dist(patch.valueAt(0.5, 0.5), self.frames["local"].o), 1e-7)
        _, smooth = self.make(
            "rapid_surface", source="scan", frame="local", smoothing=0.4, tolerance=2
        )
        self.assertGreater(smooth["maximum"], report["maximum"])
        with self.assertRaisesRegex(ValueError, "Maximum"):
            self.make("rapid_surface", source="scan", frame="local", smoothing=0.4, tolerance=0.001)
        with self.assertRaisesRegex(ValueError, "sample per pole"):
            self.make("rapid_surface", source="scan", u_poles=9, v_poles=9)

    def test_native_cloud_dependency_and_invalid_edit_rollback(self):
        d = Document()
        self.addCleanup(d.close)
        initial = d.state()
        plan = d.plan_feature("point_cloud", "Scan", {}, construction=True)
        self.assertEqual(initial, d.state())
        parent = d.commit(plan)
        fit = d.create("rapid_surface", "Measured patch", source=parent)
        self.assertCountEqual(d.active.outputs, [fit, parent])
        self.assertEqual(d.active.parents[fit], [parent])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Scan.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            before = opened.state()
            points = [[x, y, z + 5] for x, y, z in DEFAULTS["point_cloud"]["points"]]
            opened.revise(parent, points=points)
            self.assertAlmostEqual(opened.active.shapes[fit].valueAt(0.5, 0.5).z, 5)
            self.assertLess(opened.active.facet_reports[fit]["maximum"], 1e-7)
            prior = opened.state(), opened.depth
            with self.assertRaisesRegex(ValueError, "collinear"):
                opened.revise(parent, points=[[1, 0, 0], [2, 0, 0], [3, 0, 0]])
            self.assertEqual((opened.state(), opened.depth), prior)
            opened.undo()
            self.assertEqual(opened.state(), before)
