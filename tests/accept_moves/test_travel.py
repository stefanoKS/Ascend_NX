"""Solved samples along translations and signed rotations, including thin blockers."""

from math import pi, dist

from assembly import actions, review
from assembly.kinematics import travel
from core.frames import Frame, ABS
from core import organize
from tests.accept_assembly.trial import Trial
from verification.actions import roundtrip, undo_redo


class Travel(Trial):
    def moving_box(self, name, xyz, size=2):
        d = self.d
        active = d.work
        key = self.add(name, xyz)
        d.make_work_part("/".join(filter(None, (active, key))))
        d.create("block", "Body", length=size, width=2, height=2)
        d.make_work_part(active)
        return key

    def traverse(self, cid, segments, *, minimum=0, step=4, stop=False, follow=False):
        d = self.d

        def solve(f):
            return review.move(d, cid, f, follow=follow)[0]

        end = solve(segments[-1].at(1.0))
        return travel.check(d, end, segments, solve, minimum=minimum, step=step, stop=stop)

    def test_constraint_with_clear_ends_and_inch_gap(self):
        d = self.d
        moving = self.moving_box("Slide", (0, 0, 0))
        stop = self.moving_box("Stop", (13, 0, 0))
        d.commit(actions.constrain(d, "Touch", moving, "", "ABS.XY", "ABS.XY", name="Rail"))
        start = d.state(), d.depth
        path = [travel.between(ABS, Frame((30, 0, 3)))]
        info = self.traverse(moving, path, follow=True, step=12)
        self.assertTrue(info.row["blocked"])
        self.assertEqual(info.row["kind"], "Penetration")
        self.assertEqual(set((info.row["a"], info.row["b"])), {stop, moving})
        self.assertEqual(info.change.model.world[moving].o, (30, 0, 0))
        self.assertFalse(review.check_position(d, info.change)[0]["blocked"])
        safe = self.traverse(moving, path, minimum="0.1 in", follow=True, stop=True, step=12)
        self.assertLess(safe.poses, 8)
        self.assertTrue(safe.stopped)
        self.assertLess(dist(safe.change.model.world[moving].o, (8.46, 0, 0)), 0.001)
        self.assertGreaterEqual(safe.safe_gap, 2.54 - 1e-7)
        self.assertEqual((d.state(), d.depth), start)
        d.commit(safe.change)
        undo_redo(d, start[0])
        roundtrip(d)

    def test_full_turn_and_follower(self):
        d = self.d
        shaft = self.add("Shaft")
        arm = self.moving_box("Arm", (12, -1, 0))
        stop = self.moving_box("Obstacle", (-1, 12, 0))
        d.commit(actions.constrain(d, "Bond", arm, shaft, "ABS", "ABS", name="Hub"))
        path = travel.dynamic(ABS, (0, 0, 0), (0, 0, 2 * pi), ABS, None, [], d.result.quantities)
        result = self.traverse(shaft, path, stop=True)
        self.assertTrue(result.stopped)
        self.assertLess(result.fraction, 0.25)
        self.assertGreater(result.fraction, 0.17)
        self.assertEqual({result.row["a"], result.row["b"]}, {arm, stop})
        self.assertFalse(review.check_position(d, result.change)[0]["blocked"])

    def test_thin_barrier_and_initial_overlap(self):
        d = self.d
        key = self.moving_box("Foil", (0, 0, 0), 0.02)
        hidden = self.moving_box("Screen", (50.11, 0, 0), 0.04)
        d.commit(organize.modify(d, hidden, hidden=True))
        segment = travel.between(ABS, Frame((150, 0, 0)))
        result = self.traverse(key, [segment], step=80, stop=True)
        self.assertTrue(result.stopped)
        self.assertGreater(result.change.model.world[key].o[0], 50.089)
        self.assertLessEqual(result.change.model.world[key].o[0], 50.09)
        d.commit(actions.move(d, hidden, ABS))
        refused = self.traverse(key, [segment], stop=True)
        self.assertTrue(refused.stopped)
        self.assertIsNone(refused.change)
        self.assertEqual(refused.fraction, 0)

    def test_budget_and_no_change(self):
        d = self.d
        key = self.moving_box("Traveller", (0, 0, 0))
        self.moving_box("Runner", (0, 2, 0))
        before = d.state()
        segment = travel.between(ABS, Frame((18, 0, 0)))
        for args in [dict(step=0), dict(minimum="-1 mm"), dict(step="2 deg")]:
            self.reject(lambda: self.traverse(key, [segment], **args))
        info = self.traverse(key, [segment], stop=True)
        self.assertFalse(info.stopped)
        self.assertEqual(info.row["kind"], "Contact")
        self.assertEqual(info.change.model.world[key].o, (18, 0, 0))
        self.assertLess(info.poses, 10)
        self.reject(lambda: self.traverse(key, [segment], step="0.01 mm"), "limit|exceeded")
        self.assertEqual(d.state(), before)

    def test_nested_shared_work_part_checks_other_use(self):
        d = self.d
        host = self.add("First")
        d.make_work_part(host)
        tool = self.moving_box("Slide", (0, 0, 0))
        d.make_work_part("")
        second = self.add("Second", (50, 10, 0), d.model.owners[host])
        blocker = self.moving_box("Block", (63, 10, 0))
        d.make_work_part(host)
        before = d.state()
        result = self.traverse(tool, [travel.between(ABS, Frame((30, 0, 0)))], stop=True)
        self.assertEqual({result.row["a"], result.row["b"]}, {second + "/" + tool, blocker})
        d.commit(result.change)
        for k, target in [(host, (11, 0, 0)), (second, (61, 10, 0))]:
            self.assertLess(dist(d.model.world[k + "/" + tool].o, target), 0.001)
        undo_redo(d, before)
        roundtrip(d)

    def test_changed_link_shape_and_stale_endpoint(self):
        from assembly import links

        d = self.d
        stock = self.moving_box("Source", (0, 0, 0))
        fid = next(iter(d.model.at(stock).outputs))
        derived = self.add("In context", (20, 0, 0))
        d.make_work_part(derived)
        d.commit(links.link(d, "Trace", stock, fid))
        d.make_work_part("")
        segment = travel.between(ABS, Frame((10, 0, 0)))
        self.reject(lambda: self.traverse(stock, [segment]), "unchanged rigid")
        endpoint = actions.move(d, stock, Frame((10, 0, 0)))
        self.add("New")
        self.reject(
            lambda: travel.check(d, endpoint, [segment], lambda f: actions.move(d, stock, f)),
            "Stale",
        )
