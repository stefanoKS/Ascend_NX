"""Independent analytic and topology checks on native and STEP-derived local edits."""

from math import pi, sqrt, asin, tan, radians
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.cad_values import bounds, center_of_mass
from core.design import packed_shape, index
from core.model import Document
from direct.seeds import face_options, resolve
from exchange.step import write_step, read_step


def plate(xs=(-25, 25), height=10):
    stock = Part.makeBox(100, 60, height, Vector(-50, -30, 0))
    for x in xs:
        stock = stock.cut(Part.makeCylinder(5, height, Vector(x, 0, 0)))
    return stock


def openings(shape):
    ids = [name for name, _ in face_options(shape, "resize_hole")]
    return sorted(ids, key=lambda name: center_of_mass(resolve(shape, name)).x)


class Faces(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def add(self, op, **fields):
        return self.d.create(op, op + " " + str(self.d.depth), **fields)

    def imported(self, shape):
        return self.add("imported", brep=packed_shape(shape))

    def shape(self, uid):
        solid = self.d.active.shapes[uid]
        self.assertEqual(len(solid.Solids), 1)
        solid.check(True)
        self.assertTrue(solid.isValid())
        return solid

    def reject(self, uid, **updates):
        before = (self.d.state(), self.d.depth)
        with self.assertRaises(ValueError):
            self.d.revise(uid, **updates)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_step_mirror_or_clones_reopen_rewrite_and_missing_group(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Drilled.step"
            write_step(
                path,
                "A",
                {
                    "A": dict(
                        name="Replica", children=[], bodies=[dict(name="Plate", shape=plate())]
                    )
                },
            )
            self.d, _ = Document.from_step(path)
            d = self.d
            self.addCleanup(d.close)
            (base,) = d.active.outputs
            seed = openings(self.shape(base))[0]
            args = dict(
                target=base, face=[seed], face_rule="Mirror", end_plane="ABS.YZ", motion="XYZ", x=5
            )
            before = d.state(), d.depth
            preview = d.plan_feature("move_face", "Slide mirrored holes", args)
            self.assertEqual((d.state(), d.depth), before)
            moved = d.commit(preview)
            s = self.shape(moved)
            self.assertAlmostEqual(s.Volume, 60000 - 500 * pi, 4)
            for x in (-20, 20):
                self.assertFalse(s.isInside(Vector(x, 0, 5), 1e-6, False))
                self.assertTrue(s.isInside(Vector(1.4 * x, 0, 5), 1e-6, False))
            d.undo()
            self.assertEqual((d.state(), d.depth), before)
            d.redo()
            picked = openings(self.shape(moved))[0]
            larger = self.add(
                "resize_hole", target=moved, face=picked, face_rule="Clones", diameter=12
            )
            self.assertAlmostEqual(self.shape(larger).Volume, 60000 - 720 * pi, 4)
            record = index(d.design[d.target]["features"])[larger]
            self.assertEqual(len(record["args"]["linked_faces"]["faces"]), 1)
            self.reject(larger, diameter=55)
            self.reject(base, brep=packed_shape(plate([-25])))
            self.reject(base, brep=packed_shape(plate([-25, 0, 25])))
            self.reject(base, brep=packed_shape(plate([-25, 23])))
            d.revise(base, brep=packed_shape(plate(height=14)))
            self.assertAlmostEqual(self.shape(larger).Volume, (6000 - 72 * pi) * 14, 4)
            native = path.with_suffix(".FCStd")
            d.save(native)
            fresh = Document.open(native)
            self.addCleanup(fresh.close)
            self.assertAlmostEqual(fresh.active.shapes[larger].Volume, (6000 - 72 * pi) * 14, 4)
            fresh.revise(larger, diameter=14)
            again = Path(folder) / "Revised.step"
            fresh.export_step(again)
            root, products, _ = read_step(again)
            body = products[root]["bodies"][0]["shape"]
            self.assertAlmostEqual(body.Volume, (6000 - 98 * pi) * 14, 4)

    def test_normal_and_grouped_cylinder_offsets_and_parallel_planes(self):
        b = self.imported(plate())
        left = openings(self.shape(b))[0]
        o = self.add("offset_region", target=b, face=[left, "Top"], distance=2)
        self.assertAlmostEqual(self.shape(o).Volume, (6000 - 34 * pi) * 12, 5)
        self.d.revise(o, reverse=True)
        self.assertAlmostEqual(self.shape(o).Volume, (6000 - 74 * pi) * 8, 5)
        self.reject(o, distance=-6)
        p = self.add("offset_region", target=b, face="Left", face_rule="Parallel", distance=4)
        self.assertAlmostEqual(self.shape(p).Volume, (108 * 60 - 50 * pi) * 10, 4)
        self.d.revise(p, face_rule="Mirror", end_plane="ABS.YZ")
        self.assertAlmostEqual(bounds(self.shape(p)).XMin, -54)
        self.reject(p, end_plane="ABS.XY")

    def test_rotated_perforated_wall_and_angled_datum_replacement(self):
        pid = self.imported(plate())
        tilted = self.add(
            "move_face",
            target=pid,
            face="Top",
            motion="Rotate",
            axis="ABS.Y",
            angle=5,
            through_center=True,
        )
        s = self.shape(tilted)
        self.assertAlmostEqual(s.Volume, 60000 - 500 * pi, 4)
        self.assertAlmostEqual(bounds(s).ZMax, 10 + 50 * tan(radians(5)), 5)
        self.assertEqual(len(openings(s)), 2)
        self.reject(tilted, angle=45)
        self.reject(tilted, axis="ABS.Z")
        cap = self.d.add(
            "csys", "Inclined", mode="offset", parent="ABS", offset=(0, 0, 12), angles=(0, 5, 0)
        )
        r = self.add("replace_face", target=pid, face="Top", plane=cap + ".XY")
        self.assertAlmostEqual(self.shape(r).Volume, (6000 - 50 * pi) * 12, 4)
        self.assertAlmostEqual(bounds(self.shape(r)).ZMax, 12 + 50 * tan(radians(5)), 5)
        self.d.edit(cap, offset=(0, 0, 13))
        self.assertAlmostEqual(self.shape(r).Volume, (6000 - 50 * pi) * 13, 4)

    def test_replace_to_crown_or_coaxial_wall(self):
        b = self.add("block", x=-10, y=-10, z=0, length=20, width=20, height=12)
        donor = self.imported(Part.makeCylinder(20, 30, Vector(0, -15, -5), Vector(0, 1, 0)))
        seed = next(
            s for s, _ in face_options(self.shape(donor), "replace_face") if s.startswith("Outer")
        )
        crown = self.add(
            "replace_face", target=b, face="Top", base=donor, face2=seed, replacement="Face"
        )
        s = self.shape(crown)
        expected = 20 * (10 * sqrt(20**2 - 10**2) + 20**2 * asin(10 / 20) - 20 * 5)
        self.assertAlmostEqual(s.Volume, expected, 5)
        self.assertAlmostEqual(bounds(s).ZMax, 15, 5)
        self.assertIn(donor, self.d.active.outputs)
        self.d.revise(crown, distance=2, reverse=True)
        self.assertAlmostEqual(bounds(self.shape(crown)).ZMax, 13, 5)
        self.reject(crown, distance=13)
        other = self.imported(Part.makeCylinder(8, 13))
        pin = self.imported(Part.makeCylinder(4, 10))

        def mark(fid):
            return next(
                s for s, _ in face_options(self.shape(fid), "replace_face") if s.startswith("Outer")
            )

        new_pin = self.add(
            "replace_face",
            target=pin,
            face=mark(pin),
            base=other,
            face2=mark(other),
            replacement="Face",
            distance=-1,
        )
        self.assertAlmostEqual(self.shape(new_pin).Volume, 490 * pi)
        self.reject(new_pin, base=donor, face2=seed)

    def test_pull_to_stop_and_local_frame_xyz(self):
        pid = self.imported(plate())
        plane = self.d.add("plane", "Limit", mode="offset", plane="ABS.XY", distance=17)
        pull = self.add(
            "pull_face",
            target=pid,
            face=["Top"],
            limit="Until Selected",
            axis="ABS.Z",
            plane=plane,
            distance=1,
            reverse=True,
        )
        self.assertAlmostEqual(bounds(self.shape(pull)).ZMax, 16)
        self.d.edit(plane, distance=20)
        self.assertAlmostEqual(bounds(self.shape(pull)).ZMax, 19)
        self.reject(pull, axis="ABS.X")
        self.reject(pull, plane="ABS.YZ")
        local = self.d.add(
            "csys", "Local", mode="offset", parent="ABS", offset=(40, 50, 60), angles=(0, 0, 90)
        )
        move = self.add(
            "move_face", target=pid, face=["Front", "Back"], motion="XYZ", frame=local, x=3
        )
        bb = bounds(self.shape(move))
        self.assertAlmostEqual(bb.YMin, -27)
        self.assertAlmostEqual(bb.YMax, 33)
        self.reject(move, x=0)
        self.reject(move, face=["Top", "Back"])

    def test_rotated_copy_and_projected_paste(self):
        pid = self.imported(plate([-20]))
        wall = openings(self.shape(pid))[0]
        copy = self.add(
            "copy_face", target=pid, face=[wall], motion="Rotate", axis="ABS.Z", angle=90
        )
        s = self.shape(copy)
        self.assertFalse(s.isInside(Vector(0, -20, 4), 1e-6, False))
        self.assertAlmostEqual(s.Volume, 60000 - 500 * pi, 4)
        self.reject(copy, angle=1)
        pt = self.d.add("point", "Aim", parent="ABS", xyz=(12, 8, 100))
        blank = self.imported(plate([]))
        pasted = self.add(
            "paste_face", target=blank, face="Top", base=pid, face2=wall, position=pt, x=2, y=-3
        )
        s = self.shape(pasted)
        self.assertFalse(s.isInside(Vector(14, 5, 4), 1e-6, False))
        self.d.edit(pt, xyz=(-12, -8, -2))
        self.assertFalse(self.shape(pasted).isInside(Vector(-10, -11, 4), 1e-6, False))
        self.reject(pasted, x=90)

    def test_heal_multiple_clones_bevel_boss_and_slot(self):
        b = self.imported(plate())
        mark = openings(self.shape(b))[0]
        healed = self.add("delete_face", target=b, face=mark, face_rule="Clones")
        self.assertAlmostEqual(self.shape(healed).Volume, 60000)
        self.reject(healed, face=["Top"], face_rule="Selected")
        stock = Part.makeBox(60, 40, 10)
        chamfer = stock.makeChamfer(2, [stock.Edges[0]])
        bev = self.imported(chamfer)
        seed = next(
            s for s, t in face_options(self.shape(bev), "delete_face") if t.startswith("Bevel")
        )
        restored = self.add("delete_face", target=bev, face=seed)
        self.assertAlmostEqual(self.shape(restored).Volume, 24000)
        boss = stock.fuse(Part.makeCylinder(4, 5, Vector(10, 10, 10)))
        tool = Part.makeBox(12, 6, 10, Vector(25, 22, 0))
        for x in (25, 37):
            tool = tool.fuse(Part.makeCylinder(3, 10, Vector(x, 25, 0)))
        body = self.imported(boss.cut(tool).removeSplitter())
        marks = [s for s, _ in face_options(self.shape(body), "delete_face")]
        ids = [next(s for s in marks if s.startswith(kind)) for kind in ("Outer", "Slot")]
        fixed = self.add("delete_face", target=body, face=ids)
        self.assertAlmostEqual(self.shape(fixed).Volume, 24000, 5)
        self.reject(fixed, face=marks)
