"""Measure the generated BREP, persistent station names and actual history edits."""

from math import asinh, hypot, pi, sqrt, tau
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.cad_values import bounds, center_of_mass
from core.design import packed_shape
from core.model import Document
from modeling.detail.pattern_spacing import HELIX


class Patterns(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)
        self.seed = self.add("block", x=8, y=-1, z=-1, length=4, width=2, height=2)

    def add(self, op, **args):
        return self.d.create(op, f"{op} {self.d.depth}", **args)

    def shape(self, shape):
        return self.add("imported", brep=packed_shape(shape))

    def body(self, **args):
        return self.add("body_pattern", target=self.seed, **args)

    def centers(self, uid, doc=None):
        shape = (doc or self.d).active.shapes[uid]
        self.assertTrue(shape.isValid())
        return [tuple(round(x, 6) for x in center_of_mass(s)) for s in shape.Solids]

    def invalid(self, uid, **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **changes)
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_three_spacing_pairs_in_two_directions(self):
        uid = self.body(count=4, pitch=8, count2=2, pitch2=10)
        initial = self.centers(uid)
        self.assertEqual(initial, [(x,y,0) for y in (0,10) for x in (10,18,26,34)])
        self.d.revise(uid, spacing="Span", span=24, spacing2="Span", span2=10)
        self.assertEqual(self.centers(uid), initial)
        self.d.revise(uid, spacing="Pitch and Span", span=26, spacing2="Pitch and Span",
                      span2=12, count=99, count2=99)
        self.assertEqual(self.centers(uid), initial)
        self.d.revise(uid, reverse=True, reverse2=True)
        self.assertEqual(self.centers(uid)[-1], (-14, -10, 0))
        for change in (dict(pitch=0), dict(span=-8), dict(span=2), dict(span2=5000),
                       dict(axis2="ABS.X"), dict(pitch2=0)):
            self.invalid(uid, **change)

    def test_circular_seam_sector_and_rings(self):
        uid = self.body(layout="Circular", axis="ABS.Z", count=4, angle=90)
        expect = [(10,0,0), (0,10,0), (-10,0,0), (0,-10,0)]
        self.assertEqual(self.centers(uid), expect)
        for space, angle in (("Span",270), ("Span",360), ("Pitch and Span",360)):
            self.d.revise(uid, spacing=space, sweep_angle=angle)
            self.assertEqual(self.centers(uid), expect)
        self.d.revise(uid, spacing2="Pitch and Span", pitch2=5, span2=10)
        self.assertEqual(self.centers(uid)[::4], [(10,0,0), (15,0,0), (20,0,0)])
        self.d.revise(uid, stagger=True)
        self.assertEqual(self.centers(uid)[4], (round(15/sqrt(2),6),)*2+(0,))
        self.invalid(uid, angle=0)
        self.invalid(uid, reverse2=True)

    def test_pitch_lists_points_and_active_references(self):
        p = self.d.add("point", "First", xyz=(20,0,0))
        q = self.d.add("point", "Second", xyz=(33,0,0))
        uid = self.body(spacing="List", count=6, pitches="10, 5")
        self.assertEqual([x for x,_,_ in self.centers(uid)], [10,20,25,35,40,50])
        self.invalid(uid, pitches="10,0")
        self.d.revise(uid, spacing="Points", point_refs=[p,q])
        self.assertEqual(self.centers(uid), [(10,0,0),(20,0,0),(33,0,0)])
        self.d.edit(p, xyz=(23,0,0))
        self.assertEqual(self.centers(uid)[1], (23,0,0))
        self.d.revise(uid, layout="Circular", axis="ABS.Z", spacing="List", count=4,
                      point_refs=[], pitches="90 deg, 30 deg")
        self.assertEqual(self.centers(uid)[2], (-5,round(sqrt(75),6),0))

    def test_along_percent_point_second_path_and_normal(self):
        path = self.shape(Part.makeLine(Vector(), Vector(60,0,0)))
        other = self.shape(Part.makeLine(Vector(), Vector(0,0,30)))
        point = self.d.add("point", "Station", xyz=(17,0,0))
        p = self.body(layout="Along Curve", axis="ABS.Z", path=path, spacing="Pitch and Span",
                      location="Percent", pitch=20, span=80, count2=2, pitch2=9,
                      second_path=True, other=other, orientation="Normal to Path")
        self.assertEqual(self.centers(p), [(x,0,z) for z in (0,9) for x in (10,22,34,46,58)])
        self.invalid(p, pitch2=40)
        self.invalid(p, span=120)
        self.d.revise(p, spacing="Points", point_refs=[point])
        self.assertEqual(self.centers(p)[-1], (27,0,9))
        self.d.revise(p, reverse=True)
        self.assertEqual(self.centers(p)[1], (-33,0,0))
        self.d.revise(p, spacing="Span", span=50, count=3, point_refs=[], reverse=False)
        self.assertEqual(self.centers(p)[2], (40,0,0))

    def test_all_helix_dimensions_and_arc_length_spiral(self):
        p = self.body(layout="Helix", axis="ABS.Z", count=5, angle=90, step_height=2,
                      rise=8, turns=1, helix_span=8)
        for method in HELIX:
            self.d.revise(p, helix_method=method)
            self.assertEqual(self.centers(p), [(10,0,0),(0,10,2),(-10,0,4),(0,-10,6),(10,0,8)])
        self.invalid(p, helix_span=-1)
        self.d.revise(p, layout="Spiral", spiral_method="Turns", path_pitch=15, radial_pitch=10)
        centers = self.centers(p)
        self.assertEqual(len(centers),7)
        rate = 10 / tau
        def primitive(r):
            return (r*hypot(r,rate)+rate**2*asinh(r/rate))/(2*rate)
        for i, (x,y,z) in enumerate(centers):
            self.assertAlmostEqual(primitive(hypot(x,y))-primitive(10), 15*i, 4)
        self.d.revise(p, spiral_method="Total angle", sweep_angle=360)
        self.assertEqual(self.centers(p), centers)
        self.invalid(p, radial_pitch=-12)

    def test_polygon_side_and_rings(self):
        p = self.body(layout="Polygon", axis="ABS.Z", count=4, side_method="Pitch", side_pitch=6)
        coords = self.centers(p)
        self.assertEqual(len(coords), 12)
        self.assertAlmostEqual(hypot(coords[1][0]-10,coords[1][1]), 6, 5)
        self.invalid(p, side_pitch=20)
        self.d.revise(p, side_method="Count", per_side=2, count2=2, pitch2=8)
        self.assertEqual(self.centers(p)[8], (18,0,0))

    def test_general_and_reference_propagate_csys_edit(self):
        csys = self.d.add("csys", "Quarter", offset=(0,20,0), angles=(0,0,90))
        ref = self.body(layout="General", point_refs=[csys], orientation="Follow")
        self.assertEqual(self.centers(ref)[1], (0,20,0))
        self.assertAlmostEqual(bounds(self.d.active.shapes[ref].Solids[1]).YLength,4)
        another = self.add("block", x=13,y=-1,z=-1,length=4,width=2,height=2)
        p = self.add("geometry_pattern", targets=[another], layout="Reference", source=ref)
        self.assertEqual(self.centers(p)[1], (0,25,0))
        self.d.edit(csys, offset=(0,24,0))
        self.assertEqual(self.centers(p)[1], (0,29,0))
        self.d.revise(ref, orientation="Fixed")
        self.assertEqual(self.centers(p)[1], (5,24,0))
        self.invalid(p, source=another)

    def test_seed_coordinates_orientation_and_offset(self):
        dst = self.d.add("csys", "Clock", angles=(0,0,90))
        p = self.body(layout="Circular", axis="ABS.Z", count=2, angle=90, orientation="Fixed",
                      located=True, ref_x=8, ref_y=0, ref_z=0)
        self.assertEqual(self.centers(p)[1], (2,8,0))
        self.d.revise(p, orientation="CSYS to CSYS", frame="ABS", destination=dst)
        self.assertEqual(self.centers(p)[1], (0,10,0))
        self.d.revise(p, overrides=[[2, 3, 4, 5, 90]])
        self.assertEqual(self.centers(p)[1], (1,12,5))

    def test_clipping_projection_margin_and_reference_point(self):
        support = self.shape(Part.makePlane(50,50, Vector(-25,-25,4)))
        exclusion = self.shape(Part.makeCircle(1,Vector(20,0,0)))
        p = self.body(count=6, pitch=5, boundary="Face", other=support, follow_face=True,
                      projection="Pattern normal")
        self.assertEqual(self.centers(p), [(10,0,0),(15,0,4),(20,0,4),(25,0,4)])
        self.d.revise(p, margin=1, tool=exclusion, projection="Vector", direction="ABS.Z")
        self.assertEqual(self.centers(p), [(10,0,0),(15,0,4)])
        self.d.revise(p, boundary="Exclude", other=exclusion, tool="", follow_face=False, margin=0)
        self.assertNotIn((20,0,0), self.centers(p))
        self.d.revise(p, boundary="Curve", located=True, ref_x=15, ref_y=0, ref_z=0)
        self.assertEqual(self.centers(p), [(10,0,0),(15,0,0)])
        self.invalid(p, margin=2)
        self.invalid(p, other=support)

    def test_fill_and_perimeter_stagger(self):
        sheet = self.shape(Part.makePlane(24,24,Vector(-2,-12,0)))
        p = self.body(boundary="Face", other=sheet, simplified=True, pitch=10)
        self.assertEqual(len(self.centers(p)),9)
        self.d.revise(p, grid="Triangle")
        self.assertEqual(len(self.centers(p)),7)
        self.d.revise(p, grid="Diamond")
        self.assertEqual(len(self.centers(p)),5)
        self.d.revise(p, grid="Square", rotation_angle=45)
        self.assertEqual(len(self.centers(p)),5)
        self.d.revise(p, simplified=False, boundary="None", count=4, count2=3,
                      frame_only=True, stagger_columns=True)
        self.assertEqual(len(self.centers(p)),10)
        self.assertEqual(self.centers(p)[1],(20,10,0))

    def test_outward_fill_stops_at_boundary_and_rebuilds(self):
        limit = self.shape(Part.makeCircle(22))
        p = self.body(layout="Circular", axis="ABS.Z", count=4, spacing="Fill",
                      simplified=True, boundary="Curve", other=limit, pitch2=5)
        self.assertEqual(self.centers(p)[::4], [(10,0,0),(15,0,0),(20,0,0)])
        self.d.revise(p, layout="Polygon", count=6)
        self.assertEqual(len(self.centers(p)), 18)
        self.d.revise(limit, brep=packed_shape(Part.makeCircle(17)))
        self.assertEqual(len(self.centers(p)), 12)
        self.d.revise(p, layout="Spiral", radial_pitch=8, path_pitch=10)
        radii = [hypot(x,y) for x,y,_ in self.centers(p)]
        self.assertGreater(len(radii), 5)
        self.assertLessEqual(max(radii), 17)
        self.invalid(p, radial_pitch=0)

    def test_feature_increment_diameter_depth_and_rollback(self):
        plate = self.add("block", length=70, width=20, height=10)
        hole = self.add("hole", target=plate, x=10, y=10, diameter=4, through=False, depth=5)
        p = self.add("pattern", target=hole, spacing="Pitch and Span", pitch=20, span=40,
                     vary="Diameter", increment=1, variances=[[3,8]])
        self.assertAlmostEqual(self.d.active.shapes[p].Volume,14000-pi*5*(16+25+64)/4,5)
        self.invalid(p, variances=[[2,0]])
        self.invalid(p, variances=[[4,7]])
        self.d.revise(p, vary="Depth", increment=-1, variances=[[3,2]])
        self.assertAlmostEqual(self.d.active.shapes[p].Volume,14000-pi*4*(5+4+2),5)
        self.d.undo()
        self.assertAlmostEqual(self.d.active.shapes[p].Volume,14000-pi*5*(16+25+64)/4,5)

    def test_delete_restore_scale_and_undo(self):
        p = self.body(count=5,pitch=10,vary="Scale",increment=0.25,variances=[[3,2]],
                      deleted="4",skip="2")
        self.assertEqual(self.centers(p),[(10,0,0),(30,0,0),(50,0,0)])
        self.assertAlmostEqual(self.d.active.shapes[p].Volume,16*(1+8+8))
        self.invalid(p, deleted="2")
        self.invalid(p, variances=[[3,-1]])
        self.d.revise(p, deleted="",skip="")
        self.assertEqual(len(self.centers(p)),5)
        self.d.undo()
        self.assertEqual(len(self.centers(p)),3)

    def test_native_reopen_and_parameter_rebuild(self):
        d = self.d
        d.parameter("Step", "length", "10 mm")
        p = self.body(spacing="Pitch and Span", pitch="Step", span=30, vary="Scale",
                      variances=[[2,1.5]], overrides=[[3,0,0,5,0]])
        other = self.add("geometry_pattern", targets=[self.seed], layout="Reference", source=p)
        plate = self.add("block", length=60, width=20, height=10)
        hole = self.add("hole", target=plate, x=8, y=10, diameter=4)
        holes = self.add("pattern", target=hole, pitch=15, count=4, vary="Diameter", increment=1)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Patterns.FCStd"
            d.save(path)
            fresh = Document.open(path)
            try:
                self.assertEqual(self.centers(p, fresh),self.centers(p))
                self.assertEqual(self.centers(other, fresh),self.centers(other))
                self.assertAlmostEqual(fresh.active.shapes[holes].Volume,12000-10*pi*(16+25+36+49)/4)
                fresh.parameter("Step","length","12 mm")
                self.assertEqual(self.centers(other, fresh)[-1],(34,0,5))
                fresh.undo()
                self.assertEqual(self.centers(other, fresh),self.centers(other))
            finally:
                fresh.close()
