"""Analytic reference geometry and editable point-driven curves."""

from math import dist, pi, radians, sqrt, tan

from core.cad_values import bounds, location, center_of_mass, point
from core.design import index
from .actions import NativeCase, distance, ends, tangents


class Coordinates(NativeCase):
    def test_line(self):
        p = self.d.add("point", "Start", xyz=(1, 2, 3))
        q = self.d.add("point", "Finish", xyz=(3, 2, 3))
        u = self.new("curve_line", start_ref=p, end_ref=q)
        self.assertAlmostEqual(self.shape(u).Length, 2)
        self.change(q, xyz=[4, 6, 3])
        self.proof(
            "C010",
            u,
            "Move a datum endpoint by (1,4,0) to make a 3-4-5 line.",
            dict(length=5, direction=(0.6, 0.8, 0)),
            lambda s, d: dict(length=s.Length, direction=tangents(s.Edges[0])[0]),
            dict(end_ref=p),
        )

    def test_center_curves(self):
        arc = self.new("curve_arc", radius=5, start=-90, end=0, x=7, y=9)
        c = self.new("curve_circle", radius=5, x=7, y=9)
        self.proof(
            "C011",
            c,
            "Construct a quarter arc and circle with center (7,9,0) and radius 5.",
            dict(radii=[5, 5], center=[7, 9, 0], arc_ends=[[7, 4, 0], [12, 9, 0]], length=10 * pi),
            lambda s, d: dict(
                radii=[d.active.shapes[k].Edges[0].Curve.Radius for k in [arc, c]],
                center=tuple(location(s.Edges[0].Curve)),
                arc_ends=ends(d.active.shapes[arc].Edges[0]),
                length=s.Length,
            ),
            dict(radius=-1),
        )

    def test_associative_text(self):
        path = self.new("curve_circle", radius=32)
        u = self.new("text_curve", text="A", path=path, height=4)
        start = bounds(self.shape(u)).Center
        self.change(path, radius=40)
        self.assertGreater((bounds(self.shape(u)).Center - start).Length, 7)
        self.change(u, text="A-8")

        def read(s, d):
            args = index(d.design[d.target]["features"])[u]["args"]
            return dict(
                string=args["text"],
                track=args["path"] == path,
                loops=len(s.Wires),
                closed=all(w.isClosed() for w in s.Wires),
            )

        self.proof(
            "C013",
            u,
            "Increase circular path R32 to R40, then edit A to A-8 at height 4.",
            dict(string="A-8", track=True, loops=6, closed=True),
            read,
            dict(height=600),
        )

    def test_handedness(self):
        u = self.new("helix", axis="ABS.Z", pitch=8, turns=1.25, left=True, taper=5, radius=8)
        self.proof(
            "C015",
            u,
            "Wind 1.25 left turns about Z with 8 mm pitch, R8 and 5° taper.",
            [[8, 0, 0], [0, -8 - 10 * tan(radians(5)), 10]],
            lambda s, d: [tuple(point(s.OrderedVertexes[k])) for k in (0, -1)],
            dict(taper=-45),
        )

    def test_rational_conic(self):
        u = self.new("conic", points=[[1, 0, 0], [1, 1, 0], [0, 1, 0]], weight=1 / sqrt(2))
        self.proof(
            "C016",
            u,
            "Set conic middle weight to cos(45°) for a unit quarter circle.",
            dict(length=pi / 2, ends=[[1, 0, 0], [0, 1, 0]], tangents=[[0, 1, 0], [-1, 0, 0]]),
            lambda s, d: dict(
                length=s.Length, ends=ends(s.Edges[0]), tangents=tangents(s.Edges[0])
            ),
            dict(weight=-1),
        )

    def test_law(self):
        u = self.new("law_curve", x_law="20*t", y_law="5*sin(360*t)", z_law="15*t^2")
        self.proof(
            "C017",
            u,
            "Evaluate (20t, 5 sin(360° t), 15t²) at t = 0.25, 0.5, 0.75.",
            [[5, 5, 15 / 16], [10, 0, 15 / 4], [15, -5, 135 / 16]],
            lambda s, d: [tuple(s.Edges[0].valueAt(t)) for t in (0.25, 0.5, 0.75)],
            dict(x_law="1/(t-0.5)"),
            atol=1e-5,
        )

    def test_foci(self):
        a = self.new("parabola", focal=4, start=-12, end=12)
        self.proof(
            "C042",
            a,
            "Compare focus (4,0) and directrix x=-4 distances at five lateral stations.",
            dict(max_error=0, vertex=[0, 0, 0]),
            lambda s, d: dict(
                max_error=max(
                    abs(dist(p, (4, 0, 0)) - (p.x + 4)) for p in s.Edges[0].discretize(Number=5)
                ),
                vertex=tuple(s.Edges[0].valueAt(0)),
            ),
            dict(focal=0),
        )
        b = self.new("hyperbola", major=3, minor=4, reverse=True)
        self.proof(
            "C043",
            b,
            "Reverse the 3×4 hyperbola and check the left branch with foci at ±5.",
            dict(vertex=[-3, 0, 0], signed_differences=[6] * 5),
            lambda s, d: dict(
                vertex=tuple(s.Edges[0].valueAt(0)),
                signed_differences=[
                    dist(p, (5, 0, 0)) - dist(p, (-5, 0, 0))
                    for p in s.Edges[0].discretize(Number=5)
                ],
            ),
            dict(end=-2),
        )

    def test_ellipse(self):
        u = self.new("ellipse", major=9, minor=3)

        def read(s, d):
            c = s.Edges[0].Curve
            return [tuple(location(c)), c.MajorRadius, c.MinorRadius]

        self.change(u, x=7, y=-4)
        self.assertEqual(read(self.shape(u), self.d), [(7, -4, 0), 9, 3])
        self.change(u, major=11)
        self.assertEqual(read(self.shape(u), self.d), [(7, -4, 0), 11, 3])
        self.change(u, minor=6)
        self.proof(
            "C049",
            u,
            "Translate the center then edit the semi-axes separately from 9×3 to 11×6.",
            [[7, -4, 0], 11, 6],
            read,
            dict(minor=14),
        )

    def test_extracted_edge(self):
        block = self.new("block", length=12, width=8, height=5)
        edge = self.new("extract_edge", target=block, face=["Top", "Front"])
        self.assertAlmostEqual(self.shape(edge).Length, 12)
        self.change(block, length=30, height=9)
        self.proof(
            "C051",
            edge,
            "Resize a 12×8×5 block to 30×8×9 and follow the top/front common edge.",
            dict(length=30, midpoint=[15, 0, 9]),
            lambda s, d: dict(length=s.Length, midpoint=tuple(center_of_mass(s))),
            dict(face=["Top", "Bottom"]),
        )


class Splines(NativeCase):
    points = [[0, 0, 0], [5, 6, 2], [11, 1, 3], [14, -2, 9]]

    def test_spline(self):
        u = self.new("studio_spline", points=self.points, axis="ABS.X", axis2="ABS.Z")
        old = self.shape(u).Edges[0].curvatureAt(0)
        moved = [self.points[0], [5, 2, 3], *self.points[2:]]
        self.change(u, points=moved)

        def read(s, d):
            edge = s.Edges[0]
            return dict(
                max_gap=max(distance(s, p) for p in moved),
                directions=tangents(edge),
                curvature_changed=abs(edge.curvatureAt(0) - old) > 1e-5,
            )

        self.proof(
            "C012",
            u,
            "Move a through point to (5,2,3), keep X and Z end slopes, check curvature response.",
            dict(max_gap=0, directions=[[1, 0, 0], [0, 0, 1]], curvature_changed=True),
            read,
            dict(points=[[0, 0, 0]] * 3),
            limits="End directions constrained. Curvature is measured.",
        )

    def test_fit(self):
        u = self.new("fit_curve", points=self.points, tolerance=0.01)
        self.proof(
            "C019",
            u,
            "Fit four ordered spatial points with a maximum error of 0.01 mm.",
            dict(max_gap=0),
            lambda s, d: dict(max_gap=max(distance(s, p) for p in self.points)),
            dict(tolerance=-0.01),
            atol=0.01,
        )

    def test_spatial_tube(self):
        points = [[0, 0, 0], [3, 2, 20], [8, 1, 45], [10, 10, 70]]
        guide = self.new("studio_spline", points=points)
        tube = self.new("tube", guide=guide, diameter=2, bore=0)

        def read(s, d):
            return dict(
                max_gap=max(distance(d.active.shapes[guide], p) for p in points),
                solids=len(s.Solids),
                cap_clearance=[distance(s, p) for p in (points[0], points[-1])],
            )

        self.proof(
            "C052",
            tube,
            "Interpolate four noncoplanar points and sweep a Ø2 solid tube along the path.",
            dict(max_gap=0, solids=1, cap_clearance=[0, 0]),
            read,
            dict(points=[[0, 0, 0]] * 3),
            ref=guide,
            atol=1e-5,
        )
