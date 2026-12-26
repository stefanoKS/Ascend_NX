"""Independent geometric measurements for Bridge Curve refinements and native edits."""

from math import dist, pi, sqrt
import Part

from core.geometry_datums import edge_token
from tests.accept_curves.actions import NativeCase
from verification.actions import roundtrip, undo_redo


class Bridges(NativeCase):
    def arcs(self):
        return (
            self.new("curve_arc", radius=5, start=-90, end=0),
            self.new("curve_arc", radius=3, x=4, y=10, start=0, end=90),
        )

    def reject(self, uid, **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **changes)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_all_mixed_orders_on_circular_parents(self):
        a, b = self.arcs()
        u = self.new("bridge", source=a, second=b)
        length = sqrt(104)
        for i in range(4):
            for j in range(4):
                self.change(
                    u, continuity=f"G{i}", end_continuity=f"G{j}", influence=1.2, end_influence=0.8
                )
                e = self.shape(u)
                for n, t, q, r, h in zip(
                    (i, j), e.ParameterRange, ((5, 0, 0), (7, 10, 0)), (5, 3), (1.2, 0.8)
                ):
                    self.assertLess(dist(e.valueAt(t), q), 1e-6)
                    if n >= 1:
                        self.assertLess(dist(e.tangentAt(t), (0, 1, 0)), 1e-6)
                        self.assertAlmostEqual(e.Curve.getD1(t)[1].Length, h * length, places=6)
                    if n >= 2:
                        self.assertAlmostEqual(e.curvatureAt(t), 1 / r, places=6)
                        self.assertLess(dist(e.centerOfCurvatureAt(t), (q[0] - r, q[1], 0)), 1e-6)
                    if n >= 3:
                        jet = e.Curve.getD3(t)
                        self.assertLess(dist(jet[3], (0, -((length * h) ** 3) / r**2, 0)), 1e-6)
        self.reject(u, end_continuity="G4")
        self.reject(u, influence=0)
        self.reject(u, begin_pct=-1)
        self.reject(u, finish_pct="10 mm")
        self.change(a, radius=6)
        self.assertAlmostEqual(self.shape(u).curvatureAt(0), 1 / 6)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_stations_and_reverse_on_chain(self):
        first = self.line((0, 0, 0), (5, 0, 0))
        second = self.line((5, 0, 0), (5, 15, 0))
        chain = self.new("composite", sections=[first, second])
        target = self.line((18, 25, 0), (18, 45, 0))
        u = self.new("bridge", source=chain, second=target, begin_pct=75, finish_pct=25)

        def read(start, direction):
            e = self.shape(u)
            self.assertLess(dist(e.valueAt(0), start), 1e-6)
            self.assertLess(dist(e.tangentAt(0), direction), 1e-6)
            self.assertLess(dist(e.valueAt(1), (18, 30, 0)), 1e-6)

        read((5, 10, 0), (0, 1, 0))
        self.reject(u, begin_pct=25)
        self.change(u, reverse=True, begin_pct=25)
        read((5, 10, 0), (0, -1, 0))
        self.change(u, flip_start=True)
        read((5, 10, 0), (0, 1, 0))
        self.change(u, continuity="G0", end_continuity="G1", begin_pct=75)
        self.assertLess(dist(self.shape(u).valueAt(0), (5, 0, 0)), 1e-6)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_rational_conic_between_datums(self):
        a = self.d.add("point", "East", xyz=(10, 0, 0))
        b = self.d.add("point", "North", xyz=(0, 10, 0))
        u = self.new(
            "bridge",
            start_ref=a,
            end_ref=b,
            axis="ABS.Y",
            axis2="ABS.X",
            flip_end=True,
            shape_control="Conic",
            ratio=sqrt(2) - 1,
        )
        e = self.shape(u)
        self.assertAlmostEqual(e.Length, 5 * pi, places=6)
        for i in range(11):
            self.assertAlmostEqual(e.curvatureAt(i / 10), 0.1, places=6)
        self.assertLess(dist(e.valueAt(0.5), (sqrt(50), sqrt(50), 0)), 1e-7)
        self.reject(u, ratio=1)
        self.reject(u, flip_end=False)
        self.reject(u, end_continuity="G2")
        self.reject(u, axis2="ABS.Y")
        self.reject(u, axis2="ABS.Z")
        self.change(u, ratio=0.5)
        self.assertLess(dist(self.shape(u).valueAt(0.5), (7.5, 7.5, 0)), 1e-7)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_midpoint_and_skew_with_curvature(self):
        a, b = self.arcs()
        center = self.d.add("point", "Guide", xyz=(6, 4, 1))
        u = self.new(
            "bridge",
            source=a,
            second=b,
            continuity="G2",
            shape_control="Through point",
            origin=center,
        )
        self.assertLess(dist(self.shape(u).valueAt(0.5), (6, 4, 1)), 1e-6)
        self.change(center, xyz=(7, 5, 6))
        self.assertLess(dist(self.shape(u).valueAt(0.5), (7, 5, 6)), 1e-6)
        self.change(
            u, shape_control="Depth and skew", parameter=30, direction="ABS.Z", depth="1 in"
        )
        e = self.shape(u)
        self.assertLess(dist(e.valueAt(0.5), (5.6, 3, 25.4)), 1e-6)
        self.assertAlmostEqual(e.curvatureAt(0), 1 / 5)
        self.assertAlmostEqual(e.curvatureAt(1), 1 / 3)
        self.reject(u, parameter=100)
        self.reject(u, parameter=-25)
        self.reject(u, direction="")
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_specific_solid_edge_and_missing_link(self):
        s = self.fixture(Part.makeBox(12, 8, 5))
        c = self.line((28, 6, 7), (32, 6, 7))
        key = edge_token(self.shape(s), "Edge1")
        u = self.new("bridge", source=s, source_key=key, second=c, begin_pct=50, continuity="G2")
        self.assertLess(dist(self.shape(u).valueAt(0), (0, 0, 2.5)), 1e-6)
        self.reject(u, source_key="")
        self.reject(u, source_key="{bad}")
        self.reject(u, source=c)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_two_edge_picks_keep_both_solids(self):
        a = self.new("block", length=10, width=8, height=6)
        b = self.new("block", x=22, length=10, width=8, height=6)
        u = self.new(
            "bridge",
            source=a,
            second=b,
            continuity="G0",
            source_key=edge_token(self.shape(a), "Edge1"),
            second_key=edge_token(self.shape(b), "Edge1"),
            begin_pct=50,
            finish_pct=50,
        )
        self.assertTrue({a, b, u}.issubset(self.d.active.outputs))
        self.assertAlmostEqual(self.shape(u).Length, 22)
        self.change(b, x=30)
        self.assertAlmostEqual(self.shape(u).Length, 30)
        self.assertTrue({a, b, u}.issubset(self.d.active.outputs))
        undo_redo(self.d, self.before)
        roundtrip(self.d)
