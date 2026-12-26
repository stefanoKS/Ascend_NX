"""Selected local details, attachment checks and expression-driven direct patterns."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.design import packed_shape
from core.model import Document
from direct.kernel import face_options
from .test_relations import apply


def plate(width=60):
    return Part.makeBox(100, width, 10, Vector(-50, -width / 2, 0))


def simple_bores():
    seed = plate()
    for y in (-15, 15):
        seed = seed.cut(Part.makeCylinder(3, 10, Vector(-30, y, 0)))
    return seed


def choices(body):
    return [seed for seed, _ in face_options(body, "copy_face")]


class DetailSets(unittest.TestCase):
    def test_copy_mirror_and_move_multiple_holes(self):
        start = simple_bores()
        original = start.Volume
        seeds = choices(start)
        for op, args, xs in (
            ("copy_face", dict(x=25), [-30, -5]),
            ("mirror_face", dict(plane="ABS.YZ"), [-30, 30]),
            ("group_faces", dict(x=35), [5]),
        ):
            with self.subTest(operation=op):
                body = apply(start, op, face=seeds, **args)
                self.assertAlmostEqual(body.Volume, 60000 - len(xs) * 2 * pi * 90)
                for x in (-30, -5, 5, 30):
                    for y in (-15, 15):
                        self.assertEqual(body.isInside(Vector(x, y, 3), 1e-7, False), x not in xs)
                self.assertAlmostEqual(start.Volume, original)
                self.assertEqual(len(choices(body)), len(xs) * 2)
        moved = apply(start, "group_faces", face=["Left", "Right"], x=3)
        self.assertAlmostEqual(moved.BoundBox.XMin, -47)
        self.assertAlmostEqual(moved.BoundBox.XMax, 53)
        self.assertFalse(moved.isInside(Vector(-30, 15, 8), 1e-7, False))

    def test_circular_pitch_and_blind_floor(self):
        source = plate().cut(Part.makeCylinder(3, 4, Vector(20, 0, 6)))
        result = apply(
            source,
            "pattern_face",
            face=choices(source),
            layout="Circular",
            axis="ABS.Z",
            count=4,
            angle="90 deg",
        )
        self.assertAlmostEqual(result.Volume, 60000 - 4 * 4 * 9 * pi)
        for x, y in ((-20, 0), (20, 0), (0, 20), (0, -20)):
            self.assertTrue(result.isInside(Vector(x, y, 5.99), 1e-7, False))
            self.assertFalse(result.isInside(Vector(x, y, 6.01), 1e-7, False))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            apply(
                source,
                "pattern_face",
                face=choices(source),
                layout="Circular",
                axis="ABS.Z",
                count=5,
                angle=90,
            )

    def test_slot_and_positive_boss(self):
        base = plate()
        cut = Part.makeBox(10, 6, 10, Vector(-35, -3, 0))
        for x in (-35, -25):
            cut = cut.fuse(Part.makeCylinder(3, 10, Vector(x, 0, 0)))
        source = base.cut(cut).removeSplitter()
        seeds = choices(source)
        result = apply(source, "mirror_face", face=seeds[0])
        self.assertAlmostEqual(result.Volume, base.Volume - 2 * (60 + 9 * pi) * 10)
        self.assertFalse(result.isInside(Vector(30, 0, 5), 1e-7, False))
        with self.assertRaisesRegex(ValueError, "single wall"):
            apply(source, "mirror_face", face=seeds)
        boss = base.fuse(Part.makeCylinder(3, 4, Vector(-25, 0, 10)))
        repeated = apply(boss, "pattern_face", face=choices(boss), pitch=20, count=3)
        self.assertAlmostEqual(repeated.Volume, base.Volume + 3 * 9 * 4 * pi)
        for x in (-25, -5, 15):
            self.assertTrue(repeated.isInside(Vector(x, 0, 12), 1e-7, False))

    def test_native_pitch_rebuild_and_rollback(self):
        d = Document()
        self.addCleanup(d.close)
        base = simple_bores()
        uid = d.create("imported", "Raw placement", brep=packed_shape(base))
        d.parameter("Spacing", "length", "25 mm")
        raw = d.state()
        args = dict(target=uid, face=choices(base), axis="ABS.X", count=3, pitch="Spacing")
        plan = d.plan_feature("pattern_face", "Repeat bores", args)
        self.assertEqual(raw, d.state())
        self.assertAlmostEqual(plan.model.parts[d.target].shapes[plan.uid].Volume, 60000 - 540 * pi)
        pattern = d.commit(plan)
        d.undo()
        self.assertEqual(d.state(), raw)
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Pattern.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            opened.parameter("Spacing", "length", "30 mm")
            changed = opened.active.shapes[pattern]
            self.assertFalse(changed.isInside(Vector(30, 15, 5), 1e-7, False))
            self.assertTrue(changed.isInside(Vector(20, 15, 5), 1e-7, False))
            old = opened.depth, opened.state()
            with self.assertRaisesRegex(ValueError, "Repeat bores"):
                opened.parameter("Spacing", "length", "55 mm")
            self.assertEqual((opened.depth, opened.state()), old)
            opened.undo()
            self.assertFalse(opened.active.shapes[pattern].isInside(Vector(20, 15, 5), 1e-7, False))

    def test_invalid_overlap_carrier_and_wrong_seeds(self):
        base = simple_bores()
        seeds = choices(base)
        for op, args in (
            ("copy_face", dict(x=1)),
            ("copy_face", dict(x=15, z=2)),
            ("mirror_face", dict(plane="ABS.ZX")),
            ("copy_face", dict(x=80)),
            ("pattern_face", dict(count=3, pitch=0)),
            ("pattern_face", dict(count=1, pitch=20)),
            ("group_faces", dict(x=0, y=0, z=0)),
        ):
            with self.subTest(op=op, settings=args), self.assertRaises(ValueError):
                apply(base, op, face=seeds, **args)
        blind = plate().cut(Part.makeCylinder(3, 4, Vector(-10, 0, 6)))
        with self.assertRaises(ValueError):
            apply(blind, "copy_face", face=choices(blind), x=15, z=-3)
        self.assertEqual(len(choices(base)), 2)
