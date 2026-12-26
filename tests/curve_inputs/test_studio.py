"""Associativity, endpoint jets, rational weights and periodic native Studio Spline."""

from math import dist, pi, sqrt

from core.cad_values import point
from modeling.curves import endpoint
from tests.accept_curves.actions import NativeCase, distance
from verification.actions import roundtrip, undo_redo


class Studio(NativeCase):
    data = [[0, 0, 0], [5, 3, 2], [15, 6, 0], [16, 11, 4], [9, 15, 2]]

    def reject(self, uid, **updates):
        before = self.d.depth, self.d.state()
        with self.assertRaises(ValueError):
            self.d.revise(uid, **updates)
        self.assertEqual(before, (self.d.depth, self.d.state()))

    def test_weighted_quarter_circle(self):
        u = self.new(
            "studio_spline",
            method="By poles",
            degree=2,
            single_segment=True,
            points=[[10, 0, 0], [10, 10, 0], [0, 10, 0]],
            weights=[1, 1 / sqrt(2), 1],
        )
        edge = self.shape(u)
        self.assertAlmostEqual(edge.Length, 5 * pi, places=5)
        self.assertLess(dist(edge.valueAt(0.5), (sqrt(50), sqrt(50), 0)), 1e-7)
        self.assertEqual(edge.Curve.NbKnots, 2)
        for changes in (
            dict(weights=[1, 0, 1]),
            dict(weights=[1, 1]),
            dict(degree=4),
            dict(closed=True),
            dict(axis="ABS.X"),
            dict(weights=[1, "3 mm", 1]),
        ):
            self.reject(u, **changes)
        self.change(u, weights=[1, 1, 1])
        self.assertLess(dist(self.shape(u).valueAt(0.5), (7.5, 7.5, 0)), 1e-7)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_parameterization_and_degree(self):
        uid = self.new("studio_spline", points=self.data, degree=3, spacing_rule="Uniform")
        for i, p in enumerate(self.data):
            self.assertLess(dist(self.shape(uid).valueAt(i / 4), p), 1e-7)
        self.assertEqual(self.shape(uid).Curve.Degree, 3)
        self.change(uid, degree=2, spacing_rule="Centripetal")
        steps = [sqrt(dist(a, b)) for a, b in zip(self.data, self.data[1:])]
        t = steps[0] / sum(steps)
        self.assertLess(dist(self.shape(uid).valueAt(t), self.data[1]), 1e-7)
        self.assertEqual(self.shape(uid).Curve.Degree, 2)
        self.change(uid, single_segment=True, degree=0)
        self.assertEqual((self.shape(uid).Curve.Degree, self.shape(uid).Curve.NbKnots), (4, 2))
        self.reject(uid, degree=3)
        self.reject(uid, degree=13)
        self.reject(uid, spacing_rule="Wrong")
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_periodic_even_odd_and_weighted(self):
        for k in (2, 3, 4):
            u = self.new("studio_spline", points=self.data, closed=True, degree=k)
            e = self.shape(u)
            self.assertTrue(e.Curve.isPeriodic())
            self.assertTrue(e.isClosed())
            self.assertAlmostEqual(endpoint(e)[1].dot(endpoint(e, True)[1]), 1)
            for p in self.data:
                self.assertLess(distance(e, p), 1e-6)
            self.reject(u, axis2="ABS.X")
        u = self.new(
            "studio_spline",
            method="By poles",
            points=self.data,
            closed=True,
            degree=3,
            weights=[1, 2, 3, 1, 1],
        )
        c = self.shape(u).Curve
        self.assertTrue(c.isPeriodic())
        self.assertEqual(c.NbPoles, 5)
        self.assertAlmostEqual(c.getWeight(3), 3)
        self.reject(u, points=self.data + self.data[:1])
        roundtrip(self.d)

    def test_legacy_fit_and_free_ends(self):
        base = self.new("studio_spline", points=self.data, axis="ABS.X", axis2="ABS.Z")
        edited = self.new(
            "studio_spline",
            points=self.data,
            method="Through points",
            degree=0,
            axis="ABS.X",
            axis2="ABS.Z",
            start_condition="Direction",
            end_condition="Direction",
        )
        self.assertAlmostEqual(self.shape(base).Length, self.shape(edited).Length)
        before = self.shape(edited).Length
        self.change(edited, influence=1.5, end_influence=1.3)
        s = self.shape(edited)
        self.assertGreater(abs(before - s.Length), 1e-4)
        self.assertLess(dist(endpoint(s)[1], (1, 0, 0)), 1e-7)
        self.assertLess(dist(endpoint(s, True)[1], (0, 0, 1)), 1e-7)
        self.reject(edited, influence=0)
        self.reject(edited, degree=1)
        f = self.new("fit_curve", points=self.data, tolerance=0.01)
        for pt in self.data:
            self.assertLess(distance(self.shape(f), pt), 0.01)
        roundtrip(self.d)

    def test_matching_curvature_and_linked_stations(self):
        a = self.new("curve_arc", radius=5, start=-90, end=0)
        b = self.new("curve_arc", radius=3, x=4, y=10, start=0, end=90)
        u = self.new(
            "studio_spline",
            points=[[0, 0, 0], [4, 3, 0], [8, 7, 0], [0, 0, 0]],
            start_condition="Curvature",
            source=a,
            end_condition="Curvature",
            second=b,
            degree=5,
        )
        e = self.shape(u)
        for p, t, c, r in zip(
            ((5, 0, 0), (7, 10, 0)), e.ParameterRange, ((0, 0, 0), (4, 10, 0)), (5, 3)
        ):
            self.assertLess(dist(e.valueAt(t), p), 1e-7)
            self.assertLess(dist(e.tangentAt(t), (0, 1, 0)), 1e-7)
            self.assertAlmostEqual(e.curvatureAt(t), 1 / r)
            self.assertLess(dist(e.centerOfCurvatureAt(t), c), 1e-7)
        self.reject(u, degree=2)
        self.reject(u, point_refs=["ABS.O"], point_rows=[1])
        self.reject(u, closed=True)
        pts = self.new("point_set", guide=u, distribution="Defining points")
        self.change(a, radius=6)
        self.assertLess(dist(point(self.shape(pts).Vertexes[0]), (6, 0, 0)), 1e-6)
        self.assertAlmostEqual(self.shape(u).curvatureAt(0), 1 / 6)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_datum_rows_override_local_coordinates(self):
        f = self.d.add("csys", "Fixture", offset=(10, 5, 2))
        pt = self.d.add("point", "Corner", xyz=(2, 10, 3))
        uid = self.new("studio_spline", points=self.data, frame=f, point_refs=[pt], point_rows=[2])
        pts = self.new("point_set", guide=uid, distribution="Defining points")
        self.assertLess(distance(self.shape(uid), (2, 10, 3)), 1e-6)
        self.assertLess(dist(point(self.shape(pts).Vertexes[0]), (10, 5, 2)), 1e-6)
        self.assertLess(dist(point(self.shape(pts).Vertexes[1]), (2, 10, 3)), 1e-6)
        self.change(uid, method="By poles", degree=3)
        self.change(pt, xyz=[5, 12, 4])
        self.assertLess(dist(self.shape(uid).Curve.getPole(2), (5, 12, 4)), 1e-7)
        self.assertLess(dist(point(self.shape(pts).Vertexes[1]), (5, 12, 4)), 1e-6)
        self.reject(uid, point_rows=[0])
        self.reject(uid, point_rows=[2, 3])
        self.reject(uid, point_rows=[1, 1], point_refs=[pt, pt])
        undo_redo(self.d, self.before)
        roundtrip(self.d)
