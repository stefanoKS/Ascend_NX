"""Associative, plane-local projections and sections from prior work-part features."""

from math import atan2, isfinite

from FreeCAD import Vector
import Part

from core.cad_values import pose
from core.design import packed_shape
from core.rigid import inverse
from modeling.picks import picked_edges, picked_faces
from modeling.sections import TOL, placed
from .modify import in_part


def sources(args):
    for element in args.get("elements", ()):
        if isinstance(element, dict) and "link" in element:
            link = element["link"]
            if (
                not isinstance(link, dict)
                or not isinstance(link.get("source"), str)
                or not link["source"]
            ):
                raise ValueError("Choose a sketch reference source")
            yield link["source"]


def _rims(shape):
    """An unbroken axial solid has at most one circular end per outward normal.

    Requiring the same analytic side and a full cap avoids silently following a
    newly added bore or blend. The radius and the station may both change.
    """
    faces = shape.Faces
    if len(faces) not in (2, 3) or len(shape.Solids) != 1:
        return
    sides = [f for f in faces if not isinstance(f.Surface, Part.Plane)]
    if len(sides) != 1 or not isinstance(sides[0].Surface, (Part.Cylinder, Part.Cone)):
        return
    kind = type(sides[0].Surface).__name__
    for face in faces:
        if not isinstance(face.Surface, Part.Plane) or len(face.Edges) != 1:
            continue
        rim = face.Edges[0]
        if isinstance(rim.Curve, Part.Circle) and rim.isClosed():
            yield kind, face.normalAt(0, 0), rim


def _bend(edge, t):
    """Principal normal, independent of traversal. A mirror has the opposite bend."""
    if abs(edge.curvatureAt(t)) > 1.e-10:
        return edge.normalAt(t)


def local_witness(shape, edge, ratio=0.5):
    """Identify a free curve or imported rim in the source's own placement."""
    inv = pose(shape).inverse()
    t = edge.getParameterByLength(edge.Length * ratio)
    if ratio == .5 and isinstance(edge.Curve, (Part.BSplineCurve, Part.BezierCurve)) and _bend(edge, t) is None:
        # An inflection and its mirror can have the same midpoint and tangent.
        for station in (1/3, 2/3, .25, .75):
            other = edge.getParameterByLength(edge.Length * station)
            if _bend(edge, other) is not None:
                t = other
                break
    xyz = inv.multVec(edge.valueAt(t))
    direction = inv.Rotation.multVec(edge.tangentAt(t)).normalize()
    if edge.Orientation == "Reversed":
        direction = -direction
    normal = _bend(edge, t)
    bend = [] if normal is None else list(inv.Rotation.multVec(normal).normalize())
    supports = len(shape.ancestorsOfType(edge, Part.Face)) if shape.Faces else 0
    return {"local_edge_v1": [edge.Curve.TypeId, edge.isClosed(), list(xyz), list(direction),
                              bend, supports]}


def read_witness(key):
    """Validate local mm, curve type, tangent, bend and number of supporting faces."""
    data = key.get("local_edge_v1")
    if (len(key) != 1 or not isinstance(data, list) or len(data) != 6
            or not isinstance(data[0], str) or not data[0] or type(data[1]) is not bool
            or type(data[5]) is not int or data[5] < 0
            or not all(isinstance(v, list) and len(v) == 3 and all(
                type(c) in (int, float) and isfinite(c) for c in v)
                       for v in (data[2:4] if data[4] == [] else data[2:5]))
            or abs(Vector(*data[3]).Length - 1) > 1e-7
            or data[4] and abs(Vector(*data[4]).Length - 1) > 1e-7):
        raise ValueError("Invalid local curve reference")
    return data


def _local_edge(shape, key, oriented):
    from core.curve_station import _point_parameter

    kind, closed, xyz, direction, bend, supports = read_witness(key)
    transform = pose(shape)
    world = transform.multVec(Vector(*xyz))
    edge, = picked_edges(shape, [world])
    if not closed and any((world - edge.valueAt(t)).Length <= TOL for t in edge.ParameterRange):
        raise ValueError("The selected interior point is now an endpoint. Reselect the edge")
    t = _point_parameter(edge, tuple(world), False)
    axis = transform.Rotation.multVec(Vector(*direction))
    normal = _bend(edge, t)
    if (kind != edge.Curve.TypeId or closed != edge.isClosed()
            or (len(shape.ancestorsOfType(edge, Part.Face)) if shape.Faces else 0) != supports
            or abs(edge.tangentAt(t).dot(axis)) < 1 - 1e-7
            or bool(bend) != (normal is not None)
            or bend and normal.dot(transform.Rotation.multVec(Vector(*bend))) <= 1.e-7):
        raise ValueError("The source curve changed at the picked position. Reselect its edge")
    if oriented and (edge.tangentAt(t).dot(axis) < 0) != (edge.Orientation == "Reversed"):
        return edge.reversed()
    return edge


def edge_key(shape, subname, *, follow_rim=False):
    """Convert a transient edge pick to support identities or an exact witness."""
    from direct.seeds import face_seed

    if (
        not isinstance(subname, str)
        or not subname.startswith("Edge")
        or not subname[4:].isdecimal()
        or not 1 <= int(subname[4:]) <= len(shape.Edges)
    ):
        raise ValueError("Pick one edge on the source")
    edge = shape.Edges[int(subname[4:]) - 1]
    if edge.Length <= TOL:
        raise ValueError("The selected edge is degenerate")
    if follow_rim and isinstance(edge.Curve, Part.Circle) and edge.isClosed():
        for kind, normal, rim in _rims(shape):
            if rim.isSame(edge):
                return {"rim": [kind, *normal]}
    supports = [
        i for i, face in enumerate(shape.Faces, 1) if any(edge.isSame(e) for e in face.Edges)
    ]
    if len(supports) == 2:
        try:
            faces = [face_seed(shape, f"Face{i}") for i in supports]
            pick = {"faces": faces}
            if selected_edge(shape, pick).isSame(edge):
                return pick
        except ValueError:
            pass
    if len(shape.Edges) == 1:
        return {"single": True}
    pick = local_witness(shape, edge)
    selected_edge(shape, pick)
    return pick


def selected_edge(shape, key, *, oriented=False):
    """Resolve a persisted geometric edge key in a newly evaluated shape."""
    if not isinstance(key, dict) or len(key) != 1:
        raise ValueError("Select an edge on the source")
    if "local_edge_v1" in key:
        return _local_edge(shape, key, oriented)
    if "rim" in key:
        values = key["rim"]
        if (
            not isinstance(values, list)
            or len(values) != 4
            or any(type(x) not in (int, float) for x in values[1:])
        ):
            raise ValueError("Invalid circular cap reference")
        direction = Vector(*values[1:])
        hits = [
            edge
            for kind, n, edge in _rims(shape)
            if kind == values[0] and (n - direction).Length <= 1e-8
        ]
        if len(hits) == 1:
            return hits[0]
        raise ValueError("The circular end is missing or ambiguous. Reselect its edge")
    if key.get("faces"):
        faces = picked_faces(shape, key["faces"])
        if len(faces) == 2:
            edges = [e for e in faces[0].Edges if any(e.isSame(f) for f in faces[1].Edges)]
            if len(edges) == 1:
                return edges[0]
    if key.get("single") and len(shape.Edges) == 1:
        return shape.Edges[0]
    if "point_mm" in key:
        return picked_edges(shape, [Vector(*key["point_mm"])])[0]
    raise ValueError("Missing or ambiguous edge. Reselect the source edge")


def _circle_projection(edge):
    """The unshortened axis lies along the intersection of the two planes."""
    curve = edge.Curve
    n = curve.Axis
    major = Vector(-n.y, n.x, 0).normalize()
    center = curve.Location
    center.z = 0
    radius = curve.Radius
    minor = radius * abs(n.z)
    if minor <= TOL:
        raise ValueError("An edge-on circular projection collapses. Choose another support")
    ellipse = Part.Ellipse(center, radius, minor)
    ellipse.XAxis = major
    if edge.isClosed():
        return ellipse.toShape()
    first, last = edge.ParameterRange
    radial = edge.valueAt(first) - center
    angle = atan2(radial.dot(ellipse.YAxis) / minor, radial.dot(major) / radius)
    end = angle + (last - first) * (1 if n.z > 0 else -1)
    result = ellipse.toShape(min(angle, end), max(angle, end))
    if (n.z < 0) != (edge.Orientation == "Reversed"):
        result.reverse()
    return result


def _projection(shape, support):
    edges = []
    normal = Vector(0, 0, 1)
    for edge in shape.Edges:
        if isinstance(edge.Curve, Part.Line):
            a = edge.firstVertex(True).Point
            b = edge.lastVertex(True).Point
            a.z = b.z = 0
            if (a - b).Length <= TOL:
                raise ValueError("A projected line collapses to a point")
            edges.append(Part.makeLine(a, b))
            continue
        # Keep analytic arcs and splines on parallel supports exactly as authored.
        box = edge.optimalBoundingBox(False)
        if box.ZLength <= TOL:
            edges.append(edge.translated(Vector(0, 0, -box.Center.z)))
            continue
        if isinstance(edge.Curve, Part.Circle):
            edges.append(_circle_projection(edge))
            continue
        if isinstance(edge.Curve, (Part.Ellipse, Part.Parabola, Part.Hyperbola)):
            # A bounded conic has an exact rational representation. Project its
            # poles, keeping weights and knots, even on an inclined support.
            edge = edge.toNurbs().Edges[0]
        if isinstance(edge.Curve, (Part.BSplineCurve, Part.BezierCurve)):
            curve = edge.Curve.copy()
            for i, pole in enumerate(curve.getPoles(), 1):
                pole.z = 0
                curve.setPole(i, pole)
            projected = curve.toShape(*edge.ParameterRange)
            edges.append(projected.reversed() if edge.Orientation == "Reversed" else projected)
            continue
        projected = support.makeParallelProjection(Part.Wire([edge]), normal)
        if projected.isNull() or not projected.Edges:
            raise ValueError("A curve does not project onto the sketch plane")
        edges.extend(projected.Edges)
    return Part.makeCompound(edges)


def _geometry(link, shape, plane, q):
    mode = link["mode"]
    if mode == "project":
        if link.get("edge"):
            shape = selected_edge(shape, link["edge"])
        if shape.Faces or not shape.Edges:
            raise ValueError("Project a curve or pick a specific edge")
    elif mode != "intersect" or not shape.Faces:
        raise ValueError("Intersect needs a body or sheet")
    local = placed(shape.copy(), inverse(plane))
    box = local.BoundBox
    extent = box.DiagonalLength + box.Center.Length + 1
    support = Part.Plane(Vector(), Vector(0, 0, 1)).toShape(-extent, extent, -extent, extent)
    result = _projection(local, support) if mode == "project" else local.section(support)
    if result.isNull() or not result.Edges or not result.isValid():
        raise ValueError("No valid curve on the sketch plane")
    if len(result.Edges) == 1:
        edge = result.Edges[0]
        if edge.Length <= TOL:
            raise ValueError("Sketch reference has zero length")
        curve = edge.Curve
        a, b = edge.firstVertex(True).Point, edge.lastVertex(True).Point
        if isinstance(curve, Part.Line):
            return in_part(dict(type="line", x=a.x, y=a.y, x2=b.x, y2=b.y), q, False)
        if isinstance(curve, Part.Circle):
            c = curve.Location
            if edge.isClosed():
                return in_part(
                    dict(type="circle", x=c.x, y=c.y, diameter=2 * curve.Radius), q, False
                )
            angle = atan2(a.y - c.y, a.x - c.x)
            sign = -1 if edge.Orientation == "Reversed" else 1
            span = sign * curve.Axis.z * edge.Length / curve.Radius
            return in_part(
                dict(type="arc", x=c.x, y=c.y, radius=curve.Radius, start=angle, end=angle + span),
                q,
                False,
            )
        if isinstance(curve, Part.Ellipse) and edge.isClosed():
            c = curve.Location
            angle = atan2(curve.XAxis.y, curve.XAxis.x)
            return in_part(
                dict(
                    type="sketch_ellipse",
                    x=c.x,
                    y=c.y,
                    major=curve.MajorRadius,
                    minor=curve.MinorRadius,
                    rotation=angle,
                ),
                q,
                False,
            )
    # A section with many edges is a single linked object. Topology changes
    # cannot reassign dimensions to an unrelated edge by changing its number.
    return dict(type="trace", brep=packed_shape(result))


def reference(source, mode, shape, plane, q, *, edge="", linked=True, construction=True):
    link = dict(source=source, mode=mode)
    try:
        if edge:
            if mode != "project":
                raise ValueError("Select the whole body for an intersection")
            link["edge"] = edge_key(shape, edge)
        raw = _geometry(link, shape, plane, q)
    except (Part.OCCError, RuntimeError) as exc:
        raise ValueError(f"Sketch reference failed · {exc}") from exc
    if linked:
        raw["link"] = link
    if construction:
        raw["construction"] = True
    return raw


def resolve(args, shapes, plane, q):
    """Refresh linked elements before constraint solving without changing history."""
    out = []
    for i, element in enumerate(args["elements"], 1):
        if "link" in element:
            link = element["link"]
            try:
                source = shapes.get(link["source"])
                if source is None:
                    raise ValueError("A linked source is missing or suppressed")
                current = _geometry(link, source, plane, q)
                if current["type"] != element["type"]:
                    raise ValueError("Linked geometry changed type. Reselect the reference")
                element = {**element, **current}
            except (ValueError, Part.OCCError, RuntimeError) as exc:
                raise ValueError(f"Sketch reference {i} · {exc}") from exc
        out.append(element)
    return {**args, "elements": out}
