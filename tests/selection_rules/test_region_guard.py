"""U13B · geometry and persistence of individually guarded region picks."""

import json
from math import pi
from unittest import TestCase

import Part
from FreeCAD import Vector

from core.frames import ABS, Frame, children
from core.model import Document
from modeling.extents.limits_wall import prepare_regions
from modeling.extents.region_guard import capture, validate
from tests.selection_rules.test_sweep_regions import args, reopen


def plate(x=16, radius=3, *, overhang=0, cross=False, width=40):
    rows = [dict(type="rectangle", x=0, y=0, width=width, height=24)]
    if x is not None:
        rows.append(dict(type="line", x=x, y=-overhang, x2=x, y2=24+overhang))
    if radius:
        rows.append(dict(type="circle", x=7, y=12, diameter=2*radius))
    if cross:
        rows.append(dict(type="line", x=-overhang, y=12, x2=width+overhang, y2=12))
    return rows


def clicked(shape, *picks, plane=ABS):
    profile = prepare_regions(shape, plane)
    guards = []
    for x, y in picks:
        cell = profile.pick(profile.project(Vector(*plane.point((x, y, 0)))))
        guards.append(capture(profile, plane, cell))
    return json.loads(json.dumps(guards, allow_nan=False))


class GuardedHistory(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def sketch(self, elements, plane="ABS.XY"):
        return self.d.create("sketch", "Regions", plane=plane, elements=elements)

    def measure(self, uid, volume):
        shape = self.d.active.shapes[uid]
        shape.check(True)
        self.assertTrue(shape.isValid())
        self.assertAlmostEqual(shape.Volume, volume, places=5)
        return shape

    def reject(self, action, *values, error="region", **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaisesRegex(ValueError, "(?i)" + error):
            action(*values, **changes)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_equal_volume_parameter_swap_after_native_reopen(self):
        d = self.d
        d.parameter("SplitX", "length", "19.9 mm")
        src = self.sketch(plate("SplitX", 0))
        guards = clicked(d.active.shapes[src], (20, 6))
        inputs = dict(section=src, region="Inside point", region_x="20 mm", region_y="6 mm",
                      region_guards=guards, end="5 mm")
        before = d.state(), d.depth
        plan = d.plan_feature("extrude", "Right", inputs)
        self.assertAlmostEqual(plan.model.parts[d.target].shapes[plan.uid].Volume, 2412)
        self.assertEqual((d.state(), d.depth), before)
        uid = d.commit(plan)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        d = self.d = reopen(self, d)
        self.assertEqual(args(d, uid), inputs)
        self.assertEqual(set(d.active.parents[uid]), {src})
        for x in ("20 mm", "20.1 mm"):
            self.reject(d.parameter, "SplitX", "length", x)
            body = self.measure(uid, 2412)
            self.assertAlmostEqual(body.CenterOfMass.x, 29.95)
            self.assertTrue(body.isInside(Vector(30, 6, 2.5), 1e-7, False))
            self.assertFalse(body.isInside(Vector(4, 6, 2.5), 1e-7, False))
        d.parameter("SplitX", "length", "19.8 mm")
        self.measure(uid, 2424)
        d.undo()
        self.measure(uid, 2412)

    def test_hole_divider_movement_and_reorder(self):
        d = self.d
        src = self.sketch(plate())
        guards = clicked(d.active.shapes[src], (10.05, 12))
        uid = d.create("extrude", "With hole", section=src, end=5, region="Inside point",
                       region_x=10.05, region_y=12, region_guards=guards)
        original = 1920-45*pi
        self.measure(uid, original)
        for change in (plate(None), plate(radius=0), plate(radius=3.1), plate(x=10.01)):
            self.reject(d.revise, src, elements=change)
            self.measure(uid, original)
        rows = plate(16.1, 3.01, overhang=2, width=40.1)
        rows[1].update(y=26, y2=-2)
        d.revise(src, elements=list(reversed(rows)))
        self.measure(uid, (16.1*24-pi*3.01**2)*5)
        d.revise(src, plane_dx=9, plane_dy=-17, plane_dz=5)
        body = self.measure(uid, (16.1*24-pi*3.01**2)*5)
        self.assertAlmostEqual(body.BoundBox.XMin, 9)
        self.assertEqual(args(d, uid)["region_guards"], guards)

    def test_guards_checked_per_row_before_shared_edges_disappear(self):
        d = self.d
        src = self.sketch(plate(cross=True))
        guards = clicked(d.active.shapes[src], (4, 6), (30, 6))
        uid = d.create("extrude", "Lower", section=src, end=5, region="Inside point",
                       region_x=4, region_y=6, region_points=[[30, 6]], region_guards=guards)
        d = self.d = reopen(self, d)
        self.measure(uid, (4800-45*pi)/2)
        self.reject(d.revise, uid, region_guards=guards[::-1], error="Region 1")
        self.reject(d.revise, uid, region_points=[[30, 18]], error="Region 2")
        self.reject(d.revise, src, elements=plate(), error="Region 1")
        d.revise(src, elements=plate(cross=True, overhang=3))
        d.revise(uid, region_x=30, region_points=[[4, 6]], region_guards=guards[::-1])
        self.measure(uid, (4800-45*pi)/2)
        d.revise(uid, region_points=[], region_guards=guards[1:])
        self.measure(uid, 1440)

    def test_revolve_mixed_rows_and_metric_support(self):
        d = self.d
        elements = [dict(type="rectangle", x=0, y=2, width=6, height=10),
                    *(dict(type="line", x=-1, y=y, x2=7, y2=y) for y in (5, 8))]
        src = self.sketch(elements, "ABS.ZX")
        guard, = clicked(d.active.shapes[src], (3, 8.05), plane=children(ABS)["ZX"])
        uid = d.create("revolve", "Separated", section=src, region="Inside point",
                       region_x=3, region_y=3, region_points=[["3 mm", "8.05 mm"]],
                       region_guards=[None, guard], end=180, axis="ABS.Z")
        d = self.d = reopen(self, d)
        self.assertEqual(args(d, uid)["region_guards"], [None, guard])
        self.measure(uid, 3*pi*(25-4+144-64))
        self.reject(d.revise, src, elements=[*elements[:2], dict(elements[2], y=8.1, y2=8.1)],
                    error="Region 2")
        d.revise(uid, region_y=6)
        self.measure(uid, 3*pi*(144-25))
        d.revise(uid, region_guards=[None, None], region_points=[[3, 3]])
        self.measure(uid, 3*pi*(64-4))

    def test_explicit_rows_and_expression_keep_coordinate_semantics(self):
        d = self.d
        src = self.sketch(plate(19.9, 0))
        d.parameter("PickX", "length", "20 mm")
        uid = d.create("extrude", "Legacy", section=src, end=5, region="Inside point",
                       region_x="PickX", region_y=6)
        for data in ({}, {"region_guards":[]}, {"region_guards":[None]}):
            if data:
                d.revise(uid, **data)
            self.assertAlmostEqual(self.measure(uid, 2412).CenterOfMass.x, 29.95)
            d.parameter("PickX", "length", "19.8 mm")
            self.assertAlmostEqual(self.measure(uid, 2388).CenterOfMass.x, 9.95)
            d.undo()
            self.assertEqual(args(d, uid)["region_x"], "PickX")

    def test_projected_datum_can_deliberately_change_sides(self):
        d = self.d
        src = self.sketch(plate(16, 0))
        point = d.add("point", "Position", xyz=(30, 6, 12))
        uid = d.create("extrude", "From datum", section=src, end=5,
                       region="Datum point", position=point, region_guards=[])
        self.measure(uid, 2880)
        d.edit(point, xyz=(5, 6, -3))
        self.measure(uid, 1920)
        self.reject(d.edit, point, xyz=(16, 6, -4))
        d.undo()
        self.measure(uid, 2880)

    def test_corrupt_rows_fail_closed(self):
        d = self.d
        src = self.sketch(plate())
        g, = clicked(d.active.shapes[src], (4, 6))
        uid = d.create("extrude", "Guarded", section=src, end=5, region="Inside point",
                       region_x=4, region_y=6, region_guards=[g])
        for invalid in (None, False, {}, [g, None], [False], [{}], [dict(g, version=True)],
                        [dict(g, outer=[])], [dict(g, holes=[None])], [dict(g, unexpected=1)]):
            with self.subTest(value=invalid):
                self.reject(d.revise, uid, region_guards=invalid)
        self.reject(d.revise, uid, region="All")
        self.reject(d.revise, uid, region="Datum point")


class BoundaryReferences(TestCase):
    def test_interior_grid_cells_with_identical_shared_edges(self):
        from tests.selection_rules.test_profiles import rectangle, segment

        def grid(split):
            return Part.makeCompound([rectangle(0, 0, 40, 24),
                                      *(segment(x, 0, x, 24) for x in (10, split, 30)),
                                      *(segment(0, y, 40, y) for y in (8, 16))])

        g, = clicked(grid(19.9), (20, 12))
        profile = prepare_regions(grid(20.1))
        right, left = (profile.pick((x, 12, 0)) for x in (25, 20))
        self.assertAlmostEqual(left.Area, 80.8)
        validate(profile, ABS, right, g)
        with self.assertRaisesRegex(ValueError, "material side"):
            validate(profile, ABS, left, g)

    def test_diameter_moves_across_circle_seam(self):
        from tests.selection_rules.test_profiles import segment

        def divided(y):
            return Part.makeCompound([Part.makeCircle(5), segment(-6, y, 6, y)])

        g, = clicked(divided(0), (0, -2))
        for y in (0.1, -0.1):
            profile = prepare_regions(divided(y))
            validate(profile, ABS, profile.pick((0, -2, 0)), g)
            with self.assertRaisesRegex(ValueError, "material side"):
                validate(profile, ABS, profile.pick((0, 2, 0)), g)

    def test_reversed_wire_and_plane_offset_keep_material_side(self):
        from tests.selection_rules.test_profiles import rectangle, segment

        shape = Part.makeCompound([rectangle(), segment(5, 0, 5, 8)])
        offset = Frame(o=(0, 0, 17))
        guard, = clicked(shape, (4, 4), plane=offset)
        other = Part.makeCompound([segment(5.1, 10, 5.1, -3),
                                   *[e.reversed() for e in reversed(rectangle().Edges)],
                                   Part.makeCircle(2, Vector(18, 0, 0))])
        profile = prepare_regions(other, offset)
        validate(profile, offset, profile.pick((4, 4, 0)), guard)
        with self.assertRaisesRegex(ValueError, "material side"):
            validate(profile, offset, profile.pick((7, 4, 0)), guard)
        with self.assertRaises(ValueError):
            capture(profile, offset, prepare_regions(shape).pick((4, 4, 0)))
        with self.assertRaises(ValueError):
            capture(profile, children(ABS)["ZX"], profile.pick((4, 4, 0)))

    def test_parallel_bands_and_nested_rings_have_distinct_sides(self):
        from tests.selection_rules.test_profiles import rectangle, segment

        strips = Part.makeCompound([rectangle(), *(segment(x, 0, x, 8) for x in (3, 6, 9))])
        rings = Part.makeCompound([Part.makeCircle(r) for r in (2, 4, 6, 8)])
        for shape, pick, next_cell in ((strips, (5, 2), (8, 2)), (rings, (3, 0), (5, 0))):
            guard, = clicked(shape, pick)
            profile = prepare_regions(shape)
            validate(profile, ABS, profile.pick((*pick, 0)), guard)
            with self.assertRaisesRegex(ValueError, "material side"):
                validate(profile, ABS, profile.pick((*next_cell, 0)), guard)

    def test_losing_one_of_several_dividers_cannot_expand_an_end_strip(self):
        from tests.selection_rules.test_profiles import rectangle, segment

        shape = Part.makeCompound([rectangle(), segment(4, 0, 4, 8), segment(9, 0, 9, 8)])
        guard, = clicked(shape, (2, 4))
        profile = prepare_regions(Part.makeCompound([rectangle(), segment(9, 0, 9, 8)]))
        with self.assertRaisesRegex(ValueError, "material side"):
            validate(profile, ABS, profile.pick((2, 4, 0)), guard)
