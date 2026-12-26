"""Independent dimensional checks on synthetic Swept sections and guides."""

from math import pi, sqrt
import os
from pathlib import Path
from unittest import TestCase
from uuid import uuid4

import Part
from FreeCAD import Vector

from core.cad_values import bounds
from core.model import Document


class SweptOptions(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)
        self.g = self.make("curve_line", z2=60)
        self.r = self.make("sketch", elements=[dict(type="rectangle", x=-3, y=-1,
                                                   width=6, height=2)])

    def make(self, op, **kwargs):
        return self.d.create(op, f"{op} {self.d.revision}", **kwargs)

    def sweep(self, **args):
        settings = dict(sections=[self.r], guides=[self.g], placement="On guide", output="Solid")
        return self.make("swept", **{**settings, **args})

    def shape(self, uid):
        shape = self.d.active.shapes[uid]
        shape.check(True)
        return shape

    def rejects(self, uid, **kwargs):
        state = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **kwargs)
        self.assertEqual(state, (self.d.state(), self.d.depth))

    def point(self, uid, *p):
        shell = Part.makeCompound(self.shape(uid).Faces)
        self.assertLess(shell.distToShape(Part.Vertex(*p))[0], 1e-4)

    def test_lateral_uniform_and_third_guide(self):
        b = self.make("curve_line", x=3, x2=6, z2=60)
        c = self.make("curve_line", y=1, y2=3, z2=60)
        uid = self.sweep(guides=[self.g, b], rail_scale="Lateral")
        self.assertAlmostEqual(self.shape(uid).Volume, 12 * 60 * 1.5, delta=.01)
        self.point(uid, 6, 1, 60)
        self.d.revise(uid, rail_scale="Uniform")
        self.assertAlmostEqual(self.shape(uid).Volume, 12 * 60 * 7 / 3, delta=.01)
        self.point(uid, 6, 2, 60)
        self.d.revise(uid, guides=[self.g, b, c], rail_scale="Independent")
        self.point(uid, 6, 3, 60)
        self.assertAlmostEqual(self.shape(uid).Volume, 720 * (1 + 1.5 + 2 / 3), delta=.01)
        self.d.revise(uid, reverse_third=True)
        self.point(uid, 6, 1 / 3, 60)
        self.d.revise(uid, reverse_third=False)
        self.d.revise(c, y2=2)
        self.point(uid, 6, 2, 60)
        self.rejects(uid, guides=[self.g, b, b])
        self.rejects(uid, guides=[self.g, b])
        self.rejects(c, y2=-3)

    def test_station_interpolation_and_location(self):
        profiles = [self.make("curve_circle", radius=r, z=z) for r, z in [(1, 0), (4, 30), (2, 60)]]
        uid = self.sweep(sections=profiles, interpolation_method="Linear",
                         location_method="Ends of guides")
        self.assertAlmostEqual(self.shape(uid).Volume, pi * 30 * (21 + 28) / 3, delta=.005)
        self.point(uid, 2.5, 0, 15)
        self.d.revise(uid, interpolation_method="Cubic")
        self.point(uid, 3.125, 0, 15)
        self.d.revise(uid, interpolation_method="Blend")
        self.point(uid, 2.40625, 0, 15)
        self.d.revise(uid, location_method="Anywhere along guides", interpolation_method="Linear",
                      stations="10,25,80")
        self.point(uid, 1, 0, 3)
        self.point(uid, 4, 0, 15)
        self.point(uid, 2, 0, 56)
        self.rejects(uid, stations="10,10,90")

    def test_orientation_by_point_vector_face_and_curve(self):
        ref = self.d.add("point", "Aim", xyz=(0, 30, 70))
        aux = self.make("curve_line", x=10, x2=0, y2=10, z2=60)
        uid = self.sweep(orientation_method="By a point", start_ref=ref)
        self.point(uid, 1, 3, 60)
        self.d.edit(ref, xyz=(20, 0, 70))
        self.point(uid, 3, 1, 60)
        self.d.revise(uid, orientation_method="By vector direction", direction="ABS.Y")
        self.point(uid, 1, 3, 0)
        self.d.revise(uid, orientation_method="By face normals", plane="ABS.YZ")
        self.point(uid, 3, 1, 60)
        self.d.revise(uid, orientation_method="By another curve", second=aux)
        self.point(uid, 1, 3, 60)
        self.point(uid, 3, 1, 0)
        self.d.revise(uid, orientation_method="By angular law", twist=90)
        self.point(uid, 1, 3, 60)
        self.d.revise(uid, orientation_method="Fixed", twist=0)
        self.point(uid, 3, 1, 60)
        self.rejects(uid, orientation_method="By forced direction", direction="ABS.Z")

    def test_scaling_methods_area_perimeter_blend_and_references(self):
        ref = self.d.add("point", "Ref", xyz=(0, 0, -60))
        aux = self.make("curve_line", x=3, x2=9, z2=60)
        uid = self.sweep(scaling_method="By a point", end_ref=ref)
        self.point(uid, 6, 2, 60)
        self.d.edit(ref, xyz=(0, 0, -30))
        self.point(uid, 9, 3, 60)
        self.d.revise(uid, scaling_method="By another curve", profile=aux)
        self.point(uid, 6, 2, 30)
        self.d.revise(uid, scaling_method="By area law", end_scale=4)
        self.point(uid, 6, 2, 60)
        self.point(uid, 3 * sqrt(2.5), sqrt(2.5), 30)
        self.d.revise(uid, scaling_method="By perimeter law")
        self.point(uid, 12, 4, 60)
        self.d.revise(uid, scaling_method="By blending function", blend_law="Cubic", end_scale=2)
        self.point(uid, 3 * 1.15625, 1.15625, 15)
        self.d.revise(uid, blend_law="Linear")
        self.point(uid, 3.75, 1.25, 15)
        self.rejects(uid, scaling_method="Constant")
        self.d.revise(uid, scaling_method="Constant", start_scale=2)
        self.assertAlmostEqual(self.shape(uid).Volume, 2880, delta=.01)

    def test_alignment_bands_matching_and_point_correspondence(self):
        s = self.make("curve_line", x2=10, z2=0)
        t = self.make("curve_line", x2=20, z2=0)
        uid = self.sweep(sections=[s, t], section_alignment="Points", output="Sheet",
                         anchor="Start", align_points=[[20, 80]])
        self.assertTrue(any(e.distToShape(Part.Vertex(9, 0, 30))[0] < 1e-6
                            for e in self.shape(uid).Edges))
        self.rejects(uid, align_points=[[10, 20], [80, 10]])
        self.d.revise(uid, section_alignment="Arc length", align_bands=5)
        self.assertEqual(len(self.shape(uid).Faces), 5)
        for mode in ("Segments", "Parameter"):
            self.d.revise(uid, section_alignment=mode)
            self.assertEqual(len(self.shape(uid).Faces), 1)
            self.assertAlmostEqual(self.shape(uid).Area, 900, places=6)

    def test_forced_direction_and_normal_to_spine(self):
        ref = self.d.add("csys", "Tilt", angles=(0, -30, 0))
        spine = self.make("curve_line", x2=60, z2=60)
        uid = self.sweep(orientation_method="By forced direction", direction=ref + ".X")
        self.point(uid, 3 * sqrt(3) / 2, 1, 61.5)
        self.assertAlmostEqual(self.shape(uid).Volume, 720 * sqrt(3) / 2, delta=.01)
        self.d.revise(uid, orientation_method="Automatic", guide_spine=True, source=spine)
        self.assertAlmostEqual(self.shape(uid).Volume, 720 / sqrt(2), delta=.01)
        self.d.revise(spine, x2=0)
        self.assertAlmostEqual(self.shape(uid).Volume, 720, delta=.01)
        self.rejects(uid, source="")
        self.rejects(uid, orientation_method="Fixed")
        self.rejects(uid, orientation_method="By forced direction")

    def test_rebuild_degree_tolerance_and_reopen(self):
        section = self.make("curve_arc", radius=4, start=0, end=90)
        uid = self.make("sweep", section=section, guide=self.g, output="Sheet",
                        section_rebuild="Manual", section_degree=3, section_segments=8,
                        placement="On guide", distance_tolerance="0.01 mm")
        self.assertAlmostEqual(self.shape(uid).Area, 120 * pi, delta=.02)
        self.rejects(uid, section_segments=1, distance_tolerance="0.00001 mm")
        self.rejects(uid, section_segments=0)
        self.d.revise(uid, section_rebuild="Advanced", section_degree=5)
        self.assertAlmostEqual(self.shape(uid).Area, 120 * pi, delta=.1)
        self.d.revise(uid, section_rebuild="Keep parameterization", guide_rebuild="Manual")
        self.assertAlmostEqual(self.shape(uid).Area, 120 * pi, delta=.01)
        self.d.revise(section, radius=6)
        self.assertAlmostEqual(self.shape(uid).Area, 180 * pi, delta=.01)
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"swept-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        self.d.host.saveCopy(str(path))
        self.d.close()
        fresh = Document.open(path)
        self.addCleanup(fresh.close)
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 180 * pi, delta=.01)
        fresh.revise(self.g, z2=30)
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 90 * pi, delta=.01)

    def test_in_place_single_profile_contacts_two_and_three_guides(self):
        first = self.make("curve_line", x=-3, y=-1, x2=-3, y2=-1, z2=60)
        second = self.make("curve_line", x=3, y=-1, x2=9, y2=-1, z2=60)
        third = self.make("curve_line", x=-3, y=1, x2=-3, y2=5, z2=60)
        uid = self.sweep(placement="In place", guides=[first, second])
        self.assertAlmostEqual(self.shape(uid).Volume, 1080, delta=.01)
        self.point(uid, 9, 1, 60)
        self.d.revise(uid, guides=[first, second, third])
        self.point(uid, 9, 5, 60)
        self.assertAlmostEqual(self.shape(uid).Volume, 2280, delta=.01)
        self.d.revise(uid, guides=[third, second, first])
        self.assertAlmostEqual(self.shape(uid).Volume, 2280, delta=.01)
        self.point(uid, 9, 5, 60)
        self.rejects(uid, guides=[first, second, self.g])
        self.rejects(uid, guides=[first, second, third, self.g])

    def test_law_profiles_reference_first_area_and_perimeter(self):
        line = self.make("curve_line", x2=8, z2=0)
        profiles = [self.make("curve_circle", radius=r) for r in (2, 5)]
        uid = self.sweep(sections=profiles, scaling_method="By perimeter law", end_scale=1.5)
        self.point(uid, 3, 0, 60)
        self.d.revise(uid, scaling_method="By area law", end_scale=4)
        self.point(uid, 4, 0, 60)
        self.rejects(uid, sections=[line], output="Sheet")

    def test_angular_law_blending_and_constant(self):
        from math import cos, radians, sin

        uid = self.sweep(orientation_method="By angular law", angle_law="Cubic", twist=90)
        a = radians(90 * .15625)
        self.point(uid, 3 * cos(a) - sin(a), 3 * sin(a) + cos(a), 15)
        self.d.revise(uid, angle_law="Constant", twist=0, rotation=90)
        self.point(uid, 1, 3, 30)

    def test_origin_stations_limits_and_output(self):
        anchor = self.d.add("point", "Anchor", xyz=(2, 0, 5))
        original = self.make("sketch", elements=[dict(type="rectangle", x=2, y=0, width=6, height=2)])
        uid = self.sweep(sections=[original], anchor="Datum", position=anchor, x=1, y=2,
                         path_start=10, path_end=75, orientation_method="Fixed")
        self.assertAlmostEqual(self.shape(uid).Volume, 12 * 39)
        self.point(uid, 1, 2, 6)
        self.d.edit(anchor, xyz=(5, 1, 5))
        self.point(uid, -2, 1, 6)
        self.d.revise(uid, anchor="Sketch origin", reverse=True)
        box = bounds(self.shape(uid))
        self.assertAlmostEqual(box.ZMin, 15, places=5)
        self.assertAlmostEqual(box.ZMax, 54, places=5)
        self.d.revise(uid, reverse=False, anchor="Start")
        self.point(uid, 1, 2, 6)
        self.d.revise(uid, anchor="At percent", parameter=50)
        self.point(uid, -5, 0, 6)
        self.rejects(uid, parameter=120)
        self.d.revise(uid, anchor="Center", output="Sheet")
        self.assertAlmostEqual(self.shape(uid).Area, 16 * 39, delta=.005)

    def test_project_profile_centers_and_curved_guide_rebuild(self):
        first = self.make("curve_circle", z=15, radius=2)
        last = self.make("curve_circle", z=45, radius=4)
        uid = self.sweep(sections=[first, last], location_method="Anywhere along guides",
                         interpolation_method="Linear")
        self.point(uid, 2, 0, 12)
        self.point(uid, 3, 0, 30)
        self.point(uid, 4, 0, 48)
        self.d.revise(first, z=30)
        self.point(uid, 2, 0, 22)
        self.rejects(first, z=50)
        arc = self.make("curve_arc", radius=30, start=0, end=90)
        guide_sweep = self.make("sweep", section=first, guide=arc, placement="On guide",
                                guide_rebuild="Advanced", guide_degree=3, guide_segments=10)
        self.assertAlmostEqual(self.shape(guide_sweep).Volume, 4 * pi * 15 * pi, delta=.5)
        self.rejects(guide_sweep, guide_rebuild="Manual", guide_segments=1,
                     angle_tolerance="0.00001 deg", distance_tolerance="1 mm")

    def test_sweep_boolean_and_sheet_with_thickness(self):
        stock = self.make("block", x=-10, y=-10, length=20, width=20, height=15)
        uid = self.make("sweep", section=self.r, guide=self.g, placement="On guide",
                        orientation_method="By vector direction", direction="ABS.X",
                        boolean="Subtract", target=stock)
        self.assertAlmostEqual(self.shape(uid).Volume, 6000 - 12 * 15, places=4)
        self.d.revise(uid, boolean="Intersect")
        self.assertAlmostEqual(self.shape(uid).Volume, 12 * 15, places=4)
        self.d.revise(uid, boolean="Unite")
        self.assertAlmostEqual(self.shape(uid).Volume, 6000 + 12 * 45, places=4)
        line = self.make("curve_line", x2=8, z2=0)
        ribbon = self.make("sweep", section=line, guide=self.g, placement="On guide",
                           orientation_method="Fixed", output="Sheet", thickness=2,
                           symmetric=True)
        self.assertAlmostEqual(self.shape(ribbon).Volume, 8 * 60 * 2, places=5)
        self.rejects(ribbon, output="Solid")

    def test_unequal_profile_segments_change_physical_correspondence(self):
        profiles = [self.make("sketch", elements=[dict(type="polyline", closed=False,
                    points=[[0, 0], [x, 0], [x, 10 - x]])]) for x in (2, 8)]
        uid = self.sweep(sections=profiles, anchor="Start", output="Sheet",
                         section_alignment="Segments")
        self.point(uid, 5, 0, 30)
        self.assertEqual(len(self.shape(uid).Faces), 2)
        self.d.revise(uid, section_alignment="Parameter")
        self.assertEqual(len(self.shape(uid).Faces), 3)
        self.point(uid, 5, 3, 30)
        self.assertGreater(self.shape(uid).distToShape(Part.Vertex(5, 0, 30))[0], 1.)

    def test_alignment_after_straight_guide_rebuild(self):
        profiles = [self.make("curve_circle", radius=r) for r in (1, 3)]
        guide = self.make("curve_arc", radius=60, start=0, end=45)
        uid = self.sweep(sections=profiles, guide_rebuild="Keep parameterization",
                         guide_degree=4, interpolation_method="Linear",
                         section_alignment="Arc length", align_bands=8)
        self.assertAlmostEqual(self.shape(uid).Volume, 260 * pi, delta=.005)
        self.d.revise(uid, guide_rebuild="Advanced", reverse=True)
        self.point(uid, 3, 0, 0)
        self.point(uid, 1, 0, 60)
        self.d.revise(uid, guides=[guide])
        self.assertAlmostEqual(self.shape(uid).Volume, 65 * pi**2, delta=.05)

    def test_sweep_along_guide_rebuild_and_support_edge_follow_resize(self):
        section = self.make("curve_circle", radius=2)
        blank = self.make("block", length=30, width=20, height=10)
        uid = self.make("sweep", section=section, guide=self.g, placement="In place")
        self.assertAlmostEqual(self.shape(uid).Volume, 240 * pi, places=5)
        self.d.revise(uid, guide_rebuild="Keep parameterization", path_end=75)
        self.assertAlmostEqual(self.shape(uid).Volume, 180 * pi, delta=.001)
        self.point(uid, 2, 0, 45)
        self.d.revise(uid, placement="On guide", guide=blank, guide_edges=[[15, 0, 10]],
                      path_end=100, orientation_method="Fixed")
        self.assertAlmostEqual(self.shape(uid).Volume, 120 * pi, delta=.001)
        self.assertIn(blank, self.d.active.outputs)
        self.d.revise(blank, length=50, height=18)
        self.assertAlmostEqual(self.shape(uid).Volume, 200 * pi, delta=.001)
        self.assertAlmostEqual(bounds(self.shape(uid)).ZMax, 20, places=5)

    def test_curved_guide_rational_alignment_and_interpolation(self):
        a = self.make("curve_arc", radius=40, start=0, end=90)
        rings = [self.make("curve_circle", radius=r) for r in (1, 4, 2)]
        uid = self.sweep(sections=rings, guides=[a], section_alignment="Arc length",
                         interpolation_method="Linear", distance_tolerance="0.001 mm",
                         angle_tolerance="0.05 deg")
        self.assertAlmostEqual(self.shape(uid).Volume, 10 * pi**2 * 49 / 3, delta=.035)
        from math import cos, sin
        for mode, method, radius in (("Linear", "Arc length", 2.5),
                                     ("Cubic", "Parameter", 3.125),
                                     ("Blend", "Points", 2.40625)):
            self.d.revise(uid, interpolation_method=mode, section_alignment=method,
                          align_points=[[25, 25, 25]])
            self.point(uid, 40 * cos(pi / 8), 40 * sin(pi / 8), radius)
            self.point(uid, 40 / sqrt(2), 40 / sqrt(2), 4)
            self.assertEqual(len(self.shape(uid).Faces), 10 if mode == "Linear" else 6)
        self.rejects(uid, angle_tolerance=0)
        self.rejects(uid, distance_tolerance=-1)
        self.d.revise(a, radius=50)
        self.point(uid, 50 / sqrt(2), 50 / sqrt(2), 4)

    def test_single_section_location_and_split_at_guide_edges(self):
        mid = self.make("curve_circle", radius=2, z=20)
        first = self.make("curve_line", z2=25)
        second = self.make("curve_line", z=25, z2=60)
        g = self.make("composite", sections=[first, second])
        line = self.make("curve_line", x2=8, z2=0)
        uid = self.sweep(sections=[mid], guides=[g], location_method="Ends of guides")
        self.assertAlmostEqual(self.shape(uid).Volume, 160 * pi, delta=.001)
        self.assertAlmostEqual(bounds(self.shape(uid)).ZMin, 20, places=5)
        self.d.revise(uid, reverse=True)
        self.assertAlmostEqual(self.shape(uid).Volume, 80 * pi, delta=.001)
        self.d.revise(uid, reverse=False, location_method="Anywhere along guides")
        self.assertAlmostEqual(self.shape(uid).Volume, 240 * pi, delta=.001)
        self.d.revise(uid, placement="In place", location_method="Ends of guides")
        self.assertAlmostEqual(self.shape(uid).Volume, 160 * pi, delta=.001)
        self.d.revise(uid, sections=[line], output="Sheet", placement="On guide",
                      location_method="Automatic", split_output=False)
        self.assertEqual(len(self.shape(uid).Faces), 1)
        self.d.revise(uid, split_output=True)
        self.assertEqual(len(self.shape(uid).Faces), 2)
        self.assertEqual(sorted(round(f.Area) for f in self.shape(uid).Faces), [200, 280])
        self.rejects(uid, sections=[line, self.r])
        self.d.revise(uid, section_alignment="Parameter")
        self.assertEqual(sorted(round(f.Area) for f in self.shape(uid).Faces), [200, 280])

    def test_two_rails_another_curve_height_and_spine_plane(self):
        b = self.make("curve_line", x=3, x2=6, z2=60)
        c = self.make("curve_line", x=3, y=1, x2=5, y2=4, z2=60)
        spine = self.make("curve_line", z2=60)
        uid = self.sweep(guides=[self.g, b], rail_scale="Another curve", profile=c)
        self.point(uid, 6, 4, 60)
        self.point(uid, 4.5, 2.5, 30)
        self.d.revise(c, x2=40, y2=3)
        self.point(uid, 6, 3, 60)
        self.rejects(c, y2=-1)
        self.rejects(uid, profile="")
        self.d.revise(b, z2=120)
        self.d.revise(uid, rail_scale="Lateral", guide_spine=True, source=spine)
        self.point(uid, 4.5, 1, 60)
        self.rejects(b, z2=45)

    def test_offsets_through_holes_and_gapped_chains(self):
        circle = self.make("curve_circle", radius=5)
        strip = self.make("curve_line", x2=8, z2=0)
        hole = self.make("sketch", elements=[dict(type="circle", diameter=10),
                                              dict(type="circle", x=2, diameter=2)])
        gap = self.make("sketch", elements=[
            dict(type="polyline", closed=False, points=[[0, 0], [10, 0]]),
            dict(type="polyline", closed=False, points=[[10.005, 0], [40, 0]])])
        uid = self.make("sweep", section=circle, guide=self.g, placement="On guide",
                        first_offset="2 mm", second_offset="1 mm")
        self.assertAlmostEqual(self.shape(uid).Volume, 13 * pi * 60, delta=.01)
        self.d.revise(uid, second_offset=-1)
        self.assertAlmostEqual(self.shape(uid).Volume, 33 * pi * 60, delta=.01)
        self.rejects(uid, second_offset=2)
        self.d.revise(uid, section=strip)
        self.assertAlmostEqual(self.shape(uid).Volume, 8 * 60 * 3, delta=.01)
        self.d.revise(uid, section=hole, first_offset=0, second_offset=0)
        self.assertAlmostEqual(self.shape(uid).Volume, 24 * pi * 60, delta=.01)
        self.assertFalse(self.shape(uid).isInside(Vector(2, 0, 30), 1e-6, False))
        self.assertTrue(self.shape(uid).isInside(Vector(0, 0, 30), 1e-6, False))
        self.rejects(uid, guide=gap, chaining_tolerance="0.001 mm")
        self.d.revise(uid, guide=gap, chaining_tolerance="0.01 mm", distance_tolerance="0.01 mm")
        self.assertAlmostEqual(self.shape(uid).Volume, 24 * pi * 40, delta=.01)
        self.rejects(uid, distance_tolerance="0.001 mm")
        self.rejects(uid, chaining_tolerance=-1)
        self.assertAlmostEqual(self.shape(gap).Length, 39.995, places=6)

    def test_degree_tolerance_auto_fit_and_preserve_shape(self):
        curve = self.make("curve_arc", radius=10, start=0, end=90)
        elbow = self.make("sketch", elements=[dict(type="polyline", closed=False,
                                                    points=[[0, 0], [6, 0], [6, 6]])])
        uid = self.sweep(sections=[curve], section_rebuild="Auto fit",
                         section_degree=5, section_segments=12, output="Sheet",
                         angle_tolerance="0.05 deg", distance_tolerance="0.001 mm")
        self.assertAlmostEqual(self.shape(uid).Area, 300 * pi, delta=.15)
        self.rejects(uid, section_degree=3, section_segments=1)
        self.d.revise(uid, section_rebuild="Degree and tolerance", section_degree=3,
                      section_segments=1)
        self.assertAlmostEqual(self.shape(uid).Area, 300 * pi, delta=.15)
        self.d.revise(uid, sections=[elbow], section_rebuild="None",
                      section_alignment="Parameter", preserve_shape=True)
        self.assertEqual(len(self.shape(uid).Faces), 2)
        self.d.revise(uid, preserve_shape=False, distance_tolerance="0.2 mm")
        self.assertEqual(len(self.shape(uid).Faces), 1)
        self.assertLess(self.shape(uid).Area, 720)
        self.rejects(uid, distance_tolerance="0.00001 mm")

    def test_spatial_spline_profile_fit_and_native_reopen(self):
        spline = self.make("studio_spline", points=[
            [0, 0, 0], [25, 4, 2], [50, 5, 6], [75, 2, 8], [100, 0, 9]])
        ends = [self.make("curve_circle", radius=2) for _ in range(2)]
        uid = self.sweep(sections=ends, guides=[spline], section_alignment="Parameter",
                         interpolation_method="Cubic", distance_tolerance="0.0005 mm",
                         angle_tolerance="0.05 deg")
        shape = self.shape(uid)
        expected = 4 * pi * self.shape(spline).Length
        self.assertAlmostEqual(shape.Volume, expected, delta=.025)
        shell = Part.makeCompound([face for face in shape.Faces if not isinstance(face.Surface, Part.Plane)])
        for p in self.shape(spline).discretize(Number=17)[1:-1]:
            self.assertAlmostEqual(shell.distToShape(Part.Vertex(p))[0], 2, delta=.0005)
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"curved-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        self.d.host.saveCopy(str(path))
        fresh = Document.open(path)
        self.addCleanup(fresh.close)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, expected, delta=.025)
        fresh.revise(spline, points=[[0, 0, 0], [32, 3, 7], [72, 0, 10]])
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume,
                               4 * pi * fresh.active.shapes[spline].Length, delta=.025)

    def test_explicit_section_limit_with_real_sheet(self):
        from modeling.sweep.sweep_options import build

        names = [f"row{i}" for i in range(151)]
        shapes = {name: Part.makeLine(Vector(), Vector(2, 0, 0)) for name in names}
        shapes["guide"] = self.shape(self.g)
        args = dict(sections=names[:150], guides=["guide"], placement="On guide",
                    output="Sheet", interpolation_method="Cubic", section_alignment="Parameter")
        sheet = build("swept", args, self.d.result.quantities, {}, shapes)
        self.assertAlmostEqual(sheet.Area, 120, places=5)
        self.assertTrue(sheet.isValid())
        with self.assertRaisesRegex(ValueError, "150"):
            build("swept", dict(args, sections=names), self.d.result.quantities, {}, shapes)

    def test_single_guide_segment_split_and_continuous_output(self):
        line = self.make("curve_line", x=30, y=-20, x2=30, y2=0, z2=0)
        arc = self.make("curve_arc", radius=30, start=0, end=90)
        path = self.make("composite", sections=[line, arc])
        profile = self.make("curve_line", y=-2, y2=2, z2=0)
        uid = self.sweep(sections=[profile], guides=[path], split_output=False, output="Sheet",
                         section_alignment="Parameter", distance_tolerance="0.001 mm",
                         angle_tolerance="0.1 deg")
        self.assertAlmostEqual(self.shape(uid).Area, 4 * (20 + 15 * pi), delta=.02)
        self.assertEqual(len(self.shape(uid).Faces), 1)
        self.d.revise(uid, split_output=True)
        self.assertEqual(len(self.shape(uid).Faces), 2)
        self.assertAlmostEqual(min(f.Area for f in self.shape(uid).Faces), 80, delta=.01)
        self.point(uid, 30, 0, 2)
        self.point(uid, 0, 30, 2)

    def test_in_place_linear_interpolation_and_closed_guide_origin(self):
        lower = self.make("curve_circle", radius=2)
        upper = self.make("curve_circle", radius=4, z=60)
        first = self.make("curve_arc", radius=20, start=0, end=180)
        second = self.make("curve_arc", radius=20, start=180, end=360)
        loop = self.make("composite", sections=[first, second])
        uid = self.sweep(sections=[lower, upper], placement="In place",
                         interpolation_method="Linear", section_alignment="Parameter")
        self.assertAlmostEqual(self.shape(uid).Volume, 560 * pi, delta=.005)
        self.d.revise(uid, sections=[lower], guides=[loop], placement="On guide",
                      interpolation_method="Automatic", section_alignment="Automatic",
                      guide_origins={loop: 2})
        self.assertAlmostEqual(self.shape(uid).Volume, 160 * pi**2, delta=.01)
        self.rejects(uid, guide_origins={loop: 3})

    def test_three_rail_volume_reopens_and_exchanges(self):
        b = self.make("curve_line", x=3, x2=6, z2=60)
        c = self.make("curve_line", y=1, y2=3, z2=60)
        uid = self.sweep(guides=[self.g, b, c])
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"rail-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        self.d.host.saveCopy(str(path))
        self.d.close()
        doc = Document.open(path)
        self.addCleanup(doc.close)
        self.assertAlmostEqual(doc.active.shapes[uid].Volume, 2280, delta=.01)
        doc.revise(c, y2=2)
        self.assertAlmostEqual(doc.active.shapes[uid].Volume, 1680, delta=.01)
        destination = path.with_suffix(".step")
        self.addCleanup(destination.unlink, missing_ok=True)
        # Isolate the kernel's single-solid round trip from assembly exchange.
        doc.active.shapes[uid].exportStep(str(destination))
        shape = Part.read(str(destination))
        self.assertEqual(len(shape.Solids), 1)
        self.assertTrue(shape.isValid())
        self.assertAlmostEqual(shape.Volume, 1680, delta=.01)
