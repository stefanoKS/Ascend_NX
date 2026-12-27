"""Document-owned ordered points on curves, splines, faces and isolated intersections."""

from bisect import bisect_right
from itertools import product, accumulate
from math import ceil, acos, log, expm1
from FreeCAD import Vector
import Part

from core.geometry_datums import edge_by_token, face_by_token
from modeling.curves import wire, parameter, _trim
from modeling.sections import Inputs, TOL

CURVE = (
    "Equal arc length",
    "Equal parameters",
    "Geometric spacing",
    "Incremental length",
    "Chord tolerance",
    "Percentages",
    "Projection points",
    "Arc lengths",
)
SPLINE = ("Defining points", "Knots", "Poles")
FACE = ("UV grid", "UV percentages", "Surface poles")
INTERSECT = ("Intersections", "Plane crossings")
MODES = CURVE + SPLINE + FACE + INTERSECT
MAX = 10000


def _within(n):
    if n > MAX:
        raise ValueError(
            "Reduce the selection or increase the spacing. The limit is 10,000 points."
        )


def _percent(q, value):
    x = q.read(value, None)
    if not 0 <= x <= 100:
        raise ValueError("Enter percentages from 0 to 100")
    return x / 100


def _rows(v, name, n):
    data = v.raw.get(name)
    if not isinstance(data, (tuple, list)) or not data:
        raise ValueError("Enter values, one station per line")
    _within(len(data))
    for r in data:
        if n == 1 and not isinstance(r, (tuple, list)):
            r = [r]
        if not isinstance(r, (tuple, list)) or len(r) != n:
            raise ValueError(f"Each line requires {n} values")
        yield r


def _fractions(start, end, n, periodic=False, ratio=1.0):
    if end <= start:
        raise ValueError("Use increasing limits")
    if n == 1:
        return [(start + end) / 2]
    if ratio <= 0:
        raise ValueError("Choose a positive ratio")
    steps = n if periodic else n - 1
    rate = log(ratio)
    if abs(rate * steps) > 600:
        raise ValueError("The spacing ratio would collapse adjacent points")

    def f(i):
        return i / steps if abs(rate * steps) < 1e-12 else expm1(rate * i) / expm1(rate * steps)

    return [start + (end - start) * f(i) for i in range(n)]


def _chord_distance(pt, a, b):
    vec = b - a
    if vec.Length <= TOL:
        return (pt - a).Length
    t = max(0, min(1, vec.dot(pt - a) / vec.dot(vec)))
    return (pt - (a + vec * t)).Length


def _chords(edge, tol):
    """Use exact sagitta on circles. On other curves bound deviation by poles of each trimmed NURBS arc."""
    lo, hi = edge.ParameterRange
    curve = edge.Curve
    if isinstance(curve, Part.Line):
        pts = [edge.valueAt(lo), edge.valueAt(hi)]
    elif isinstance(curve, Part.Circle):
        step = 2 * acos(max(0, min(1, 1 - tol / curve.Radius)))
        if not step:
            raise ValueError("Increase the chord tolerance")
        n = max(3 if edge.isClosed() else 1, ceil((hi - lo) / step))
        _within(n)
        pts = [edge.valueAt(lo + (hi - lo) * i / n) for i in range(n + 1)]
    else:
        pts = [edge.valueAt(lo)]

        def refine(u, v, depth):
            _within(len(pts))
            if depth > 32:
                raise ValueError("Chord refinement did not converge. Increase the tolerance")
            a, b = edge.valueAt(u), edge.valueAt(v)
            segment = curve.toShape(u, v).toNurbs().Edges[0]
            spline = segment.Curve
            spline.segment(*segment.ParameterRange)
            poles = spline.getPoles()
            if not poles:
                raise ValueError("Choose a curve with a bounded representation")
            if max(_chord_distance(p, a, b) for p in poles) <= tol:
                pts.append(b)
            else:
                m = (u + v) / 2
                refine(u, m, depth + 1)
                refine(m, v, depth + 1)

        refine(lo, hi, 0)
    if edge.Orientation == "Reversed":
        pts.reverse()
    return pts


def _distribute(path, mode, v, frames):
    raw = v.raw
    if v.flag("reverse"):
        path = path.reversed()
    edges = path.OrderedEdges
    ends = list(accumulate(e.Length for e in edges))
    length = ends[-1]

    def at(s):
        if s < -TOL or s > length + TOL:
            raise ValueError("A station lies outside the curve length")
        i = min(len(edges) - 1, bisect_right(ends, s))
        edge = edges[i]
        return edge.valueAt(parameter(edge, s - (ends[i - 1] if i else 0)))

    if mode == CURVE[5]:
        return [at(length * _percent(v.q, x)) for (x,) in _rows(v, "percentages", 1)]
    if mode == CURVE[7]:
        return [at(v.q.read(x, "length")) for (x,) in _rows(v, "stations", 1)]
    if mode == CURVE[6]:
        coords = [Vector(*frames[k].o) for k in raw.get("point_refs", [])]
        coords.extend(v.points("points", 3))
        if not coords:
            raise ValueError("Choose points or enter XYZ projection points")
        projected = []
        for point in coords:
            _, pairs, _ = Part.Vertex(point).distToShape(path)
            if not pairs or any((pair[1] - pairs[0][1]).Length > TOL for pair in pairs[1:]):
                raise ValueError("The nearest projection is ambiguous")
            projected.append(pairs[0][1])
        return projected

    a = _percent(v.q, raw.get("begin_pct", 0))
    b = _percent(v.q, raw.get("finish_pct", 100))
    if length * (b - a) <= TOL:
        raise ValueError("Choose increasing limits along the curve")
    closed = a == 0 and b == 1 and path.isClosed()
    if mode == CURVE[3]:
        step = v.positive("spacing")
        span = length * (b - a)
        n = int((span + TOL) / step)
        _within(n)
        stop = n if closed and abs(n * step - span) <= TOL else n + 1
        out = [at(a * length + i * step) for i in range(stop)]
        if v.flag("include_end") and not closed and span - n * step > TOL:
            out.append(at(b * length))
        return out
    if mode == CURVE[4]:
        tol = v.positive("tolerance")
        if tol <= TOL:
            raise ValueError("Choose a chord tolerance greater than the modeling tolerance")
        if a != 0 or b != 1:
            edges = _trim(path, a * length, b * length).OrderedEdges
        pts = []
        for edge in edges:
            pts.extend(_chords(edge, tol)[1 if pts else 0 :])
            _within(len(pts) - int(closed))
        return pts[:-1] if closed else pts
    n = v.count("count")
    ratio = v.number("ratio", None) if mode == CURVE[2] else 1.0
    stations = _fractions(a, b, n, closed, ratio)
    if mode == CURVE[1]:
        pts = []
        for fraction in stations:
            u = fraction * len(edges)
            i = min(int(u), len(edges) - 1)
            edge = edges[i]
            f = u - i
            if edge.Orientation == "Reversed":
                f = 1 - f
            pts.append(
                edge.valueAt(edge.FirstParameter + (edge.LastParameter - edge.FirstParameter) * f)
            )
        return pts
    if min((b - a) * length for a, b in zip(stations, stations[1:])) <= TOL:
        raise ValueError("The requested stations are closer than the modeling tolerance")
    return [at(x * length) for x in stations]


def _spline(path, mode, uid, v, frames, entries, shapes):
    if len(path.Edges) != 1:
        raise ValueError("Select a single spline")
    edge = path.Edges[0]
    curve = edge.Curve
    if not isinstance(curve, (Part.BSplineCurve, Part.BezierCurve)):
        raise ValueError("Choose a spline or Bézier curve")
    if mode == SPLINE[0]:
        rec = entries.get(uid, {})
        if rec.get("op") != "studio_spline":
            raise ValueError(
                "Defining points need a native Studio Spline. Use knots or poles for other splines"
            )
        from modeling.fields import CURVES
        from .studio_spline import positions

        data = CURVES["studio_spline"] | rec["args"]
        pts = positions(data, v.q, frames, edge, shapes=shapes)
        if len(pts) > 2 and (pts[0] - pts[-1]).Length <= TOL:
            pts.pop()
    elif mode == SPLINE[1]:
        a, b = edge.ParameterRange
        knots = (
            [u for u in curve.getKnots() if a + 1e-12 < u < b - 1e-12]
            if isinstance(curve, Part.BSplineCurve)
            else []
        )
        pts = [edge.valueAt(u) for u in ([a] + knots + ([] if edge.isClosed() else [b]))]
    else:
        pts = curve.getPoles()
    if v.flag("reverse"):
        pts.reverse()
    return pts


def _uv(face, mode, v, frames):
    u0, u1, v0, v1 = face.ParameterRange
    if mode == FACE[2]:
        if not isinstance(face.Surface, (Part.BSplineSurface, Part.BezierSurface)):
            raise ValueError("Choose a B-spline or Bézier surface")
        return [p for line in face.Surface.getPoles() for p in line]
    if mode == FACE[1]:
        uv = [
            (u0 + _percent(v.q, u) * (u1 - u0), v0 + _percent(v.q, w) * (v1 - v0))
            for u, w in _rows(v, "uv_percentages", 2)
        ]
    else:
        if v.raw.get("diagonal"):
            coords = []
            for key in ("position", "end_ref"):
                if v.raw.get(key) not in frames:
                    raise ValueError("Choose two corner points on the face")
                point = Vector(*frames[v.raw[key]].o)
                if face.distToShape(Part.Vertex(point))[0] > 1e-6:
                    raise ValueError("The corner point is outside the selected face")
                coords.append(face.Surface.parameter(point))
            (u0, u1), (v0, v1) = [sorted(pair) for pair in zip(*coords)]
        else:
            a, b, c, d = [
                _percent(v.q, v.raw.get(k, num))
                for k, num in zip(("u_min", "u_max", "v_min", "v_max"), (0, 100, 0, 100))
            ]
            u0, u1 = u0 + a * (u1 - u0), u0 + b * (u1 - u0)
            v0, v1 = v0 + c * (v1 - v0), v0 + d * (v1 - v0)
        nu, nv = v.count("count_u", 1), v.count("count_v", 1)
        _within(nu * nv)

        def periodic(axis):
            a = face.valueAt(u0, v0)
            b = face.valueAt(u1, v0) if axis == "u" else face.valueAt(u0, v1)
            c = face.valueAt(u0, v1) if axis == "u" else face.valueAt(u1, v0)
            d = face.valueAt(u1, v1)
            return (a - b).Length <= TOL and (c - d).Length <= TOL

        uv = product(_fractions(u0, u1, nu, periodic("u")), _fractions(v0, v1, nv, periodic("v")))
    out = []
    for u, w in uv:
        pt = face.valueAt(u, w)
        if face.distToShape(Part.Vertex(pt))[0] > 1e-6:
            if mode == FACE[1] or not v.flag("skip_outside"):
                raise ValueError("A UV station lies outside the trimmed face")
            continue
        out.append(pt)
    return out


def _crossings(a, b):
    if a.isSame(b):
        raise ValueError("Pick two distinct inputs")
    section = a.section(b)
    if section.Edges or (not a.Faces and not b.Faces and a.common(b).Edges):
        raise ValueError("The intersection is continuous. Select isolated crossings")
    if not section.Vertexes:
        raise ValueError("No isolated crossings on the selected geometry")
    return [item.Point for item in section.Vertexes]


def _resolve(args, q, frames, shapes, entries):
    v = Inputs(args, q)
    mode = args.get("distribution", CURVE[0])

    def shape(uid):
        if uid not in shapes:
            raise ValueError("Choose an earlier curve or face")
        return shapes[uid]

    if mode in CURVE + SPLINE:
        ids = [args.get("guide"), *args.get("guides", [])]
        if len(ids) != len(set(ids)):
            raise ValueError("A guide occurs more than once")
        for i, uid in enumerate(ids):
            s = shape(uid)
            if i == 0 and args.get("guide_key"):
                s = edge_by_token(s, args["guide_key"])
            path = wire(s)
            if mode in SPLINE:
                yield from _spline(path, mode, uid, v, frames, entries, shapes)
            else:
                yield from _distribute(path, mode, v, frames)
    elif mode in FACE:
        source = shape(args.get("source"))
        for key in args.get("faces") or [args.get("face", "")]:
            yield from _uv(face_by_token(source, key), mode, v, frames)
    elif mode in INTERSECT:
        a = shape(args.get("source"))
        if mode == INTERSECT[0]:
            b = shape(args.get("second"))
        else:
            plane = frames.get(args.get("plane"))
            if not plane:
                raise ValueError("Choose a cutting plane")
            b = Part.Plane(Vector(*plane.o), Vector(*plane.z)).toShape()
        yield from _crossings(a, b)
    else:
        raise ValueError("Choose a supported point distribution")


def build(args, q, frames, shapes, entries=None):
    """Preserve order across preview, edits and native regeneration."""
    try:
        if "fixed_points" in args:
            data = args["fixed_points"]
            if not isinstance(data, list) or any(
                not isinstance(p, list) or len(p) != 3 for p in data
            ):
                raise ValueError("Invalid fixed point coordinates")
            _within(len(data))
            points = (Vector(*[q.read(n, None) for n in p]) for p in data)
        else:
            points = _resolve(args, q, frames, shapes, entries or {})
        out = []
        seen = set()
        for i, pt in enumerate(points):
            _within(i + 1)
            key = tuple(round(n, 8) for n in pt)
            if key in seen:
                continue
            if out and (pt - out[-1]).Length <= TOL:
                raise ValueError("Consecutive stations coincide within tolerance")
            seen.add(key)
            out.append(pt)
        if not out:
            raise ValueError("No usable points in this selection")
        return Part.makeCompound([Part.Vertex(pt) for pt in out])
    except (TypeError, KeyError, IndexError, RuntimeError, ArithmeticError, Part.OCCError) as err:
        raise ValueError("Check the point supports and limits. " + str(err)) from err
