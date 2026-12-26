"""M099 to M101. Direct dimensions on solids without source features or sketch constraints."""

from math import pi, radians, tan
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory

from FreeCAD import Vector
import Part
from core.cad_values import center_of_mass, bounds
from core.design import packed_shape
from core.model import Document
from direct.seeds import resolve, face_options
from .test_faces import plate, openings


def bores(shape):
    faces = [resolve(shape, k) for k in openings(shape)]
    return sorted((center_of_mass(f).x, center_of_mass(f).y, f.Surface.Radius) for f in faces)


def corners():
    body = plate([])
    for x, y in [(-34, -12), (12, 9), (35, -17)]:
        body = body.cut(Part.makeCylinder(5, 10, Vector(x, y, 0)))
    return body


class Driving(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def stock(self, shape):
        return self.d.create("imported", "Unparameterized", brep=packed_shape(shape))

    def solid(self, uid, doc=None):
        s = (doc or self.d).active.shapes[uid]
        self.assertTrue(s.isValid())
        s.check(True)
        return s

    def check(self, shape, expected):
        rows = bores(shape)
        self.assertEqual(len(rows), len(expected))
        for a, b in zip(rows, expected, strict=True):
            for i, j in zip(a, b, strict=True):
                self.assertAlmostEqual(i, j, places=6)

    def reject(self, uid, **updates):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **updates)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_from_wall_then_projected_spacing_group_and_wrong_axes(self):
        base = self.stock(corners())
        a, b, c = openings(self.solid(base))
        edge = self.d.create(
            "linear_dimension", "Edge margin", target=base, face=a, face2="Left", distance="1 in"
        )
        self.check(self.solid(edge), [(-24.6, -12, 5), (12, 9, 5), (35, -17, 5)])
        self.reject(edge, face2="Top", distance=7)
        self.reject(edge, face2="Right", distance=2)
        p = self.d.create(
            "linear_dimension",
            "Pitch",
            target=base,
            face=b,
            face2=a,
            orientation="Along axis",
            axis="ABS.X",
            distance=37,
            companions=[c],
        )
        self.check(self.solid(p), [(-34, -12, 5), (3, 9, 5), (26, -17, 5)])
        self.reject(p, axis="ABS.Z")
        self.reject(p, companions=[b])
        self.reject(p, companions=[a])
        self.reject(p, companions=[c, c])
        self.reject(p, companions=["Top"])
        self.reject(p, orientation="Undefined")
        self.reject(p, distance=-1)
        self.reject(p, distance="90 deg")
        self.d.revise(p, axis="ABS.Y", distance=19)
        self.check(self.solid(p), [(-34, -12, 5), (12, 7, 5), (35, -19, 5)])

    def test_normal_distance_to_bore_changes_only_stock_plane(self):
        base = self.stock(plate())
        a, b = openings(self.solid(base))
        stock = self.d.create(
            "linear_dimension", "Right margin", target=base, face="Right", face2=b, distance=18
        )
        self.assertAlmostEqual(bounds(self.solid(stock)).XMax, 43)
        self.assertAlmostEqual(self.solid(stock).Volume, 93 * 600 - 500 * pi)
        self.reject(stock, distance=5)
        self.reject(stock, distance=3)
        self.reject(stock, companions=[a])
        self.reject(stock, orientation="Along axis", axis="ABS.Y")

    def test_two_driven_axes_and_size_rebind_across_reload_undo_and_step(self):
        d = self.d
        base = self.stock(plate())
        d.parameter("Pitch", "length", "38 mm")
        d.parameter("Size", "length", "13 mm")
        a, b = openings(self.solid(base))
        pitch = d.create(
            "linear_dimension", "Spacing", target=base, face=a, face2=b, distance="Pitch"
        )
        a, b = openings(self.solid(pitch))
        drill = d.create(
            "radial_dimension",
            "Pair",
            target=pitch,
            face=a,
            companions=[b],
            size_type="Diameter",
            diameter="Size",
        )
        self.check(self.solid(drill), [(-13, 0, 6.5), (25, 0, 6.5)])
        a, b = openings(self.solid(drill))
        end = d.create(
            "linear_dimension",
            "Set Y",
            target=drill,
            face=b,
            face2=a,
            orientation="Along axis",
            axis="ABS.Y",
            distance=7,
        )
        before = d.state()
        d.parameter("Pitch", "length", "42 mm")
        self.check(self.solid(end), [(-17, 0, 6.5), (25, 7, 6.5)])
        d.undo()
        self.assertEqual(d.state(), before)
        d.redo()
        with TemporaryDirectory() as tmp:
            native = Path(tmp, "Linked.FCStd")
            d.save(native)
            other = Document.open(native)
            try:
                self.assertEqual(other.state(), d.state())
                other.parameter("Pitch", "length", "40 mm")
                other.parameter("Size", "length", "14 mm")
                self.check(self.solid(end, other), [(-15, 0, 7), (25, 7, 7)])
                old = other.state(), other.depth
                with self.assertRaises(ValueError):
                    other.parameter("Pitch", "length", "11 mm")
                self.assertEqual((other.state(), other.depth), old)
                path = native.with_suffix(".step")
                other.export_step(path)
                read, _ = Document.from_step(path)
                try:
                    (key,) = read.active.outputs
                    self.check(self.solid(key, read), [(-15, 0, 7), (25, 7, 7)])
                finally:
                    read.close()
            finally:
                other.close()

    def test_mirrored_and_rotated_move_before_diameter(self):
        d = self.d
        base = self.stock(plate())
        a, b = openings(self.solid(base))
        m = d.create(
            "move_face",
            "Slide",
            target=base,
            face=[a],
            motion="XYZ",
            x=4,
            face_rule="Mirror",
            end_plane="ABS.YZ",
        )
        a, b = openings(self.solid(m))
        drill = d.create("radial_dimension", "Both", target=m, face=a, companions=[b], radius=6)
        d.revise(m, x=7)
        self.check(self.solid(drill), [(-18, 0, 6), (18, 0, 6)])
        a, b = openings(self.solid(drill))
        turn = d.create(
            "move_face", "Tilt", target=drill, face=[a], motion="Rotate", angle=30, axis="ABS.Z"
        )
        a = openings(self.solid(turn))[0]
        d2 = d.create("resize_hole", "Solo", target=turn, face=[a], diameter=14)
        d.revise(turn, angle=90)
        self.check(self.solid(d2), [(0, -18, 7), (18, 0, 6)])
        d.revise(m, x=10)
        self.check(self.solid(d2), [(0, -15, 7), (15, 0, 6)])

    def test_signed_angle_and_reference_change_uses_final_angle(self):
        s = self.stock(Part.makeBox(20, 10, 6))
        tilted = self.d.create(
            "angular_dimension",
            "From face",
            target=s,
            face="Front",
            face2="Left",
            axis="ABS.Z",
            angle_type="From reference",
            angle=95,
        )
        self.assertAlmostEqual(self.solid(tilted).Volume, 6 * (200 - 200 * tan(radians(5))))
        self.d.revise(tilted, angle=85)
        self.assertAlmostEqual(self.solid(tilted).Volume, 6 * (200 + 200 * tan(radians(5))))
        self.d.revise(tilted, face2="Right", angle=-85)
        self.assertAlmostEqual(self.solid(tilted).Volume, 6 * (200 - 200 * tan(radians(5))))
        self.reject(tilted, face2="Top")
        self.reject(tilted, face2="Front")
        self.reject(tilted, angle=300)
        self.reject(tilted, angle_type="Missing")
        self.reject(tilted, angle="60 mm")

    def test_shaft_diameter_modes_and_current_value(self):
        base = self.stock(Part.makeCylinder(5, 8, Vector(4, -7, 0)))
        wall = face_options(self.solid(base), "radial_dimension")[0][0]
        key = self.d.create(
            "radial_dimension", "Outer", target=base, face=wall, size_type="Diameter", diameter=10
        )
        self.assertAlmostEqual(self.solid(key).Volume, 200 * pi)
        self.d.revise(key, diameter="0.5 in")
        self.assertAlmostEqual(self.solid(key).Volume, 8 * pi * 6.35**2)
        self.d.revise(key, size_type="Radius", radius=7)
        self.assertAlmostEqual(self.solid(key).Volume, 392 * pi)
        self.reject(key, size_type="Diameter", diameter=0)
        self.reject(key, size_type="Undefined")
