"""Measure geometric invariants of the solved sketch, including constrained drags."""

from math import sqrt

from FreeCAD import Vector
import Part

from sketching.solve import solve
from .checks import SketchCase, circle, detail, dim, evidence, line, rule, solved


def vector(e):
    return Vector(e["x2"] - e["x"], e["y2"] - e["y"], 0)


class Constraints(SketchCase):
    def test_drag_a_coincident_join_on_its_support(self):
        d = self.d
        args = dict(
            elements=[line(-15, 3, 19, 3, construction=True), line(0, 3, 4, 11), line(-6, 9, 0, 3)],
            relations=[
                rule("fix", "1"),
                rule("point_on_curve", "2.start", "1"),
                rule("coincident", "2.start", "3.end"),
            ],
        )
        uid = self.sketch(**args)
        self.invalid(lambda: solve(args, d.result.quantities, drag=("1", (0, 0))), "point")
        before = d.state()
        moved, _ = solve(args, d.result.quantities, drag=("2.start", (8, 7)))
        d.revise(uid, elements=moved)

        def join(doc):
            _, a, b = solved(doc, uid)
            return [a["x"], a["y"], b["x2"], b["y2"], len(doc.active.shapes[uid].Edges)]

        evidence(
            d,
            before,
            "K024",
            "Drag a shared endpoint toward (8, 7) while constraining it to the construction line Y = 3.",
            [8, 3, 8, 3, 2],
            join,
            "Rejected a whole-line drag and dragged its endpoint.",
        )

    def test_horizontal_and_vertical_on_a_tilted_support(self):
        d = self.d
        plane = d.add("csys", "Slope", angles=(30, 0, 25)) + ".XY"
        elements = [line(0, 0, 12, 1), line(12, 0, 11, 8)]
        rules = [rule("horizontal", "1"), rule("vertical", "2")]
        self.invalid(
            lambda: self.sketch(elements, plane=plane, relations=[*rules, rule("horizontal", "2")]),
            "Conflicting",
        )
        before = d.state()
        uid = self.sketch(elements, plane=plane, relations=rules)

        def axes(doc):
            f = doc.ref(plane)
            edges = doc.active.shapes[uid].Edges
            tangent = [e.tangentAt(e.FirstParameter) for e in edges]
            return [max(abs(t.dot(Vector(*axis))) for t in tangent) for axis in (f.x, f.y, f.z)]

        evidence(
            d,
            before,
            "K025",
            "Align two skewed segments on a plane tilted 30° and turned 25°. Check maximum tangent projections onto its axes.",
            [1, 1, 0],
            axes,
            "Dropped the contradictory horizontal constraint from the vertical line.",
        )

    def test_parallel_and_normal_follow_angular_edit(self):
        d = self.d
        elements = [line(0, 0, 10, 0), line(0, 4, 11, 5), line(-2, 0, -2, 8)]
        relations = [
            rule("parallel", "1", "2"),
            rule("perpendicular", "1", "3"),
            rule("fix", "1.start"),
        ]
        dims = [dim("length", 12, "1"), dim("angle", 10, "1")]
        uid = self.sketch(elements, relations=relations, dimensions=dims)
        self.invalid(lambda: d.revise(uid, dimensions=[dims[0], dim("angle", "3 mm", "1")]))
        before = d.state()
        d.revise(uid, dimensions=[dims[0], dim("angle", 30, "1")])

        def errors(doc):
            a, b, c = [vector(e).normalize() for e in solved(doc, uid)]
            return [a.y, a.cross(b).Length, a.dot(c)]

        evidence(
            d,
            before,
            "K026",
            "Turn a driver to 30°. Measure its Y component and the parallel cross and perpendicular dot residuals.",
            [0.5, 0, 0],
            errors,
            "Replaced a length used as an angle with degrees.",
        )

    def test_drag_concentric_center_and_collinear_segment(self):
        d = self.d
        args = dict(
            elements=[circle(5, 6, 10), circle(5, 6, 4), line(-4, -2, 5, -2), line(7, -2, 11, -2)],
            relations=[rule("concentric", "1", "2"), rule("fix", "3"), rule("collinear", "3", "4")],
        )
        uid = self.sketch(**args)
        self.invalid(lambda: solve(args, d.result.quantities, drag=("9.center", (7, 8))))
        updated, _ = solve(args, d.result.quantities, drag=("1.center", (9, 12)))
        updated, _ = solve(
            dict(args, elements=updated), d.result.quantities, drag=("4.end", (16, 2))
        )
        before = d.state()
        d.revise(uid, elements=updated)

        def positions(doc):
            a, b, _, c = solved(doc, uid)
            return [
                a["x"],
                a["y"],
                a["diameter"],
                b["x"],
                b["y"],
                b["diameter"],
                c["x"],
                c["y"],
                c["x2"],
                c["y2"],
            ]

        evidence(
            d,
            before,
            "K027",
            "Drag the concentric center to (9, 12) and pull a collinear end toward (16, 2) off its Y = −2 axis.",
            [9, 12, 10, 9, 12, 4, 7, -2, 16, -2],
            positions,
            "Selected a valid center after an unknown point was refused.",
        )

    def test_equal_lengths_and_radii(self):
        d = self.d
        d.parameter("Size", "length", 6)
        elements = [line(-5, 0, 5, 1), line(14, 4, 16, 11), circle(0, 26, 8), circle(40, 28, 10)]
        uid = self.sketch(
            elements,
            relations=[rule("equal", "1", "2"), rule("equal", "3", "4")],
            dimensions=[dim("length", "Size", "1"), dim("radius", "Size / 2", "3")],
        )
        self.invalid(lambda: d.parameter("Size", "angle", 40))
        before = d.state()
        d.parameter("Size", "length", 12)

        def sizes(doc):
            edges = doc.active.shapes[uid].Edges
            return [
                sorted(e.Length for e in edges if isinstance(e.Curve, Part.Line)),
                sorted(e.Curve.Radius for e in edges if isinstance(e.Curve, Part.Circle)),
            ]

        evidence(
            d,
            before,
            "K028",
            "Use one 12 mm parameter for equal lines and equal circle diameters. Check both edge lengths and radii.",
            [[12, 12], [6, 6]],
            sizes,
            "Reverted an invalid angle declaration and edited the length parameter.",
        )

    def test_symmetric_points_and_midpoint(self):
        d = self.d
        datum = line(0, -10, 0, 14, construction=True)
        point = dict(type="sketch_point", x=0, y=0)
        rules = [
            rule("fix", "1"),
            rule("symmetric", "2.center", "3.center", "1"),
            rule("midpoint", "4.center", "1"),
        ]
        dims = [
            dim("distance_x", -8, "origin", "2.center"),
            dim("distance_y", 4, "origin", "2.center"),
        ]
        uid = self.sketch(
            [datum, circle(-7, 3, 2), circle(7, 4, 2), point], relations=rules, dimensions=dims
        )
        self.invalid(
            lambda: d.revise(uid, relations=[*rules, rule("fix", "4.center")]), "Conflicting"
        )
        before = d.state()
        d.revise(uid, dimensions=[dim("distance_x", -12, "origin", "2.center"), dims[1]])

        def points(doc):
            return [[e["x"], e["y"]] for e in solved(doc, uid)[1:]]

        evidence(
            d,
            before,
            "K030",
            "Drive one symmetric circle center to (−12, 4) and inspect the opposite center and the construction-line midpoint.",
            [[-12, 4], [12, 4], [0, 2]],
            points,
            "Removed a conflicting fixed point at the old midpoint seed.",
        )

    def test_fix_release_and_full_definition(self):
        d = self.d
        uid = self.sketch([line(0, 0, 12, 0)])
        first = detail(d, uid)["dof"]
        freeze = rule("fix", "1")
        d.revise(uid, relations=[freeze])
        locked = detail(d, uid)["dof"]
        self.invalid(lambda: d.revise(uid, relations=[rule("fix", "3")]))
        before = d.state()
        d.revise(uid, relations=[dict(freeze, suppressed=True)])

        def release(doc):
            item = detail(doc, uid)
            return [first, locked, item["dof"], item["movable"]]

        evidence(
            d,
            before,
            "K031",
            "Read line freedom before fixing, while fixed and after suppressing Fix, then inspect movable rows.",
            [4, 0, 4, [1]],
            release,
            "Selected the existing row after an absent Fix reference was refused.",
        )
        rules = [rule("coincident", "1.start", "origin"), rule("horizontal", "1")]
        d.revise(uid, relations=rules)
        free = detail(d, uid)["dof"]
        self.invalid(lambda: d.revise(uid, dimensions=[dim("length", "12 deg", "1")]))
        before = d.state()
        d.revise(uid, dimensions=[dim("length", 14, "1")])

        def defined(doc):
            item = detail(doc, uid)
            return [
                free,
                item["dof"],
                item["state"],
                item["movable"],
                doc.active.shapes[uid].Length,
            ]

        evidence(
            d,
            before,
            "K036",
            "Anchor and level a segment, then remove its last freedom by setting length 14.",
            [1, 0, "defined", [], 14],
            defined,
            "Replaced an angular entry with a length.",
        )

    def test_driving_dimensions_and_read_only_measurement(self):
        d = self.d
        elements = [line(0, 0, 10, 2), circle(22, 3, 4), circle(35, 12, 8)]
        dims = [
            dim("distance_x", -3, "origin", "1.start"),
            dim("distance_y", 2, "origin", "1.start"),
            dim("length", 10, "1"),
            dim("angle", 30, "1"),
            dim("diameter", 6, "2"),
            dim("radius", 5, "3"),
        ]
        self.invalid(
            lambda: self.sketch(elements, dimensions=[*dims, dim("angle", 45, "1")]), "Conflicting"
        )
        before = d.state()
        uid = self.sketch(elements, dimensions=dims)

        def sizes(doc):
            a, b, c = solved(doc, uid)
            return [a["x"], a["y"], a["x2"], a["y2"], b["diameter"], c["diameter"]]

        evidence(
            d,
            before,
            "K032",
            "Drive X and Y distances, 10 mm length, 30° angle, diameter 6 and radius 5. Check endpoints and diameters.",
            [-3, 2, -3 + 5 * sqrt(3), 7, 6, 10],
            sizes,
            "Removed a contradictory angle before committing.",
        )
        first = detail(d, uid)["dof"]
        self.invalid(
            lambda: d.revise(
                uid, dimensions=[*dims, rule("distance", "1.start", "7.end", reference=True)]
            )
        )
        before = d.state()
        d.revise(uid, dimensions=[*dims, rule("distance", "1.start", "1.end", reference=True)])

        def reference(doc):
            item = detail(doc, uid)
            return [first, item["dof"], item["measurements"]["D7"], item["redundant"]]

        evidence(
            d,
            before,
            "K033",
            "Add a reference distance across the line. Compare freedom before and after, measured length and redundant equations.",
            [4, 4, 10, []],
            reference,
            "Replaced a missing reference point with the line end.",
        )

    def test_conflicting_vs_redundant_diagnostics(self):
        d = self.d
        dims = [dim("length", 9, "1"), dim("length", 9, "1")]
        uid = self.sketch([line(0, 0, 9, 0)], dimensions=dims)
        duplicate = detail(d, uid)["redundant"]
        failed = dim("length", 13, "1")
        message = self.invalid(lambda: d.revise(uid, dimensions=[dims[0], failed]), "Conflicting")
        before = d.state()
        d.revise(uid, dimensions=[dims[0], dict(failed, suppressed=True)])

        def result(doc):
            return [
                duplicate,
                "D1" in message and "D2" in message,
                detail(doc, uid)["redundant"],
                doc.active.shapes[uid].Length,
            ]

        evidence(
            d,
            before,
            "K037",
            "Duplicate a 9 mm length and then set its copy to 13 mm. Check the redundant row and both conflict labels.",
            [["D2"], True, [], 9],
            result,
            "Suppressed the conflicting copy and verified the original length.",
        )
