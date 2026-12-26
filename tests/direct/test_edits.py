"""P07 and T06 exact edits, failure isolation and integrated W6 history."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.design import ROOT
from core.frames import ABS, Frame
from core.model import Document
from core.units import Quantities
from direct.kernel import build, face_options, face_seed
from exchange.step import write_step
from tests.exchange.test_step import guide


def edit(source, op, **args):
    q = Quantities("mm", {"Lift": ["length", "2 mm"]})
    frames = {"cap": Frame((0, 0, 14)), "normal": ABS.reversed()}
    return build(op, dict(target="source", **args), q, frames, {"source": source})


def bore_pick(shape, x):
    for index, face in enumerate(shape.Faces, 1):
        if isinstance(face.Surface, Part.Cylinder) and abs(face.Surface.Center.x - x) < 1e-6:
            return face_seed(shape, f"Face{index}")
    raise AssertionError("Missing reference bore")


class DirectEdits(unittest.TestCase):
    def test_plate_step_work_part_undo_reopen_and_revision(self):
        with TemporaryDirectory() as folder:
            step = Path(folder) / "guide.step"
            native = step.with_suffix(".FCStd")
            write_step(step, "Guide", guide())
            d, report = Document.from_step(step)
            try:
                self.assertEqual((report["definitions"], report["occurrences"]), (6, 6))
                path = next(c["id"] for c in d.design[ROOT]["components"] if c["name"] == "Plate-1")
                d.make_work_part(path)
                (base,) = d.active.outputs
                source = d.active.shapes[base]
                imported = d.design[d.target]["features"][0]
                preview = d.plan_feature(
                    "offset_region", "Raise", dict(target=base, face="Top", distance=2)
                )
                self.assertEqual(d.depth, 0)
                self.assertAlmostEqual(source.Volume, (7200 - 50 * pi) * 10, delta=0.001)
                offset = d.commit(preview)
                lifted = d.active.shapes[offset]
                self.assertAlmostEqual(lifted.Volume, (7200 - 50 * pi) * 12, delta=0.001)
                pick = bore_pick(lifted, -35)
                resize = d.create(
                    "resize_hole", "Enlarge left", target=offset, face=pick, diameter=12
                )
                expected = (7200 - 61 * pi) * 12
                result = d.active.shapes[resize]
                self.assertAlmostEqual(result.Volume, expected, delta=0.001)
                for z in (0.1, 6, 11.9):
                    self.assertFalse(result.isInside(Vector(-29.5, 0, z), 1e-6, False))
                    self.assertTrue(result.isInside(Vector(40.5, 0, z), 1e-6, False))
                    self.assertFalse(result.isInside(Vector(35, 0, z), 1e-6, False))
                d.undo()
                self.assertEqual(list(d.active.outputs), [offset])
                d.redo()
                self.assertAlmostEqual(d.active.shapes[resize].Volume, expected, delta=0.001)
                before = d.state(), d.depth
                with self.assertRaisesRegex(ValueError, "Enlarge left"):
                    d.revise(resize, diameter=52)
                self.assertEqual((d.state(), d.depth), before)
                blend = d.create(
                    "fillet", "Round corner", target=resize, radius=2, edges=[[-60, -30, 5]]
                )
                self.assertAlmostEqual(
                    d.active.shapes[blend].Volume, expected - (4 - pi) * 12, delta=0.001
                )
                d.save(native)
            finally:
                d.close()
            d = Document.open(native)
            try:
                d.make_work_part(path)
                history = d.design[d.target]["features"]
                self.assertEqual(history[0], imported)
                self.assertEqual(
                    [f["op"] for f in history],
                    ["imported", "offset_region", "resize_hole", "fillet"],
                )
                self.assertAlmostEqual(d.active.shapes[resize].Volume, expected, delta=0.001)
                d.revise(offset, distance=3)
                self.assertAlmostEqual(
                    d.active.shapes[resize].Volume, (7200 - 61 * pi) * 13, delta=0.001
                )
                self.assertAlmostEqual(
                    d.active.shapes[blend].Volume, (7200 - 60 * pi - 4) * 13, delta=0.001
                )
                self.assertEqual(d.design[d.target]["features"][0], imported)
                self.assertEqual(d.export_step(step)["solids"], 5)
            finally:
                d.close()

    def test_separate_imported_copy_heal_undo_and_invalid_delete(self):
        with TemporaryDirectory() as folder:
            step = Path(folder) / "second.step"
            write_step(step, "Guide", guide())
            d, _ = Document.from_step(step)
            try:
                plate = next(c for c in d.design[ROOT]["components"] if c["name"] == "Plate-1")
                d.make_work_part(plate["id"])
                (base,) = d.active.outputs
                original = d.state()
                with self.assertRaisesRegex(ValueError, "Remove wall"):
                    d.create("delete_face", "Remove wall", target=base, face="Top")
                self.assertEqual((d.state(), d.depth), (original, 0))
                pick = bore_pick(d.active.shapes[base], 35)
                heal = d.create("delete_face", "Plug right", target=base, face=pick)
                result = d.active.shapes[heal]
                self.assertAlmostEqual(result.Volume, (7200 - 25 * pi) * 10, delta=0.001)
                self.assertTrue(result.isInside(Vector(35, 0, 5), 1e-6, False))
                self.assertFalse(result.isInside(Vector(-35, 0, 5), 1e-6, False))
                d.undo()
                self.assertEqual(d.state(), original)
                self.assertAlmostEqual(
                    d.active.shapes[base].Volume, (7200 - 50 * pi) * 10, delta=0.001
                )
            finally:
                d.close()

    def test_native_dimension_regenerates_picked_support_and_cylinder(self):
        d = Document()
        try:
            block = d.create("block", "Base", height=10)
            hole = d.create(
                "hole", "Drill", target=block, plane=block + ".Top", x=25, y=30, diameter=10
            )
            shape = d.active.shapes[hole]
            top = next(i for i, f in enumerate(shape.Faces, 1) if f.normalAt(0, 0).z > 0.99)
            picked = face_seed(shape, f"Face{top}")
            self.assertEqual(picked, "Top")
            raised = d.create("move_face", "Raise", target=hole, face=picked, distance=2)
            pick = bore_pick(d.active.shapes[raised], 25)
            enlarged = d.create("resize_hole", "Bore", target=raised, face=pick, diameter=12)
            d.revise(block, height=14)
            self.assertAlmostEqual(
                d.active.shapes[enlarged].Volume, (7200 - 36 * pi) * 16, delta=0.001
            )
            before = d.state(), d.depth
            with self.assertRaisesRegex(ValueError, "ambiguous face"):
                d.revise(hole, x=55)
            self.assertEqual((d.state(), d.depth), before)
        finally:
            d.close()

    def test_delete_or_resize_through_and_blind_holes(self):
        g = guide()
        s = g["Plate"]["bodies"][0]["shape"]
        healed = edit(s, "delete_face", face=bore_pick(s, 35))
        self.assertAlmostEqual(healed.Volume, (7200 - 25 * pi) * 10, delta=0.001)
        for x, filled in [(-35, False), (35, True)]:
            self.assertEqual(healed.isInside(Vector(x, 0, 5), 1e-6, False), filled)
        stop = g["StopL"]["bodies"][0]["shape"]
        seed = bore_pick(stop, 5)
        resized = edit(stop, "resize_hole", face=seed, diameter=5)
        self.assertAlmostEqual(resized.Volume, 3072 - 3 * pi * 2.5**2, delta=0.001)
        self.assertTrue(resized.isInside(Vector(5, 4, 4.9), 1e-6, False))
        self.assertFalse(resized.isInside(Vector(5, 4, 5.1), 1e-6, False))
        self.assertAlmostEqual(edit(stop, "delete_face", face=seed).Volume, 3072, delta=0.001)
        self.assertAlmostEqual(stop.Volume, 3072 - 12 * pi, delta=0.001)

    def test_replace_parallel_plane_and_multi_face_offset(self):
        s = guide()["Plate"]["bodies"][0]["shape"]
        top = edit(s, "replace_face", plane="cap", distance="-1 mm")
        self.assertAlmostEqual(top.Volume, (7200 - 50 * pi) * 13, delta=0.001)
        larger = edit(s, "offset_region", face=["Top", "Left", "Front"], distance="Lift")
        self.assertAlmostEqual(larger.Volume, (122 * 62 - 50 * pi) * 12, delta=0.001)
        self.assertAlmostEqual(larger.BoundBox.XMin, -62)
        smaller = edit(s, "move_face", distance=-2)
        self.assertAlmostEqual(smaller.Volume, (7200 - 50 * pi) * 8, delta=0.001)
        self.assertEqual(s.BoundBox.ZMax, 10)

    def test_slot_and_round_edit(self):
        block = Part.makeBox(80, 40, 10)
        slot = Part.makeBox(20, 10, 10, Vector(20, 15, 0))
        for x in (20, 40):
            slot = slot.fuse(Part.makeCylinder(5, 10, Vector(x, 20, 0)))
        body = block.cut(slot).removeSplitter()
        options = face_options(body, "resize_slot")
        self.assertEqual(len(options), 2)
        for seed, _ in options:
            changed = edit(body, "resize_slot", face=seed, width=12)
            self.assertAlmostEqual(changed.Volume, (3200 - 20 * 12 - 36 * pi) * 10, delta=0.001)
        cube = Part.makeBox(20, 20, 20)
        blended = cube.makeFillet(2, [cube.Edges[0]])
        ((seed, _),) = face_options(blended, "resize_blend")
        larger = edit(blended, "resize_blend", face=seed, radius=3)
        self.assertAlmostEqual(larger.Volume, 8000 - 20 * 9 * (1 - pi / 4), delta=0.001)
        sharp = edit(blended, "delete_face", face=seed)
        self.assertAlmostEqual(sharp.Volume, 8000, delta=0.001)
        self.assertEqual(len(sharp.Faces), 6)

    def test_reject_invalid_ambiguous_and_self_intersecting_edits(self):
        s = guide()["Plate"]["bodies"][0]["shape"]
        pick = bore_pick(s, -35)
        for op, args in [
            ("delete_face", dict(face="Top")),
            ("move_face", dict(face="Face3", distance=3)),
            ("move_face", dict(face="Top", distance=-12)),
            ("move_face", dict(face="Left", distance=-23)),
            ("replace_face", dict(face="Front", plane="cap")),
            ("resize_hole", dict(face=pick, diameter=0)),
            ("resize_hole", dict(face=pick, diameter=54)),
            ("offset_region", dict(face=["Top", "Top"])),
            ("resize_blend", dict(face=pick)),
        ]:
            with self.subTest(op=op, args=args), self.assertRaises(ValueError):
                edit(s, op, **args)
            self.assertAlmostEqual(s.Volume, (7200 - 50 * pi) * 10, delta=0.001)
            self.assertTrue(s.isValid())
        two = Part.makeBox(20, 20, 20)
        for z in (0, 15):
            two = two.cut(Part.makeCylinder(2, 5, Vector(10, 10, z)))
        self.assertFalse(face_options(two, "resize_hole"))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            bore_pick(two, 10)
