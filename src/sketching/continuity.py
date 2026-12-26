"""Geometric continuity of regular, open planar endpoints in millimetres."""

from math import cos, dist, hypot, isfinite, sin

from .geometry import difference, direction, item, point, turn


def _curve(v):
    """Match the exact curves used by modeling.sections and sketching.extras."""
    import Part
    from FreeCAD import Vector
    from modeling.sections import TOL

    pts = [Vector(x, y) for x, y in v["points"]]
    if len(pts) < 2 or any((b - a).Length <= TOL for a, b in zip(pts, pts[1:])):
        raise ValueError("Choose a spline with distinct adjacent points")
    if v["type"] == "spline":
        if v.get("closed") or (pts[0] - pts[-1]).Length <= TOL:
            raise ValueError("Continuity requires an open spline with separate endpoints")
        curve = Part.BSplineCurve()
        curve.interpolate(Points=pts, PeriodicFlag=False, Tolerance=TOL)
    else:
        if len(pts) > 25:
            raise ValueError("Use 2 to 25 poles for a sketch curve")
        curve = Part.BezierCurve()
        curve.setPoles(pts)
        if v["type"] == "sketch_conic":
            if len(pts) != 3:
                raise ValueError("A conic needs three control points")
            curve.setWeight(2, v["weight"])
    return curve


def endpoint(elements, key):
    """Return inward unit tangent, signed curvature and its arc-length derivative."""
    v = item(elements, key)
    owner, _, role = key.partition(".")
    start = role in ("start", "p1")
    sign = 1 if start else -1
    if v["type"] == "line":
        x, y = direction(elements, owner)
        length = hypot(x, y)
        if length < 1e-7:
            raise ValueError("Choose a line with two distinct endpoints")
        return (sign * x / length, sign * y / length), 0.0, 0.0
    if v["type"] == "arc":
        sign *= 1 if v["end"] > v["start"] else -1
        angle = v[role]
        if v["radius"] <= 0 or abs(v["end"] - v["start"]) < 1e-9:
            raise ValueError("Choose an arc with a positive radius and a nonzero sweep")
        return (-sign * sin(angle), sign * cos(angle)), sign / v["radius"], 0.0
    if v["type"] not in ("spline", "pole_spline", "sketch_conic"):
        raise ValueError("Choose an open line, arc, spline or conic endpoint")
    import Part

    try:
        curve = _curve(v)
        _, d, a, j = curve.getD3(curve.FirstParameter if start else curve.LastParameter)
    except (Part.OCCError, RuntimeError) as exc:
        raise ValueError("The selected curve has no regular endpoint derivatives") from exc
    speed = d.Length
    if speed < 1e-12:
        raise ValueError("Choose a regular endpoint with a nonzero tangent")
    # Reversing orientation negates signed curvature. Its derivative by
    # oriented arc length has the same value under either parameterization.
    cross = d.x * a.y - d.y * a.x
    curvature = sign * cross / speed**3
    rate = (d.x * j.y - d.y * j.x) / speed**4 - 3 * cross * d.dot(a) / speed**6
    if not isfinite(curvature) or not isfinite(rate):
        raise ValueError("Choose an endpoint with finite curvature")
    return (sign * d.x / speed, sign * d.y / speed), curvature, rate


def _scale(v):
    if v["type"] == "line":
        return hypot(v["x2"] - v["x"], v["y2"] - v["y"])
    if v["type"] == "arc":
        return v["radius"]
    return dist(v["points"][0], v["points"][-1])


def join(initial, a, b, kind, joined):
    """Use one scalar per continuity condition to avoid dependent vector rows."""
    if a.partition(".")[0] == b.partition(".")[0]:
        raise ValueError("Select endpoints on two different curves")
    first, second = item(initial, a), item(initial, b)
    kinds = {
        "line" if v["type"] in ("spline", "pole_spline") and len(v["points"]) == 2
        else v["type"]
        for v in (first, second)
    }
    if kinds == {"line", "arc"}:
        raise ValueError("A straight line and a finite arc cannot match curvature. Use G1.")
    if kinds == {"line"}:
        raise ValueError("Two straight lines already have zero curvature. Use G1.")
    if kinds == {"arc"} and kind == "curvature_rate":
        raise ValueError("Arcs have constant curvature. Use G2 to match both circular arcs.")
    if kind == "curvature_rate" and not any(
        v["type"] in ("sketch_conic", "spline", "pole_spline") and len(v["points"]) >= 3
        for v in (first, second)
    ):
        raise ValueError("G3 needs a spline or conic with at least three points")
    # A fixed local length makes curvature residuals dimensionless and
    # independent of whether the document displays inches or millimetres.
    scale = max(1, min(_scale(first), _scale(second)))

    def residual(v):
        u, ka, ra = endpoint(v, a)
        w, kb, rb = endpoint(v, b)
        errors = [] if joined else list(difference(point(v, a), point(v, b)))
        errors.extend((turn(u, (-w[0], -w[1])), (ka + kb) * scale))
        if kind == "curvature_rate":
            errors.append((ra - rb) * scale**2)
        return tuple(errors)

    return residual
