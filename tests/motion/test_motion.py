"""Dimensions, freedoms, rigid transforms and transfer checks for assembly motions."""

import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from assembly.actions import add_component, constrain, move
from assembly.motion import drive, explode, sequence, placement_rule
from core import organize
from core.design import index
from core.frames import Frame
from core.inspect_design import bodies
from core.model import Document
from exchange.step import read_step


def pair(d):
    parent = d.work
    a = d.commit(add_component(d, "Left", new_name="Carrier", frame=Frame((10, 0, 0))))
    d.make_work_part(parent + "/" + a if parent else a)
    shared = d.target
    d.create("block", "Block", length=10, width=5, height=4)
    d.make_work_part(parent)
    b = d.commit(add_component(d, "Right", shared, frame=Frame((40, 0, 0))))
    return a, b


def rig(d):
    cs = [d.commit(add_component(d, name)) for name in ("Wheel", "Driven", "Rack", "Return")]
    # Register the last follower first to exercise ordering independent of dependency direction.
    joints = [None] * 4
    for i in reversed(range(4)):
        joints[i] = d.commit(
            constrain(d, "Hinge" if i < 2 else "Slide", cs[i], name=f"Joint {i + 1}")
        )
    return cs, joints


def shown(model, work=""):
    return {e["path"]: e["frame"] for e in model.scene(work)}


class Motion(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def reopened(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Motion.FCStd"
            self.d.save(path)
            doc = Document.open(path)
            self.addCleanup(doc.close)
            return doc

    def test_joint_freedoms_cylindrical_independence_and_ball_center(self):
        d = self.d
        for kind, free in (("Hinge", 1), ("Slide", 1), ("Coaxial", 2), ("Ball", 3)):
            c = d.commit(add_component(d, kind))
            d.commit(constrain(d, kind, c))
            self.assertEqual(d.active.freedom[c], free)
            if kind == "Coaxial":
                d.commit(move(d, c, Frame((0, 0, 7))))
                goal = d.active.poses[c].offset((0, 0, 0), (0, 0, math.pi / 2))
                d.commit(move(d, c, goal))
                self.assertAlmostEqual(d.active.poses[c].o[2], 7)
                self.assertAlmostEqual(d.active.poses[c].x[1], 1)
            if kind == "Ball":
                d.commit(move(d, c, Frame().offset((0, 0, 0), (0.3, 0.4, 0.5))))
                self.assertEqual(d.active.poses[c].o, (0, 0, 0))
            if kind in ("Hinge", "Ball"):
                with self.assertRaisesRegex(ValueError, "blocked"):
                    move(d, c, Frame((0, 0, 10)))

    def test_gear_rack_and_cable_chain_tracks_unwrapped_angle_and_conserved_length(self):
        d = self.d
        (a, b, c, f), (j, k, rack, m) = rig(d)
        d.parameter("Turn", "angle", "90 deg")
        d.commit(drive(d, j, value="Turn"))
        d.commit(drive(d, k, "Gear", source=j, ratio="1 / 2"))
        d.commit(drive(d, rack, "Rack", source=k, radius="2 cm", phase=10))
        d.commit(drive(d, m, "Cable", source=rack, ratio=2, phase=50))
        for cid in (a, b, c, f):
            self.assertEqual(d.active.freedom[cid], 0)
        self.assertAlmostEqual(d.active.poses[b].x[1], -math.sqrt(0.5))
        self.assertAlmostEqual(d.active.poses[c].o[2], 10 - 5 * math.pi)
        d.parameter("Turn", "angle", "810 deg")
        self.assertAlmostEqual(d.active.poses[c].o[2], 10 - 45 * math.pi)
        self.assertAlmostEqual(d.active.poses[c].o[2] + d.active.poses[f].o[2] / 2, 25)
        copy = self.reopened()
        self.assertAlmostEqual(copy.active.motion_values[k], -405 * math.pi / 180)
        copy.commit(drive(copy, k, "Gear", source=j, ratio=0.5, reverse=False))
        self.assertAlmostEqual(copy.active.poses[c].o[2], 10 + 45 * math.pi)
        copy.undo()
        self.assertAlmostEqual(copy.active.poses[c].o[2], 10 - 45 * math.pi)
        copy.commit(drive(copy, m, remove=True))
        self.assertEqual(copy.active.freedom[f], 1)

    def test_motion_cycles_conflicts_limits_and_bad_units_leave_poses_intact(self):
        d = self.d
        cs, (j, k, rack, m) = rig(d)
        d.parameter("Input", "angle", 30)
        d.commit(drive(d, j, value="Input"))
        d.commit(drive(d, k, "Gear", source=j, maximum=5, minimum=-40))
        before = d.state(), d.depth, dict(d.active.poses)
        for expr in (-6, 45):
            with self.assertRaisesRegex(ValueError, "travel limit"):
                d.parameter("Input", "angle", expr)
        with self.assertRaisesRegex(ValueError, "Circular"):
            drive(d, j, "Gear", source=k)
        with self.assertRaisesRegex(ValueError, "Restore"):
            organize.modify(d, j, suppressed=True)
        with self.assertRaisesRegex(ValueError, "conflict"):
            constrain(d, "Rigid", cs[0])
        for invalid in (
            dict(source=j, radius=-3),
            dict(source=j, radius="1 deg"),
            dict(source=m),
            dict(source="missing"),
        ):
            with self.assertRaises(ValueError):
                drive(d, rack, "Rack", **invalid)
        self.assertEqual((d.state(), d.depth, d.active.poses), before)

    def test_explosion_never_changes_measurements_or_step_and_reopens_at_cursor(self):
        d = self.d
        a, b = pair(d)
        before = d.state(), d.depth, dict(d.active.poses)
        preview = explode(d, "Service", a, (15, 0, 0))
        self.assertEqual(shown(preview.model)[a].o, (25, 0, 0))
        self.assertEqual((d.state(), d.depth, d.active.poses), before)
        d.commit(preview)
        d.commit(explode(d, "Service", b, (0, 30, 0), angles=(0, 0, 90)))
        d.commit(explode(d, "Service", b, (7, 0, 0), space="Local"))
        self.assertAlmostEqual(shown(d.model)[b].o[1], 37)
        self.assertEqual(d.active.poses, before[2])
        self.assertEqual([body.BoundBox.XMin for _, _, body, _ in bodies(d)], [10, 40])
        self.assertEqual([body.BoundBox.YMin for _, _, body, _ in bodies(d)], [0, 0])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Assembly.step"
            d.export_step(path)
            root, products, _ = read_step(path)
            poses = [c["frame"].o for c in products[root]["children"]]
            self.assertEqual(poses, [(10, 0, 0), (40, 0, 0)])
        d.commit(sequence(d, "Service", 1))
        copy = self.reopened()
        self.assertEqual(shown(copy.model)[a].o, (25, 0, 0))
        self.assertEqual(shown(copy.model)[b].o, (40, 0, 0))
        copy.commit(sequence(copy))
        self.assertEqual(shown(copy.model), before[2])
        copy.undo()
        self.assertEqual(shown(copy.model)[a].o, (25, 0, 0))

    def test_nested_sequence_placement_variants_and_local_edit_coordinates(self):
        d = self.d
        d.parameter("Station", "length", 20)
        sub = d.commit(add_component(d, "Unit"))
        d.commit(placement_rule(d, sub, offset=("Station", 0, 0), angles=(0, 0, 90)))
        with self.assertRaisesRegex(ValueError, "placement rule"):
            move(d, sub, Frame())
        d.make_work_part(sub)
        a, b = pair(d)
        d.commit(explode(d, "Insert", a, (5, 0, 0)))
        d.make_work_part("")
        d.commit(explode(d, "Service", sub, (0, 3, 0)))
        d.parameter("Station", "length", "3 cm")
        self.assertAlmostEqual(shown(d.model)[sub + "/" + a].o[0], 30)
        self.assertAlmostEqual(shown(d.model)[sub + "/" + a].o[1], 18)
        self.assertAlmostEqual(d.model.world[sub + "/" + a].o[1], 10)
        self.assertAlmostEqual(shown(d.model, sub)[sub + "/" + b].o[0], 40)
        self.assertAlmostEqual(shown(d.model, sub)[sub + "/" + a].o[0], 15)
        copy = self.reopened()
        self.assertEqual(copy.active.freedom[sub], 0)
        copy.commit(placement_rule(copy, sub, remove=True))
        self.assertEqual(copy.active.freedom[sub], 6)

    def test_edit_steps_and_invalid_native_records(self):
        d = self.d
        a, b = pair(d)
        d.commit(explode(d, "Service", a, (2, 0, 0)))
        d.commit(explode(d, "Service", b, (1, 1, 1)))
        d.commit(explode(d, "New", a, (3, 0, 0), previous="Service", action="Replace", step=1))
        d.commit(explode(d, "New", action="Delete step", step=2))
        self.assertEqual(shown(d.model)[a].o, (13, 0, 0))
        self.assertEqual(shown(d.model)[b].o, (40, 0, 0))
        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "missing"):
            organize.remove(d, a)
        for payload in (
            {"component": "missing"},
            {"offset": [1, 2]},
            {"angles": [1, 2, "3 mm"]},
            {"motions": [{"type": "Other"}]},
        ):
            graph = d.design
            graph["root"]["explosions"][0]["steps"][0].update(payload)
            with self.assertRaises(ValueError):
                d.plan_design(graph)
        graph = d.design
        index(graph["root"]["components"])[b]["placement_rule"] = {"frame": "ABS"}
        with self.assertRaises(ValueError):
            d.plan_design(graph)
        self.assertEqual((d.state(), d.depth), before)
        d.commit(explode(d, "New", action="Delete view"))
        self.assertEqual(shown(d.model)[a].o, (10, 0, 0))
