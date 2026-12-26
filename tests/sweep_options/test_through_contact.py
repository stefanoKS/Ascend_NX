"""Synthetic support surfaces and real modeless Through command interactions."""

from math import pi, cos, sin

import Part
from FreeCAD import Vector
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.frames import along
from modeling.loft.through_contact import reference
from tests.accept_curves.actions import NativeCase, distance
from tests.command_windows.test_host import WindowCase
from . import test_through_geometry as geometry
from . import test_through_ui as windows


class Contact(NativeCase):
    reopen = geometry.ThroughGeometry.reopen
    reject = geometry.ThroughGeometry.reject

    def grid(self):
        rows = [self.line((10, y, 0), (10, y, 20)) for y in (0, 5, 10)]
        cols = [self.line((10, 0, z), (10, 10, z)) for z in (0, 10, 20)]
        return rows, cols

    def cylinder(self, **fields):
        uid = self.new("cylinder", diameter=20, height=20, **fields)
        return uid, reference(uid, self.shape(uid), "Face1")

    def check_cylinder(self, shape, radius, *, cross=False, end=0):
        s = shape.Faces[0].Surface
        for t in (0, .137, .39, .515, .821, 1):
            u, v = (end, t) if cross else (t, end)
            self.assertAlmostEqual(abs(s.normal(u, v).x), 1, places=8)
            rate = s.getDN(u, v, int(cross), int(not cross))
            accel = s.getDN(u, v, 2*int(cross), 2*int(not cross))
            self.assertAlmostEqual(accel.x / rate.y**2, -1/radius, places=7)

    def test_owner_edit_undo_trim_and_reopen(self):
        c, ref = self.cylinder()
        rows, cols = self.grid()
        loft = self.new("through_curves", sections=rows, start_plane=ref, start_continuity="G2",
                        flow="Perpendicular", u_rebuild="Keep parameterization", u_degree=4)
        mesh = self.new("curve_mesh", sections=cols, guides=rows, mesh_method="Fitted network",
                        x_plane=ref, x_continuity="G2")
        for uid in (loft, mesh):
            self.assertIn(c, self.d.active.parents[uid])
            self.check_cylinder(self.shape(uid), 10, cross=uid == mesh)
        self.change(c, diameter=30, x=-5)
        for uid in (loft, mesh):
            self.reopen(uid, lambda shape: self.check_cylinder(shape, 15, cross=uid == mesh))
        self.reject(c, height=12)
        self.reject(c, x=-6)
        self.reject(loft, start_plane=c + ".face:Unique Sphere")
        self.reject(mesh, x_plane=c + ".face:Unique Sphere")
        self.d.undo()
        for uid in (loft, mesh):
            self.check_cylinder(self.shape(uid), 10, cross=uid == mesh)

    def test_rational_rings_varying_normals_and_last_end(self):
        _, ref = self.cylinder()
        rows = [self.new("curve_circle", radius=r, z=z) for r, z in ((14, 30), (10, 20))]
        loft = self.new("through_curves", sections=rows, end_plane=ref, end_continuity="G2",
                        flow="Isoparametric")
        shape = self.shape(loft)
        self.assertEqual(len(shape.Faces), 4)
        for face in shape.Faces:
            s = face.Surface
            for t in (.01, .27, .51, .77, .99):
                p = s.value(t, 1)
                normal = Vector(p.x, p.y, 0).normalize()
                self.assertAlmostEqual(abs(normal.dot(s.normal(t, 1))), 1, places=9)
                self.assertAlmostEqual(s.getDN(t, 1, 0, 2).dot(normal), 0, places=7)
        self.reject(loft, flow="Vector", axis2="ABS.X")
        self.reject(loft, tangent_tolerance="0 deg")
        self.reject(loft, curvature_tolerance=-1)
        self.reject(loft, position_tolerance=0)

    def test_multiple_spans_only_constrain_outer_boundary(self):
        _, ref = self.cylinder()
        rows, _ = self.grid()
        uid = self.new("through_curves", sections=rows, start_plane=ref, start_continuity="G2",
                       patch_type="Multiple", v_rebuild="Keep parameterization", v_degree=6)
        self.assertEqual(len(self.shape(uid).Faces), 2)
        self.check_cylinder(self.shape(uid), 10)
        self.assertLess(distance(self.shape(uid), (10, 5, 13)), 1e-6)
        self.reject(uid, v_rebuild="Manual", v_degree=1, v_segments=1)

    def test_curved_guides_correct_g1_and_g2_both_ends(self):
        _, ref = self.cylinder()
        def pt(theta, z):
            return Vector(10*cos(theta), 10*sin(theta), z)
        rows = [self.line(pt(t, 0), pt(t, 20)) for t in (0, .5, 1)]
        cols = [self.fixture(Part.Arc(pt(0, z), pt(.5, z), pt(1, z)).toShape()) for z in (0, 20)]
        mesh = self.new("curve_mesh", sections=rows, guides=cols, mesh_method="Fitted network")
        self.assertGreater(abs(self.shape(mesh).Faces[0].Surface.normal(.35, 0).y), 1e-5)
        self.change(mesh, start_plane=ref, start_continuity="G1", end_plane=ref, end_continuity="G2")
        s = self.shape(mesh).Faces[0].Surface
        for x in (0, .17, .48, .75, 1):
            for y in (0, 1):
                radial = Vector(cos(y), sin(y), 0)
                self.assertAlmostEqual(abs(s.normal(x, y).dot(radial)), 1, places=9)
            derivative = s.getDN(x, 1, 0, 1)
            self.assertAlmostEqual(s.getDN(x, 1, 0, 2).dot(radial)/derivative.Length**2, -.1, places=7)
        self.reject(mesh, mesh_method="Boundary patches")
        self.reject(mesh, end_continuity="G3")
        self.change(mesh, start_continuity="G2")
        self.check_cylinder(self.shape(mesh), 10)

    def test_cubic_support_nonzero_third_derivative(self):
        # x(y) = 10 + 1.2*(y/6)^2 + .8*(y/6)^3, extruded along z.
        s = Part.BSplineSurface()
        poles = [[Vector(x, i*2, z) for i, x in enumerate((10, 10, 10.4, 12))] for z in (0, 20)]
        s.buildFromPolesMultsKnots(poles, [2, 2], [4, 4], [0, 1], [0, 1], False, False, 1, 3)
        support = self.fixture(s.toShape())
        ref = reference(support, self.shape(support), "Face1")
        rows, cols = self.grid()
        for op, args in (("through_curves", {}),
                         ("curve_mesh", dict(guides=cols, mesh_method="Fitted network", mesh_order="Quintic"))):
            uid = self.new(op, sections=rows, start_continuity="G3", start_plane=ref, **args)
            def check(shape):
                result = shape.Faces[0].Surface
                for u in (.089, .32, .7, .955):
                    rate = result.getDN(u, 0, 0, 1)
                    self.assertAlmostEqual(rate.x, 0, places=8)
                    self.assertAlmostEqual(result.getDN(u, 0, 0, 2).x / rate.y**2, 2.4/36, places=7)
                    self.assertAlmostEqual(result.getDN(u, 0, 0, 3).x / rate.y**3, 4.8/216, places=7)
                    self.assertAlmostEqual(result.value(u, .77).x, 10, places=7)
            self.reopen(uid, check)
            if op == "through_curves":
                shifted = self.line((10, 10, 2), (10, 10, 22))
                other = self.new(op, sections=[rows[0], shifted], start_plane=ref,
                                 start_continuity="G1", flow="Adjacent edges")
                result = self.shape(other).Faces[0].Surface
                for u in (0., 1.):
                    self.assertAlmostEqual(result.getDN(u, 0, 0, 1).z, 0)

    def test_wrong_face_ambiguous_token_and_incompatible_rails(self):
        _, ref = self.cylinder()
        wrong, _ = self.cylinder(x=50)
        pair = self.fixture(Part.makeCompound([Part.makeCylinder(10, 20), self.shape(wrong)]))
        rows, _ = self.grid()
        tilted = [rows[0], self.line((13, 10, 0), (13, 10, 20))]
        rails = [self.line((10, 0, z), (13, 10, z)) for z in (0, 20)]
        loft = self.new("through_curves", sections=rows, start_plane=ref, start_continuity="G1")
        self.reject(loft, start_plane=pair+".face:Unique Cylinder")
        self.reject(loft, start_plane=wrong+".face:Unique Cylinder")
        self.reject(loft, flow="Adjacent edges")
        self.reject(loft, ruled=True)
        mesh = self.new("curve_mesh", sections=tilted, guides=rails, mesh_method="Fitted network")
        self.reject(mesh, start_plane=ref, start_continuity="G1")
        self.change(loft, sections=tilted)
        self.assertAlmostEqual(self.shape(loft).Faces[0].Surface.getDN(.27, 0, 0, 1).x, 0)

    def test_origin_in_swapped_network_and_stale_rail(self):
        rings = [self.new("curve_circle", radius=10, z=z) for z in (0, 20)]
        rails = [self.line((x, y, 0), (x, y, 20)) for x, y in ((10, 0), (0, 10), (-10, 0), (0, -10))]
        uid = self.new("curve_mesh", sections=rails, guides=rings, wrap_rings=True, wrap_origin=rails[1])
        def check(shape):
            self.assertAlmostEqual(shape.Area, 400*pi, places=4)
            self.assertLess(shape.Faces[0].CenterOfMass.x, 0)
            self.assertGreater(shape.Faces[0].CenterOfMass.y, 0)
        self.change(uid, sections=rails[2:]+rails[:2])
        self.reopen(uid, check)
        self.reject(uid, sections=[rails[0], *rails[2:]])
        self.reject(uid, wrap_origin=rings[0])

    def test_preserve_and_round_by_points(self):
        rows = [self.new("sketch", plane_dz=z, elements=[dict(type="polyline",
                    points=[[0, 0], [10, 0], [10, 10]], closed=False)]) for z in (0, 10)]
        uid = self.new("through_curves", sections=rows, section_match="By points",
                       align_points=dict.fromkeys(rows, "25"), preserve_shape=True)
        self.assertLess(distance(self.shape(uid), (10, 0, 5)), 1e-7)
        self.change(uid, preserve_shape=False, round_corners=True, position_tolerance=".2 mm")
        self.assertAlmostEqual(distance(self.shape(uid), (10, 0, 5)), .2*(2**.5-1), places=6)
        self.reject(uid, preserve_shape=True)
        self.reject(uid, position_tolerance=0)
        self.change(uid, position_tolerance=".1 mm")
        self.reopen(uid, lambda shape: self.assertAlmostEqual(shape.Area, 198+pi/2, places=5))


class ContactUI(WindowCase):
    line = windows.ThroughUI.line
    start = windows.ThroughUI.start
    preview = windows.ThroughUI.preview
    edit = windows.ThroughUI.edit

    def test_viewport_support_numerics_edit_cancel_and_undo(self):
        c = self.d.create("cylinder", "Shaft", diameter=20, height=20)
        rows = [self.line((10, y, 0), (10, y, 20)) for y in (0, 10)]
        cols = [self.line((10, 0, z), (10, 10, z)) for z in (0, 20)]
        self.w.sync()
        view = self.w.view
        view.orient(along((0, 0, 0), (1, 0, 0)))
        self.w.command("fit")
        before = self.d.state(), self.d.depth
        for op, options in (("through_curves", {}), ("curve_mesh", dict(guides=cols, mesh_method="Fitted network"))):
            p = self.start(op, sections=rows, **options)
            p.set_value("start_continuity", "G2")
            self.assertFalse(p.ok.isEnabled())
            self.click(p.support_picks["start_plane"])
            QTest.mouseClick(view, Qt.LeftButton, pos=view.project((10, -4, 8)).toPoint())
            self.pump()
            ref = p.value("start_plane")
            self.assertEqual(ref, c + ".face:Unique Cylinder", self.w.prompt.text())
            self.assert_footer(p)
            self.preview(p)
            field = p.fields["position_tolerance"]
            self.assertTrue(field.isVisible())
            field.selectAll()
            QTest.keyClicks(field, "0")
            self.assertFalse(p.ok.isEnabled())
            field.selectAll()
            QTest.keyClicks(field, ".02 mm")
            self.preview(p)
            self.assertEqual(before, (self.d.state(), self.d.depth))
            uid = p.change.uid
            self.click(p.ok)
            p = self.edit(uid)
            self.assertEqual(p.value("start_plane"), ref)
            self.assertEqual(p.value("position_tolerance"), ".02 mm")
            p.set_value("start_continuity", "G0")
            self.assertNotIn("start_plane", p.proposed)
            self.click(p.cancel)
            self.assertIn(c, self.d.active.parents[uid])
            self.d.undo()
            self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_origin_combo_and_missing_reference(self):
        rings = [self.d.create("curve_circle", f"Ring {z}", radius=10, z=z) for z in (0, 20)]
        rails = [self.line((x, y, 0), (x, y, 20)) for x, y in ((10, 0), (0, 10), (-10, 0), (0, -10))]
        p = self.start("curve_mesh", sections=rings, guides=rails, output="Solid")
        self.assertGreater(self.preview(p).Faces[0].CenterOfMass.x, 0)
        QTest.keyClick(p.fields["wrap_origin"], Qt.Key_Down)
        QTest.keyClick(p.fields["wrap_origin"], Qt.Key_Down)
        self.assertLess(self.preview(p).Faces[0].CenterOfMass.x, 0)
        self.assertAlmostEqual(self.preview(p).Volume, 2000*pi, places=3)
        uid = p.change.uid
        self.click(p.ok)
        p = self.edit(uid)
        self.assertEqual(p.value("wrap_origin"), rails[1])
        p.set_value("guides", [rails[0], *rails[2:]])
        self.assertFalse(p.ok.isEnabled())
        p.set_value("wrap_origin", "")
        self.assertAlmostEqual(self.preview(p).Volume, 2000*pi, places=3)
        self.click(p.pick_origin)
        self.w.select(rails[3]+":Edge1")
        self.assertEqual(p.value("wrap_origin"), rails[3])
        self.click(p.cancel)

    def test_preserve_switch_and_legacy_default(self):
        rows = [self.d.create("sketch", f"Corner {z}", plane_dz=z, elements=[
                    dict(type="polyline", points=[[0, 0], [10, 0], [10, 10]], closed=False)]) for z in (0, 10)]
        uid = self.d.create("through_curves", "Original", sections=rows, section_match="Parameter")
        self.w.sync()
        p = self.edit(uid)
        self.assertTrue(p.value("preserve_shape"))
        self.assertAlmostEqual(self.preview(p).Area, 200)
        QTest.keyClick(p.fields["preserve_shape"], Qt.Key_Space)
        p.set_value("position_tolerance", ".2 mm")
        self.assertAlmostEqual(self.preview(p).Area, 196+pi, places=5)
        self.click(p.ok)
        p = self.edit(uid)
        self.assertFalse(p.value("preserve_shape"))
        self.assertAlmostEqual(self.preview(p).Area, 196+pi, places=5)
        self.click(p.cancel)
