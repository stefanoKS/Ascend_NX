"""Independent coordinates, rank diagnostics and regeneration for T03."""

from copy import deepcopy
import math
import unittest

from core.units import Quantities
from sketching.solve import solve


def rule(kind, *keys, **kw):
    return dict(type=kind, refs=list(keys), **kw)


def line(x=0, y=0, x2=10, y2=0, **kwargs):
    return dict(type="line", x=x, y=y, x2=x2, y2=y2, **kwargs)


def circle(x=0, y=0, diameter=10):
    return dict(type="circle", x=x, y=y, diameter=diameter)


def length(e):
    return math.hypot(e["x2"] - e["x"], e["y2"] - e["y"])


class Equations(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Pitch": ("length", "1 in")})

    def test_vertical_from_horizontal_seed_and_conflicting_axis(self):
        args = dict(elements=[line()], relations=[rule("vertical", "1")])
        e, status = solve(args, self.q)
        self.assertEqual(status["dof"], 3)
        self.assertAlmostEqual(e[0]["x2"], 0)
        self.assertAlmostEqual(e[0]["y2"], 10)
        args["relations"].append(rule("horizontal", "1"))
        with self.assertRaisesRegex(ValueError, "Conflicting.*R1.*R2"):
            solve(args, self.q)

    def test_rank_suppression_contradiction_reference_and_raw_inputs(self):
        args = dict(
            elements=[line(y2=2)],
            relations=[rule("coincident", "1.start", "origin"), rule("horizontal", "1")],
            dimensions=[
                rule("length", "1", value="Pitch"),
                rule("distance", "1.start", "1.end", reference=True),
            ],
        )
        before = deepcopy(args)
        e, s = solve(args, self.q)
        self.assertEqual(before, args)
        self.assertAlmostEqual(e[0]["x2"], 25.4)
        self.assertAlmostEqual(e[0]["y2"], 0)
        self.assertEqual((s["state"], s["dof"]), ("defined", 0))
        self.assertAlmostEqual(s["measurements"]["D2"], 25.4)
        args["dimensions"].append(rule("length", "1", value="25.4 mm"))
        self.assertEqual(solve(args, self.q)[1]["redundant"], ["D3"])
        args["dimensions"][-1]["value"] = 30
        with self.assertRaisesRegex(ValueError, "Conflicting.*D1.*D3"):
            solve(args, self.q)
        args["dimensions"][-1]["suppressed"] = True
        args["relations"][-1]["suppressed"] = True
        e, s = solve(args, self.q)
        self.assertEqual(s["dof"], 1)
        self.assertAlmostEqual(length(e[0]), 25.4)
        args["dimensions"][0]["value"] = "12 deg"
        with self.assertRaisesRegex(ValueError, "D1.*length"):
            solve(args, self.q)

    def test_slot_construction_axis_and_spline_fit_points(self):
        slot = dict(type="slot", x=0, y=1, x2=18, y2=1, width=6)
        spline = dict(type="spline", points=[[0, 10], [12, 15], [20, 10]], closed=False)
        args = dict(
            elements=[line(x2=30, construction=True), slot, spline],
            relations=[
                rule("fix", "1"),
                rule("coincident", "1.start", "2.start"),
                rule("parallel", "1", "2"),
                rule("fix", "3.p2"),
            ],
            dimensions=[rule("length", "2", value="Pitch"), rule("width", "2", value="8 mm")],
        )
        e, s = solve(args, self.q)
        self.assertEqual(s["dof"], 4)
        self.assertAlmostEqual(length(e[1]), 25.4)
        self.assertAlmostEqual(e[1]["width"], 8)
        self.assertAlmostEqual(e[1]["y2"], 0)
        moved, _ = solve(args, self.q, drag=("3.p1", (5, 8)))
        self.assertEqual(moved[2]["points"][1], [12, 15])
        self.assertLess(math.dist(moved[2]["points"][0], [5, 8]), 1e-6)

    def test_concentric_radius_equality_and_tangent_to_edge(self):
        args = dict(
            elements=[line(x2=40), circle(10, 6), circle(16, 18), circle(30, 10)],
            relations=[
                rule("fix", "1"),
                rule("tangent", "1", "2"),
                rule("concentric", "2", "3"),
                rule("equal", "2", "4"),
            ],
            dimensions=[rule("radius", "2", value=4), rule("diameter", "3", value=4)],
        )
        e, s = solve(args, self.q)
        self.assertAlmostEqual(e[1]["y"], 4)
        self.assertAlmostEqual(e[2]["y"], 4)
        self.assertAlmostEqual(e[1]["x"], e[2]["x"])
        self.assertAlmostEqual(e[1]["diameter"], 8)
        self.assertAlmostEqual(e[3]["diameter"], 8)
        self.assertEqual(s["dof"], 3)

    def test_point_on_segment_arc_and_circle_drag(self):
        for e in (
            line(-10, 0, 10, 0),
            circle(),
            dict(type="arc", x=0, y=0, radius=5, start=0, end=180),
        ):
            args = dict(
                elements=[e, line(x=0, y=4, x2=11, y2=10)],
                relations=[rule("fix", "1"), rule("point_on_curve", "2.start", "1")],
            )
            moved, s = solve(args, self.q, drag=("2.start", (3, 4)))
            self.assertEqual(s["dof"], 3)
            self.assertAlmostEqual(moved[1]["x"], 3, places=5)
            self.assertAlmostEqual(moved[1]["y"], 0 if e["type"] == "line" else 4, places=5)
        with self.assertRaisesRegex(ValueError, "outside"):
            solve(args, self.q, drag=("2.start", (3, -4)))

    def test_signed_distances_angles_and_perpendicular(self):
        args = dict(
            elements=[line(), line(10, 0, 10, 10)],
            relations=[rule("coincident", "1.end", "2.start"), rule("perpendicular", "1", "2")],
            dimensions=[
                rule("distance_x", "origin", "1.start", value="-2 mm"),
                rule("distance_y", "origin", "1.start", value="4 mm"),
                rule("angle", "1", value="30 deg"),
                rule("length", "1", value=10),
                rule("length", "2", value=8),
                rule("angle", "1", "2", reference=True),
            ],
        )
        e, s = solve(args, self.q)
        self.assertAlmostEqual(e[0]["x"], -2)
        self.assertAlmostEqual(e[0]["y"], 4)
        self.assertAlmostEqual(e[0]["x2"], -2 + math.sqrt(75))
        self.assertAlmostEqual(e[1]["x2"], -6 + math.sqrt(75))
        self.assertAlmostEqual(s["measurements"]["D6"], 90)
        self.assertEqual(s["dof"], 0)

    def test_symmetry_midpoint_vertical_collinear_and_line_equality(self):
        args = dict(
            elements=[
                line(0, -20, 0, 20),
                line(-4, 1, -2, 3),
                line(7, 4, 8, 7),
                dict(type="sketch_point", x=0, y=2),
                line(3, 3, 1, 13),
            ],
            relations=[
                rule("fix", "1"),
                rule("symmetric", "2.start", "3.start", "1"),
                rule("midpoint", "4.center", "1"),
                rule("vertical", "2"),
                rule("collinear", "1", "5"),
                rule("equal", "2", "3"),
            ],
        )
        e, s = solve(args, self.q)
        self.assertAlmostEqual(e[1]["x"], -e[2]["x"])
        self.assertAlmostEqual(e[1]["y"], e[2]["y"])
        self.assertAlmostEqual(e[1]["x"], e[1]["x2"])
        self.assertAlmostEqual(e[3]["y"], 0)
        self.assertAlmostEqual(e[4]["x"], 0)
        self.assertAlmostEqual(e[4]["x2"], 0)
        self.assertAlmostEqual(length(e[1]), length(e[2]))
        self.assertEqual(s["dof"], 6)

    def test_invalid_references_and_expression_drivers(self):
        args = dict(
            elements=[line(x2="Pitch")], relations=[rule("fix", "1.start"), rule("horizontal", "1")]
        )
        e, s = solve(args, self.q)
        self.assertEqual(e[0]["x2"], "Pitch")
        self.assertEqual(s["dof"], 0)
        for invalid in (
            rule("fix", "2"),
            rule("tangent", "1", "1.start"),
            rule("unknown"),
            rule("vertical", "origin"),
        ):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "R1"):
                solve(dict(elements=[line()], relations=[invalid]), self.q)
