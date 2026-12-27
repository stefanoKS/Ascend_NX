"""Stable Studio Spline snap references. Coordinates stay in the Work Part."""

from math import ceil, floor, isfinite, pi

import Part

from FreeCAD import Vector

from core.cad_values import axis, location, point, pose
from core.curve_station import _point_parameter
from core.geometry_datums import edge_by_token, edge_token
from modeling.curves import parameter


def curve_links(data):
    """UI rows are zero-based. File rows use the same 1-based convention as point_rows."""
    links = data.get("curve_snaps", [])
    if not isinstance(links, (list, tuple)):
        raise ValueError("Expected a list of snapped spline points")
    found = {}
    for item in links:
        if not isinstance(item, dict):
            raise ValueError("Invalid snapped spline point")
        row = item.get("row")
        if (type(row) is not int or not 1 <= row <= len(data["points"])
                or row - 1 in found or row in data.get("point_rows", ())):
            raise ValueError("Choose one reference per spline row")
        if not isinstance(item.get("owner"), str) or not item["owner"]:
            raise ValueError("Select an earlier curve for the spline point")
        if item.get("kind") == "intersection":
            other = item.get("other")
            if (not isinstance(other, dict) or not isinstance(other.get("owner"), str)
                    or not other["owner"] or other.get("kind") != "intersection"):
                raise ValueError("Choose both intersecting curves")
        found[row - 1] = {k: v for k, v in item.items() if k != "row"}
    return found


def reference(owner, shape, sub, kind, fraction=None):
    """Capture a named support, never a transient EdgeN or a projected screen point."""
    edge = shape.getElement(sub)
    curve = edge.Curve
    link = dict(owner=owner, kind=kind, geometry=type(curve).__name__, closed=edge.isClosed())
    if not edge.isClosed() and kind in ("start", "end", "curve", "intersection"):
        link["travel"] = list(_travel(shape, edge, kind))
        link["ends_mm"] = [list(p) for p in _ends(shape, edge, kind)]
    if kind in ("curve", "quadrant"):
        link["fraction"] = fraction
    if kind == "curve" and edge.isClosed():
        # Cycling the poles or reversing a periodic spline can keep exactly
        # the same curve while changing both its seam and parameter direction.
        inv = pose(shape).inverse()
        xyz = point_on(edge, "curve", fraction)
        lo, hi = edge.ParameterRange
        direction = edge.tangentAt(lo + fraction * (hi - lo))
        link["station_mm"] = [edge.Length, list(inv.multVec(xyz)),
                              list(inv.Rotation.multVec(direction).normalize())]
        if isinstance(curve, (Part.Circle, Part.Ellipse)):
            link["conic_center_mm"] = list(inv.multVec(location(curve)))
    if (not shape.Faces and isinstance(curve, (Part.Circle, Part.Ellipse))
            and sum(type(e.Curve) is type(curve) and e.isClosed() == edge.isClosed()
                    for e in shape.Edges) == 1):
        # A lone circle can change diameter or position in a multi-element sketch.
        # A second candidate makes the reference ambiguous rather than retargeting it.
        link["unique_conic"] = True
    else:
        link["edge"] = edge_token(shape, sub, follow_rim=True)
    return link


def _ends(shape, edge, kind):
    inv = pose(shape).inverse()
    ends = [inv.multVec(edge.valueAt(t)) for t in edge.ParameterRange]
    if kind in ("start", "end") and edge.Orientation == "Reversed":
        ends.reverse()
    return ends


def _travel(shape, edge, kind):
    # Start and End follow the oriented edge. A fraction follows the natural
    # parameter even when OCCT reverses a wire to assemble a profile.
    # An arc's midpoint tangent can turn through 180 degrees when its trim
    # changes without reversing its parameterization.
    direction = (axis(edge.Curve) if isinstance(edge.Curve, (Part.Circle, Part.Ellipse))
                 else edge.tangentAt(sum(edge.ParameterRange) * .5))
    if kind in ("start", "end") and edge.Orientation == "Reversed":
        direction = -direction
    return pose(shape).inverse().Rotation.multVec(direction).normalize()


def _vector(values):
    if (not isinstance(values, list) or len(values) != 3
            or any(type(v) not in (int, float) or not isfinite(v) for v in values)):
        raise ValueError("Invalid coordinates for a snapped spline point")
    return Vector(*values)


def _flipped(link, edge, shapes):
    if "travel" not in link:
        return False
    direction = _vector(link["travel"])
    if abs(direction.Length - 1) > 1e-7 or edge.isClosed():
        raise ValueError("Invalid direction for a snapped spline point")
    shape = shapes[link["owner"]]
    if "ends_mm" in link:
        ends = link["ends_mm"]
        if not isinstance(ends, list) or len(ends) != 2:
            raise ValueError("Invalid endpoints for a snapped spline point")
        # A line can pivot past a right angle about a fixed endpoint. Test
        # the anchors in owner coordinates before inferring from direction.
        current = _ends(shape, edge, link["kind"])
        matches = {i != j for i, p in enumerate(map(_vector, ends)) for j, q in enumerate(current)
                   if (p - q).Length < 1e-7}
        # An arc can be retrimmed so that its new start is exactly the old
        # end. Its oriented plane normal distinguishes that edit from reversal.
        if len(matches) == 1 and not isinstance(edge.Curve, (Part.Circle, Part.Ellipse)):
            return matches.pop()
    sign = direction.dot(_travel(shape, edge, link["kind"]))
    if abs(sign) < 1e-8:
        raise ValueError("Curve direction is ambiguous. Reselect the spline point")
    return sign < 0


def _edge(link, shapes):
    if type(link.get("closed")) is not bool:
        raise ValueError("Invalid closure flag for a snapped spline point")
    shape = shapes.get(link["owner"])
    if shape is None:
        raise ValueError("Reselect the curve for the spline point")
    if link.get("unique_conic") is True:
        candidates = [e for e in shape.Edges if isinstance(e.Curve, (Part.Circle, Part.Ellipse))
                      and type(e.Curve).__name__ == link.get("geometry")
                      and e.isClosed() == link.get("closed")]
        if len(candidates) != 1 or shape.Faces:
            raise ValueError("Missing or ambiguous center or arc. Reselect the spline point")
        edge = candidates[0]
    else:
        token = link.get("edge")
        if not isinstance(token, str) or not token:
            raise ValueError("Select a specific edge for the spline point")
        edge = edge_by_token(shape, token)
    if (type(edge.Curve).__name__ != link.get("geometry")
            or edge.isClosed() != link.get("closed")):
        raise ValueError("The source curve type changed. Reselect the spline point")
    return edge


def quadrants(edge):
    """Cardinal positions on the trimmed domain, with a single hit at a closed seam."""
    if not isinstance(edge.Curve, (Part.Circle, Part.Ellipse)):
        return
    lo, hi = edge.ParameterRange
    for n in range(ceil(lo * 2/pi - 1e-10), floor(hi * 2/pi + 1e-10) + 1):
        t = max(lo, min(hi, n*pi/2))
        if (edge.isClosed() and abs(t-hi) < 1e-9) or (
                not edge.isClosed() and min(abs(t-lo), abs(t-hi)) < 1e-9):
            continue
        yield n % 4, edge.valueAt(t)


def _closed_contacts(first, second, points):
    """A closed curve has no reliable first intersection at a moving seam."""
    if len(points) == 1:
        return [(("only", 1), points[0])]
    a, b = first.Curve, second.Curve
    if (len(points) == 2 and isinstance(a, Part.Circle) and isinstance(b, Part.Circle)
            and axis(a).cross(axis(b)).Length < 1e-9):
        # Preserve the signed side of the line between coplanar centers.
        center = location(a)
        normal = axis(a).cross(location(b) - center)
        sides = [normal.dot(p - center) for p in points]
        if min(sides) < 0 < max(sides):
            return [(("side", 1 if side > 0 else -1, 2), p) for side, p in zip(sides, points)]
    # There is no unique side for a general pair of closed splines. Require
    # the original local contact on edit rather than jumping to the next one.
    inverse = pose(first).inverse()
    return [(("local", *(round(v, 8) for v in inverse.multVec(p)), len(points)), p)
            for p in points]


def crossings(first, second):
    """Identify isolated 3D contacts by shape, using order only on open curves."""
    if first.isSame(second):
        return []
    contact = first.section(second)
    if not contact.Vertexes or contact.Edges or first.common(second).Edges:
        return []
    points = [point(v) for v in contact.Vertexes]
    if first.isClosed() and second.isClosed():
        return _closed_contacts(first, second, points)

    def ranks(edge):
        if edge.isClosed():
            return [None] * len(points)
        order = sorted(range(len(points)), key=lambda i: _point_parameter(edge, tuple(points[i]), False))
        result = [0] * len(points)
        for rank, i in enumerate(order):
            result[i] = rank
        return result

    return [((i, j, len(points)), p) for i, j, p in zip(ranks(first), ranks(second), points)]


def _periodic_position(shape, edge, link, proposed):
    """Keep the geometric contact through seam changes in the source frame."""
    station = link["station_mm"]
    if (not edge.isClosed() or not isinstance(station, list) or len(station) != 3
            or type(station[0]) not in (int, float) or not isfinite(station[0]) or station[0] <= 0):
        raise ValueError("Invalid closed curve location")
    transform = pose(shape)
    position, direction = _vector(station[1]), _vector(station[2])
    if abs(direction.Length - 1) > 1e-7:
        raise ValueError("Invalid direction for a snapped spline point")
    tangent = transform.Rotation.multVec(direction)
    curve = edge.Curve
    conic = isinstance(curve, (Part.Circle, Part.Ellipse))
    if "conic_center_mm" in link:
        # Translate the witness with the conic before checking for a moved
        # seam. A translation by one diameter can leave the old point on the
        # opposite side of the new circle with an antiparallel tangent.
        radial = position - _vector(link["conic_center_mm"])
        if not conic or radial.Length <= 1e-9:
            raise ValueError("Invalid center for a closed conic snap")
        if isinstance(curve, Part.Circle) and (
            abs(radial.Length - station[0] / (2 * pi)) > 1e-7
            or abs(radial.dot(direction)) > 1e-7 * max(1, radial.Length)
        ):
            raise ValueError("Inconsistent circle center and snapped location")
        old = location(curve) + transform.Rotation.multVec(radial)
    else:
        old = transform.multVec(position)
    if abs(station[0] - edge.Length) > 1e-7 or (old - proposed).Length < 1e-8:
        return proposed
    # A real resize or reshaping still uses the requested relative station.
    # Require the same point and tangent before overriding that station.
    if edge.distToShape(Part.Vertex(old))[0] > 1e-7:
        return proposed
    t = _point_parameter(edge, tuple(old), False)
    alignment = tangent.dot(edge.tangentAt(t))
    if abs(alignment) > 1 - 1e-7:
        if conic and "conic_center_mm" not in link and alignment < 0:
            # An older record cannot distinguish an antipodal reversal from
            # a translated center. Do not silently commit either interpretation.
            center = location(curve)
            if ((old - center) + (proposed - center)).Length <= 1e-7:
                raise ValueError("Ambiguous closed conic contact. Reselect the spline point")
        return edge.valueAt(t)
    return proposed


def resolve(link, shapes):
    if "conic_center_mm" in link and (link["kind"] != "curve" or "station_mm" not in link):
        raise ValueError("Invalid center for a closed conic snap")
    if link["kind"] == "vertex":
        shape = shapes.get(link["owner"])
        if shape is None or shape.Edges or len(shape.Vertexes) != 1:
            raise ValueError("Reselect the source point")
        return point(shape.Vertexes[0])
    edge = _edge(link, shapes)
    reverse = _flipped(link, edge, shapes)
    kind = link["kind"]
    if kind == "intersection":
        other = link["other"]
        second = _edge(other, shapes)
        second_reverse = _flipped(other, second, shapes)
        saved = link.get("crossing")
        if not isinstance(saved, list):
            raise ValueError("Invalid intersection for a snapped spline point")
        matches = []
        for order, pos in crossings(edge, second):
            key = list(order)
            if reverse:
                key[0] = key[-1] - 1 - key[0]
            if second_reverse:
                key[1] = key[-1] - 1 - key[1]
            if key == saved and all(type(a) is type(b) for a, b in zip(key, saved)):
                matches.append(pos)
        if len(matches) == 1:
            return matches[0]
        raise ValueError("The crossing changed. Reselect both curves")
    station = link.get("fraction")
    if reverse and kind in ("start", "end"):
        kind = "end" if kind == "start" else "start"
    if reverse and kind == "curve" and type(station) in (float, int):
        station = 1 - station
    value = point_on(edge, kind, station)
    if kind == "curve" and "station_mm" in link:
        return _periodic_position(shapes[link["owner"]], edge, link, value)
    return value


def point_on(edge, kind, fraction=None):
    if kind == "center" and isinstance(edge.Curve, (Part.Circle, Part.Ellipse)):
        return location(edge.Curve)
    if kind == "quadrant" and type(fraction) is int:
        for number, pos in quadrants(edge):
            if number == fraction:
                return pos
    if kind in ("start", "end", "mid") and not edge.isClosed():
        station = {"start": 0., "end": 1., "mid": .5}[kind]
        return edge.valueAt(parameter(edge, station * edge.Length))
    if (kind == "curve" and type(fraction) in (float, int)
            and isfinite(fraction) and 0 <= fraction <= 1):
        lo, hi = edge.ParameterRange
        return edge.valueAt(lo + fraction * (hi - lo))
    raise ValueError("Invalid position on the spline reference curve")
