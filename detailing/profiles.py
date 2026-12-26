"""Profile details and thin walls in definition coordinates."""

from FreeCAD import Vector
import Part

from modeling.sections import TOL
from .solids import solid, volume


def _boolean(target, tool, add, *, full=True):
    result = solid((target.fuse(tool) if add else target.cut(tool)).removeSplitter())
    sign = 1 if add else -1
    if sign * (result.Volume - target.Volume) <= 0:
        raise ValueError("Position the detail on a supported face of the target body")
    if full:
        return volume(result, target.Volume + sign * tool.Volume)
    return result


def _contact(target, point, axis):
    """Resolve the first support beneath a footprint along the pull direction."""
    reach = (point - target.BoundBox.Center).Length + target.BoundBox.DiagonalLength + 1
    ray = Part.makeLine(point + axis * reach, point - axis * reach)
    hits = target.section(ray).Vertexes
    if len(hits) < 2:
        raise ValueError("Place the detail over a planar face of the target")
    upper = max((v.Point for v in hits), key=axis.dot)
    faces = [f for f in target.Faces if f.isInside(upper, TOL, True)]
    if (
        len(faces) != 1
        or not isinstance(faces[0].Surface, Part.Plane)
        or (faces[0].normalAt(0, 0) - axis).Length > TOL
    ):
        raise ValueError("Choose one planar entry face perpendicular to the pull direction")
    return upper - point


def footprint(section, pull):
    """A single planar region, optionally with internal material islands."""
    if not section.Edges or section.Faces:
        raise ValueError("Choose a closed planar curve or sketch")
    wires = section.makeWires("Profile").Wires
    if not wires or not all(w.isClosed() for w in wires):
        raise ValueError("Close the section before projecting it")
    region = Part.makeFace(wires, "Part::FaceMakerBullseye")
    region.check(True)
    if len(region.Faces) != 1:
        raise ValueError("Choose a single region with optional internal openings")
    face = region.Faces[0]
    if not isinstance(face.Surface, Part.Plane) or face.normalAt(0, 0).cross(pull).Length > TOL:
        raise ValueError("Keep the profile parallel to the projection plane")
    return face


def _ribbon(wire, normal, thickness, side):
    if wire.isClosed() or not all(isinstance(e.Curve, Part.Line) for e in wire.Edges):
        raise ValueError("Select one open line or connected straight segments")
    points = [v.Point for v in wire.OrderedVertexes]
    tangents = [(b - a).normalize() for a, b in zip(points, points[1:])]
    sides = [normal.cross(t).normalize() for t in tangents]
    miters = [sides[0]]
    for first, second in zip(sides, sides[1:]):
        cosine = first.dot(second)
        if cosine <= -1 + TOL:
            raise ValueError("A wall cannot turn back on itself")
        # Intersect adjacent parallel offsets instead of overlapping
        # separate boxes at a bend.
        miters.append((first + second) * (1 / (1 + cosine)))
    miters.append(sides[-1])

    def offset(distance):
        path = [p + n * distance for p, n in zip(points, miters)]
        if any(t.dot(b - a) <= TOL for a, b, t in zip(path, path[1:], tangents)):
            raise ValueError("Wall thickness collapses a segment at the bend")
        return path

    if side not in ("Center", "Left", "Right"):
        raise ValueError("Choose Center, Left or Right material placement")
    left = {"Center": 0.5, "Left": 1, "Right": 0}[side] * thickness
    line = offset(left) + offset(left - thickness)[::-1]
    return Part.Face(Part.makePolygon([*line, line[0]]))


def profile(op, target, section, plane, v):
    axis = Vector(*plane.z)
    if section.Faces or not section.Edges:
        raise ValueError("Choose a curve or sketch profile")
    wires = section.makeWires("Profile").Wires
    if op == "emboss":
        if not wires or not all(w.isClosed() for w in wires):
            raise ValueError("Close the profile before embossing")
        face = Part.makeFace(wires, "Part::FaceMakerBullseye")
        if len(face.Faces) != 1:
            raise ValueError("Choose one closed island for this emboss")
        height = v.number("distance")
    else:
        if len(wires) != 1:
            raise ValueError("Choose one continuous open section")
        face = _ribbon(wires[0], axis, v.positive("thickness"), v.raw["side"])
        height = v.number("height")
    if abs(height) <= TOL:
        raise ValueError("Enter a nonzero height")
    face.check(True)
    if face.Faces[0].normalAt(0, 0).cross(axis).Length > TOL:
        raise ValueError("The profile must be parallel to the selected support plane")
    if target is not None:
        shift = _contact(target, face.CenterOfMass, axis)
        if v.raw["plane"].startswith(v.raw["target"] + "."):
            expected = Vector(*plane.o)
            if abs(axis.dot(face.CenterOfMass + shift - expected)) > TOL:
                raise ValueError("The projected section does not reach the selected support face")
        face.translate(shift)
    wall = solid(face.extrude(axis * height))
    if target is None:
        return wall
    if op == "rib" and height < 0:
        raise ValueError("A rib must grow outward from the support")
    return _boolean(target, wall, height > 0)
