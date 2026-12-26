"""Projection, supported curves, joins and moving coordinate frames."""

from math import hypot, pi, sqrt

from FreeCAD import Vector
import Part
from core.cad_values import center_of_mass
from .actions import NativeCase, distance, ends, tangents


def barrel_error(s):
    return max(abs(hypot(p.x, p.y) - 10) for e in s.Edges for p in e.discretize(Number=25))


class Supports(NativeCase):
    def test_wrapped(self):
        cyl = self.new("cylinder", diameter=20, height=30)
        support = dict(target=cyl, face="Unique Cylinder")
        geo = self.new("curve_on_surface", **support)
        proj = self.new("curve_on_surface", **support, curve_type="Projection")

        def measure(s, d):
            g = d.active.shapes[geo]
            return dict(
                geodesic_length=g.Length,
                distinct=s.Length > g.Length,
                max_radial_error=[barrel_error(w) for w in (g, s)],
            )

        self.proof(
            "C014",
            proj,
            "Trace both projection and geodesic on R10 barrel over 18 mm rise and 108°.",
            dict(geodesic_length=hypot(18, 6 * pi), distinct=True, max_radial_error=[0, 0]),
            measure,
            dict(face="Missing"),
            atol=1e-5,
        )
        offset = self.new("offset_in_face", **support, source=geo, distance=2)
        old = self.shape(offset)
        self.change(offset, reverse=True)

        def mid(s):
            e = s.Edges[0]
            return e.valueAt(sum(e.ParameterRange) / 2)

        def read(s, d):
            from math import atan2

            a, b = mid(old), mid(s)
            return dict(
                max_radial_error=[barrel_error(x) for x in (old, s)],
                unrolled_distance=hypot(a.z - b.z, 10 * (atan2(a.y, a.x) - atan2(b.y, b.x))),
                length=s.Length,
            )

        self.proof(
            "C024",
            offset,
            "Reverse a 2 mm in-face offset and measure 4 mm separation in the developed cylinder.",
            dict(max_radial_error=[0, 0], unrolled_distance=4, length=hypot(18, 6 * pi)),
            read,
            dict(distance=100),
            atol=1e-5,
        )

    def test_projection(self):
        c = self.fixture(
            next(f for f in Part.makeCylinder(10, 10).Faces if isinstance(f.Surface, Part.Cylinder))
        )
        line = self.line((15, 3, 2), (15, 3, 8))
        normal = self.new("project_curve", source=line, tool=c)
        u = self.new("project_curve", source=line, tool=c, direction="ABS.X")
        self.proof(
            "C020",
            u,
            "Project (15,3,z) onto R10 barrel along normal and X, compare branch centers.",
            dict(
                normal=[50 / sqrt(26), 10 / sqrt(26), 5],
                vector=[[-sqrt(91), 3, 5], [sqrt(91), 3, 5]],
            ),
            lambda s, d: dict(
                normal=tuple(center_of_mass(d.active.shapes[normal])),
                vector=sorted(tuple(center_of_mass(e)) for e in s.Edges),
            ),
            dict(direction="ABS.Z"),
        )

    def test_plane_traces(self):
        c = self.new("cylinder", diameter=20, height=20, z=-5)
        a = self.new("intersection_curve", source=c, plane="ABS.XY")
        self.assertAlmostEqual(self.shape(a).Length, 20 * pi)
        self.change(c, diameter=10)
        self.proof(
            "C021",
            a,
            "Intersect the XY plane with a barrel resized from Ø20 to Ø10.",
            dict(circumference=10 * pi, center=[0, 0, 0]),
            lambda s, d: dict(circumference=s.Length, center=tuple(center_of_mass(s))),
            dict(z=2),
            ref=c,
        )
        cuts = self.new("section_curve", target=c, start=12, pitch=-5, count=3)
        self.proof(
            "C032",
            cuts,
            "Section Ø10 at z=12 with -5 mm pitch and three stations.",
            dict(heights=[2, 7, 12], total=30 * pi),
            lambda s, d: dict(heights=sorted(center_of_mass(w).z for w in s.Wires), total=s.Length),
            dict(pitch=-9),
            reason="Section 3",
        )

    def test_shadow(self):
        b = self.new("block", length=14, width=10, height=4)
        bore = self.new("cylinder", diameter=4, x=5, y=5, height=8, z=-2)
        part = self.new("boolean", target=b, tool=bore, boolean="Subtract")
        shadow = self.new("shadow_curve", target=part, plane="ABS.YZ")
        self.assertAlmostEqual(self.shape(shadow).Length, 28)
        self.change(shadow, plane="ABS.XY")
        self.proof(
            "C022",
            shadow,
            "Change viewing direction X to Z on a 14×10×4 prism with a Ø4 through hole.",
            dict(loops=2, total=48 + 4 * pi),
            lambda s, d: dict(loops=len(s.Wires), total=s.Length),
            dict(plane="Missing.XY"),
        )

    def test_signed_offset(self):
        rect = self.new("sketch", elements=[dict(type="rectangle", x=0, y=0, width=14, height=10)])
        inner = self.new("offset_curve", source=rect, distance=-2)
        outer = self.new("offset_curve", source=rect, distance=2)
        self.proof(
            "C023",
            outer,
            "Offset a 14×10 rectangle by ±2 mm and check trimmed straight corners.",
            dict(sides=[[6, 6, 10, 10], [14, 14, 18, 18]]),
            lambda s, d: dict(
                sides=[sorted(e.Length for e in d.active.shapes[k].Edges) for k in [inner, outer]]
            ),
            dict(distance=0),
        )

    def test_combined(self):
        a = self.line((0, 0, 0), (20, 10, 0))
        b = self.line((0, 0, 0), (20, 0, 30))
        u = self.new("combined_projection", source=a, axis="ABS.Z", second=b, axis2="ABS.Y")
        self.proof(
            "C028",
            u,
            "Combine plan (20,10) and elevation (20,30) by orthogonal projection.",
            dict(length=sqrt(1400), mid=[10, 5, 15]),
            lambda s, d: dict(length=s.Length, mid=tuple(center_of_mass(s.Edges[0]))),
            dict(axis2="ABS.Z"),
        )

    def test_iso(self):
        g = self.new(
            "through_points",
            columns=2,
            points=[[0, 0, 0], [20, 0, 0], [0, 20, 0], [20, 20, 8]],
            poles=True,
        )
        iso = self.new("iso_curve", target=g, isoparameter="U", parameter=0.5)
        self.proof(
            "C030",
            iso,
            "Extract U=0.5 from the bilinear spline with corner rise 8 mm.",
            dict(mid=[10, 10, 2], length=hypot(20, 4), constant_u=0.5),
            lambda s, d: dict(
                mid=tuple(center_of_mass(s)),
                length=s.Length,
                constant_u=d.active.shapes[g].Faces[0].Surface.parameter(center_of_mass(s))[0],
            ),
            dict(parameter=2),
        )


class Connections(NativeCase):
    def test_bridge(self):
        a = self.new("curve_arc", radius=5, start=-90, end=0)
        b = self.new("curve_arc", radius=3, x=4, y=10, start=0, end=90)
        u = self.new("bridge", source=a, second=b, continuity="G0")
        self.assertLess(distance(self.shape(u), (5, 0, 0)), 1e-6)
        self.change(u, continuity="G1")
        self.assertTrue(all(t[1] > 0.999999 for t in tangents(self.shape(u).Edges[0])))
        self.change(u, continuity="G2")

        def read(s, d):
            e = s.Edges[0]
            return dict(
                ends=ends(e),
                tangents=tangents(e),
                centers=[tuple(e.centerOfCurvatureAt(t)) for t in e.ParameterRange],
            )

        self.proof(
            "C025",
            u,
            "Raise a bridge between R5 and R3 arcs from G0 through G1 to G2, measure both ends.",
            dict(
                ends=[[5, 0, 0], [7, 10, 0]],
                tangents=[[0, 1, 0]] * 2,
                centers=[[0, 0, 0], [4, 10, 0]],
            ),
            read,
            dict(continuity="G4"),
        )

    def test_curve_blend_and_length(self):
        a = self.line((0, 0, 0), (10, 0, 0))
        b = self.line((10, 0, 0), (10, 6, 0))
        fillet = self.new("blend_curve", source=a, second=b, radius=2)
        self.proof(
            "C026",
            fillet,
            "Fillet the orthogonal legs 10×6 with radius 2.",
            dict(ends=[[8, 0, 0], [10, 2, 0]], radius=2, tangents=[[1, 0, 0], [0, 1, 0]]),
            lambda s, d: dict(
                ends=ends(s.Edges[0]), radius=s.Edges[0].Curve.Radius, tangents=tangents(s.Edges[0])
            ),
            dict(radius=7),
        )
        arc = self.new("arc_length", source=fillet, length=2 * pi, reverse=True)
        self.proof(
            "C039",
            arc,
            "Hold the terminal point (10,2,0) while lengthening R2 to a semicircle.",
            dict(length=2 * pi, ends=[[10, 2, 0], [6, 2, 0]]),
            lambda s, d: dict(length=s.Length, ends=ends(s.Edges[0])),
            dict(length=13),
        )

    def test_transform(self):
        base = self.d.add("csys", "Scale center", offset=(3, 0, 0))
        a = self.line((5, 0, 0), (10, 0, 0))
        scaled = self.new("scale_curve", source=a, frame=base, factor=2)
        self.proof(
            "C037",
            scaled,
            "Double x=[5,10] about a datum centered at x=3.",
            dict(length=10, mid=[12, 0, 0]),
            lambda s, d: dict(length=s.Length, mid=tuple(center_of_mass(s))),
            dict(factor=-1),
        )
        mirrored = self.new("mirror_curve", source=a, plane="ABS.YZ")
        self.change(a, x2=15)
        self.proof(
            "C035",
            mirrored,
            "Extend x=[5,10] to x=[5,15] and compare centers across the YZ plane.",
            dict(pair=[10, -10], length=10),
            lambda s, d: dict(
                pair=[center_of_mass(m).x for m in [d.active.shapes[a], s]], length=s.Length
            ),
            dict(plane="Missing"),
        )

    def test_along_spline(self):
        path = self.new("studio_spline", points=[[0, 0, 0], [4, 3, 5], [10, 6, 3], [16, 1, 8]])
        u = self.new("offset_3d", source=path, along_path=True, distance=-2)

        def read(s, d):
            a = d.active.shapes[path].Edges[0]
            b = s.Edges[0]
            lo, hi = a.ParameterRange

            def err(t):
                normal = Vector(0, 0, 1).cross(a.tangentAt(t)).normalize()
                return (b.valueAt(t) - a.valueAt(t) + 2 * normal).Length

            return dict(max_vector_error=max(err(lo + (hi - lo) * i / 10) for i in range(11)))

        self.proof(
            "C036",
            u,
            "Compare -2 mm moving offsets with normalized Z × tangent at 11 spatial stations.",
            dict(max_vector_error=0),
            read,
            dict(distance="2 deg"),
        )
