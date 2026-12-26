"""Point, direction, tangency and exact limit definitions for analytic model curves."""

from math import atan2, cos, degrees, sin, sqrt, tau

from FreeCAD import Vector
import Part

from core.cad_values import axis, location
from core.geometry_datums import edge_by_token
from modeling.sections import Inputs, TOL, placed


LINE = (
    "Two points",
    "Along X",
    "Along Y",
    "Along Z",
    "Along axis",
    "At angle",
    "Normal to plane",
    "Tangent at endpoint",
    "Normal at endpoint",
    "Tangent to circle",
    "Common tangent",
    "Normal to curve",
)
POINT_LINES = ("Two points", "Tangent to circle", "Common tangent", "Normal to curve")
ROUND = (
    "Center",
    "Center and point",
    "Three points",
    "Chord and radius",
    "Tangent at endpoint",
    "Two tangents",
)
ELLIPSE = ("Center", "Axis points")
METHODS = {"curve_line": LINE, "curve_arc": ROUND, "curve_circle": ROUND, "ellipse": ELLIPSE}
OPERATIONS = tuple(METHODS)
LIMITS = ("Original", "Offset", "Until plane")
EXTRA = dict(
    start_ref="",
    end_ref="",
    origin="",
    position="",
    middle=[10, 10, 0],
    x2=20,
    y2=0,
    z2=0,
    length=30,
    angle=30,
    diameter=20,
    radius=10,
    rotation=0,
    start=0,
    end=90,
    size_by="Radius",
    contact="End",
    reverse=False,
    alternate=False,
    crossed=False,
    other_side=False,
    other_side2=False,
    major_arc=False,
    start_limit="Original",
    end_limit="Original",
    start_offset=0,
    limit_offset=0,
    trim=False,
    symmetric=False,
    source_key="",
    second_key="",
)


def _unit(v, label="Direction"):
    if v.Length <= TOL:
        raise ValueError(label + " is undefined. Choose distinct points")
    return v.normalize()


def _point(v, frame, base, key):
    if v.raw[key]:
        return Vector(*frame(key).o)
    if key == "origin":
        xyz = v.raw["middle"]
        if not isinstance(xyz, (tuple, list)) or len(xyz) != 3:
            raise ValueError("Enter three middle-point coordinates")
        values = tuple(v.q.read(n, "length") for n in xyz)
    else:
        suffix = "2" if key == "end_ref" else ""
        values = tuple(v.number(k + suffix) for k in "xyz")
    return Vector(*base.point(values))


def _edge(v, shape, key="source"):
    token = v.raw[key + "_key"]
    if not isinstance(token, str):
        raise ValueError("Choose a curve or one edge")
    try:
        return edge_by_token(shape(key), token)
    except (ValueError, TypeError, IndexError, KeyError, AttributeError) as exc:
        raise ValueError(f"Select an unambiguous {key} curve or edge. {exc}") from exc


def _endpoint(v, shape):
    from modeling.curves import endpoint

    edge = _edge(v, shape)
    if edge.isClosed():
        raise ValueError("Select an open curve with distinct ends")
    if v.raw["contact"] not in ("Start", "End"):
        raise ValueError("Select the start or the end of the curve")
    end = v.raw["contact"] == "End"
    p, t = endpoint(edge, end)
    return p, t if end else -t


def _coplanar(n, vector):
    if abs(n.dot(vector)) > TOL:
        raise ValueError("Use points and supports in a common plane parallel to the work plane")


def _common_tangent(v, shape):
    """Connect two circular tangency points, preserving the selected branch."""
    first, second = _edge(v, shape), _edge(v, shape, "second")
    c1, c2 = first.Curve, second.Curve
    if not all(isinstance(c, Part.Circle) for c in (c1, c2)):
        raise ValueError("Pick two circles or circular arcs")
    n = axis(c1)
    if n.cross(axis(c2)).Length > TOL:
        raise ValueError("The circular supports must be coplanar")
    p, q = location(c1), location(c2)
    _coplanar(n, q - p)
    r1 = c1.Radius
    r2 = -c2.Radius if v.flag("crossed") else c2.Radius
    if (q - p).Length <= abs(r1 - r2) + TOL:
        raise ValueError("The selected circles cannot form this common tangent")
    radial = (r1 - r2) / (q - p).Length
    d = (q - p).normalize()
    side = -1 if v.flag("alternate") else 1
    normal = d * radial + n.cross(d) * (side * sqrt(1 - radial**2))
    a, b = p + normal * r1, q + normal * r2
    _check_contact(first, a)
    _check_contact(second, b)
    return a, b


def _normal_end(point, edge):
    curve = edge.Curve
    if isinstance(curve, Part.Line):
        start = edge.valueAt(edge.FirstParameter)
        t = edge.tangentAt(edge.FirstParameter)
        foot = start + t * (point - start).dot(t)
    elif isinstance(curve, Part.Circle):
        center = location(curve)
        delta = point - center
        n = axis(curve)
        foot = center + _unit(delta - n * delta.dot(n), "Radial direction") * curve.Radius
    else:
        raise ValueError("Choose a straight line, circle or circular arc for the perpendicular")
    _check_contact(edge, foot)
    return foot


def _line(v, frame, shape, method, base):
    raw = v.raw

    def limit(start, origin, direction, default):
        choice = raw["start_limit" if start else "end_limit"]
        if choice not in LIMITS:
            raise ValueError("Use Original, Offset or Until plane for each line limit")
        if choice == "Original":
            return default
        value = default
        if choice == "Until plane":
            plane = frame("plane" if start else "end_plane")
            n = Vector(*plane.z)
            dot = n.dot(direction)
            if abs(dot) < 1e-9:
                raise ValueError("Line direction is parallel to the limit plane")
            value = n.dot(Vector(*plane.o) - origin) / dot
        return value + v.number("start_offset" if start else "limit_offset")

    if method in ("Tangent at endpoint", "Normal at endpoint"):
        a, direction = _endpoint(v, shape)
        if method == "Normal at endpoint":
            _coplanar(Vector(*base.z), direction)
            direction = Vector(*base.z).cross(direction)
    elif method == "Common tangent":
        a, b = _common_tangent(v, shape)
    else:
        a = _point(v, frame, base, "start_ref")
    if method in POINT_LINES:
        if method == "Two points":
            b = _point(v, frame, base, "end_ref")
        elif method == "Normal to curve":
            b = _normal_end(a, _edge(v, shape))
        elif method == "Tangent to circle":
            edge = _edge(v, shape)
            if not isinstance(edge.Curve, Part.Circle):
                raise ValueError("Pick a circular arc or circle for the tangent line")
            circle = edge.Curve
            c, n, r = location(circle), axis(circle), circle.Radius
            _coplanar(n, a - c)
            d = (a - c).Length
            if d <= r + TOL:
                raise ValueError("Place the start point outside the circle")
            radial = (a - c).normalize()
            side = -1 if v.flag("alternate") else 1
            b = c + radial * (r * r / d) + n.cross(radial) * (side * r * sqrt(1 - (r / d) ** 2))
            _check_contact(edge, b)
        if v.flag("reverse"):
            a, b = b, a
        distance = (b - a).Length
        if distance <= TOL:
            raise ValueError("Line endpoints must be distinct")
        direction = (b - a).normalize()
    else:
        if method in ("Along X", "Along Y", "Along Z"):
            direction = Vector(*getattr(base, method[-1].lower()))
        elif method == "Along axis":
            direction = Vector(*frame("axis").z)
        elif method == "Normal to plane":
            direction = Vector(*frame("direction").z)
        elif method == "At angle":
            angle = v.number("angle", "angle")
            x = Vector(*base.x)
            z = Vector(*base.z)
            if raw.get("axis"):
                ref = Vector(*frame("axis").z)
                x = _unit(ref - z * ref.dot(z), "Projected reference axis")
            direction = x * cos(angle) + z.cross(x) * sin(angle)
        if v.flag("reverse"):
            direction = -direction
        if raw["end_limit"] == "Until plane":
            distance = 0
        else:
            distance = v.positive("length")
        if v.flag("symmetric"):
            if any(raw[k] != "Original" for k in ("start_limit", "end_limit")):
                raise ValueError("Use original line limits with symmetric length")
            a = a - direction * (distance / 2)
    begin = limit(True, a, direction, 0)
    end = limit(False, a, direction, distance)
    if end - begin <= TOL:
        raise ValueError("The end limit must be beyond the start along the line")
    return Part.makeLine(a + direction * begin, a + direction * end)


def _radius(v):
    key = v.raw["size_by"]
    if key == "Diameter":
        return v.positive("diameter") / 2
    if key != "Radius":
        raise ValueError("Choose a radius or diameter")
    return v.positive("radius")


def _check_contact(edge, p):
    if edge.distToShape(Part.Vertex(p))[0] > TOL:
        raise ValueError(
            "Contact falls outside the selected curve. Try another side or extend the input"
        )


def _support(edge, n, r, other):
    # A candidate center lies on a parallel line or a concentric circle.
    curve = edge.Curve
    if isinstance(curve, Part.Line):
        a, b = [edge.valueAt(u) for u in edge.ParameterRange]
        t = _unit(b - a)
        _coplanar(n, t)
        if edge.Orientation == "Reversed":
            t = -t
        offset = n.cross(t) * (-r if other else r)
        return a + offset, t, lambda c: c - offset
    if isinstance(curve, Part.Circle):
        if axis(curve).cross(n).Length > TOL:
            raise ValueError("Choose circular supports parallel to the work plane")
        center = location(curve)
        radius = curve.Radius
        delta = radius - r if other else radius + r
        if abs(delta) <= TOL:
            raise ValueError("Equal radii make this internal contact ambiguous")
        return center, abs(delta), lambda c: center + (c - center) * (radius / delta)
    raise ValueError("Two tangents needs straight lines or circular arcs")


def _centers(a, b, n, alternate):
    p, t, _ = a
    q, u, _ = b
    _coplanar(n, p - q)
    sign = -1 if alternate else 1
    if isinstance(t, Vector) and isinstance(u, Vector):
        det = t.cross(u).dot(n)
        if abs(det) < 1e-9:
            raise ValueError("Parallel lines do not define one center")
        if alternate:
            raise ValueError("Two straight lines have one center on the selected sides")
        return p + t * ((q - p).cross(u).dot(n) / det)
    if isinstance(u, Vector):
        return _centers(b, a, n, alternate)
    if isinstance(t, Vector):
        foot = p + t * t.dot(q - p)
        height2 = u * u - (q - foot).Length ** 2
        along = t
    else:
        center_sep = (q - p).Length
        if center_sep <= TOL:
            raise ValueError("Concentric supports do not define one center")
        d = (center_sep**2 + t * t - u * u) / (2 * center_sep)
        radial = (q - p).normalize()
        foot = p + radial * d
        height2 = t * t - d * d
        along = n.cross(radial)
    if height2 < -(TOL**2):
        raise ValueError("No center satisfies this size and both sides")
    if alternate and height2 <= TOL**2:
        raise ValueError("The two solutions coincide at this size")
    return foot + along * (sign * sqrt(max(0, height2)))


def _pair(v, shape, n):
    edges = (_edge(v, shape), _edge(v, shape, "second"))
    r = _radius(v)
    a, b = [_support(e, n, r, v.flag(key)) for e, key in zip(edges, ("other_side", "other_side2"))]
    c = _centers(a, b, n, v.flag("alternate"))
    contacts = a[2](c), b[2](c)
    for edge, foot in zip(edges, contacts):
        _check_contact(edge, foot)
    return c, *contacts


def _through(a, b, c, n, major=False, follow=False):
    # Interpolate using the directed midpoint of the selected sweep.
    x = _unit(a - c, "Radius")
    y = n.cross(x)
    if (b - a).Length <= TOL:
        raise ValueError("The two contacts must be distinct")
    angle = atan2((b - c).dot(y), (b - c).dot(x))
    if follow:
        angle = angle % tau
    elif major:
        angle += tau if angle < 0 else -tau
    mid = c + (x * cos(angle / 2) + y * sin(angle / 2)) * (a - c).Length
    return Part.Arc(a, mid, b).toShape()


def _contacts(v, frame, shape, method, base):
    n = Vector(*base.z)
    if method == "Two tangents":
        c, a, b = _pair(v, shape, n)
    elif method == "Tangent at endpoint":
        a, t = _endpoint(v, shape)
        b = _point(v, frame, base, "end_ref")
        _coplanar(n, t)
        _coplanar(n, b - a)
        normal = n.cross(t)
        chord = b - a
        h = normal.dot(chord)
        if abs(h) <= TOL:
            raise ValueError("The endpoint lies on the tangent line. Choose an off-line point")
        c = a + normal * (chord.Length**2 / (2 * h))
        return _through(a, b, c, n if h > 0 else -n, follow=True)
    else:
        a, b = (_point(v, frame, base, key) for key in ("start_ref", "end_ref"))
        if method == "Three points":
            m = _point(v, frame, base, "origin")
            if (
                min((m - a).Length, (m - b).Length, (a - b).Length) <= TOL
                or (m - a).cross(b - a).Length <= TOL * (b - a).Length
            ):
                raise ValueError("Choose three distinct noncollinear points")
            return Part.Arc(a, m, b).toShape()
        _coplanar(n, b - a)
        r = _radius(v)
        half = (b - a).Length / 2
        if half > r + TOL or half <= TOL:
            raise ValueError("The chord needs distinct ends no farther apart than the diameter")
        delta = sqrt(max(0, r * r - half * half))
        c = (a + b) * 0.5 + n.cross((b - a).normalize()) * (
            -delta if v.flag("other_side") else delta
        )
        if delta == 0 and v.flag("other_side"):
            n = -n
    return _through(a, b, c, n, v.flag("major_arc"))


def _centered(op, v, frame, method, base):
    c = _point(v, frame, base, "position")
    local = Vector(*base.local_point(tuple(c)))
    if method in ("Axis points", "Center and point"):
        radial = _point(v, frame, base, "end_ref") - c
        _coplanar(Vector(*base.z), radial)
        if radial.Length <= TOL:
            raise ValueError("Choose a point different from the center")
        angle = atan2(radial.dot(Vector(*base.y)), radial.dot(Vector(*base.x)))
    else:
        angle = v.number("rotation", "angle") if op == "ellipse" else 0
    if op == "ellipse":
        if method == "Axis points":
            major = radial.Length
            minor_vector = _point(v, frame, base, "origin") - c
            _coplanar(Vector(*base.z), minor_vector)
            minor = abs(Vector(*base.z).cross(radial.normalize()).dot(minor_vector))
        else:
            major, minor = v.positive("major"), v.positive("minor")
        if minor <= TOL or minor > major + TOL:
            raise ValueError("Minor radius must be positive and cannot exceed the major radius")
        curve = Part.Ellipse(local, major, min(major, minor))
    else:
        r = radial.Length if method == "Center and point" else _radius(v)
        curve = Part.Circle(local, Vector(0, 0, 1), r)
    if op == "curve_arc" or v.flag("trim"):
        u, w = v.number("start", "angle"), v.number("end", "angle")
        if not 1e-9 < abs(w - u) < tau - 1e-9:
            raise ValueError("Arc sweep must be between zero and one turn")
        if op == "ellipse":
            e = curve.toShape(min(u, w), max(u, w))
            if w < u:
                e.reverse()
        else:
            e = Part.Arc(curve.value(u), curve.value((u + w) / 2), curve.value(w)).toShape()
    else:
        e = curve.toShape()
    if angle:
        e.rotate(local, Vector(0, 0, 1), degrees(angle))
    return placed(e, base)


def build(op, values, frame, shape):
    raw = values.raw
    method = raw.get("method", METHODS[op][0])
    if method not in METHODS[op]:
        raise ValueError(f"Choose a supported {op} method")
    v = Inputs(EXTRA | raw, values.q)
    if op == "curve_line":
        return _line(v, frame, shape, method, frame("frame"))
    base = frame("plane")
    if op == "ellipse" or method in ("Center", "Center and point"):
        e = _centered(op, v, frame, method, base)
    else:
        e = _contacts(v, frame, shape, method, base)
        if op == "curve_circle":
            e = e.Curve.toShape(e.FirstParameter, e.FirstParameter + tau)
    if v.flag("reverse"):
        e.reverse()
    return e
