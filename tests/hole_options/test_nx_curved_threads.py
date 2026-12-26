"""Thread spans measured along a radial cut, from the picked point on the OD."""

from math import dist, pi, sqrt

import Part
from FreeCAD import Vector

from core.geometry_datums import face_token
from tests.accept_modeling.checks import Trial
from tests.command_windows.test_host import WindowCase
from verification.actions import undo_redo
from .test_nx_profiles import reopen

# Default pilot R4 and thread height 0.55 on a stock radius of 20 mm.
INSET = 20 - sqrt(20**2 - 4.55**2) + 0.0001


def spans(model, uid):
    """Measure endpoints of each symbolic helix, in travel from the stock OD."""
    axis = model.anchors[uid + ".Axis"]
    ends = []
    for edge in model.decorations[uid].Edges:
        ends.extend(-axis.local_point(tuple(p.Point))[2] for p in edge.Vertexes)
    return sorted(ends)


class CurvedThreads(Trial):
    def setUp(self):
        super().setUp()
        self.shaft = self.d.create("cylinder", "Shaft", diameter=40, height=30)
        self.args = dict(
            target=self.shaft, hole_face=face_token(self.d.active.shapes[self.shaft], "Face1"),
            hole_direction="Normal to face", project_point=False, u=50, v=50,
            through=False, depth=10, representation="Symbolic",
        )

    def tap(self, **options):
        return self.d.create("threaded_hole", "Radial", **(self.args | options))

    def check_span(self, uid, *expected):
        actual = spans(self.d.active, uid)
        self.assertEqual(len(actual), len(expected))
        for measured, wanted in zip(actual, expected):
            self.assertAlmostEqual(measured, wanted, 5)

    def test_symbolic_entry_full_and_paired_ends(self):
        uid = self.tap()
        self.check_span(uid, INSET, INSET + 6)
        axis = self.d.active.anchors[uid + ".Axis"]
        self.assertLess(dist(axis.o, (-20, 0, 15)), 1e-6)
        path = self.d.active.decorations[uid]
        self.assertAlmostEqual(path.Length, 4 * sqrt((8 * pi)**2 + 1.5**2), 4)
        self.d.revise(uid, start=1, thread_span="Full wall")
        self.check_span(uid, INSET + 1, 10)
        self.d.revise(uid, through=True)
        self.check_span(uid, INSET + 1, 40 - INSET)
        self.d.revise(uid, thread_span="Length", length=5, both_ends=True)
        self.check_span(uid, INSET + 1, INSET + 6, 34 - INSET, 39 - INSET)
        self.reject(self.d.revise, uid, length=18.5)
        self.reject(self.d.revise, uid, thread_span="Full wall")

    def test_metric_linked_shoulder_tracks_curved_support(self):
        uid = self.tap(fastener="M6", start=1, thread_span="Turns", turns=4,
                       pitch_multiplier=2, depth_from_thread=True)
        for radius in (20, 25):
            if radius != 20:
                self.d.revise(self.shaft, diameter=radius * 2)
            inset = radius - sqrt(radius**2 - 3**2) + 0.0001
            self.check_span(uid, inset + 1, inset + 5)
            floor = -radius + inset + 7
            body = self.d.active.shapes[uid]
            self.assertFalse(body.isInside(Vector(floor - 0.01, 0, 15), 1e-7, False))
            self.assertTrue(body.isInside(Vector(floor + 0.01, 0, 15), 1e-7, False))

    def test_reject_incomplete_wall_and_unsupported_forms(self):
        for invalid in (dict(length=9.5), dict(length=6, start=3.5),
                        dict(thread_span="Full wall", depth=0.5),
                        dict(start_chamfer=0.5), dict(style="Counterbore"),
                        dict(relief=True), dict(through=True, end_chamfer=0.5),
                        dict(diameter=39), dict(v=10)):
            with self.subTest(invalid):
                self.reject(self.tap, **invalid)
        # Center z=4.3 clears the pilot but not the thread's root radius.
        why = self.reject(self.tap, v=100 * 4.3 / 30)
        self.assertIn("wall", why)
        self.reject(self.tap, representation="Modeled", length=9.5)
        self.reject(self.tap, representation="Modeled", v=100 * 4.3 / 30)
        axis = self.d.add("axis", "Skew", mode="direction", first="ABS.O", direction=(3, 1, 0))
        rim = self.d.add("point", "Rim", xyz=(-20, 0, 15))
        why = self.reject(self.tap, hole_face="", hole_direction="Along vector", direction=axis,
                          position=rim)
        self.assertIn("normal direction", why)

    def test_spherical_entry_follows_normal(self):
        ball = self.d.create("sphere", "Ball", diameter=40)
        uid = self.tap(target=ball, hole_face=face_token(self.d.active.shapes[ball], "Face1"),
                       thread_span="Full wall")
        self.assertLess(dist(self.d.active.anchors[uid + ".Axis"].o, (-20, 0, 0)), 1e-6)
        self.check_span(uid, INSET, 10)

    def test_multiple_walls_remain_blocked(self):
        tube = self.d.create("hole", "Axial bore", target=self.shaft, diameter=12, x=0, y=0)
        rim = self.d.add("point", "Outer wall", xyz=(-20, 0, 15))
        why = self.reject(self.tap, target=tube, hole_face="", position=rim, through=True)
        self.assertIn("continuous wall", why)
        why = self.reject(self.tap, target=tube, hole_face="", position=rim, depth=10)
        self.assertIn("one angled or curved wall", why)

    def test_long_full_wall_metric_groove(self):
        uid = self.tap(representation="Modeled", thread_span="Full wall", fastener="M6")
        shape = self.d.active.shapes[uid]
        self.assertTrue(shape.isValid())
        self.assertEqual(len(shape.Solids), 1)
        # The unthreaded arc at the mouth and the blind floor must be intact.
        for depth, count in ((0.21, 0), (0.34, 2), (5.31, 2), (9.91, 2), (10.01, 0)):
            ring = Part.makeCircle(2.75, Vector(-20 + depth, 0, 15), Vector(1, 0, 0))
            self.assertEqual(len(shape.section(ring).Vertexes), count, depth)

    def test_modeled_interval_and_floor_reopen(self):
        d = self.d
        before = d.state()
        uid = self.tap(representation="Modeled")

        def gauge(model, end):
            shape = model.shapes[uid]
            self.assertTrue(shape.isValid())
            self.assertNotIn(uid, model.decorations)
            self.assertLess(dist(model.anchors[uid + ".Axis"].o, (-20, 0, 15)), 1e-6)
            # At R4.2 the entire gauge ring is already within stock at the
            # first station, while the major diameter still lacks support.
            for depth, count in ((INSET - 0.04, 0), (INSET + 0.08, 2),
                                 (end - 0.08, 2), (end + 0.08, 0)):
                ring = Part.makeCircle(4.2, Vector(-20 + depth, 0, 15), Vector(1, 0, 0))
                self.assertEqual(len(shape.section(ring).Vertexes), count, depth)
            self.assertTrue(shape.isInside(Vector(-9.99, 0, 15), 1e-7, False))
            self.assertFalse(shape.isInside(Vector(-10.01, 0, 15), 1e-7, False))

        gauge(d.active, INSET + 6)
        undo_redo(d, before)
        reopen(self, d, lambda model: gauge(model, INSET + 6))
        d.revise(uid, thread_span="Full wall")
        gauge(d.active, 10)


class CurvedPanel(WindowCase):
    def test_preselected_shaft_edit_invalid_cancel(self):
        shaft = self.d.create("cylinder", "Round", diameter=40, height=30)
        self.w.sync()
        self.w.select(shaft + ":Face1")
        p = self.open("threaded_hole")
        self.assertTrue(p.change, p.feedback.text())
        p.set_value("representation", "Symbolic")
        p.set_value("through", False)
        p.set_value("depth", 10)
        self.pump()
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.value("placement"), "Face point")
        start, end = p.dimensions.segments["length"][:2]
        self.assertAlmostEqual(dist(start, p.hole_axis.o), INSET, 5)
        self.assertAlmostEqual(dist(end, start), 6, 5)
        uid = p.change.uid
        self.click(p.ok)
        committed = self.d.state()
        self.w.select(uid)
        e = self.open("edit")
        e.set_value("length", "9.5 mm")
        self.pump()
        self.assertFalse(e.ok.isEnabled())
        self.assertFalse(e.apply.isEnabled())
        self.assertIn("complete wall", e.feedback.text())
        e.set_value("length", "8 mm")
        self.assertTrue(e.change, e.feedback.text())
        self.assertAlmostEqual(spans(e.change.model.parts[self.d.target], uid)[1], INSET + 8, 5)
        self.click(e.cancel)
        self.assertEqual(self.d.state(), committed)
        self.assertAlmostEqual(spans(self.d.active, uid)[1], INSET + 6, 5)
