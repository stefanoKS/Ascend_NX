"""Analytic constraints and independent dimensions for the advanced sheet commands."""

import unittest
from math import pi, dist, hypot
from pathlib import Path
from tempfile import TemporaryDirectory

from FreeCAD import Vector as V
import Part
from core.design import packed_shape
from core.model import Document
from exchange.step import read_step
from forming.develop import development_stats
from forming.trims import gaps
from modeling.surfaces import free_edges


def add(d, name, shape):
    return d.create("imported", name, brep=packed_shape(shape))


def line(d, x, z):
    return d.create("curve_line", "Station", x=x, y=0, z=z, x2=x, y2=20, z2=z)


def pair(d):
    return add(d, "Left", Part.makePlane(20, 20)), add(
        d, "Right", Part.makePlane(20, 20, V(40, 0, 0))
    )


def arc(d):
    return add(d, "Curve", Part.Arc(V(20, 0, 0), V(20, 10, 2), V(20, 20, 0)).toShape())


class Advanced(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)
        self.a, self.b = pair(self.d)

    def result(self, uid):
        s = self.d.active.shapes[uid]
        self.assertTrue(s.isValid())
        self.assertFalse(s.Solids)
        return s

    def face(self, uid):
        (f,) = self.result(uid).Faces
        return f

    def rejected(self, op, **args):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.create(op, "Rejected", **args)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def check_seams(self, s):
        for u in (0, 0.1, 0.25, 0.5, 0.8, 1):
            for v in (0, 1):
                p = s.value(u, v)
                self.assertAlmostEqual(p.x, 20 + 20 * v, 6)
                self.assertAlmostEqual(p.z, 0, 6)
                self.assertAlmostEqual(abs(s.normal(u, v).z), 1)
                self.assertAlmostEqual(s.getDN(u, v, 0, 2).z, 0, 5)

    def test_studio_interpolation_supports_replay_and_step(self):
        d = self.d
        first, last = line(d, 26, 2), line(d, 34, 2)
        h = d.create(
            "studio_surface",
            "Patch",
            target=self.a,
            tool=self.b,
            edges=[["U max"], ["U min"]],
            sections=[first, last],
            continuity="G2",
        )
        self.assertEqual(set(d.active.outputs), {self.a, self.b, h})
        self.check_seams(self.face(h).Surface)
        for x in (26, 34):
            for y in (0, 5, 10, 15, 20):
                self.assertLess(self.face(h).distToShape(Part.Vertex(V(x, y, 2)))[0], 1e-6)
        original = self.face(h).Area
        d.revise(first, z=3, z2=3)
        self.check_seams(self.face(h).Surface)
        self.assertNotAlmostEqual(self.face(h).Area, original)
        d.undo()
        self.assertAlmostEqual(self.face(h).Area, original)
        with TemporaryDirectory() as td:
            path = Path(td) / "Sections.FCStd"
            d.save(path)
            other = Document.open(path)
            try:
                self.check_seams(other.active.shapes[h].Faces[0].Surface)
                p = path.with_suffix(".step")
                other.export_step(p, scope="selection", selection=[h])
                root, products, _ = read_step(p)
                (body,) = products[root]["bodies"]
                shape = body["shape"]
                self.assertEqual(len(shape.Faces), 1)
                self.assertFalse(shape.Solids)
                self.assertLess(shape.distToShape(Part.Vertex(V(26, 10, 2)))[0], 1e-5)
            finally:
                other.close()
        self.rejected("studio_surface", target=self.a, tool=self.a, sections=[first])
        self.rejected("studio_surface", sections=[first, last], reverse_second=True)

    def test_free_loft_and_blend_section_law(self):
        d = self.d
        stations = [line(d, x, h) for x, h in ((0, 0), (20, 2), (40, 0))]
        free = d.create("studio_surface", "Free", sections=stations)
        self.assertAlmostEqual(self.face(free).Surface.value(0.5, 0.5).z, 2)
        advanced = d.create(
            "advanced_face_blend", "Rise", target=self.a, tool=self.b, height=1, end_height=3
        )
        s = self.face(advanced).Surface
        self.check_seams(s)
        for u in (0, 0.25, 0.5, 0.75, 1):
            self.assertAlmostEqual(s.value(u, 0.5).z, 1 + 2 * u)
        styled = d.create(
            "styled_blend", "Flow", target=self.a, tool=self.b, shoulder=0.1, height=2
        )
        s = self.face(styled).Surface
        self.check_seams(s)
        self.assertLess(s.value(0.5, 0.5).x, 30)
        d.revise(styled, shoulder=0.9)
        s = self.face(styled).Surface
        self.assertGreater(s.value(0.5, 0.5).x, 30)
        self.assertAlmostEqual(s.value(0.5, 0.5).z, 2)
        self.check_seams(s)
        self.rejected("styled_blend", target=self.a, tool=self.b, shoulder=1.2)
        self.rejected("advanced_face_blend", target=self.a, tool=self.b, influence=9)

    def test_bounded_rise_perimeter_crown_and_fixed_edges(self):
        d = self.d
        h = d.create(
            "interactive_form",
            "Push",
            target=self.a,
            u_center=0.35,
            v_center=0.6,
            u_radius=0.2,
            v_radius=0.25,
            height=3,
        )
        s = self.face(h).Surface
        self.assertAlmostEqual(s.value(0.35, 0.6).z, 3)
        for u, v in ((0.05, 0.5), (0.35, 0), (0.35, 0.95), (0.85, 0.6), (0.15, 0.6), (0.55, 0.6)):
            self.assertAlmostEqual(s.value(u, v).z, 0, 7)
            self.assertAlmostEqual(s.normal(u, v).z, 1, 7)
        self.assertAlmostEqual(self.face(self.a).Area, 400)
        crown = d.create("overcrown", "Rise", target=self.a, height=-1.5, continuity="G2")
        s = self.face(crown).Surface
        self.assertAlmostEqual(s.value(0.5, 0.5).z, -1.5)
        for u in (0, 1):
            self.assertAlmostEqual(s.getDN(u, 0.5, 2, 0).z, 0)
        corner = d.create(
            "styled_corner", "Corner", target=self.a, height=4, corner_side="U max V min"
        )
        s = self.face(corner).Surface
        self.assertAlmostEqual(s.value(1, 0).z, 4)
        self.assertAlmostEqual(s.value(0, 0).z, 0)
        self.assertAlmostEqual(s.value(1, 1).z, 0)
        d.revise(corner, fix_perimeter=True)
        s = self.face(corner).Surface
        self.assertAlmostEqual(s.value(0.75, 0.25).z, 4)
        for t in (0, 0.25, 0.5, 0.75, 1):
            for u, v in ((0, t), (1, t), (t, 0), (t, 1)):
                self.assertAlmostEqual(s.value(u, v).z, 0)
                self.assertAlmostEqual(s.normal(u, v).z, 1)
        deform = d.create(
            "global_deform", "Flex", target=self.a, fixed_side="V max", height=3, ease_out=True
        )
        s = self.face(deform).Surface
        for u in (0, 0.5, 1):
            self.assertAlmostEqual(s.value(u, 0).z, 3)
            self.assertAlmostEqual(s.value(u, 1).z, 0)
            self.assertAlmostEqual(s.normal(u, 0).z, 1)
            self.assertAlmostEqual(s.normal(u, 1).z, 1)
        self.rejected("interactive_form", target=self.a, u_center=0.1, u_radius=0.3)
        self.rejected("overcrown", target=self.a, height=0)

    def test_centerline_flattening_roll_curvature_and_stretch(self):
        d = self.d
        raw = add(d, "Blank", Part.makePlane(30, 20))
        for axis in ("U", "V"):
            roll = d.create(
                "flatten_form", "Arc", target=raw, form_action="Roll", isoparameter=axis, radius=8
            )
            rolled = self.face(roll)
            self.assertIsInstance(rolled.Surface, Part.Cylinder)
            self.assertAlmostEqual(rolled.Surface.Radius, 8)
            self.assertAlmostEqual(rolled.Area, 600)
            for t in (0, 0.25, 0.5, 0.75, 1):
                p = rolled.valueAt(t * (30 if axis == "U" else 20) / 8, 0)
                self.assertAlmostEqual(hypot(p.x if axis == "U" else p.y, p.z - 8), 8)
            flat = self.face(d.create("flatten_form", "Reopen", target=roll))
            self.assertAlmostEqual(flat.BoundBox.XLength, 30)
            self.assertAlmostEqual(flat.BoundBox.YLength, 20)
            self.assertAlmostEqual(flat.BoundBox.ZLength, 0)
            self.assertAlmostEqual(flat.Area, 600)
            for value in development_stats(rolled, flat):
                self.assertAlmostEqual(value, 0)
        crown = d.create("overcrown", "Crown", target=self.a, height=3)
        flat = d.create("flatten_form", "Develop", target=crown)
        tension, _, area, shear = development_stats(self.face(crown), self.face(flat))
        self.assertGreater(tension, 1)
        self.assertGreater(area, 1)
        self.assertGreater(shear, 0.1)
        self.rejected("flatten_form", target=raw, form_action="Roll", radius=4)
        self.rejected("flatten_form", target=crown, form_action="Roll", radius=12)

    def test_snip_twice_preserve_existing_trims_and_edge_inset(self):
        d = self.d
        first = d.create("curve_circle", "Hole", x=5, y=6, radius=2)
        second = d.create("curve_circle", "Opening", x=12, y=12, radius=3)
        h = d.create("snip_surface", "First", target=self.a, guide=first)
        t = d.create("snip_surface", "Second", target=h, guide=second)
        self.assertAlmostEqual(self.face(t).Area, 400 - 13 * pi)
        trim = d.create("edit_boundary", "Inset", target=t, boundary_side="U max", fraction=0.1)
        self.assertAlmostEqual(self.face(trim).Area, 360 - 13 * pi)
        self.assertEqual(len(self.face(trim).Wires), 3)
        inner = d.create("snip_surface", "Island", target=self.a, guide=first, snip_keep="Inside")
        self.assertAlmostEqual(self.face(inner).Area, 4 * pi)
        self.rejected("edit_boundary", target=t, boundary_side="U max", fraction=0.4)
        self.rejected("snip_surface", target=h, guide=first)
        self.rejected("snip_surface", target=t, guide=line(d, 1, 0))

    def test_cylindrical_snip_and_curve_replacement(self):
        d = self.d
        roll = d.create("flatten_form", "Roll", target=self.a, form_action="Roll", radius=20)
        face = self.face(roll)
        s = face.Surface
        a, b, c, e = face.ParameterRange
        u, w = a + (b - a) / 4, b - (b - a) / 4
        p, q = c + (e - c) / 4, e - (e - c) / 4
        edges = [
            s.uIso(u).toShape(p, q),
            s.vIso(q).toShape(u, w),
            s.uIso(w).toShape(p, q),
            s.vIso(p).toShape(u, w),
        ]
        loop = add(d, "Loop", Part.Wire(edges))
        snip = d.create("snip_surface", "Window", target=roll, guide=loop)
        self.assertAlmostEqual(self.face(snip).Area, 300)
        self.assertIsInstance(self.face(snip).Surface, Part.Cylinder)
        change = d.create(
            "change_edge", "Arch", target=self.a, guide=arc(d), edges=[["U max"]], continuity="G2"
        )
        s = self.face(change).Surface
        self.assertLess(dist(tuple(s.value(0.5, 1)), (20, 10, 2)), 1e-6)
        self.assertLess(dist(tuple(s.value(0.5, 0)), (0, 10, 0)), 1e-6)
        self.assertGreater(self.face(change).Area, 400)
        self.rejected("change_edge", target=self.a, guide=line(d, 19, 2))

    def test_tangent_mirror_and_quilt_gap_report(self):
        d = self.d
        ramp = add(d, "Incline", Part.makePlane(25, 20, V(), V(-0.6, 0, 0.8), V(0.8, 0, 0.6)))
        self.rejected("edge_symmetry", target=ramp, align=False)
        symmetric = d.create("edge_symmetry", "Reflected", target=ramp, plane="ABS.YZ", align=True)
        s = self.result(symmetric)
        self.assertEqual(len(s.Faces), 2)
        self.assertAlmostEqual(s.BoundBox.XLength, 40)
        for face in s.Faces:
            for y in (0, 5, 10, 15, 20):
                u, v = face.Surface.parameter(V(0, y, 0))
                self.assertAlmostEqual(abs(face.normalAt(u, v).z), 1)
        joiner = add(d, "Join", Part.makePlane(20, 20, V(20, 0, 0)))
        q = d.create("quilt", "Three", tools=[self.a, joiner, self.b])
        self.assertEqual(len(self.result(q).Shells), 1)
        self.assertEqual(len(free_edges(self.result(q))), 8)
        self.rejected("quilt", tools=[self.a, self.b])
        islands = d.create("quilt", "Two", tools=[self.a, self.b], allow_gaps=True)
        self.assertIn("20 mm gap", gaps(self.result(islands)))
