"""Exact direct dimensions and geometric relationships on local and imported solids."""

from math import cos, pi, radians, sin, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.design import packed_shape
from core.frames import Frame
from core.model import Document
from core.units import Quantities
from direct.kernel import build, face_options, face_seed
from direct.seeds import resolve


def apply(source, op, reference=None, frames=None, **settings):
    q = Quantities("mm", {"Tilt": ("angle", "5 deg"), "Width": ("length", "1 in")})
    shapes = {"target": source}
    if reference is not None:
        shapes["fixed"] = reference
        settings["base"] = "fixed"
    return build(op, dict(target="target", **settings), q, frames or {}, shapes)


def normal_seed(s, axis):
    i = next(
        i
        for i, f in enumerate(s.Faces, 1)
        if isinstance(f.Surface, Part.Plane) and (f.normalAt(0, 0) - axis).Length < 1e-7
    )
    return face_seed(s, f"Face{i}")


class DirectRelations(unittest.TestCase):
    def test_linear_and_offset_signed_reference_follow_parent(self):
        d = Document()
        self.addCleanup(d.close)
        base = d.create("block", "Reference", length=5, width=3, height=6, x=60)
        target = d.create("imported", "Blank", brep=packed_shape(Part.makeBox(20, 30, 10)))
        d.parameter("Gap", "length", "3 mm")
        change = d.plan_feature(
            "relate_offset",
            "Keep gap",
            dict(target=target, base=base, face="Top", face2="Top", distance="Gap"),
        )
        before = d.state()
        self.assertAlmostEqual(d.active.shapes[target].BoundBox.ZMax, 10)
        self.assertAlmostEqual(change.model.parts[d.target].shapes[change.uid].BoundBox.ZMax, 9)
        fid = d.commit(change)
        self.assertEqual(set(d.active.parents[fid]), {base, target})
        self.assertEqual(set(d.active.outputs), {base, fid})
        d.undo()
        self.assertEqual(before, d.state())
        d.redo()
        d.revise(base, height=9)
        self.assertAlmostEqual(d.active.shapes[fid].BoundBox.ZMax, 12)
        d.parameter("Gap", "length", "2 mm")
        self.assertAlmostEqual(d.active.shapes[fid].Volume, 6600)
        previous = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Keep gap"):
            d.revise(fid, distance="-24 mm")
        self.assertEqual((d.state(), d.depth), previous)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "offset.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            self.assertEqual(opened.state(), d.state())
            opened.revise(base, height=11)
            self.assertAlmostEqual(opened.active.shapes[fid].Volume, 7800)
        thick = apply(d.active.shapes[target], "linear_dimension", distance="Width")
        self.assertAlmostEqual(thick.BoundBox.ZMax, 25.4)
        self.assertAlmostEqual(thick.Volume, 15240)

    def test_angular_about_known_axis_inward_outward_and_angle_limits(self):
        s = Part.makeBox(20, 10, 6)
        for angle in ("Tilt", "-5 deg"):
            signed = radians(5 if angle == "Tilt" else -5)
            result = apply(s, "angular_dimension", face="Front", axis="ABS.Z", angle=angle)
            seed = normal_seed(result, Vector(sin(signed), -cos(signed), 0))
            f = resolve(result, seed)
            self.assertAlmostEqual(f.normalAt(0, 0).dot(f.CenterOfMass), 0)
            self.assertAlmostEqual(result.Volume, 6 * (200 - 200 * tan(signed)))
        with self.assertRaises(ValueError):
            apply(s, "angular_dimension", axis="ABS.Z", angle=45)
        with self.assertRaises(ValueError):
            apply(s, "angular_dimension", axis="ABS.Z", angle="12 mm")
        self.assertAlmostEqual(s.Volume, 1200)

    def test_parallel_perpendicular_and_coplanar_tilt_follow_fixed_faces(self):
        tilted = Part.makeBox(100, 30, 5, Vector(-50, -15, 10))
        tilted.rotate(Vector(), Vector(1, 0, 0), 5)
        s = Part.makeBox(100, 50, 10, Vector(-50, -25, 0))
        angle = radians(5)
        top = Vector(0, -sin(angle), cos(angle))
        rear = Vector(0, cos(angle), sin(angle))
        for op, axis in (
            ("make_parallel", top),
            ("make_perpendicular", rear),
            ("make_coplanar", top),
        ):
            fixed = normal_seed(tilted, axis)
            result = apply(s, op, tilted, face="Top", face2=fixed)
            adjusted = resolve(result, normal_seed(result, top))
            distance = top.dot(adjusted.CenterOfMass)
            if op == "make_coplanar":
                self.assertAlmostEqual(distance, 15)
            else:
                self.assertAlmostEqual(distance, 10 * cos(angle))
                self.assertAlmostEqual(result.Volume, s.Volume)
        self.assertAlmostEqual(tilted.Volume, 15000)

    def test_symmetric_about_offset_datum(self):
        s = Part.makeBox(24, 16, 6, Vector(-10, -8, 0))
        plane = Frame((3, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0))
        r = apply(s, "make_symmetric", frames={"datum": plane}, plane="datum")
        self.assertAlmostEqual(r.BoundBox.XMax, 16)
        self.assertAlmostEqual(r.BoundBox.XMin, -10)
        self.assertAlmostEqual(r.CenterOfMass.x, 3)

    def test_tangent_requires_common_finite_contact_and_radial_normal(self):
        base = Part.makeBox(30, 40, 10)
        cylinder = Part.makeCylinder(4, 20, Vector(5, 20, 12), Vector(1, 0, 0))
        seed = face_options(cylinder, "make_tangent", reference=True)[0][0]
        result = apply(base, "make_tangent", cylinder, face="Top", face2=seed)
        self.assertAlmostEqual(result.BoundBox.ZMax, 8)
        face = resolve(result, "Top")
        fixed = resolve(cylinder, seed)
        self.assertLess(face.distToShape(fixed)[0], 1e-7)
        u, v = fixed.Surface.parameter(Vector(10, 20, 8))
        self.assertAlmostEqual(fixed.normalAt(u, v).dot(face.normalAt(0, 0)), -1)
        cylinder.translate(Vector(50, 0, 0))
        with self.assertRaisesRegex(ValueError, "misses"):
            apply(base, "make_tangent", cylinder, face="Top", face2=seed)

    def test_coaxial_bore_and_radial_cylinder_retain_depth_and_axis(self):
        stock = Part.makeBox(60, 40, 10)
        body = stock.cut(Part.makeCylinder(4, 10, Vector(9, 9, 0)))
        pin = Part.makeCylinder(3, 15, Vector(25, 12, -2))
        bore = face_options(body, "make_coaxial")[0][0]
        wall = face_options(pin, "make_coaxial", reference=True)[0][0]
        result = apply(body, "make_coaxial", pin, face=bore, face2=wall)
        self.assertAlmostEqual(result.Volume, body.Volume)
        self.assertTrue(result.isInside(Vector(9, 9, 5), 1e-7, False))
        self.assertFalse(result.isInside(Vector(25, 12, 5), 1e-7, False))
        centered = face_options(result, "resize_hole")[0][0]
        self.assertAlmostEqual(resolve(result, centered).Surface.Radius, 4)
        larger = apply(result, "radial_dimension", face=centered, radius=6)
        self.assertAlmostEqual(larger.Volume, stock.Volume - 360 * pi)
        shaft = apply(pin, "radial_dimension", face=wall, radius=5)
        self.assertAlmostEqual(shaft.Volume, 375 * pi)
        self.assertAlmostEqual(shaft.CenterOfMass.z, 5.5)
        aligned = apply(pin, "make_coaxial", body, face=wall, face2=bore)
        self.assertAlmostEqual(aligned.CenterOfMass.x, 9)
        self.assertAlmostEqual(aligned.CenterOfMass.y, 9)
        self.assertAlmostEqual(aligned.Volume, pin.Volume)

    def test_ambiguous_and_impossible_inputs_are_rejected(self):
        box = Part.makeBox(10, 20, 30)
        for op, settings in (
            ("linear_dimension", dict(face2="Front", distance=12)),
            ("linear_dimension", dict(face2="Top", distance=12)),
            ("make_perpendicular", dict(face="Top", face2="Bottom")),
            ("make_coplanar", dict(face="Top", face2="Bottom")),
            ("make_tangent", dict(face2="Bottom")),
            ("make_symmetric", dict(plane="missing")),
            ("relate_offset", dict(base="missing", distance=3)),
            ("group_faces", dict(face=["Top", "Right"], x=0, y=0, z=4)),
        ):
            with self.subTest(op=op), self.assertRaises(ValueError):
                apply(box, op, **settings)
        self.assertAlmostEqual(box.Volume, 6000)
