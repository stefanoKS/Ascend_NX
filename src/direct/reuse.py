"""Replay a recognized local addition or removal on the same receiving solid."""

from dataclasses import dataclass
from math import degrees, pi

import Part

from core.cad_values import axis as read_axis, center_of_mass, center as read_center
from FreeCAD import Vector

from modeling.sections import TOL
from .details import _near, _neighbor, _wall, slot_pair
from .planes import datum, shift_planes
from .seeds import cylinder_kind


@dataclass
class Detail:
    kind: str
    faces: list
    volume: float
    openings: int
    tool: object = None


def check_volume(shape, expected, detail_volume):
    # Use the local feature scale. A small missing detail must still be
    # detected when it resides on a very large imported part.
    if (
        shape.isNull()
        or len(shape.Solids) != 1
        or not shape.isValid()
        or abs(shape.Volume - expected) > max(1e-6, 1e-7 * detail_volume)
    ):
        raise ValueError("The detail intersects another opening, misses material or cannot heal")
    return shape.Solids[0]


def identify(solid, wall):
    height, arcs = _wall(wall)
    kind = cylinder_kind(wall)
    radius = wall.Surface.Radius
    faces = [wall]
    footprint = pi * radius**2
    if kind == "Slot":
        other, sides, span = slot_pair(solid, wall, height)
        footprint += 2 * radius * span
        faces.extend([other, *sides])
    elif kind not in ("Bore", "Outer") or not _near(
        wall.ParameterRange[1] - wall.ParameterRange[0], 2 * pi
    ):
        raise ValueError("Choose a simple cylindrical bore, boss or slot end")
    caps = []
    for arc in arcs:
        end = _neighbor(solid, wall, arc)
        if abs(end.normalAt(0, 0).dot(read_axis(wall.Surface))) < 1 - TOL:
            raise ValueError("The detail must be normal to its support faces")
        if any(edge.isSame(arc) for edge in end.OuterWire.Edges):
            if len(end.Wires) != 1 or not _near(end.Area, footprint):
                raise ValueError(
                    "An interrupted, stepped or counterbored detail cannot be repeated"
                )
            if not any(f.isSame(end) for f in caps):
                caps.append(end)
    if len(caps) > 1 or (kind == "Outer" and not caps):
        raise ValueError("Select a local detail connected to a planar support")
    faces.extend(caps)
    sign = 1 if kind == "Outer" else -1
    return Detail(kind, faces, sign * footprint * height, 2 - len(caps))


def capture(solid, faces):
    details = []
    for face in faces:
        if any(any(face.isSame(f) for f in group.faces) for group in details):
            raise ValueError("Select a single wall of each local detail")
        detail = identify(solid, face)
        healed = check_volume(
            solid.defeaturing(detail.faces), solid.Volume - detail.volume, abs(detail.volume)
        )
        patch = solid.cut(healed) if detail.volume > 0 else healed.cut(solid)
        detail.tool = check_volume(patch, abs(detail.volume), abs(detail.volume))
        details.append(detail)
    return details


def attach(body, detail, tool):
    boolean = body.fuse(tool) if detail.volume > 0 else body.cut(tool)
    result = check_volume(boolean.removeSplitter(), body.Volume + detail.volume, abs(detail.volume))
    # A cut entirely buried inside the stock also removes the expected
    # volume. Check that all openings reach the same type of carrier plane.
    for patch in tool.Faces:
        if not isinstance(patch.Surface, Part.Cylinder):
            continue
        matches = [
            f
            for f in result.Faces
            if isinstance(f.Surface, Part.Cylinder)
            and cylinder_kind(f) == detail.kind
            and (center_of_mass(f) - center_of_mass(patch)).Length <= TOL * 10
            and _near(f.Surface.Radius, patch.Surface.Radius)
            and _near(f.Area, patch.Area)
        ]
        if len(matches) != 1 or identify(result, matches[0]).openings != detail.openings:
            raise ValueError("The copied detail would break out, close or miss its carrier plane")
    return result


def transforms(op, values, frames):
    if op == "mirror_face":
        f = datum(frames, values, "plane")
        yield lambda tool: tool.mirror(Vector(*f.o), Vector(*f.z))
    elif op == "pattern_face":
        axis = datum(frames, values, "axis")
        n = values.count("count", 2, 256)
        mode = values.raw["layout"]
        if mode == "Linear":
            pitch = values.number("pitch")
            if abs(pitch) <= TOL:
                raise ValueError("Enter a nonzero linear pitch")
            for i in range(1, n):
                yield lambda tool, i=i: tool.translated(Vector(*axis.z) * (i * pitch))
        elif mode == "Circular":
            angle = degrees(values.number("angle", "angle"))
            if any(abs(i * angle - 360 * round(i * angle / 360)) < 1e-8 for i in range(1, n)):
                raise ValueError("Choose a circular pitch without duplicate instances")
            for i in range(1, n):
                yield lambda tool, i=i: tool.rotated(Vector(*axis.o), Vector(*axis.z), i * angle)
        else:
            raise ValueError("Choose a linear or circular pattern")
    else:
        delta = Vector(*(values.number(k) for k in "xyz"))
        if delta.Length <= TOL:
            raise ValueError("Enter a nonzero displacement")
        yield lambda tool: tool.translated(delta)


def repeat(op, solid, faces, values, frames, delta=None):
    if op == "group_faces" and all(isinstance(f.Surface, Part.Plane) for f in faces):
        return shift_planes(solid, faces, Vector(*(values.number(k) for k in "xyz")))
    moves = (
        list(transforms(op, values, frames))
        if delta is None
        else [lambda tool: tool.translated(delta)]
    )
    if len(moves) * len(faces) > 512:
        raise ValueError("Reduce the number of selected details or instances")
    details = capture(solid, faces)
    body = solid
    if op in ("group_faces", "make_coaxial"):
        removed = [f for detail in details for f in detail.faces]
        body = check_volume(
            solid.defeaturing(removed),
            solid.Volume - sum(d.volume for d in details),
            sum(abs(d.volume) for d in details),
        )
    for i, move in enumerate(moves, 1):
        for detail in details:
            try:
                body = attach(body, detail, move(detail.tool))
            except ValueError as exc:
                raise ValueError(f"Placement {i} · {exc}") from exc
    return body


def coaxial(solid, wall, ref, values, frames):
    if not all(isinstance(f.Surface, Part.Cylinder) for f in (wall, ref)):
        raise ValueError("Select two cylindrical walls")
    axis = read_axis(wall.Surface)
    if axis.cross(read_axis(ref.Surface)).Length > TOL:
        raise ValueError("Choose parallel axes for a coaxial translation")
    shift = read_center(ref.Surface) - read_center(wall.Surface)
    delta = shift - axis * shift.dot(axis)
    if delta.Length <= TOL:
        raise ValueError("The selected cylinders are already coaxial")
    if cylinder_kind(wall) == "Outer" and len(solid.Faces) == 3:
        h, _ = _wall(wall)
        if _near(solid.Volume, pi * wall.Surface.Radius**2 * h):
            return solid.translated(delta)
    return repeat("make_coaxial", solid, [wall], values, frames, delta)
