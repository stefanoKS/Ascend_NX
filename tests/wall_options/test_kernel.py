"""Analytical sections, volumes, topology, re-resolution and exchange."""

from math import cos, pi, radians, sin, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import Part
from FreeCAD import Vector

from core.design import index
from core.frames import ABS, Frame
from core.geometry_datums import edge_token
from core.model import Document
from core.units import Quantities
from detailing.kernel import build


class WallGeometry(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Tilt": ["angle", "5 deg"], "Web": ["length", "0.1 in"]})
        self.frames = {"mid": Frame((0, 0, 5)), "tilt": ABS.offset((0, 15, 5), (radians(14), 0, 0))}
        self.box = Part.makeBox(40, 30, 10)
        self.shapes = {
            "box": self.box,
            "shaft": Part.makeCylinder(12, 10),
            "bore": self.box.cut(Part.makeCylinder(5, 10, Vector(20, 15, 0))),
        }

    def result(self, op, target="box", **args):
        shape = build(op, dict(target=target, **args), self.q, self.frames, self.shapes)
        self.assertTrue(shape.isValid())
        self.assertTrue(shape.isClosed())
        self.assertEqual(len(shape.Solids), 1)
        shape.check(True)
        return shape

    def test_adjacent_openings_and_local_material_side(self):
        for kw, outer, inner in [
            ({}, 12000, 37 * 26 * 6),
            (dict(outward=True), 43 * 34 * 14, 12000),
            (dict(centered=True), 41.5 * 32 * 12, 38.5 * 28 * 8),
        ]:
            with self.subTest(kw=kw):
                shape = self.result(
                    "shell",
                    face=["Right", "Top"],
                    thickness="Web - .54 mm",
                    overrides=[dict(face="Left", thickness=3), dict(face="Bottom", thickness=4)],
                    **kw,
                )
                self.assertAlmostEqual(shape.Volume, outer - inner, places=5)
                self.assertFalse(shape.isInside(Vector(39.99, 15, 7), 1e-6, False))
                self.assertFalse(shape.isInside(Vector(20, 15, 9.99), 1e-6, False))
                self.assertTrue(
                    shape.isInside(
                        Vector(0.1 if not kw.get("outward") else -0.1, 15, 7), 1e-6, False
                    )
                )

    def test_closed_cavity_and_opposing_caps(self):
        shape = self.result("shell", closed=True, thickness=2)
        self.assertEqual(len(shape.Shells), 2)
        self.assertAlmostEqual(shape.Volume, 12000 - 36 * 26 * 6)
        self.assertFalse(shape.isInside(Vector(20, 15, 5), 1e-7, False))
        self.assertTrue(shape.isInside(Vector(20, 15, 9), 1e-7, False))
        closed = self.result(
            "shell", closed=True, thickness=2, overrides=[dict(face="Top", thickness=1)]
        )
        self.assertAlmostEqual(closed.Volume, 12000 - 36 * 26 * 7)
        tube = self.result("shell", face=["Top", "Bottom"], thickness=2)
        self.assertAlmostEqual(tube.Volume, 12000 - 36 * 26 * 10)
        self.assertFalse(tube.isInside(Vector(20, 15, 9), 1e-7, False))

    def test_cylindrical_wall_offsets_and_uniform_round_corners(self):
        shaft = self.result(
            "shell", "shaft", thickness=2, overrides=[dict(face="Unique Cylinder", thickness="Web")]
        )
        self.assertAlmostEqual(shaft.Volume, pi * (12**2 * 10 - (12 - 2.54) ** 2 * 8), places=5)
        for opts in [dict(centered=True), dict(outward=True)]:
            with self.subTest(opts=opts):
                rounded = self.result("shell", join="Round", **opts)
                square = self.result("shell", **opts)
                self.assertLess(rounded.Volume, square.Volume)
                radii = [
                    f.Surface.Radius for f in rounded.Faces if isinstance(f.Surface, Part.Cylinder)
                ]
                self.assertTrue(radii)
                self.assertTrue(
                    all(abs(r - (1 if opts.get("centered") else 2)) < 1e-6 for r in radii)
                )

    def test_four_exterior_walls_and_per_wall_taper(self):
        s = tan(radians(5))
        all_sides = self.result("draft", all_walls=True, angle="Tilt")
        # Integral of (40 - 2*z*s) * (30 - 2*z*s), z = 0..10.
        self.assertAlmostEqual(all_sides.Volume, 12000 - 7000 * s + 4000 * s * s / 3, places=5)
        two = self.result(
            "draft",
            face=["Left", "Right"],
            angle="Tilt",
            overrides=[dict(face="Left", angle="2*Tilt")],
        )
        self.assertAlmostEqual(two.Volume, 12000 - 1500 * (s + tan(radians(10))), places=5)
        self.assertAlmostEqual(self.box.Volume, 12000)

    def test_parting_sides_reverse_and_independent_angles(self):
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                result = self.result(
                    "draft",
                    offset=(-4 if reverse else 4),
                    angle="Tilt",
                    face=["Left", "Right"],
                    parting=True,
                    reverse=reverse,
                    symmetric=False,
                    opposite_angle=0,
                    overrides=[dict(face="Left", angle=7, opposite_angle=2)],
                )
                high, low = (4, 6) if reverse else (6, 4)
                removed = 15 * (
                    high**2 * (tan(radians(5)) + tan(radians(7))) + low**2 * tan(radians(2))
                )
                self.assertAlmostEqual(result.Volume, 12000 - removed, places=5)
                self.assertTrue(result.isInside(Vector(39.999, 15, 4), 1e-6, False))
        symmetric = self.result("draft", plane="mid", parting=True, angle="Tilt")
        self.assertAlmostEqual(symmetric.Volume, 12000 - 750 * tan(radians(5)), places=5)

    def test_inclined_stationary_face_and_true_pull_angle(self):
        result = self.result("draft", plane="tilt", direction="ABS.Z", angle="Tilt")
        wall = next(face for face in result.Faces if face.normalAt(0, 0).x > 0.9)
        self.assertAlmostEqual(wall.normalAt(0, 0).z, sin(radians(5)), places=6)
        for y in (1, 15, 26):
            z = 5 + tan(radians(14)) * (y - 15)
            self.assertLess(wall.distToShape(Part.Vertex(40, y, z))[0], 1e-6)
        self.assertAlmostEqual(result.Volume, 12000, places=5)

    def test_circular_external_and_internal_draft(self):
        for key, r, side in [("shaft", 12, 1), ("bore", 5, -1)]:
            for angle in (5, -5):
                for parting in (False, True):
                    with self.subTest(key=key, angle=angle, parting=parting):
                        shape = self.result(
                            "draft",
                            key,
                            face="Unique Cylinder",
                            angle=angle,
                            plane="mid",
                            parting=parting,
                        )
                        cones = [f for f in shape.Faces if isinstance(f.Surface, Part.Cone)]
                        self.assertEqual(len(cones), 2 if parting else 1)
                        delta = 5 * tan(radians(angle)) * side
                        base, top = (r if parting else r + delta), r - delta
                        expected = pi * 10 * ((base**2 + base * top + top**2) / 3 - r * r)
                        self.assertAlmostEqual(
                            shape.Volume, self.shapes[key].Volume + side * expected, places=4
                        )

    def test_drafted_tray_keeps_normal_gauge_and_local_floor_after_edits(self):
        d = Document()
        self.addCleanup(d.close)
        stock = d.create("block", "Stock", length=40, width=30, height=10)
        draft = d.create("draft", "Taper", target=stock, all_walls=True, angle=6)
        tray = d.create(
            "shell",
            "Tray",
            target=draft,
            face="Top",
            thickness=2,
            overrides=[dict(face="Bottom", thickness=3)],
        )
        for length, angle in [(40, 6), (47, 10)]:
            if length != 40:
                d.revise(stock, length=length)
                d.revise(draft, angle=angle)
            body = d.active.shapes[tray]
            # The horizontal gauge across an inclined wall is t / cos(angle).
            theta = radians(angle)
            outer = length - 5 * tan(theta)
            inner = outer - 2 / cos(theta)
            for x, in_material in [
                (inner - 0.001, False),
                (inner + 0.001, True),
                (outer - 0.001, True),
                (outer + 0.001, False),
            ]:
                self.assertEqual(body.isInside(Vector(x, 15, 5), 1e-7, False), in_material)
            self.assertTrue(body.isInside(Vector(20, 15, 2.999), 1e-7, False))
            self.assertFalse(body.isInside(Vector(20, 15, 3.001), 1e-7, False))
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(stock, height=2)
        self.assertEqual((d.state(), d.depth), before)

    def test_rejected_inputs_do_not_change_original(self):
        before = self.box.exportBrepToString()
        invalid_shell = [
            dict(face=[]),
            dict(closed=True, face="Top"),
            dict(face=["Top", "Top"]),
            dict(centered=True, outward=True),
            dict(thickness=0),
            dict(closed=True, thickness=6),
            dict(overrides=[dict(face="Top", thickness=2)]),
            dict(overrides=[dict(face="Left", thickness=41)]),
            dict(overrides=[dict(face="Bottom", thickness=1)] * 2),
            dict(overrides=[dict(face="Bottom", thickness=-1)]),
            dict(overrides=[dict(face="Bottom", thickness=3)], join="Round"),
            dict(target="shaft", face="Unique Cylinder"),
        ]
        invalid_draft = [
            dict(direction="ABS.X"),
            dict(face=[]),
            dict(face=["Top", "Right"]),
            dict(reference="Edge"),
            dict(reference="Edge", direction="ABS.Z", edge_seed=edge_token(self.box, "Edge1")),
            dict(face="Missing"),
            dict(parting=True, angle=0),
            dict(plane="tilt", direction="ABS.X"),
            dict(angle=90),
            dict(angle=85),
            dict(angle="Web"),
            dict(offset=15),
            dict(overrides=[dict(face="Left", angle=2)]),
            dict(target="shaft", face="Unique Cylinder", angle=70),
        ]
        for operation, invalid in [("shell", invalid_shell), ("draft", invalid_draft)]:
            for args in invalid:
                with self.subTest(operation=operation, args=args), self.assertRaises(ValueError):
                    self.result(operation, **args)
        self.assertEqual(self.box.exportBrepToString(), before)

    def test_missing_unique_support_and_history_recovery(self):
        d = Document()
        self.addCleanup(d.close)
        block = d.create("block", "Stock", length=40, width=30, height=10)
        hole = d.create("hole", "Bore", target=block, plane=block + ".Top", x=20, y=15, diameter=10)
        taper = d.create("draft", "Taper", target=hole, face="Unique Cylinder", angle=3)
        d.revise(hole, diameter=12)
        self.assertTrue(any(isinstance(f.Surface, Part.Cone) for f in d.active.shapes[taper].Faces))
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(taper, angle=-60)
        self.assertEqual((d.state(), d.depth), before)
        self.shapes["two"] = self.shapes["bore"].cut(Part.makeCylinder(2, 10, Vector(8, 8, 0)))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.result("draft", "two", face="Unique Cylinder")

    def test_edge_follow_after_resize_native_reopen_and_step(self):
        d = Document()
        self.addCleanup(d.close)
        block = d.create("block", "Stock", length=40, width=30, height=10)
        seed = edge_token(d.active.shapes[block], "Edge6")
        taper = d.create(
            "draft",
            "Faces",
            target=block,
            reference="Edge",
            edge_seed=seed,
            direction="ABS.Z",
            face=["Right", "Left"],
            angle=5,
            reverse=True,
        )
        other = d.create("block", "Tray", length=40, width=30, height=10, x=60)
        hollow = d.create(
            "shell",
            "Shell",
            target=other,
            face=["Top", "Bottom"],
            thickness=2,
            overrides=[dict(face="Right", thickness=3)],
        )
        d.revise(block, height=20)
        d.revise(other, length=48)
        expected = [24000 - 30 * 20**2 * tan(radians(5)), 48 * 30 * 10 - 43 * 26 * 10]
        with TemporaryDirectory() as folder:
            path = Path(folder, "Wall.FCStd")
            d.save(path)
            restored = Document.open(path)
            self.addCleanup(restored.close)
            self.assertEqual(
                index(restored.design[restored.target]["features"])[taper]["args"]["edge_seed"],
                seed,
            )
            for uid, value in zip((taper, hollow), expected):
                self.assertAlmostEqual(restored.active.shapes[uid].Volume, value, places=5)
            restored.export_step(path.with_suffix(".step"))
            imported, _ = Document.from_step(path.with_suffix(".step"))
            self.addCleanup(imported.close)
            volumes = sorted(
                s.Volume for item in imported.model.scene() for s in item["shape"].Solids
            )
            self.assertEqual(len(volumes), 2)
            for actual, value in zip(volumes, sorted(expected)):
                self.assertAlmostEqual(actual, value, places=4)
            restored.revise(hollow, overrides=[dict(face="Right", thickness=1)])
            self.assertAlmostEqual(
                restored.active.shapes[hollow].Volume, 48 * 30 * 10 - 45 * 26 * 10
            )
