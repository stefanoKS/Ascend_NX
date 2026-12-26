"""Sketch editing against analytical lengths, locations and topology."""

from math import pi, sqrt
import Part

from sketching.modify import modify
from sketching.validation import profile
from .checks import SketchCase, circle, detail, dim, evidence, line, solved


class Edits(SketchCase):
    def test_driven_fillet_and_chamfer(self):
        d = self.d
        d.parameter("Setback", "length", 2)
        lines = [line(0, 0, 12, 0), line(12, 0, 12, 12)]
        dims = [dim("length", 12, "1"), dim("length", 12, "2")]

        def corner(mode):
            cut = dict(type="corner", mode=mode, seed=1, options=dict(boundary=2, size="Setback"))
            return self.sketch(lines + [cut], dimensions=dims)

        rounded = corner("fillet")
        beveled = corner("chamfer")
        self.invalid(lambda: d.parameter("Setback", "length", 12))
        before = d.state()
        d.parameter("Setback", "length", 4)

        def sizes(doc):
            def one(key):
                a, b, _ = solved(doc, key)
                return [doc.active.shapes[key].Length, a["x2"] - a["x"], b["y2"] - b["y"]]

            return [one(rounded), one(beveled)]

        evidence(
            d,
            before,
            "K017",
            "Double a right-angle setback from 2 to 4. Measure both trimmed profiles and their original driving legs.",
            [[16 + 2 * pi, 12, 12], [16 + 4 * sqrt(2), 12, 12]],
            sizes,
            "Reduced a corner size that would consume the entire line.",
            limits="Two straight parent lines with a common endpoint.",
        )

    def test_extend_and_split(self):
        d = self.d
        q = d.result.quantities
        source = line(0, 1, 8, 1)
        boundary = line(20, -4, 20, 5, construction=True)
        uid = self.sketch([source, boundary])
        self.invalid(lambda: modify(source, q, "extend", boundary=dict(boundary, y=3)), "misses")
        extension = modify(source, q, "extend", boundary=boundary)
        d.revise(uid, elements=extension + [boundary])
        self.assertAlmostEqual(d.active.shapes[uid].Length, 20)
        self.invalid(lambda: modify(extension[0], q, "split", fraction=1), "fraction")
        before = d.state()
        d.revise(uid, elements=modify(extension[0], q, "split", fraction=0.25) + [boundary])

        def result(doc):
            shape = doc.active.shapes[uid]
            return [
                sorted(e.Length for e in shape.Edges),
                sorted(v.Point.x for v in shape.Vertexes),
            ]

        evidence(
            d,
            before,
            "K019",
            "Extend an 8 mm line to X = 20 and split at one quarter. Check both lengths and all vertices.",
            [[5, 15], [0, 5, 20]],
            result,
            "Replaced a missed boundary and an endpoint split with an intersecting line and interior split.",
            limits="Line extension to a line segment and split by fraction.",
        )

    def test_profile_offset(self):
        d = self.d
        box = dict(type="rectangle", x=2, y=5, width=12, height=6)
        uid = self.sketch([box])
        self.invalid(lambda: modify(box, d.result.quantities, "offset", offset=-3), "collapse")
        before = d.state()
        d.revise(uid, elements=modify(box, d.result.quantities, "offset", offset=2))

        def result(doc):
            wire = doc.active.shapes[uid].Wires[0]
            return [
                wire.isClosed(),
                Part.Face(wire).Area,
                sorted([v.Point.x, v.Point.y] for v in wire.Vertexes),
            ]

        evidence(
            d,
            before,
            "K020",
            "Offset a 12 by 6 rectangle outward by 2. Verify closure, area and each new corner.",
            [True, 160, [[0, 3], [0, 13], [16, 3], [16, 13]]],
            result,
            "Changed a collapsing inward distance to an outward offset.",
            limits="Numeric offset of a single closed sketch object.",
        )

    def test_mirror_and_linear_pattern(self):
        d = self.d
        seed = circle(8, 5, 4)
        mirror = dict(type="pattern", mode="mirror", seed=1, options=dict(mirror="Y"))
        uid = self.sketch([seed, mirror])
        self.invalid(lambda: d.revise(uid, elements=[seed, dict(mirror, options=dict(mirror="Z"))]))
        before = d.state()
        changed = circle(13, 6, 6)
        d.revise(uid, elements=[changed, mirror])

        def circles(doc):
            return sorted(
                [e.Curve.Location.x, e.Curve.Location.y, e.Curve.Radius]
                for e in doc.active.shapes[uid].Edges
            )

        evidence(
            d,
            before,
            "K021",
            "Move and resize a circle mirrored about Y. Locate both centers and radii.",
            [[-13, 6, 3], [13, 6, 3]],
            circles,
            "Selected the in-plane Y axis after Z was rejected.",
        )

        def pattern(pitch, n):
            return dict(
                type="pattern", mode="linear", seed=1, options=dict(dx=pitch, dy=0, count=n)
            )

        d.revise(uid, elements=[changed, pattern(9, 1)])
        self.assertEqual(len(d.active.shapes[uid].Edges), 2)
        self.invalid(lambda: d.revise(uid, elements=[changed, pattern(11, 2.5)]))
        before = d.state()
        d.revise(uid, elements=[changed, pattern(11, 3)])
        evidence(
            d,
            before,
            "K022",
            "Edit a row from one copy at pitch 9 to three at pitch 11. Check all centers and radii.",
            [[13, 6, 3], [24, 6, 3], [35, 6, 3], [46, 6, 3]],
            circles,
            "Replaced a fractional copy count with an integer.",
        )

    def test_move_rotate_copy(self):
        d = self.d
        q = d.result.quantities
        source = line(1, 0, 7, 0)
        uid = self.sketch([source])
        moved = modify(source, q, "move", dx=2, dy=4)
        d.revise(uid, elements=moved)
        rotated = modify(moved[0], q, "rotate", angle="90 deg")
        d.revise(uid, elements=rotated)
        self.invalid(lambda: modify(rotated[0], q, "copy", dx=0, dy=0), "nonzero")
        before = d.state()
        d.revise(uid, elements=rotated + modify(rotated[0], q, "copy", dx=10, dy=0))

        def result(doc):
            points = sorted([v.Point.x, v.Point.y] for v in doc.active.shapes[uid].Vertexes)
            points.sort(key=lambda a: (round(a[0]), a[1]))
            return [points, detail(doc, uid)["dof"]]

        evidence(
            d,
            before,
            "K023",
            "Move by (2, 4), rotate 90° around the origin and copy 10 mm in X. Check all four endpoints and free coordinates.",
            [[[-4, 3], [-4, 9], [6, 3], [6, 9]], 8],
            result,
            "Changed a zero displacement to 10 mm.",
        )

    def test_locate_open_and_invalid_profiles(self):
        d = self.d
        q = d.result.quantities
        a = line(0, 0, 10, 0)
        fixtures = [
            [a],
            [a, line(3, 0, 7, 0)],
            [line(3, 4, 3, 4)],
            [dict(type="polyline", points=[[0, 0], [10, 10], [0, 10], [10, 0]], closed=True)],
        ]
        reports = []
        for elements in fixtures:
            issue = profile(elements, q)[0]
            reports.append([issue["kind"], issue["elements"], sorted(map(list, issue["points"]))])
        uid = self.sketch([a])
        self.invalid(lambda: d.create("extrude", "Needs a loop", section=uid, end=2))
        before = d.state()
        d.revise(uid, elements=[dict(type="rectangle", width=10, height=8)])

        def result(doc):
            return [
                reports,
                profile(solved(doc, uid), doc.result.quantities),
                Part.Face(doc.active.shapes[uid].Wires[0]).Area,
            ]

        issues = [
            ["gap", [1], [[0, 0], [10, 0]]],
            ["overlap", [1, 2], [[3, 0], [7, 0]]],
            ["zero", [1], [[3, 4]]],
            ["crossing", [1], [[5, 5]]],
        ]
        evidence(
            d,
            before,
            "K038",
            "Locate owners and endpoints of a gap, overlap, collapsed line and bow tie. Close the open section and check its area.",
            [issues, [], 80],
            result,
            "Replaced the rejected open extrusion profile with a valid rectangle.",
        )
