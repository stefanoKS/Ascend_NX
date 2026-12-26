"""Through-curve networks built from rational Coons patches, one per crossing cell."""

from math import cos, pi

import Part

from modeling.curves import wire
from modeling.sections import TOL


def _edge(shape, label):
    path = wire(shape, label)
    if len(path.Edges) != 1 or path.isClosed():
        raise ValueError(f"{label} must be one open curve for a boundary network")
    return path.OrderedEdges[0]


def crossing_parameter(edge, point):
    for u in edge.ParameterRange:
        if (edge.valueAt(u) - point).Length <= TOL:
            return u
    curve = edge.Curve
    u = curve.parameter(point)
    if curve.isPeriodic():
        u = edge.FirstParameter + (u - edge.FirstParameter) % curve.period()
    if (
        not edge.FirstParameter <= u <= edge.LastParameter
        or (edge.valueAt(u) - point).Length > 1e-6
    ):
        raise ValueError("Cannot resolve the intersection on the selected curve")
    return u


def _segment(edge, start, end):
    if isinstance(edge.Curve, (Part.Circle, Part.Ellipse)):
        if abs(end - start) > pi + 1e-10:
            raise ValueError("Add a crossing to split conic spans longer than a half-turn")
        # One rational cubic avoids an interior C0 knot at the half-turn.
        # Elevate the homogeneous quadratic, whose middle weight may be zero.
        a, b = edge.valueAt(start), edge.valueAt(end)
        middle = edge.valueAt((start + end) / 2)
        w = cos((end - start) / 2)
        h = middle * (1 + w) - (a + b) * 0.5
        scale = 1 + 2 * w
        poles = [a, (a + h * 2) / scale, (b + h * 2) / scale, b]
        spline = Part.BSplineCurve()
        spline.buildFromPolesMultsKnots(
            poles, [4, 4], [0, 1], False, 3, [1, scale / 3, scale / 3, 1]
        )
        return spline
    # OCC's topological conversion retains rational conics exactly.
    segment = edge.Curve.toShape(min(start, end), max(start, end)).toNurbs().Edges[0]
    spline = segment.Curve
    spline.segment(*segment.ParameterRange)
    if start > end:
        spline.reverse()
    spline.scaleKnotsToBounds()
    return spline


def _compatible(a, b):
    """Elevate and insert knots to express opposite boundaries in the same basis."""
    degree = max(a.Degree, b.Degree)
    for curve in (a, b):
        curve.increaseDegree(degree)
    for src, dst in ((a, b), (b, a)):
        for knot, mult in zip(src.getKnots()[1:-1], src.getMultiplicities()[1:-1]):
            dst.insertKnot(knot, mult, 1e-12, False)
    if a.NbPoles != b.NbPoles:
        raise ValueError("Cannot reconcile opposite boundary knots")
    knots = a.KnotSequence
    # Greville coordinates reproduce a linear ramp exactly in this spline basis.
    return [sum(knots[i + 1 : i + 1 + degree]) / degree for i in range(a.NbPoles)]


def _homogeneous(curve):
    weights = curve.getWeights()
    if abs(weights[-1] / weights[0] - 1) > 1e-9:
        raise ValueError("Network boundary endpoint weights must agree")
    return [(p * (w / weights[0]), w / weights[0]) for p, w in zip(curve.getPoles(), weights)]


def _patch(bottom, top, left, right):
    us = _compatible(bottom, top)
    vs = _compatible(left, right)
    b, t, side_a, side_b = map(_homogeneous, (bottom, top, left, right))
    poles, weights = [], []
    for i, u in enumerate(us):
        row, ws = [], []
        lower = b[0][0] * (1 - u) + b[-1][0] * u
        upper = t[0][0] * (1 - u) + t[-1][0] * u
        for j, v in enumerate(vs):
            # Blend both pairs of rails and subtract the common bilinear patch.
            pv = (
                (b[i][0] - lower) * (1 - v)
                + (t[i][0] - upper) * v
                + side_a[j][0] * (1 - u)
                + side_b[j][0] * u
            )
            w = b[i][1] * (1 - v) + t[i][1] * v + side_a[j][1] * (1 - u) + side_b[j][1] * u - 1
            if w <= 1e-9:
                raise ValueError("Split the network into smaller spans for positive weights")
            row.append(pv / w)
            ws.append(w)
        poles.append(row)
        weights.append(ws)
    surface = Part.BSplineSurface()
    surface.buildFromPolesMultsKnots(
        poles,
        bottom.getMultiplicities(),
        left.getMultiplicities(),
        bottom.getKnots(),
        left.getKnots(),
        False,
        False,
        bottom.Degree,
        left.Degree,
        weights,
    )
    return surface.toShape()


def network(sections, guides):
    if len(sections) < 2 or len(guides) < 2:
        raise ValueError("Choose at least two sections and two guides")
    rows = [_edge(s, f"Section {i}") for i, s in enumerate(sections, 1)]
    columns = [_edge(g, f"Guide {i}") for i, g in enumerate(guides, 1)]
    us = [[] for _ in rows]
    vs = [[] for _ in columns]
    for i, row in enumerate(rows):
        for j, column in enumerate(columns):
            crossing = row.section(column)
            pair = f"Section {i + 1} and guide {j + 1}"
            if len(crossing.Vertexes) != 1 or crossing.Edges:
                raise ValueError(f"{pair} must intersect exactly once")
            point = crossing.Vertexes[0].Point
            for edge, stations in ((row, us[i]), (column, vs[j])):
                u = crossing_parameter(edge, point)
                sign = -1 if edge.Orientation == "Reversed" else 1
                if stations and sign * (u - stations[-1]) <= 1e-12:
                    raise ValueError(
                        f"{pair} cross out of order. Reverse a curve or reorder the list"
                    )
                stations.append(u)
    return [
        _patch(
            _segment(rows[i], *us[i][j : j + 2]),
            _segment(rows[i + 1], *us[i + 1][j : j + 2]),
            _segment(columns[j], *vs[j][i : i + 2]),
            _segment(columns[j + 1], *vs[j + 1][i : i + 2]),
        )
        for i in range(len(rows) - 1)
        for j in range(len(columns) - 1)
    ]
