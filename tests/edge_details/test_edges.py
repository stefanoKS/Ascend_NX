"""Independent section, tangent, volume and persistence checks on exact solids."""

from math import pi, sqrt, tan, radians
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.design import index, packed_shape
from core.model import Document
from exchange.step import read_step

LOSS = 1 - pi / 4


class EdgeTests(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)
        self.b = self.d.create("block", "Stock", length=30, width=20, height=10)

    def feature(self, op="fillet", **args):
        data = dict(target=self.b)
        if op != "face_blend":
            data["edges"] = [[0, 0, 5]]
        return self.d.create(op, "Detail " + str(self.d.depth), **(data | args))

    def reject(self, op="fillet", **args):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.feature(op, **args)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def part(self, key):
        shape = self.d.active.shapes[key]
        self.assertEqual(len(shape.Solids), 1)
        self.assertTrue(shape.isValid())
        shape.check(True)
        return shape

    def test_linear_variable_radius_reverse_and_tangency(self):
        d = self.d
        d.parameter("Finish", "length", "4 mm")
        uid = self.feature(
            blend_type="Variable", radius=1, end_radius="Finish", interpolation="Linear"
        )
        body = self.part(uid)
        self.assertAlmostEqual(body.Volume, 6000 - 10 * LOSS * 7, 6)
        (patch,) = [f for f in body.Faces if isinstance(f.Surface, Part.BSplineSurface)]
        for z in (1, 2.5, 5, 7, 9):
            r = 1 + 0.3 * z
            x = r * (1 - 1 / sqrt(2))
            self.assertLess(patch.distToShape(Part.Vertex(Vector(x, x, z)))[0], 1e-6)
            for p, n in ((Vector(r, 0, z), Vector(0, -1, 0)), (Vector(0, r, z), Vector(-1, 0, 0))):
                normal = patch.normalAt(*patch.Surface.parameter(p))
                self.assertGreater(normal.dot(n), 1 - 1e-8)
        d.revise(uid, reverse=True)
        reversed_body = self.part(uid)
        self.assertTrue(body.isInside(Vector(0.5, 0.5, 1), 1e-7, False))
        self.assertFalse(reversed_body.isInside(Vector(0.5, 0.5, 1), 1e-7, False))
        d.parameter("Finish", "length", "2 mm")
        self.assertAlmostEqual(self.part(uid).Volume, 6000 - 10 * LOSS * 7 / 3, 6)
        d.undo()
        self.assertAlmostEqual(self.part(uid).Volume, body.Volume, 6)

    def test_stop_short_interior_stations_native_and_step(self):
        d = self.d
        imported = d.create("imported", "Original", brep=packed_shape(Part.makeBox(30, 20, 10)))
        d.commit(
            d.plan_feature(
                "fillet",
                "Round",
                dict(
                    target=imported,
                    edges=[[0, 0, 5]],
                    blend_type="Variable",
                    radius=1,
                    end_radius=2,
                    radius_points=[[50, 3]],
                    start_stop=1,
                    end_stop=3,
                ),
            )
        )
        uid = d.design[d.target]["features"][-1]["id"]
        expected = 6000 - 3 * LOSS * (3 + 4 * 13 / 35 + 6 + 13 / 35)
        body = self.part(uid)
        self.assertAlmostEqual(body.Volume, expected, 6)
        self.assertTrue(body.isInside(Vector(0.1, 0.1, 0.5), 1e-7, False))
        self.assertFalse(body.isInside(Vector(0.1, 0.1, 4), 1e-7, False))
        self.assertTrue(body.isInside(Vector(0.1, 0.1, 8), 1e-7, False))
        patches = [f for f in body.Faces if isinstance(f.Surface, Part.BSplineSurface)]
        self.assertEqual(len(patches), 2)
        at = 3 * (1 - 1 / sqrt(2))
        p = Vector(at, at, 4)
        normals = []
        for f in patches:
            self.assertLess(f.distToShape(Part.Vertex(p))[0], 1e-6)
            normals.append(f.normalAt(*f.Surface.parameter(p)))
        self.assertGreater(normals[0].dot(normals[1]), 1 - 1e-8)
        with TemporaryDirectory() as td:
            path = Path(td) / "Variable.FCStd"
            d.save(path)
            reopened = Document.open(path)
            try:
                self.assertAlmostEqual(reopened.active.shapes[uid].Volume, expected, 6)
                reopened.export_step(path.with_suffix(".step"))
                root, products, _ = read_step(path.with_suffix(".step"))
                solids = [
                    r["shape"]
                    for r in products[root]["bodies"]
                    if any(isinstance(f.Surface, Part.BSplineSurface) for f in r["shape"].Faces)
                ]
                self.assertEqual(len(solids), 1)
                self.assertAlmostEqual(solids[0].Volume, expected, 5)
            finally:
                reopened.close()

    def test_edge_pair_survives_changed_dimensions_and_rejects_split(self):
        d = self.d
        uid = self.feature(edges=[[30, 20, 5]], radius=2, start_stop=1, end_stop=2)
        data = index(d.design[d.target]["features"])[uid]["args"]
        self.assertEqual(data["edge_refs"][0]["supports"][1:], ["Back", "Right"])
        d.revise(self.b, length=36, width=24, height=4)
        body = self.part(uid)
        self.assertAlmostEqual(body.Volume, 36 * 24 * 4 - 4 * LOSS)
        self.assertFalse(body.isInside(Vector(35.9, 23.9, 1.5), 1e-7, False))
        self.assertTrue(body.isInside(Vector(35.9, 23.9, 3), 1e-7, False))
        d.undo()
        self.assertAlmostEqual(self.part(uid).Volume, 6000 - 28 * LOSS)
        # A notch separates portions of the same two planes. A prior support
        # pair must not resolve arbitrarily to either portion of the corner.
        plain = Part.makeBox(30, 20, 10)
        a = d.create("imported", "Raw", brep=packed_shape(plain))
        self.feature(target=a, radius=0.5)
        split = plain.cut(Part.makeBox(6, 6, 2, Vector(-3, -3, 4)))
        before = d.state()
        with self.assertRaisesRegex(ValueError, "split|supports"):
            d.revise(a, brep=packed_shape(split))
        self.assertEqual(before, d.state())

    def test_asymmetric_distance_angle_and_shared_corners(self):
        h = self.feature("chamfer", chamfer_type="Two distances", distance=2, distance2=4)
        body = self.part(h)
        self.assertAlmostEqual(body.Volume, 5960)
        self.assertTrue(body.isInside(Vector(2.1, 0.1, 4), 1e-7, False))
        self.d.revise(h, reverse=True)
        self.assertFalse(self.part(h).isInside(Vector(2.1, 0.1, 4), 1e-7, False))
        a = self.feature(
            "chamfer",
            chamfer_type="Distance and angle",
            distance=2,
            angle=30,
            start_stop=1,
            end_stop=3,
        )
        self.assertAlmostEqual(self.part(a).Volume, 6000 - 12 * tan(radians(30)))
        self.assertTrue(self.part(a).isInside(Vector(0.1, 0.1, 8), 1e-7, False))
        ring = self.feature(
            "chamfer",
            edges=[[15, 0, 10], [30, 10, 10], [15, 20, 10], [0, 10, 10]],
            chamfer_type="Two distances",
            distance=2,
            distance2=3,
        )
        # Four triangular prisms overlap by four corner pyramids.
        self.assertAlmostEqual(self.part(ring).Volume, 6000 - (100 * 3 - 4 * 4))

    def test_bore_and_shaft_chamfers_follow_radial_dimension(self):
        d = self.d
        h = d.create("hole", "Bore", target=self.b, x=12, y=10, diameter=10)
        bevel = self.feature(
            "chamfer",
            target=h,
            edges=[[12, 15, 10]],
            chamfer_type="Distance and angle",
            distance=2,
            angle=45,
        )
        self.assertAlmostEqual(self.part(bevel).Volume, 6000 - pi * 250 - 4 * pi * (5 + 2 / 3))
        d.revise(h, diameter=12)
        self.assertAlmostEqual(self.part(bevel).Volume, 6000 - pi * 360 - 4 * pi * (6 + 2 / 3))
        shaft = d.create("cylinder", "Pin", diameter=20, height=10)
        top = self.feature(
            "chamfer",
            target=shaft,
            edges=[[0, 10, 10]],
            chamfer_type="Two distances",
            distance=2,
            distance2=3,
        )
        self.assertAlmostEqual(self.part(top).Volume, 1000 * pi - 6 * pi * (10 - 2 / 3))
        self.reject(
            "chamfer",
            target=shaft,
            edges=[[0, 10, 10]],
            chamfer_type="Two distances",
            distance=2,
            distance2=3,
            start_stop=1,
        )

    def test_face_blend_selection_and_tangent_chain(self):
        uid = self.feature(
            "face_blend",
            face=["Top", "Right"],
            blend_type="Variable",
            interpolation="Linear",
            radius=1,
            end_radius=2,
            start_stop=3,
            end_stop=2,
        )
        self.assertAlmostEqual(self.part(uid).Volume, 6000 - LOSS * 15 * 7 / 3, 6)
        corners = [[x, y, 5] for x in (0, 30) for y in (0, 20)]
        round_body = self.feature(edges=corners, radius=3)
        rim = self.feature(target=round_body, edges=[[15, 0, 10]], edge_rule="Tangent", radius=0.5)
        result = self.part(rim)
        tori = [f for f in result.Faces if isinstance(f.Surface, Part.Toroid)]
        self.assertEqual(len(tori), 4)
        self.assertTrue(all(abs(f.Surface.MinorRadius - 0.5) < 1e-7 for f in tori))
        self.reject("face_blend", face=["Top", "Bottom"], blend_type="Variable")
        self.reject("face_blend", face=["Top", "Back"], start_stop=20, end_stop=11)

    def test_invalid_inputs_are_atomic(self):
        for args in (
            dict(start_stop=-1),
            dict(end_stop=10),
            dict(radius=80),
            dict(radius_points=[[50, 2], [40, 1]]),
            dict(radius_points=[[50, -4]]),
            dict(radius_points=[[100, 1]]),
            dict(end_radius=0),
            dict(edges=[]),
            dict(edges=[[0, 0, 0]]),
            dict(edge_refs=[{"seed": [0, 0, 5], "supports": ["bad", "pair", "names"]}]),
        ):
            self.reject(blend_type="Variable", **args)
        self.reject("chamfer", chamfer_type="Distance and angle", angle=90)
        self.reject("chamfer", chamfer_type="Two distances", distance2=-2)
