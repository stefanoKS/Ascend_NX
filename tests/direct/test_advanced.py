"""Direct edits on transferred solids and exact analytic fixtures."""

from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import Frame
from core.model import Document
from direct.seeds import face_options, resolve
from exchange.step import write_step
from .test_relations import apply
from .test_reuse import simple_bores


def block():
    return Part.makeBox(30, 20, 10)


def corner_edge(body):
    return next(e for e in body.Edges if abs(e.CenterOfMass.x) + abs(e.CenterOfMass.y) < 1e-6)


def bevel():
    s = block()
    return s.makeChamfer(2, 3, [corner_edge(s)])


def notch():
    body = block().cut(Part.makeBox(10, 9, 10, Vector(10, 11, 0)))
    edges = [
        e
        for e in body.Edges
        if abs(e.Length - 10) < 1e-7
        and abs(e.CenterOfMass.y - 11) < 1e-7
        and abs(e.CenterOfMass.z - 5) < 1e-7
    ]
    return body.makeFillet(2, edges)


def choices(shape, kind):
    return [key for key, name in face_options(shape, kind)]


def transfer(shape, temp):
    path = Path(temp) / "source.step"
    write_step(
        path,
        "root",
        {"root": dict(name="Body", bodies=[dict(name="Stock", shape=shape)], children=[])},
    )
    d, _ = Document.from_step(path)
    return d, next(iter(d.active.outputs))


class ImportedEdits(unittest.TestCase):
    def test_transferred_bevel_two_setbacks_order_and_native_reload(self):
        with TemporaryDirectory() as folder:
            d, source = transfer(bevel(), folder)
            self.addCleanup(d.close)
            shape = d.active.shapes[source]
            self.assertAlmostEqual(shape.Volume, 5970)
            recognized = face_options(shape, "recognize_chamfers")
            self.assertEqual(len(recognized), 1)
            key, label = recognized[0]
            self.assertIn("2 × 3 mm", label)
            proposal = d.plan_feature(
                "resize_chamfer",
                "Change bevel",
                dict(target=source, face=key, setback=3, setback2=4),
            )
            self.assertAlmostEqual(shape.Volume, 5970)
            self.assertAlmostEqual(proposal.model.parts["root"].shapes[proposal.uid].Volume, 5940)
            output = d.commit(proposal)
            new = d.active.shapes[output]
            self.assertIn("3 × 4 mm", face_options(new, "resize_chamfer")[0][1])
            d.undo()
            self.assertEqual(list(d.active.outputs), [source])
            d.redo()
            path = Path(folder) / "bevel.FCStd"
            d.save(path)
            copy = Document.open(path)
            self.addCleanup(copy.close)
            self.assertAlmostEqual(copy.active.shapes[output].Volume, 5940)
            copy.revise(output, setback="0.2 cm")
            self.assertAlmostEqual(copy.active.shapes[output].Volume, 5960)
            self.assertAlmostEqual(copy.active.shapes[source].Volume, 5970)

    def test_directions_section_and_cylindrical_radius(self):
        plate = simple_bores()
        moved = apply(plate, "pull_face", face=["Top"], axis="ABS.Z", distance=3)
        self.assertAlmostEqual(moved.Volume, (6000 - 18 * pi) * 13)
        expanded = apply(
            plate, "edit_cross_section", face=["Left", "Right", "Front", "Back"], distance="0.1 in"
        )
        self.assertAlmostEqual(expanded.Volume, (105.08 * 65.08 - 18 * pi) * 10)
        cylinder = Part.makeCylinder(4, 5, Vector(1, 3, 0))
        pick = choices(cylinder, "radiate_face")[0]
        rad = apply(
            cylinder,
            "radiate_face",
            frames={"axis": Frame((1, 3, 0))},
            axis="axis",
            face=pick,
            distance=1,
        )
        self.assertAlmostEqual(rad.Volume, 125 * pi)
        with self.assertRaisesRegex(ValueError, "center axis"):
            apply(cylinder, "radiate_face", face=pick, distance=1)
        with self.assertRaisesRegex(ValueError, "tangent"):
            apply(plate, "pull_face", face=["Left"], axis="ABS.Z")
        with self.assertRaisesRegex(ValueError, "extrusion direction"):
            apply(plate, "edit_cross_section", face=["Left", "Top", "Front"])
        self.assertAlmostEqual(plate.Volume, (6000 - 18 * pi) * 10)

    def test_classification_rejects_broad_slopes_and_convex_rounds(self):
        s = block()
        tilted = apply(s, "angular_dimension", face="Front", axis="ABS.X", angle=10)
        self.assertFalse(choices(tilted, "recognize_chamfers"))
        self.assertFalse(choices(s, "recognize_chamfers"))
        broad = s.makeChamfer(11, 17, [corner_edge(s)])
        self.assertFalse(choices(broad, "recognize_chamfers"))
        outside = s.makeFillet(2, [corner_edge(s)])
        self.assertFalse(choices(outside, "recognize_notch_blends"))
        inside = notch()
        rounds = choices(inside, "recognize_notch_blends")
        self.assertEqual(len(rounds), 2)
        r = apply(inside, "replace_blend", face=rounds[0], setback=1, setback2=2)
        self.assertAlmostEqual(r.Volume, 5100 + (1 - pi / 4) * 40 + 10)
        r = apply(
            outside,
            "replace_blend",
            face=choices(outside, "replace_blend")[0],
            setback=3,
            setback2=4,
        )
        self.assertAlmostEqual(r.Volume, 5940)
        self.assertEqual(len(choices(r, "resize_chamfer")), 1)
        with self.assertRaises(ValueError):
            apply(r, "resize_chamfer", face=choices(r, "resize_chamfer")[0], setback=-1)

    def test_three_edge_junction_roll_order_matches_independent_construction(self):
        s = block()
        first = s.makeFillet(1, [corner_edge(s)])
        rim = next(
            e
            for e in first.Edges
            if isinstance(e.Curve, Part.Line)
            and e.Length > 12
            and e.CenterOfMass.x < 0.001
            and e.CenterOfMass.z > 9.0
        )
        before = first.makeFillet(3, [rim])
        pair = [
            e
            for e in s.Edges
            if e.CenterOfMass.z > 9.9 and (e.CenterOfMass.x < 0.001 or e.CenterOfMass.y < 0.001)
        ]
        stock = s.makeFillet(3, pair)
        expected = stock.makeFillet(1, [corner_edge(stock)])
        seeds = choices(before, "reorder_blends")
        new = apply(before, "reorder_blends", face=seeds, pair_first=True)
        self.assertGreater(abs(new.Volume - before.Volume), 0.1)
        self.assertAlmostEqual(new.Volume, expected.Volume, places=6)
        self.assertEqual(len(choices(new, "reorder_blends")), 3)
        new.check(True)
        with TemporaryDirectory() as folder:
            d, uid = transfer(before, folder)
            self.addCleanup(d.close)
            source = d.active.shapes[uid]
            after = apply(
                source, "reorder_blends", face=choices(source, "reorder_blends"), pair_first=True
            )
            self.assertAlmostEqual(after.Volume, expected.Volume, places=5)
        with self.assertRaises(ValueError):
            apply(before, "reorder_blends", face=seeds[:2])

    def test_step_pattern_capture_cut_and_reattach_preserve_source(self):
        with TemporaryDirectory() as folder:
            d, source = transfer(simple_bores(), folder)
            self.addCleanup(d.close)
            shape = d.active.shapes[source]
            seeds = choices(shape, "resize_pattern")
            self.assertEqual(len(seeds), 2)
            pattern = d.create(
                "resize_pattern",
                "Four holes",
                target=source,
                face=seeds,
                axis="ABS.Y",
                count=4,
                pitch=12,
            )
            result = d.active.shapes[pattern]
            self.assertAlmostEqual(result.Volume, 60000 - 360 * pi)
            for y in (-15, -3, 9, 21):
                self.assertFalse(result.isInside(Vector(-30, y, 4), 1e-7, False))
            d.undo()
            cut = d.create("cut_face", "Cut", target=source, face=[seeds[0]])
            self.assertAlmostEqual(d.active.shapes[cut].Volume, 60000 - 90 * pi)
            paste = d.create(
                "paste_face",
                "Paste",
                target=cut,
                face="Top",
                base=source,
                face2=seeds[0],
                x=20,
                y=0,
            )
            self.assertEqual(list(d.active.outputs), [paste])
            self.assertAlmostEqual(d.active.shapes[paste].Volume, shape.Volume)
            self.assertFalse(d.active.shapes[paste].isInside(Vector(20, 0, 4), 1e-7, False))
            original = resolve(shape, seeds[0])
            self.assertTrue(d.active.shapes[paste].isInside(original.CenterOfMass, 1e-7, False))
            before = d.depth, d.state()
            with self.assertRaises(ValueError):
                d.revise(paste, x=90)
            self.assertEqual((d.depth, d.state()), before)
            with self.assertRaises(ValueError):
                apply(shape, "resize_pattern", face=seeds, pitch=2, count=5, axis="ABS.Y")

    def test_exact_optimization_and_rejection(self):
        source = block().toNurbs()
        result = apply(source, "optimize_face", tolerance=".001 mm")
        self.assertEqual(len(result.Faces), 6)
        self.assertTrue(all(isinstance(f.Surface, Part.Plane) for f in result.Faces))
        self.assertAlmostEqual(result.Volume, source.Volume)
        self.assertTrue(all(isinstance(f.Surface, Part.BSplineSurface) for f in source.Faces))
        split = block().fuse(block().translated(Vector(30, 0, 0)))
        merged = apply(split, "optimize_face")
        self.assertEqual(len(merged.Faces), 6)
        self.assertAlmostEqual(merged.Volume, 12000)
        for bad in (block(), Part.makeCylinder(5, 10).toNurbs()):
            with self.assertRaises(ValueError):
                apply(bad, "optimize_face")

    def test_displaced_polygon_edge_and_signed_bisector_offset(self):
        s = block()
        witness = [[0, 0, 5]]
        moved = apply(s, "move_edge", edges=witness, x=2, z=0)
        self.assertAlmostEqual(moved.Volume, 5800)
        for sign in (-1, 1):
            result = apply(s, "offset_edge", edges=witness, distance=sign * sqrt(2))
            self.assertAlmostEqual(result.Volume, 6000 + 250 * sign)
            self.assertTrue(
                any((e.CenterOfMass - Vector(-sign, -sign, 5)).Length < 1e-7 for e in result.Edges)
            )
        for point in ([0, 0, 0], [1, 1, 5]):
            with self.assertRaises(ValueError):
                apply(s, "offset_edge", edges=[point])
        with self.assertRaises(ValueError):
            apply(s, "move_edge", edges=witness, z=3)

    def test_adaptive_and_selected_openings(self):
        s = block()
        opened = apply(s, "shell_faces", face=["Top", "Bottom"], thickness=2)
        self.assertAlmostEqual(opened.Volume, (30 * 20 - 26 * 16) * 10)
        self.assertFalse(opened.isInside(Vector(15, 10, 0.01), 1e-7, False))
        adaptive = apply(s, "adaptive_shell", face=["Top"], thickness=12, minimum=4)
        self.assertAlmostEqual(adaptive.Volume, 6000 - 6 * 2 * 1)
        with self.assertRaisesRegex(ValueError, "Minimum thickness"):
            apply(s, "adaptive_shell", face=["Top"], thickness=12, minimum=10)
        with self.assertRaises(ValueError):
            apply(simple_bores(), "adaptive_shell", face=["Top"])
