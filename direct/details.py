"""Recognize cylindrical details and verify the exact material change for each edit."""

from math import isclose, pi

import Part

from core.cad_values import (
    center as read_center,
    axis as read_axis,
    location,
    center_of_mass,
    point,
)

from modeling.sections import TOL
from .seeds import cylinder_kind


def _near(a, b):
    return isclose(a, b, rel_tol=1e-8, abs_tol=1e-6)


def _volume(result, expected):
    if result.isNull() or not _near(result.Volume, expected):
        raise ValueError("The edit would intersect another detail or could not heal cleanly")
    return result


def _wall(face):
    """Require a straight cylinder segment with two clean circular ends."""
    s = face.Surface
    if not isinstance(s, Part.Cylinder):
        raise ValueError("Choose a simple cylindrical bore, slot end or straight round")
    start, end, bottom, top = face.ParameterRange
    height = top - bottom
    arcs = [e for e in face.Edges if isinstance(e.Curve, Part.Circle)]

    # STEP seams may divide either circular boundary into several arcs.
    def arc_length(station):
        center = read_center(s) + read_axis(s) * station
        return sum(e.Length for e in arcs if (location(e.Curve) - center).Length <= TOL)

    if not all(_near(arc_length(t), (end - start) * s.Radius) for t in (bottom, top)) or not _near(
        face.Area, (end - start) * s.Radius * height
    ):
        raise ValueError("The wall must have two complete circular ends without interruptions")
    return height, arcs


def _neighbor(solid, face, edge):
    adjacent = [f for f in solid.ancestorsOfType(edge, Part.Face) if not face.isSame(f)]
    if len(adjacent) != 1 or not isinstance(adjacent[0].Surface, Part.Plane):
        raise ValueError("Expected a unique neighboring planar support")
    return adjacent[0]


def _bore(solid, wall, height, arcs, radius):
    old = wall.Surface.Radius
    floors = []
    for arc in arcs:
        neighbor = _neighbor(solid, wall, arc)
        if abs(neighbor.normalAt(0, 0).dot(read_axis(wall.Surface))) < 1 - TOL:
            raise ValueError("Choose a bore perpendicular to both end planes")
        if any(arc.isSame(e) for e in neighbor.OuterWire.Edges):
            if len(neighbor.Wires) != 1 or not _near(neighbor.Area, pi * old**2):
                raise ValueError("Stepped and counterbored holes need a separate edit")
            if not any(f.isSame(neighbor) for f in floors):
                floors.append(neighbor)
    if len(floors) > 1:
        raise ValueError("A sealed internal void is not a simple bore")
    if radius is None:
        result = solid.defeaturing([wall, *floors])
        radius = 0
    else:
        if abs(radius - old) <= TOL:
            raise ValueError("Choose a different bore diameter")
        result = solid.offsetFaces((wall,), old - radius)
    return _volume(result, solid.Volume + pi * (old**2 - radius**2) * height)


def _sides(solid, wall, height):
    sides = []
    for edge in wall.Edges:
        if not isinstance(edge.Curve, Part.Line):
            continue
        side = _neighbor(solid, wall, edge)
        normal = side.normalAt(0, 0)
        center = read_center(wall.Surface)
        if (
            not _near(height, edge.Length)
            or abs(normal.dot(read_axis(wall.Surface))) > TOL
            or not _near(abs(normal.dot(center_of_mass(edge) - center)), wall.Surface.Radius)
        ):
            raise ValueError("The cylindrical wall must join both neighbors tangentially")
        sides.append(side)
    if len(sides) != 2:
        raise ValueError("Pick a cylindrical segment between two straight planar walls")
    return sides


def slot_pair(solid, end, height):
    sides = _sides(solid, end, height)
    old = end.Surface.Radius
    others = []
    for face in solid.Faces:
        if face.isSame(end) or not isinstance(face.Surface, Part.Cylinder):
            continue
        if cylinder_kind(face) != "Slot" or not _near(face.Surface.Radius, old):
            continue
        if all(any(e.isSame(f) for e in side.Edges for f in face.Edges) for side in sides):
            others.append(face)
    if len(others) != 1 or not _near(_wall(others[0])[0], height):
        raise ValueError("Select a slot with two matching semicircular ends")
    other = others[0]
    _sides(solid, other, height)
    span = (
        (read_center(end.Surface) - read_center(other.Surface)).cross(read_axis(end.Surface)).Length
    )
    if not all(_near(s.Area, span * height) for s in sides):
        raise ValueError("The slot side walls must be straight and uninterrupted")
    return other, sides, span


def _slot(solid, end, height, radius):
    old = end.Surface.Radius
    if abs(radius - old) <= TOL:
        raise ValueError("Choose a different slot width")
    other, sides, span = slot_pair(solid, end, height)
    result = solid.offsetFaces((end, other, *sides), old - radius)
    delta = pi * (old**2 - radius**2) + 2 * span * (old - radius)
    return _volume(result, solid.Volume + height * delta)


def _round(solid, wall, height, radius):
    """Heal a straight right-angle round, then reblend the recovered edge."""
    sides = _sides(solid, wall, height)
    old = wall.Surface.Radius
    if radius is not None and abs(radius - old) <= TOL:
        raise ValueError("Choose a different blend radius")
    sign = -1 if cylinder_kind(wall) == "InsideRound" else 1
    factor = sign * (1 - pi / 4) * height
    healed = _volume(solid.defeaturing([wall]), solid.Volume + factor * old**2)
    if radius is None:
        return healed

    def recovered(edge):
        if not isinstance(edge.Curve, Part.Line) or not _near(edge.Length, height):
            return False
        return all(
            abs(side.normalAt(0, 0).dot(point(v) - center_of_mass(side))) < TOL
            for side in sides
            for v in edge.Vertexes
        )

    edges = [edge for edge in healed.Edges if recovered(edge)]
    if len(edges) != 1:
        raise ValueError("Could not identify one sharp edge after healing this blend")
    return _volume(healed.makeFillet(radius, edges), healed.Volume - factor * radius**2)


def detail(solid, face, op, values):
    height, arcs = _wall(face)
    kind = cylinder_kind(face)
    if op == "radial_dimension":
        radius = values.positive("radius")
        if kind == "Bore":
            return _bore(solid, face, height, arcs, radius)
        if kind != "Outer" or not _near(face.ParameterRange[1] - face.ParameterRange[0], 2 * pi):
            raise ValueError("Select a complete cylindrical face to drive its radius")
        old = face.Surface.Radius
        if abs(old - radius) <= TOL:
            raise ValueError("Choose a different radius")
        result = solid.offsetFaces((face,), radius - old)
        if len(result.Faces) != len(solid.Faces):
            raise ValueError("The new radius would remove a neighboring face")
        return _volume(result, solid.Volume + pi * (radius**2 - old**2) * height)
    if kind == "Bore" and op in ("resize_hole", "delete_face"):
        radius = values.positive("diameter") / 2 if op == "resize_hole" else None
        return _bore(solid, face, height, arcs, radius)
    if kind == "Slot" and op == "resize_slot":
        return _slot(solid, face, height, values.positive("width") / 2)
    if kind in ("Round", "InsideRound") and op in ("resize_blend", "delete_face"):
        radius = values.positive("radius") if op == "resize_blend" else None
        return _round(solid, face, height, radius)
    raise ValueError("Choose a matching simple bore, straight blend or slot end")
