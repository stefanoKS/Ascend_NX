"""M024–M027 and M099–M106 direct face edits on featureless solids."""

from math import asin, cos, pi, radians, sin, sqrt, tan
import Part
from FreeCAD import Vector

from .checks import BodyCase, cylinder_walls, drill, wall


class Changes(BodyCase):
    def test_rotate_one_wall_about_center(self):
        s = Part.makeBox(40, 24, 10, Vector(-20, -12, 0))
        stock = self.put(s)
        d = self.d
        before = d.state()
        args = dict(
            target=stock, face="Top", motion="Rotate", axis="ABS.Y", angle=10, through_center=True
        )
        plan = d.plan_feature("move_face", "Slope", args)
        self.assertEqual(d.state(), before)
        uid = d.commit(plan)
        self.reject(d.revise, uid, axis="ABS.Z")

        def result(doc):
            shape = doc.active.shapes[uid]
            top = max(shape.Faces, key=lambda f: f.normalAt(0, 0).z)
            return [shape.Volume, top.normalAt(0, 0).x, sorted(v.Point.z for v in top.Vertexes)]

        rise = 20 * tan(radians(10))
        self.check(
            "M024",
            "Rotate the top of a 40 by 24 block by 10° about its center. Check the preserved volume, normal and four extended wall heights.",
            before,
            [9600, sin(radians(10)), [10 - rise] * 2 + [10 + rise] * 2],
            result,
            "Rejected rotation around the wall normal. The earlier transverse rotation survived.",
        )

    def test_heal_only_one_opening(self):
        s = Part.makeBox(60, 24, 10).cut(drill()).cut(drill(45))
        seed = wall(s, 10)

        def result(shape):
            return [
                shape.isValid(),
                shape.Volume,
                len(cylinder_walls(shape)),
                [shape.isInside(Vector(x, 12, 5), 1e-7, False) for x in (10, 45)],
            ]

        self.feature(
            "M025",
            "delete_face",
            dict(target=self.put(s), face=seed),
            dict(face="Top"),
            [True, 14400 - 250 * pi, 1, [True, False]],
            result,
            "Remove just the left bore of two. Check the healed volume, remaining wall and material at both axes.",
            "Rejected deletion of the top wall and kept the healed bore.",
        )

    def test_replace_by_cylindrical_crown(self):
        base = self.put(Part.makeBox(20, 20, 12, Vector(-10, -10, 0)))
        tool = Part.makeCylinder(20, 30, Vector(0, -15, -5), Vector(0, 1, 0))
        donor = self.put(tool)
        args = dict(target=base, face="Top", base=donor, face2=wall(tool), replacement="Face")
        volume = 20 * (10 * sqrt(20**2 - 10**2) + 400 * asin(0.5) - 100)

        def result(shape):
            return [shape.Volume, cylinder_walls(shape)[0].Surface.Radius, shape.BoundBox.ZMax]

        self.feature(
            "M026",
            "replace_face",
            args,
            dict(distance=-21),
            [volume, 20, 15],
            result,
            "Replace a planar cap by a cylindrical crown. Compare the volume with the circular-segment integral, radius and peak.",
            "Rejected a support offset larger than the donor radius.",
            atol=1e-5,
            limits="Straight cylinder parallel to the original wall.",
        )

    def test_signed_offset_region(self):
        s = Part.makeBox(40, 24, 10).cut(drill())
        stock = self.put(s)
        d = self.d
        uid = d.create(
            "offset_region", "Local normals", target=stock, face=["Top", wall(s)], distance=2
        )
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 12 * (960 - 9 * pi))
        self.reject(d.revise, uid, distance=6)
        before = d.state()
        d.revise(uid, distance=-2)

        def result(doc):
            shape = doc.active.shapes[uid]
            return [shape.Volume, shape.BoundBox.ZMax, cylinder_walls(shape)[0].Surface.Radius]

        self.check(
            "M027",
            "Reverse a 2 mm outward offset on a plate top and bore. Measure the reduced height and enlarged internal radius.",
            before,
            [8 * (960 - 49 * pi), 8, 7],
            result,
            "Reduced a positive offset that would close the bore.",
        )

    def test_imported_linear_dimension(self):
        base = self.step(Part.makeBox(32, 16, 8))
        self.feature(
            "M099",
            "linear_dimension",
            dict(target=base, face="Top", face2="Bottom", distance="0.5 in"),
            dict(face2="Right"),
            [12.7, 32 * 16 * 12.7],
            lambda s: [s.BoundBox.ZLength, s.Volume],
            "Import a STEP block and drive opposing faces to half an inch. Measure millimeters and volume.",
            "Replaced a nonparallel reference with the bottom face.",
            limits="Local STEP reader and writer both use OCCT.",
        )

    def test_angular_dimension(self):
        s = Part.makeBox(20, 14, 6)

        def result(shape):
            f = min(shape.Faces, key=lambda face: face.normalAt(0, 0).y)
            n = f.normalAt(0, 0)
            return [list(n), n.dot(f.CenterOfMass), shape.Volume]

        angle = radians(15)
        self.feature(
            "M100",
            "angular_dimension",
            dict(target=self.put(s), face="Front", axis="ABS.Z", angle="15 deg"),
            dict(angle=0),
            [[sin(angle), -cos(angle), 0], 0, 6 * (280 - 200 * tan(angle))],
            result,
            "Rotate the front around fixed Z by 15°. Check its unit normal, signed distance to the axis and wedge volume.",
            "Replaced a zero rotation with a nonzero angle.",
        )

    def test_imported_radial_dimension(self):
        key = self.step(Part.makeCylinder(4, 17, Vector(8, 9, 0)))

        def result(shape):
            (f,) = cylinder_walls(shape)
            return [f.Surface.Radius, f.Surface.Center.x, f.Surface.Center.y, shape.Volume]

        self.feature(
            "M101",
            "radial_dimension",
            dict(target=key, face=wall(self.d.active.shapes[key]), radius=6),
            dict(radius=-1),
            [6, 8, 9, 17 * 36 * pi],
            result,
            "Import an offset STEP cylinder and change R4 to R6. Inspect radius, axis and volume.",
            "Corrected a negative radius.",
            limits="One unsplit cylindrical support in a local STEP sample.",
        )

    def test_blind_bore_depth(self):
        s = Part.makeBox(40, 24, 10).cut(drill(depth=6))

        def result(shape):
            (f,) = cylinder_walls(shape)
            return [
                f.Surface.Radius * 2,
                f.BoundBox.ZLength,
                f.BoundBox.ZMin,
                shape.Volume,
                [shape.isInside(Vector(15.5, 12, z), 1e-7, False) for z in (3.99, 4.01)],
            ]

        self.feature(
            "M106",
            "resize_hole",
            dict(target=self.put(s), face=wall(s), diameter=12),
            dict(diameter=24),
            [12, 6, 4, 9600 - 216 * pi, [True, False]],
            result,
            "Resize a blind bore from diameter 10 to 12. Check depth, floor, volume and material either side of the floor.",
            "Reduced a diameter that broke through a side wall.",
        )
