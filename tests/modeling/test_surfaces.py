"""T05 and T17 sweeps, curve networks and sewed topology."""

from math import cos, pi, sin, sqrt
import unittest

from FreeCAD import Vector
import Part

from core.units import Quantities
from modeling.kernel import build
from modeling.surfaces import free_edges


class SurfaceChecks(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Wall": ("length", 2)})
        self.shapes = {}

    def make(self, key, op, **args):
        shape = build(op, args, self.q, {}, self.shapes)
        self.assertTrue(shape.isValid())
        self.shapes[key] = shape
        return shape

    def line(self, key, start, end):
        return self.make(
            key, "curve_line", x=start[0], y=start[1], z=start[2], x2=end[0], y2=end[1], z2=end[2]
        )

    def assertOn(self, shape, point):
        self.assertLess(shape.distToShape(Part.Vertex(Vector(*point)))[0], 1e-6)

    def test_t17_straight_solid_strip_and_hollow_tube(self):
        self.line("rail", (0, 0, 0), (0, 0, 80))
        self.line("segment", (-5, 0, 0), (5, 0, 0))
        self.make(
            "box", "sketch", elements=[dict(type="rectangle", x=-5, y=-2, width=10, height=4)]
        )
        solid = self.make("rod", "sweep", section="box", guide="rail")
        self.assertAlmostEqual(solid.Volume, 3200)
        strip = self.make("strip", "sweep", section="segment", guide="rail", output="Sheet")
        self.assertAlmostEqual(strip.Area, 800)
        self.assertFalse(strip.Solids)
        tube = self.make("tube", "tube", guide="rail", diameter=12, bore=8)
        self.assertAlmostEqual(tube.Volume, 1600 * pi)
        self.assertEqual(
            sorted(
                round(f.Surface.Radius, 6)
                for f in tube.Faces
                if isinstance(f.Surface, Part.Cylinder)
            ),
            [4, 6],
        )
        with self.assertRaisesRegex(ValueError, "Close section"):
            self.make("bad", "sweep", section="segment", guide="rail")
        with self.assertRaisesRegex(ValueError, "Bore"):
            self.make("bad", "tube", guide="rail", diameter=10, bore=12)

    def test_t17_hollow_tangent_bend_and_tight_radius(self):
        self.line("lead", (30, -20, 0), (30, 0, 0))
        self.make("bend", "curve_arc", radius=30, start=0, end=90)
        guide = self.make("path", "composite", sections=["lead", "bend"])
        self.assertAlmostEqual(guide.Length, 20 + 15 * pi)
        tube = self.make("pipe", "tube", guide="path", diameter=12, bore=8)
        self.assertAlmostEqual(tube.Volume, (20 + 15 * pi) * 20 * pi, delta=1e-4)
        for r, inside in ((30, False), (35, True), (37, False)):
            p = Vector(r / sqrt(2), r / sqrt(2), 0)
            self.assertEqual(tube.isInside(p, 1e-7, True), inside)
        original = tube.exportBrepToString()
        with self.assertRaisesRegex(ValueError, "segment 2"):
            self.make("bad", "tube", guide="path", diameter=62)
        self.assertEqual(tube.exportBrepToString(), original)
        self.line("corner", (30, 0, 0), (40, 0, 0))
        self.make("kink", "composite", sections=["lead", "corner"])
        with self.assertRaisesRegex(ValueError, "tangent"):
            self.make("bad", "tube", guide="kink")

    def test_t17_quarter_turn_preserves_asymmetric_profile_in_both_directions(self):
        self.make("rail", "curve_arc", radius=30, start=0, end=90)
        corners = [[0, 30], [0, 39], [2, 39], [2, 33], [4, 33], [4, 30]]
        profile = dict(type="polyline", points=corners, closed=True)
        self.make("asymmetric", "sketch", plane="ABS.ZX", elements=[profile])
        for reverse in (True, False):
            for mode in ("Transport", "Frenet"):
                swept = self.make(
                    "result",
                    "sweep",
                    section="asymmetric",
                    guide="rail",
                    reverse=reverse,
                    orientation=mode,
                )
                # The two bands have area 18 and 6, at radii 34.5 and 31.5.
                self.assertAlmostEqual(swept.Volume, 405 * pi)
                for z, r in corners:
                    for pt in ((r, 0, z), (0, r, z)):
                        self.assertLess(
                            min((v.Point - Vector(*pt)).Length for v in swept.Vertexes), 1e-6
                        )
                for r, z, inside in ((37, 1, True), (37, 3, False), (31, 3, True)):
                    self.assertEqual(
                        swept.isInside(Vector(r / sqrt(2), r / sqrt(2), z), 1e-7, True), inside
                    )

    def test_t17_two_guide_rational_transition_and_crossing_errors(self):
        self.line("base", (0, 0, 0), (20, 0, 0))
        self.shapes["arch"] = Part.Arc(
            Vector(0, 20, 0), Vector(10, 20, 10), Vector(20, 20, 0)
        ).toShape()
        self.line("left", (0, 0, 0), (0, 20, 0))
        self.line("right", (20, 0, 0), (20, 20, 0))
        args = dict(sections=["base", "arch"], guides=["left", "right"])
        transition = self.make("transition", "swept", **args)
        self.assertEqual(len(transition.Faces), 1)
        self.assertFalse(transition.Solids)
        for i in range(17):
            angle = i * pi / 16
            self.assertOn(transition, (10 + 10 * cos(angle), 20, 10 * sin(angle)))
            self.assertOn(transition, (20 * i / 16, 0, 0))
        self.line("short", (20, 0, 0), (20, 19, 0))
        with self.assertRaisesRegex(ValueError, "Section 2 and guide 2"):
            self.make("bad", "swept", sections=args["sections"], guides=["left", "short"])
        with self.assertRaisesRegex(ValueError, "out of order"):
            self.make("bad", "curve_mesh", sections=args["sections"], guides=["right", "left"])

    def test_t17_nine_intersections_preserve_all_six_spline_rails(self):
        points = [[[15 * i, 20 * j, 4 * ((i + j) % 3)] for i in range(3)] for j in range(3)]
        sections, guides = [], []
        for i in range(3):
            sections.append(f"S{i}")
            guides.append(f"G{i}")
            self.make(sections[i], "studio_spline", points=points[i])
            self.make(guides[i], "studio_spline", points=[row[i] for row in points])
        sheet = self.make("net", "curve_mesh", sections=sections, guides=guides)
        self.assertEqual(len(sheet.Faces), 4)
        self.assertEqual(len(free_edges(sheet)), 8)
        for ref in sections + guides:
            for p in self.shapes[ref].discretize(Number=13):
                self.assertOn(sheet, tuple(p))

    def test_loft_ruled_and_ordered_single_guide(self):
        self.line("guide", (0, 0, 0), (0, 0, 80))
        sections = ["first", "middle", "last"]
        for name, z in zip(sections, (0, 40, 80)):
            self.make(name, "curve_circle", radius=5, z=z)
        loft = self.make("loft", "through_curves", sections=sections, ruled=True, output="Solid")
        self.assertAlmostEqual(loft.Volume, 2000 * pi, delta=1e-4)
        swept = self.make("swept", "swept", sections=sections, guides=["guide"], output="Solid")
        self.assertAlmostEqual(swept.Volume, 2000 * pi, delta=1e-4)
        with self.assertRaisesRegex(ValueError, "out of order"):
            self.make("bad", "swept", sections=sections[::-1], guides=["guide"])
        self.line("one", (-5, 0, 0), (5, 0, 0))
        self.line("two", (-10, 0, 30), (10, 0, 30))
        ruled = self.make("ruled", "ruled", section="one", second="two")
        self.assertAlmostEqual(ruled.Area, 450)
        self.assertOn(ruled, (7.5, 0, 15))

    def test_t05_sew_cube_report_open_boundary_and_unsew(self):
        cube = Part.makeBox(10, 10, 10)
        tools = []
        for i, face in enumerate(cube.Faces):
            self.shapes[str(i)] = face.copy()
            tools.append(str(i))
        closed = self.make("closed", "sew", tools=tools, output="Solid")
        self.assertEqual(len(closed.Solids), 1)
        self.assertAlmostEqual(closed.Volume, 1000)
        self.assertEqual(len(free_edges(closed)), 0)
        separate = self.make("open", "unsew", target="closed")
        self.assertEqual(len(separate.Faces), 6)
        self.assertEqual(len(separate.Edges), 24)
        self.assertFalse(separate.Solids)
        five = self.make("five", "sew", tools=tools[:-1])
        self.assertEqual(len(free_edges(five)), 4)
        with self.assertRaisesRegex(ValueError, "4 free edges"):
            self.make("bad", "sew", tools=tools[:-1], output="Solid")
        self.shapes["5"] = self.shapes["5"].translated(Vector(0, 0, 0.1))
        with self.assertRaisesRegex(ValueError, "connected"):
            self.make("bad", "sew", tools=tools, output="Solid")

    def test_bounded_plane_offsets_thickness_and_normal_reversal(self):
        self.make("ring", "curve_circle", radius=2)
        self.make(
            "box", "sketch", elements=[dict(type="rectangle", x=-5, y=-5, width=10, height=10)]
        )
        face = self.make("base", "bounded_plane", sections=["box", "ring"])
        self.assertAlmostEqual(face.Area, 100 - 4 * pi)
        self.make("other", "reverse_surface", target="base")
        offset = self.make("offset", "offset_surface", target="other", distance="Wall")
        self.assertAlmostEqual(offset.CenterOfMass.z, -2)
        wall = self.make("thick", "thicken", target="base", distance="Wall", symmetric=True)
        self.assertAlmostEqual(wall.Volume, 200 - 8 * pi)
        self.assertAlmostEqual(wall.BoundBox.ZMin, -1)
        self.assertAlmostEqual(wall.BoundBox.ZMax, 1)
        with self.assertRaisesRegex(ValueError, "length"):
            self.make("bad", "offset_surface", target="base", distance="2 rad")

    def test_retained_point_selects_trim_region_and_nonplanar_fill(self):
        points = [[0, 0, 0], [10, 0, 0], [10, 10, 2], [0, 10, 0]]
        sides = []
        for i, point in enumerate(points):
            sides.append(str(i))
            self.line(sides[-1], point, points[(i + 1) % 4])
        filled = self.make("filled", "fill", sections=sides)
        for p in points:
            self.assertOn(filled, p)
        self.make(
            "outline", "sketch", elements=[dict(type="rectangle", x=-5, y=-5, width=10, height=10)]
        )
        self.make("patch", "bounded_plane", sections=["outline"])
        self.make("circle", "curve_circle", radius=3, z=5)
        for x, area in ((0, 9 * pi), (4, 100 - 9 * pi)):
            result = self.make(
                "retained", "trim_sheet", target="patch", tool="circle", keep_point=[x, 0, 0]
            )
            self.assertAlmostEqual(result.Area, area, delta=1e-5)
        with self.assertRaisesRegex(ValueError, "retained region"):
            self.make("bad", "trim_sheet", target="patch", tool="circle", keep_point=[10, 0, 0])

    def test_through_points_and_pole_grid(self):
        points = [[x, y, (x * y) / 20] for x in (0, 10, 20) for y in (0, 10, 20)]
        for poles in (True, False):
            result = self.make("patch", "through_points", points=points, columns=3, poles=poles)
            for p in points:
                self.assertOn(result, p)
        with self.assertRaisesRegex(ValueError, "rectangular"):
            self.make("bad", "through_points", points=points, columns=2)
