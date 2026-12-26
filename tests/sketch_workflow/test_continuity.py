"""Verify native G2 and G3 joins against independent arc-length derivatives."""

from copy import deepcopy
from math import sqrt

import Part

from modeling.surface.bridge import _jet
from sketching.continuity import endpoint
from tests.accept_sketch.checks import SketchCase, line, rule
from verification.actions import roundtrip, undo_redo


def spline(*points, kind="pole_spline"):
    return dict(type=kind, points=[list(p) for p in points])


class EndpointContinuity(SketchCase):
    def test_arc_to_bezier_g2_g3_native_undo_reopen_and_legacy_replay(self):
        d = self.d
        older = self.sketch(
            [line(0, 0, 5, 0), spline((5, 0), (8, 0), (14, 2))],
            relations=[rule("smooth", "1.end", "2.p1")],
        )
        prior_record = deepcopy(d.design[d.target]["features"][0])
        prior_length = d.active.shapes[older].Length
        support = dict(type="arc", x=10, y=10, radius=10, start=-180, end=-90)
        curve = spline((10, 0), (12, 0.2), (14, 0.6), (16, 1.4), (18, 4))
        rules = [rule("fix", "1"), rule("curvature", "1.end", "2.p1")]
        uid = self.sketch([support, curve], relations=rules)

        def check(doc, order):
            self.assertEqual(doc.design[doc.target]["features"][0], prior_record)
            self.assertAlmostEqual(doc.active.shapes[older].Length, prior_length)
            edge = next(e for e in doc.active.shapes[uid].Edges if isinstance(e.Curve, Part.BezierCurve))
            actual = _jet(edge, edge.FirstParameter, order)
            # The support circle has radius 10 and points to the right at its lowest point.
            expected = [(10, 0, 0), (1, 0, 0), (0, 0.1, 0), (-0.01, 0, 0)]
            for got, want in zip(actual, expected):
                for x, y in zip(got, want):
                    self.assertAlmostEqual(x, y, places=7)

        check(d, 2)
        before = d.state()
        d.revise(uid, relations=[rules[0], rule("curvature_rate", "1.end", "2.p1")])
        check(d, 3)
        undo_redo(d, before)
        roundtrip(d, lambda doc: check(doc, 3))

    def test_through_points_match_curvature_against_a_fixed_line(self):
        curve = spline((10, 0), (12, 0.3), (16, 1), (18, 3), (21, 8), kind="spline")
        uid = self.sketch(
            [line(0, 0, 10, 0), curve],
            relations=[rule("fix", "1"), rule("coincident", "1.end", "2.p1"),
                       rule("curvature", "2.p1", "1.end")],
        )
        edge = next(e for e in self.d.active.shapes[uid].Edges if isinstance(e.Curve, Part.BSplineCurve))
        pos, tangent, curvature = _jet(edge, edge.FirstParameter, 2)
        self.assertAlmostEqual(pos.x, 10)
        self.assertAlmostEqual(pos.y, 0)
        self.assertAlmostEqual(tangent.x, 1)
        self.assertAlmostEqual(curvature.Length, 0, places=7)
        self.assertFalse(self.d.active.sketches[uid]["redundant"])

    def test_conic_circle_and_reversed_open_spline_derivatives(self):
        conic = spline((1, 0), (1, 1), (0, 1), kind="sketch_conic")
        conic["weight"] = sqrt(0.5)
        for ref, sign in (("1.p1", 1), ("1.p3", -1)):
            _, curvature, rate = endpoint([conic], ref)
            self.assertAlmostEqual(curvature, sign)
            self.assertAlmostEqual(rate, 0)
        # Two cubic halves of y=x³. Both are parameterized toward the join.
        first = spline((-1, -1), (-2/3, 0), (-1/3, 0), (0, 0))
        second = spline((1, 1), (2/3, 0), (1/3, 0), (0, 0))
        for v in (first, second):
            _, curvature, rate = endpoint([v], "1.p4")
            self.assertAlmostEqual(curvature, 0)
            self.assertAlmostEqual(rate, 6)
        uid = self.sketch([first, second], relations=[rule("curvature_rate", "1.p4", "2.p4")])
        self.assertEqual(len(self.d.active.shapes[uid].Edges), 2)

    def test_refuse_incompatible_or_ambiguous_endpoints_without_history_changes(self):
        start = line(0, 0, 10, 0)
        arc = dict(type="arc", x=10, y=10, radius=10, start=-90, end=0)
        curve = spline((10, 0), (12, 1), (15, 3))
        self.invalid(lambda: self.sketch(
            [start, arc], relations=[rule("curvature", "1.end", "2.start")]
        ), "cannot match curvature")
        for refs in (("1.end", "2.p2"), ("2.p1", "2.p3"), ("1.end", "1.start")):
            self.invalid(lambda: self.sketch(
                [start, curve], relations=[rule("curvature_rate", *refs)]
            ))
        self.invalid(lambda: self.sketch(
            [start, dict(curve, type="spline", closed=True)],
            relations=[rule("curvature", "1.end", "2.p1")],
        ))
        self.invalid(lambda: self.sketch(
            [start, spline((10, 0), (10, 0), (12, 4))],
            relations=[rule("curvature", "1.end", "2.p1")],
        ), "distinct")
