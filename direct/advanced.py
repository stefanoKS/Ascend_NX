"""Direction-driven support edits and material-checked direct detail transfer."""

from math import pi

from FreeCAD import Vector
import Part

from core.cad_values import center as read_center, axis as read_axis, center_of_mass, point
from core.frames import Frame, along
from core.rigid import compose, inverse
from core.topology import all_planes
from modeling.sections import TOL, placed
from .details import _near, _wall, detail
from .planes import datum, normal, shift_planes
from .reuse import capture, attach, check_volume
from .seeds import cylinder_kind


def pull(body, faces, values, frames):
    f = datum(frames, values, "axis")
    return shift_planes(body, faces, Vector(*f.z) * values.number("distance"))


def radiate(body, face, values, frames):
    axis = datum(frames, values, "axis")
    if not isinstance(face.Surface, Part.Cylinder) or not _near(
        face.ParameterRange[1] - face.ParameterRange[0], 2 * pi
    ):
        raise ValueError("Select a complete cylindrical wall")
    center = read_center(face.Surface) - Vector(*axis.o)
    direction = Vector(*axis.z)
    if (
        direction.cross(read_axis(face.Surface)).Length > TOL
        or center.cross(direction).Length > TOL
    ):
        raise ValueError("Choose the center axis of this cylindrical wall")
    radius = face.Surface.Radius + values.number("distance")
    if radius <= TOL:
        raise ValueError("The section radius must stay positive")
    from modeling.sections import Inputs

    return detail(body, face, "radial_dimension", Inputs({"radius": f"{radius:.16g} mm"}, values.q))


def section(faces):
    if len(faces) < 2:
        raise ValueError("Pick two or more side walls of a prismatic section")
    normals = [normal(f) for f in faces]
    spans = [normals[0].cross(n) for n in normals[1:]]
    axis = next((v.normalize() for v in spans if v.Length > TOL), None)
    if axis is not None and any(abs(axis.dot(n)) > TOL for n in normals):
        raise ValueError("All section walls must share one extrusion direction")


def _remove(body, details):
    lost = sum(d.volume for d in details)
    faces = [face for d in details for face in d.faces]
    healed = body.defeaturing(faces)
    return check_volume(healed, body.Volume - lost, sum(abs(d.volume) for d in details))


def cut(body, faces):
    return _remove(body, capture(body, faces))


def paste(body, face, source, ref, values, frames=None):
    normal(face)
    plane = next((f for _, f, s in all_planes(body) if s.isSame(face)), None)
    if plane is None:
        raise ValueError("Choose one unambiguous receiving plane")
    donor = capture(source, [ref])[0]
    # Pick the entry end using the planar cap normal for blind holes and bosses.
    axis = read_axis(ref.Surface)
    if donor.openings == 1:
        cap = donor.faces[-1]
        axis = normal(cap)
    elif axis.dot(Vector(*plane.z)) < 0:
        axis = -axis
    middle = center_of_mass(donor.tool)
    level = (
        max(point(v).dot(axis) for v in donor.tool.Vertexes)
        if donor.volume < 0
        else min(point(v).dot(axis) for v in donor.tool.Vertexes)
    )
    origin = middle + axis * (level - middle.dot(axis))
    initial = along(tuple(origin), tuple(axis))
    if abs(axis.dot(Vector(*plane.z)) - 1) < TOL:
        initial = Frame(tuple(origin), plane.x, plane.y, plane.z)
    x, y = values.number("x"), values.number("y")
    if values.raw.get("position"):
        p = datum(frames, values, "position")
        dx, dy, _ = plane.local_point(p.o)
        x += dx
        y += dy
    twist = values.number("angle", "angle") if "angle" in values.raw else 0
    end = plane.offset((x, y, 0), (0, 0, twist))
    tool = placed(donor.tool, compose(end, inverse(initial)))
    return attach(body, donor, tool)


def resize_pattern(body, faces, values, frames):
    if not 2 <= len(faces) <= 256:
        raise ValueError("Select 2 to 256 bores from one repeated row")
    axis = Vector(*datum(frames, values, "axis").z)
    pitch = values.positive("pitch")
    count = values.count("count", 1, 256)
    if not all(isinstance(f.Surface, Part.Cylinder) and cylinder_kind(f) == "Bore" for f in faces):
        raise ValueError("Choose complete bore walls")
    ordered = sorted(faces, key=lambda f: center_of_mass(f).dot(axis))
    start = ordered[0]
    old = (center_of_mass(ordered[1]) - center_of_mass(start)).dot(axis)
    if old <= TOL or abs(read_axis(start.Surface).dot(axis)) > TOL:
        raise ValueError("Choose the direction of a linear hole row")
    height, _ = _wall(start)

    def same(f):
        return (
            _near(f.Surface.Radius, start.Surface.Radius)
            and read_axis(f.Surface).cross(read_axis(start.Surface)).Length < TOL
            and _near(_wall(f)[0], height)
        )

    for i, f in enumerate(ordered):
        if (
            not same(f)
            or (center_of_mass(f) - center_of_mass(start) - axis * (i * old)).Length > 1e-6
        ):
            raise ValueError("Select matching holes at constant pitch along this axis")
    for f in body.Faces:
        if (
            not isinstance(f.Surface, Part.Cylinder)
            or cylinder_kind(f) != "Bore"
            or any(f.isSame(g) for g in faces)
        ):
            continue
        delta = center_of_mass(f) - center_of_mass(start)
        if delta.cross(axis).Length < TOL and _near(f.Surface.Radius, start.Surface.Radius):
            raise ValueError("Unselected matching bore in this row. Select the complete pattern")
    if count == len(faces) and _near(old, pitch):
        raise ValueError("Change the instance count or pitch")
    details = capture(body, ordered)
    if len({d.openings for d in details}) != 1:
        raise ValueError("The repeated bores need equal end conditions")
    result = _remove(body, details)
    for i in range(count):
        result = attach(result, details[0], details[0].tool.translated(axis * (i * pitch)))
    return result
