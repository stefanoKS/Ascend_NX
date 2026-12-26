"""Analytical volume, pose, material-side and recovery checks for P04/P05."""

from math import dist, pi, radians, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import ABS, Frame
from core.model import Document
from core.units import Quantities
from detailing.kernel import build


class Details(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Rise": ["length", "0.5 in"]})
        self.frames = {
            "mid": Frame((0, 0, 5)),
            "top": Frame((0, 0, 10)),
            "source": Frame((5, 0, 0)),
            "end": ABS.offset((0, 40, 6), (0, 0, pi / 2)),
        }
        self.box = Part.makeBox(40, 30, 10, Vector(-20, -15, 0))
        self.shapes = {
            "box": self.box,
            "shaft": Part.makeCylinder(10, 20),
            "block": Part.makeBox(6, 4, 2, Vector(5, 0, 0)),
            "sheet": Part.makePlane(70, 50, Vector(-35, -25, 3)),
            "small": Part.makePlane(2, 5, Vector(0, 0, 2)),
            "loop": Part.Wire([Part.makeCircle(5, Vector(0, 0, 15))]),
            "line": Part.makeLine(Vector(-10, 0, 10), Vector(10, 0, 10)),
            "bent": Part.makePolygon([Vector(-10, 0, 0), Vector(0, 0, 0), Vector(0, 10, 0)]),
        }

    def edit(self, op, **args):
        if op not in ("thin_extrude", "geometry_pattern"):
            args.setdefault("target", "box")
        return build(op, args, self.q, self.frames, self.shapes)

    def test_split_keeps_both_and_divide_keeps_material(self):
        for args, expected in [
            (dict(plane="mid"), [6000, 6000]),
            (dict(tool="sheet"), [3600, 8400]),
        ]:
            split = self.edit("split", **args)
            self.assertEqual(sorted(round(s.Volume, 6) for s in split.Solids), expected)
            self.assertTrue(all(s.isClosed() for s in split.Solids))
            self.assertAlmostEqual(split.Volume, self.box.Volume)
        divided = self.edit("divide_face", section="loop", face="Top")
        self.assertEqual(len(divided.Faces), 7)
        self.assertTrue(any(abs(f.Area - 25 * pi) < 1e-7 for f in divided.Faces))
        self.assertAlmostEqual(divided.Volume, 12000)
        self.assertEqual(len(self.box.Faces), 6)

    def test_scale_fixity_offsets_and_shell_opening(self):
        scaled = self.edit("scale_body", factor=1.5, frame="top")
        self.assertAlmostEqual(scaled.Volume, 12000 * 1.5**3)
        self.assertAlmostEqual(scaled.BoundBox.ZMax, 10)
        self.assertAlmostEqual(scaled.BoundBox.ZMin, -5)
        for d in (-1, 2):
            body = self.edit("offset_body", distance=d)
            self.assertAlmostEqual(body.Volume, (40 + 2 * d) * (30 + 2 * d) * (10 + 2 * d))
            self.assertAlmostEqual(body.BoundBox.XMin, -20 - d)
        for outward, expected, wall in [
            (False, 12000 - 36 * 26 * 8, 19),
            (True, 44 * 34 * 12 - 12000, 21),
        ]:
            shell = self.edit("shell", outward=outward, thickness=2)
            self.assertAlmostEqual(shell.Volume, expected)
            self.assertFalse(shell.isInside(Vector(0, 0, 9.99), 1e-6, False))
            self.assertTrue(shell.isInside(Vector(wall, 0, 6), 1e-6, False))
        self.assertEqual(self.box.BoundBox.ZMin, 0)
        self.assertEqual(self.box.BoundBox.ZMax, 10)

    def test_draft_taper_both_sides_of_neutral_section(self):
        for angle, plane, z0 in [(10, "ABS.XY", 0), (-10, "ABS.XY", 0), (10, "mid", 5)]:
            slope = tan(radians(angle))
            body = self.edit("draft", face="Right", plane=plane, angle=angle)
            self.assertAlmostEqual(body.Volume, 12000 - 30 * 10 * (5 - z0) * slope)
            for z in (0.1, 5, 9.9):
                x = 20 - (z - z0) * slope
                self.assertTrue(body.isInside(Vector(x - 0.01, 0, z), 1e-6, False))
                self.assertFalse(body.isInside(Vector(x + 0.01, 0, z), 1e-6, False))

    def test_pocket_boss_rounded_slot_and_profile_relief(self):
        pocket = self.edit("pocket", length=20, width=10, depth=4)
        self.assertAlmostEqual(pocket.Volume, 12000 - 20 * 10 * 4)
        self.assertTrue(pocket.isInside(Vector(0, 0, 5.99), 1e-6, False))
        self.assertFalse(pocket.isInside(Vector(0, 0, 6.01), 1e-6, False))
        boss = self.edit("boss", height="Rise", diameter=12)
        self.assertAlmostEqual(boss.Volume, 12000 + 36 * pi * 12.7)
        self.assertAlmostEqual(boss.BoundBox.ZMax, 22.7)
        slot = self.edit("slot_cut", length=24, width=10, depth=2)
        self.assertAlmostEqual(slot.Volume, 12000 - 2 * (14 * 10 + 25 * pi))
        opened = self.edit("slot_cut", length=24, width=10, depth=2, x=18)
        self.assertAlmostEqual(opened.Volume, 12000 - 2 * (9 * 10 + 25 * pi / 2))
        self.assertFalse(opened.isInside(Vector(19.99, 0, 9), 1e-6, False))
        for h in (-2, 3):
            relief = self.edit("emboss", section="loop", distance=h)
            self.assertAlmostEqual(relief.Volume, 12000 + 25 * pi * h)

    def test_single_and_contour_rib_thin_wall_material_side(self):
        for side, y0, area in (("Center", -1, 40), ("Left", 0, 36), ("Right", -2, 44)):
            thin = self.edit("thin_extrude", section="line", side=side, height=5)
            self.assertAlmostEqual(thin.Volume, 20 * 2 * 5)
            self.assertAlmostEqual(thin.BoundBox.YMin, y0)
            rib = self.edit("rib", section="bent", side=side, height=5)
            self.assertAlmostEqual(rib.Volume, 12000 + area * 5)
            self.assertAlmostEqual(rib.BoundBox.ZMax, 15)
        self.assertEqual(self.shapes["bent"].BoundBox.ZMax, 0)

    def test_circumferential_groove_width_depth_and_station(self):
        shaft = self.edit("groove", target="shaft", start=6, width=5, depth=3)
        self.assertAlmostEqual(shaft.Volume, pi * (10**2 * 20 - (10**2 - 7**2) * 5))
        for point, expected in [
            ((8, 0, 5.9), True),
            ((8, 0, 6.1), False),
            ((8, 0, 11.1), True),
            ((6.9, 0, 9), True),
        ]:
            self.assertEqual(shaft.isInside(Vector(*point), 1e-6, False), expected)

    def test_frame_transform_pattern_and_geometry_copy(self):
        moved = self.edit(
            "move_body", target="block", frame="source", destination="end", x=2, rz=90, copy=True
        )
        self.assertLess(dist(moved.CenterOfMass, (-3, 40, 7)), 1e-7)
        self.assertAlmostEqual(moved.Volume, 48)
        self.assertLess(dist(self.shapes["block"].CenterOfMass, (8, 2, 1)), 1e-7)
        pattern = self.edit("body_pattern", target="block", count=6, skip="2, 4,5", pitch=12)
        self.assertEqual([round(s.CenterOfMass.x) for s in pattern.Solids], [8, 32, 68])
        ring = self.edit(
            "body_pattern",
            target="block",
            layout="Circular",
            axis="ABS.Z",
            count=4,
            angle=90,
            skip="2",
        )
        self.assertEqual(len(ring.Solids), 3)
        for solid, point in zip(ring.Solids, [(8, 2, 1), (-8, -2, 1), (2, -8, 1)]):
            self.assertLess(dist(solid.CenterOfMass, point), 1e-7)
        mixed = self.edit("geometry_pattern", targets=["block", "line"], count=3)
        self.assertEqual(len(mixed.Solids), 3)
        self.assertEqual(len(mixed.Edges), 3 * 13)
        self.assertAlmostEqual(self.edit("extract_geometry", face="Top").Area, 1200)
        self.assertFalse(self.edit("extract_geometry").isSame(self.box))
        region = self.edit("extract_geometry", face=["Top", "Right"])
        self.assertEqual(len(region.Faces), 2)
        self.assertAlmostEqual(region.Area, 1500)
        edge = self.edit("extract_geometry", edges=[[20, 15, 5]])
        self.assertAlmostEqual(edge.Length, 10)

    def test_invalid_dimensions_and_missed_tools_keep_inputs(self):
        before = self.box.exportBrepToString()
        for op, args in [
            ("shell", dict(thickness=12)),
            ("split", dict(tool="small")),
            ("split", dict(plane="top")),
            ("divide_face", dict(section="line")),
            ("offset_body", dict(distance=-7)),
            ("scale_body", dict(factor=0)),
            ("pocket", dict(x=80)),
            ("boss", dict(diameter=0)),
            ("groove", dict(target="shaft", depth=11)),
            ("slot_cut", dict(length=5, width=6)),
            ("thin_extrude", dict(section="loop")),
            ("rib", dict(section="bent", side="Left", thickness=25)),
            ("draft", dict(face="Top")),
            ("draft", dict(angle=87)),
            ("body_pattern", dict(skip="1")),
            ("body_pattern", dict(skip="2,2")),
            ("body_pattern", dict(layout="Circular", angle=90, count=5)),
            ("body_pattern", dict(pitch=0)),
            ("move_body", dict(destination="missing")),
            ("extract_geometry", dict(edges=[[20, 15, 0]])),
            ("extract_geometry", dict(edges=[[20, 15, 5]], face="Right")),
            ("extract_geometry", dict(face=["Top", "Top"])),
        ]:
            with self.subTest(op=op, args=args), self.assertRaises(ValueError):
                self.edit(op, **args)
        self.assertEqual(self.box.exportBrepToString(), before)

    def test_history_associative_extract_undo_and_reopen(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "detail.FCStd"
            d = Document()
            try:
                block = d.create("block", "Seed", length=40, width=30, height=10, x=-20, y=-15)
                boss = d.create(
                    "boss", "Boss", target=block, diameter=10, height=5, plane=block + ".Top"
                )
                copy = d.create("extract_geometry", "Cap", target=boss, face="Top")
                self.assertCountEqual(d.active.outputs, [boss, copy])
                self.assertAlmostEqual(d.active.shapes[copy].Area, 25 * pi)
                d.revise(boss, diameter=12)
                self.assertAlmostEqual(d.active.shapes[copy].Area, 36 * pi)
                before = d.state(), d.depth
                with self.assertRaises(ValueError):
                    d.revise(boss, diameter=-1)
                self.assertEqual((d.state(), d.depth), before)
                d.undo()
                self.assertAlmostEqual(d.active.shapes[copy].Area, 25 * pi)
                d.redo()
                moved = d.create("move_body", "Spare", target=boss, x=50, copy=True)
                row = d.create("body_pattern", "Row", target=moved, count=4, pitch=50, skip="3")
                self.assertCountEqual(d.active.outputs, [boss, copy, row])
                d.save(path)
            finally:
                d.close()
            d = Document.open(path)
            try:
                self.assertEqual(len(d.active.shapes[row].Solids), 3)
                self.assertAlmostEqual(d.active.shapes[copy].Area, 36 * pi)
                d.revise(block, height=20)
                self.assertAlmostEqual(d.active.shapes[copy].CenterOfMass.z, 25)
                self.assertAlmostEqual(d.active.shapes[row].Volume, 3 * (24000 + 36 * pi * 5))
            finally:
                d.close()
