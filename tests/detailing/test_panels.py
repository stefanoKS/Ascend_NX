"""Panel geometry, boundary clearances and pocket material accounting."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.model import Document
from core.units import Quantities
from detailing.fields import PANEL
from detailing.kernel import build


class Panels(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Seat": ("length", "2 mm")})
        self.box = Part.makeBox(40, 30, 10, Vector(-20, -15, 0))
        self.shapes = {"box": self.box, "circle": Part.makeCircle(5, Vector(1, 0, 2))}

    def make(self, op, **kwargs):
        kwargs.setdefault("target", "box")
        return build(op, kwargs, self.q, {}, self.shapes)

    def test_variable_flange_foot_relief_and_height_across_span(self):
        result = self.make("aerospace_flange", relief="Seat")
        self.assertAlmostEqual(result.Volume, 12000 + 2 * (24 * 10 - pi * 2**2 / 2))
        self.assertEqual(sum(isinstance(f.Surface, Part.Cylinder) for f in result.Faces), 2)
        self.assertFalse(result.isInside(Vector(-11, 0, 10.2), 1e-7, False))
        self.assertTrue(result.isInside(Vector(-9, 0, 10.2), 1e-7, False))
        for x in (-10, 0, 10):
            z = 20 + x / 6
            self.assertTrue(result.isInside(Vector(x, 0, z - 0.1), 1e-7, False))
            self.assertFalse(result.isInside(Vector(x, 0, z + 0.1), 1e-7, False))
        plain = self.make("aerospace_flange", relief=0, rotation="35 deg")
        self.assertAlmostEqual(plain.Volume, 12480)

    def test_rib_openings_retain_foot_and_wall(self):
        for count in (0, 1, 3):
            result = self.make("aerospace_rib", count=count, diameter=4, minimum_wall="Seat")
            self.assertAlmostEqual(result.Volume, 12000 + 2 * (240 - count * 4 * pi))
            self.assertTrue(result.isInside(Vector(0, 0, 10.2), 1e-7, False))
            self.assertEqual(result.isInside(Vector(0, 0, 15), 1e-7, False), count == 0)
            self.assertEqual(sum(isinstance(f.Surface, Part.Cylinder) for f in result.Faces), count)
        with self.assertRaisesRegex(ValueError, "minimum wall"):
            self.make("aerospace_rib", height=7, diameter=6)

    def test_braced_shelf_vertical_face_and_clearance(self):
        result = self.make("aerospace_shelf", face="Right", height=5, width=10, clearance=1.5)
        self.assertAlmostEqual(result.Volume, 12000 + 10 * (24 * 2 + 2 * 5))
        self.assertAlmostEqual(result.BoundBox.XMax, 30)
        self.assertTrue(result.isInside(Vector(22, 11, 4), 1e-7, False))
        self.assertFalse(result.isInside(Vector(22, 0, 4), 1e-7, False))
        self.assertTrue(result.isInside(Vector(26, 0, 7), 1e-7, False))
        with self.assertRaisesRegex(ValueError, "clearance"):
            self.make("aerospace_shelf", face="Right", height=5, width=10, clearance=1.6)

    def test_recess_depths_and_hidden_cavity(self):
        step = self.make("aerospace_step", depth=2, floor_depth=4)
        self.assertAlmostEqual(step.Volume, 12000 - 24 * 14 * 2 - 20 * 10 * 2)
        for x, z in ((0, 6), (11, 8), (14, 10)):
            self.assertTrue(step.isInside(Vector(x, 0, z - 0.1), 1e-7, False))
            self.assertFalse(step.isInside(Vector(x, 0, z + 0.1), 1e-7, False))
        self.shapes["blind"] = self.box.cut(Part.makeCylinder(1.5, 5.5))
        with self.assertRaisesRegex(ValueError, "Remaining wall"):
            self.make("aerospace_step", target="blind", minimum_wall=0.6)
        self.assertTrue(self.make("aerospace_step", target="blind", minimum_wall=0.5).isClosed())

    def test_rounded_plan_and_blended_floor_volume(self):
        result = self.make("blended_pocket", rotation=15, corner_radius=3, floor_radius=1)
        area = 24 * 14 - (4 - pi) * 3**2
        perimeter = 2 * (24 + 14) - 2 * (4 - pi) * 3
        # Integrate the shrinking rounded rectangle over the 1 mm floor blend.
        removed = area * 4 - perimeter * (1 - pi / 4) + pi * (5 / 3 - pi / 2)
        self.assertAlmostEqual(result.Volume, 12000 - removed)
        corners = [f.Surface for f in result.Faces if isinstance(f.Surface, Part.Toroid)]
        self.assertEqual(len(corners), 4)
        self.assertTrue(all(abs(c.MinorRadius - 1) < 1e-7 for c in corners))
        self.assertTrue(result.isInside(Vector(0, 0, 5.99), 1e-7, False))
        self.assertFalse(result.isInside(Vector(0, 0, 6.01), 1e-7, False))

    def test_profile_placement_and_editable_boss_bore(self):
        pocket = self.make("pocket", profile="circle", x=2, y=-1)
        self.assertAlmostEqual(pocket.Volume, 12000 - 3 * 25 * pi)
        wall = next(f.Surface for f in pocket.Faces if isinstance(f.Surface, Part.Cylinder))
        self.assertAlmostEqual(wall.Center.x, 3)
        self.assertAlmostEqual(wall.Center.y, -1)
        blended = self.make("blended_pocket", profile="circle", x=2, y=-1, rotation=90, depth=3)
        self.assertGreater(blended.Volume, pocket.Volume)
        wall = next(f.Surface for f in blended.Faces if isinstance(f.Surface, Part.Cylinder))
        self.assertAlmostEqual(wall.Center.x, 2)
        self.assertAlmostEqual(wall.Center.y, 0)
        for depth in (0, 3, 7):
            result = self.make("boss", diameter=10, bore=4, height=5, bore_depth=depth)
            self.assertAlmostEqual(result.Volume, 12000 + 125 * pi - 4 * pi * (depth or 5))
            self.assertFalse(result.isInside(Vector(0, 0, 14.99), 1e-7, False))
            self.assertEqual(result.isInside(Vector(0, 0, 9.99), 1e-7, False), depth <= 5)

    def test_reject_missed_support_notches_holes_and_collapsed_details(self):
        self.shapes["drilled"] = self.box.cut(Part.makeCylinder(2, 10))
        before = self.box.exportBrepToString()
        for op, args in (
            ("aerospace_flange", dict(relief=9)),
            ("aerospace_flange", dict(x=13)),
            ("aerospace_rib", dict(target="drilled")),
            ("aerospace_rib", dict(count=9)),
            ("aerospace_shelf", dict(web=12)),
            ("aerospace_shelf", dict(clearance=-1)),
            ("aerospace_step", dict(ledge=7)),
            ("aerospace_step", dict(floor_depth=2)),
            ("blended_pocket", dict(depth=9.5, minimum_wall=1)),
            ("blended_pocket", dict(corner_radius=2, floor_radius=3)),
            ("blended_pocket", dict(profile="circle", x=18)),
            ("boss", dict(bore=10)),
            ("boss", dict(bore=4, bore_depth=16)),
        ):
            with self.subTest(op=op, args=args), self.assertRaises(ValueError):
                self.make(op, **args)
        self.assertEqual(before, self.box.exportBrepToString())

    def test_reopen_panel_family_revise_height_and_undo(self):
        d = Document()
        self.addCleanup(d.close)
        source = d.create("block", "Panel", length=40, width=30, height=10, x=-20, y=-15)
        ids = {}
        for op in PANEL:
            preview = d.plan_feature(op, op, dict(target=source))
            self.assertNotIn(preview.uid, d.active.shapes)
            ids[op] = d.commit(preview)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Panel.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            prior = opened.state()
            volumes = {uid: opened.active.shapes[uid].Volume for uid in ids.values()}
            opened.revise(source, height=12)
            for uid, volume in volumes.items():
                self.assertAlmostEqual(opened.active.shapes[uid].Volume, volume + 2400)
            opened.undo()
            self.assertEqual(opened.state(), prior)
            with self.assertRaisesRegex(ValueError, "minimum wall"):
                opened.revise(ids["aerospace_rib"], diameter=10)
            self.assertEqual(opened.state(), prior)
