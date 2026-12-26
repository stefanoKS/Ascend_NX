"""Editable, directed curves measured against independent analytic cases."""

from math import pi, radians, sqrt, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import ABS, Frame
from core.model import Document
from core.units import Quantities
from modeling.kernel import build


class CurveChecks(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Pitch": ("length", 8)})
        self.frames = {}
        self.shapes = {}

    def make(self, key, op, **args):
        result = build(op, args, self.q, self.frames, self.shapes)
        self.assertTrue(result.isValid())
        self.shapes[key] = result
        return result

    def xyz(self, point, expected):
        self.assertLess((point - Vector(*expected)).Length, 1e-6)

    def test_explicit_frames_points_and_analytic_conics(self):
        self.frames["a"] = Frame((5, 6, 7))
        self.frames["b"] = Frame((9, 9, 7))
        line = self.make("line", "curve_line", start_ref="a", end_ref="b")
        self.assertAlmostEqual(line.Length, 5)
        self.frames["xy"] = ABS.offset((12, 4, 3), (pi / 2, 0, 0))
        arc = self.make("arc", "curve_arc", plane="xy", radius=5, start=-90, end=0)
        self.xyz(arc.firstVertex(True).Point, (12, 4, -2))
        self.xyz(arc.lastVertex(True).Point, (17, 4, 3))
        self.assertAlmostEqual(arc.Length, 2.5 * pi)
        ellipse = self.make("ellipse", "ellipse", major="1 in", minor=10, x=3)
        self.assertIsInstance(ellipse.Curve, Part.Ellipse)
        self.assertAlmostEqual(ellipse.Curve.MajorRadius, 25.4)
        self.assertAlmostEqual(ellipse.Curve.MinorRadius, 10)
        circle = self.make("circle", "curve_circle", radius=6)
        self.assertAlmostEqual(circle.Length, 12 * pi)
        offset = self.make("offset", "offset_curve", source="circle", distance=-2)
        self.assertAlmostEqual(offset.Length, 8 * pi)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.make("bad", "curve_line", start_ref="a", end_ref="a")
        with self.assertRaisesRegex(ValueError, "length"):
            self.make("bad", "curve_arc", radius="10 deg")

    def test_point_polygon_ellipse_sketch_support(self):
        p = dict(type="sketch_point", x=3, y=4)
        shape = self.make("points", "sketch", elements=[p], plane="ABS.ZX")
        self.xyz(shape.Point, (4, 0, 3))
        el = dict(type="sketch_ellipse", major=8, minor=4, rotation=90)
        outline = self.make("outline", "sketch", elements=[p, el])
        self.assertEqual(len(outline.Edges), 1)
        self.assertAlmostEqual(outline.BoundBox.XLength, 8)
        self.assertAlmostEqual(outline.BoundBox.YLength, 16)
        hexagon = dict(type="polygon", radius=10, sides=6)
        self.make("hex", "sketch", elements=[hexagon])
        hex_body = self.make("block", "extrude", section="hex", end=4)
        self.assertAlmostEqual(hex_body.Volume, 600 * sqrt(3))
        with self.assertRaisesRegex(ValueError, "integer"):
            self.make("bad", "sketch", elements=[hexagon | {"sides": 3.5}])

    def test_directed_compound_stations_split_extend_trim_simplify(self):
        self.make("one", "curve_line", x2=4, z2=0)
        self.make("two", "curve_line", x=4, x2=10, z2=0)
        self.make("chain", "composite", sections=["one", "two"])
        self.make("rev", "reverse_curve", source="chain")
        points = self.make("stations", "point_set", guide="rev", count=6)
        self.assertEqual([round(v.Point.x, 6) for v in points.Vertexes], [10, 8, 6, 4, 2, 0])
        divided = self.make("division", "divide_curve", source="rev", count=5)
        self.assertEqual(len(divided.Edges), 5)
        self.assertAlmostEqual(divided.Length, 10)
        reduced = self.make("reduced", "simplify_curve", source="division", tolerance=0.001)
        self.assertEqual(len(reduced.Edges), 1)
        self.assertAlmostEqual(reduced.Length, 10)
        trim = self.make("trim", "trim_curve", source="rev", start=2, end=9)
        self.xyz(trim.OrderedVertexes[0].Point, (8, 0, 0))
        self.xyz(trim.OrderedVertexes[-1].Point, (1, 0, 0))
        extended = self.make("long", "extend_curve", source="trim", distance=4)
        self.xyz(extended.OrderedVertexes[-1].Point, (-3, 0, 0))
        with self.assertRaisesRegex(ValueError, "Segment 2"):
            self.make("bad", "composite", sections=["two", "one"])
        with self.assertRaisesRegex(ValueError, "distances"):
            self.make("bad", "trim_curve", source="chain", start=-1, end=5)

    def test_helix_pitch_handedness_and_axial_taper(self):
        for left, taper in ((False, 0), (True, 5), (False, -5)):
            h = self.make("h", "helix", radius=8, turns=1.25, pitch="Pitch", left=left, taper=taper)
            self.xyz(h.OrderedVertexes[0].Point, (8, 0, 0))
            end = 8 + 10 * tan(radians(taper))
            self.xyz(h.OrderedVertexes[-1].Point, (0, -end if left else end, 10))
        with self.assertRaisesRegex(ValueError, "axis"):
            self.make("bad", "helix", radius=4, turns=2, pitch="Pitch", taper=-45)

    def test_t17_self_intersection_identifies_the_crossing_pair(self):
        self.make("a", "curve_line", x2=10, y2=10, z2=0)
        self.make("b", "curve_line", x=10, y=10, x2=0, y2=10, z2=0)
        self.make("c", "curve_line", x=0, y=10, x2=10, y2=0, z2=0)
        with self.assertRaisesRegex(ValueError, "Segment 3.*segment 1"):
            self.make("bad", "composite", sections=["a", "b", "c"])
        self.make("c", "curve_line", x=0, y=10, x2=-2, y2=0, z2=0)
        self.assertEqual(len(self.make("repaired", "composite", sections=["a", "b", "c"]).Edges), 3)

    def test_through_points_fit_and_end_tangents(self):
        points = [[0, 0, 0], [5, 6, 2], [11, 1, 3], [14, -2, 9]]
        spline = self.make("s", "studio_spline", points=points, axis="ABS.X", axis2="ABS.Z")
        self.xyz(spline.tangentAt(spline.FirstParameter), (1, 0, 0))
        self.xyz(spline.tangentAt(spline.LastParameter), (0, 0, 1))
        approx = self.make("fit", "fit_curve", points=points, tolerance=0.01)
        for coordinates in points:
            p = Part.Vertex(Vector(*coordinates))
            self.assertLess(spline.distToShape(p)[0], 1e-6)
            self.assertLessEqual(approx.distToShape(p)[0], 0.01)
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.make("bad", "studio_spline", points=[[0, 0, 0], [0, 0, 0], [1, 0, 0]])

    def test_t17_bridge_matching_tangent_and_curvature_vectors(self):
        self.make("a", "curve_arc", radius=5, start=-90, end=0)
        self.make("b", "curve_arc", x=4, y=10, radius=3, start=0, end=90)
        for order in ("G0", "G1", "G2"):
            bridge = self.make("joint", "bridge", source="a", second="b", continuity=order)
            u, v = bridge.ParameterRange
            self.xyz(bridge.valueAt(u), (5, 0, 0))
            self.xyz(bridge.valueAt(v), (7, 10, 0))
            if order != "G0":
                self.xyz(bridge.tangentAt(u), (0, 1, 0))
                self.xyz(bridge.tangentAt(v), (0, 1, 0))
            if order == "G2":
                self.xyz(bridge.centerOfCurvatureAt(u), (0, 0, 0))
                self.xyz(bridge.centerOfCurvatureAt(v), (4, 10, 0))

    def test_projection_intersection_and_closed_point_spacing(self):
        self.make("body", "cylinder", diameter=20, z=-5, height=10)
        trace = self.make("trace", "intersection_curve", source="body")
        self.assertAlmostEqual(trace.Length, 20 * pi)
        vertices = self.make("samples", "point_set", guide="trace", count=4)
        self.assertEqual(len(vertices.Vertexes), 4)
        for v in vertices.Vertexes:
            self.assertAlmostEqual(v.Point.Length, 10)
        self.make("line", "curve_line", x=2, y=-5, z=8, x2=2, y2=5, z2=8)
        self.frames["diagonal"] = ABS.offset((0, 0, 0), (0, pi / 4, 0))
        projected = self.make("proj", "project_curve", source="line", direction="diagonal")
        self.assertAlmostEqual(projected.BoundBox.XMin, -6)
        self.assertAlmostEqual(projected.BoundBox.ZMax, 0)
        with self.assertRaisesRegex(ValueError, "parallel"):
            self.make("bad", "project_curve", source="line", direction="ABS.X")

    def test_curved_projection_normal_and_vector_return_distinct_branches(self):
        self.shapes["cylinder"] = next(
            f for f in Part.makeCylinder(10, 10).Faces if isinstance(f.Surface, Part.Cylinder)
        )
        self.make("line", "curve_line", x=15, y=3, z=2, x2=15, y2=3, z2=8)
        args = dict(source="line", tool="cylinder")
        normal = self.make("normal", "project_curve", **args)
        self.xyz(normal.CenterOfMass, (50 / sqrt(26), 10 / sqrt(26), 5))
        vector = self.make("vector", "project_curve", direction="ABS.X", **args)
        self.assertEqual(len(vector.Wires), 2)
        for edge in vector.Edges:
            self.assertAlmostEqual(abs(edge.CenterOfMass.x), sqrt(91))
            self.assertAlmostEqual(edge.CenterOfMass.y, 3)
        with self.assertRaisesRegex(ValueError, "one connected"):
            self.make("bad", "tube", guide="vector")

    def test_t17_parent_csys_drives_projection_bridge_sewn_surfaces_and_restart(self):
        d = Document()
        self.addCleanup(d.close)
        base = d.add("csys", "Fixture")

        def line(name, a, b):
            return d.create("curve_line", name, frame=base, x=a, y=0, z=5, x2=b, y2=0, z2=5)

        left = line("Left", -20, -10)
        right = line("Right", 10, 20)
        bridge = d.create("bridge", "Tangent", source=left, second=right, continuity="G1")
        trace = d.create("project_curve", "Trace", source=bridge, plane=base + ".XY")
        panels = [
            d.create("extrude", f"Wall {i}", section=s, plane=base + ".XY", end=8, output="Sheet")
            for i, s in enumerate((left, bridge, right), 1)
        ]
        joined = d.create("sew", "Cover", tools=panels, output="Sheet")
        self.assertAlmostEqual(d.active.shapes[joined].Area, 320)
        d.edit(base, offset=(42, -6, 10), angles=(0, 0, 90))
        self.xyz(d.active.shapes[trace].CenterOfMass, (42, -6, 10))
        self.xyz(d.active.shapes[joined].CenterOfMass, (42, -6, 19))
        d.undo()
        self.xyz(d.active.shapes[joined].CenterOfMass, (0, 0, 9))
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder, "Network.FCStd")
            d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            self.assertEqual(fresh.active.parents[joined], panels)
            self.xyz(fresh.active.shapes[joined].CenterOfMass, (42, -6, 19))
            self.xyz(fresh.active.shapes[trace].CenterOfMass, (42, -6, 10))
