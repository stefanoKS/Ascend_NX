"""K005–K007, K012–K013, K021–K022, K029 and K038 on native sketches."""

from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import ABS, Frame
from core.model import Document
from core.organize import modify
from core.units import Quantities
from sketching.references import edge_key, reference, selected_edge
from sketching.solve import solve
from sketching.validation import profile


class SketchLinks(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def ref(self, fid, mode, plane=ABS, **options):
        return reference(
            fid, mode, self.d.active.shapes[fid], plane, self.d.result.quantities, **options
        )

    def test_linked_edge_drives_constrained_output_copy_stays_put(self):
        d = self.d
        block = d.create("block", "Base", length=20, width=10, height=7)
        body = d.active.shapes[block]
        i = next(
            i
            for i, e in enumerate(body.Edges, 1)
            if (e.CenterOfMass - Vector(10, 0, 7)).Length < 1e-7
        )
        key = edge_key(body, f"Edge{i}")
        self.assertEqual(set(key["faces"]), {"Top", "Front"})
        linked = self.ref(block, "project", edge=f"Edge{i}")
        self.assertEqual(linked["type"], "line")
        external_end = "1.end" if linked["x2"] > linked["x"] else "1.start"
        args = dict(
            elements=[linked, dict(type="line", x=20, y=0, x2=20, y2=8)],
            relations=[
                dict(type="coincident", refs=["2.start", external_end]),
                dict(type="vertical", refs=["2"]),
            ],
            dimensions=[dict(type="length", refs=["2"], value=8)],
        )
        path = d.create("sketch", "Follower", **args)
        copied = self.ref(block, "project", edge=f"Edge{i}", linked=False, construction=False)
        fixed = d.create("sketch", "Copy", elements=[copied])
        self.assertEqual(d.active.parents[path], [block])
        self.assertEqual(d.active.parents[fixed], [])
        self.assertEqual(d.active.sketches[path]["dof"], 0)
        d.revise(block, length=32, height=12)
        self.assertEqual(len(d.active.shapes[path].Edges), 1)
        self.assertAlmostEqual(d.active.shapes[path].CenterOfMass.x, 32)
        self.assertAlmostEqual(d.active.shapes[fixed].Length, 20)
        self.assertAlmostEqual(selected_edge(d.active.shapes[block], key).CenterOfMass.z, 12)
        with self.assertRaisesRegex(ValueError, "missing|ambiguous"):
            selected_edge(Part.makeCompound([body, body.translated(Vector(30, 0, 0))]), key)
        before = d.state()
        with self.assertRaisesRegex(ValueError, "suppressed"):
            modify(d, block, suppressed=True)
        self.assertEqual(d.state(), before)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[path].CenterOfMass.x, 20)

    def test_exact_trace_intersection_regenerates_extrusion_and_reopens(self):
        d = self.d
        wall = d.create("block", "Body", length=20, width=15, height=6)
        plane = d.add("plane", "Height", mode="offset", plane="ABS.XY", distance=2)
        trace = self.ref(wall, "intersect", d.ref(plane), construction=False)
        self.assertEqual(trace["type"], "trace")
        section = d.create("sketch", "Through", elements=[trace], plane=plane)
        feature = d.create("extrude", "Pad", section=section, end=3)
        self.assertAlmostEqual(d.active.shapes[feature].Volume, 900)
        d.revise(wall, width=25)
        self.assertAlmostEqual(d.active.shapes[feature].Volume, 1500)
        snapshot = d.state()
        with self.assertRaisesRegex(ValueError, "No valid curve"):
            d.edit(plane, distance=10)
        self.assertEqual(d.state(), snapshot)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Trace.FCStd")
            d.save(path)
            reopened = Document.open(path)
            self.addCleanup(reopened.close)
            self.assertEqual(set(reopened.active.parents[section]), {plane, wall})
            self.assertAlmostEqual(reopened.active.shapes[section].Length, 90)
            reopened.revise(wall, length=40)
            self.assertAlmostEqual(reopened.active.shapes[feature].Volume, 3000)

    def test_oblique_projection_reversed_arc_and_no_collapsed_edges(self):
        d = self.d
        fid = d.create("curve_circle", "Ring", radius=6, z=10)
        plane = d.add("csys", "Slope", angles=(30, 0, 0))
        link = self.ref(fid, "project", d.ref(plane), construction=False)
        sketch = d.create("sketch", "Projection", plane=plane + ".XY", elements=[link])
        area = Part.Face(d.active.shapes[sketch].Wires[0]).Area
        self.assertAlmostEqual(area, 36 * pi * sqrt(3) / 2, places=4)
        arc = d.create("curve_arc", "Turn", radius=4, start=20, end=80)
        arc_ref = self.ref(arc, "project", ABS.reversed())
        self.assertAlmostEqual(arc_ref["end"] - arc_ref["start"], -60)
        axial = d.create("curve_line", "Normal", z2=10)
        with self.assertRaisesRegex(ValueError, "collapses"):
            self.ref(axial, "project")
        cylinder = d.create("cylinder", "Cylinder", diameter=8, height=6)
        ring = self.ref(cylinder, "intersect", Frame((0, 0, 3)))
        self.assertEqual(ring["type"], "circle")
        self.assertAlmostEqual(ring["diameter"], 8)

    def test_pattern_count_expression_and_driven_mirror_follow_solved_seed(self):
        d = self.d
        d.parameter("Pitch", "length", 15)
        seed = dict(type="circle", x=10, y=2, diameter=3)
        mirror = dict(type="pattern", mode="mirror", seed=1, options=dict(mirror="Y"))
        pattern = dict(
            type="pattern", mode="linear", seed=1, options=dict(dx="Pitch", dy=0, count=2)
        )
        point = dict(type="sketch_point", x=0, y=0, construction=True)
        dims = [
            dict(type="diameter", refs=["1"], value=8),
            dict(type="distance_x", refs=["origin", "4.center"], value=7),
        ]
        key = d.create("sketch", "Ring", elements=[seed, mirror, pattern, point], dimensions=dims)

        def circles():
            return {
                round(e.Curve.Location.x, 6): round(e.Curve.Radius, 6)
                for e in d.active.shapes[key].Edges
            }

        self.assertEqual(circles(), {-10: 4, 10: 4, 25: 4, 40: 4})
        d.parameter("Pitch", "length", 20)
        pattern["options"]["count"] = 3
        d.revise(key, elements=[dict(seed, x=14), mirror, pattern, point])
        self.assertEqual(circles(), {-14: 4, 14: 4, 34: 4, 54: 4, 74: 4})
        self.assertAlmostEqual(d.active.sketches[key]["elements"][3]["x"], 7)
        pattern.update(mode="circular", options=dict(angle=90, count=2))
        d.revise(key, elements=[seed, mirror, pattern, point])
        centers = {
            (round(e.Curve.Location.x), round(e.Curve.Location.y))
            for e in d.active.shapes[key].Edges
        }
        self.assertEqual(centers, {(10, 2), (-10, 2), (-2, 10), (-10, -2)})

    def test_spatial_splines_and_rational_poles_project_to_arbitrary_support(self):
        from modeling.sections import sketch

        d = self.d
        plane = ABS.offset((5, 5, 2), (2.2, -0.3, 0.2))
        for op in ("studio_spline", "curve_arc", "conic", "ellipse", "hyperbola", "parabola"):
            with self.subTest(op=op):
                fid = d.create(op, op)
                link = self.ref(fid, "project", plane, construction=False)
                projection = sketch([link], plane, d.result.quantities)
                for v in d.active.shapes[fid].Edges[0].discretize(Number=21):
                    x, y, _ = plane.local_point(tuple(v))
                    p = Part.Vertex(Vector(*plane.point((x, y, 0))))
                    self.assertLess(p.distToShape(projection)[0], 1e-8)

    def test_driven_chamfer_keeps_virtual_vertex_and_size_expression(self):
        d = self.d
        d.parameter("Cut", "length", 2)
        first = dict(type="line", x=0, y=0, x2=10, y2=0)
        second = dict(type="line", x=10, y=10, x2=10, y2=0)
        corner = dict(type="corner", mode="chamfer", seed=1, options=dict(boundary=2, size="Cut"))
        fid = d.create("sketch", "Chamfer", elements=[first, second, corner], relations=[])
        self.assertAlmostEqual(d.active.shapes[fid].Length, 16 + 2 * sqrt(2))
        self.assertEqual(d.active.sketches[fid]["elements"][0]["x2"], 10)
        d.parameter("Cut", "length", 5)
        self.assertAlmostEqual(d.active.shapes[fid].Length, 10 + 5 * sqrt(2))
        with self.assertRaisesRegex(ValueError, "positive length"):
            d.parameter("Cut", "length", 10)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[fid].Length, 16 + 2 * sqrt(2))

    def test_g1_spline_join_and_rational_conic(self):
        d = self.d
        a = dict(type="line", x=0, y=0, x2=10, y2=0)
        rules = [dict(type="fix", refs=["1"]), dict(type="smooth", refs=["1.end", "2.p1"])]
        for kind in ("pole_spline", "spline", "sketch_conic"):
            curve = dict(type=kind, points=[[10, 0], [15, 4], [20, 8]], weight=0.7)
            fid = d.create("sketch", kind, elements=[a, curve], relations=rules)
            edge = next(e for e in d.active.shapes[fid].Edges if not isinstance(e.Curve, Part.Line))
            self.assertLess((edge.valueAt(edge.FirstParameter) - Vector(10, 0, 0)).Length, 1e-6)
            self.assertAlmostEqual(edge.tangentAt(edge.FirstParameter).x, 1)
            self.assertEqual(d.active.sketches[fid]["dof"], 3)
        quarter = dict(type="sketch_conic", points=[[1, 0], [1, 1], [0, 1]], weight=1 / sqrt(2))
        result = d.create("sketch", "Quarter", elements=[quarter], relations=[])
        self.assertAlmostEqual(d.active.shapes[result].Length, pi / 2, places=6)
        with self.assertRaisesRegex(ValueError, "weight"):
            d.revise(result, elements=[dict(quarter, weight=-1)])
        with self.assertRaisesRegex(ValueError, "different curves"):
            solve(
                dict(elements=[a], relations=[dict(type="smooth", refs=["1.start", "1.end"])]),
                d.result.quantities,
            )

    def test_profile_locations_and_reference_exclusion(self):
        q = Quantities("mm", {})
        line = dict(type="line", x=0, y=0, x2=10, y2=0)
        overlap = profile([line, dict(line, x=4, x2=8)], q)
        self.assertEqual(overlap[0]["kind"], "overlap")
        self.assertEqual(overlap[0]["elements"], [1, 2])
        self.assertEqual(profile([dict(line, x2=0)], q)[0]["kind"], "zero")
        self.assertEqual(profile([line], q)[0]["kind"], "gap")
        for kind in ("polyline", "spline"):
            bow = dict(type=kind, points=[[0, 0], [10, 10], [0, 10], [10, 0]], closed=True)
            hit = profile([bow], q)[0]
            self.assertEqual(hit["kind"], "crossing")
            self.assertEqual(len(hit["points"]), 1)
        rectangle = dict(type="rectangle", width=10, height=10)
        self.assertFalse(profile([rectangle, dict(line, construction=True)], q))
