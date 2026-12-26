"""Independent geometric checks using real transactions, native replay and invalid edits."""

from math import dist, pi, sqrt
import Part

from core.cad_values import location
from core.geometry_datums import edge_token
from modeling.curves import endpoint
from verification.actions import undo_redo, roundtrip
from tests.accept_curves.actions import NativeCase, distance


class Curves(NativeCase):
    def reject(self, uid, **fields):
        state = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **fields)
        self.assertEqual((self.d.state(), self.d.depth), state)

    def near(self, v, w):
        self.assertLess(dist(v, w), 1e-6)

    def ends(self, uid, first, last):
        shape = self.shape(uid)
        self.near(endpoint(shape)[0], first)
        self.near(endpoint(shape, True)[0], last)

    def test_line_constructions(self):
        f = self.d.add("csys", "Origin", offset=(7, 2, 3), angles=(0, 0, 90))
        common = dict(frame=f, length=10)
        for method, end in [
            ("Along X", (7, 12, 3)),
            ("Along Y", (-3, 2, 3)),
            ("Along Z", (7, 2, 13)),
        ]:
            self.ends(self.new("curve_line", method=method, **common), (7, 2, 3), end)
        along = self.new("curve_line", method="Along axis", axis=f + ".Y", **common, symmetric=True)
        self.ends(along, (12, 2, 3), (2, 2, 3))
        self.reject(along, start_limit="Offset", start_offset=1)
        norm = self.new(
            "curve_line", method="Normal to plane", direction=f + ".YZ", reverse=True, **common
        )
        self.ends(norm, (7, 2, 3), (7, -8, 3))
        turned = self.new("curve_line", method="At angle", axis="ABS.Y", angle=30, **common)
        self.ends(turned, (7, 2, 3), (2, 2 + 5 * sqrt(3), 3))
        self.reject(turned, axis="ABS.Z")

    def test_independent_limits_replay(self):
        s = self.d.add("plane", "Start", mode="offset", plane="ABS.YZ", distance=3)
        e = self.d.add("plane", "End", mode="offset", plane="ABS.YZ", distance=15)
        u = self.new(
            "curve_line",
            method="Along X",
            plane=s,
            start_limit="Until plane",
            end_limit="Until plane",
            start_offset=-2,
            limit_offset=3,
            end_plane=e,
        )
        self.ends(u, (1, 0, 0), (18, 0, 0))
        self.reject(u, plane="ABS.XY")
        self.reject(u, limit_offset=-15)
        self.change(s, distance=8)
        self.ends(u, (6, 0, 0), (18, 0, 0))
        undo_redo(self.d, self.before)
        roundtrip(self.d, lambda d: self.assertAlmostEqual(d.active.shapes[u].Length, 12))
        self.change(
            u, start_limit="Offset", start_offset=4, end_limit="Offset", limit_offset=-1, length=10
        )
        self.ends(u, (4, 0, 0), (9, 0, 0))

    def test_curve_chain(self):
        src = self.line((0, 0, 0), (10, 0, 0))
        a = self.new("curve_arc", method="Tangent at endpoint", source=src, x2=15, y2=5)
        self.ends(a, (10, 0, 0), (15, 5, 0))
        self.near(location(self.shape(a).Curve), (10, 5, 0))
        b = self.new("curve_line", method="Tangent at endpoint", source=a, length=4)
        self.ends(b, (15, 5, 0), (15, 9, 0))
        n = self.new("curve_line", method="Normal at endpoint", source=a, length=5)
        self.ends(n, (15, 5, 0), (10, 5, 0))
        self.reject(a, y2=0)
        self.reject(a, z2=1)
        self.change(a, x2=14, y2=4)
        self.ends(b, (14, 4, 0), (14, 8, 0))
        self.change(b, contact="Start")
        self.ends(b, (10, 0, 0), (6, 0, 0))
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_spatial_points(self):
        one, two, three = [
            self.d.add("point", label, xyz=pos)
            for label, pos in (("First", (5, 0, 0)), ("Middle", (0, 0, 5)), ("Third", (-5, 0, 0)))
        ]
        data = dict(method="Three points", start_ref=one, origin=two, end_ref=three)
        a = self.new("curve_arc", **data)
        c = self.new("curve_circle", **data)
        self.ends(a, (5, 0, 0), (-5, 0, 0))
        self.assertAlmostEqual(self.shape(a).Length, 5 * pi)
        self.assertAlmostEqual(self.shape(c).Length, 10 * pi)
        self.assertLess(distance(self.shape(a), (0, 0, 5)), 1e-6)
        self.reject(a, origin=one)
        before = self.d.state()
        with self.assertRaisesRegex(ValueError, "noncollinear"):
            self.d.edit(two, xyz=(0, 0, 0))
        self.assertEqual(self.d.state(), before)
        self.change(two, xyz=(0, 0, 10))
        for uid in (a, c):
            self.near(location(self.shape(uid).Curve), (0, 0, 3.75))
            self.assertAlmostEqual(self.shape(uid).Curve.Radius, 6.25)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_chord_solutions(self):
        a = self.new(
            "curve_arc", method="Chord and radius", size_by="Diameter", diameter=10, x=-3, x2=3
        )
        self.ends(a, (-3, 0, 0), (3, 0, 0))
        self.near(location(self.shape(a).Curve), (0, 4, 0))
        short = self.shape(a).Length
        self.change(a, other_side=True, major_arc=True)
        self.near(location(self.shape(a).Curve), (0, -4, 0))
        self.assertAlmostEqual(short + self.shape(a).Length, 10 * pi)
        self.reject(a, diameter=5)
        self.change(a, reverse=True)
        self.ends(a, (3, 0, 0), (-3, 0, 0))

    def test_tangent_pair(self):
        a = self.line((0, 0, 0), (10, 0, 0))
        b = self.line((10, 0, 0), (10, 12, 0))
        u = self.new("curve_arc", source=a, second=b, method="Two tangents", radius=2)
        self.near(location(self.shape(u).Curve), (8, 2, 0))
        self.ends(u, (8, 0, 0), (10, 2, 0))
        for end, t in [(False, (1, 0, 0)), (True, (0, 1, 0))]:
            self.near(endpoint(self.shape(u), end)[1], t)
        self.reject(u, other_side=True)
        self.reject(u, radius=11)
        self.reject(u, second=a)
        left = self.new("curve_circle", radius=2, y=5)
        right = self.new("curve_circle", radius=2, y=5, x=6)
        pair = self.new("curve_circle", method="Two tangents", radius=3, source=left, second=right)
        self.near(location(self.shape(pair).Curve), (3, 9, 0))
        self.change(pair, alternate=True)
        self.near(location(self.shape(pair).Curve), (3, 1, 0))
        self.reject(pair, radius=0.5)
        self.change(pair, source=a, second=left, alternate=False)
        self.near(location(self.shape(pair).Curve), (sqrt(21), 3, 0))
        self.reject(pair, other_side2=True)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_tangent_to_edge(self):
        shaft = self.new("cylinder", diameter=10, height=12)
        s = self.shape(shaft)
        token = edge_token(
            s,
            next(
                "Edge" + str(i)
                for i, e in enumerate(s.Edges, 1)
                if isinstance(e.Curve, Part.Circle) and abs(location(e.Curve).z - 12) < 1e-6
            ),
        )
        u = self.new(
            "curve_line", method="Tangent to circle", source=shaft, source_key=token, x=10, z=12
        )
        self.assertAlmostEqual(self.shape(u).Length, sqrt(75))
        contact = endpoint(self.shape(u), True)[0]
        self.assertLess(abs(contact.dot(endpoint(self.shape(u))[1])), 1e-6)
        self.reject(u, x=4)
        self.reject(u, source_key="")
        self.reject(u, source_key="bad")
        self.change(u, alternate=True)
        self.near(endpoint(self.shape(u), True)[0], (contact.x, -contact.y, 12))
        roundtrip(self.d)

    def test_common_tangent_and_normal(self):
        first = self.new("curve_circle", radius=2)
        second = self.new("curve_circle", radius=2, x=10)
        u = self.new("curve_line", method="Common tangent", source=first, second=second)
        self.ends(u, (0, 2, 0), (10, 2, 0))
        self.change(u, crossed=True)
        self.assertAlmostEqual(self.shape(u).Length, sqrt(100 - 16))
        for end, x in ((False, 0), (True, 10)):
            p, t = endpoint(self.shape(u), end)
            self.assertAlmostEqual(
                (p - location(self.shape(second if end else first).Curve)).dot(t), 0
            )
            self.assertAlmostEqual(dist(p, (x, 0, 0)), 2)
        self.reject(second, x=3)
        self.change(u, alternate=True)
        self.assertLess(endpoint(self.shape(u))[0].y, 0)
        self.change(second, x=12)
        self.assertAlmostEqual(self.shape(u).Length, sqrt(144 - 16))
        undo_redo(self.d, self.before)
        q = self.new("curve_line", method="Normal to curve", source=first, x=3, y=4, z=6)
        self.ends(q, (3, 4, 6), (1.2, 1.6, 0))
        self.reject(q, x=0, y=0)
        straight = self.line((0, 0, 0), (12, 0, 0))
        n = self.new("curve_line", method="Normal to curve", source=straight, x=5, y=4, z=3)
        self.ends(n, (5, 4, 3), (5, 0, 0))
        self.reject(n, x=13)
        roundtrip(self.d)

    def test_trims_and_axis_points(self):
        center = self.d.add("point", "Center", xyz=(1, 2, 3))
        end = self.d.add("point", "Major", xyz=(1, 8, 3))
        minor = self.d.add("point", "Width", xyz=(4, 5, 3))
        arc = self.new(
            "curve_circle",
            method="Center and point",
            position=center,
            end_ref=end,
            trim=True,
            start=0,
            end=90,
        )
        self.ends(arc, (1, 8, 3), (-5, 2, 3))
        self.assertAlmostEqual(self.shape(arc).Length, 3 * pi)
        ell = self.new(
            "ellipse",
            method="Axis points",
            position=center,
            end_ref=end,
            origin=minor,
            trim=True,
            start=90,
            end=0,
        )
        self.ends(ell, (-2, 2, 3), (1, 8, 3))
        self.reject(ell, origin=center)
        self.reject(ell, end=90)
        self.change(minor, xyz=(3, 6, 3))
        self.ends(ell, (-1, 2, 3), (1, 8, 3))
        undo_redo(self.d, self.before)
        roundtrip(self.d)
        self.change(ell, method="Center", major=9, minor=3, rotation=90)
        self.ends(ell, (-2, 2, 3), (1, 11, 3))

    def test_imperial_and_expression(self):
        from core.model import Document

        d = Document("in")
        self.addCleanup(d.close)
        d.parameter("Dia", "length", "2 in")
        c = d.create("curve_circle", "Ring", size_by="Diameter", diameter="Dia")
        self.assertAlmostEqual(d.active.shapes[c].Length, 50.8 * pi)
        u = d.create("curve_line", "Guide", method="At angle", angle="0.25 rad*pi", length=1)
        self.near(endpoint(d.active.shapes[u], True)[0], (25.4 / sqrt(2), 25.4 / sqrt(2), 0))
