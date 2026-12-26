"""T08 closed relations, remaining freedoms and last-pose preservation."""

from math import cos, dist, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assembly import actions, review
from assembly.motion import drive
from core.frames import ABS, Frame
from core.model import Document
from core.organize import modify
from core.rigid import compose, relative


def at(degrees, x=0):
    return Frame((x, 0, 0)).offset((0, 0, 0), (0, 0, radians(degrees)))


def four_bar(d, angle=40):
    """A 40 × 16 mm parallelogram with four separate hinge axes."""

    def link(name, length, frame, fixed=False):
        cid = d.commit(actions.add_component(d, name, new_name=name, fixed=fixed, frame=frame))
        d.make_work_part(cid)
        end = d.add(
            "csys", "End", mode="directions", origin=(length, 0, 0), x=(1, 0, 0), xy=(0, 1, 0)
        )
        d.create("block", "Arm", length=length, width=2, height=1)
        d.make_work_part("")
        return cid, end + ".Z"

    base, right = link("Ground", 40, ABS, True)
    crank, tip = link("Crank", 16, at(angle))
    bar, top = link("Coupler", 40, Frame(at(angle).point((16, 0, 0))))
    rocker, upper = link("Rocker", 16, at(angle, 40))
    joints = []
    for a, b, local, remote, name in (
        (crank, base, "ABS.Z", "ABS.Z", "Input"),
        (bar, crank, "ABS.Z", tip, "Wrist"),
        (rocker, bar, upper, top, "Return"),
        (base, rocker, right, "ABS.Z", "Closure"),
    ):
        joints.append(d.commit(actions.constrain(d, "Hinge", a, b, local, remote, name=name)))
    return (base, crank, bar, rocker), joints


class ClosedRelations(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def reopen(self):
        with TemporaryDirectory() as temp:
            path = Path(temp, "Loop.FCStd")
            self.d.save(path)
            d = Document.open(path)
            self.addCleanup(d.close)
            return d

    def same(self, actual, expected, tol=1e-7):
        for key in ("o", "x", "y", "z"):
            self.assertLess(
                dist(getattr(actual, key), getattr(expected, key)), tol, (actual, expected)
            )

    def check_bar(self, d, ids, degrees, driven=False):
        u = radians(degrees)
        top = Frame((16 * cos(u), 16 * sin(u), 0))
        for cid, expected, free in zip(ids, (ABS, at(degrees), top, at(degrees, 40)), (0, 1, 1, 1)):
            self.same(d.active.poses[cid], expected)
            self.assertEqual(d.active.freedom[cid], 0 if driven else free)

    def test_four_bar_driven_hinge_preserves_branch_and_reopens(self):
        d = self.d
        ids, joints = four_bar(d)
        self.check_bar(d, ids, 40)
        d.parameter("Theta", "angle", 55)
        d.commit(drive(d, joints[0], value="Theta"))
        self.check_bar(d, ids, 55, True)
        for angle in (75, 105, 135):
            d.parameter("Theta", "angle", angle)
            self.check_bar(d, ids, angle, True)
        copy = self.reopen()
        self.check_bar(copy, ids, 135, True)
        copy.commit(drive(copy, joints[0], remove=True))
        self.check_bar(copy, ids, 135)
        copy.undo()
        self.check_bar(copy, ids, 135, True)

    def test_four_bar_move_preserves_other_branch_and_indirect_followers(self):
        d = self.d
        ids, joints = four_bar(d, -40)
        _, crank, bar, rocker = ids
        self.check_bar(d, ids, -40)
        marker = d.commit(actions.add_component(d, "Flag", frame=Frame((42, 0, 7))))
        d.commit(actions.constrain(d, "Bond", marker, rocker))
        offset = relative(d.active.poses[rocker], d.active.poses[marker])
        original, depth = d.state(), d.depth
        plan = actions.move(d, crank, at(-66))
        self.assertEqual((d.state(), d.depth), (original, depth))
        self.same(plan.model.world[marker], compose(at(-66, 40), offset))
        d.commit(plan)
        self.check_bar(d, ids, -66)
        before = d.state(), d.depth, dict(d.active.poses)
        with self.assertRaisesRegex(ValueError, "blocked"):
            actions.move(d, bar, Frame((90, 20, 7)))
        self.assertEqual((d.state(), d.depth, d.active.poses), before)
        d.undo()
        self.check_bar(d, ids, -40)
        d.redo()
        self.check_bar(d, ids, -66)
        d.commit(modify(d, joints[-1], suppressed=True))
        d.commit(modify(d, joints[-1], suppressed=False))
        self.check_bar(d, ids, -66)

    def test_single_large_angle_change_keeps_uncrossed_linkage(self):
        d = self.d
        ids, joints = four_bar(d, 35)
        d.commit(drive(d, joints[0], value=140))
        self.check_bar(d, ids, 140, True)

    def test_redundant_closure_and_offset_conflict_name_relations(self):
        d = self.d
        a = d.commit(actions.add_component(d, "Reference", fixed=True))
        b = d.commit(actions.add_component(d, "Follower"))
        d.commit(actions.constrain(d, "Distance", b, a, name="Base height", distance=12))
        closing = d.commit(
            actions.constrain(d, "Distance", a, b, name="Return height", distance=-12)
        )
        self.assertEqual(d.active.freedom, {a: 0, b: 3})
        self.assertIn("Redundant relation Return height", d.active.diagnostics[a])
        before = d.state(), d.depth, dict(d.active.poses)
        with self.assertRaisesRegex(ValueError, "conflict.*Base height.*Return height"):
            actions.constrain(d, "Distance", a, b, name="Return height", distance=-9, uid=closing)
        self.assertEqual((d.state(), d.depth, d.active.poses), before)
        d.commit(actions.move(d, b, Frame((4, 2, 12))))
        self.assertEqual(d.active.poses[b].o, (4, 2, 12))

    def test_free_bond_ring_keeps_relative_poses_and_accepts_any_member_as_lead(self):
        d = self.d
        ids = [
            d.commit(actions.add_component(d, "Part " + str(i), frame=at(15 * i, 9 * i)))
            for i in range(3)
        ]
        for i, member in enumerate(ids):
            d.commit(actions.constrain(d, "Bond", member, ids[i - 1], name="Link " + str(i)))
        self.assertEqual(d.active.freedom, dict.fromkeys(ids, 6))
        p0 = dict(d.active.poses)
        for member in ids:
            goal = d.active.poses[member].offset((5, 3, 2), (0.15, -0.2, 0.6))
            change, names = review.move(d, member, goal, follow=True)
            self.assertFalse(names)
            d.commit(change)
            for cid in ids:
                self.same(d.active.poses[cid], compose(goal, relative(p0[member], p0[cid])))
        d.commit(actions.fix(d, ids[1]))
        self.assertEqual(d.active.freedom, dict.fromkeys(ids, 0))
        with self.assertRaisesRegex(ValueError, "blocked"):
            actions.move(d, ids[0], ABS)

    def test_pattern_back_reference_keeps_generated_member_driven(self):
        d = self.d
        seed = d.commit(actions.add_component(d, "Seed"))
        last = d.commit(actions.pattern(d, seed, "ABS.Z", 2, 5))
        d.commit(actions.constrain(d, "Distance", seed, last, distance=-5, name="Verify pitch"))
        d.commit(actions.move(d, seed, Frame((4, 0, 7))))
        self.assertEqual(d.active.poses[last].o, (4, 0, 12))
        self.assertEqual(d.active.freedom[last], 0)
        before = d.state()
        with self.assertRaisesRegex(ValueError, "blocked"):
            actions.move(d, last, ABS)
        self.assertEqual(d.state(), before)

    def test_oblique_external_reference_and_reversed_rigid_closure(self):
        d = self.d
        base = d.commit(
            actions.add_component(
                d, "Mount", frame=ABS.offset((25, 8, -10), (0.3, 0.2, 0.5)), fixed=True
            )
        )
        a = d.commit(actions.add_component(d, "Shaft"))
        b = d.commit(actions.add_component(d, "Clamp"))
        d.commit(actions.constrain(d, "Rigid", a, base, distance=3, angle=40))
        d.commit(actions.constrain(d, "Rigid", b, a, distance=20, angle=180))
        d.commit(actions.constrain(d, "Rigid", a, b, distance=-20, angle=180, name="Closure"))
        self.assertEqual(d.active.freedom, {base: 0, a: 0, b: 0})
        expected = compose(d.model.world[base], at(40).offset((0, 0, 3), (0, 0, 0)))
        self.same(d.active.poses[b], compose(expected, at(180).offset((0, 0, 20), (0, 0, 0))))
