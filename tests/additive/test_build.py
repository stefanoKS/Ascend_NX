"""Analytic measures, persistence and occurrence identity in geometric build preparation."""

from math import cos, dist, pi, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from additive.tray import plan
from assembly.actions import add_component, move
from core.design import packed_shape
from core.frames import Frame, X, Y, Z, ZERO
from core.model import Document
from core.cad_values import center_of_mass
from exchange.step import read_step


def pair(d):
    a = d.commit(add_component(d, "Left", new_name="Plate"))
    d.make_work_part(a)
    plate = d.create("block", "Stock", length=20, width=20, height=5)
    frame = d.create("print_csys", "Contact", method="Bed face", source=plate, face="Bottom")
    owner = d.target
    d.make_work_part("")
    b = d.commit(add_component(d, "Right", owner, frame=Frame((25, 0, 0))))
    return a, b, plate, frame


class Builds(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def reopen(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "build.FCStd"
            self.d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            return fresh

    def test_print_frame_methods_children_and_upstream_changes(self):
        d = self.d
        block = d.create("block", "Base", length=30, width=20, height=5)
        f = d.create("print_csys", "Print", method="Bed face", face="Right", source=block)
        self.assertLess(dist(d.active.frames[f].z, (-1, 0, 0)), 1e-8)
        self.assertLess(dist(d.active.frames[f + ".O"].o, (30, 10, 2.5)), 1e-8)
        self.assertEqual(d.active.frames[f + ".XY"], d.active.frames[f])
        self.assertEqual(d.active.geometry_datums[f]["kind"], "csys")
        d.revise(block, length=40)
        self.assertAlmostEqual(d.active.frames[f].o[0], 40)
        d.revise(f, reverse=True)
        self.assertLess(dist(d.active.frames[f].z, X), 1e-8)
        d.undo()
        d.create("print_csys", "Custom", frame=f, rotation=90)
        g = self.reopen()
        self.assertEqual(g.active.frames[f], d.active.frames[f])
        d.revise(f, method="Minimum height")
        self.assertLess(dist(d.active.frames[f].z, Z), 1e-8)
        before = d.state(), d.depth
        for args in [
            dict(method="Bed face", face="Face6"),
            dict(method="Minimum overhang", angle=93),
            dict(method="User defined", frame=f),
            dict(method="Missing"),
        ]:
            with self.assertRaises(ValueError):
                d.revise(f, **args)
            self.assertEqual((d.state(), d.depth), before)

    def test_planar_overhang_score_changes_direction(self):
        d = self.d
        cross = (
            Part.makeBox(60, 50, 4, Vector(0, 0, 6))
            .fuse(Part.makeBox(10, 50, 16, Vector(25, 0, 0)))
            .removeSplitter()
        )
        stock = d.create("imported", "Cross", brep=packed_shape(cross))
        f = d.create("print_csys", "Low", source=stock, method="Minimum height")
        g = d.create("print_csys", "Clean", source=stock, method="Minimum overhang")
        self.assertLess(dist(d.active.frames[f].z, Z), 1e-7)
        self.assertLess(dist(d.active.frames[g].z, Y), 1e-7)
        low = plan(d, dict(frame=f)).model.trays["root"]
        clean = plan(d, dict(frame=g)).model.trays["root"]
        self.assertAlmostEqual(low.height, 16)
        self.assertAlmostEqual(low.area, 2500)
        self.assertAlmostEqual(clean.height, 50)
        self.assertAlmostEqual(clean.area, 0)

    def test_posts_dimensions_clear_reset_undo_and_reopen(self):
        d = self.d
        stock = d.create("block", "Base", length=30, width=20, height=5)
        d.parameter("Lift", "length", "4 mm")
        args = dict(
            z="Lift", x=7, y=-4, thickness=0.2, clearance=0.5, faces=[["", stock, "Bottom"]]
        )
        before = d.state(), d.depth
        change = plan(d, args)
        self.assertEqual((d.state(), d.depth), before)
        build = change.model.trays["root"]
        self.assertEqual(build.layers, 45)
        self.assertAlmostEqual(build.volume, 6 * pi * 3.5)
        self.assertLess(dist(tuple(center_of_mass(build.bodies["", stock])), (7, -4, 6.5)), 1e-7)
        for support in build.supports.values():
            self.assertEqual(len(support.Solids), 6)
            support.check(True)
        d.commit(change)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        g = self.reopen()
        self.assertAlmostEqual(g.model.trays["root"].volume, 21 * pi)
        g.parameter("Lift", "length", "6 mm")
        self.assertAlmostEqual(g.model.trays["root"].volume, 33 * pi)
        g.commit(plan(g, dict(args, style="Square")))
        self.assertAlmostEqual(g.model.trays["root"].volume, 6 * 4 * 5.5)
        g.commit(plan(g, dict(args, faces=[])))
        self.assertEqual(g.model.trays["root"].volume, 0)
        g.commit(plan(g, None))
        self.assertNotIn("build_tray", g.design["root"])
        g.undo()
        self.assertIn("build_tray", g.design["root"])

    def test_trimmed_and_tilted_block_supports(self):
        d = self.d
        body = Part.makeBox(30, 20, 5).cut(Part.makeCylinder(3, 5, Vector(15, 10, 0)))
        f = d.create("imported", "Drilled", brep=packed_shape(body))
        raw = dict(z=4, style="Block", faces=[["", f, "Bottom"]])
        build = plan(d, raw).model.trays["root"]
        self.assertAlmostEqual(build.volume, 4 * (600 - 9 * pi), 5)
        s = next(iter(build.supports.values()))
        self.assertFalse(s.isInside(Vector(0, 0, 2), 1e-6, False))
        u = d.add("csys", "Tilt", mode="offset", parent="ABS", offset=(0, 0, 0), angles=(15, 0, 0))
        tilted = plan(d, dict(raw, frame=u)).model.trays["root"]
        # OCCT integrates the oblique extrusion / plane intersection numerically.
        expected = (600 - 9 * pi) * cos(radians(15)) * (4 + 10 * sin(radians(15)))
        self.assertAlmostEqual(tilted.volume, expected, delta=expected * 1e-6)
        posts = plan(d, dict(raw, style="Round", frame=u, pitch=8)).model.trays["root"]
        self.assertTrue(posts.volume > 0)
        for column in next(iter(posts.supports.values())).Solids:
            column.check(True)

    def test_shared_body_group_pose_stale_warning_and_step(self):
        d = self.d
        a, b, f, u = pair(d)
        original = d.active.poses.copy()
        raw = dict(z=4, rotation=90, style="Block", frame=u, frame_path=a, faces=[[b, f, "Bottom"]])
        d.commit(plan(d, raw))
        build = d.model.trays["root"]
        self.assertEqual(len(build.bodies), 2)
        left, right = (center_of_mass(build.bodies[path, f]) for path in (a, b))
        self.assertLess(dist(tuple(right - left), (0, 25, 0)), 1e-7)
        self.assertAlmostEqual(build.volume, 1600)
        self.assertEqual(d.active.poses, original)
        with TemporaryDirectory() as folder:
            fn = Path(folder) / "assembly.step"
            d.export_step(fn)
            root, products, _ = read_step(fn)
            uses = products[root]["children"]
            self.assertEqual(len(uses), 2)
            self.assertEqual(uses[0]["definition"], uses[1]["definition"])
            self.assertAlmostEqual(max(r["frame"].o[0] for r in uses), 25)
            bodies = [b for p in products.values() for b in p["bodies"]]
            self.assertEqual(len(bodies), 1)
            self.assertAlmostEqual(bodies[0]["shape"].Volume, 2000)
        d.commit(move(d, b, Frame((25, 0, 2))))
        self.assertAlmostEqual(d.model.trays["root"].volume, 2400)
        d.commit(move(d, b, Frame((45, 0, 10)).offset(ZERO, (0, pi, 0))))
        self.assertIn("support face", d.model.trays["root"].error)
        self.assertFalse(d.model.trays["root"].supports)
        g = self.reopen()
        self.assertIn("support face", g.model.trays["root"].error)
        g.commit(plan(g, dict(raw, faces=[])))
        self.assertFalse(g.model.trays["root"].error)
        d.undo()
        self.assertAlmostEqual(d.model.trays["root"].volume, 2400)

    def test_interference_single_member_and_invalid_build_checks(self):
        d = self.d
        a, b, f, _ = pair(d)
        d.commit(move(d, b, Frame((0, 0, 8))))
        raw = dict(z=2, style="Block", faces=[[b, f, "Bottom"]])
        with self.assertRaisesRegex(ValueError, "crosses"):
            plan(d, raw)
        only = plan(d, dict(raw, scope="Body", path=b, source=f)).model.trays["root"]
        self.assertEqual(set(only.bodies), {(b, f)})
        self.assertAlmostEqual(only.volume, 800)
        d.commit(move(d, b, Frame((5, 0, 1))))
        with self.assertRaisesRegex(ValueError, "overlap"):
            plan(d, {})
        d.undo()
        before = d.state(), d.depth
        for updates in [
            dict(width=17),
            dict(x=130),
            dict(height=10),
            dict(z=-1),
            dict(offset=-0.5),
            dict(angle=90),
            dict(thickness=0),
            dict(frame="Missing"),
            dict(faces=[[a, f, "Top"]]),
            dict(faces=[[a, f, "Bottom"]] * 2),
            dict(style="Round", pitch=1),
            dict(style="Square", diameter=0.1, pitch=0.2),
            dict(clearance=-1),
            dict(clearance=100),
            dict(style="bad"),
            dict(faces=["Face1"]),
        ]:
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                plan(
                    d,
                    dict(raw, faces=[[a, f, "Bottom"]], **updates)
                    if "faces" not in updates
                    else dict(raw, **updates),
                )
            self.assertEqual((d.state(), d.depth), before)
