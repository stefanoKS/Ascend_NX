"""Drive an identified plane while preserving the unedited support surfaces."""

from math import pi

from FreeCAD import Vector
import Part

from core.cad_values import axis as read_axis, bounds, center, center_of_mass, point
from core.frames import ABS, children, rotate
from modeling.sections import TOL
from .seeds import key, _same


def datum(frames, values, name):
    ref = values.raw.get(name)
    frame = frames.get(ref)
    if frame is None and ref == "ABS":
        return ABS
    if frame is None:
        frame = {"ABS." + k: f for k, f in children(ABS).items()}.get(ref)
    if frame is None:
        raise ValueError("Select a valid " + name + " in the work part")
    return frame


def normal(face):
    if not isinstance(face.Surface, Part.Plane):
        raise ValueError("Select a planar face")
    return face.normalAt(0, 0)


def _check(body, result, edits):
    """Confirm a one-to-one support match, including the unedited planes and cylinders."""
    remaining = [(key(f), len(f.Wires)) for f in result.Faces]
    if len(remaining) != len(body.Faces):
        raise ValueError("The change would remove a wall or split an opening")
    for old in body.Faces:
        expected = key(old)
        for f, n, p in edits:
            if old.isSame(f):
                expected = ("Plane", (*n, n.dot(p)))
                break
        for i, (actual, wires) in enumerate(remaining):
            if _same(expected, actual) and wires == len(old.Wires):
                remaining.pop(i)
                break
        else:
            raise ValueError("Unable to preserve a support surface or its openings")
    return result


def shift_planes(body, faces, delta):
    edits = []
    offsets = {}
    for face in faces:
        n = normal(face)
        offset = n.dot(delta)
        if abs(offset) < TOL:
            raise ValueError("The displacement is tangent to a selected plane")
        offsets[face] = offset
        edits.append((face, n, center_of_mass(face) + delta))
    result = body.offsetFaces(offsets)
    return _check(body, result, edits)


def _tilt(body, face, target, n):
    """Extend neighboring support planes, then intersect with the requested plane.

    The old and new polygon corners lie along the same intersections of
    neighboring planar walls. These trajectories determine the required
    overshoot and detect reversals before changing the solid.
    """
    original = normal(face)
    if n.dot(original) <= 1e-6:
        raise ValueError("The selected rotation would invert or collapse the face")
    outer = face.OuterWire
    if any(not isinstance(e.Curve, Part.Line) for e in outer.Edges):
        raise ValueError("Choose a polygonal wall with planar neighbors")
    for edge in face.Edges:
        if any(edge.isSame(side) for side in outer.Edges):
            continue
        walls = [other for other in body.ancestorsOfType(edge, Part.Face) if not other.isSame(face)]
        if (
            len(walls) != 1
            or not isinstance(walls[0].Surface, Part.Cylinder)
            or read_axis(walls[0].Surface).cross(original).Length > TOL
        ):
            raise ValueError("Tilt supports simple normal bores inside a polygonal face")
    if any(original.dot(point(v) - center_of_mass(face)) > TOL for v in body.Vertexes):
        raise ValueError("Rotate an exterior plane on the outside of the solid")
    reach = 0
    for v in outer.Vertexes:
        neighbors = [f for f in body.ancestorsOfType(v, Part.Face) if not f.isSame(face)]
        if len(neighbors) != 2:
            raise ValueError("Each corner must meet exactly two other planar walls")
        line = normal(neighbors[0]).cross(normal(neighbors[1]))
        den = n.dot(line)
        if den * original.dot(line) <= 1e-10:
            raise ValueError("Rotation crosses an adjacent face or reverses an edge")
        travel = n.dot(target - point(v)) / den
        reach = max(reach, travel * original.dot(line))
    if reach > bounds(body).DiagonalLength * 1000:
        raise ValueError("Choose a smaller rotation or an axis closer to the target")
    if reach > TOL:
        # Extend slightly past the farthest corner to avoid a tangent trim.
        expanded = body.offsetFaces((face,), reach + max(TOL * 10, reach * 1e-6))
    else:
        expanded = body
    span = bounds(expanded).DiagonalLength + 1
    mid = center(bounds(expanded))
    anchor = mid + n * n.dot(target - mid)
    plane = Part.makePlane(2 * span, 2 * span, Vector(), n)
    plane.translate(anchor - center_of_mass(plane))
    result = expanded.cut(plane.extrude(n * (2 * span)))
    return _check(body, result, [(face, n, target)])


def planar_edit(op, body, face, ref, values, frames):
    n = normal(face)
    start = center_of_mass(face)
    target = start
    desired = n
    if op == "angular_dimension":
        axis = datum(frames, values, "axis")
        angle = values.number("angle", "angle")
        if not 1e-10 < abs(angle) < pi:
            raise ValueError("Enter a nonzero rotation under 180 degrees")
        target = Vector(*axis.o) + Vector(*rotate(tuple(start - Vector(*axis.o)), axis.z, angle))
        desired = Vector(*rotate(tuple(n), axis.z, angle))
    elif op == "make_tangent":
        surface = ref.Surface
        if not isinstance(surface, Part.Cylinder) or abs(n.dot(read_axis(surface))) > TOL:
            raise ValueError("Select a cylinder with its axis parallel to the moving plane")
        side = n.dot(start - center(surface))
        if abs(side) <= TOL:
            raise ValueError("The plane runs through the axis. Choose an unambiguous tangent side")
        target = center(surface) + n * (surface.Radius if side > 0 else -surface.Radius)
    else:
        r = normal(ref)
        fixed = center_of_mass(ref)
        if op in ("linear_dimension", "relate_offset", "make_coplanar"):
            if op != "make_coplanar" and n.cross(r).Length > TOL:
                raise ValueError("Select two parallel planes for a linear dimension or offset")
            if op == "linear_dimension":
                side = r.dot(start - fixed)
                if abs(side) <= TOL:
                    raise ValueError("The two selected planes have no distinct side")
                target = fixed + r * (values.positive("distance") * (1 if side > 0 else -1))
            elif op == "relate_offset":
                target = fixed + r * values.number("distance")
            else:
                target = fixed
                desired = r if r.dot(n) >= 0 else -r
        elif op == "make_symmetric":
            plane = datum(frames, values, "plane")
            axis = Vector(*plane.z)
            target = Vector(*plane.reflect(tuple(fixed)))
            desired = r - axis * (2 * axis.dot(r))
            if desired.dot(n) < 0:
                desired = -desired
        elif op == "make_parallel":
            desired = r if r.dot(n) >= 0 else -r
        elif op == "make_perpendicular":
            desired = n - r * r.dot(n)
            if desired.Length <= TOL:
                raise ValueError("Parallel faces do not define a unique perpendicular direction")
            desired.normalize()
        else:
            raise ValueError("Unsupported planar edit")
    if n.cross(desired).Length <= TOL:
        if n.dot(desired) < 0:
            raise ValueError("The rotation reverses the support orientation")
        distance = n.dot(target - start)
        if abs(distance) < TOL:
            raise ValueError("The selected plane already satisfies this relation")
        result = shift_planes(body, [face], n * distance)
        if distance * (result.Volume - body.Volume) <= 0:
            raise ValueError("The displacement would collapse or reverse the solid")
    else:
        result = _tilt(body, face, target, desired)
    if op == "make_tangent":
        contacts = [
            f
            for f in result.Faces
            if isinstance(f.Surface, Part.Plane)
            and (normal(f) - n).Length < TOL
            and abs(n.dot(center_of_mass(f) - target)) < TOL
        ]
        if len(contacts) != 1 or contacts[0].distToShape(ref)[0] > TOL:
            raise ValueError("The finite plane misses the selected cylindrical wall")
    return result
