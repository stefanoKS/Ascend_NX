"""M108, M111 and M113–M120 geometric edit relationships and detail sets."""

from math import cos, pi, radians, sin
import Part
from FreeCAD import Vector

from core.design import packed_shape
from direct.seeds import face_seed, resolve
from .checks import BodyCase, cylinder_walls, drill, wall


def centers(s):
    return sorted([f.Surface.Center.x, f.Surface.Center.y] for f in cylinder_walls(s))


def normal_face(s, n):
    return next(
        f
        for f in s.Faces
        if isinstance(f.Surface, Part.Plane) and (f.normalAt(0, 0) - n).Length < 1e-6
    )


class Details(BodyCase):
    def test_copy_blind_bore(self):
        source = Part.makeBox(60, 24, 10).cut(drill(depth=6))

        def result(s):
            return [centers(s), s.Volume, [f.BoundBox.ZMin for f in cylinder_walls(s)]]

        self.feature(
            "M108",
            "copy_face",
            dict(target=self.put(source), face=wall(source), x=26),
            dict(x=2),
            [[[10, 12], [36, 12]], 14400 - 300 * pi, [4, 4]],
            result,
            "Copy a blind bore by 26 mm. Check both axes, volume and both retained floor heights.",
            "Rejected an overlapping position and kept the separated copy.",
        )

    def test_pattern_follows_pitch(self):
        d = self.d
        s = Part.makeBox(90, 24, 10).cut(drill())
        stock = self.put(s)
        d.parameter("Step", "length", 16)
        uid = d.create(
            "pattern_face", "Bores", target=stock, face=wall(s), axis="ABS.X", pitch="Step", count=4
        )
        self.assertEqual(len(cylinder_walls(d.active.shapes[uid])), 4)
        self.reject(d.parameter, "Step", "length", 28)
        before = d.state()
        d.parameter("Step", "length", 22)

        def result(doc):
            shape = doc.active.shapes[uid]
            return [centers(shape), shape.Volume]

        self.check(
            "M111",
            "Repitch four imported bores from 16 to 22 and check every axis plus the total volume.",
            before,
            [[[10, 12], [32, 12], [54, 12], [76, 12]], 21600 - 1000 * pi],
            result,
            "Reduced a pitch that put the last instance beyond the carrier.",
        )

    def test_grouped_bore_move(self):
        s = Part.makeBox(60, 40, 10).cut(drill()).cut(drill(20, 29, radius=4))
        picks = [wall(s, x) for x in (10, 20)]

        def result(shape):
            return [
                centers(shape),
                shape.Volume,
                [
                    shape.isInside(Vector(x, y, 5), 1e-7, False)
                    for x, y in ((10, 12), (20, 29), (35, 10), (45, 27))
                ],
            ]

        self.feature(
            "M120",
            "group_faces",
            dict(target=self.put(s), face=picks, x=25, y=-2),
            dict(x=55),
            [[[35, 10], [45, 27]], 24000 - 410 * pi, [True, True, False, False]],
            result,
            "Move two unequal bores by (25, −2) as a single detail set. Check old and new material and volume.",
            "Reduced the travel after a placement outside the plate was refused.",
        )


class Relations(BodyCase):
    def planes(self, op, code, caption, distance, volume, expected_dot):
        d = self.d
        stock = self.put(Part.makeBox(60, 30, 10, Vector(-30, -15, 0)))
        donor = Part.makeBox(60, 30, 4, Vector(-30, -15, 10))
        donor.rotate(Vector(), Vector(1, 0, 0), 7)
        ref = self.put(donor)
        a = radians(7)
        top = Vector(0, -sin(a), cos(a))
        direction = Vector(0, cos(a), sin(a)) if op == "make_perpendicular" else top
        face = normal_face(donor, direction)
        i = next(i for i, f in enumerate(donor.Faces, 1) if f.isSame(face))
        key = face_seed(donor, f"Face{i}")
        before = d.state()
        uid = d.create(op, code, target=stock, base=ref, face="Top", face2=key)
        self.reject(d.revise, uid, base=stock, face2="Top")

        def result(doc):
            s = doc.active.shapes[uid]
            moving = normal_face(s, top)
            fixed = resolve(doc.active.shapes[ref], key)
            return [
                moving.normalAt(0, 0).dot(fixed.normalAt(0, 0)),
                top.dot(moving.CenterOfMass),
                s.Volume,
                fixed.Area,
            ]

        donor_area = 60 * (4 if op == "make_perpendicular" else 30)
        self.check(
            code,
            caption,
            before,
            [expected_dot, distance, volume, donor_area],
            result,
            "Rejected the same face as both moving and fixed support.",
        )

    def test_coplanarity(self):
        a = radians(7)
        self.planes(
            "make_coplanar",
            "M113",
            "Align the top to a donor tilted 7° and 14 mm from the origin. Check normal dot, distance, volume and donor area.",
            14,
            60 * 30 * 14 / cos(a),
            1,
        )

    def test_parallel(self):
        self.planes(
            "make_parallel",
            "M117",
            "Turn a cap parallel to the 7° donor, retaining its center height. Compare normal dot, offset, volume and donor area.",
            10 * cos(radians(7)),
            18000,
            1,
        )

    def test_perpendicular(self):
        self.planes(
            "make_perpendicular",
            "M118",
            "Turn the cap perpendicular to an inclined rear wall. Check the normal dot, offset, volume and donor area.",
            10 * cos(radians(7)),
            18000,
            0,
        )

    def test_coaxial_with_pin(self):
        d = self.d
        first = Part.makeBox(55, 30, 10).cut(drill())
        pin = Part.makeCylinder(4, 14, Vector(28, 16, -2))
        stock = self.put(first)
        ref = self.put(pin)
        before = d.state()
        uid = d.create(
            "make_coaxial", "Center", target=stock, face=wall(first), base=ref, face2=wall(pin)
        )
        self.reject(d.revise, uid, base=stock, face2="Top")

        def result(doc):
            a, b = [cylinder_walls(doc.active.shapes[k])[0].Surface for k in (uid, ref)]
            return [
                a.Axis.cross(b.Axis).Length,
                (a.Center - b.Center).cross(b.Axis).Length,
                a.Radius * 2,
                b.Radius * 2,
                centers(doc.active.shapes[uid]),
            ]

        self.check(
            "M114",
            "Align a diameter 10 bore to a diameter 8 pin. Measure axis skew, separation, both diameters and resulting center.",
            before,
            [0, 0, 10, 8, [[28, 16]]],
            result,
            "Selected the cylindrical pin after rejecting a planar support.",
            limits="Parallel initial axes.",
        )

    def test_finite_tangency(self):
        d = self.d

        def cylinder(x):
            return Part.makeCylinder(4, 20, Vector(x, 15, 13), Vector(1, 0, 0))

        stock = self.put(Part.makeBox(40, 30, 10))
        ref = self.put(cylinder(5))
        seed = wall(cylinder(5))
        before = d.state()
        uid = d.create("make_tangent", "Touch", target=stock, face="Top", base=ref, face2=seed)
        self.assertIn("misses", self.reject(d.revise, ref, brep=packed_shape(cylinder(45))))

        def result(doc):
            f = resolve(doc.active.shapes[uid], "Top")
            cyl = resolve(doc.active.shapes[ref], seed)
            dots = []
            for x in (6, 15, 24):
                u, v = cyl.Surface.parameter(Vector(x, 15, 9))
                dots.append(f.normalAt(0, 0).dot(cyl.normalAt(u, v)))
            return [f.CenterOfMass.z, f.distToShape(cyl)[0], dots]

        self.check(
            "M115",
            "Raise or lower a plane into finite contact with a horizontal cylinder. Measure height, gap and the normal dot at three stations.",
            before,
            [9, 0, [-1] * 3],
            result,
            "Restored finite overlap after a translated cylinder missed the face.",
        )

    def test_symmetric_after_datum_edit(self):
        d = self.d
        stock = self.put(Part.makeBox(28, 12, 6, Vector(-12, -6, 0)))
        plane = d.add("plane", "Median", mode="offset", plane="ABS.YZ", distance=1)
        uid = d.create(
            "make_symmetric", "Mirror walls", target=stock, face="Right", face2="Left", plane=plane
        )
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.XMax, 14)
        self.reject(d.edit, plane, distance=-15)
        before = d.state()
        d.edit(plane, distance=3)

        def result(doc):
            shape = doc.active.shapes[uid]
            x = doc.ref(plane).o[0]
            return [x - shape.BoundBox.XMin, shape.BoundBox.XMax - x, shape.CenterOfMass.x]

        self.check(
            "M116",
            "Move the symmetry datum from X = 1 to X = 3. Check the two wall offsets and the body midpoint.",
            before,
            [15, 15, 3],
            result,
            "Rejected a datum beyond the fixed wall.",
        )

    def test_offset_after_reference_edit(self):
        d = self.d
        stock = self.put(Part.makeBox(20, 12, 10))
        ref = d.create("block", "Reference", x=30, length=15, width=8, height=9)
        uid = d.create(
            "relate_offset",
            "Spacing",
            target=stock,
            face="Top",
            base=ref,
            face2="Top",
            distance="3 mm",
        )
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.ZMax, 12)
        self.reject(d.revise, uid, distance=-10)
        before = d.state()
        d.revise(ref, height=15)

        def result(doc):
            top, base = [resolve(doc.active.shapes[k], "Top").CenterOfMass.z for k in (uid, ref)]
            return [top, base, top - base]

        self.check(
            "M119",
            "Raise a reference top from 9 to 15. Compare regenerated wall heights and their signed distance.",
            before,
            [18, 15, 3],
            result,
            "Dropped a negative offset that would collapse the body.",
        )
