"""Associative sketch supports, references and exact curve measurements."""

from math import pi, sqrt
from FreeCAD import Vector
import Part
from core.frames import ABS
from core.organize import modify
from sketching.references import reference
from .checks import SketchCase, circle, dim, evidence, line, rule


def vertices(doc, uid):
    return sorted(list(v.Point) for v in doc.active.shapes[uid].Vertexes)


class Placement(SketchCase):
    def test_reattach_to_principal_plane(self):
        d = self.d
        plane = d.add("plane", "Seat", mode="offset", plane="ABS.XY", distance=3)
        args = dict(elements=[line(0, 0, 8, 6)], dimensions=[dim("length", 10, "1")])
        self.invalid(lambda: self.sketch(**args, plane="Missing"))
        uid = self.sketch(**args, plane=plane)
        self.assertEqual(vertices(d, uid), [[0, 0, 3], [8, 6, 3]])
        before = d.state()
        d.edit(plane, distance=7)
        evidence(
            d,
            before,
            "K001",
            "Attach a segment to a datum at Z = 3, move the datum to Z = 7 and measure both ends.",
            [[0, 0, 7], [8, 6, 7]],
            lambda doc: vertices(doc, uid),
            "Used the offset datum after rejecting a missing support.",
        )
        self.invalid(lambda: d.revise(uid, plane="ABS.YZ", horizontal="ABS.X"))
        before = d.state()
        d.revise(uid, plane="ABS.YZ", horizontal="ABS.Y")

        def location(doc):
            return [vertices(doc, uid), doc.active.shapes[uid].Length]

        evidence(
            d,
            before,
            "K005",
            "Reattach the 8 by 6 segment to YZ with horizontal Y. Measure both ends and its driven length.",
            [[[0, 0, 0], [0, 8, 6]], 10],
            location,
            "Replaced a normal reference with an in-plane horizontal axis.",
        )

    def test_projected_origin_and_reversed_normal(self):
        d = self.d
        point = d.add("point", "Projected origin", xyz=(20, 5, 30))
        f = d.add("csys", "Axes", angles=(0, 0, 90))
        args = dict(plane=f + ".XY", origin=point, flip_normal=True)
        self.invalid(lambda: self.sketch([line(0, 0, 10, 5)], horizontal=f + ".Z", **args))
        before = d.state()
        uid = self.sketch([line(0, 0, 10, 5)], horizontal=f + ".X", **args)
        evidence(
            d,
            before,
            "K003",
            "Turn local X onto Y, project (20, 5, 30) onto XY and flip the normal. Locate the origin and local (10, 5).",
            [[20, 5, 0], [25, 15, 0]],
            lambda doc: vertices(doc, uid),
            "Selected the rotated X axis after the perpendicular Z direction failed.",
        )

    def test_projection_link_and_snapshot(self):
        d = self.d
        stock = d.create("block", "Block", length=18, width=10, height=5)
        shape = d.active.shapes[stock]
        i = next(
            i
            for i, e in enumerate(shape.Edges, 1)
            if (e.CenterOfMass - Vector(9, 0, 5)).Length < 1e-7
        )

        def project(linked):
            return reference(
                stock,
                "project",
                shape,
                ABS,
                d.result.quantities,
                edge=f"Edge{i}",
                linked=linked,
                construction=False,
            )

        live = self.sketch([project(True)])
        copy = self.sketch([project(False)])
        self.invalid(lambda: modify(d, stock, suppressed=True), "suppressed")
        before = d.state()
        d.revise(stock, length=31)

        def lengths(doc):
            return [
                [doc.active.shapes[k].Length, stock in doc.active.parents[k]] for k in (live, copy)
            ]

        evidence(
            d,
            before,
            "K006",
            "Project the same upper edge twice. Lengthen its block from 18 to 31 and inspect the link, copy and dependencies.",
            [[31, True], [18, False]],
            lengths,
            "Kept the supporting block active after suppression was refused.",
        )

    def test_trace_rebuilds_section_and_solid(self):
        d = self.d
        stock = d.create("block", "Block", length=12, width=8, height=5)
        plane = d.add("plane", "Section plane", mode="offset", plane="ABS.XY", distance=1)
        trace = reference(
            stock,
            "intersect",
            d.active.shapes[stock],
            d.ref(plane),
            d.result.quantities,
            construction=False,
        )
        uid = self.sketch([trace], plane=plane)
        pad = d.create("extrude", "Follower", section=uid, end=4)
        self.assertAlmostEqual(d.active.shapes[pad].Volume, 384)
        self.invalid(lambda: d.edit(plane, distance=9), "No valid curve")
        before = d.state()
        d.revise(stock, width=16)

        def result(doc):
            return [doc.active.shapes[uid].Length, doc.active.shapes[pad].Volume]

        evidence(
            d,
            before,
            "K007",
            "Intersect a block at Z = 1, double its width to 16 and measure the 12 by 16 perimeter and 4 mm extrusion.",
            [56, 768],
            result,
            "Rejected a section above the body and retained the intersecting plane.",
        )


class Draw(SketchCase):
    def test_change_from_diameter_to_radius(self):
        d = self.d
        uid = self.sketch(
            [circle(8, -2, 6)],
            relations=[rule("fix", "1.center")],
            dimensions=[dim("diameter", 6, "1")],
        )
        self.invalid(lambda: d.revise(uid, dimensions=[dim("radius", -3, "1")]))
        before = d.state()
        d.revise(uid, dimensions=[dim("radius", 7, "1")])

        def result(doc):
            c = doc.active.shapes[uid].Edges[0].Curve
            return [list(c.Location), c.Radius]

        evidence(
            d,
            before,
            "K010",
            "Change a 6 mm diameter to a driven 7 mm radius and check the fixed center.",
            [[8, -2, 0], 7],
            result,
            "Corrected a negative radius.",
        )

    def test_ellipse_and_rational_quarter_circle(self):
        d = self.d
        ellipse = dict(type="sketch_ellipse", x=12, y=3, major=4, minor=2, rotation=0)
        conic = dict(type="sketch_conic", points=[[1, 0], [1, 1], [0, 1]], weight=0.4)
        uid = self.sketch([ellipse, conic])
        self.invalid(lambda: d.revise(uid, elements=[dict(ellipse, minor=5), conic]))
        self.invalid(lambda: d.revise(uid, elements=[ellipse, dict(conic, weight=-1)]))
        before = d.state()
        d.revise(uid, elements=[dict(ellipse, major=6, minor=4), dict(conic, weight=1 / sqrt(2))])

        def result(doc):
            edges = doc.active.shapes[uid].Edges
            e = next(e for e in edges if isinstance(e.Curve, Part.Ellipse))
            return [e.Curve.MajorRadius, e.Curve.MinorRadius, min(x.Length for x in edges)]

        evidence(
            d,
            before,
            "K012",
            "Resize an ellipse to radii 6 and 4 and weight a rational quadratic as a unit quarter circle. Measure its length.",
            [6, 4, pi / 2],
            result,
            "Corrected reversed radii and a negative conic weight.",
        )

    def test_pole_edit_retains_both_tangents(self):
        d = self.d

        def elements(y):
            spline = dict(type="pole_spline", points=[[10, 0], [14, 1], [17, y], [20, 7], [24, 8]])
            return [line(0, 0, 10, 0), spline, line(24, 8, 30, 8)]

        rules = [
            rule("fix", "1"),
            rule("fix", "3"),
            rule("smooth", "1.end", "2.p1"),
            rule("smooth", "2.p5", "3.start"),
        ]
        uid = self.sketch(elements(4), relations=rules)
        self.invalid(lambda: d.revise(uid, relations=[*rules, rule("smooth", "1.end", "2.p3")]))
        before = d.state()
        d.revise(uid, elements=elements(12))

        def result(doc):
            e = next(
                e for e in doc.active.shapes[uid].Edges if isinstance(e.Curve, Part.BezierCurve)
            )
            return [list(e.Curve.getPoles()[2]), *[list(e.tangentAt(t)) for t in e.ParameterRange]]

        evidence(
            d,
            before,
            "K013",
            "Raise the middle spline pole to Y = 12 between fixed horizontal lines. Measure both endpoint unit tangents.",
            [[17, 12, 0], [1, 0, 0], [1, 0, 0]],
            result,
            "Kept smoothness on the endpoints after an interior pole was refused.",
        )

    def test_position_drives_a_hole(self):
        d = self.d
        base = d.create("block", "Plate", length=30, width=20, height=5)
        axis = line(0, 8, 30, 8, construction=True)
        point = dict(type="sketch_point", x=6, y=8, anchor=2)
        uid = self.sketch([axis, point])
        hole = d.create("hole", "Bore", target=base, source=uid, diameter=4)
        self.invalid(lambda: d.revise(uid, elements=[axis, dict(point, anchor=3)]))
        before = d.state()
        d.revise(uid, elements=[axis, dict(point, x=24)])

        def result(doc):
            return [
                len(doc.active.shapes[uid].Edges),
                list(doc.active.anchors[hole + ".Axis"].o),
                doc.active.shapes[base].Volume - doc.active.shapes[hole].Volume,
            ]

        evidence(
            d,
            before,
            "K014",
            "Move a point along a construction line. Check the output edge count, bore location and material removed through 5 mm.",
            [0, [24, 8, 5], 20 * pi],
            result,
            "Restored the referenced point identity after replacing it was refused.",
        )

    def test_slot_common_width(self):
        d = self.d
        slot = dict(type="slot", x=0, y=0, x2=20, y2=0, width=4)
        uid = self.sketch([slot])
        self.invalid(lambda: d.revise(uid, dimensions=[dim("width", 0, "1")]))
        before = d.state()
        d.revise(uid, dimensions=[dim("width", 8, "1")])

        def result(doc):
            wire = doc.active.shapes[uid].Wires[0]
            edges = wire.OrderedEdges

            def tangent(e, v):
                return e.tangentAt(e.Curve.parameter(v.Point))

            dots = []
            for a, b in zip(edges, edges[1:] + edges[:1]):
                v = next(v for v in a.Vertexes if any(v.isSame(u) for u in b.Vertexes))
                dots.append(abs(tangent(a, v).dot(tangent(b, v))))
            return [
                [e.Curve.Radius for e in edges if isinstance(e.Curve, Part.Circle)],
                dots,
                wire.Length,
            ]

        evidence(
            d,
            before,
            "K015",
            "Double the slot width to 8. Inspect both end radii, four tangent dot products and perimeter.",
            [[4, 4], [1, 1, 1, 1], 40 + 8 * pi],
            result,
            "Corrected a zero width.",
        )

    def test_regular_polygon_side_count(self):
        d = self.d
        poly = dict(type="polygon", x=5, y=4, radius=10, sides=5, rotation=15)
        uid = self.sketch([poly])
        self.invalid(lambda: d.revise(uid, elements=[dict(poly, sides=2)]))
        before = d.state()
        d.revise(uid, elements=[dict(poly, sides=6)])

        def result(doc):
            shape = doc.active.shapes[uid]
            return [
                [e.Length for e in shape.Edges],
                [(v.Point - Vector(5, 4, 0)).Length for v in shape.Vertexes],
            ]

        evidence(
            d,
            before,
            "K016",
            "Turn a pentagon into a hexagon at radius 10 and 15° rotation. Check every side length and circumradius.",
            [[10] * 6, [10] * 6],
            result,
            "Changed an invalid two-sided request to six sides.",
        )

    def test_tangent_arc_after_radius_edit(self):
        d = self.d
        arc = dict(type="arc", x=10, y=4, radius=4, start=-90, end=0)
        rules = [
            rule("fix", "1"),
            rule("coincident", "1.end", "2.start"),
            rule("tangent", "1", "2"),
        ]
        uid = self.sketch([line(0, 0, 10, 0), arc], relations=rules)
        self.invalid(lambda: d.revise(uid, relations=[*rules, rule("smooth", "1.start", "1.end")]))
        before = d.state()
        d.revise(uid, dimensions=[dim("radius", 8, "2")])

        def result(doc):
            a, b = sorted(
                doc.active.shapes[uid].Edges, key=lambda e: isinstance(e.Curve, Part.Circle)
            )
            return [
                b.Curve.Radius,
                (a.valueAt(a.LastParameter) - b.valueAt(b.FirstParameter)).Length,
                a.tangentAt(a.LastParameter).dot(b.tangentAt(b.FirstParameter)),
            ]

        evidence(
            d,
            before,
            "K029",
            "Double the radius at a line-to-arc join. Measure the endpoint gap and tangent dot product.",
            [8, 0, 1],
            result,
            "Dropped a self-referential smooth constraint and retained the tangent join.",
            limits="Geometric tangent continuity. The separate spline test exercises Smooth at both ends.",
        )
