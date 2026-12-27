"""U21 · New open Studio Splines keep their requested degree on short inputs."""

from math import atan2, dist, tau

from core.design import index
from modeling.curves import endpoint
from modeling.curve.snap_points import reference
from tests.accept_curves.actions import NativeCase
from verification.actions import roundtrip, undo_redo


# Synthetic millimetre inputs independently measured in NX 2406.
POINTS = [
    [0, 0, 5], [6.00486019824, -7.99635254348, 5], [0, -20, 5],
    [8, -24, 5], [9, -36, 5], [-5, -41, 5], [1, -51, 5],
    [3, -54, 5], [-8, -59, 5],
]


class StudioDegree(NativeCase):
    def reject(self, uid, **updates):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **updates)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def check_chords(self, edge, points):
        lengths = [dist(p, q) for p, q in zip(points, points[1:])]
        for i, point in enumerate(points):
            t = sum(lengths[:i]) / sum(lengths)
            self.assertLess(dist(edge.valueAt(t), point), 1e-7)

    def test_degree_five_through_two_to_nine_points(self):
        lengths = (
            10, 24.263046470214, 34.756712845964, 53.721502118722,
            79.474349845119, 86.864864745723, 90.063716989158, 101.496079831621,
        )
        inner = {7: [.5], 8: [.375, .625], 9: [.375, .5, .625]}
        for count, length in enumerate(lengths, 2):
            with self.subTest(count=count):
                points = POINTS[:count]
                uid = self.new("studio_spline", points=points, degree=5, balanced_knots=True)
                edge = self.shape(uid)
                self.assertEqual(edge.Curve.Degree, 5)
                self.assertEqual(edge.Curve.NbPoles, max(6, count))
                self.assertEqual(edge.Curve.getKnots()[1:-1], inner.get(count, []))
                self.assertAlmostEqual(edge.Length, length, places=7)
                self.check_chords(edge, points)
        roundtrip(self.d)

    def test_regular_chords_preserve_quarter_boundary_ties_and_legacy_lengths(self):
        # Equal chords can land on a quarter boundary. Check the penultimate
        # interior knot for two spacings as well as the complete curve length.
        cases = [
            (13, 1, .6875, 57.796950771242, 56.511523453916),
            (16, 1, .75, 70.241769471055, 67.649985355148),
            (13, 2, .65625, 88.261503954552, 89.179850708845),
            (16, 2, .71875, 106.073373135307, 104.791816451963),
        ]
        for count, amplitude, knot, measured, historical in cases:
            with self.subTest(count=count, amplitude=amplitude):
                points = [[3*i, (-1)**i * amplitude, 0] for i in range(count)]
                legacy = self.new("studio_spline", points=points, degree=5)
                uid = self.new("studio_spline", points=points, degree=5, balanced_knots=True)
                self.assertAlmostEqual(self.shape(legacy).Length, historical)
                edge = self.shape(uid)
                self.assertEqual(edge.Curve.getKnots()[-3], knot)
                self.assertAlmostEqual(edge.Length, measured)
                self.check_chords(edge, points)
        roundtrip(self.d)

    def test_balanced_long_curve_deforms_and_replays_its_own_parameters(self):
        points = POINTS + [[-4, -66, 5], [4, -70, 5], [7, -71, 5]]
        mark = self.d.add("point", "Station", xyz=points[4])
        uid = self.new(
            "studio_spline", points=points[:10], degree=5, balanced_knots=True,
            point_refs=[mark], point_rows=[5],
        )
        # Direct reference measurements for three lengths of one input sequence.
        cases = [
            (114.517488415756, [.375, .5, .59375, .75]),
            (132.735402841799, [.25, .4375, .5625, .625, .75]),
            (125.975269751151, [.25, .4375, .53125, .625, .71875, .8125]),
        ]
        for count, (length, knots) in enumerate(cases, 10):
            if count > 10:
                self.change(uid, points=points[:count])
            edge = self.shape(uid)
            self.assertEqual((edge.Curve.Degree, edge.Curve.NbPoles), (5, count))
            self.assertEqual(edge.Curve.getKnots()[1:-1], knots)
            self.assertAlmostEqual(edge.Length, length, places=7)
            self.check_chords(edge, points[:count])

        moved = points.copy()
        moved[4] = [15, -33, 8]
        self.change(mark, xyz=moved[4])
        self.assertNotEqual(self.shape(uid).Curve.getKnots()[1:-1], cases[-1][1])
        self.check_chords(self.shape(uid), moved)
        undo_redo(self.d, self.before)
        roundtrip(self.d, lambda doc: self.check_chords(doc.active.shapes[uid], moved))

        for spacing, power in (("Uniform", 0), ("Centripetal", .5)):
            self.change(uid, spacing_rule=spacing)
            spans = [dist(a, b) ** power for a, b in zip(moved, moved[1:])]
            for i, point in enumerate(moved):
                station = sum(spans[:i]) / sum(spans)
                self.assertLess(dist(self.shape(uid).valueAt(station), point), 1e-7)

    def test_uneven_balanced_fit_retries_only_with_guarded_ordinary_averages(self):
        # The coarse last knot would be outside the two stations defining it.
        points = [[i, 0, 0] for i in range(9)] + [[100, 0, 0]]
        uid = self.new("studio_spline", points=points, degree=2, balanced_knots=True)
        for i, knot in enumerate(self.shape(uid).Curve.getKnots()[1:-1], 1):
            self.assertAlmostEqual(knot, (i + .5) / 100)
        self.check_chords(self.shape(uid), points)

        # For this fit the dyadic basis oscillates beyond the guard, while the
        # ordinary averages pass. A larger excursion fails both fits atomically.
        zigzag = [[i, i % 2, 0] for i in range(7)]
        points = zigzag + [[11, 0, 0]]
        self.change(uid, points=points, degree=5)
        edge = self.shape(uid)
        self.check_chords(edge, points)
        total = sum(map(dist, points, points[1:]))
        self.assertLess(edge.Length, 10 * total)
        for i, knot in enumerate(edge.Curve.getKnots()[1:-1], 3):
            self.assertAlmostEqual(knot, i * dist(points[0], points[1]) / total)
        self.reject(uid, points=zigzag + [[100, 0, 0]])
        roundtrip(self.d)

    def test_snapped_sheet_rebuild_undo_and_reopen(self):
        circle = self.new("curve_circle", x=0, y=0, z=5, radius=10)
        line = self.line((-10, -20, 5), (10, -20, 5))
        x, y, z = POINTS[1]
        fraction = (atan2(y, x) % tau) / tau
        snaps = [
            dict(reference(circle, self.shape(circle), "Edge1", "center"), row=1),
            dict(reference(circle, self.shape(circle), "Edge1", "curve", fraction), row=2),
            dict(reference(line, self.shape(line), "Edge1", "mid"), row=3),
        ]
        uid = self.new(
            "studio_spline", points=POINTS[:3], curve_snaps=snaps, degree="2 + 3", balanced_knots=True
        )
        sheet = self.new("extrude", section=uid, output="Inferred", end=5)
        self.assertAlmostEqual(self.shape(uid).Length, 24.263046470214)
        self.assertAlmostEqual(self.shape(sheet).Area, 121.315232351065)
        self.change(circle, radius=11)
        undo_redo(self.d, self.before)
        x, y = x * 1.1, y * 1.1
        self.reject(line, x=x-10, y=y, x2=x+10, y2=y)

        def measure(doc):
            edge, wall = (doc.active.shapes[key] for key in (uid, sheet))
            args = index(doc.design[doc.target]["features"])[uid]["args"]
            self.assertEqual(args["degree"], "2 + 3")
            self.assertIs(args["balanced_knots"], True)
            self.assertEqual((edge.Curve.Degree, edge.Curve.NbPoles), (5, 6))
            self.check_chords(edge, [POINTS[0], [x, y, z], POINTS[2]])
            self.assertEqual((len(wall.Faces), len(wall.Solids)), (1, 0))
            self.assertAlmostEqual(wall.Area, 5 * edge.Length)
            self.assertGreater(wall.Area, 124)

        measure(self.d)
        roundtrip(self.d, measure)

    def test_legacy_auto_explicit_single_segment_periodic_and_by_poles(self):
        for degree, count, expected in ((0, 5, 48.496002098817), (5, 7, 86.674993518696)):
            uid = self.new("studio_spline", points=POINTS[:count], degree=degree)
            self.assertAlmostEqual(self.shape(uid).Length, expected)
        self.reject(uid, degree=5, single_segment=True)
        self.reject(uid, degree=5, points=POINTS[:4], closed=True)
        for count in range(2, 6):
            self.reject(uid, method="By poles", degree=5, points=POINTS[:count])
        for count, length in ((6, 46.472378098580), (7, 53.886077328238)):
            self.change(uid, method="By poles", degree=5, points=POINTS[:count])
            self.assertEqual(self.shape(uid).Curve.NbPoles, count)
            self.assertAlmostEqual(self.shape(uid).Length, length)
        roundtrip(self.d)

    def test_elevation_preserves_endpoint_conditions_and_parameterization(self):
        arc = self.new("curve_arc", radius=5, start=-90, end=0)
        for degree, kind in enumerate(("Position", "Tangent", "Curvature", "Curvature derivative"), 1):
            with self.subTest(kind=kind):
                uid = self.new(
                    "studio_spline", points=[[0, 0, 0], [9, 6, 0]], degree=degree,
                    start_condition=kind, source=arc, balanced_knots=True,
                )
                samples = [self.shape(uid).valueAt(i / 10) for i in range(11)]
                self.change(uid, degree=5)
                self.assertEqual(self.shape(uid).Curve.Degree, 5)
                anchor, tangent = endpoint(self.shape(uid))
                self.assertLess(dist(anchor, (5, 0, 0)), 1e-7)
                if degree > 1:
                    self.assertLess(dist(tangent, (0, 1, 0)), 1e-7)
                for i, sample in enumerate(samples):
                    self.assertLess(dist(self.shape(uid).valueAt(i / 10), sample), 1e-7)
        self.reject(uid, degree=3)
        roundtrip(self.d)

    def test_uneven_spacing_stays_local_or_requires_correction(self):
        points = POINTS + [[-4, -66, 5], [4, -70, 5], [7, -71, 5]]
        uid = self.new("studio_spline", points=points, degree=5, balanced_knots=True)
        self.check_chords(self.shape(uid), points)
        self.assertLess(self.shape(uid).Length, 2 * sum(map(dist, points, points[1:])))
        zigzag = [[i, i % 2, 0] for i in range(7)]
        for end in (100, 1000):
            self.reject(uid, points=zigzag + [[end, 0, 0]])
        points = zigzag + [[1000, 0, 0]]
        self.change(uid, points=points, spacing_rule="Uniform")
        for i, point in enumerate(points):
            self.assertLess(dist(self.shape(uid).valueAt(i / 7), point), 1e-7)
        roundtrip(self.d)
