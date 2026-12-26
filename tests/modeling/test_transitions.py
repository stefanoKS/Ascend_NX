"""Support derivatives, variable extensions, intersection trims and local repair."""

from math import radians
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.model import Document
from core.units import Quantities
from modeling.curve.degree import bound
from modeling.kernel import build
from modeling.picks import side_token
from modeling.refine import report
from modeling.surfaces import free_edges


def grid(x=0, z=0):
    return [[x + 3 * i, 3 * j, z + 0.25 * (i * i + j * j)] for i in range(4) for j in range(4)]


def flat(pts):
    return Part.Face(Part.makePolygon([Vector(*p) for p in pts + pts[:1]]))


def curvature(s, u, v, in_u, n):
    p, q = (1, 0) if in_u else (0, 1)
    return n.dot(s.getDN(u, v, p * 2, q * 2)) / s.getDN(u, v, p, q).Length ** 2


class SheetEdits(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Reach": ("length", "2.5 mm")})
        self.shapes = {}
        self.a = self.shapes["a"] = self.make(
            "through_points", points=grid(), poles=True, columns=4
        )
        self.b = self.shapes["b"] = self.make(
            "through_points", points=grid(16, 3), poles=True, columns=4
        )
        self.pair = dict(target="a", tool="b", edges=[["U max"], ["U min"]])

    def make(self, op, **args):
        return build(op, args, self.q, {}, self.shapes)

    def test_nonplanar_bridge_matches_normals_and_curvature_at_both_boundaries(self):
        for continuity in ("G0", "G1", "G2"):
            bridge = self.make("bridge_surface", **self.pair, continuity=continuity)
            for i in range(9):
                u = i / 8
                for v, side in ((0, self.a), (1, self.b)):
                    self.assertLess((bridge.valueAt(u, v) - side.valueAt(1 - v, u)).Length, 1e-6)
                    if continuity == "G0":
                        continue
                    normal = side.normalAt(1 - v, u)
                    self.assertAlmostEqual(normal.dot(bridge.normalAt(u, v)), 1)
                    if continuity == "G2":
                        self.assertAlmostEqual(
                            curvature(bridge.Surface, u, v, False, normal),
                            curvature(side.Surface, 1 - v, u, True, normal),
                        )
        with self.assertRaises(ValueError):
            self.make("bridge_surface", **self.pair, reverse_second=True)

    def test_match_curved_side_preserves_opposite_boundary_and_parent(self):
        before = self.a.Area
        result = self.make("match_edge", **self.pair, continuity="G2", influence=0.7)
        for i in range(11):
            u = i / 10
            self.assertLess((self.a.valueAt(0, u) - result.valueAt(u, 0)).Length, 1e-7)
            self.assertLess((self.b.valueAt(0, u) - result.valueAt(u, 1)).Length, 1e-7)
            n = self.b.normalAt(0, u)
            self.assertAlmostEqual(n.dot(result.normalAt(u, 1)), 1)
            self.assertAlmostEqual(
                curvature(result.Surface, u, 1, False, n), curvature(self.b.Surface, 0, u, True, n)
            )
        self.assertEqual(self.a.Area, before)
        self.assertNotAlmostEqual(result.Area, before)
        with self.assertRaises(ValueError):
            self.make("match_edge", **self.pair, influence=0)

    def test_natural_and_tangent_extensions(self):
        for mode in ("Natural", "Tangent"):
            result = self.make(
                "extend_surface",
                target="a",
                edges=[["U max"]],
                distance="Reach",
                extension_mode=mode,
            )
            self.assertEqual(len(result.Faces), 2)
            self.assertEqual(len(free_edges(result)), 6)
            strip = next(f for f in result.Faces if f.Area < self.a.Area)
            self.assertAlmostEqual(strip.Surface.uIso(0.5).length(), 2.5)
            for t in (0, 0.25, 0.5, 1):
                p = self.a.valueAt(1, t)
                n = self.a.normalAt(1, t)
                self.assertLess((strip.valueAt(t, 0) - p).Length, 1e-6)
                self.assertAlmostEqual(n.dot(strip.normalAt(t, 0)), 1)
                end = strip.valueAt(t, 1)
                if mode == "Tangent":
                    self.assertAlmostEqual(n.dot(end - p), 0)
                else:
                    self.assertGreater(abs(n.dot(end - p)), 1e-3)
                    self.assertAlmostEqual(
                        curvature(strip.Surface, t, 0, False, n),
                        curvature(self.a.Surface, 1, t, True, n),
                    )
        with self.assertRaises(ValueError):
            self.make("extend_surface", target="a", edges=[["U lost"]])

    def test_rational_cylinder_bridge_and_law_lengths(self):
        for name, z in (("left", 0), ("right", 14)):
            self.shapes[name] = Part.makeCylinder(5, 8, Vector(0, 0, z), Vector(0, 0, 1), 80).Faces[
                0
            ]
        args = dict(target="left", tool="right", edges=[["V max"], ["V min"]], continuity="G2")
        for op in ("match_edge", "bridge_surface"):
            result = self.make(op, **args)
            for u, v in ((0, 0.2), (0.45, 0.6), (0.75, 0.9), (1, 1)):
                p = result.valueAt(u, v)
                self.assertAlmostEqual(p.x**2 + p.y**2, 25)
        extended = self.make(
            "law_extension", target="left", edges=[["V max"]], distance=3, end_distance=8
        )
        strip = next(f for f in extended.Faces if isinstance(f.Surface, Part.BSplineSurface))
        for u in (0, 0.15, 0.5, 0.7, 1):
            self.assertAlmostEqual(strip.Surface.uIso(u).length(), 3 + 5 * u)
        self.assertAlmostEqual(extended.Area, 5 * radians(80) * (8 + 5.5), places=6)
        with self.assertRaises(ValueError):
            self.make("law_extension", target="a", edges=[["U max"]], end_distance=-1)

    def test_trim_extend_closes_gaps_or_cuts_overlaps(self):
        for x, z in ((8, 2), (12, 2), (12, -2)):
            self.shapes["a"] = flat([(0, 0, 0), (x, 0, 0), (x, 10, 0), (0, 10, 0)])
            self.shapes["b"] = flat([(10, 0, z), (10, 10, z), (10, 10, 10), (10, 0, 10)])
            args = dict(target="a", tool="b", edges=[[x, 5, 0], [10, 5, z]])
            result = self.make("trim_extend", **args)
            self.assertAlmostEqual(result.Area, 200)
            self.assertEqual(len(free_edges(result)), 6)
            self.assertAlmostEqual(result.BoundBox.XMax, 10)
            self.assertAlmostEqual(result.BoundBox.ZMin, 0)
            with self.assertRaisesRegex(ValueError, "maximum"):
                self.make("trim_extend", **args, max_extension=1)

    def test_heal_gap_report_and_budget(self):
        a, b = Part.makePlane(10, 10), Part.makePlane(10, 10, Vector(10.005, 0, 0))
        original = self.shapes["bad"] = Part.makeCompound([a, b])
        args = dict(target="bad")
        with self.assertRaises(ValueError):
            self.make("heal_surface", **args, tolerance=0.001)
        restored = self.make("heal_surface", **args, tolerance=0.01)
        self.assertEqual((len(free_edges(original)), len(free_edges(restored))), (8, 6))
        self.assertLessEqual(restored.getTolerance(1), 0.01)
        self.assertAlmostEqual(restored.Area, 200.05)
        self.assertAlmostEqual(original.Area, 200)
        self.assertIn("invalid edges 0", report("heal_surface", original, restored))
        self.shapes["healed"] = restored
        with self.assertRaises(ValueError):
            self.make("heal_surface", target="healed")

    def test_three_corner_rounds_and_no_open_seams(self):
        source = self.shapes["solid"] = Part.makeBox(20, 20, 20)
        edges = [[5, 0, 0], [0, 5, 0], [0, 0, 5]]
        result = self.make("blend_corner", target="solid", edges=edges, radius=2)
        self.assertEqual(len(result.Solids), 1)
        self.assertTrue(result.isClosed())
        self.assertEqual(free_edges(result), [])
        self.assertEqual(len([f for f in result.Faces if isinstance(f.Surface, Part.Cylinder)]), 3)
        (cap,) = [f for f in result.Faces if isinstance(f.Surface, Part.Sphere)]
        self.assertAlmostEqual(cap.Surface.Radius, 2)
        self.assertLess(result.Volume, source.Volume)
        with self.assertRaises(ValueError):
            self.make("blend_corner", target="solid", edges=edges[:2] + [[20, 20, 3]])

    def test_degree_and_exact_split(self):
        high = self.shapes["high"] = self.make("change_degree", target="a", u_degree=5, v_degree=6)
        self.assertEqual((high.Surface.UDegree, high.Surface.VDegree), (5, 6))
        reduced = self.make("change_degree", target="high", u_degree=3, v_degree=3)
        self.assertLess(bound(self.a.Surface, reduced.Surface), 1e-10)
        self.assertIn("error bound", report("change_degree", high, reduced))
        with self.assertRaisesRegex(ValueError, "error bound"):
            self.make("change_degree", target="a", u_degree=1, v_degree=1, tolerance=0.001)
        for direction in ("U", "V"):
            patches = self.make("split_patches", target="a", isoparameter=direction, parameter=0.2)
            self.assertEqual(len(patches.Faces), 2)
            self.assertAlmostEqual(patches.Area, self.a.Area)
            self.assertEqual(len(free_edges(patches)), 6)
            self.assertIsNone(side_token(patches, "Edge1"))
        with self.assertRaises(ValueError):
            self.make("split_patches", target="a", parameter=1)

    def test_ribbon_flange_and_incompatible_directions(self):
        self.shapes["rail"] = Part.makeLine(Vector(), Vector(15, 0, 0))
        ribbon = self.make("ribbon_surface", guide="rail", axis="ABS.Z", width=4)
        self.assertAlmostEqual(ribbon.Area, 60)
        with self.assertRaises(ValueError):
            self.make("ribbon_surface", guide="rail", axis="ABS.X", width=4)
        self.shapes["flat"] = Part.makePlane(10, 10)
        flange = self.make("surface_flange", target="flat", edges=[["U max"]], angle=30, distance=6)
        self.assertAlmostEqual(flange.Area, 160)
        self.assertAlmostEqual(flange.BoundBox.ZMax, 3)

    def test_native_uv_boundaries_follow_parent_placement_and_reopen(self):
        d = Document()
        self.addCleanup(d.close)
        ref = d.add("csys", "Support", offset=(0, 0, 0))
        a = d.create("through_points", "A", points=grid(), columns=4, poles=True, frame=ref)
        b = d.create("through_points", "B", points=grid(16, 3), columns=4, poles=True, frame=ref)
        keys = []
        for uid, point in ((a, self.a.valueAt(1, 0.5)), (b, self.b.valueAt(0, 0.5))):
            source = d.active.shapes[uid]
            edge = next(
                i
                for i, e in enumerate(source.Edges, 1)
                if e.distToShape(Part.Vertex(point))[0] < 1e-7
            )
            keys.append([side_token(source, f"Edge{edge}")])
        self.assertEqual(keys, [["U max"], ["U min"]])
        self.assertIsNone(side_token(self.a, "Edge100"))
        fid = d.create(
            "bridge_surface", "Transition", target=a, tool=b, edges=keys, continuity="G2"
        )
        before = d.active.shapes[fid].valueAt(0.5, 0.5)
        d.edit(ref, offset=(5, -10, 8))
        after = d.active.shapes[fid].valueAt(0.5, 0.5)
        self.assertLess((after - before - Vector(5, -10, 8)).Length, 1e-6)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Transition.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            self.assertLess((opened.active.shapes[fid].valueAt(0.5, 0.5) - after).Length, 1e-6)
            prior = opened.depth, opened.state()
            with self.assertRaises(ValueError):
                opened.revise(fid, edges=[["V lost"], ["U min"]])
            self.assertEqual((opened.depth, opened.state()), prior)
            opened.edit(ref, offset=(0, 0, 0))
            opened.undo()
            self.assertLess((opened.active.shapes[fid].valueAt(0.5, 0.5) - after).Length, 1e-6)
