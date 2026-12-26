"""Inspect output profiles without closing gaps or excluding valid open sheet paths."""

from math import dist

import Part

from core.units import UNITS
from modeling.sections import Inputs, TOL, _edges
from .extras import members, cut_corners


def _xy(point):
    return point.x, point.y


def _spans(edge):
    """Split a spline into monotone spans for exact pairwise section tests.

    A loop can occur within one Bézier span. A monotone control polygon on
    either coordinate precludes this, including for positive rational weights.
    """
    curve = edge.Curve
    if not isinstance(curve, (Part.BSplineCurve, Part.BezierCurve)):
        yield edge
        return
    curve = curve.copy()
    curve.segment(*edge.ParameterRange)
    spans = curve.toBezier() if isinstance(curve, Part.BSplineCurve) else [curve]
    pending = [(s, 0) for s in spans]
    while pending:
        span, depth = pending.pop()
        poles = span.getPoles()
        for axis in (0, 1):
            delta = [b[axis] - a[axis] for a, b in zip(poles, poles[1:])]
            if (min(delta) >= 0 and max(delta) > 0) or (max(delta) <= 0 and min(delta) < 0):
                yield span.toShape()
                break
        else:
            if depth >= 24:
                raise ValueError("Check for a stationary spline point")
            left = span.copy()
            left.segment(0, 0.5)
            span.segment(0.5, 1)
            pending.extend([(left, depth + 1), (span, depth + 1)])


def _bad_points(raw, q):
    try:
        if "points" in raw:
            pts = list(Inputs(raw, q).points("points", 2))
            return [_xy(a) for a, b in zip(pts, pts[1:]) if (a - b).Length <= TOL]
        v = Inputs({"x": 0, "y": 0, **raw}, q)
        return [(v.number("x"), v.number("y"))]
    except ValueError:
        return []


def profile(elements, q):
    """Return actionable findings in sketch coordinates, including their owners."""
    elements = cut_corners(elements, q)
    issues = []
    edges = []
    ends = []

    def issue(kind, ids, points, message):
        owners = sorted(set(ids))
        names = ", ".join(map(str, owners)) or "Profile"
        issues.append(
            dict(kind=kind, elements=owners, points=points, message=f"{names} · {message}")
        )

    for i, raw in enumerate(elements, 1):
        if raw.get("construction") or raw["type"] == "sketch_point":
            continue
        try:
            for member in members(elements, i - 1, q):
                values = Inputs({"x": 0, "y": 0, **member}, q)
                for edge in _edges(member["type"], values):
                    if edge.Length <= TOL:
                        issue("zero", [i], [_xy(edge.CenterOfMass)], "Zero-length edge")
                        continue
                    for span in _spans(edge):
                        points = [] if span.isClosed() else [_xy(v.Point) for v in span.Vertexes]
                        ends.extend((i, p) for p in points)
                        edges.append((i, span, points))
        except (ValueError, RuntimeError, Part.OCCError) as exc:
            points = _bad_points(raw, q)
            if points and ("distinct" in str(exc) or "Adjacent" in str(exc)):
                issue("zero", [i], points, "Zero-length segment")
            else:
                issue("invalid", [i], points, str(exc))

    for index, (i, a, first) in enumerate(edges):
        for j, b, second in edges[:index]:
            if not a.BoundBox.intersect(b.BoundBox):
                continue
            intersection = a.section(b)
            if intersection.Edges:
                overlap = intersection.Edges[0]
                issue(
                    "overlap", [i, j], [_xy(v.Point) for v in overlap.Vertexes], "Overlapping edges"
                )
                continue
            for vertex in intersection.Vertexes:
                p = _xy(vertex.Point)
                if not all(any(dist(p, t) <= TOL for t in ends) for ends in (first, second)):
                    issue("crossing", [i, j], [p], "Crossing or branch inside an edge")
    dangling = []
    seen = set()
    for i, (owner, p) in enumerate(ends):
        if i in seen:
            continue
        matches = [j for j, (_, point) in enumerate(ends) if dist(p, point) <= TOL]
        seen.update(matches)
        if len(matches) > 2:
            issue("branch", [ends[j][0] for j in matches], [p], "More than two edges meet")
        elif len(matches) == 1:
            dangling.append((owner, p))
    while dangling:
        i, a = dangling.pop()
        if dangling:
            j, b = min(dangling, key=lambda row: dist(a, row[1]))
            dangling.remove((j, b))
            gap = dist(a, b) / UNITS[q.units][0]
            issue("gap", [i, j], [a, b], f"Open endpoints · {gap:.6g} {q.units} apart")
        else:
            issue("gap", [i], [a], "Open endpoint")
    if not edges and not issues:
        issue("empty", [], [], "No output curves")
    return issues
