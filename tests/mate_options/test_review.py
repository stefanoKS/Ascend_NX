"""Active constraint graph, local velocity directions and linked review edits."""

from math import cos, dist, pi, sin
from assembly import actions as a
from assembly.constraints import constraint_review as review
from assembly.configuration import arrangement, pattern
from assembly.solver import MateConflict
from assembly.kinematics.loops_example import four_bar
from assembly.motion import drive
from core.design import index
from core.frames import cross, dot
from tests.accept_assembly.trial import Trial
from tests.motion.test_motion import rig
from verification.actions import roundtrip, undo_redo


def axes(d, cid):
    return review.axes(d.design[d.target], d.active, d.model.parts, d.result.quantities, cid)


def coupled(d):
    cs, joints = rig(d)
    first, second, rack, end = joints
    d.commit(drive(d, first, value=30))
    d.commit(drive(d, second, "Gear", source=first, ratio=1))
    d.commit(drive(d, rack, "Rack", source=second, radius=10))
    d.commit(drive(d, end, "Cable", source=rack, ratio=2))
    return cs, joints


class Review(Trial):
    def test_roots_through_a_driven_placement_and_its_followers(self):
        d = self.d
        rail = self.stock("Rail")
        mid = d.commit(
            a.constrain(d, "Distance", rail, local="ABS.XY", remote="ABS.XY", distance=3)
        )
        d.commit(pattern(d, rail, count=3, spacing=34))
        last = d.design[d.target]["patterns"][0]["members"][-1]
        cap = self.stock("Cap")
        end = d.commit(a.constrain(d, "Rigid", cap, last))
        net = review.Network(d.design[d.target], d.active)
        self.assertEqual(net.path(cap), [cap, last, rail, ""])
        self.assertEqual([m["id"] for m in net.related(last, "Drivers")], [mid])
        self.assertEqual([m["id"] for m in net.related(rail, "Dependents")], [end])
        self.assertEqual(axes(d, last), [])
        d.commit(review.plan(d, {mid: dict(distance="8 mm")}))
        self.assertLess(dist(d.model.world[cap].o, (68, 0, 8)), 1e-7)
        roundtrip(d)

    def test_loop_conflict_rows_and_coordinated_offsets(self):
        d = self.d
        left = self.stock("Left")
        right = self.stock("Right")
        first = d.commit(a.constrain(d, "Rigid", left, right))
        second = d.commit(a.constrain(d, "Rigid", right, left))
        before = d.state()
        with self.assertRaises(MateConflict) as rejected:
            review.plan(d, {first: dict(distance=3)})
        self.assertEqual(set(rejected.exception.relations), {first, second})
        self.assertEqual(d.state(), before)
        d.commit(review.plan(d, {first: dict(distance=3), second: dict(distance=-3)}))
        self.assertAlmostEqual(d.model.world[left].o[2] - d.model.world[right].o[2], 3)
        undo_redo(d, before)
        roundtrip(d)

    def test_offset_pin_free_coaxial_seat_lock(self):
        d = self.d
        pin = self.stock("Pin")
        self.assertEqual([a.kind for a in axes(d, pin)], ["Slide"] * 3 + ["Turn"] * 3)
        d.make_work_part(pin)
        local = d.add(
            "csys", "Bearing", mode="directions", origin=(4, 2, 0), x=(1, 0, 0), xy=(0, 1, 0)
        )
        d.make_work_part("")
        target = d.add(
            "csys", "Mount", mode="directions", origin=(20, 8, 0), x=(1, 0, 0), xy=(0, 1, 0)
        )
        coax = d.commit(a.constrain(d, "Coaxial", pin, local=local + ".Z", remote=target + ".Z"))
        slide, turn = axes(d, pin)
        self.assertEqual((slide.kind, turn.kind), ("Slide", "Turn"))
        self.assertLess(dist(slide.direction, (0, 0, 1)), 1e-7)
        self.assertLess(dist(turn.origin, (20, 8, 0)), 1e-6)
        self.assertAlmostEqual(turn.advance, 0)
        d.commit(a.constrain(d, "Touch", pin, local="ABS.XY", remote="ABS.XY", distance=5))
        (spin,) = axes(d, pin)
        self.assertLess(dist(spin.origin, (20, 8, 5)), 1e-6)
        d.commit(
            a.constrain(
                d, "Coaxial", pin, local=local + ".Z", remote=target + ".Z", uid=coax, lock=True
            )
        )
        self.assertFalse(axes(d, pin))
        d.undo()
        self.assertEqual(len(axes(d, pin)), 1)
        roundtrip(d, lambda r: self.assertLess(dist(axes(r, pin)[0].origin, (20, 8, 5)), 1e-6))

    def test_oblique_plane_and_all_three_rotation_axes(self):
        d = self.d
        cid = self.stock()
        datum = d.add("csys", "Tilt", angles=(20, 30, 40))
        normal = d.active.frames[datum].z
        mid = d.commit(a.constrain(d, "Planar", cid, local="ABS.XY", remote=datum + ".XY"))
        x, y, w = axes(d, cid)
        self.assertLess(abs(dot(normal, x.direction)), 1e-6)
        self.assertLess(abs(dot(normal, y.direction)), 1e-6)
        self.assertLess(abs(dot(x.direction, y.direction)), 1e-6)
        self.assertAlmostEqual(abs(dot(w.direction, normal)), 1)
        d.commit(a.constrain(d, "Ball", cid, local="ABS.O", remote=datum + ".O", uid=mid))
        free = axes(d, cid)
        self.assertEqual([a.kind for a in free], ["Turn"] * 3)
        self.assertAlmostEqual(
            abs(dot(cross(free[0].direction, free[1].direction), free[2].direction)), 1
        )

    def test_closed_loop_projects_tangents_of_all_free_bodies(self):
        d = four_bar(40)
        self.addCleanup(d.close)
        ids = {c["name"]: k for k, c in d.model.occurrences.items()}
        hinge = next(m["id"] for m in d.design[d.target]["mates"] if m["name"] == "Input")
        self.assertFalse(axes(d, ids["Crank"]))
        d.commit(drive(d, hinge, remove=True))
        (spin,) = axes(d, ids["Crank"])
        self.assertEqual(spin.kind, "Turn")
        self.assertAlmostEqual(abs(spin.direction[2]), 1)
        self.assertLess(dist(spin.origin[:2], d.active.poses[ids["Crank"]].o[:2]), 1e-5)
        (translation,) = axes(d, ids["Coupler"])
        self.assertEqual(translation.kind, "Slide")
        self.assertAlmostEqual(
            abs(dot(translation.direction, (-sin(pi * 40 / 180), cos(pi * 40 / 180), 0))), 1
        )
        self.assertEqual(len(axes(d, ids["Rocker"])), 1)
        self.assertFalse(axes(d, ids["Base"]))

    def test_duplicate_names_and_single_solve_for_two_edits(self):
        d = self.d
        body = self.stock()
        first, other = [
            d.commit(
                a.constrain(
                    d, "Distance", body, local="ABS.XY", remote="ABS.XY", distance=3, name="Gauge"
                )
            )
            for _ in range(2)
        ]
        self.assertEqual(d.active.redundant_mates, {other})
        self.reject(lambda: review.plan(d, {first: dict(distance=-4)}), "Gauge")
        self.reject(lambda: review.plan(d, {first: dict(distance="90 deg")}), "Gauge")
        self.reject(lambda: review.plan(d, {first: dict(reference="broken")}), "supported")
        before = d.state()
        d.commit(review.plan(d, {first: dict(distance=-4), other: dict(distance="-4 mm")}))
        self.assertAlmostEqual(d.active.poses[body].o[2], -4)
        self.assertEqual(d.active.redundant_mates, {other})
        undo_redo(d, before)
        roundtrip(d)
        d.commit(review.plan(d, {first: dict(state="Suppressed")}))
        self.assertFalse(d.active.redundant_mates)

    def test_network_fixed_path_and_suppressed_branches(self):
        d = self.d
        fixed = self.add("Table", fixed=True)
        first = self.add("Fixture")
        second = self.add("Tool")
        third = self.add("Collet")
        stray = self.add("Other")
        root = d.commit(a.constrain(d, "Bond", first, fixed))
        tip = d.commit(a.constrain(d, "Bond", second, first))
        out = d.commit(a.constrain(d, "Bond", third, second))
        d.commit(a.constrain(d, "Bond", stray))
        net = review.Network(d.design[d.target], d.active)
        self.assertEqual(net.path(third), [third, second, first, fixed])
        self.assertEqual([m["id"] for m in net.related(second, "Drivers")], [root, tip])
        self.assertEqual([m["id"] for m in net.related(first, "Dependents")], [tip, out])
        self.assertEqual([m["id"] for m in net.related(second, "Connected")], [root, tip, out])
        d.commit(review.plan(d, {tip: dict(state="Suppressed")}))
        net = review.Network(d.design[d.target], d.active)
        self.assertEqual(net.path(third), [])
        self.assertEqual(len(net.related(second)), 2)
        self.assertEqual(len(net.related(second, "Connected")), 1)

    def test_motion_dependencies_suppression_and_release_guards(self):
        d = self.d
        cs, joints = coupled(d)
        network = review.Network(d.design[d.target], d.active)
        self.assertEqual({m["id"] for m in network.related(cs[-1], "Drivers")}, set(joints))
        self.assertEqual({m["id"] for m in network.related(cs[0], "Dependents")}, set(joints[1:]))
        d.commit(review.plan(d, {joints[0]: dict(driver="90 deg")}))
        self.assertAlmostEqual(d.active.poses[cs[2]].o[2], -5 * pi)
        d.commit(arrangement(d, "Original"))
        delete = {joints[0]: dict(state="Delete")}
        self.reject(lambda: review.plan(d, delete), "Original")
        self.reject(lambda: review.plan(d, delete, update_arrangements=True), "Joint 4")
        before = d.state()
        d.commit(review.plan(d, delete, update_arrangements=True, disconnect=True))
        self.assertEqual(set(index(d.design[d.target]["mates"])), set(joints[1:]))
        self.assertEqual([d.active.freedom[c] for c in cs], [6, 1, 1, 1])
        undo_redo(d, before)
        roundtrip(d)
