"""Check the orientation and section of a sweep across a tangent arc."""

from math import pi, sqrt

from FreeCAD import Vector
import Part
from core.cad_values import point
from tests.accept_curves.actions import NativeCase


class Bend(NativeCase):
    def setUp(self):
        super().setUp()
        self.lead = self.line((30, -20, 0), (30, 0, 0))
        arc = self.new("curve_arc", radius=30, start=0, end=90)
        self.guide = self.new("composite", sections=[self.lead, arc])

    def test_asymmetric(self):
        frame = self.d.add("csys", "Entry", offset=(0, -20, 0))
        corners = [[0, 30], [0, 39], [2, 39], [2, 33], [4, 33], [4, 30]]
        profile = self.new(
            "sketch",
            plane=frame + ".ZX",
            elements=[dict(type="polyline", points=corners, closed=True)],
        )
        u = self.new("sweep", section=profile, guide=self.guide, orientation="Transport")

        def read(s, d):
            vertices = [point(v) for v in s.Vertexes]
            probes = [(37, 1), (37, 3), (31, 3)]
            return dict(
                volume=s.Volume,
                tip_error=max(
                    min((p - Vector(0, r, z)).Length for p in vertices) for z, r in corners
                ),
                midway=[
                    s.isInside(Vector(r / sqrt(2), r / sqrt(2), z), 1e-7, False) for r, z in probes
                ],
            )

        # 24 mm² straight. The turn carries 18 and 6 mm² bands at radii 34.5 and 31.5.
        self.proof(
            "M149",
            u,
            "Transport an L section on a tangent 20 mm lead and 90° R30 bend. Check mid-turn and all six exit corners.",
            dict(volume=480 + 405 * pi, tip_error=0, midway=[True, False, True]),
            read,
            dict(x=26),
            ref=self.lead,
            reason="tangent",
            atol=1e-5,
        )

    def test_tube(self):
        tube = self.new("tube", guide=self.guide, diameter=12, bore=8)

        def read(s, d):
            (inlet,) = [
                f
                for f in s.Faces
                if isinstance(f.Surface, Part.Plane) and abs(f.normalAt(0, 0).y) > 0.99
            ]
            return dict(
                inlet=sorted(2 * e.Curve.Radius for e in inlet.Edges),
                length=d.active.shapes[self.guide].Length,
                material=[
                    s.isInside(Vector(r / sqrt(2), r / sqrt(2), 0), 1e-7, False)
                    for r in (23, 25, 27, 30, 35, 37)
                ],
                volume=s.Volume,
            )

        self.proof(
            "M150",
            tube,
            "Check Ø12/8 aperture and both wall bands around the R30 turn. Reject OD beyond the bend center.",
            dict(
                inlet=[8, 12],
                length=20 + 15 * pi,
                material=[False, True, False, False, True, False],
                volume=20 * pi * (20 + 15 * pi),
            ),
            read,
            dict(diameter=62),
            reason="segment 2",
            atol=1e-4,
        )
