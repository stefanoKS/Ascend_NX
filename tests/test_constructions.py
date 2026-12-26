"""Analytic checks for the additional M0 datum methods, including oblique supports."""

import unittest
from math import inf, nan, pi, sqrt

from core.constructions import (
    bisect_planes,
    closest_point,
    intersect_line_plane,
    intersect_lines,
    intersect_planes,
    orient,
    plane_axes,
    plane_axis_point,
    plane_normal,
    project_point,
    rotate_frame,
)
from core.frames import ABS, ZERO, Frame, X, Y, Z, along


class DatumConstructions(unittest.TestCase):
    def setUp(self):
        # Planes x + 2y + 2z = 8 and 2x - y + 2z = 78.
        self.a = along((2, -1, 4), (1, 2, 2))
        self.b = along((17, -16, 14), (2, -1, 2))
        # Two lines that cross on both planes at (16, -18, 14).
        self.u = along((20, -10, 22), (1, 2, 2))
        self.v = along((12, -16, 10), (2, -1, 2))
        self.crossing = (16, -18, 14)
        self.direction = (6 / sqrt(65), 2 / sqrt(65), -5 / sqrt(65))

    def assertXYZ(self, actual, expected):
        for got, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(got, want, delta=1e-10)

    def test_intersection_line_anchor_and_direction(self):
        line = intersect_planes(self.a, self.b)
        self.assertXYZ(line.o, self.crossing)
        self.assertXYZ(line.z, self.direction)
        reversed_line = intersect_planes(self.a, self.b.reversed())
        self.assertXYZ(reversed_line.o, self.crossing)
        self.assertXYZ(reversed_line.z, tuple(-x for x in self.direction))

    def test_point_intersections_extend_both_directions(self):
        self.assertXYZ(intersect_line_plane(self.u, self.b), self.crossing)
        self.assertXYZ(intersect_line_plane(self.v, self.a), self.crossing)
        self.assertXYZ(intersect_lines(self.u, self.v), self.crossing)
        self.assertXYZ(intersect_lines(self.v, self.u), self.crossing)

    def test_intersections_reject_ambiguous_or_near_parallel_references(self):
        with self.assertRaisesRegex(ValueError, "parallel"):
            intersect_line_plane(along((0, 0, 1), (1e12, 0, 10)), ABS)
        with self.assertRaisesRegex(ValueError, "parallel"):
            intersect_line_plane(along(ZERO, X), ABS)
        for method in (intersect_planes, intersect_lines):
            for second in (ABS.reversed(), along(X, (1, 0, 1e12))):
                with self.subTest(method=method.__name__, second=second):
                    with self.assertRaisesRegex(ValueError, "unique intersection"):
                        method(ABS, second)

    def test_skew_lines_cannot_define_a_point_or_plane(self):
        skew = along((12, -16, 11), (2, -1, 2))
        for method in (intersect_lines, plane_axes):
            with self.assertRaisesRegex(ValueError, "skew"):
                method(self.u, skew)

    def test_shallow_oblique_crossing_is_not_skew(self):
        # Both pass through the origin. Their angle is about 2.58e-7 radians.
        a = along((10, 20, 30), (1, 2, 3))
        b = along((-12.000012, -24, -36), (1.000001, 2, 3))
        for other in (b, b.reversed()):
            for value in intersect_lines(a, other):
                self.assertAlmostEqual(value, 0, delta=1e-6)

    def test_point_projections(self):
        # Relative to a.o, the point is -3(1,2,2) + (2,-1,0).
        point = (1, -8, -2)
        self.assertXYZ(project_point(point, self.a), (4, -2, 4))
        self.assertXYZ(closest_point(point, self.a), (-1, -7, -2))
        self.assertXYZ(project_point(point, self.a.reversed()), (4, -2, 4))
        self.assertXYZ(closest_point(point, self.a.reversed()), (-1, -7, -2))

    def test_crossing_bisectors_are_perpendicular_and_share_the_intersection(self):
        first = bisect_planes(self.a, self.b)
        other = bisect_planes(self.a, self.b, alternate=True)
        self.assertXYZ(first.z, (3 / sqrt(26), 1 / sqrt(26), 4 / sqrt(26)))
        self.assertXYZ(other.z, (-1 / sqrt(10), 3 / sqrt(10), 0))
        for plane in (first, other):
            self.assertXYZ(plane.o, self.crossing)
            self.assertXYZ(plane.x, self.direction)

    def test_parallel_bisector_ignores_tangential_shift(self):
        parallel = along((7, 4, 10), (1, 2, 2))
        for other in (parallel, parallel.reversed()):
            for alternate in (False, True):
                plane = bisect_planes(self.a, other, alternate)
                self.assertXYZ(plane.o, (3.5, 2, 7))
                self.assertXYZ(plane.z, self.a.z)
                self.assertXYZ(plane.x, self.a.x)
        with self.assertRaisesRegex(ValueError, "Coincident"):
            bisect_planes(self.a, along((4, -2, 4), (-1, -2, -2)))

    def test_plane_from_crossing_axes(self):
        plane = plane_axes(self.u, self.v)
        self.assertXYZ(plane.o, self.crossing)
        self.assertXYZ(plane.x, self.u.z)
        self.assertXYZ(plane.z, self.direction)

    def test_plane_from_axis_and_point_or_parallel_axis(self):
        point = (1, -8, -2)
        parallel = along(point, (1, 2, 2))
        for plane in (
            plane_axis_point(self.a, point),
            plane_axes(self.a, parallel),
            plane_axes(self.a, parallel.reversed()),
        ):
            self.assertXYZ(plane.o, self.a.o)
            self.assertXYZ(plane.x, self.a.z)
            self.assertXYZ(plane.y, (2 / sqrt(5), -1 / sqrt(5), 0))
        with self.assertRaisesRegex(ValueError, "distinct"):
            plane_axes(self.a, along((-1, -7, -2), (1, 2, 2)))

    def test_off_axis_and_parallel_offsets_respect_part_scale(self):
        for x, small in ((0, 1e-10), (1e9, 1e-4)):
            base = Frame((x, 0, 0))
            with self.assertRaisesRegex(ValueError, "distinct"):
                plane_axis_point(base, (x, small, 50))
            with self.assertRaisesRegex(ValueError, "Coincident"):
                bisect_planes(base, Frame((x, 0, small)))
            self.assertXYZ(plane_axis_point(base, (x, small * 20, 50)).y, Y)

    def test_plane_normal_and_projected_x_hint(self):
        self.assertXYZ(plane_normal(self.a.o, (1, 2, 2)).z, self.a.z)
        plane = plane_normal(self.a.o, (1, 2, 2), (3, 1, 2))
        self.assertXYZ(plane.o, self.a.o)
        self.assertXYZ(plane.z, self.a.z)
        self.assertXYZ(plane.x, (2 / sqrt(5), -1 / sqrt(5), 0))
        with self.assertRaisesRegex(ValueError, "parallel"):
            plane_normal(ZERO, (1, 2, 2), (-2, -4, -4))

    def test_all_ordered_axis_pairs_keep_primary_direction(self):
        axes = {"X": (1, 2, 2), "Y": (2, 1, -2), "Z": (-2, 2, -1)}
        for pair in ("XY", "YX", "YZ", "ZY", "ZX", "XZ"):
            with self.subTest(pair=pair):
                primary, secondary = (axes[name] for name in pair)
                hint = tuple(3 * p + s for p, s in zip(primary, secondary))
                result = orient(self.a.o, primary, hint, pair)
                self.assertXYZ(result.o, self.a.o)
                for name, vector in axes.items():
                    self.assertXYZ(getattr(result, name.lower()), tuple(x / 3 for x in vector))

    def test_bad_orientations_and_nonfinite_inputs(self):
        for first, second, pair in (
            (X, Y, "XX"),
            (X, Y, "X"),
            (ZERO, Y, "XY"),
            (X, (0, 1e-10, 0), "YX"),
            ((1e-6, 0, 0), (-1e12, 1, 0), "XZ"),
            (X, (nan, 1, 0), "ZY"),
        ):
            with self.assertRaises(ValueError):
                orient(ZERO, first, second, pair)
        with self.assertRaises(ValueError):
            project_point((1, 2, 3, 4), ABS)
        with self.assertRaises(ValueError):
            closest_point((inf, 2, 3), ABS)
        with self.assertRaises(ValueError):
            rotate_frame(ABS, self.a, nan)

    def test_rotation_about_offset_oblique_axis(self):
        # A positive third of a turn about (1,1,1) cycles X to Y, Y to Z and Z to X.
        axis = along((2, -3, 4), (1, 1, 1))
        start = Frame((4, -1, 1), Y, Z, X)
        moved = rotate_frame(start, axis, 2 * pi / 3)
        self.assertXYZ(moved.o, (-1, -1, 6))
        self.assertXYZ(moved.x, Z)
        self.assertXYZ(moved.y, X)
        self.assertXYZ(moved.z, Y)
        restored = rotate_frame(moved, axis, -2 * pi / 3)
        self.assertXYZ(restored.o, start.o)
        self.assertXYZ(restored.x, start.x)
        self.assertXYZ(restored.y, start.y)
        self.assertXYZ(restored.z, start.z)
