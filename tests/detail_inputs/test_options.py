"""Independent section integrals, placement and history checks for form features."""

from math import pi, radians, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import ABS
from core import history_edits
from core.design import index
from core.units import Quantities
from detailing.kernel import build
from detailing.slot_shapes import wall_seed
from exchange.step import read_step
from tests.accept_modeling.checks import Trial
from verification.actions import roundtrip, undo_redo


def inside(s, *p):
    return s.isInside(Vector(*p), 1e-7, False)


class Sections(unittest.TestCase):
    def setUp(self):
        self.shapes = {
            "stock": Part.makeBox(60, 40, 15, Vector(-30, -20, 0)),
            "sleeve": Part.makeCylinder(12, 30).cut(Part.makeCylinder(6, 30)),
        }
        self.frames = {"far": ABS.offset((0, 0, 30), (0, 0, 0))}
        self.q = Quantities("mm", {"Depth": ["length", "0.4 cm"]})

    def cut(self, op, **kw):
        target = "sleeve" if op == "groove" else "stock"
        return build(op, dict(target=target, **kw), self.q, self.frames, self.shapes)

    def test_slot_integrals(self):
        # Total length 20, mouth 6, depth 4. The semicircular floor
        # removes a half disk plus the height-1 rectangular throat.
        for kind, expected, extra in [
            ("Round ends", 4 * (14 * 6 + 9 * pi), {}),
            ("Rectangular", 20 * 6 * 4, {}),
            ("Ball end", 20 * (6 + 4.5 * pi), {}),
            ("U", 20 * (24 - 2 * (1 - pi / 4)), dict(floor_radius=1)),
            ("T", 20 * (6 * 4 + 4 * 1.5), dict(head_width=10, thickness=1.5)),
            ("Dovetail", 20 * (6 * 4 + 16 * tan(radians(30))), dict(angle=30)),
        ]:
            with self.subTest(kind=kind):
                s = self.cut("slot_cut", length=20, width=6, depth="Depth", slot_type=kind, **extra)
                self.assertAlmostEqual(36000 - s.Volume, expected, 6)
                self.assertFalse(inside(s, 0, 0, 11.01))
                self.assertTrue(inside(s, 0, 0, 10.99))
                if kind in ("T", "Dovetail"):
                    self.assertFalse(inside(s, 0, 4, 11.25))
                    self.assertTrue(inside(s, 0, 4, 14.75))
        self.assertAlmostEqual(self.shapes["stock"].Volume, 36000)

    def test_slot_rotation_through_and_location(self):
        args = dict(width=5, depth=2, slot_type="Rectangular", x=1, y=2)
        for anchor, mid in [("Start", 7), ("Center", 2), ("End", -3)]:
            s = self.cut("slot_cut", **args, anchor=anchor, length=10, rotation=90)
            self.assertFalse(inside(s, 1, mid + 4.99, 14))
            self.assertTrue(inside(s, 1, mid + 5.01, 14))
        s = self.cut("slot_cut", **args, slot_limit="Through", direction="ABS.Y")
        self.assertAlmostEqual(36000 - s.Volume, 5 * 40 * 2, 6)
        self.assertTrue(inside(s, 3.51, 18, 14))
        self.assertFalse(inside(s, 3.49, 18, 14))
        self.assertFalse(inside(s, 1, -19, 14))

    def test_rotational_sections_radial_first_moment(self):
        # Integrate rho dA around the axis. A full U has width 4,
        # depth 2 and two radius-1 corners at the floor.
        sleeve = 30 * pi * (144 - 36)
        area = 8 - 2 * (1 - pi / 4)
        moment = 8 - 2 * (1.5 - (pi / 4) * (1 + 4 / (3 * pi)))
        for wall, r, sign in [("External", 12, -1), ("Internal", 6, 1)]:
            for kind, a, m in [
                ("Rectangular", 8, 8),
                ("Ball end", 2 * pi, 16 / 3),
                ("U", area, moment),
            ]:
                with self.subTest(wall=wall, kind=kind):
                    s = self.cut(
                        "groove",
                        wall=wall,
                        groove_type=kind,
                        depth_mode="Root diameter",
                        diameter=2 * (r + sign * 2),
                        width=4,
                        floor_radius=1,
                        end_plane="far",
                        reverse=True,
                        anchor="Center",
                        start=8,
                    )
                    self.assertAlmostEqual(sleeve - s.Volume, 2 * pi * (r * a + sign * m), 6)
                    self.assertTrue(inside(s, r + sign * 2.01, 0, 22))
                    self.assertFalse(inside(s, r + sign * 1.99, 0, 22))
                    self.assertTrue(inside(s, r + sign, 0, 24.01))

    def test_signed_tapers_corners_and_bore(self):
        for a in (7, -5):
            slope = tan(radians(a))
            # Integrate (24-2 z tan a)(10-2 z tan a) from z=0 to z=3.
            exact = 720 - 34 * slope * 9 + 36 * slope**2
            s = self.cut("pocket", taper=a)
            self.assertAlmostEqual(36000 - s.Volume, exact, 6)
            floor = self.cut("pocket", taper=a, floor_radius=1)
            self.assertEqual(sum(isinstance(f.Surface, Part.Cylinder) for f in floor.Faces), 4)
            self.assertGreater(floor.Volume, s.Volume)
            rounded = self.cut("pocket", taper=a, corner_radius=2, floor_radius=1)
            self.assertTrue(rounded.isValid())
            self.assertGreater(rounded.Volume, s.Volume)
            self.assertTrue(inside(rounded, 0, 0, 11.99))
            self.assertFalse(inside(rounded, 0, 0, 12.01))
            end = 6 - 3 * slope
            frustum = pi * (36 + 6 * end + end**2)
            s = self.cut("pocket", pocket_type="Circular", diameter=12, taper=a)
            self.assertAlmostEqual(36000 - s.Volume, frustum, 6)
            boss = self.cut("boss", diameter=12, height=3, taper=a, bore=4, bore_depth=5)
            self.assertAlmostEqual(boss.Volume - 36000, frustum - pi * 20, 6)
            self.assertTrue(inside(boss, 0, 0, 12.99))
            self.assertFalse(inside(boss, 0, 0, 13.01))
        rounded = self.cut("pocket", corner_radius=2)
        self.assertAlmostEqual(36000 - rounded.Volume, 3 * (240 - 16 + 4 * pi), 6)

    def test_picked_step_cannot_jump_to_other_band(self):
        a = Part.makeCylinder(12, 12)
        b = Part.makeCylinder(8, 18, Vector(0, 0, 12))
        shaft = a.fuse(b).removeSplitter()
        self.shapes["sleeve"] = shaft
        small = next(
            "Face" + str(i)
            for i, f in enumerate(shaft.Faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius == 8
        )
        seed = wall_seed(shaft, ABS, False, small)
        with self.assertRaisesRegex(ValueError, "picked wall"):
            self.cut("groove", start=3, wall_seed=seed)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.cut("groove", start=16, wall_seed="Unique")
        legal = self.cut("groove", start=16, wall_seed=seed)
        self.assertAlmostEqual(shaft.Volume - legal.Volume, 3 * pi * (64 - 49), 6)

    def test_blended_boss_and_profile_island(self):
        s = self.cut("boss", taper=4, radius=1, root_radius=1, bore=2)
        self.assertTrue(inside(s, 5.2, 0, 15.05))
        self.assertFalse(inside(s, 4.55, 0, 19.99))
        self.assertFalse(inside(s, 0, 0, 16))
        self.shapes["rings"] = Part.makeCompound(
            [Part.makeCircle(r, Vector(5, 3, 20)) for r in (6, 3)]
        )
        # Legacy profile placement remains relative to its own centroid.
        s = self.cut("pocket", profile="rings", x=3, y=5)
        self.assertAlmostEqual(36000 - s.Volume, 3 * 27 * pi, 6)
        self.assertTrue(inside(s, 8, 8, 14))
        self.assertFalse(inside(s, 12, 8, 14))
        with self.assertRaisesRegex(ValueError, "islands"):
            self.cut("pocket", profile="rings", taper=5)

    def test_rejected_cases(self):
        for op, options in [
            ("slot_cut", dict(slot_type="T", head_width=8)),
            ("slot_cut", dict(slot_type="T", thickness=4)),
            ("slot_cut", dict(slot_type="Ball end", depth=1)),
            ("slot_cut", dict(slot_type="Dovetail", angle=0)),
            ("slot_cut", dict(slot_type="U", floor_radius=3)),
            ("slot_cut", dict(slot_type="Unsupported")),
            ("slot_cut", dict(slot_limit="To plane", end_plane="far")),
            ("slot_cut", dict(slot_limit="To plane", end_plane="ABS.YZ", x=2)),
            ("slot_cut", dict(direction="ABS.Z")),
            ("pocket", dict(taper=70)),
            ("pocket", dict(taper=5, corner_radius=2, floor_radius=1, x=25)),
            ("pocket", dict(corner_radius=5)),
            ("pocket", dict(pocket_type="Profile")),
            ("boss", dict(height=5, taper=60)),
            ("boss", dict(radius=3, root_radius=2)),
            ("boss", dict(bore=6, taper=30)),
            ("groove", dict(start=0)),
            ("groove", dict(depth_mode="Root diameter", diameter=25)),
            ("groove", dict(wall="Internal", depth=7)),
            ("groove", dict(groove_type="U", floor_radius=2)),
            ("groove", dict(axis="ABS.X")),
        ]:
            with self.subTest(op=op, options=options), self.assertRaises(ValueError):
                self.cut(op, **options)


class History(Trial):
    def test_two_independent_plane_offsets_and_reference_repair(self):
        d = self.d
        block = d.create("block", "Base", x=-30, y=-20, length=60, width=40, height=15)
        ref = d.add("plane", "Rail", plane="ABS.YZ", mode="offset", distance=-18)
        u = d.create(
            "boss",
            "Stop",
            target=block,
            plane=block + ".Top",
            diameter=8,
            height=5,
            x_plane=ref,
            x=8,
            y_plane=block + ".Back",
            y=-10,
        )
        self.assertTrue(inside(d.active.shapes[u], -10, 10, 18))
        before = d.state()
        d.edit(ref, distance=-8)
        undo_redo(d, before)
        self.assertTrue(inside(d.active.shapes[u], 0, 10, 18))
        d.revise(block, width=48)
        self.assertTrue(inside(d.active.shapes[u], 0, 18, 18))
        self.assertFalse(inside(d.active.shapes[u], 0, 10, 18))
        self.reject(d.revise, u, x_plane=block + ".Back")
        self.reject(d.revise, u, y_plane="ABS.XY")
        rec = index(d.design[d.target]["features"])[u]
        choices = history_edits.alternatives(d, rec, "x_plane")
        self.assertIn(block + ".Left", choices)
        self.assertIn("ABS.YZ", choices)
        self.assertNotIn("ABS.X", choices)
        self.assertNotIn(u + ".Top", choices)
        self.reject(history_edits.repair_references, d, u, "x_plane", "ABS.X")
        before = d.state()
        d.commit(history_edits.repair_references(d, u, "x_plane", block + ".Left"))
        undo_redo(d, before)
        roundtrip(d, lambda doc: self.assertTrue(inside(doc.active.shapes[u], -22, 18, 18)))

    def test_driven_end_plane_point_rotation_native_and_step(self):
        d = self.d
        block = d.create("block", "Stock", x=-30, y=-20, length=60, width=40, height=15)
        ref = d.add("point", "Start", xyz=(-8, 0, 20))
        stop = d.add("plane", "End", mode="offset", plane="ABS.YZ", distance=12)
        d.parameter("Web", "length", "6 mm")
        before = d.state()
        u = d.create(
            "slot_cut",
            "Slot",
            target=block,
            plane=block + ".Top",
            position=ref,
            direction="ABS.X",
            slot_limit="To plane",
            end_plane=stop,
            slot_type="T",
            width="Web",
            head_width="Web + 4 mm",
            depth=4,
            thickness=2,
        )
        self.assertAlmostEqual(36000 - d.active.shapes[u].Volume, 20 * (6 * 4 + 4 * 2), 6)
        undo_redo(d, before)
        self.reject(d.edit, stop, distance=-12)
        self.reject(d.revise, u, direction="ABS.Y")
        d.edit(ref, xyz=(-6, 3, -12))
        d.edit(stop, distance=9)
        d.parameter("Web", "length", "8 mm")
        expect = 36000 - 15 * (8 * 4 + 4 * 2)

        def inspect(doc):
            shape = doc.active.shapes[u]
            self.assertAlmostEqual(shape.Volume, expect, 6)
            self.assertFalse(inside(shape, -5.99, 3, 13))
            self.assertTrue(inside(shape, -6.01, 3, 13))
            self.assertFalse(inside(shape, 8.99, 3, 13))
            self.assertTrue(inside(shape, 9.01, 3, 13))

        inspect(d)
        roundtrip(d, inspect)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "T-slot.step"
            d.export_step(path)
            root, products, _ = read_step(path)
            shapes = [b["shape"] for b in products[root]["bodies"]]
            self.assertEqual(len(shapes), 1)
            self.assertAlmostEqual(shapes[0].Volume, expect, 5)

    def test_driven_axis_and_station(self):
        d = self.d
        shaft = d.create("cylinder", "Rotor", diameter=24, height=30, x=-15)
        u = d.create(
            "groove",
            "Ring",
            target=shaft,
            axis=shaft + ".Axis",
            end_plane=shaft + ".Top",
            reverse=True,
            start=7,
            anchor="End",
            width=4,
            depth=2,
            groove_type="Ball end",
        )
        self.reject(d.revise, u, axis="ABS.Z")
        before = d.state()
        d.revise(shaft, diameter=20, height=25, x=13)
        undo_redo(d, before)

        def inspect(doc):
            shape = doc.active.shapes[u]
            self.assertFalse(inside(shape, 22, 0, 20))
            self.assertTrue(inside(shape, 22, 0, 22.01))
            self.assertTrue(inside(shape, 22, 0, 17.99))

        inspect(d)
        roundtrip(d, inspect)
