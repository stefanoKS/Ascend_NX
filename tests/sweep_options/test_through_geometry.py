"""Measure the native result of each through construction, including failed edits."""

from math import pi
import os
from pathlib import Path
from uuid import uuid4

import Part
from core.model import Document
from tests.accept_curves.actions import NativeCase, distance


class ThroughGeometry(NativeCase):
    def reject(self, uid, **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.change(uid, **changes)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def reopen(self, uid, check):
        file = Path(os.environ["FREECAD_USER_HOME"]) / (uuid4().hex + ".FCStd")
        try:
            self.d.host.saveCopy(str(file))
            opened = Document.open(file)
            try:
                check(opened.active.shapes[uid])
                self.assertEqual(opened.state(), self.d.state())
            finally:
                opened.close()
        finally:
            file.unlink(missing_ok=True)

    def lines(self):
        return [self.line((0, y, z), (20, y, z)) for y, z in ((0, 0), (10, 4), (20, 0))]

    def grid(self):
        return dict(sections=[self.line((0, y, 0), (20, y, 0)) for y in (0, 10, 20)],
                    guides=[self.line((x, 0, 0), (x, 20, 0)) for x in (0, 10, 20)])

    def test_point_end_associative_cone(self):
        tip = self.d.add("point", "Apex", xyz=(0, 0, 30))
        ring = self.new("curve_circle", radius=10)
        uid = self.new("through_curves", sections=[ring], end_ref=tip, output="Solid")
        self.assertAlmostEqual(self.shape(uid).Volume, 1000*pi, places=4)
        self.reject(uid, closed_v=True)
        self.reject(uid, end_ref="missing")
        self.change(tip, xyz=(0,0,15))
        self.assertAlmostEqual(self.shape(uid).Volume, 500*pi, places=4)
        self.reopen(uid, lambda shape: self.assertAlmostEqual(shape.Volume, 500*pi, places=4))
        self.d.undo()
        self.assertAlmostEqual(self.shape(uid).Volume, 1000*pi, places=4)

    def test_aligned_loft_and_rebuild(self):
        rows = self.lines()
        uid = self.new("through_curves", sections=rows, section_match="Distance", count=4)
        self.assertEqual(len(self.shape(uid).Faces), 4)
        self.reject(uid, axis="ABS.Y")
        self.change(uid, section_match="By points", align_points={k:"25, 75" for k in rows})
        self.assertEqual(len(self.shape(uid).Faces), 3)
        self.reject(uid, align_points={k:"75,25" for k in rows})
        self.change(uid, section_match="Segments", u_rebuild="Manual", u_degree=4,
                    u_segments=2, v_rebuild="Keep parameterization", v_degree=5)
        def check(shape):
            s = shape.Faces[0].Surface
            self.assertEqual((s.UDegree, s.VDegree, s.NbUPoles), (4,5,6))
            self.assertLess(distance(shape, (10,10,4)), 1e-6)
        self.reopen(uid, check)
        self.reject(uid, u_segments=0)
        self.reject(uid, v_degree=1)
        self.reject(uid, v_rebuild="Manual", v_degree=1, v_segments=1)
        self.change(uid, u_rebuild="Advanced", u_segments=2, u_degree=3)
        self.assertEqual(self.shape(uid).Faces[0].Surface.NbUPoles, 4)

    def test_constrained_flow_and_patch_count(self):
        rows = self.lines()
        uid = self.new("through_curves", sections=rows, start_plane="ABS.XY",
                       start_continuity="G2", end_plane="ABS.XY", end_continuity="G1")
        s = self.shape(uid).Faces[0].Surface
        self.assertAlmostEqual(s.getDN(.5,0,0,1).z, 0)
        self.assertAlmostEqual(s.getDN(.5,0,0,2).z, 0)
        self.assertAlmostEqual(s.getDN(.5,1,0,1).z, 0)
        self.assertLess(distance(self.shape(uid), (10,10,4)), 1e-6)
        self.reject(uid, start_plane="ABS.YZ")
        self.reject(uid, ruled=True)
        self.reject(uid, flow="Vector", axis2="ABS.Z")
        self.change(uid, flow="Perpendicular", patch_type="Multiple")
        self.assertEqual(len(self.shape(uid).Faces), 2)

    def test_analytic_and_spline_loft(self):
        rows = [self.new("curve_circle", radius=r, z=z) for r,z in [(10,0),(5,20)]]
        uid = self.new("through_curves", sections=rows, construction="Simple")
        self.assertIsInstance(self.shape(uid).Faces[0].Surface, Part.Cone)
        self.reject(uid, u_rebuild="Manual")
        other = self.new("through_curves", sections=self.lines(), construction="Spline points")
        self.assertLess(distance(self.shape(other), (9,10,4)), 1e-6)
        self.reject(other, sample_count=2)

    def test_solid_wrapped_mesh_and_point(self):
        rows = [self.new("curve_circle", radius=10, z=z) for z in (0,20)]
        rails = [self.line((x,y,0), (x,y,20)) for x,y in ((10,0),(0,10),(-10,0),(0,-10))]
        uid = self.new("curve_mesh", sections=rows, guides=rails, output="Solid")
        def check(shape):
            self.assertEqual(len(shape.Solids), 1)
            self.assertAlmostEqual(shape.Volume, 2000*pi, delta=.001)
        self.reopen(uid, check)
        self.reject(uid, guides=[rails[1],rails[0],*rails[2:]])
        self.change(uid, output="Sheet", wrap_rings=True)
        self.assertFalse(self.shape(uid).Solids)
        self.assertAlmostEqual(self.shape(uid).Area, 400*pi, delta=.001)
        apex = self.d.add("point", "Tip", xyz=(10,20,0))
        row = self.line((0,0,0),(20,0,0))
        sides = [self.line((x,0,0),(10,20,0)) for x in (0,20)]
        other = self.new("curve_mesh", sections=[row], guides=sides, end_ref=apex)
        self.assertAlmostEqual(self.shape(other).Area, 200)
        self.reject(other, end_ref="ABS.O")

    def test_mesh_simple_rebuild_and_template(self):
        grid = self.grid()
        uid = self.new("curve_mesh", **grid, construction="Simple")
        self.assertIsInstance(self.shape(uid).Faces[0].Surface, Part.Plane)
        self.assertAlmostEqual(self.shape(uid).Area, 400)
        self.change(uid, construction="Spline points")
        self.assertEqual(len(self.shape(uid).Faces), 4)
        self.assertIsInstance(self.shape(uid).Faces[0].Surface, Part.BSplineSurface)
        self.change(uid, construction="Normal", mesh_method="Fitted network", u_rebuild="Template",
                    source=grid["sections"][0], v_rebuild="Manual", v_degree=5, v_segments=2)
        def check(shape):
            s = shape.Faces[0].Surface
            self.assertEqual((s.UDegree,s.VDegree,s.NbVPoles),(1,5,7))
            self.assertAlmostEqual(shape.Area,400)
        self.reopen(uid, check)
        self.reject(uid, source="gone")
        self.reject(uid, output="Solid")
        self.reject(uid, v_degree=10)

    def test_projection_parameter_spine_angle_and_developability(self):
        rows = [self.line((0,y,0), (20,y,0)) for y in (10,20)]
        spine = self.line((0,15,0),(20,15,0))
        uid = self.new("through_curves", sections=rows, section_match="Parameter", count=3)
        self.assertEqual(len(self.shape(uid).Faces), 3)
        self.change(uid, section_match="Spine curve", path=spine, count=2)
        self.assertEqual(len(self.shape(uid).Faces), 2)
        self.reject(uid, path="")
        self.change(uid, section_match="Angle", axis="ABS.Z")
        # The half-angle locations are distinct from half the length.
        self.assertLess(min(abs(v.Point.x-10*(5**.5-1)/2)
                            for v in self.shape(uid).Vertexes if abs(v.Point.y-10)<1e-6), 1e-5)
        self.change(uid, section_match="Developable", ruled=True)
        self.assertAlmostEqual(self.shape(uid).Area, 200)
        self.reject(rows[1], z2=5)
        self.reject(uid, ruled=False)

    def test_closed_v_segmented_corner_and_spline_points(self):
        rows = [self.line((x,y,0),(x,y,10)) for x,y in ((0,0),(30,0),(30,10),(0,10))]
        uid = self.new("through_curves", sections=rows, section_match="Parameter",
                       count=2, closed_v=True, ruled=True)
        self.assertAlmostEqual(self.shape(uid).Area,800)
        self.assertEqual(len(self.shape(uid).Faces),8)
        self.reject(uid, sections=rows[:2])
        self.change(uid, ruled=False)
        self.assertGreater(self.shape(uid).Area,800)
        profiles = [self.new("sketch", elements=[dict(type="polyline",
                    points=[[0,0],[10,0],[10,10]], closed=False)],plane_dz=z) for z in (0,10)]
        shape = self.new("through_curves", sections=profiles, preserve_shape=True,
                         patch_type="Match string")
        self.assertEqual(len(self.shape(shape).Faces),2)
        self.change(shape, patch_type="Single", section_match="Parameter")
        self.assertEqual(len(self.shape(shape).Faces), 2)
        self.reject(shape, v_rebuild="Manual")
        splines = [self.new("studio_spline", points=[[0,y,0],[10,y,5],[20,y,0],[25,y,1],[30,y,0]])
                   for y in (0,10)]
        other = self.new("through_curves", sections=splines, section_match="Spline points")
        self.assertLess(distance(self.shape(other), (10,0,5)), 1e-5)
        self.reject(other, sections=rows[:2])

    def test_tolerance_limits_change_acceptance(self):
        uid = self.new("through_curves", sections=self.lines(), v_rebuild="Manual",
                       v_degree=1, v_segments=1, position_tolerance=5, tangent_tolerance="90 deg",
                       curvature_tolerance=1)
        self.assertAlmostEqual(self.shape(uid).Area,400)
        self.reject(uid, position_tolerance=1)
        self.reject(uid, tangent_tolerance="5 deg")
        self.reject(uid, curvature_tolerance=.001)
        self.reject(uid, tangent_tolerance="0 deg")

    def test_mesh_spine_changes_station_placement(self):
        rows = [self.line((0,y,0),(20,y,0)) for y in (0,5,20)]
        cols = [self.line((x,0,0),(x,20,0)) for x in (0,20)]
        spine = self.line((10,0,0),(10,20,0))
        uid = self.new("curve_mesh", sections=rows, guides=cols, mesh_method="Fitted network",
                       mesh_spacing="Uniform")
        self.assertAlmostEqual(self.shape(uid).Faces[0].Surface.value(.5,.5).y,5)
        self.change(uid, path=spine)
        self.assertAlmostEqual(self.shape(uid).Faces[0].Surface.value(.5,.5).y,10)
        self.reject(spine, x2=11)
        self.reopen(uid, lambda s:self.assertAlmostEqual(s.Faces[0].Surface.value(.5,.25).y,5))

    def test_mesh_plane_curvature_and_quintic_g3(self):
        rows = [self.line((0,y,z),(20,y,z)) for y,z in [(0,0),(30,10)]]
        cols = [self.new("studio_spline", method="By poles", degree=3,
                         points=[[x,0,0],[x,10,0],[x,20,10],[x,30,10]]) for x in (0,20)]
        uid = self.new("curve_mesh", sections=rows, guides=cols, mesh_method="Fitted network",
                       start_plane="ABS.XY", start_continuity="G1")
        s = self.shape(uid).Faces[0].Surface
        self.assertGreater(abs(s.getDN(.5,0,0,2).z), 1.)
        self.change(uid, start_continuity="G2")
        self.assertAlmostEqual(self.shape(uid).Faces[0].Surface.getDN(.5,0,0,2).z, 0., places=6)
        self.reject(uid, start_continuity="G3")
        self.change(uid, start_continuity="G3", mesh_order="Quintic")
        self.assertAlmostEqual(self.shape(uid).Faces[0].Surface.getDN(.5,0,0,3).z, 0., places=5)

    def test_one_end_vector_keep_inputs_and_template_parent(self):
        rows = self.lines()
        sample = self.new("studio_spline", method="By poles", degree=3,
                          points=[[0,0,1],[4,0,2],[9,0,0],[14,0,4],[20,0,0]])
        uid = self.new("through_curves", sections=rows, start_continuity="G3",
                       start_plane="ABS.XY", flow="Vector", axis2="ABS.Y", keep_inputs=True)
        self.assertTrue(set(rows) <= self.d.active.outputs.keys())
        s = self.shape(uid).Faces[0].Surface
        for k in range(1,4):
            self.assertAlmostEqual(s.getDN(.3,0,0,k).z,0.,places=5)
        self.change(uid, start_continuity="G0", start_plane="", flow="Isoparametric",
                    keep_inputs=False, construction="Simple", u_rebuild="Template", source=sample)
        self.assertFalse(set(rows) & self.d.active.outputs.keys())
        self.assertEqual(self.shape(uid).Faces[0].Surface.NbUPoles,5)
        self.change(sample,points=[[0,0,1],[4,0,2],[9,0,0],[20,0,0]])
        self.assertEqual(self.shape(uid).Faces[0].Surface.NbUPoles,4)

    def test_mesh_named_degree_and_reverse_ring_direction(self):
        grid = self.grid()
        self.d.parameter("Order", "scalar", "3")
        uid = self.new("curve_mesh", **grid, mesh_method="Fitted network",
                       u_rebuild="Manual", u_degree="Order", u_segments=2)
        self.assertEqual(self.shape(uid).Faces[0].Surface.UDegree,3)
        self.d.parameter("Order", "scalar", "5")
        self.assertEqual(self.shape(uid).Faces[0].Surface.UDegree,5)
        self.reopen(uid, lambda shape:self.assertEqual(shape.Faces[0].Surface.UDegree,5))
        rings = [self.new("curve_circle", radius=5,z=z) for z in (5,25)]
        rails = [self.line((x,y,25),(x,y,5)) for x,y in ((5,0),(0,-5),(-5,0),(0,5))]
        wrapped = self.new("curve_mesh", sections=rails, guides=rings,
                           mesh_body="Solid", output="Solid", auto_orient=True)
        self.assertAlmostEqual(self.shape(wrapped).Volume, 500*pi, delta=.001)
        self.reject(wrapped, auto_orient=False)

    def test_single_v_span_normals_and_degree_tolerance(self):
        rows = [self.line((0,y,z),(20,y,z)) for y,z in [(0,0),(5,3),(10,4),(15,3),(20,0)]]
        uid = self.new("through_curves", sections=rows, patch_type="Single")
        s = self.shape(uid).Faces[0].Surface
        self.assertEqual((s.VDegree, s.NbVKnots), (4, 2))
        self.reject(uid, closed_v=True)
        self.change(uid, patch_type="Automatic", section_match="Segments", normal_to_ends=True)
        s = self.shape(uid).Faces[0].Surface
        tangent = s.getDN(.5,0,0,1)
        self.assertAlmostEqual(tangent.x,0)
        self.assertAlmostEqual(tangent.z/tangent.y,3/5)
        self.change(uid, normal_to_ends=False, v_rebuild="Degree and Tolerance", v_degree=5)
        self.assertEqual(self.shape(uid).Faces[0].Surface.VDegree,5)
        self.reject(uid, v_degree=0)

    def test_legacy_mesh_defaults_to_sheet_and_explicit_solid_rejects_open_rows(self):
        uid = self.new("curve_mesh", **self.grid(), auto_orient=True)
        self.assertFalse(self.shape(uid).Solids)
        self.assertAlmostEqual(self.shape(uid).Area,400)
        self.reject(uid, output="Solid")
        self.reopen(uid, lambda shape:self.assertFalse(shape.Solids))

    def test_flow_uses_adjacent_support_edges(self):
        block = self.new("block", length=20, width=10, height=5)
        rows = [self.line((0,0,5),(20,0,5)),self.line((4,30,12),(24,30,12))]
        uid = self.new("through_curves", sections=rows, start_plane=block+".Top",
                       start_continuity="G1")
        def tangent():
            return self.shape(uid).Faces[0].Surface.getDN(.5,0,0,1)
        self.assertGreater(tangent().x, 1)
        for mode in ("Isoparametric", "Perpendicular", "Adjacent edges"):
            self.change(uid, flow=mode)
            self.assertAlmostEqual(tangent().x,0)
            self.assertAlmostEqual(tangent().z,0)
            self.assertGreater(tangent().y,1)
        self.reject(block, length=23)
