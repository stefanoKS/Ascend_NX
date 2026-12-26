"""Native cylindrical motion, independent stop coordinates and handedness."""

from math import cos, dist, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions
from assembly.configuration import arrangement
from assembly.constraints import constraint_review as review
from assembly.constraints.constraint_refs import picked, resolve
from assembly.solver import MateConflict
from core.frames import ABS, Frame
from core.model import Document
from core.rigid import compose, mirrored


def pose(z, angle):
    return ABS.offset((0, 0, z), (0, 0, radians(angle)))


class Cylindrical(TestCase):
    def setUp(self):
        self.d = d = Document()
        self.addCleanup(d.close)
        self.a = d.commit(actions.add_component(d, "Piston", frame=pose(4, 15)))
        self.b = d.commit(actions.add_component(d, "Housing", fixed=True))

    def joint(self, **options):
        return self.d.commit(actions.constrain(self.d, "Cylindrical", self.a, self.b, **options))

    def verify(self, z, angle, freedoms, document=None):
        d = document or self.d
        actual = d.active.poses[self.a]
        self.assertLess(dist(actual.o, (0, 0, z)), 1e-7)
        self.assertLess(dist(actual.x, (cos(radians(angle)), sin(radians(angle)), 0)), 1e-7)
        self.assertEqual(d.active.freedom[self.a], freedoms)

    def test_free_locked_and_checked_coordinates_remain_independent(self):
        d = self.d
        uid = self.joint()
        self.verify(4, 15, 2)
        self.joint(uid=uid, distance="1 in")
        self.verify(25.4, 15, 1)
        self.assertEqual(review.editable(d.design["root"]["mates"][0]), ["distance"])
        self.joint(uid=uid, angle="1.5707963267948966 rad")
        self.assertNotIn("distance", d.design["root"]["mates"][0])
        self.assertEqual(d.active.freedom[self.a], 1)
        self.joint(uid=uid, distance=0, angle=0)
        self.verify(0, 0, 0)
        self.joint(uid=uid, distance_minimum=-3, distance_maximum=-3, angle_minimum=180, angle_maximum=180)
        self.verify(-3, 180, 0)
        self.joint(uid=uid)
        self.assertEqual(d.active.freedom[self.a], 2)
        self.assertEqual(review.editable(d.design["root"]["mates"][0]), [])
        d.undo()
        self.verify(-3, 180, 0)
        d.redo()
        self.assertEqual(d.active.freedom[self.a], 2)
        d.commit(actions.constrain(d, "Coaxial", self.a, self.b, uid=uid))
        self.assertEqual(d.active.freedom[self.a], 2)

    def test_unilateral_stops_are_not_locks_move_conflicts_are_atomic(self):
        d = self.d
        self.joint(distance_minimum=5, distance_maximum=20, angle_minimum=-15, angle_maximum=10)
        self.verify(5, 10, 2)
        axes = review.axes(d.design["root"], d.active, d.model.parts, d.result.quantities, self.a)
        self.assertEqual({x.kind for x in axes}, {"Slide", "Turn"})
        d.commit(actions.move(d, self.a, pose(20, -15)))
        self.verify(20, -15, 2)
        before = d.state(), d.depth
        for frame in (pose(21, 0), pose(4, 0), pose(9, 10.2), pose(9, -15.2), Frame((1, 0, 8))):
            with self.subTest(frame=frame), self.assertRaisesRegex(ValueError, "Cylindrical"):
                actions.move(d, self.a, frame)
            self.assertEqual((d.state(), d.depth), before)
        with self.assertRaises(MateConflict):
            actions.constrain(d, "Distance", self.a, distance=23)
        self.assertEqual((d.state(), d.depth), before)
        d.undo()
        self.verify(5, 10, 2)
        d.redo()
        self.verify(20, -15, 2)

    def test_signed_angular_interval_crosses_half_turn(self):
        d = self.d
        uid = self.joint(angle_minimum=170, angle_maximum=195, distance=8)
        self.verify(8, 170, 1)
        for angle in (185, -170, 195, 180):
            d.commit(actions.move(d, self.a, pose(8, angle)))
            self.verify(8, angle, 1)
        with self.assertRaisesRegex(ValueError, "blocked"):
            actions.move(d, self.a, pose(8, -160))
        self.joint(uid=uid, distance_maximum=2, angle_minimum=-10, angle=330)
        self.verify(2, -30, 1)

    def test_reject_invalid_units_modes_and_limits(self):
        d = self.d
        before = d.state(), d.depth
        for options in (
            dict(distance_minimum=6, distance_maximum=3),
            dict(angle_minimum=10, angle_maximum=-9),
            dict(angle=10, angle_minimum=15),
            dict(distance=0, distance_maximum=-1),
            dict(angle_maximum="3 mm"),
            dict(distance="9 deg"),
            dict(angle_minimum=-190, angle_maximum=194),
            dict(angle_maximum=270),
            dict(distance_maximum=True),
            dict(local2="ABS.missing"),
            dict(lock=True),
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.joint(**options)
            self.assertEqual((d.state(), d.depth), before)

    def test_equations_share_one_coordinate_in_a_closed_group(self):
        d = self.d
        self.joint(distance_minimum=4, angle_maximum=15)
        d.commit(actions.constrain(d, "Coaxial", self.b, self.a))
        self.verify(4, 15, 2)
        d.commit(actions.move(d, self.a, pose(8, 10)))
        self.verify(8, 10, 2)
        with self.assertRaisesRegex(ValueError, "blocked"):
            actions.move(d, self.a, pose(2, -5))
        d.commit(actions.constrain(d, "Distance", self.a, self.b, distance=7))
        self.verify(7, 10, 1)

    def test_expression_review_arrangement_and_native_reopen(self):
        d = self.d
        d.parameter("Seat", "length", "12 mm")
        uid = self.joint(distance="Seat", angle_maximum=50, distance_minimum=0, distance_maximum=16)
        d.commit(arrangement(d, "Default", policies={uid: "Values"}))
        d.commit(review.plan(d, {uid: {"distance": "1 cm"}}))
        self.verify(10, 15, 1)
        with self.assertRaises(ValueError):
            review.plan(d, {uid: {"angle": 0}})
        d.commit(arrangement(d, "Default", "Restore"))
        self.verify(12, 15, 1)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Cylinder.FCStd")
            d.save(path)
            copy = Document.open(path)
            self.addCleanup(copy.close)
            self.verify(12, 15, 1, copy)
            copy.parameter("Seat", "length", "14 mm")
            self.verify(14, 15, 1, copy)
            self.assertEqual(copy.design["root"]["mates"][0]["angle_maximum"], 50)
            with self.assertRaisesRegex(ValueError, "outside"):
                copy.parameter("Seat", "length", "19 mm")
        self.joint(uid=uid)
        with self.assertRaisesRegex(ValueError, "changed driving"):
            arrangement(d, "Default", "Restore")

    def test_center_defined_by_rim_and_reversed_direction(self):
        import Part
        d = self.d
        d.make_work_part(self.a)
        fid = d.create("cylinder", "Rod", x=3, y=1, diameter=6, height=23)
        d.make_work_part("")
        state = d.model.at(self.a)
        shape = state.shapes[fid]
        wall = next(i for i, f in enumerate(shape.Faces, 1) if isinstance(f.Surface, Part.Cylinder))
        center = next(
            i for i, edge in enumerate(shape.Edges, 1)
            if isinstance(edge.Curve, Part.Circle) and edge.Curve.Location.z > 20
        )
        axis = picked(state, fid, f"Face{wall}", "Cylindrical")
        rim = picked(state, fid, f"Edge{center}", "Cylindrical")
        self.assertIn(".Rim axis ", rim)
        with self.assertRaisesRegex(ValueError, "center on the joint axis"):
            self.joint(local=axis, local2="ABS.O")
        self.joint(local=axis, local2=rim, remote2="ABS.O", distance=9, angle=30, reverse=True)
        world = compose(d.model.world[self.a], resolve(state, rim))
        self.assertLess(dist(world.o, (0, 0, -9)), 1e-7)
        self.assertLess(dist(world.z, (0, 0, -1)), 1e-7)

    def test_reflected_axes_reverse_clocking_and_exchange_stops(self):
        d = self.d
        for cid in (self.a, self.b):
            d.make_work_part(cid)
            d.create("cylinder", "Bar", diameter=6, height=23)
        d.make_work_part("")
        self.joint(angle="20 deg", angle_minimum=-10, angle_maximum="35 deg", distance_minimum=3)
        with self.assertRaisesRegex(ValueError, "Mirror both hands"):
            actions.mirror(d, self.a, "ABS.YZ", "Reused", mapping={}, additional={self.b: "Reuse"})
        copy = d.commit(actions.mirror(
            d, self.a, "ABS.YZ", "Second", "Independent hand",
            mapping={}, additional={self.b: "Independent hand"},
        ))
        record = d.design["root"]["mates"][-1]
        self.assertEqual(record["moving"], copy)
        self.assertEqual(record["angle"], "-(20 deg)")
        self.assertEqual(record["angle_minimum"], "-(35 deg)")
        self.assertEqual(record["angle_maximum"], 10)
        self.assertEqual(record["distance_minimum"], 3)
        expected = mirrored(d.model.world[self.a], d.active.frames["ABS.YZ"])
        self.assertLess(dist(d.model.world[copy].x, expected.x), 1e-7)
        self.assertLess(dist(d.model.world[copy].o, expected.o), 1e-7)
