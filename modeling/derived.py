"""Exact conics, support-dependent curves and oriented path edits."""

from math import tau

from FreeCAD import Vector
import Part

from .curves import endpoint, parameter, wire
from .picks import picked_edges, picked_faces, single_face
from .sections import TOL, placed


def _fraction(v):
    t = v.number("parameter", None)
    if not 0 <= t <= 1:
        raise ValueError("Use a parameter from 0 to 1")
    return t


def _conic(op, v, frame):
    if op == "conic":
        points = list(v.points("points", 3))
        if len(points) != 3:
            raise ValueError("Supply start point, tangent intersection and end point")
        a, b, c = points
        scale = max((a - b).Length, (b - c).Length, (a - c).Length)
        if (b - a).cross(c - a).Length <= TOL * scale:
            raise ValueError("Choose three distinct, noncollinear conic poles")
        weight = v.number("weight", None)
        if weight <= 0:
            raise ValueError("Use a positive middle weight")
        curve = Part.BezierCurve()
        curve.setPoles(points)
        curve.setWeight(2, weight)
        return placed(curve.toShape(), frame("frame"))
    center = Vector(*(v.number(k) for k in "xyz"))
    dimension = "length" if op == "parabola" else None
    start, end = (v.number(k, dimension) for k in ("start", "end"))
    if start >= end:
        raise ValueError("The end must be greater than the start")
    if op == "parabola":
        # The native parameter is the lateral distance from the axis.
        curve = Part.Parabola()
        curve.Focal = v.positive("focal")
        curve.Location = center
    else:
        # The hyperbolic parameter grows exponentially in both directions.
        if max(abs(start), abs(end)) > 30:
            raise ValueError("Keep the hyperbolic parameters between -30 and 30")
        curve = Part.Hyperbola(center, v.positive("major"), v.positive("minor"))
    result = curve.toShape(start, end)
    if op == "hyperbola" and v.flag("reverse"):
        result.rotate(center, Vector(0, 1, 0), 180)
    if result.Length <= TOL:
        raise ValueError("The conic is shorter than the model tolerance")
    return placed(result, frame("plane"))


def _extract(target, v):
    if not target.Faces:
        raise ValueError("Choose a sheet or solid to extract edges")
    edges = picked_edges(target, v.points("edges", 3))
    if v.raw["face"]:
        if edges:
            raise ValueError("Select either edge points or two supporting faces")
        faces = picked_faces(target, v.raw["face"])
        if len(faces) != 2:
            raise ValueError("Select two supporting faces")
        edges = [e for e in faces[0].Edges if any(e.isSame(f) for f in faces[1].Edges)]
        if len(edges) != 1:
            raise ValueError("The chosen supports must share exactly one edge")
    if not edges:
        edges = [
            e
            for e in target.Edges
            if e.Length > TOL and not any(e.isSeam(f) for f in target.ancestorsOfType(e, Part.Face))
        ]
    if not edges or any(e.Length <= TOL for e in edges):
        raise ValueError("Select nondegenerate edges")
    return edges[0].copy() if len(edges) == 1 else Part.makeCompound(edges).copy()


def _iso(face, v):
    u0, u1, v0, v1 = face.ParameterRange
    t = _fraction(v)
    if v.choice("isoparameter") == "U":
        edge = face.Surface.uIso(u0 + (u1 - u0) * t).toShape(v0, v1)
    else:
        edge = face.Surface.vIso(v0 + (v1 - v0) * t).toShape(u0, u1)
    # Clips both concave outer boundaries and internal holes.
    result = edge.common(face)
    if not result.Edges:
        raise ValueError("The isoparametric curve misses the trimmed face")
    return result.makeWires("Isoparameter")


def _sections(target, plane, v):
    if not target.Faces:
        raise ValueError("Select a sheet or solid to section")
    start, pitch = v.number("start"), v.number("pitch")
    count = v.count("count", 1, 1000)
    if count > 1 and abs(pitch) <= TOL:
        raise ValueError("Use a nonzero pitch for multiple sections")
    origin, normal = Vector(*plane.o), Vector(*plane.z)
    box = target.BoundBox
    sections = []
    for i in range(count):
        center = origin + normal * (start + i * pitch)
        size = box.DiagonalLength + (center - box.Center).Length + 1
        face = Part.Plane(center, normal).toShape(-size, size, -size, size)
        result = target.section(face)
        if not result.Edges:
            raise ValueError(f"Section {i + 1} does not cut a curve on the target")
        sections.append(result.makeWires("Section"))
    return sections[0] if count == 1 else Part.makeCompound(sections)


def _blend(first, second, radius):
    if any(
        len(w.Edges) != 1 or not isinstance(w.Edges[0].Curve, Part.Line) for w in (first, second)
    ):
        raise ValueError("A tangent arc needs two straight segments")
    a, t = endpoint(first.OrderedEdges[0])
    b, s = endpoint(second.OrderedEdges[0])
    n = t.cross(s)
    sine = n.Length
    if sine < 1e-9 or abs((b - a).dot(n)) > TOL * sine:
        raise ValueError("Choose nonparallel lines in a common plane")
    n /= sine
    # Distances from each directed start to the infinite-line intersection.
    cosine = t.dot(s)
    setback = radius * (sine / (1 + cosine) if cosine >= 0 else (1 - cosine) / sine)
    u = (b - a).cross(s).dot(n) / sine - setback
    v = (b - a).cross(t).dot(n) / sine + setback
    if not (-TOL <= u <= first.Length + TOL and -TOL <= v <= second.Length + TOL):
        raise ValueError("Tangency lies outside a segment. Check radius and line directions")
    p, q = a + t * u, b + s * v
    center = p + n.cross(t) * radius
    mid = center + ((p - center) + (q - center)).normalize() * radius
    return Part.Arc(p, mid, q).toShape()


def _arc(path, length):
    edge = path.OrderedEdges[0]
    if len(path.Edges) != 1 or not isinstance(edge.Curve, Part.Circle):
        raise ValueError("Choose one circular arc or circle")
    turn = length / edge.Curve.Radius
    if turn > tau + 1e-12:
        raise ValueError("Arc length exceeds the circumference")
    start = parameter(edge, 0)
    backward = edge.Orientation == "Reversed"
    end = start + min(turn, tau) * (-1 if backward else 1)
    result = edge.Curve.toShape(min(start, end), max(start, end))
    return result.reversed() if backward else result


def _offset(path, base, v):
    if not v.flag("along_path"):
        shift = Vector(*base.vector(tuple(v.number(k) for k in "xyz")))
        if shift.Length <= TOL:
            raise ValueError("Use a nonzero 3D offset")
        return path.translated(shift)
    axis, distance = Vector(*base.z), v.number("distance")
    if abs(distance) <= TOL:
        raise ValueError("Use a nonzero path offset")
    result = []
    for i, edge in enumerate(path.OrderedEdges, 1):
        first, last = edge.ParameterRange
        samples = []
        for j in range(33):
            station = first + (last - first) * j / 32
            tangent = edge.tangentAt(station)
            if axis.cross(tangent).Length < 1e-9:
                raise ValueError(f"Frame Z is parallel to the tangent on segment {i}")
            samples.append((station, tangent))
        # OCCT's positive offset follows tangent cross reference. Use the
        # opposite sign for a forward edge to keep the planar convention.
        reverse = edge.Orientation == "Reversed"
        curve = Part.OffsetCurve(edge.Curve, distance if reverse else -distance, axis)
        side = curve.toShape(first, last)
        if side.Length <= TOL or any(side.tangentAt(t).dot(d) <= 0 for t, d in samples):
            raise ValueError(f"Offset collapses or folds on segment {i}")
        if reverse:
            side.reverse()
        if result and (endpoint(result[-1], True)[0] - endpoint(side)[0]).Length > TOL:
            raise ValueError(f"Offset breaks at segment {i}. Choose a smooth path")
        result.append(side)
    offset = Part.Wire(result)
    if path.isClosed() and not offset.isClosed():
        raise ValueError("The offset opens a gap at the seam")
    return offset


def build_derived(op, v, frame, shape):
    if op in ("conic", "parabola", "hyperbola"):
        return _conic(op, v, frame)
    if op == "extract_edge":
        return _extract(shape("target"), v)
    if op == "iso_curve":
        return _iso(single_face(shape("target"), v.raw["face"]), v)
    if op == "section_curve":
        return _sections(shape("target"), frame("plane"), v)
    path = wire(shape("source"))
    if v.flag("reverse"):
        path.reverse()
    if op == "mirror_curve":
        plane = frame("plane")
        return path.mirror(Vector(*plane.o), Vector(*plane.z))
    if op == "scale_curve":
        factor = v.number("factor", None)
        if factor <= 0 or path.Length * factor <= TOL:
            raise ValueError("Use a positive scale factor that preserves the curve")
        return path.scaled(factor, Vector(*frame("frame").o))
    if op == "offset_3d":
        return _offset(path, frame("frame"), v)
    if op == "blend_curve":
        second = wire(shape("second"))
        if v.flag("reverse_second"):
            second.reverse()
        return _blend(path, second, v.positive("radius"))
    if op == "arc_length":
        return _arc(path, v.positive("length"))
    if op == "curve_point":
        distance = path.Length * _fraction(v)
        for edge in path.OrderedEdges:
            if distance <= edge.Length + TOL:
                return Part.Vertex(edge.valueAt(parameter(edge, distance)))
            distance -= edge.Length
        raise ValueError("Station lies outside the path")
    raise ValueError(f"Unknown derived curve {op}")
