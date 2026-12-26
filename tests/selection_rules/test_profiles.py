"""Point-selected sections retain exact trims and never use a viewing mesh."""

from math import pi, sqrt
import unittest

import Part
from FreeCAD import Vector

from core.selection_rules import PlanarRegions, region_boundary_curves as pick


def rectangle(x0=0, y0=0, x1=12, y1=8):
    return Part.makePolygon([
        Vector(x0, y0, 0), Vector(x1, y0, 0), Vector(x1, y1, 0),
        Vector(x0, y1, 0), Vector(x0, y0, 0),
    ])


def segment(x0, y0, x1, y1):
    return Part.makeLine(Vector(x0, y0, 0), Vector(x1, y1, 0))


class PlanarProfiles(unittest.TestCase):
    def test_repeated_queries_reuse_cells_without_changing_plane_tolerance(self):
        source = Part.makeCompound([rectangle(), segment(5, -2, 5, 12)])
        profile = PlanarRegions(source)
        cell = profile.pick((2, 1, 0))
        self.assertIs(profile.pick((3, 6, 0)), cell)
        self.assertIsNot(profile.pick((7, 6, 0)), cell)
        with self.assertRaisesRegex(ValueError, "plane"):
            profile.pick((2, 1, 0.01), tolerance=0.1)
        self.assertIs(profile.pick(profile.project(Vector(2, 1, 8))), cell)

    def test_off_axis_and_disjoint_profiles(self):
        profile = Part.makeCompound([rectangle(), rectangle(20, 3, 25, 7)])
        profile.rotate(Vector(), Vector(1, 0, 0), 90)
        profile.translate(Vector(0, 7, 0))
        self.assertAlmostEqual(pick(profile, (4, 7, 3)).Area, 96)
        self.assertAlmostEqual(pick(profile, Vector(23, 7, 4)).Area, 20)
        for p in [(13, 7, 4), (2, 7.1, 1), (1, 7, 8), (5, 0), None, (0, 0, float("nan"))]:
            with self.subTest(point=p), self.assertRaises(ValueError):
                pick(profile, p)

    def test_nested_circles_inside_point_selects_cell_with_holes(self):
        rings = Part.makeCompound([Part.makeCircle(r) for r in (3, 5, 8)])
        middle = pick(rings, (4, 0, 0))
        self.assertIsInstance(middle, Part.Face)
        self.assertEqual(len(middle.Wires), 2)
        self.assertAlmostEqual(middle.Area, 16 * pi)
        self.assertAlmostEqual(middle.extrude(Vector(0, 0, 2)).Volume, 32 * pi)
        self.assertAlmostEqual(pick(rings, (0, 0, 0)).Area, 9 * pi)
        self.assertAlmostEqual(pick(rings, (6, 0, 0)).Area, 39 * pi)
        self.assertEqual(len(rings.Edges), 3)
        with self.assertRaisesRegex(ValueError, "boundary"):
            pick(rings, (5.00001, 0, 0), tolerance=0.0001)

    def test_two_intersecting_circles_keep_exact_arcs(self):
        circles = Part.makeCompound([Part.makeCircle(2), Part.makeCircle(2, Vector(2, 0, 0))])
        common = pick(circles, (1, 0, 0))
        lens = 8 * pi / 3 - 2 * sqrt(3)
        self.assertAlmostEqual(common.Area, lens)
        self.assertTrue(all(isinstance(e.Curve, Part.Circle) for e in common.Edges))
        self.assertAlmostEqual(pick(circles, (-1, 0, 0)).Area, 4 * pi - lens)
        with self.assertRaises(ValueError):
            pick(circles, (1, sqrt(3), 0))

    def test_crossing_lines_split_into_four_profiles_without_modifying_input(self):
        shape = Part.makeCompound([rectangle(), segment(5, -2, 5, 12), segment(-2, 6, 13, 6)])
        before = shape.Length, len(shape.Edges)
        for p, expected in [((1, 1, 0), 30), ((1, 7, 0), 10), ((6, 2, 0), 42), ((7, 7, 0), 14)]:
            cell = pick(shape, p)
            self.assertAlmostEqual(cell.Area, expected)
            self.assertEqual(len(cell.Edges), 4)
        self.assertEqual((shape.Length, len(shape.Edges)), before)
        for p in [(5, 6, 0), (0, 0, 0), (6, 8, 0), (12.5, 7, 0)]:
            with self.subTest(point=p), self.assertRaises(ValueError):
                pick(shape, p)

    def test_open_overlap_nonplanar_and_unsupported_inputs(self):
        bad = [
            Part.makeCompound(rectangle().Edges[:-1]),
            Part.makeCompound([rectangle(), segment(1, 0, 10, 0)]),
            Part.makeCompound([rectangle(), rectangle()]),
            Part.makeCompound([rectangle(), Part.makeCircle(1, Vector(3, 4, 1))]),
            Part.makeBox(5, 7, 2), Part.Shape(), None,
        ]
        for i, shape in enumerate(bad):
            with self.subTest(case=i), self.assertRaises(ValueError):
                pick(shape, (4, 4, 0))
        for value in [0, -1, True, float("inf"), "0.001"]:
            with self.subTest(tolerance=value), self.assertRaises(ValueError):
                pick(rectangle(), (4, 4, 0), tolerance=value)

    def test_single_circle_and_planar_face(self):
        self.assertAlmostEqual(pick(Part.makeCircle(2), (1, 1, 0)).Area, 4 * pi)
        self.assertAlmostEqual(pick(Part.Face(rectangle()), (4, 4, 0)).Area, 96)

    def test_self_crossing_closed_wire_and_open_ends(self):
        path = Part.makePolygon([Vector(x, y, 0) for x, y in
                                 [(0, 0), (8, 8), (0, 8), (8, 0), (0, 0)]])
        for p in [(4, 7, 0), (4, 1, 0)]:
            self.assertAlmostEqual(pick(path, p).Area, 16)
        with self.assertRaises(ValueError):
            pick(path, (4, 4, 0))
        lines = Part.makeCompound([
            segment(-1, 0, 9, 0), segment(-1, 5, 9, 5),
            segment(0, -1, 0, 6), segment(8, -1, 8, 6),
        ])
        self.assertAlmostEqual(pick(lines, (4, 3, 0)).Area, 40)

    def test_non_intersecting_gap_is_never_closed_by_pick_tolerance(self):
        lines = Part.makeCompound([segment(0, 0, 8, 0), segment(8, 0, 8, 6),
                                   segment(8, 6, 0, 6), segment(0, 6, 0, 0.001)])
        with self.assertRaises(ValueError):
            pick(lines, (4, 3, 0), tolerance=0.1)

    def test_mixed_planar_face_and_curves(self):
        source = Part.Face(rectangle())
        arc = Part.makeCircle(2, Vector(5, 4, 0))
        line = segment(5, 0, 5, 8)
        shape = Part.makeCompound([source, arc, line])
        for point, area in [((6, 4, 0), 2*pi), ((1, 1, 0), 40-2*pi), ((10, 7, 0), 56-2*pi)]:
            self.assertAlmostEqual(pick(shape, point).Area, area)
        self.assertAlmostEqual(source.Area, 96)
        with self.assertRaises(ValueError):
            pick(Part.makeCompound([source, Part.makeCircle(2, Vector(5, 4, 1))]), (4, 4, 0))

    def test_opposing_boundaries_must_not_merge_at_a_touch_point(self):
        disks = Part.makeCompound([Part.makeCircle(2), Part.makeCircle(2, Vector(4, 0, 0))])
        with self.assertRaises(ValueError):
            pick(disks, (2, 0, 0))
        self.assertAlmostEqual(pick(disks, (1, 0, 0)).Area, 4*pi)
        self.assertAlmostEqual(pick(disks, (5, 0, 0)).Area, 4*pi)
