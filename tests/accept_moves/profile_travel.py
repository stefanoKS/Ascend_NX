"""Optional local timing with real solves. No machine-specific timing assertion."""

from math import pi
from statistics import median
from time import perf_counter

from assembly import actions
from assembly.kinematics import travel
from core.frames import ABS, Frame
from tests.accept_assembly.trial import Trial
from . import test_travel


class Timing(Trial):
    moving_box = test_travel.Travel.moving_box
    traverse = test_travel.Travel.traverse

    def profile(self, cid, path, **settings):
        times = []
        before = self.d.state(), self.d.depth
        for _ in range(5):
            start = perf_counter()
            result = self.traverse(cid, path, stop=True, **settings)
            times.append(perf_counter() - start)
            self.assertTrue(result.stopped)
            self.assertEqual((self.d.state(), self.d.depth), before)
        print(
            f"{self._testMethodName} | {result.poses} poses | {result.tests} exact checks | {1000 * median(times):.1f} ms median"
        )

    def test_slide(self):
        d = self.d
        slide = self.moving_box("Slide", (0, 0, 0))
        self.moving_box("Barrier", (13, 0, 0))
        d.commit(actions.constrain(d, "Touch", slide, "", "ABS.XY", "ABS.XY", name="Rail"))
        self.profile(
            slide, [travel.between(ABS, Frame((30, 0, 3)))], minimum="0.1 in", step=12, follow=True
        )

    def test_turn(self):
        d = self.d
        shaft = self.add("Hub")
        arm = self.moving_box("Arm", (12, -1, 0))
        self.moving_box("Barrier", (-1, 12, 0))
        d.commit(actions.constrain(d, "Bond", arm, shaft, "ABS", "ABS"))
        self.profile(
            shaft,
            travel.dynamic(ABS, (0, 0, 0), (0, 0, 2 * pi), ABS, None, [], d.result.quantities),
        )
