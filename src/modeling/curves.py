"""Oriented analytic and spline curves in the part's coordinate system."""

from math import degrees, pi, tan

from FreeCAD import Vector
import Part

from .picks import single_face
from .sections import TOL, placed


def wire(shape, label="Curve"):
    """Use one ordered path. Preserve the selected start and direction."""
    if shape.Faces or not shape.Edges:
        raise ValueError(f"{label} needs a curve or sketch")
    if shape.ShapeType == "Wire":
        return shape.copy()
    if shape.ShapeType == "Edge":
        return Part.Wire([shape.copy()])
    if len(shape.Wires) == 1 and len(shape.Wires[0].Edges) == len(shape.Edges):
        return shape.Wires[0].copy()
    result = shape.copy().makeWires("Path")
    if len(result.Wires) != 1 or len(result.Edges) != len(shape.Edges):
        raise ValueError(f"{label} needs one connected, unbranched chain")
    return result.Wires[0]


def chain(shapes):
    edges = []
    owners = []
    for i, shape in enumerate(shapes, 1):
        segment = wire(shape, f"Segment {i}").OrderedEdges
        if edges:
            gap = (edges[-1].lastVertex(True).Point - segment[0].firstVertex(True).Point).Length
            if gap > TOL:
                raise ValueError(f"Segment {i} has a {gap:.6g} mm gap. Check order and direction")
        edges.extend(segment)
        owners.extend([i] * len(segment))
    result = Part.Wire(edges)
    try:
        result.check(True)
    except ValueError as exc:
        # Only inspect edge pairs on failure. A joint between consecutive
        # edges and the closing joint of a loop are legitimate intersections.
        for i, edge in enumerate(edges):
            for j, other in enumerate(edges[:i]):
                contact = edge.section(other)
                allowed = int(i == j + 1)
                if i == len(edges) - 1 and j == 0 and result.isClosed():
                    allowed += 1
                if contact.Edges or len(contact.Vertexes) > allowed:
                    raise ValueError(
                        f"Segment {owners[i]} overlaps or crosses segment {owners[j]}"
                    ) from exc
        raise ValueError("The composite path overlaps or crosses itself") from exc
    return result


def parameter(edge, distance):
    """Arc-length station measured from the oriented edge start."""
    if edge.Orientation == "Reversed":
        distance = edge.Length - distance
    if distance <= TOL:
        return edge.FirstParameter
    if edge.Length - distance <= TOL:
        return edge.LastParameter
    return edge.getParameterByLength(distance)


def endpoint(edge, last=False):
    u = parameter(edge, edge.Length if last else 0)
    sign = -1 if edge.Orientation == "Reversed" else 1
    return edge.valueAt(u), edge.tangentAt(u) * sign


def _piece(edge, first, last):
    if first <= TOL and last >= edge.Length - TOL:
        return edge.copy()
    a, b = parameter(edge, first), parameter(edge, last)
    result = edge.Curve.toShape(min(a, b), max(a, b))
    if a > b:
        result.reverse()
    return result


def _divide(path, count):
    """Split the path into equal arc lengths, retaining its original joins."""
    edges = path.OrderedEdges
    total = sum(e.Length for e in edges)
    if total / count <= TOL:
        raise ValueError("Requested stations are closer than the curve tolerance")
    result = []
    station, start = 0, 0.0
    for edge in edges:
        previous = 0.0
        while station < count:
            local = total * station / count - start
            if local > edge.Length + TOL:
                break
            if local > previous + TOL:
                result.append(_piece(edge, previous, local))
            previous = max(local, 0.0)
            station += 1
        if edge.Length > previous + TOL:
            result.append(_piece(edge, previous, edge.Length))
        start += edge.Length
    return Part.Wire(result)


def _trim(path, first, last):
    if first < 0 or last - first <= TOL or last > path.Length + TOL:
        raise ValueError("Use increasing distances within the curve length")
    edges = []
    for edge in path.OrderedEdges:
        lo, hi = max(0, first), min(edge.Length, last)
        if hi - lo > TOL:
            edges.append(_piece(edge, lo, hi))
        first -= edge.Length
        last -= edge.Length
    return Part.Wire(edges)


def _spline(op, v, frame, points=None):
    base = frame("frame")
    if points is None:
        points = [Vector(*base.point(tuple(p))) for p in v.points("points", 3)]
    closed = v.flag("closed")
    if closed and len(points) > 1 and (points[0] - points[-1]).Length <= TOL:
        points.pop()
    if len(points) < (3 if closed else 2) or any(
        (a - b).Length <= TOL for a, b in zip(points, points[1:])
    ):
        raise ValueError("Select distinct, ordered spline points")
    curve = Part.BSplineCurve()
    if op == "fit_curve":
        tolerance = v.positive("tolerance")
        curve.approximate(
            Points=points, DegMin=1, DegMax=min(8, len(points) - 1), Tolerance=tolerance
        )
        result = curve.toShape()
        error = max(result.distToShape(Part.Vertex(p))[0] for p in points)
        if error > tolerance:
            raise ValueError(f"Fit error {error:.6g} mm exceeds the selected tolerance")
        return result
    settings = dict(Points=points, PeriodicFlag=closed, Tolerance=TOL)
    if v.raw.get("axis") or v.raw.get("axis2"):
        if closed:
            raise ValueError("Use an open spline for endpoint directions")
        tangents = [Vector() for _ in points]
        flags = [False] * len(points)
        for i, key in ((0, "axis"), (-1, "axis2")):
            if v.raw.get(key):
                tangents[i], flags[i] = Vector(*frame(key).z), True
        settings.update(Tangents=tangents, TangentFlags=flags)
    curve.interpolate(**settings)
    return curve.toShape()


def _helix(v, axis):
    pitch, turns = v.positive("pitch"), v.number("turns", None)
    radius, taper = v.positive("radius"), v.number("taper", "angle")
    left = v.flag("left")
    if not 0 < turns <= 10000 or abs(taper) >= pi / 2:
        raise ValueError("Use positive turns up to 10000 and a taper smaller than 90 degrees")
    height = turns * pitch
    end = radius + height * tan(taper)
    if end <= TOL or height <= TOL:
        raise ValueError("The helix must stay clear of its axis and have positive height")
    # Height style True keeps the entered pitch axial on a conical support.
    if taper < 0:
        result = Part.makeHelix(pitch, height, end, -degrees(taper), not left, True)
        result.rotate(Vector(), Vector(0, 0, 1), turns * (-360 if left else 360))
        result = result.mirror(Vector(0, 0, height / 2), Vector(0, 0, 1)).reversed()
    else:
        result = Part.makeHelix(pitch, height, radius, degrees(taper), left, True)
    return placed(result, axis)


def _curvature(edge, last):
    u = parameter(edge, edge.Length if last else 0)
    k = edge.curvatureAt(u)
    if abs(k) < 1e-14:
        return Vector()
    return (edge.centerOfCurvatureAt(u) - edge.valueAt(u)) * (k * k)


def _bridge(first, second, continuity):
    a, b = first.OrderedEdges[-1], second.OrderedEdges[0]
    start, t0 = endpoint(a, True)
    end, t1 = endpoint(b)
    length = (end - start).Length
    if length <= TOL:
        raise ValueError("The bridge endpoints already coincide")
    if continuity == "G0":
        return Part.makeLine(start, end)
    direction = (end - start) / length
    if (direction - t0).Length < 1e-12 and (direction - t1).Length < 1e-12:
        # The line is the exact interpolant. A redundant collinear Bezier can
        # cause OCCT's self-intersection check to abort on the resulting sweep.
        if continuity == "G1" or _curvature(a, True).Length == _curvature(b, False).Length == 0:
            return Part.makeLine(start, end)
    if continuity == "G1":
        poles = [start, start + t0 * (length / 3), end - t1 * (length / 3), end]
    else:
        # For a quintic Bezier, the second derivative is 20 times the
        # endpoint second difference. Match the curvature vector at each end.
        p, q = start + t0 * (length / 5), end - t1 * (length / 5)
        r = p * 2 - start + _curvature(a, True) * (length**2 / 20)
        s = q * 2 - end + _curvature(b, False) * (length**2 / 20)
        poles = [start, p, r, s, q, end]
    bridge = Part.BezierCurve()
    bridge.setPoles(poles)
    return bridge.toShape()


def _transfer(op, v, frame, shape):
    source = shape("source")
    projecting = op == "project_curve"
    target_key = "tool" if projecting else "second"
    direction = Vector(*frame("direction").z) if v.raw.get("direction") else None
    if v.raw.get(target_key):
        target = shape(target_key)
        if not target.Faces:
            raise ValueError("Select a surface or body as the support")
        if projecting and v.raw.get("face"):
            target = single_face(target, v.raw["face"])
    else:
        plane = frame("plane")
        normal, center = Vector(*plane.z), Vector(*plane.o)
        direction = direction or normal
        slope = abs(direction.dot(normal))
        if slope <= 1e-9:
            raise ValueError("Projection direction is parallel to the plane")
        # OCCT projection requires a finite face spanning all candidate rays.
        box = source.BoundBox
        extent = (box.DiagonalLength + (center - box.Center).Length + 1) * (1 + 1 / slope)
        target = Part.Plane(center, normal).toShape(-extent, extent, -extent, extent)
    if projecting:
        source = wire(source)
        result = (
            target.makeParallelProjection(source, direction)
            if direction
            else target.project([source])
        )
    else:
        result = target.section(source)
    if result.isNull() or not result.Edges:
        raise ValueError("No curve found on the selected support")
    return result.makeWires("Projection" if projecting else "Intersection")


def _simplify(path, tolerance):
    edges = path.OrderedEdges
    if len(edges) == 1 and isinstance(edges[0].Curve, Part.BSplineCurve):
        edge = edges[0]
        curve = edge.Curve.copy()
        curve.segment(*edge.ParameterRange)
        budget = tolerance / max(1, curve.NbKnots - 2)
        for index in range(curve.NbKnots - 1, 1, -1):
            curve.removeKnot(index, 0, budget)
        result = curve.toShape()
        return result.reversed() if edge.Orientation == "Reversed" else result
    if not all(isinstance(e.Curve, Part.Line) for e in edges):
        raise ValueError("Choose a polyline or a single B-spline")
    points = [e.firstVertex(True).Point for e in edges] + [edges[-1].lastVertex(True).Point]
    # For a polyline, the maximum distance to a replacement segment occurs at a vertex.
    pending = [(0, len(points) - 1)]
    keep = {0, len(points) - 1}
    while pending:
        lo, hi = pending.pop()
        if hi - lo < 2:
            continue
        delta = points[hi] - points[lo]
        length2 = delta.dot(delta)

        def error(i):
            d = points[i] - points[lo]
            t = min(1, max(0, d.dot(delta) / length2)) if length2 else 0
            return (d - delta * t).Length

        mid = max(range(lo + 1, hi), key=error)
        if error(mid) > tolerance or length2 <= TOL * TOL:
            keep.add(mid)
            pending.extend(((lo, mid), (mid, hi)))
    if path.isClosed() and len(keep) < 4:
        raise ValueError("Tolerance collapses the closed profile")
    return Part.makePolygon([points[i] for i in sorted(keep)])


def build_curve(op, v, frame, shape, many):
    if op in ("curve_line", "curve_circle", "curve_arc", "ellipse"):
        from .curve.curve_inputs import build

        return build(op, v, frame, shape)
    if op in ("studio_spline", "fit_curve"):
        return _spline(op, v, frame)
    if op == "helix":
        return _helix(v, frame("axis"))
    if op in ("project_curve", "intersection_curve"):
        return _transfer(op, v, frame, shape)
    if op == "composite":
        return chain(many("sections"))
    if op == "divide_curve":
        return _divide(wire(shape("source")), v.count("count"))
    source = wire(shape("source"))
    if op == "reverse_curve":
        return source.reversed()
    if op == "trim_curve":
        if v.raw["tool"]:
            from .curve.curve_limits import trim_branch

            return trim_branch(source, shape("tool"), v)
        return _trim(source, v.number("start"), v.number("end"))
    if op == "extend_curve":
        from .curve.curve_limits import extend

        return extend(source, v)
    if op == "simplify_curve":
        return _simplify(source, v.positive("tolerance"))
    if op == "bridge":
        second = wire(shape("second"))
        if v.flag("reverse"):
            source.reverse()
        if v.flag("reverse_second"):
            second.reverse()
        return _bridge(source, second, v.choice("continuity"))
    if op == "offset_curve":
        distance = v.number("distance")
        if abs(distance) <= TOL:
            raise ValueError("Use a nonzero curve offset")
        if len(source.Edges) == 1 and isinstance(source.Edges[0].Curve, Part.Line):
            _, t = endpoint(source.OrderedEdges[0])
            n = Vector(*frame("plane").z)
            if abs(t.dot(n)) > 1e-8:
                raise ValueError("Select a plane parallel to the line")
            return source.translated(n.cross(t) * distance)
        result = source.makeOffset2D(distance, join=2, openResult=not source.isClosed())
        if result.isNull() or not result.Edges:
            raise ValueError("Offset collapses the profile")
        return result
    raise ValueError(f"Unknown curve construction {op}")
