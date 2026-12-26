"""Measure thread sections, tangency and parting stations on final B-reps."""

from math import pi, radians, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import Frame
from core.model import Document
from core.units import Quantities
from direct.seeds import face_options
from machining.kernel import build, symbolic_curve


def wall(shape):
    (entry,) = face_options(shape, "radial_dimension")
    return entry[0]


def apply(shape, op, *, symbolic=False, **settings):
    q = Quantities("mm", {"Axial": ("length", "1.5 mm"), "Draft": ("angle", "5 deg")})
    frames = {"mid": Frame((0, 0, 5)), "above": Frame((0, 0, 11))}
    operation = symbolic_curve if symbolic else build
    return operation(op, {"target": "S", **settings}, q, frames, {"S": shape})


def contains(shape, x, y, z):
    return shape.isInside(Vector(x, y, z), 1e-6, False)


class Threads(unittest.TestCase):
    def setUp(self):
        self.shaft = Part.makeCylinder(5, 10)
        self.stock = Part.makeBox(25, 25, 10)

    def test_shaft_quarter_pitch_stations_on_both_hands(self):
        for hand, x in (("Right", -4.8), ("Left", 4.8)):
            with self.subTest(hand=hand):
                args = dict(face=wall(self.shaft), hand=hand, pitch="Axial")
                result = apply(self.shaft, "thread", **args)
                self.assertTrue(result.isValid() and result.isClosed())
                self.assertEqual(len(result.Solids), 1)
                self.assertAlmostEqual(self.shaft.Volume - result.Volume, 39.74, delta=0.12)
                for z in (0.375, 1.875, 3.375):
                    self.assertFalse(contains(result, x, 0, z))
                    self.assertTrue(contains(result, -x, 0, z))
                    self.assertTrue(contains(result, x, 0, z + 0.75))
                    self.assertTrue(contains(result, x / 4.8 * 4.4, 0, z))
                self.assertTrue(contains(result, x, 0, 6.375))
                self.assertIsNone(apply(self.shaft, "thread", symbolic=True, **args))
        self.assertAlmostEqual(self.shaft.Volume, 250 * pi)

    def test_shaft_full_height_with_coincident_end_caps(self):
        result = apply(self.shaft, "thread", face=wall(self.shaft), hand="Left", pitch=2, length=10)
        self.assertAlmostEqual(self.shaft.Volume - result.Volume, 66.23, delta=0.2)
        self.assertFalse(contains(result, 4.8, 0, 0.5))
        self.assertFalse(contains(result, -4.8, 0, 9.5))

    def test_existing_bore_retains_lead_in_and_run_past(self):
        tube = self.stock.cut(Part.makeCylinder(4, 10, Vector(10, 10, 0)))
        result = apply(tube, "thread", face=wall(tube), start=1)
        self.assertAlmostEqual(tube.Volume - result.Volume, 34.97, delta=0.11)
        for z in (1.375, 2.875, 4.375):
            self.assertFalse(contains(result, 5.8, 10, z))
            self.assertTrue(contains(result, 5.4, 10, z))
            self.assertTrue(contains(result, 14.2, 10, z))
        for z in (0.625, 7.375):
            self.assertTrue(contains(result, 5.8, 10, z))

    def test_threaded_hole_blind_floor_and_tapered_runout(self):
        result = apply(
            self.stock, "threaded_hole", hand="Left", runout="Axial", through=False, depth=8
        )
        self.assertTrue(contains(result, 10, 10, 1.95))
        self.assertFalse(contains(result, 10, 10, 2.05))
        # On the last quarter turn the root depth has dropped to 0.1375 mm.
        self.assertFalse(contains(result, 14.2, 10, 10 - 4.125))
        self.assertTrue(contains(result, 14.2, 10, 10 - 5.625))
        self.assertFalse(contains(result, 14.1, 10, 10 - 5.625))
        self.assertTrue(contains(result, 14.1, 10, 10 - 6.125))
        self.assertAlmostEqual(self.stock.Volume, 6250)

    def test_symbolic_pilot_clearance_and_reverse_direction(self):
        for reverse, stations in ((False, (4, 5.5, 10)), (True, (0, 4.5, 6))):
            args = dict(representation="Symbolic", clearance=0.2, runout=1.5, reverse=reverse)
            result = apply(self.stock, "threaded_hole", **args)
            self.assertAlmostEqual(result.Volume, 6250 - pi * 4.2**2 * 10)
            wire = apply(self.stock, "threaded_hole", symbolic=True, **args)
            self.assertTrue(wire.isValid())
            self.assertEqual(len(wire.Edges), 2)
            self.assertEqual(sorted(round(v.Point.z, 5) for v in wire.Vertexes), list(stations))
            for v in wire.Vertexes:
                self.assertAlmostEqual(v.Point.y, 14.2, places=5)

    def test_invalid_limits_seeds_and_wall_breakthrough(self):
        for invalid in (
            dict(face="Top"),
            dict(length=11),
            dict(start=-1),
            dict(start=5),
            dict(runout=6),
            dict(runout=-0.1),
            dict(thread_depth=5),
            dict(thread_depth=0),
            dict(pitch=0),
            dict(pitch="Draft"),
            dict(hand="Unknown"),
            dict(representation="Unknown"),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                apply(self.shaft, "thread", **({"face": wall(self.shaft)} | invalid))
        for invalid in (
            dict(clearance=-0.1),
            dict(x=3),
            dict(x=4.2),
            dict(through=False, depth=10),
            dict(through=False, depth=5),
            dict(plane="missing"),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                apply(self.stock, "threaded_hole", representation="Symbolic", **invalid)
        self.assertAlmostEqual(self.shaft.Volume, 250 * pi)
        self.assertAlmostEqual(self.stock.Volume, 6250)

    def test_symbolic_undo_reopen_expression_and_modeled_edit(self):
        d = Document()
        self.addCleanup(d.close)
        shaft = d.create("cylinder", "Blank", diameter=10, height=10)
        d.parameter("Pitch", "length", "1.5 mm")
        before = d.state()
        args = dict(
            target=shaft,
            face=wall(d.active.shapes[shaft]),
            hand="Left",
            representation="Symbolic",
            runout=1.5,
            pitch="Pitch",
        )
        preview = d.plan_feature("thread", "Custom", args)
        self.assertEqual(d.state(), before)
        uid = d.commit(preview)
        d.undo()
        self.assertEqual(d.state(), before)
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Thread.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            self.assertEqual(opened.state(), d.state())
            body, symbol = list(opened.model.scene())
            self.assertEqual((body["id"], symbol["id"]), (uid, uid + ":Symbol"))
            self.assertFalse(symbol["pickable"])
            self.assertAlmostEqual(body["shape"].Volume, 250 * pi)
            self.assertEqual(
                [item["id"] for item in opened.model.scene(include_hidden=True)], [uid]
            )
            wire = opened.active.decorations[uid]
            main, tail = wire.Edges
            self.assertAlmostEqual(tail.Vertexes[0].Point.z, 4.5)
            p = main.valueAt(main.getParameterByLength(main.Length / 12))
            self.assertLess((p - Vector(5, 0, 0.375)).Length, 1e-4)
            opened.parameter("Pitch", "length", "2 mm")
            self.assertLess(opened.active.decorations[uid].Length, wire.Length)
            prior = opened.depth, opened.state()
            with self.assertRaisesRegex(ValueError, "Custom"):
                opened.parameter("Pitch", "length", "0 mm")
            self.assertEqual((opened.depth, opened.state()), prior)
            opened.undo()
            opened.revise(uid, representation="Modeled", runout=0)
            self.assertNotIn(uid, opened.active.decorations)
            self.assertFalse(contains(opened.active.shapes[uid], 4.8, 0, 0.375))
            opened.undo()
            self.assertIn(uid, opened.active.decorations)


class Finishing(unittest.TestCase):
    def setUp(self):
        self.stock = Part.makeBox(40, 30, 10)

    def test_part_history_draft_blend_and_threaded_hole_on_blended_support(self):
        d = Document()
        self.addCleanup(d.close)
        base = d.create("block", "Plate", length=40, width=30, height=10)
        draft = d.create("draft_body", "Taper", target=base, face=["Left", "Right"], angle=2)
        blend = d.create("face_blend", "Lip", target=draft, face=["Top", "Back"], radius=2)
        hole = d.create(
            "threaded_hole",
            "Mount",
            plane=blend + ".Top",
            target=blend,
            x=10,
            y=10,
            diameter=8,
            clearance=0.2,
            representation="Symbolic",
        )
        first = d.active.shapes[hole].Volume
        d.revise(draft, angle=4)
        d.revise(blend, radius=1)
        self.assertLess(d.active.shapes[hole].Volume, first)
        self.assertAlmostEqual(
            d.active.shapes[blend].Volume - d.active.shapes[hole].Volume,
            10 * pi * 4.2**2,
            delta=1e-6,
        )
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Plate.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            self.assertEqual(opened.state(), d.state())
            self.assertEqual(opened.active.frames[hole + ".Axis"].o, (10, 10, 10))
            prior = opened.depth, opened.state()
            with self.assertRaisesRegex(ValueError, "Mount"):
                opened.revise(hole, x=4.5)
            self.assertEqual((opened.depth, opened.state()), prior)
            pilot = opened.active.shapes[hole]
            opened.revise(hole, representation="Modeled")
            self.assertEqual(opened.active.frames[hole + ".Axis"].o, (10, 10, 10))
            self.assertGreater(pilot.Volume - opened.active.shapes[hole].Volume, 36)
            self.assertNotIn(hole, opened.active.decorations)
            self.assertEqual([item["id"] for item in opened.model.scene()], [hole])

    def test_shared_edge_radius_and_support_tangency(self):
        result = apply(self.stock, "face_blend", face=["Top", "Right"], radius=2)
        self.assertAlmostEqual(result.Volume, 12000 - 30 * (4 - pi))
        (fillet,) = [f for f in result.Faces if isinstance(f.Surface, Part.Cylinder)]
        self.assertAlmostEqual(fillet.Surface.Radius, 2)
        rails = [e for e in fillet.Edges if isinstance(e.Curve, Part.Line)]
        self.assertEqual(len(rails), 2)
        for e in rails:
            a, b = result.ancestorsOfType(e, Part.Face)
            p = e.valueAt(e.getParameterByLength(e.Length / 2))
            self.assertAlmostEqual(
                a.normalAt(*a.Surface.parameter(p)).dot(b.normalAt(*b.Surface.parameter(p))), 1
            )
        shaft = Part.makeCylinder(5, 10)
        rounded = apply(shaft, "face_blend", face=["Top", wall(shaft)], radius=2)
        (torus,) = [f.Surface for f in rounded.Faces if isinstance(f.Surface, Part.Toroid)]
        self.assertAlmostEqual(torus.MinorRadius, 2)

    def test_two_sided_draft_preserves_neutral_station(self):
        result = apply(
            self.stock,
            "draft_body",
            face=["Left", "Right"],
            plane="mid",
            angle="Draft",
            opposite_angle=-3,
        )
        top, bottom = tan(radians(5)), tan(radians(3))
        self.assertAlmostEqual(result.Volume, 12000 - 30 * 25 * (top - bottom))
        for z, inset in ((0, -5 * bottom), (5, 0), (10, 5 * top)):
            xs = [v.Point.x for v in result.Vertexes if abs(v.Point.z - z) < 1e-6]
            self.assertAlmostEqual(min(xs), inset)
            self.assertAlmostEqual(max(xs), 40 - inset)
        auto = apply(self.stock, "draft_body", plane="mid")
        self.assertEqual(len(auto.Faces), 10)
        for v in auto.Vertexes:
            p = v.Point
            inset = abs(p.z - 5) * bottom
            self.assertAlmostEqual(min(p.x, 40 - p.x), inset)
            self.assertAlmostEqual(min(p.y, 30 - p.y), inset)

    def test_unsupported_wall_invalid_radius_and_missing_parting(self):
        for invalid in (
            dict(face=["Top"]),
            dict(face=["Top", "Top"]),
            dict(face=["Top", "Bottom"]),
            dict(radius=0),
            dict(radius=12),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                apply(self.stock, "face_blend", **invalid)
        for invalid in (
            dict(face=["Top"]),
            dict(plane="above"),
            dict(angle=90),
            dict(angle=0),
            dict(angle=75),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                apply(self.stock, "draft_body", **invalid)
        self.assertAlmostEqual(self.stock.Volume, 12000)
