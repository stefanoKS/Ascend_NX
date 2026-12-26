"""Point placement, dimensional semantics and detection of ambiguous snaps."""

from math import dist, pi
import unittest

from core.units import Quantities
from sketching.driving import constrain, dimensions
from sketching.inference import infer, nearby
from sketching.geometry import anchors
from sketching.solve import solve


class LiveGeometry(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("in", {"Pitch": ("length", "25.4 mm")})

    def test_typed_sizes_in_all_quadrants_and_slot_width(self):
        for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            p = constrain(
                "rectangle",
                "center",
                [(1, 2)],
                (1 + sx, 2 + sy),
                {"width": "Pitch*2", "height": "0.5"},
                self.q,
            )
            self.assertLess(dist(p, (1 + sx * 25.4, 2 + sy * 6.35)), 1e-8)
        xy = constrain("line", "", [(3, 7)], (0, 0), {"length": "Pitch", "angle": "90 deg"}, self.q)
        self.assertLess(dist(xy, (3, 32.4)), 1e-8)
        slot = constrain("slot", "", [(10, 0), (10, 26)], (8, 15), {"width": "10 mm"}, self.q)
        self.assertLess(dist(slot, (5, 15)), 1e-8)
        radius = constrain("circle", "", [(0, 0)], (-1, 0), {"diameter": "Pitch / 2"}, self.q)
        self.assertLess(dist(radius, (-6.35, 0)), 1e-8)
        for args in ({"diameter": "0"}, {"diameter": "1 deg"}, {"diameter": "malformed"}):
            with self.assertRaises(ValueError):
                constrain("circle", "", [(0, 0)], (1, 0), args, self.q)

    def test_wrapped_arc_angles_coordinates_and_vertex_identity(self):
        arc = dict(type="arc", x=0, y=0, start=-10, end=30, radius=2)
        records = dimensions(
            arc,
            0,
            "center",
            [(0, 0), (1, 0), (0, 1)],
            [{"x": "0"}, {"radius": "Pitch*2", "start": "350 deg"}, {"end": "30"}],
            self.q,
        )
        self.assertAlmostEqual(self.q.read(arc["start"], "angle"), -pi / 18)
        self.assertEqual([d["type"] for d in records], ["distance_x", "radius"])
        self.assertEqual(records[-1]["value"], "Pitch*2")
        r = dimensions(
            dict(type="rectangle"),
            2,
            "corners",
            [(10, 20), (-10, -20)],
            [{"x": "Pitch", "y": "0"}, {}],
            self.q,
        )
        self.assertEqual(r[0]["refs"], ["origin", "3.p3"])
        self.assertEqual(r[1]["refs"], ["origin", "3.p3"])

    def test_mobile_geometry_and_normal_distance(self):
        args = dict(
            elements=[
                dict(type="line", x=-1, y=0, x2=1, y2=0),
                dict(type="sketch_point", x=0, y=1),
            ],
            relations=[dict(type="fix", refs=["1"])],
            dimensions=[dict(type="normal_distance", refs=["2.center", "1"], value="-Pitch")],
        )
        local, info = solve(args, self.q)
        self.assertEqual(info["movable"], [2])
        self.assertEqual(info["dof"], 1)
        self.assertAlmostEqual(local[1]["y"], -1)
        self.assertEqual(anchors(local, "normal_distance", ["2.center", "1"])[1], (0, 0))
        args["dimensions"].append(dict(type="distance_x", refs=["origin", "2.center"], value=0))
        self.assertEqual(solve(args, self.q)[1]["movable"], [])
        args["dimensions"][0]["label_offset"] = [0, float("nan")]
        with self.assertRaisesRegex(ValueError, "label position"):
            solve(args, self.q)

    def test_snap_inference_direction_contact_and_ambiguity(self):
        base = dict(type="line", x=2, y=2, x2=18, y2=10)

        def at(x, y):
            return dict(type="sketch_point", x=x, y=y)

        for p, expected in (
            (at(2, 2), "coincident"),
            (at(10, 6), "midpoint"),
            (at(6, 4), "point_on_curve"),
        ):
            self.assertEqual(infer([base, p], 1)[0]["type"], expected)
        self.assertFalse(infer([base, base, at(6, 4)], 2))
        self.assertFalse(infer([base, at(22, 12)], 1))
        seg = dict(type="line", x=2, y=15, x2=18, y2=23)
        self.assertEqual(infer([base, seg], 1)[0]["type"], "parallel")
        snaps = list(nearby([base], (18, 23), (2, 15)))
        self.assertIn(((18, 23), "Parallel 1"), snaps)
        circle = dict(type="circle", x=4, y=8, diameter=12)
        self.assertEqual(infer([circle, dict(circle, diameter=5)], 1)[0]["type"], "concentric")
        self.assertEqual(infer([circle, at(10, 8)], 1)[0]["type"], "point_on_curve")
