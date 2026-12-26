"""F2 exact-geometry checks, independent of host documents and the UI."""

import unittest
from math import pi

from FreeCAD import Vector
import Part

from core.frames import ABS, Frame
from core.units import Quantities
from modeling.kernel import build


class PartTrial(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"half": ("length", 35)})
        self.frames = {}
        self.shapes = {}

    def make(self, name, op, **args):
        result = build(op, args, self.q, self.frames, self.shapes)
        self.assertTrue(result.isValid())
        self.shapes[name] = result
        return result

    def sketch(self, name, *elements, plane="ABS.XY"):
        return self.make(name, "sketch", plane=plane, elements=list(elements))

    def assertVolume(self, shape, expected):
        self.assertEqual(len(shape.Solids), 1)
        self.assertAlmostEqual(shape.Volume, expected, delta=1e-5)

    def plate(self):
        self.sketch("profile", dict(type="rectangle", x=-60, y=-30, width=120, height=64))
        blank = self.make("blank", "extrude", section="profile", start=0, end=10)
        self.assertVolume(blank, 76800)
        self.sketch("line", dict(type="line", x=-62, y=30, x2=62, y2=30))
        sheet = self.make("tool", "extrude", section="line", start=-2, end=12, output="Sheet")
        self.assertFalse(sheet.Solids)
        self.assertAlmostEqual(sheet.Area, 124 * 14)
        plate = self.make("plate", "trim", target="blank", tool="tool")
        self.assertVolume(plate, 72000)
        self.assertAlmostEqual(plate.BoundBox.YMax, 30)
        return plate

    def test_w1_w2_reversed_trim_driven_mirror_and_spacing_edit(self):
        plate = self.plate()
        offcut = self.make("other", "trim", target="blank", tool="tool", keep="Opposite")
        self.assertVolume(offcut, 4800)
        self.assertAlmostEqual(offcut.BoundBox.YMin, 30)
        self.frames["plate.Top"] = Frame((0, 0, 10))
        for spacing in (35, 40):
            self.q = Quantities("mm", {"half": ("length", spacing)})
            first = self.make(
                "left", "hole", plane="plate.Top", target="plate", x="-half", y=0, diameter=10
            )
            both = self.make("both", "mirror", target="left", base="plate", plane="ABS.YZ")
            self.assertVolume(first, 72000 - 250 * pi)
            self.assertVolume(both, 72000 - 500 * pi)
            cylinders = [f.Surface for f in both.Faces if isinstance(f.Surface, Part.Cylinder)]
            self.assertEqual(sorted(round(c.Center.x, 6) for c in cylinders), [-spacing, spacing])
            for c in cylinders:
                self.assertAlmostEqual(c.Radius, 5)
                self.assertAlmostEqual(c.Center.y, 0)
                self.assertAlmostEqual(abs(c.Axis.z), 1)
        self.assertVolume(plate, 72000)
        self.assertVolume(self.shapes["blank"], 76800)

    def test_pin_full_solid_partial_sheet_and_closed_sheet(self):
        points = [[-10, 0], [-10, 5], [0, 5], [0, 8], [4, 8], [4, 0]]
        section = self.sketch(
            "pin", dict(type="polyline", points=points, closed=True), plane="ABS.ZX"
        )
        before = section.exportBrepToString()
        pin = self.make("shaft", "revolve", section="pin", axis="ABS.Z", end="360 deg")
        self.assertVolume(pin, 506 * pi)
        self.assertAlmostEqual(pin.BoundBox.ZMin, -10)
        self.assertAlmostEqual(pin.BoundBox.ZMax, 4)
        self.assertAlmostEqual(pin.BoundBox.XMax, 8)
        quarter = self.make("quarter", "revolve", section="pin", start=30, end=-60, output="Sheet")
        self.assertFalse(quarter.Solids)
        self.assertAlmostEqual(quarter.Area, pin.Area / 4)
        full = self.make("full", "revolve", section="pin", output="Sheet")
        self.assertFalse(full.Solids)
        self.assertAlmostEqual(full.Area, pin.Area)
        self.assertEqual(before, section.exportBrepToString())
        self.sketch("line", dict(type="line", x=0, y=5, x2=8, y2=5), plane="ABS.ZX")
        patch = self.make("patch", "revolve", section="line", end=90, output="Sheet")
        self.assertAlmostEqual(patch.Area, 20 * pi)
        self.assertFalse(patch.Solids)

    def test_closed_extrude_nested_profiles_and_construction_line(self):
        profile = self.sketch(
            "sk",
            dict(type="circle", diameter=20),
            dict(type="circle", diameter=8),
            dict(type="line", x=-15, y=0, x2=15, y2=0, construction=True),
        )
        self.assertEqual(len(profile.Edges), 2)
        tube = self.make("tube", "extrude", section="sk", start=3, end=-2)
        self.assertVolume(tube, (100 - 16) * pi * 5)
        sheet = self.make("sheets", "extrude", section="sk", start=3, end=-2, output="Sheet")
        self.assertFalse(sheet.Solids)
        self.assertAlmostEqual(sheet.Area, 28 * pi * 5)
        self.assertAlmostEqual(profile.BoundBox.ZMin, 0)

    def test_slot_arc_connected_lines_and_interpolated_spline(self):
        self.sketch("slot", dict(type="slot", x=-10, y=0, x2=10, y2=0, width=6))
        self.assertVolume(self.make("slotBody", "extrude", section="slot"), 10 * (120 + 9 * pi))
        self.sketch(
            "arc",
            dict(type="arc", radius=4, start=0, end=180),
            dict(type="line", x=-4, y=0, x2=4, y2=0),
        )
        self.assertVolume(self.make("half", "extrude", section="arc", end=1), 8 * pi)
        spline = self.sketch("spline", dict(type="spline", points=[[0, 0], [4, 8], [10, 0]]))
        self.assertIsInstance(spline.Edges[0].Curve, Part.BSplineCurve)
        self.assertAlmostEqual(spline.distToShape(Part.Vertex(Vector(4, 8, 0)))[0], 0)
        panel = self.make("panel", "extrude", section="spline", output="Sheet", end=3)
        self.assertFalse(panel.Solids)
        self.assertIsInstance(panel.Faces[0].Surface, Part.SurfaceOfExtrusion)
        for point in ((0, 0, 3), (4, 8, 1.5), (10, 0, 0)):
            self.assertAlmostEqual(panel.distToShape(Part.Vertex(Vector(*point)))[0], 0)
        self.assertAlmostEqual(panel.BoundBox.ZMax, 3)

    def test_inclined_frame_and_inch_units(self):
        self.q = Quantities("in", {})
        plane = self.frames["tilted"] = ABS.offset((3, 5, 7), (0.6, -0.9, 0.3))
        self.sketch("sk", dict(type="rectangle", width=1, height=2), plane="tilted")
        body = self.make("body", "extrude", section="sk", plane="tilted", end="76.2 mm")
        self.assertVolume(body, 6 * 25.4**3)
        for observed, expected in zip(body.CenterOfMass, plane.point((12.7, 25.4, 38.1))):
            self.assertAlmostEqual(observed, expected)
        hole = self.make("hole", "hole", target="body", plane="tilted", x=0.5, y=1, diameter="4 mm")
        self.assertVolume(hole, body.Volume - 4 * pi * 76.2)

    def test_blind_holes_reverse_counterbore_countersink_and_mirror_body(self):
        blank = self.make("blank", "block", length=24, width=16, height=8)
        hole = dict(target="blank", x=5, y=4, diameter=4, through=False, depth=3)
        left = self.make("left", "hole", **hole)
        right = self.make("right", "mirror", target="left")
        self.assertVolume(left, 3072 - 12 * pi)
        self.assertVolume(right, left.Volume)
        self.assertFalse(right.isInside(Vector(-5, 4, 7), 1e-7, True))
        self.assertTrue(right.isInside(Vector(-5, 4, 4), 1e-7, True))
        under = self.make("under", "hole", **hole, reverse=True)
        self.assertFalse(under.isInside(Vector(5, 4, 1), 1e-7, True))
        self.assertTrue(under.isInside(Vector(5, 4, 7), 1e-7, True))
        bore = self.make("bore", "hole", **hole, style="Counterbore", head_diameter=6, head_depth=1)
        self.assertVolume(bore, 3072 - 17 * pi)
        sink = self.make("sink", "hole", **hole, style="Countersink", head_diameter=6, angle=90)
        self.assertVolume(sink, 3072 - pi * (8 + 19 / 3))
        self.assertVolume(blank, 3072)

    def test_pattern_boolean_and_selected_edge_details(self):
        self.make("blank", "block", length=20, width=10, height=10)
        self.make("hole", "hole", target="blank", x=4, y=5, diameter=2)
        repeated = self.make("three", "pattern", target="hole", base="blank", pitch=6, count=3)
        self.assertVolume(repeated, 2000 - 30 * pi)
        self.make("tool", "block", x=10, length=20, width=10, height=10)
        for mode, volume in (("Unite", 3000), ("Subtract", 1000), ("Intersect", 1000)):
            body = self.make(mode, "boolean", target="blank", tool="tool", boolean=mode)
            self.assertVolume(body, volume)
        edge = [[0, 0, 5]]
        chamfer = self.make("detail", "chamfer", target="blank", edges=edge, distance=2)
        self.assertVolume(chamfer, 1980)
        fillet = self.make("blend", "fillet", target="blank", edges=edge, radius=2)
        self.assertVolume(fillet, 2000 - 10 * (4 - pi))
        self.assertVolume(self.shapes["blank"], 2000)

    def test_primitive_volumes_and_section_boolean(self):
        self.assertVolume(self.make("c", "cylinder", diameter=8, height=3), 48 * pi)
        self.assertVolume(self.make("s", "sphere", diameter=6), 36 * pi)
        self.assertVolume(self.make("k", "cone", diameter=8, top_diameter=4, height=3), 28 * pi)
        self.sketch("bore", dict(type="circle", diameter=2))
        tube = self.make("tube", "extrude", section="bore", target="c", boolean="Subtract", end=4)
        self.assertVolume(tube, 45 * pi)

    def test_missing_and_ambiguous_references_fail_without_changing_prior_shapes(self):
        plate = self.plate()
        self.frames["plate.Top"] = Frame((0, 0, 13))
        self.sketch(
            "cross", dict(type="polyline", points=[[0, 0], [2, 2], [2, 0], [0, 2]], closed=True)
        )
        self.sketch("short", dict(type="line", x=0, y=0, x2=1, y2=0))
        self.make("stub", "extrude", section="short", output="Sheet")
        original = plate.exportBrepToString()
        for op, args, error in (
            ("extrude", dict(section="gone"), "section"),
            ("extrude", dict(section="line"), "Close"),
            ("extrude", dict(section="cross"), "intersect"),
            ("extrude", dict(section="profile", start=2, end=2), "limits"),
            ("extrude", dict(section="profile", end="45 deg"), "length"),
            ("revolve", dict(section="profile", end=361), "turn"),
            ("trim", dict(target="plate", tool="stub"), "split"),
            ("hole", dict(target="plate", x=80), "center"),
            ("hole", dict(target="plate", plane="plate.Top"), "entry face"),
            ("hole", dict(target="plate", plane="missing"), "plane"),
            ("hole", dict(target="plate", diameter=0), "positive"),
            ("fillet", dict(target="plate", edges=[[-60, -30, 0]]), "exactly one edge"),
            ("sketch", dict(elements=[dict(type="line", x2=0, y2=0)]), "distinct"),
        ):
            with self.subTest(op=op, args=args), self.assertRaisesRegex(ValueError, error):
                self.make("invalid", op, **args)
        self.assertNotIn("invalid", self.shapes)
        self.assertEqual(original, plate.exportBrepToString())
