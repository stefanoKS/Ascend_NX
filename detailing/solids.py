"""Material changes on one exact closed solid and checks on their topology."""

from math import isclose, pi, tan

from FreeCAD import Vector
import Part

from modeling.sections import TOL


def volume(shape, expected):
    if shape.isNull() or not isclose(shape.Volume, expected, rel_tol=1e-8, abs_tol=1e-6):
        raise ValueError(
            "Unexpected material change. Check for intersecting or incomplete geometry"
        )
    return shape


def solid(s):
    if s.isNull() or len(s.Solids) != 1:
        raise ValueError("This operation needs one closed solid")
    body = s.Solids[0]
    if (
        not body.isClosed()
        or body.Volume <= 0
        or not s.isValid()
        or any(len(getattr(s, k)) != len(getattr(body, k)) for k in ("Faces", "Edges", "Vertexes"))
    ):
        raise ValueError("Check the target and dimensions for gaps or overlapping material")
    return body


def plane_normal(face):
    if not isinstance(face.Surface, Part.Plane):
        raise ValueError("Select a planar support")
    return face.normalAt(0, 0)


def panel(body, origin, normal):
    """Cover the whole body projection, even when the datum origin is far away."""
    span = body.BoundBox.DiagonalLength + 1
    mid = body.BoundBox.Center
    center = mid + normal * normal.dot(origin - mid)
    face = Part.makePlane(2 * span, 2 * span, Vector(), normal)
    face.translate(center - face.CenterOfMass)
    return face


def split(body, tool):
    if tool.Solids or not tool.Faces:
        raise ValueError("Choose a sheet or a plane to split the solid")
    pieces, _ = body.generalFuse([tool])
    if len(pieces.Solids) < 2:
        raise ValueError("The sheet or plane must cut completely across the body")
    # generalFuse also returns the portion of the cutter outside the body.
    # Retain only the solids and their shared splitting interfaces.
    result = Part.makeCompound(pieces.Solids)
    return volume(result, body.Volume)


def divide(body, face, section):
    normal = plane_normal(face)
    if section.Faces or not section.Edges:
        raise ValueError("Project a curve or sketch boundary onto the selected face")
    projected = face.makeParallelProjection(section, normal)
    if projected.isNull() or not projected.Edges:
        raise ValueError("The boundary misses this face")
    divided, _ = body.generalFuse([projected])
    if len(divided.Solids) != 1 or len(divided.Solids[0].Faces) <= len(body.Faces):
        raise ValueError("Close the boundary or extend the curve across this face")
    return volume(divided.Solids[0], body.Volume)


def offset(body, distance):
    if abs(distance) <= TOL:
        raise ValueError("Enter a nonzero signed offset")
    result = solid(body.makeOffsetShape(distance, TOL, join=2))
    if (result.Volume - body.Volume) * distance <= 0 or len(result.Faces) != len(body.Faces):
        raise ValueError("Offset would collapse or remove an existing wall")
    return result


def shell(body, face, values):
    plane_normal(face)
    thickness = values.positive("thickness")
    outward = values.flag("outward")
    result = solid(
        body.makeThickness([face], thickness if outward else -thickness, TOL, False, False, 0, 2)
    )
    if not outward and result.Volume >= body.Volume:
        raise ValueError("The requested shell leaves no cavity")
    if len(result.Faces) <= len(body.Faces):
        raise ValueError("Could not retain the inner and outer walls")
    return result


def draft(body, face, plane, angle):
    """Tilt an extreme prismatic side around its intersection with the neutral plane."""
    if not 1e-9 < abs(angle) < pi / 2 - 1e-6:
        raise ValueError("Enter a nonzero draft angle between -90 and +90 degrees")
    n = plane_normal(face)
    pull = Vector(*plane.z)
    if abs(n.dot(pull)) > TOL:
        raise ValueError("The side must be perpendicular to the neutral plane")
    center = face.CenterOfMass
    if len(face.Wires) != 1 or any(n.dot(v.Point - center) > TOL for v in body.Vertexes):
        raise ValueError("Choose an uninterrupted outer side to taper")
    # Each side edge must meet a prismatic neighbor. This keeps the
    # extension from changing an unrelated shoulder or rounded transition.
    for edge in face.Edges:
        for other in body.ancestorsOfType(edge, Part.Face):
            if not other.isSame(face) and abs(plane_normal(other).dot(n)) > TOL:
                raise ValueError("Draft requires adjacent planar walls perpendicular to this face")
    anchor = center + pull * pull.dot(Vector(*plane.o) - center)
    heights = [pull.dot(v.Point - anchor) for v in face.Vertexes]
    if min(heights) > TOL or max(heights) < -TOL:
        raise ValueError("Choose a neutral plane passing through the side")
    slope = tan(angle)
    reach = max(-slope * h for h in heights)
    expanded = solid(body.offsetFaces((face,), reach)) if reach > TOL else body
    tilted = (n + pull * slope).normalize()
    tool = panel(expanded, anchor, tilted).extrude(tilted * (expanded.BoundBox.DiagonalLength + 1))
    result = solid(expanded.cut(tool))
    if len(result.Faces) != len(body.Faces) or not any(
        isinstance(f.Surface, Part.Plane)
        and (f.normalAt(0, 0) - tilted).Length < TOL
        and abs(tilted.dot(f.CenterOfMass - anchor)) < TOL
        for f in result.Faces
    ):
        raise ValueError("Taper crosses another wall or fails to preserve the neutral section")
    return result
