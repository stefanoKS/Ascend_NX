"""Associative curve-to-curve or point bridges with independently matched ends."""

from math import comb, isfinite
from FreeCAD import Vector
import Part

from core.geometry_datums import edge_by_token
from modeling.curves import parameter, wire
from modeling.sections import TOL

ORDERS = ("G0", "G1", "G2", "G3")
SHAPES = ("Tangent scales", "Depth and skew", "Through point", "Conic")
ENDS = (
    ("source", "start_ref", "axis", "reverse", "begin_pct", "flip_start", "influence"),
    ("second", "end_ref", "axis2", "reverse_second", "finish_pct", "flip_end", "end_influence"),
)


def extended(data):
    # Let old feature records replay the original curve routine exactly.
    return data.get("continuity") == "G3" or any(
        k in data
        for k in (
            "end_continuity",
            "shape_control",
            "start_ref",
            "end_ref",
            "source_key",
            "second_key",
            "begin_pct",
            "finish_pct",
            "influence",
            "end_influence",
            "flip_start",
            "flip_end",
        )
    )


def _number(v, key, default):
    return v.number(key, None) if key in v.raw else default


def _frame(v, key, frames):
    ref = frames.get(v.raw.get(key))
    if ref is None:
        raise ValueError("Select a point or axis for the bridge")
    return ref


def _jet(edge, u, order, flip=False):
    """Position and oriented derivatives with respect to actual arc length."""
    if not order:
        return [edge.valueAt(u)]
    c = edge.Curve
    if isinstance(c, Part.BSplineCurve):
        for i, t in enumerate(c.getKnots(), 1):
            if edge.FirstParameter < t < edge.LastParameter and abs(t - u) < 1e-10:
                if c.Degree - c.getMultiplicity(i) < order:
                    raise ValueError("Move the station off the knot or reduce continuity")
    sign = -1 if (edge.Orientation == "Reversed") != flip else 1
    p, d, a, j = c.getD3(u)
    speed = d.Length
    if speed < 1e-12:
        raise ValueError("Choose a regular point on the support")
    result = [p, d * (sign / speed)]
    if order > 1:
        h = d.dot(a)
        result.append(a * (1 / speed**2) - d * (h / speed**4))
    if order > 2:
        g = a.dot(a) + d.dot(j)
        result.append(
            (
                j * (1 / speed**3)
                - a * (3 * h / speed**5)
                + d * (4 * h * h / speed**7 - g / speed**5)
            )
            * sign
        )
    return result


def _along(edges, percent, order, flip):
    if not 0 <= percent <= 100:
        raise ValueError("Enter a position from 0 to 100 percent of the path length")
    station = sum(edge.Length for edge in edges) * percent / 100
    for i, edge in enumerate(edges):
        if station <= edge.Length + TOL or i == len(edges) - 1:
            jet = _jet(edge, parameter(edge, station), order, flip)
            if order and i + 1 < len(edges) and abs(station - edge.Length) <= TOL:
                other = edges[i + 1]
                following = _jet(other, parameter(other, 0), order, flip)
                if any((a - b).Length > TOL for a, b in zip(jet, following)):
                    raise ValueError(
                        "Ambiguous direction at a path joint. Select one edge or another station"
                    )
            return jet
        station -= edge.Length
    raise ValueError("Choose a nonempty path")


def _end(v, frames, shapes, last, order):
    source, point, axis, reverse, pct, flip, influence = ENDS[last]
    data = v.raw
    if data.get(point):
        if data.get(source):
            raise ValueError("Select either a point or a curve for this end")
        if order > 1:
            raise ValueError("A point can set position or direction only. Use a curve for G2 or G3")
        jet = [Vector(*_frame(v, point, frames).o)]
        if order:
            jet.append(Vector(*_frame(v, axis, frames).z) * (-1 if v.flag(flip) else 1))
    else:
        shape = shapes.get(data.get(source))
        if shape is None:
            raise ValueError("Choose the end curve" if last else "Choose the start curve")
        token = data.get(source + "_key", "")
        if token or shape.Faces:
            try:
                edge = edge_by_token(shape, token).copy()
            except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                raise ValueError("Reselect a unique edge on the support") from exc
            if v.flag(reverse):
                edge.reverse()
            edges = [edge]
        else:
            path = wire(shape)
            if v.flag(reverse):
                path.reverse()
            edges = path.OrderedEdges
        jet = _along(edges, _number(v, pct, 0 if last else 100), order, v.flag(flip))
    scale = _number(v, influence, 1) if order else 1
    if not 0.01 <= scale <= 20:
        raise ValueError("Use a tangent scale between 0.01 and 20")
    return jet, scale


def _poles(jet, degree, velocity):
    # A degree-n Bézier endpoint derivative of order m is the m-th forward
    # difference of the control polygon times n!/(n-m)!.
    poles = []
    deltas = []
    factor = 1
    for i, derivative in enumerate(jet):
        if i:
            factor *= velocity / (degree - i + 1)
        deltas.append(derivative * factor)
        poles.append(sum((d * comb(i, j) for j, d in enumerate(deltas)), Vector()))
    return poles


def _conic(v, left, right):
    if len(left) != 2 or len(right) != 2:
        raise ValueError("Conic needs a tangent at both ends (G1)")
    p, t = left
    q, s = right
    rho = _number(v, "ratio", 0.5)
    if not 0.001 <= rho <= 0.999:
        raise ValueError("Conic rho must be from 0.001 to 0.999")
    normal = t.cross(s)
    square = normal.dot(normal)
    if square < 1e-12:
        raise ValueError("Conic tangent lines must meet at a finite point")
    a = (q - p).cross(s).dot(normal) / square
    b = t.cross(q - p).dot(normal) / square
    corner = p + t * a
    if (corner - (q - s * b)).Length > TOL or min(a, b) <= TOL:
        raise ValueError("Conic tangents must meet forward from the start and back from the end")
    curve = Part.BezierCurve()
    curve.setPoles([p, corner, q])
    curve.setWeight(2, rho / (1 - rho))
    return curve.toShape()


def _middle(method, v, frames, start, chord):
    if method == "Through point":
        mid = Vector(*_frame(v, "origin", frames).o)
    else:
        skew = _number(v, "parameter", 50)
        if not 0 < skew < 100:
            raise ValueError("Use a skew strictly between 0 and 100 percent")
        along = chord * (1 / chord.Length)
        axis = Vector(*_frame(v, "direction", frames).z)
        normal = axis - along * axis.dot(along)
        if normal.Length <= TOL:
            raise ValueError("Choose a depth direction that is not parallel to the chord")
        mid = start + chord * (skew / 100) + normal * (v.number("depth") / normal.Length)
    if min((mid - start).Length, (mid - start - chord).Length) <= TOL:
        raise ValueError("Choose a shaping point away from the endpoints")
    return mid


def _verify(edge, ends):
    for u, jet in zip(edge.ParameterRange, ends):
        results = _jet(edge, u, len(jet) - 1)
        if any((a - b).Length > 1e-6 * max(1, b.Length) for a, b in zip(results, jet)):
            raise ValueError(
                "Requested continuity was lost. Reduce tangent scale or move the support"
            )
    return edge


def build(v, frames, shapes):
    data = v.raw
    mode = data.get("shape_control", SHAPES[0])
    if mode not in SHAPES:
        raise ValueError("Choose a bridge shape control")
    start = data["continuity"]
    end = data.get("end_continuity", start)
    if start not in ORDERS or end not in ORDERS:
        raise ValueError("Choose G0, G1, G2 or G3 at each end")
    left, sl = _end(v, frames, shapes, 0, ORDERS.index(start))
    right, sr = _end(v, frames, shapes, 1, ORDERS.index(end))
    chord = right[0] - left[0]
    length = chord.Length
    if length <= TOL:
        raise ValueError("The bridge endpoints already coincide")
    if mode == "Conic":
        return _verify(_conic(v, left, right), (left, right))
    extra = mode in ("Through point", "Depth and skew")
    n = len(left) + len(right) - 1 + int(extra)
    poles = _poles(left, n, sl * length)
    tail = _poles(right, n, -sr * length)[::-1]
    if extra:
        target = _middle(mode, v, frames, left[0], chord)
        # Constrain the point at curve parameter 1/2 without changing any
        # endpoint derivative. The central pole is the only free coefficient.
        pos = len(poles)
        known = sum((p * comb(n, i) for i, p in enumerate(poles + [Vector()] + tail)), Vector())
        poles.append((target * (2**n) - known) * (1 / comb(n, pos)))
    poles += tail
    if not all(isfinite(p.Length) for p in poles):
        raise ValueError("Choose finite bridge dimensions")
    direction = chord * (1 / length)
    if all((p - left[0]).cross(direction).Length < 1e-10 for p in poles):
        if any((b - a).dot(direction) < -TOL for a, b in zip(poles, poles[1:])):
            raise ValueError(
                "The straight bridge would turn back. Check directions and tangent scales"
            )
        return _verify(Part.makeLine(left[0], right[0]), (left, right))
    curve = Part.BezierCurve()
    curve.setPoles(poles)
    return _verify(curve.toShape(), (left, right))
