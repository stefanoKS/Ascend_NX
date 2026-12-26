"""Local cutters with planar stop faces on straight convex edges."""

from math import acos, pi, sin, sqrt

import Part

from core.cad_values import point
from modeling.sections import TOL


def _inset(n, m):
    v = m * n.dot(m) - n
    if v.Length <= TOL:
        raise ValueError("The selected edge is tangent between its supports")
    return v.normalize()


def corner(body, edge):
    faces = body.ancestorsOfType(edge, Part.Face)
    if (
        len(faces) != 2
        or not isinstance(edge.Curve, Part.Line)
        or any(not isinstance(f.Surface, Part.Plane) for f in faces)
    ):
        raise ValueError("Choose a straight edge between two planar faces")
    left, right = [f.normalAt(0, 0) for f in faces]
    u, v = sorted(
        (_inset(left, right), _inset(right, left)),
        key=lambda x: tuple(-abs(n) for n in x) + tuple(x),
    )
    a, b = sorted(
        (point(vertex) for vertex in edge.Vertexes), key=lambda p: tuple(round(x, 8) for x in p)
    )
    z = (b - a).normalize()
    eps = max(1e-5, min(0.001, edge.Length * 1e-4))
    mid = (a + b) / 2
    if not body.isInside(mid + (u + v) * eps, TOL, False) or body.isInside(
        mid - (u + v) * eps, TOL, False
    ):
        raise ValueError("This option requires a convex corner")
    if max(abs(z.dot(u)), abs(z.dot(v))) > TOL:
        raise ValueError("The supports do not meet along the selected line")
    return a, b, z, u, v


def distances(values, theta):
    a = values.positive("distance")
    method = values.raw["chamfer_type"]
    if method == "Symmetric":
        b = a
    elif method == "Two distances":
        b = values.positive("distance2")
    elif method == "Distance and angle":
        angle = values.number("angle", "angle")
        if not 1e-7 < angle < pi - theta - 1e-7:
            raise ValueError("Use an angle below the supplement of the corner angle")
        b = a * sin(angle) / sin(theta + angle)
    else:
        raise ValueError("Select a chamfer method")
    return (b, a) if values.flag("reverse") else (a, b)


def _round(a, b, u, v, r):
    arc = Part.Arc(a + u * r, a + (u + v) * (r * (1 - 1 / sqrt(2))), a + v * r)
    wire = Part.Wire([Part.makeLine(a, a + u * r), arc.toShape(), Part.makeLine(a + v * r, a)])
    return Part.Face(wire).extrude(b - a)


def _cap(curve, c, d=None):
    start = curve.value(curve.FirstParameter)
    end = curve.value(curve.LastParameter)
    edges = [curve.toShape(), Part.makeLine(start, c), Part.makeLine(end, c if d is None else d)]
    if d is not None:
        edges.append(Part.makeLine(c, d))
    return Part.Face(Part.Wire(Part.sortEdges(edges)[0]))


def _variable(a, b, u, v, values):
    """Exact rational quadratic quarter circles, linear or cubic in the axial coordinate."""
    surface = Part.BSplineSurface()
    n = len(values)
    poles = []
    for i, r in enumerate(values):
        p = a + (b - a) * (i / (n - 1))
        poles.append([p + u * r, p, p + v * r])
    surface.buildFromPolesMultsKnots(
        poles,
        [n, n],
        [3, 3],
        [0.0, 1.0],
        [0.0, 1.0],
        False,
        False,
        n - 1,
        2,
        [[1, 1 / sqrt(2), 1] for _ in values],
    )
    faces = [
        surface.toShape(),
        _cap(surface.uIso(0), a),
        _cap(surface.uIso(1), b),
        _cap(surface.vIso(0), a, b),
        _cap(surface.vIso(1), a, b),
    ]
    body = Part.makeSolid(Part.makeShell(faces))
    if body.Volume < 0:
        body.reverse()
    return body


def law(v):
    r = v.positive("radius")
    if v.raw["blend_type"] == "Constant":
        return [(0, r), (1, r)]
    if v.raw["blend_type"] != "Variable" or v.raw["interpolation"] not in ("Linear", "Smooth"):
        raise ValueError("Choose constant or variable radius and a valid interpolation")
    rows = v.raw["radius_points"]
    if not isinstance(rows, (list, tuple)) or len(rows) > 30:
        raise ValueError("Use up to 30 intermediate radius stations")
    points = [(0, r)]
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            raise ValueError("Use one percentage and radius on each row")
        fraction = v.q.read(row[0], None) / 100
        value = v.q.read(row[1], "length")
        if not points[-1][0] < fraction < 1 or value <= TOL:
            raise ValueError("Use increasing percentages between 0 and 100 with positive radii")
        points.append((fraction, value))
    points.append((1, v.positive("end_radius")))
    return points


def cutters(body, edge, op, values):
    a, b, z, u, v = corner(body, edge)
    if op != "chamfer" and values.flag("reverse"):
        a, b, z = b, a, -z
    start, end = values.number("start_stop"), values.number("end_stop")
    if min(start, end) < 0 or start + end >= edge.Length - TOL:
        raise ValueError("Stop distances must be nonnegative and leave part of the edge")
    a += z * start
    b -= z * end
    if op == "chamfer":
        theta = acos(max(-1, min(1, u.dot(v))))
        d1, d2 = distances(values, theta)
        wedge = Part.Face(Part.makePolygon([a, a + u * d1, a + v * d2, a]))
        yield wedge.extrude(b - a), wedge.Area * (b - a).Length
        return
    if abs(u.dot(v)) > TOL:
        raise ValueError("Variable and partial blends require perpendicular planar supports")
    points = law(values)
    for (low, r), (high, s) in zip(points, points[1:]):
        p, q = a + (b - a) * low, a + (b - a) * high
        if (q - p).Length < TOL:
            raise ValueError("Increase the spacing between radius stations")
        if abs(r - s) <= TOL:
            cutter = _round(p, q, u, v, r)
            integral = r * r
        else:
            smooth = values.raw["interpolation"] == "Smooth"
            cutter = _variable(p, q, u, v, [r, r, s, s] if smooth else [r, s])
            # Smooth uses cubic h=3t²−2t³, integral(h²,0,1)=13/35.
            integral = r * s + (r - s) ** 2 * (13 / 35 if smooth else 1 / 3)
        yield cutter, (q - p).Length * (1 - pi / 4) * integral
