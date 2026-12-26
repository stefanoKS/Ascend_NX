"""Split a work-part path at evaluated stations, preserving analytic edge types."""

from math import ceil
import Part
from FreeCAD import Vector
from core.cad_values import axis, location, point
from core.geometry_datums import edge_by_token
from modeling.curves import wire, endpoint, _piece
from .curve_limits import _station
from modeling.sections import TOL

METHODS = (
    "Equal arc length",
    "Equal parameters",
    "Length step",
    "Arc length",
    "Percentages",
    "Points",
    "Plane",
    "Object",
    "Knot points",
    "Corners",
)
MAX = 10000


def source_path(data, shapes):
    s = shapes.get(data.get("source"))
    if s is None:
        raise ValueError("Choose an existing curve or edge")
    if data.get("source_key"):
        try:
            s = edge_by_token(s, data["source_key"])
        except (ValueError, KeyError, IndexError, AttributeError, TypeError) as exc:
            raise ValueError("Reselect an unambiguous source edge") from exc
    path = wire(s)
    path.check(True)
    return path


def station_at(path, xyz, project=False):
    vertex = Part.Vertex(Vector(*xyz))
    nearest, candidates = 1e100, []
    base = 0
    for edge in path.OrderedEdges:
        distance, pairs, _ = edge.distToShape(vertex)
        if distance < nearest - TOL:
            candidates = []
        nearest = min(distance, nearest)
        if distance <= nearest + TOL:
            candidates.extend(base + _station(edge, p) for p, _ in pairs)
            curve = edge.Curve
            if (
                isinstance(curve, Part.Circle)
                and axis(curve).cross(Vector(*xyz) - location(curve)).Length <= TOL
            ):
                candidates.extend([base, base + edge.Length * 0.5])
        base += edge.Length
    if nearest > TOL and not project:
        raise ValueError("The point is off the curve. Enable projection or move the datum")
    if not candidates or max(candidates) - min(candidates) > TOL:
        raise ValueError("The point has no unique station on this curve")
    return candidates[0]


def _distance(edge, t):
    start = edge.LastParameter if edge.Orientation == "Reversed" else edge.FirstParameter
    return 0 if t == start else edge.Curve.length(min(t, start), max(t, start))


def _knots(path, corner):
    result = []
    offset = 0
    previous = None
    for edge in path.OrderedEdges:
        if corner:
            if previous is not None and previous.dot(endpoint(edge)[1]) < 1 - 1e-9:
                result.append(offset)
            previous = endpoint(edge, True)[1]
        c = edge.Curve
        if isinstance(c, Part.BSplineCurve):
            knots = c.getKnots()
            for i, u in enumerate(knots, 1):
                if edge.FirstParameter + 1e-12 < u < edge.LastParameter - 1e-12:
                    if corner:
                        if c.getMultiplicity(i) < c.Degree:
                            continue
                        epsilon = min(u - knots[i - 2], knots[i] - u) * 1e-7
                        if edge.tangentAt(u - epsilon).dot(edge.tangentAt(u + epsilon)) >= 1 - 1e-9:
                            continue
                    result.append(offset + _distance(edge, u))
        offset += edge.Length
    return sorted(result)


def _positions(v, path, frames, shapes):
    data = v.raw
    mode = data.get("method", METHODS[0])
    length = path.Length
    if mode == "Equal arc length":
        count = v.count("count")
        return [length * i / count for i in range(1, count)]
    if mode == "Equal parameters":
        if len(path.Edges) != 1:
            raise ValueError("Choose one edge for equal parameter divisions")
        edge = path.OrderedEdges[0]
        a, b = edge.ParameterRange
        n = v.count("count")
        return [_distance(edge, a + (b - a) * i / n) for i in range(1, n)]
    if mode == "Length step":
        step = v.positive("spacing")
        count = ceil((length - TOL) / step) - 1
        if count > MAX - 1:
            raise ValueError("Increase the spacing to use at most 10,000 pieces")
        return [step * i for i in range(1, count + 1)]
    if mode == "Arc length":
        return [v.positive("distance")]
    if mode == "Percentages":
        rows = data.get("percentages")
        if isinstance(rows, str):
            rows = rows.split(",")
        if not isinstance(rows, (list, tuple)) or not rows:
            raise ValueError("Enter interior percentages or pick them on the curve")
        return [v.q.read(t, None) * length / 100 for t in rows]
    if mode == "Points":
        refs = data.get("point_refs", [])
        if not isinstance(refs, (tuple, list)) or not refs or any(k not in frames for k in refs):
            raise ValueError("Select one or more point datums")
        return [station_at(path, frames[k].o, v.flag("project")) for k in refs]
    if mode in ("Object", "Plane"):
        if mode == "Plane":
            plane = frames.get(data.get("plane"))
            if plane is None:
                raise ValueError("Choose a cutting plane")
            tool = Part.Plane(Vector(*plane.o), Vector(*plane.z)).toShape()
        else:
            tool = shapes.get(data.get("second"))
            if not tool or data.get("second") == data["source"]:
                raise ValueError("Choose another curve, sheet or solid")
        cross = path.section(tool)
        if cross.Edges or not tool.Faces and path.common(tool).Edges:
            raise ValueError("The boundary overlaps the path. Choose isolated crossings")
        return [
            s
            for vertex in cross.Vertexes
            if TOL < (s := station_at(path, tuple(point(vertex)))) < length - TOL
        ]
    if mode in ("Knot points", "Corners"):
        cuts = _knots(path, mode == "Corners")
        if cuts and v.flag("one_only"):
            return [cuts[v.count("count", 1, len(cuts)) - 1]]
        return cuts
    raise ValueError("Choose a division method")


def _pieces(path, cuts, separate):
    """Split in one pass. Preserve existing section joins inside each piece."""
    edges = []
    groups = []
    index = 0
    offset = 0
    for edge in path.OrderedEdges:
        a = 0
        end = offset + edge.Length
        while index < len(cuts) and cuts[index] <= end + TOL:
            b = min(edge.Length, cuts[index] - offset)
            if b - a <= TOL:
                raise ValueError("Cuts lie too close to an existing vertex")
            edges.append(_piece(edge, a, b))
            a = b
            if separate:
                groups.append(Part.Wire(edges))
                edges = []
            index += 1
        if edge.Length - a > TOL:
            edges.append(_piece(edge, a, edge.Length))
        offset = end
    if not edges:
        raise ValueError("Move division points away from the endpoints")
    final = Part.Wire(edges)
    return Part.makeCompound(groups + [final]) if separate else final


def build(v, frames, shapes):
    path = source_path(v.raw, shapes)
    reverse = v.flag("reverse")
    if reverse:
        path.reverse()
    cuts = sorted(_positions(v, path, frames, shapes))
    if not cuts:
        raise ValueError("No interior division points. Check the selected station or boundary")
    if len(cuts) >= MAX:
        raise ValueError("Use at most 10,000 pieces")
    if cuts[0] <= TOL or cuts[-1] >= path.Length - TOL:
        raise ValueError("Use stations strictly inside the path")
    if any(b - a <= TOL for a, b in zip(cuts, cuts[1:])):
        raise ValueError("Choose distinct division points")
    result = _pieces(path, cuts, v.flag("separate") or v.raw.get("method") == "Corners")
    if abs(result.Length - path.Length) > max(1e-6, path.Length * 1e-7):
        raise ValueError("The divided length changed. Choose another split position")
    return result
