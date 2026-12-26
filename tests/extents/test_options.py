"""Independent dimensions, volume and area checks for the exact sweep options."""

from math import pi, tan, radians, sqrt, cos, acos
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.accept_modeling.checks import Trial
from verification.actions import roundtrip, undo_redo
from core.cad_values import bounds
from core.topology import all_planes
from exchange.step import read_step


def circle(r, x=0, y=0):
    return dict(type="circle", x=x, y=y, diameter=2 * r)


def rectangle(x=-2, y=-3, w=4, h=6):
    return dict(type="rectangle", x=x, y=y, width=w, height=h)


def cone_volume(r, radius, height):
    return pi * height * (r * r + r * radius + radius * radius) / 3


class Options(Trial):
    def create(self, kind, **kwargs):
        return self.d.create(kind, "Feature " + str(self.d.depth), **kwargs)

    def section(self, *elements, plane="ABS.XY", **kwargs):
        return self.create("sketch", elements=list(elements), plane=plane, **kwargs)

    def shape(self, uid):
        body = self.d.active.shapes[uid]
        self.assertTrue(body.isValid())
        body.check(True)
        return body

    def step(self, expected):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "walls.step"
            self.d.export_step(path)
            root, parts, _ = read_step(path)
            solids = [s for body in parts[root]["bodies"] for s in body["shape"].Solids]
            self.assertEqual(len(solids), len(expected))
            for actual, wanted in zip(sorted(s.Volume for s in solids), sorted(expected)):
                self.assertAlmostEqual(actual, wanted, places=5)

    def test_two_offsets_ring_rebuild_sheet_and_step(self):
        d = self.d
        d.parameter("Allowance", "length", "1 mm")
        curve = self.section(circle(6))
        before = d.state()
        out = self.create(
            "extrude",
            section=curve,
            offset_mode="Two offsets",
            first_offset="-Allowance",
            second_offset="2*Allowance",
            end=3,
        )
        value = pi * (8**2 - 5**2) * 3
        self.assertAlmostEqual(self.shape(out).Volume, value)
        self.assertAlmostEqual(self.shape(curve).Length, 12 * pi)
        undo_redo(d, before)
        self.step([value])
        d.parameter("Allowance", "length", "0.5 mm")
        self.assertAlmostEqual(self.shape(out).Volume, pi * (7**2 - 5.5**2) * 3)
        d.revise(out, output="Sheet")
        self.assertFalse(self.shape(out).Solids)
        self.assertAlmostEqual(self.shape(out).Area, 2 * pi * (7 + 5.5) * 3)
        self.reject(d.revise, out, first_offset=1, second_offset=1)
        self.reject(d.parameter, "Allowance", "length", "6 mm")
        roundtrip(d)

    def test_symmetric_closed_polygon_and_thin_boolean(self):
        a = self.create("block", x=-5, y=-5, z=0, length=10, width=10, height=6)
        c = self.section(rectangle())
        h = self.create(
            "extrude",
            section=c,
            offset_mode="Symmetric",
            thickness=2,
            limit="Through All",
            target=a,
            boolean="Subtract",
        )
        self.assertAlmostEqual(self.shape(h).Volume, 600 - (6 * 8 - 2 * 4) * 6)
        self.assertEqual(len(self.shape(h).Solids), 2)
        self.reject(self.d.revise, h, thickness=-1)
        self.reject(self.d.revise, h, thickness=8)
        self.d.revise(h, thickness=1)
        self.assertAlmostEqual(self.shape(h).Volume, 600 - (5 * 7 - 3 * 5) * 6)
        roundtrip(self.d)

    def test_open_wall_line_and_miter_in_section_frame(self):
        p = self.section(
            dict(type="polyline", points=[[0, 5], [4, 5], [4, 10]], closed=False), plane="ABS.ZX"
        )
        h = self.create("extrude", section=p, offset_mode="Symmetric", thickness=1, end=3)
        self.assertAlmostEqual(self.shape(h).Volume, 27)
        self.assertAlmostEqual(bounds(self.shape(h)).XMin, 4.5)
        self.assertAlmostEqual(bounds(self.shape(h)).ZMax, 4.5)
        self.assertEqual(len(self.shape(p).Edges), 2)
        self.reject(self.d.revise, h, thickness=10)
        self.reject(self.d.revise, h, offset_mode="Invalid")
        only = self.section(dict(type="line", x=0, y=5, x2=4, y2=5), plane="ABS.ZX")
        h = self.create(
            "revolve",
            section=only,
            axis="ABS.Z",
            offset_mode="Two offsets",
            first_offset=0,
            second_offset=2,
            end=180,
        )
        self.assertAlmostEqual(self.shape(h).Volume, pi * (7**2 - 5**2) * 2)
        self.reject(self.d.revise, h, first_offset=-6)
        self.d.revise(h, offset_mode="Symmetric", thickness=2, reverse=True)
        self.assertAlmostEqual(self.shape(h).Volume, pi * (6**2 - 4**2) * 2)
        self.assertAlmostEqual(bounds(self.shape(h)).YMin, -6)
        roundtrip(self.d)

    def test_open_arc_wall_no_polyline_approximation(self):
        c = self.section(dict(type="arc", x=0, y=0, radius=6, start=0, end=120))
        h = self.create("extrude", section=c, offset_mode="Symmetric", thickness=2, end=4)
        self.assertAlmostEqual(self.shape(h).Volume, pi * (7**2 - 5**2) / 3 * 4)
        self.d.revise(h, offset_mode="Two offsets", first_offset=0, second_offset=1)
        self.assertAlmostEqual(self.shape(h).Volume, pi * (6**2 - 5**2) / 3 * 4)
        self.reject(self.d.revise, h, second_offset=6)
        thin = self.section(circle(4), circle(6))
        self.reject(self.create, "extrude", section=thin, offset_mode="Symmetric", thickness=2)
        self.reject(self.create, "extrude", section=thin, offset_mode="Symmetric", thickness=3)
        h = self.create("extrude", section=thin, offset_mode="Symmetric", thickness=1)
        self.assertEqual(len(self.shape(h).Solids), 2)
        self.assertAlmostEqual(self.shape(h).Volume, 200 * pi)

    def test_region_parentage_nested_holes_and_point_motion(self):
        d = self.d
        c = self.section(circle(2), circle(8), circle(3, x=15), circle(5))
        p = d.add("point", "Anchor", xyz=(6, 0, 30))
        out = self.create("extrude", section=c, region="Datum point", position=p, end=1)
        self.assertAlmostEqual(self.shape(out).Volume, (8**2 - 5**2) * pi)
        before = d.state()
        d.edit(p, xyz=(3, 0, -9))
        self.assertAlmostEqual(self.shape(out).Volume, (5**2 - 2**2) * pi)
        undo_redo(d, before)
        self.reject(d.edit, p, xyz=(5, 0, 6))
        self.reject(d.edit, p, xyz=(10, 0, 0))
        d.edit(p, xyz=(0, 0, 0))
        self.assertAlmostEqual(self.shape(out).Volume, 4 * pi)
        d.revise(out, region="Outer only", position="")
        self.assertEqual(len(self.shape(out).Solids), 2)
        self.assertAlmostEqual(self.shape(out).Volume, (8**2 + 3**2) * pi)
        d.revise(out, region="Inside point", region_x=15, region_y=0)
        self.assertAlmostEqual(self.shape(out).Volume, 9 * pi)
        self.reject(d.revise, out, region_x=18)
        self.reject(d.revise, out, region="Unknown")
        self.reject(d.revise, out, region="Datum point", position="")
        roundtrip(d)

    def test_pick_exact_cells_of_crossing_circles(self):
        d = self.d
        c = self.section(circle(5, x=-3), circle(5, x=3))
        self.reject(self.create, "extrude", section=c)
        h = self.create("extrude", section=c, region="Inside point", region_x=0, region_y=0, end=2)
        overlap = 2 * 25 * acos(3 / 5) - 24
        self.assertAlmostEqual(self.shape(h).Volume, 2 * overlap)
        d.revise(h, region_x=5)
        self.assertAlmostEqual(self.shape(h).Volume, 2 * (25 * pi - overlap))
        self.reject(d.revise, h, region_x=0, region_y=4)
        self.reject(d.revise, h, region="Outer only")
        self.assertEqual(len(d.active.shapes[c].Edges), 2)
        roundtrip(d)

    def test_region_revolve_transformed_support(self):
        c = self.section(circle(1, x=2, y=5), circle(2, x=2, y=10), plane="ABS.ZX", plane_dy=3)
        h = self.create(
            "revolve",
            section=c,
            axis="ABS.Z",
            region="Inside point",
            region_x=2,
            region_y=5,
            end=180,
        )
        self.assertAlmostEqual(self.shape(h).Volume, 8 * pi * pi)
        self.d.revise(h, region_y=10)
        self.assertAlmostEqual(self.shape(h).Volume, 13 * 4 * pi * pi)
        self.d.revise(c, plane_dy=4)
        self.assertAlmostEqual(self.shape(h).Volume, 14 * 4 * pi * pi)
        roundtrip(self.d)

    def test_split_circular_draft_and_matched_ends(self):
        d = self.d
        c = self.section(circle(10))
        h = self.create(
            "extrude",
            section=c,
            start=-3,
            end=6,
            draft_from="Independent",
            draft_angle=10,
            back_angle=-5,
        )
        front = 10 + 6 * tan(radians(10))
        back = 10 - 3 * tan(radians(5))
        self.assertAlmostEqual(
            self.shape(h).Volume, cone_volume(10, front, 6) + cone_volume(10, back, 3)
        )
        self.reject(d.revise, h, start=1)
        self.reject(d.revise, h, back_angle=-90)
        self.reject(d.revise, h, back_angle=-88)
        self.reject(d.revise, h, limit="Until Next", draft_angle=0)
        d.revise(h, draft_from="Matched ends", back_angle=0)
        shape = self.shape(h)
        self.assertAlmostEqual(shape.Volume, cone_volume(10, front, 9))
        caps = [f for f in shape.Faces if abs(f.normalAt(0, 0).z) > 0.999]
        self.assertEqual(len(caps), 2)
        for face in caps:
            self.assertAlmostEqual(face.Area, pi * front**2)
        self.step([shape.Volume])
        d.revise(h, draft_from="Symmetric")
        self.assertAlmostEqual(
            self.shape(h).Volume,
            cone_volume(10, front, 6) + cone_volume(10, 10 + 3 * tan(radians(10)), 3),
        )
        d.revise(h, draft_from="Independent", draft_angle=0, back_angle=-5)
        self.assertAlmostEqual(self.shape(h).Volume, 600 * pi + cone_volume(10, back, 3))
        roundtrip(d)

    def test_neutral_wall_and_drafted_holes(self):
        d = self.d
        c = self.section(rectangle(-6, -5, 12, 10), circle(2))
        h = self.create("extrude", section=c, start=-3, end=2, draft_from="Start", draft_angle=4)
        slope = tan(radians(4))
        shift = 5 * slope
        outer = 5 * (120 + 22 * shift + 4 / 3 * shift**2)
        expected = outer - cone_volume(2, 2 - shift, 5)
        self.assertAlmostEqual(self.shape(h).Volume, expected)
        self.assertAlmostEqual(bounds(self.shape(h)).XMax, 6 + shift)
        d.revise(h, draft_from="End")
        self.assertAlmostEqual(self.shape(h).Volume, expected)
        d.revise(h, output="Sheet", draft_from="Symmetric")
        self.assertFalse(self.shape(h).Solids)
        self.assertGreater(self.shape(h).Area, 0)
        self.reject(d.revise, h, draft_angle=78)
        self.reject(d.revise, h, draft_from="Invalid")
        roundtrip(d)

    def test_inclined_limits_crossing_mutation_and_step(self):
        d = self.d
        c = self.section(rectangle())
        stop = d.add("plane", "Slope", mode="angle", plane="ABS.XY", axis="ABS.X", angle=30)
        h = self.create(
            "extrude", section=c, limit="Until Extended", end_plane=stop, limit_offset=5
        )
        self.assertAlmostEqual(self.shape(h).Volume, 120)
        self.assertAlmostEqual(bounds(self.shape(h)).ZMax, 5 + sqrt(3))
        self.step([120])
        d.edit(stop, angle=45)
        self.assertAlmostEqual(bounds(self.shape(h)).ZMax, 8)
        self.reject(d.revise, h, start=2)
        self.reject(d.revise, h, start=4)
        self.reject(d.revise, h, draft_angle=2)
        self.reject(d.edit, stop, angle=90)
        d.revise(h, start_limit="Until Selected", start_ref=stop, start_offset=-3)
        self.assertAlmostEqual(self.shape(h).Volume, 24 * 8)
        d.revise(h, limit="From Start", end=2)
        self.assertAlmostEqual(self.shape(h).Volume, 24 * 2)
        self.assertAlmostEqual(bounds(self.shape(h)).ZMax, 2)
        d.revise(h, output="Sheet")
        self.assertAlmostEqual(self.shape(h).Area, 40)
        roundtrip(d)

    def test_inclined_bounded_caps_and_expanding_draft(self):
        stop = self.d.add("plane", "Tilt", mode="angle", plane="ABS.XY", axis="ABS.X", angle=30)
        source = self.section(rectangle(-5, -10, 10, 20), plane=stop)
        slab = self.create("extrude", section=source, start=5, end=10)
        ref = next(slab + "." + key for key, f, _ in all_planes(self.shape(slab)) if f.z[2] < -0.8)
        c = self.section(circle(2))
        h = self.create("extrude", section=c, limit="Until Selected", end_plane=ref, limit_offset=1)
        height = 5 / cos(radians(30)) + 1
        self.assertAlmostEqual(self.shape(h).Volume, 4 * pi * height, 6)
        self.d.revise(h, output="Sheet")
        self.assertAlmostEqual(self.shape(h).Area, 4 * pi * height, 5)
        larger = self.section(rectangle(-6, -1, 12, 2))
        self.reject(self.create, "extrude", section=larger, limit="Until Selected", end_plane=ref)
        h = self.create("extrude", section=larger, limit="Until Extended", end_plane=ref)
        self.assertAlmostEqual(self.shape(h).Volume, 24 * (height - 1))
        block = self.create("block", x=-2, y=-2, z=5, length=4, width=4, height=2)
        self.reject(
            self.create,
            "extrude",
            section=c,
            limit="Until Selected",
            end_plane=block + ".Bottom",
            draft_angle=5,
        )
        self.create(
            "extrude", section=c, limit="Until Extended", end_plane=block + ".Bottom", draft_angle=5
        )
        roundtrip(self.d)
