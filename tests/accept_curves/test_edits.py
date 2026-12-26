"""Direction, stationing, continuity and approximation through native editing."""

from math import pi
from core.cad_values import bounds, point
from modeling.curves import endpoint
from modeling.refine import report
from .actions import NativeCase, distance


def sampled_error(a, b):
    return max(
        distance(target, p)
        for source, target in ((a, b), (b, a))
        for e in source.Edges
        for p in e.discretize(Number=25)
    )


class Directed(NativeCase):
    def test_mixed(self):
        a = self.line((5, -8, 0), (5, 0, 0))
        arc = self.new("curve_arc", radius=5, start=0, end=90)
        path = self.new("composite", sections=[a, arc])

        def read(s, d):
            first, last = s.OrderedEdges
            return dict(
                length=s.Length,
                vertices=[tuple(point(v)) for v in s.OrderedVertexes],
                joint_dot=endpoint(first, True)[1].dot(endpoint(last)[1]),
            )

        self.proof(
            "C050",
            path,
            "Order an 8 mm tangent lead and R5 quarter arc.",
            dict(length=8 + 2.5 * pi, vertices=[[5, -8, 0], [5, 0, 0], [0, 5, 0]], joint_dot=1),
            read,
            dict(sections=[arc, a]),
            reason="Segment 2",
        )

    def test_gap(self):
        a = self.line((0, 0, 0), (5, 0, 0))
        b = self.line((5 + 5e-8, 0, 0), (5, 4, 0))
        join = self.new("composite", sections=[a, b])
        self.proof(
            "C053",
            join,
            "Join a 5×4 elbow with a 0.00000005 mm gap and reject a 1 mm break.",
            dict(vertices=3, length=9, shared=True),
            lambda s, d: dict(
                vertices=len(s.Vertexes),
                length=s.Length,
                shared=s.OrderedEdges[0]
                .lastVertex(True)
                .isSame(s.OrderedEdges[1].firstVertex(True)),
            ),
            dict(x=6),
            ref=b,
            reason="Segment 2",
            limits="Within 1e-7 mm chain tolerance.",
        )

    def test_station(self):
        a = self.line((0, 0, 0), (10, 0, 0))
        b = self.line((10, 0, 0), (10, 6, 0))
        path = self.new("composite", sections=[a, b])
        near, far, u = [
            self.new("curve_point", source=path, reverse=True, parameter=t)
            for t in (0.24, 0.26, 0.25)
        ]

        def read(s, d):
            t = (point(d.active.shapes[far]) - point(d.active.shapes[near])).normalize()
            v = point(s)
            return dict(
                station=tuple(v),
                distance=6 - v.y,
                tangent=tuple(t),
                length=d.active.shapes[path].Length,
            )

        self.proof(
            "C057",
            u,
            "Read a quarter station from the end of a 10+6 mm path and finite-difference its tangent.",
            dict(station=[10, 2, 0], distance=4, tangent=[0, -1, 0], length=16),
            read,
            dict(parameter=1.2),
            limits="Tangent verified from two neighboring point-on-curve stations.",
        )

    def test_reversed_sweep(self):
        path = self.new("curve_line", z2=80)
        box = self.new("sketch", elements=[dict(type="rectangle", x=-5, y=-2, width=10, height=4)])
        reverse = self.new("reverse_curve", source=path)
        u = self.new(
            "sweep", section=box, guide=reverse, placement="On guide", path_start=0, path_end=25
        )
        self.proof(
            "C054",
            u,
            "Sweep the first 25% of a reversed 80 mm line with a 10×4 profile.",
            dict(volume=800, z_bounds=[60, 80]),
            lambda s, d: dict(volume=s.Volume, z_bounds=[bounds(s).ZMin, bounds(s).ZMax]),
            dict(source=reverse),
            ref=reverse,
        )

    def test_branch_and_edit(self):
        a = self.line((-10, 0, 0), (10, 0, 0))
        boundary = self.new("curve_circle", radius=5)
        piece = self.new("trim_curve", source=a, tool=boundary, keep_point=[8, 0, 0])

        def read(s, d):
            return dict(
                length=s.Length,
                x=[bounds(s).XMin, bounds(s).XMax],
                linked=set(d.active.parents[piece]) == {a, boundary},
            )

        self.proof(
            "C038",
            piece,
            "Cross R5 twice and retain the interval containing (8,0,0).",
            dict(length=5, x=[5, 10], linked=True),
            read,
            dict(keep_point=[5, 0, 0]),
        )
        self.change(boundary, radius=6)
        self.proof(
            "C040",
            piece,
            "Edit the trim boundary from R5 to R6 without changing the picked branch or parents.",
            dict(length=4, x=[6, 10], linked=True),
            read,
            dict(radius=12),
            ref=boundary,
        )

    def test_divide_and_simplify(self):
        a = self.line((0, 0, 0), (18, 0, 0))
        split = self.new("divide_curve", source=a, count=6)
        self.proof(
            "C044",
            split,
            "Divide an 18 mm line into six equal intervals.",
            dict(lengths=[3] * 6, total=18),
            lambda s, d: dict(lengths=[e.Length for e in s.Edges], total=s.Length),
            dict(count=0),
        )
        reduced = self.new("simplify_curve", source=split, tolerance=0.01)
        self.proof(
            "C047",
            reduced,
            "Simplify six collinear segments with a 0.01 mm deviation budget.",
            dict(segments=1, length=18, gap=0),
            lambda s, d: dict(
                segments=len(s.Edges), length=s.Length, gap=sampled_error(d.active.shapes[split], s)
            ),
            dict(tolerance=-1),
        )

    def test_continuation(self):
        arc = self.new("curve_arc", radius=4, start=0, end=90)
        u = self.new("extend_curve", source=arc, distance=pi, continuation="Curvature")

        def read(s, d):
            a, b = s.OrderedEdges
            pa, ta = endpoint(a, True)
            pb, tb = endpoint(b)
            return dict(
                length=s.Length,
                gap=(pa - pb).Length,
                dot=ta.dot(tb),
                curvatures=[a.curvatureAt(a.LastParameter), b.curvatureAt(b.FirstParameter)],
            )

        self.proof(
            "C055",
            u,
            "Continue an R4 arc by π mm with matched curvature.",
            dict(length=3 * pi, gap=0, dot=1, curvatures=[0.25, 0.25]),
            read,
            dict(distance=26),
        )


class Refine(NativeCase):
    def test_smooth_chain(self):
        a = self.line((0, 0, 0), (20, 0, 0))
        b = self.line((20, 0, 0), (20, 15, 0))
        path = self.new("composite", sections=[a, b])
        u = self.new("smooth_chain", source=path, tolerance=1)

        def read(s, d):
            edges = s.OrderedEdges
            return dict(
                dots=[endpoint(a, True)[1].dot(endpoint(b)[1]) for a, b in zip(edges, edges[1:])],
                within_1mm=sampled_error(d.active.shapes[path], s) <= 1,
            )

        self.proof(
            "C041",
            u,
            "Smooth a 20×15 elbow within 1 mm and check both joins.",
            dict(dots=[1, 1], within_1mm=True),
            read,
            dict(tolerance=0),
        )

    def test_spline_spike(self):
        data = [[0, 0, 0], [4, 0, 0], [8, 4, 0], [12, 0, 0], [16, 0, 0], [20, 3, 0], [24, 0, 0]]
        a = self.new("studio_spline", points=data)
        u = self.new("smooth_spline", source=a, tolerance=1, strength=0.7, preserve_tangents=True)

        def peak(e):
            start, end = e.ParameterRange
            return max(e.curvatureAt(start + (end - start) * i / 150) for i in range(151))

        def read(s, d):
            orig = d.active.shapes[a].Edges[0]
            edit = s.Edges[0]
            gaps, dots = [], []
            for end in (True, False):
                p, t = endpoint(orig, end)
                q, r = endpoint(edit, end)
                gaps.append((p - q).Length)
                dots.append(t.dot(r))
            return dict(
                peak_reduced=peak(edit) < peak(orig),
                within_1mm=sampled_error(orig, edit) <= 1,
                end_gaps=gaps,
                dots=dots,
            )

        self.proof(
            "C046",
            u,
            "Smooth a seven-point spline at strength 0.7 and compare 151 curvature samples.",
            dict(peak_reduced=True, within_1mm=True, end_gaps=[0, 0], dots=[1, 1]),
            read,
            dict(strength=2),
        )

    def test_rebuild(self):
        a = self.new("studio_spline", points=[[0, 0, 0], [12, 6, 4], [26, 10, 18]])
        u = self.new("rebuild_spline", source=a, degree=4, pole_count=10, tolerance=0.005)

        def read(s, d):
            src = d.active.shapes[a]
            c = s.Edges[0].Curve
            return dict(
                degree=c.Degree,
                poles=c.NbPoles,
                max_sample_error=sampled_error(src, s),
                report="sampled max error" in report("rebuild_spline", src, s),
            )

        self.proof(
            "C056",
            u,
            "Refit a spatial spline with 10 poles and degree 4 at 0.005 mm tolerance.",
            dict(degree=4, poles=10, max_sample_error=0, report=True),
            read,
            dict(degree=3, pole_count=4, tolerance=0.00001),
            atol=0.005,
            limits="Bidirectional error sampled at 25 locations on each edge.",
        )
