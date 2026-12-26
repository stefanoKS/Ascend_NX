"""Checked local support edits and material-preserving transforms of selected details."""

from math import degrees, pi

from FreeCAD import Vector
import Part

from core.cad_values import axis, bounds, center, center_of_mass
from core.frames import rotate
from modeling.sections import TOL
from .advanced import _remove
from .details import _wall, _near, detail
from .face_rules import reflected
from .planes import datum, normal, _tilt
from .reuse import capture, attach, check_volume
from .seeds import key, _same, cylinder_kind, resolve
from .transitions import _chamfer


def _require_supports(original, result, changes):
    pending = [(key(f), len(f.Wires), f.Surface.TypeId) for f in result.Faces]
    if len(pending) != len(original.Faces):
        raise ValueError("The edit would remove a wall or split an opening")
    for face in original.Faces:
        expected = next((new for old, new in changes if old.isSame(face)), None)
        if expected is None:
            expected = key(face)
        for i, (actual, wires, kind) in enumerate(pending):
            if (
                _same(expected, actual)
                and wires == len(face.Wires)
                and (expected[0] or kind == face.Surface.TypeId)
            ):
                pending.pop(i)
                break
        else:
            raise ValueError("A support or its openings could not be preserved")


def offset_faces(body, faces, distances):
    changes = []
    for face, travel in zip(faces, distances):
        if abs(travel) <= TOL:
            raise ValueError(
                "A selected support would not move. Check for a zero or tangent displacement"
            )
        kind, data = key(face)
        if kind == "Plane":
            expected = kind, (*data[:3], data[3] + travel)
        elif kind in ("Bore", "Outer") and _near(
            face.ParameterRange[1] - face.ParameterRange[0], 2 * pi
        ):
            _wall(face)
            radius = data[0] + (-travel if kind == "Bore" else travel)
            if radius <= TOL:
                raise ValueError("The offset would close a cylindrical wall")
            expected = kind, (radius, *data[1:])
        else:
            raise ValueError("Offset a plane or a complete cylindrical wall")
        changes.append((face, expected))
    result = body.offsetFaces({face: float(d) for face, d in zip(faces, distances)})
    if result.isNull() or not result.isValid():
        raise ValueError("The new supports intersect or collapse")
    if (min(distances) > 0 and result.Volume <= body.Volume) or (
        max(distances) < 0 and result.Volume >= body.Volume
    ):
        raise ValueError("This offset would collapse or reverse material")
    _require_supports(body, result, changes)
    return result


def _signed(v, key):
    return v.number(key, "angle" if key == "angle" else "length") * (-1 if v.flag("reverse") else 1)


def _delta(first, v, frames, motion):
    if motion == "XYZ":
        frame = datum(frames, v, "frame")
        return Vector(*frame.vector(tuple(v.number(k) for k in "xyz")))
    direction = Vector(*datum(frames, v, "axis").z)
    travel = _signed(v, "distance")
    if v.raw["limit"] == "Until Selected":
        limit = datum(frames, v, "plane")
        z = Vector(*limit.z)
        if normal(first).cross(z).Length > TOL or abs(z.dot(direction)) <= TOL:
            raise ValueError("Choose a parallel stop plane and an axis crossing that plane")
        travel += z.dot(Vector(*limit.o) - center_of_mass(first)) / z.dot(direction)
    elif v.raw["limit"] != "Value":
        raise ValueError("Choose Value or Until Selected")
    return direction * travel


def _turn(first, v, frames):
    pivot = datum(frames, v, "axis")
    origin = center_of_mass(first) if v.flag("through_center") else Vector(*pivot.o)
    angle = _signed(v, "angle")
    if abs(angle - 2 * pi * round(angle / (2 * pi))) <= 1e-9:
        raise ValueError("Choose a rotation other than a full turn")
    return origin, Vector(*pivot.z), angle


def _pivot_plane(body, face, v, frames):
    origin, direction, angle = _turn(face, v, frames)
    if abs(angle) >= pi:
        raise ValueError("Rotate a plane by less than 180 degrees")
    start = center_of_mass(face)
    axis_tuple = tuple(direction)
    end = origin + Vector(*rotate(tuple(start - origin), axis_tuple, angle))
    desired = Vector(*rotate(tuple(normal(face)), axis_tuple, angle))
    if desired.cross(normal(face)).Length < TOL:
        raise ValueError("The selected axis does not tilt this plane")
    return _tilt(body, face, end, desired)


def move(body, initial, linked, op, v, frames):
    faces = initial + linked
    mode = {"offset_region": "Normal", "pull_face": "Along axis"}.get(op, v.raw["motion"])
    if op == "copy_face" and mode == "Normal":
        raise ValueError("Choose XYZ, Along axis or Rotate for a copy")
    if mode not in ("Normal", "XYZ", "Along axis", "Rotate"):
        raise ValueError("Choose a face motion")
    if mode == "Normal":
        return offset_faces(body, faces, [_signed(v, "distance")] * len(faces))

    mirror = datum(frames, v, "end_plane") if v.raw["face_rule"] == "Mirror" else None
    if mode == "Rotate":
        if any(isinstance(f.Surface, Part.Plane) for f in faces):
            if len(faces) != 1 or op == "copy_face":
                raise ValueError("Tilt a single plane or rotate a group of recognized details")
            return _pivot_plane(body, faces[0], v, frames)
        origin, axis_vector, angle = _turn(faces[0], v, frames)
    else:
        if v.raw["limit"] == "Until Selected" and len(faces) > 1:
            raise ValueError("Select one plane when pulling to a stop")
        delta = _delta(faces[0], v, frames, mode)
        if delta.Length <= TOL:
            raise ValueError("Enter a nonzero displacement")
        displacements = [
            reflected(delta, mirror) if mirror and i >= len(initial) else delta
            for i in range(len(faces))
        ]
        if all(isinstance(face.Surface, Part.Plane) for face in faces) and op != "copy_face":
            return offset_faces(
                body, faces, [normal(f).dot(d) for f, d in zip(faces, displacements)]
            )

    if not all(isinstance(f.Surface, Part.Cylinder) for f in faces):
        raise ValueError("Move planes or local details as separate groups")
    details = capture(body, faces)
    changed = body if op == "copy_face" else _remove(body, details)
    for i, item in enumerate(details):
        if mode == "Rotate":
            pivot, direction, radians = origin, axis_vector, angle
            if mirror and i >= len(initial):
                pivot = Vector(*mirror.reflect(tuple(origin)))
                direction = reflected(axis_vector, mirror)
                radians = -angle
            tool = item.tool.rotated(pivot, direction, degrees(radians))
        else:
            tool = item.tool.translated(displacements[i])
        if (center_of_mass(item.tool) - center_of_mass(tool)).Length <= TOL and item.kind != "Slot":
            raise ValueError("An axis passes through the selected detail without moving it")
        changed = attach(changed, item, tool)
    return changed


def resize(body, faces, v):
    diameter = v.positive("diameter")
    distances = []
    expected = body.Volume
    changed_volume = 0.0
    for f in faces:
        if not isinstance(f.Surface, Part.Cylinder) or cylinder_kind(f) != "Bore":
            raise ValueError("Choose complete cylindrical bore walls")
        height, _ = _wall(f)
        old = f.Surface.Radius
        delta = pi * (old**2 - (diameter / 2) ** 2) * height
        expected += delta
        changed_volume += abs(delta)
        distances.append(old - diameter / 2)
    if len(faces) == 1:
        return detail(body, faces[0], "resize_hole", v)
    result = offset_faces(body, faces, distances)
    return check_volume(result, expected, changed_volume)


def delete(body, faces, v):
    if all(
        isinstance(f.Surface, Part.Cylinder) and cylinder_kind(f) in ("Bore", "Slot", "Outer")
        for f in faces
    ):
        if len(faces) == 1 and cylinder_kind(faces[0]) == "Bore":
            return detail(body, faces[0], "delete_face", v)
        return _remove(body, capture(body, faces))
    # Independent straight transitions must remain identifiable after each heal.
    original = body
    from .seeds import face_seed

    seeds = [
        face_seed(body, f"Face{i}")
        for i, f in enumerate(body.Faces, 1)
        if any(f.isSame(w) for w in faces)
    ]
    for seed in seeds:
        f = resolve(body, seed)
        if isinstance(f.Surface, Part.Plane):
            _, widths, length = _chamfer(body, f)
            volume = length * widths[0] * widths[1] / 2
            body = check_volume(body.defeaturing([f]), body.Volume + volume, volume)
        elif cylinder_kind(f) in ("Round", "InsideRound"):
            body = detail(body, f, "delete_face", v)
            if len(body.Solids) != 1:
                raise ValueError("The healed round would split the solid")
            body = body.Solids[0]
        else:
            raise ValueError("Heal local details and transitions separately")
    if len(body.Faces) != len(original.Faces) - len(faces):
        raise ValueError("Deleting transitions would disturb adjacent faces")
    return body


def _crown(body, face, reference, radius):
    # Extend an outside plane slightly beyond the crest and trim to the upper
    # branch of a parallel-axis cylinder. Verify every surviving neighboring support.
    n = normal(face)
    a = axis(reference.Surface)
    if abs(a.dot(n)) > TOL or radius <= TOL:
        raise ValueError("A cylindrical crown needs an axis parallel to the moving plane")
    origin = center(reference.Surface)
    reach = n.dot(origin - center_of_mass(face)) + radius
    if reach > bounds(body).DiagonalLength * 1000:
        raise ValueError("Choose a closer replacement cylinder")
    extended = body.offsetFaces((face,), reach + 1e-4) if reach >= -TOL else body
    box = bounds(extended)
    origin = origin + a.dot(center(box) - origin) * a
    span = box.DiagonalLength + 1
    result = extended.common(
        Part.makeCylinder(radius, 2 * span, origin - a * span, a)
    ).removeSplitter()
    if result.isNull() or not result.isValid() or len(result.Solids) != 1:
        raise ValueError("The supporting cylinder does not enclose a single retained portion")
    candidates = [
        f
        for f in result.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and axis(f.Surface).cross(a).Length < TOL
        and _near(f.Surface.Radius, radius)
        and (center(f.Surface) - origin).cross(a).Length < TOL
    ]
    if len(candidates) != 1 or n.dot(center_of_mass(candidates[0]) - origin) <= TOL:
        raise ValueError("Use a cylinder spanning the full exterior face")
    _require_supports(body, result, [(face, key(candidates[0]))])
    return result


def replace(body, face, ref, v, frames):
    offset = _signed(v, "distance")
    if v.raw["replacement"] == "Plane":
        plane = datum(frames, v, "plane")
        z = Vector(*plane.z)
        anchor = Vector(*plane.o)
    elif v.raw["replacement"] == "Face":
        if ref is None:
            raise ValueError("Pick a reference face")
        if isinstance(ref.Surface, Part.Cylinder):
            direction = -1 if cylinder_kind(ref) == "Bore" else 1
            radius = ref.Surface.Radius + direction * offset
            if radius <= TOL:
                raise ValueError("The replacement radius must be positive")
            if isinstance(face.Surface, Part.Plane):
                return _crown(body, face, ref, radius)
            a = axis(ref.Surface)
            if (
                axis(face.Surface).cross(a).Length > TOL
                or (center(face.Surface) - center(ref.Surface)).cross(a).Length > TOL
            ):
                raise ValueError("Choose coaxial cylinder supports")
            sign = -1 if cylinder_kind(face) == "Bore" else 1
            return offset_faces(body, [face], [sign * (radius - face.Surface.Radius)])
        z = normal(ref)
        anchor = center_of_mass(ref)
    else:
        raise ValueError("Choose a datum plane or replacement face")
    n = normal(face)
    target = anchor + z * offset
    if z.cross(n).Length <= TOL:
        return offset_faces(body, [face], [n.dot(target - center_of_mass(face))])
    return _tilt(body, face, target, z if n.dot(z) > 0 else -z)
