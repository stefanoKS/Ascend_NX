"""Curvature-preserving relief, die impressions, oriented stock and isolation."""

from math import asin, pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import ABS
from core.model import Document
from core.rigid import inverse
from core.units import Quantities
from detailing.isolation import plan_isolation
from detailing.kernel import build
from modeling.sections import placed


class Imprint(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Relief": ("length", "2 mm")})
        self.frames = {"frame": ABS.offset((15, 26, 1), (0.3, 0.7, 0.9))}
        corners = [Vector(0, -3, 5), Vector(0, 3, 5), Vector(0, 3, 15), Vector(0, -3, 15)]
        self.shapes = {
            "block": Part.makeBox(40, 30, 10, Vector(-20, -15, 0)),
            "circle": Part.makeCircle(3),
            "shaft": Part.makeCylinder(10, 20),
            "ball": Part.makeSphere(10),
            "loop": Part.makePolygon(corners + corners[:1]),
            "tool": Part.makeCylinder(4, 10, Vector(0, 0, 7)),
        }

    def make(self, op, **args):
        return build(op, args, self.q, self.frames, self.shapes)

    def test_positive_and_negative_offsets_on_three_supports(self):
        def integral(r):
            # Area under the front half of a circle across a 6 mm wide strip.
            return 3 * sqrt(r * r - 9) + r * r * asin(3 / r)

        for height in (-2, 2):
            flat = self.make("offset_emboss", target="block", section="circle", distance=height)
            self.assertAlmostEqual(flat.Volume, 12000 + 9 * pi * height)
            curved = self.make(
                "offset_emboss", target="shaft", section="loop", plane="ABS.YZ", distance=height
            )
            self.assertAlmostEqual(
                curved.Volume, 2000 * pi + 10 * (integral(10 + height) - integral(10))
            )
            point = Part.Vertex(Vector(sqrt((10 + height) ** 2 - 4), 2, 10))
            self.assertLess(curved.Shells[0].distToShape(point)[0], 1e-7)
            cap = self.make("offset_emboss", target="ball", section="circle", distance=height)
            radii = [f.Surface.Radius for f in cap.Faces if isinstance(f.Surface, Part.Sphere)]
            self.assertCountEqual(radii, [10, 10 + height])
            self.assertTrue(cap.isInside(Vector(0, 0, 10 + height - 0.01), 1e-7, False))
            self.assertFalse(cap.isInside(Vector(0, 0, 10 + height + 0.01), 1e-7, False))

    def test_impression_retained_material_and_clearances(self):
        before = self.shapes["tool"].exportBrepToString()
        for clearance in (0, 0.5):
            result = self.make("emboss_body", target="block", tool="tool", clearance=clearance)
            self.assertAlmostEqual(
                result.Volume, 12000 - pi * (4 + clearance) ** 2 * (3 + clearance)
            )
            self.assertTrue(result.isInside(Vector(0, 0, 6.99 - clearance), 1e-7, False))
            self.assertFalse(result.isInside(Vector(0, 0, 7.01 - clearance), 1e-7, False))
        self.assertEqual(before, self.shapes["tool"].exportBrepToString())
        with self.assertRaisesRegex(ValueError, "Remaining wall"):
            self.make("emboss_body", target="block", tool="tool", clearance=0.5, minimum_wall=7)

    def test_reject_overhang_breakthrough_and_invalid_selection(self):
        self.shapes["through"] = Part.makeCylinder(5, 12, Vector(0, 0, -1))
        self.shapes["over"] = Part.makeCircle(8, Vector(18, 0, 0))
        self.shapes["open"] = Part.makeLine(Vector(), Vector(10, 0, 0))
        for op, args in (
            ("offset_emboss", dict(target="shaft", section="loop", plane="ABS.YZ", distance=-8)),
            ("offset_emboss", dict(target="shaft", section="loop", plane="ABS.XY")),
            ("offset_emboss", dict(target="block", section="over")),
            ("offset_emboss", dict(target="block", section="open")),
            ("offset_emboss", dict(target="ball", section="circle", distance=0)),
            ("emboss_body", dict(target="block", tool="through")),
            ("emboss_body", dict(target="block", tool="block")),
            ("emboss_body", dict(target="block", tool="tool", clearance=-1)),
            ("tooling_box", dict(targets=[])),
            ("tooling_box", dict(targets=["block", "block"])),
            ("tooling_box", dict(targets=["circle"])),
            ("tooling_box", dict(targets=["ball"], z_minus=-1)),
        ):
            with self.subTest(op=op, args=args), self.assertRaises(ValueError):
                self.make(op, **args)

    def test_rotated_tooling_box_six_clearances_and_multiple_bodies(self):
        f = self.frames["frame"]
        self.shapes["first"] = placed(Part.makeBox(10, 12, 8), f)
        self.shapes["last"] = placed(Part.makeSphere(2, Vector(18, 5, -2)), f)
        stock = self.make(
            "tooling_box",
            targets=["first", "last"],
            frame="frame",
            x_minus=1,
            x_plus="Relief",
            y_minus=3,
            y_plus=4,
            z_minus=5,
            z_plus=6,
        )
        self.assertAlmostEqual(stock.Volume, 23 * 19 * 23, places=5)
        for name in ("first", "last"):
            self.assertFalse(self.shapes[name].cut(stock).Solids)
        limits = placed(stock.copy(), inverse(f)).optimalBoundingBox(False, False)
        for bound, want in (
            ("XMin", -1),
            ("XMax", 22),
            ("YMin", -3),
            ("YMax", 16),
            ("ZMin", -9),
            ("ZMax", 14),
        ):
            self.assertAlmostEqual(getattr(limits, bound), want, places=6)

    def test_native_curvature_change_keeps_normal_height(self):
        d = Document()
        self.addCleanup(d.close)
        shaft = d.create("cylinder", "Shaft", diameter=20, height=20)
        loop = d.create("curve_circle", "Round marker", plane="ABS.YZ", y=10, radius=3)
        args = dict(target=shaft, section=loop, plane="ABS.YZ", distance=2)
        relief = d.create("offset_emboss", "Relief", **args)
        self.assertAlmostEqual(d.active.shapes[relief].BoundBox.XMax, 12)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Emboss.FCStd"
            d.save(path)
            loaded = Document.open(path)
            self.addCleanup(loaded.close)
            loaded.revise(shaft, diameter=28)
            shape = loaded.active.shapes[relief]
            self.assertAlmostEqual(shape.BoundBox.XMax, 16)
            cylinder_radii = {
                round(f.Surface.Radius, 6)
                for f in shape.Faces
                if isinstance(f.Surface, Part.Cylinder)
            }
            self.assertEqual(cylinder_radii, {3, 14, 16})
            before = loaded.state(), loaded.depth
            with self.assertRaisesRegex(ValueError, "silhouette"):
                loaded.revise(shaft, diameter=5)
            self.assertEqual((loaded.state(), loaded.depth), before)
            loaded.undo()
            self.assertAlmostEqual(loaded.active.shapes[relief].BoundBox.XMax, 12)

    def test_impression_retention_switch_and_stock_regeneration(self):
        d = Document()
        self.addCleanup(d.close)
        block = d.create("block", "Stock", x=-20, y=-15, length=40, width=30, height=10)
        cutter = d.create("cylinder", "Die", z=7, diameter=8, height=10)
        imprint = d.create("emboss_body", "Seat", target=block, tool=cutter, retain_tool=True)
        self.assertCountEqual(d.active.outputs, [cutter, imprint])
        d.revise(imprint, retain_tool=False)
        self.assertCountEqual(d.active.outputs, [imprint])
        box = d.create("tooling_box", "Envelope", targets=[cutter, imprint], x_plus=1)
        self.assertCountEqual(d.active.outputs, [imprint, box])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Tool.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            opened.revise(cutter, z=6)
            self.assertAlmostEqual(opened.active.shapes[box].BoundBox.ZMax, 18)
            self.assertAlmostEqual(opened.active.shapes[imprint].Volume, 12000 - 64 * pi)
            opened.undo()
            self.assertAlmostEqual(opened.active.shapes[box].BoundBox.ZMax, 19)

    def test_independent_shape_snapshot_preserves_color_axis_and_history(self):
        d = Document()
        self.addCleanup(d.close)
        shape = d.commit(
            d.plan_feature(
                "cylinder", "Parent", dict(diameter=20, height=10), color=[0.2, 0.4, 0.7]
            )
        )
        curve = d.create("curve_circle", "Wire", radius=6)
        before = d.state()
        plan = plan_isolation(d, "Copies", [shape, curve], keep_original=False)
        self.assertEqual(d.state(), before)
        frozen = d.commit(plan)
        wire = next(k for k in d.active.outputs if k != frozen)
        self.assertCountEqual(d.active.outputs, [frozen, wire])
        self.assertEqual(d.active.outputs[frozen]["color"], [0.2, 0.4, 0.7])
        self.assertEqual(d.active.parents[frozen], [])
        self.assertEqual(d.active.parents[wire], [])
        self.assertEqual(d.ref(frozen + ".Axis"), d.ref(shape + ".Axis"))
        d.undo()
        self.assertEqual(d.state(), before)
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Independent.FCStd"
            d.save(path)
            loaded = Document.open(path)
            self.addCleanup(loaded.close)
            loaded.revise(shape, diameter=40, z=18)
            loaded.revise(curve, radius=4)
            self.assertAlmostEqual(loaded.active.shapes[frozen].Volume, 1000 * pi)
            self.assertAlmostEqual(loaded.active.shapes[wire].Length, 12 * pi)
            self.assertAlmostEqual(loaded.ref(frozen + ".Axis").o[2], 0)
            self.assertAlmostEqual(loaded.ref(shape + ".Axis").o[2], 18)
            copy = loaded.commit(plan_isolation(loaded, "New copy", [frozen]))
            self.assertCountEqual(loaded.active.outputs, [frozen, wire, copy])
            for selected in ([], ["lost"], [wire, wire]):
                with self.assertRaises(ValueError):
                    plan_isolation(loaded, "Invalid", selected)
