"""T08 and T10 group pose projection and exact endpoint checks."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assembly import actions, review
from assembly.kinematics import studies
from core.frames import ABS, Frame
from core.guide import guide
from core.model import Document
from core.rigid import relative


def boxes(d):
    a = d.commit(actions.add_component(d, "Base", new_name="Cube", fixed=True))
    d.make_work_part(a)
    d.create("block", "Stock", length=10, width=10, height=10)
    d.make_work_part("")
    part = d.model.owners[a]
    b = d.commit(actions.add_component(d, "Slider", part, frame=Frame((20, 0, 0))))
    c = d.commit(actions.add_component(d, "Follower", part, frame=Frame((40, 0, 0))))
    return a, b, c


class ReviewChecks(unittest.TestCase):
    def test_project_group_into_intersection_of_two_planes(self):
        d = Document()
        self.addCleanup(d.close)
        a, b, c = boxes(d)
        d.commit(actions.constrain(d, "Planar", b, a, "ABS.XY", "ABS.XY", name="Top"))
        d.commit(actions.constrain(d, "Planar", c, a, "ABS.YZ", "ABS.YZ", name="Side", distance=40))
        initial = d.state()
        goal = Frame((24, 6, 8))
        with self.assertRaisesRegex(ValueError, "blocked"):
            review.move(d, b, goal, more=[c])
        change, names = review.move(d, b, goal, follow=True, more=[c])
        self.assertEqual(list(names), ["Top", "Side"])
        self.assertEqual(change.model.world[b].o, (20, 6, 0))
        self.assertEqual(change.model.world[c].o, (40, 6, 0))
        self.assertEqual(d.state(), initial)
        with self.assertRaisesRegex(ValueError, "fixed"):
            review.move(d, b, goal, follow=True, more=[a])
        with self.assertRaisesRegex(ValueError, "Top, Side"):
            review.move(d, b, Frame((24, 0, 9)), follow=True, more=[c])
        d.commit(change)
        with TemporaryDirectory() as temp:
            path = Path(temp, "Group.FCStd")
            d.save(path)
            reopened = Document.open(path)
            self.addCleanup(reopened.close)
            self.assertEqual(reopened.model.world[c].o, (40, 6, 0))
            self.assertEqual(reopened.active.freedom[b], 3)
            self.assertEqual(reopened.design[d.target]["mates"], d.design[d.target]["mates"])
        d.undo()
        self.assertEqual(d.state(), initial)

    def test_rotation_with_pivot_on_secondary_member_and_internal_bond(self):
        d = Document()
        self.addCleanup(d.close)
        _, b, c = boxes(d)
        d.commit(actions.constrain(d, "Hinge", c))
        d.commit(actions.constrain(d, "Bond", b, c))
        goal = Frame((20, 0, 0)).offset((1, 0, 0), (0, 0, pi / 2))
        change, names = review.move(d, b, goal, more=[c], follow=True)
        self.assertEqual(list(names), ["Hinge"])
        self.assertAlmostEqual(change.model.world[b].o[1], 20)
        self.assertAlmostEqual(change.model.world[b].o[0], 0)
        self.assertEqual(change.model.world[c].o, ABS.o)
        self.assertEqual(relative(change.model.world[c], change.model.world[b]).o, (20, 0, 0))
        self.assertEqual(change.model.parts[d.target].freedom[c], 1)

    def test_endpoint_measurements_and_duplicate(self):
        d = Document()
        self.addCleanup(d.close)
        a, b, c = boxes(d)
        before = d.state()
        change, _ = review.move(d, b, Frame((10, 0, 0)), more=[c])
        pairs = review.check_position(d, change)
        self.assertEqual(len(pairs), 2)
        self.assertEqual((pairs[0]["a"], pairs[0]["b"]), (a, b))
        self.assertEqual(pairs[0]["kind"], "Contact")
        self.assertFalse(pairs[0]["blocked"])
        self.assertTrue(review.check_position(d, change, "0.01 mm")[0]["blocked"])
        with self.assertRaises(ValueError):
            review.check_position(d, change, "-4 in")
        with self.assertRaises(ValueError):
            review.check_position(d, change, "5 deg")
        copy, _ = review.move(d, b, Frame((5, 0, 0)), duplicate=True, follow=True)
        overlap = review.check_position(d, copy)
        self.assertEqual(len(overlap), 3)
        self.assertTrue(overlap[0]["blocked"])
        self.assertAlmostEqual(overlap[0]["volume_mm3"], 500)
        self.assertEqual(d.state(), before)
        d.commit(change)
        with self.assertRaisesRegex(ValueError, "Stale"):
            review.check_position(d, copy)

    def test_nested_stops_measured_in_display_coordinates(self):
        d = guide()
        self.addCleanup(d.close)
        *_, left, right = studies.options(d)
        parent, _, child = right.rpartition("/")
        d.make_work_part(parent)
        d.commit(actions.fix(d, child, False))
        goal = actions.displacement(d.active.poses[child], (0, 80, 0), (0, 0, 0))
        change, _ = review.move(d, child, goal)
        checks = review.check_position(d, change)
        self.assertEqual(len(checks), 4)
        self.assertEqual((checks[0]["a"], checks[0]["b"]), (left, right))
        self.assertAlmostEqual(checks[0]["volume_mm3"], 3072 - 24 * pi)
