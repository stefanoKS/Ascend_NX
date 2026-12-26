"""T16 bore, thread and independent start and end limits."""

from math import degrees, pi, sqrt

from FreeCAD import Vector
import Part

from core.cad_values import bounds, point
from direct.seeds import face_options
from tests.accept_curves.actions import NativeCase


class Holes(NativeCase):
    def test_seats(self):
        base = self.new("block", length=30, width=25, height=16)
        hole = dict(target=base, x=10, y=10, diameter=4, head_diameter=10)
        cb = self.new("hole", **hole, style="Counterbore", head_depth=3)
        cs = self.new("hole", **hole, style="Countersink", angle=90)

        def read(s, d):
            seat = d.active.shapes[cb]
            cyl = sorted(
                (2 * f.Surface.Radius, bounds(f).ZLength)
                for f in seat.Faces
                if isinstance(f.Surface, Part.Cylinder)
            )
            (cone,) = [f for f in s.Faces if isinstance(f.Surface, Part.Cone)]
            return dict(
                diameter_depth=cyl,
                mouth_pilot=sorted(
                    (2 * e.Curve.Radius for e in cone.Edges if isinstance(e.Curve, Part.Circle)),
                    reverse=True,
                ),
                angle=2 * abs(degrees(cone.Surface.SemiAngle)),
                depth=bounds(cone).ZLength,
            )

        self.proof(
            "M146",
            cs,
            "Cut Ø4 pilots through 16 mm stock with Ø10 seats, compare a 3 mm counterbore and a 90° countersink.",
            dict(diameter_depth=[[4, 13], [10, 3]], mouth_pilot=[10, 4], angle=90, depth=3),
            read,
            dict(head_diameter=3),
        )

    def test_metric(self):
        base = self.new("block", length=30, width=25, height=16)
        uid = self.new(
            "threaded_hole",
            target=base,
            fastener="M6",
            x=10,
            y=10,
            clearance=0.1,
            depth=11,
            through=False,
            start=1,
            thread_span="Full wall",
            representation="Symbolic",
        )

        def read(s, d):
            (hole,) = [f for f in s.Faces if isinstance(f.Surface, Part.Cylinder)]
            path = d.active.decorations[uid]
            return dict(
                pilot=hole.Surface.Radius * 2,
                depth=bounds(hole).ZLength,
                z=sorted(point(v).z for v in path.Vertexes),
                length=path.Length,
                volume=s.Volume,
            )

        self.proof(
            "M147",
            uid,
            "Set an M6×1 pilot with 0.1 mm radial clearance, depth 11 and 1 mm lead-in.",
            dict(
                pilot=5.2,
                depth=11,
                z=[5, 15],
                length=10 * sqrt(1 + (2.6 * 2 * pi) ** 2),
                volume=12000 - 11 * 2.6**2 * pi,
            ),
            read,
            dict(clearance=0.55),
            atol=0.0001,
            limits="Symbolic helix and actual pilot. Fit certification excluded.",
        )

    def test_thread(self):
        shaft = self.new("cylinder", diameter=10, height=10)
        ((wall, _),) = face_options(self.shape(shaft), "radial_dimension")
        params = dict(target=shaft, face=wall, hand="Left", pitch=1.5, length=6, runout=1.5)
        symbol = self.new("thread", **params, representation="Symbolic")
        u = self.new("thread", **params, representation="Modeled")

        def read(s, d):
            main, tail = d.active.decorations[symbol].Edges
            return dict(
                symbol_blank=d.active.shapes[symbol].Volume,
                symbol_quarter_turn=tuple(
                    main.valueAt(main.getParameterByLength(main.Length / 12))
                ),
                runout=sorted(point(v).z for v in tail.Vertexes),
                outside=[
                    s.isInside(Vector(x, 0, z), 1e-6, False)
                    for z in (0.375, 1.875, 3.375)
                    for x in (-4.8, 4.8)
                ],
                core=[s.isInside(Vector(4.5, 0, z), 1e-6, False) for z in (0.375, 4.875, 6.375)],
            )

        self.proof(
            "M067",
            u,
            "Compare a left-hand 1.5 mm pitch symbolic and modeled thread on Ø10, including 1.5 mm runout.",
            dict(
                symbol_blank=250 * pi,
                symbol_quarter_turn=[5, 0, 0.375],
                runout=[4.5, 6],
                outside=[True, False] * 3,
                core=[False, True, True],
            ),
            read,
            dict(runout=8),
            atol=1e-4,
            limits="Custom profile, sampled material at quarter-turn stations.",
        )

    def test_limits(self):
        stop = self.d.add("plane", "Stop", mode="offset", plane="ABS.XY", distance=5)
        stock = self.new("block", x=-5, y=-5, z=-3, length=10, width=10, height=6)
        section = self.new("curve_circle", radius=2)
        symmetric = self.new("extrude", section=section, limit="Symmetric", end=8)
        through = self.new(
            "extrude",
            section=section,
            target=stock,
            boolean="Subtract",
            start_limit="Through All",
            limit="Through All",
        )
        selected = self.new(
            "extrude", section=section, limit="Until Selected", end_plane=stop, limit_offset=2
        )

        def read(s, d):
            ext = bounds(d.active.shapes[symmetric])
            return dict(
                symmetric=[ext.ZMin, ext.ZMax],
                through_volume=d.active.shapes[through].Volume,
                stop=bounds(s).ZMax,
                volume=s.Volume,
            )

        self.proof(
            "M148",
            selected,
            "Extrude R2 symmetrically 8 mm, cut through 6 mm stock and finish 2 mm beyond a selected z=5 datum.",
            dict(symmetric=[-4, 4], through_volume=600 - 24 * pi, stop=7, volume=28 * pi),
            read,
            dict(end_plane="ABS.YZ"),
        )
