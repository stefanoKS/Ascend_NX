"""Exact direct and parametric repeats with persistent axis and assembly references."""

from math import pi, sqrt
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from FreeCAD import Vector
import Part

from assembly.actions import add_component, constrain
from core.cad_values import center_of_mass, bounds
from core.design import packed_shape
from core.model import Document
from core.topology import axis_reference
from direct.seeds import face_options
from exchange.step import read_step


class Patterns(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def add(self, op, **params):
        return self.d.create(op, op + " " + str(self.d.depth), **params)

    def reject(self, op, **args):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.add(op, **args)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def part(self, key):
        result = self.d.active.shapes[key]
        self.assertTrue(result.isValid())
        return result

    def centers(self, key):
        return [tuple(round(v, 6) for v in center_of_mass(body)) for body in self.part(key).Solids]

    def stock(self):
        return self.add("block", x=-45, y=-40, z=0, length=90, width=80, height=10)

    def seed(self):
        return self.add("block", x=8, y=-1, z=0, length=4, width=2, height=2)

    def test_grid_suppression_override_symmetry_and_stagger(self):
        b = self.seed()
        pattern = self.add(
            "body_pattern",
            target=b,
            count=3,
            spacing="Span",
            span=16,
            symmetric=True,
            count2=3,
            pitch2=10,
            symmetric2=True,
            stagger=True,
            skip="4,8",
            overrides=[[6, 0, 1, 3, 0]],
        )
        self.assertEqual(
            self.centers(pattern),
            [(10, 0, 1), (18, 0, 1), (2, 0, 1), (22, 10, 1), (6, 11, 4), (14, -10, 1), (6, -10, 1)],
        )
        self.assertAlmostEqual(self.part(pattern).Volume, 112)
        for values in (
            dict(symmetric=True, count=2),
            dict(count2=2, axis2="ABS.X"),
            dict(skip="1"),
            dict(skip="2", overrides=[[2, 1, 0, 0, 0]]),
            dict(overrides=[[3, 0, 0, 0]]),
            dict(skip="2,3"),
        ):
            self.reject("body_pattern", target=b, **values)

    def test_regular_polygon_spiral_and_axial_pitch(self):
        b = self.seed()
        p = self.add("body_pattern", target=b, axis="ABS.Z", count=4, layout="Polygon", per_side=2)
        self.assertEqual(
            self.centers(p),
            [
                (10, 0, 1),
                (5, 5, 1),
                (0, 10, 1),
                (-5, 5, 1),
                (-10, 0, 1),
                (-5, -5, 1),
                (0, -10, 1),
                (5, -5, 1),
            ],
        )
        self.assertAlmostEqual(bounds(self.part(p).Solids[2]).YLength, 4)
        self.d.revise(p, orientation="Fixed")
        self.assertAlmostEqual(bounds(self.part(p).Solids[2]).YLength, 2)
        s = self.add(
            "body_pattern", target=b, axis="ABS.Z", count=5, layout="Spiral", radial_pitch=8
        )
        self.assertEqual(
            self.centers(s), [(10, 0, 1), (0, 12, 1), (-14, 0, 1), (0, -16, 1), (18, 0, 1)]
        )
        h = self.add(
            "body_pattern", target=b, axis="ABS.Z", count=5, layout="Helix", rise=8, reverse=True
        )
        self.assertEqual(
            self.centers(h), [(10, 0, 1), (0, -10, 3), (-10, 0, 5), (0, 10, 7), (10, 0, 9)]
        )
        self.reject("body_pattern", target=b, axis="ABS.Z", layout="Circular", angle=90, count=5)
        self.reject(
            "body_pattern", target=b, axis="ABS.Z", layout="Spiral", radial_pitch=-30, count=3
        )

    def test_arc_length_path_fill_and_follow(self):
        b = self.seed()
        arc = self.add("curve_arc", radius=10, start=0, end=90)
        p = self.add(
            "body_pattern",
            target=b,
            layout="Along Curve",
            axis="ABS.Z",
            count=3,
            path=arc,
            spacing="Fill",
        )
        v = round(sqrt(50), 6)
        self.assertEqual(self.centers(p), [(10, 0, 1), (v, v, 1), (0, 10, 1)])
        self.assertAlmostEqual(bounds(self.part(p).Solids[-1]).YLength, 4)
        self.assertIn(arc, self.d.active.outputs)
        self.d.revise(arc, end=180)
        self.assertEqual(self.centers(p), [(10, 0, 1), (0, 10, 1), (-10, 0, 1)])
        self.d.revise(p, spacing="Pitch", pitch=f"{pi * 2.5:.15g} mm", orientation="Fixed")
        self.assertEqual(self.centers(p), [(10, 0, 1), (v, v, 1), (0, 10, 1)])
        self.assertAlmostEqual(bounds(self.part(p).Solids[-1]).YLength, 2)
        circle = self.add("curve_circle", radius=10)
        full = self.add(
            "body_pattern",
            target=b,
            layout="Along Curve",
            axis="ABS.Z",
            count=4,
            path=circle,
            spacing="Fill",
        )
        self.assertEqual(self.centers(full), [(10, 0, 1), (0, 10, 1), (-10, 0, 1), (0, -10, 1)])
        self.reject(
            "body_pattern",
            target=b,
            layout="Along Curve",
            axis="ABS.Z",
            count=3,
            path=arc,
            pitch=20,
        )

    def test_mixed_geometry_and_explicit_multi_body_pattern(self):
        a, b = self.seed(), self.add("cylinder", x=10, y=8, diameter=4, height=4)
        line = self.add("curve_line", x=0, y=0, z=0, x2=3, y2=0, z2=0)
        g = self.add(
            "geometry_pattern",
            targets=[a, line],
            layout="Circular",
            axis="ABS.Z",
            count=4,
            spacing="Fill",
            skip="3",
        )
        self.assertEqual(len(self.part(g).Solids), 3)
        self.assertEqual(len(self.part(g).Edges), 39)
        body = self.add(
            "body_pattern", target=b, targets=[a], count=4, axis="ABS.X", spacing="Span", span=60
        )
        self.assertEqual(len(self.part(body).Solids), 8)
        self.assertFalse({a, b} & self.d.active.outputs.keys())
        self.assertAlmostEqual(self.part(body).Volume, 4 * (16 + 16 * pi))

    def test_grouped_boolean_features_mirror_and_boss(self):
        a = self.stock()
        h1 = self.add("hole", target=a, diameter=4, x=10, y=0)
        h2 = self.add("hole", target=h1, diameter=2, x=20, y=0)
        group = self.add(
            "pattern",
            target=h2,
            base=h1,
            targets=[h1],
            axis="ABS.Z",
            count=4,
            layout="Circular",
            spacing="Fill",
        )
        self.assertAlmostEqual(self.part(group).Volume, 72000 - 200 * pi)
        for x, y in ((10, 0), (0, 10), (-20, 0), (0, -20)):
            self.assertFalse(self.part(group).isInside(Vector(x, y, 5), 1e-7, False))
        mirror = self.add("mirror", target=h2, base=h1, targets=[h1], plane="ABS.YZ")
        self.assertAlmostEqual(self.part(mirror).Volume, 72000 - 100 * pi)
        self.assertEqual(self.d.active.anchors[mirror + ".Axis"].o, (-20, 0, 10))
        self.d.revise(h1, diameter=6)
        self.assertAlmostEqual(self.part(group).Volume, 72000 - 400 * pi)
        self.assertAlmostEqual(self.part(mirror).Volume, 72000 - 200 * pi)
        self.reject("pattern", target=h2, base=h1, targets=[mirror])
        boss = self.add("boss", target=a, plane=a + ".Top", x=-20, y=0, diameter=6, height=4)
        copies = self.add("pattern", target=boss, count=3, pitch=12)
        self.assertAlmostEqual(self.part(copies).Volume, 72000 + 108 * pi)

    def test_imported_face_group_and_direct_mirror(self):
        plate = Part.makeBox(90, 80, 10, Vector(-45, -40, 0))
        for x in (10, 20):
            plate = plate.cut(Part.makeCylinder(2, 10, Vector(x, 0, 0)))
        a = self.add("imported", brep=packed_shape(plate))
        keys = [key for key, _ in face_options(self.part(a), "pattern_face")]
        p = self.add(
            "pattern_face",
            target=a,
            face=keys,
            layout="Circular",
            axis="ABS.Z",
            spacing="Fill",
            count=4,
            skip="3",
        )
        self.assertAlmostEqual(self.part(p).Volume, 72000 - 240 * pi)
        self.assertNotIn(p + ".Axis3", self.d.active.anchors)
        self.assertIn(p + ".Axis4", self.d.active.anchors)
        self.d.revise(p, skip="")
        self.assertAlmostEqual(self.part(p).Volume, 72000 - 320 * pi)
        m = self.add("mirror_face", target=a, face=keys, plane="ABS.YZ")
        self.assertAlmostEqual(self.part(m).Volume, 72000 - 160 * pi)
        self.reject("pattern_face", target=a, face=keys, count=2, pitch=50)

    def test_skips_do_not_rebind_mates_native_and_step(self):
        d = self.d
        base = d.commit(add_component(d, "Carrier", new_name="Plate", fixed=True))
        d.make_work_part(base)
        stock = self.stock()
        d.parameter("Spacing", "length", "12 mm")
        h = self.add("hole", target=stock, x=-25, y=0, diameter=4)
        p = self.add("pattern", target=h, base=stock, count=5, pitch="Spacing", skip="2")
        wall = next(
            f
            for f in self.part(p).Faces
            if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Center.x - 11) < 1e-6
        )
        self.assertEqual(axis_reference(d.active, p, wall), p + ".Axis4")
        d.make_work_part("")
        pin = d.commit(add_component(d, "Pin", new_name="Dowel"))
        d.make_work_part(pin)
        self.add("cylinder", diameter=4, height=10)
        d.make_work_part("")
        d.commit(constrain(d, "Coaxial", pin, base, "ABS.Z", p + ".Axis4"))
        self.assertEqual(d.active.poses[pin].o[:2], (11, 0))
        d.make_work_part(base)
        original = d.active.versions[p]
        d.parameter("Unused", "length", "8 mm")
        self.assertIs(d.active.versions[p], original)
        self.assertIn(p + ".Axis4", d.active.anchors)
        self.assertNotIn(p + ".Axis2", d.active.anchors)
        self.assertEqual(d.model.parts["root"].poses[pin].o[:2], (11, 0))
        d.revise(p, skip="3")
        d.parameter("Spacing", "length", "13 mm")
        self.assertEqual(d.model.parts["root"].poses[pin].o[:2], (14, 0))
        d.revise(p, overrides=[[4, 1, 2, 0, 0]])
        self.assertEqual(d.model.parts["root"].poses[pin].o[:2], (15, 2))
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(p, skip="4", overrides=[])
        self.assertEqual((d.state(), d.depth), before)
        d.undo()
        self.assertEqual(d.model.parts["root"].poses[pin].o[:2], (14, 0))
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Locations.FCStd"
            d.save(path)
            other = Document.open(path)
            try:
                self.assertEqual(other.active.poses[pin].o[:2], (15, 2))
                output = path.with_suffix(".step")
                other.export_step(output)
                root, products, _ = read_step(output)
                self.assertEqual(len(products[root]["children"]), 2)
                bodies = [b["shape"] for product in products.values() for b in product["bodies"]]
                self.assertEqual(len(bodies), 2)
                self.assertAlmostEqual(max(b.Volume for b in bodies), 72000 - 160 * pi, 5)
            finally:
                other.close()

    def test_symbolic_threads_follow_skips_mirror_and_cached_refresh(self):
        d = self.d
        a = self.stock()
        h = self.add(
            "threaded_hole",
            target=a,
            centers=[[-30, 10], [-30, -10]],
            length=6,
            fastener="M6",
            representation="Symbolic",
        )
        p = self.add("pattern", target=h, pitch=12, count=4, skip="3")
        self.assertEqual(len(d.active.decorations[p].Edges), 6)
        self.assertEqual(d.active.anchors[p + ".Axis4"].o, (6, 10, 10))
        old = d.active.versions[p]
        d.parameter("Unused", "length", "5 mm")
        self.assertIs(d.active.versions[p], old)
        self.assertEqual(len(d.active.decorations[p].Edges), 6)
        self.assertAlmostEqual(self.part(p).Volume, 72000 - 375 * pi)
        m = self.add("mirror", target=h, base=a, plane="ABS.YZ")
        self.assertEqual(len(d.active.decorations[m].Edges), 4)
        self.assertEqual(d.active.anchors[m + ".Axis2"].o, (30, -10, 10))
        self.assertAlmostEqual(self.part(m).Volume, 72000 - 250 * pi)

    def test_row_axis_id_survives_first_count_change(self):
        a = self.stock()
        h = self.add("hole", target=a, x=-20, y=-10, diameter=4)
        p = self.add("pattern", target=h, pitch=10, count=3, count2=2, pitch2=20, skip="2")
        key = p + ".Axis1002"
        self.assertEqual(self.d.active.anchors[key].o, (-10, 10, 10))
        self.d.revise(p, count=5, skip="3")
        self.assertEqual(self.d.active.anchors[key].o, (-10, 10, 10))

    def test_no_missing_member_of_a_multi_bore_cut(self):
        a = self.stock()
        h = self.add("hole", target=a, centers=[[-25, 0], [20, 0]], diameter=4)
        self.reject("pattern", target=h, pitch=30, count=2)
        self.reject("pattern", target=h, pitch=2, count=2)
        p = self.add("pattern", target=h, pitch=8, count=2)
        self.assertAlmostEqual(self.part(p).Volume, 72000 - 160 * pi)
