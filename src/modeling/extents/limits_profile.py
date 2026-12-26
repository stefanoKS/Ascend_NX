"""Close an open section explicitly or offset one simple planar section."""

import Part
from FreeCAD import Vector

from core.cad_values import point, location, bounds
from modeling.sections import TOL
from modeling.limits import bodies


def _connect(path, wire):
    edges = list(wire.Edges)
    for a, b in zip(path, path[1:]):
        if (b - a).Length > TOL:
            edges.append(Part.makeLine(a, b))
    result = Part.makeCompound(edges).makeWires("Closed")
    if len(result.Wires) != 1 or not result.Wires[0].isClosed():
        raise ValueError("Closing this profile would overlap an edge")
    return result.Wires[0]


def _line_side(wire, plane, raw, shapes, side):
    if raw["boolean"] not in ("Subtract", "Intersect") or raw["output"] != "Solid":
        raise ValueError("Use the side of a line to subtract from or intersect a solid")
    if len(wire.Edges) != 1 or not isinstance(wire.Edges[0].Curve, Part.Line):
        raise ValueError("Choose one straight open line")
    a, b = (point(vertex) for vertex in wire.OrderedVertexes)
    u = b - a
    u.normalize()
    n = Vector(*plane.z)
    if abs(n.dot(u)) > 1e-8:
        raise ValueError("The cutting line must lie in the section plane")
    v = n.cross(u) * side
    # Use a rectangular half-plane large enough to cross all selected solids.
    radius = 0
    for body in bodies(raw, shapes):
        box = bounds(body)
        radius = max(radius, (a - Vector(box.XMin, box.YMin, box.ZMin)).Length + box.DiagonalLength)
    radius = radius * 2 + 1
    return Part.makePolygon(
        [a - u * radius, a + u * radius, a + (u + v) * radius, a + (v - u) * radius, a - u * radius]
    )


def _radial_side(wire, frame, raw, shapes, inner):
    """Extend an axial generator across the full Boolean target envelope."""
    if raw["boolean"] not in ("Subtract", "Intersect") or raw["output"] != "Solid":
        raise ValueError("Choose Subtract or Intersect with a solid target for radial closure")
    if len(wire.Edges) != 1 or not isinstance(wire.Edges[0].Curve, Part.Line):
        raise ValueError("Select one straight line parallel to the revolution axis")
    z, pivot = Vector(*frame.z), Vector(*frame.o)
    a, b = (point(v) for v in wire.OrderedVertexes)
    if (a - b).cross(z).Length > TOL:
        raise ValueError("The profile line must be parallel to the revolution axis")
    radius = a - pivot
    radius -= z * z.dot(radius)
    if radius.Length <= TOL:
        raise ValueError("Choose a line away from the revolution axis")
    reach = radius.Length
    for body in bodies(raw, shapes):
        box = bounds(body)
        corner = Vector(box.XMin, box.YMin, box.ZMin)
        reach = max(reach, (corner - pivot).Length + box.DiagonalLength)
    reach += 1
    left, right = ((pivot, pivot + radius) if inner else
                   (pivot + radius, pivot + radius * (reach / radius.Length)))
    span = z * reach
    return Part.makePolygon([left - span, right - span, right + span, left + span, left - span])


def _close(op, wire, mode, plane, raw, shapes):
    if mode == "As drawn":
        return wire
    if wire.isClosed():
        raise ValueError("Choose an open profile for automatic closure")
    p = wire.OrderedVertexes
    a, b = point(p[0]), point(p[-1])
    if mode == "Join ends":
        return _connect([b, a], wire)
    origin = Vector(*plane.o)
    if op == "extrude":
        if mode == "Via origin":
            return _connect([b, origin, a], wire)
        if mode in ("Left of line", "Right of line"):
            return _line_side(wire, plane, raw, shapes, 1 if mode == "Left of line" else -1)
    if op == "revolve" and mode in ("Inside radius", "Outside radius"):
        return _radial_side(wire, plane, raw, shapes, mode == "Inside radius")
    if op == "revolve" and mode == "To axis":
        z = Vector(*plane.z)

        def project(point):
            return origin + z * z.dot(point - origin)

        return _connect([b, project(b), project(a), a], wire)
    raise ValueError("Choose a valid open profile method")


def offset_wire(wire, distance):
    if not wire.isClosed():
        raise ValueError("Close the profile before offsetting")
    if not distance:
        return wire
    if len(wire.Edges) == 1 and isinstance(wire.Edges[0].Curve, Part.Circle):
        circle = wire.Edges[0].Curve
        radius = circle.Radius + distance
        if radius <= TOL:
            raise ValueError("Offset would erase the circle")
        from core.cad_values import axis

        return Part.Wire([Part.makeCircle(radius, location(circle), axis(circle))])
    result = wire.makeOffset2D(distance, join=2)
    if len(result.Wires) != 1 or not result.Wires[0].isClosed():
        raise ValueError("Offset must preserve a single closed loop")
    if (Part.Face(result.Wires[0]).Area - Part.Face(wire).Area) * distance <= 0:
        raise ValueError("Offset collapses or reverses the section")
    return result.Wires[0]


def modify(op, section, v, support, offset, shapes):
    wires = section.copy().makeWires("Profile")
    if len(wires.Wires) != 1:
        raise ValueError("Select a single connected profile for closure or offset")
    wire = _close(op, wires.Wires[0], v.raw["closure"], support, v.raw, shapes)
    wire = offset_wire(wire, offset)
    wire.check(True)
    if wire.isClosed():
        region = Part.Face(wire)
        if not region.isValid() or region.Area <= TOL:
            raise ValueError("The completed profile must enclose a positive planar area")
        region.check(True)
    return wire
