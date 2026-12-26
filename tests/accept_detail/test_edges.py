"""T16 checks of support tangency, radius interpolation, extent and bevel dimensions."""

from math import pi, radians, sqrt, tan

import Part
from FreeCAD import Vector
from tests.accept_curves.actions import NativeCase, distance


class Edges(NativeCase):
    def setUp(self):
        super().setUp()
        self.stock = self.new("block", length=30, width=20, height=10)

    def test_blends(self):
        corners = [[x, y, 5] for x in (0, 30) for y in (0, 20)]
        rounded = self.new("fillet", target=self.stock, edges=corners, radius=3)
        rim = self.new(
            "fillet", target=rounded, edges=[[15, 0, 10]], edge_rule="Tangent", radius=0.5
        )
        u = self.new(
            "fillet",
            target=self.stock,
            edges=[[0, 0, 5]],
            radius=1,
            blend_type="Variable",
            end_radius=4,
            interpolation="Linear",
            start_stop=1,
            end_stop=3,
        )

        def read(s, d):
            return dict(
                corner_radii=[
                    f.Surface.Radius
                    for f in d.active.shapes[rounded].Faces
                    if isinstance(f.Surface, Part.Cylinder)
                ],
                rim_radii=[
                    f.Surface.MinorRadius
                    for f in d.active.shapes[rim].Faces
                    if isinstance(f.Surface, Part.Toroid)
                ],
                volume=s.Volume,
                stops=[s.isInside(Vector(0.1, 0.1, z), 1e-7, False) for z in (0.5, 4, 8)],
                profile_error=max(
                    distance(s, (x, x, z))
                    for z in (2, 4, 6)
                    for x in [(1 + (z - 1) / 2) * (1 - 1 / sqrt(2))]
                ),
            )

        self.proof(
            "M017",
            u,
            "Round four corners R3, propagate an R0.5 rim and vary one edge from R1 to R4 between z=1 and 7.",
            dict(
                corner_radii=[3] * 4,
                rim_radii=[0.5] * 4,
                volume=6000 - 42 * (1 - pi / 4),
                stops=[True, False, True],
                profile_error=0,
            ),
            read,
            dict(end_stop=10),
        )

    def test_support_normals(self):
        u = self.new("face_blend", target=self.stock, face=["Top", "Right"], radius=2)

        def read(s, d):
            (roll,) = [f for f in s.Faces if isinstance(f.Surface, Part.Cylinder)]
            dots = []
            for edge in roll.Edges:
                if isinstance(edge.Curve, Part.Line):
                    a, b = s.ancestorsOfType(edge, Part.Face)
                    p = edge.valueAt(sum(edge.ParameterRange) / 2)
                    dots.append(
                        a.normalAt(*a.Surface.parameter(p)).dot(b.normalAt(*b.Surface.parameter(p)))
                    )
            return dict(radius=roll.Surface.Radius, volume=s.Volume, dots=dots)

        self.proof(
            "M018",
            u,
            "Roll R2 between top and right planes of a 30×20×10 block, compare the adjoining normals.",
            dict(radius=2, volume=6000 - 20 * (4 - pi), dots=[1, 1]),
            read,
            dict(face=["Top", "Bottom"]),
        )

    def test_chamfer(self):
        data = dict(target=self.stock, edges=[[0, 0, 5]], distance=2)
        a = self.new("chamfer", **data)
        b = self.new("chamfer", **data, chamfer_type="Two distances", distance2=4)
        c = self.new("chamfer", **data, chamfer_type="Distance and angle", angle=30)
        self.proof(
            "M019",
            c,
            "Chamfer a 10 mm edge with 2×2, 2×4 and 2 mm at 30°, compare triangular prism volumes.",
            dict(removed=[20, 40, 20 * tan(radians(30))]),
            lambda s, d: dict(removed=[6000 - d.active.shapes[k].Volume for k in (a, b, c)]),
            dict(angle=90),
        )
