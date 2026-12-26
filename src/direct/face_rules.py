"""Geometric discovery of companion faces, guarded against silent group changes."""

from FreeCAD import Vector
import Part

from core.cad_values import axis, center_of_mass
from modeling.sections import Inputs, TOL
from .details import _near, _wall
from .planes import datum, normal
from .reuse import identify
from .seeds import cylinder_kind, face_seed, resolve

OPERATIONS = (
    "move_face",
    "pull_face",
    "offset_region",
    "replace_face",
    "resize_hole",
    "resize_blend",
    "delete_face",
    "copy_face",
    "paste_face",
)
GROUPS = (
    "move_face",
    "pull_face",
    "offset_region",
    "resize_hole",
    "delete_face",
    "copy_face",
    "resize_blend",
)
EXTRAS = dict(
    face_rule="Selected",
    end_plane="ABS.YZ",
    motion="Normal",
    angle=15,
    axis="ABS.Z",
    x=0,
    y=0,
    z=0,
    distance=20,
    frame="ABS",
    through_center=False,
    reverse=False,
    limit="Value",
    plane="ABS.XY",
    replacement="Plane",
    position="",
    keep_original=False,
)


def seeds(raw):
    original = raw.get("face", [])
    if isinstance(original, str):
        original = [original]
    if not isinstance(original, (list, tuple)) or not original:
        raise ValueError("Select one or more faces")
    return list(original)


def _vectors_match(a, b):
    return (a - b).Length <= 1e-6


def reflected(vector, plane):
    n = Vector(*plane.z)
    return vector - 2 * n.dot(vector) * n


def _mirror_matches(face, other, plane):
    c = Vector(*plane.reflect(tuple(center_of_mass(face))))
    if not _vectors_match(c, center_of_mass(other)) or not _near(face.Area, other.Area):
        return False
    if len(face.Wires) != len(other.Wires):
        return False
    if isinstance(face.Surface, Part.Plane):
        return isinstance(other.Surface, Part.Plane) and _vectors_match(
            reflected(normal(face), plane), normal(other)
        )
    if isinstance(face.Surface, Part.Cylinder) and isinstance(other.Surface, Part.Cylinder):
        return (
            cylinder_kind(face) == cylinder_kind(other)
            and _near(face.Surface.Radius, other.Surface.Radius)
            and axis(other.Surface).cross(reflected(axis(face.Surface), plane)).Length <= TOL
        )
    return False


def _signature(body, face):
    if not isinstance(face.Surface, Part.Cylinder) or cylinder_kind(face) not in ("Bore", "Outer"):
        raise ValueError("Find clones of a complete circular hole or cylindrical boss")
    height, _ = _wall(face)
    detail = identify(body, face)
    return detail.kind, detail.openings, height, face.Surface.Radius, axis(face.Surface)


def _like(body, other, signature):
    try:
        kind, openings, height, radius, direction = _signature(body, other)
    except ValueError:
        return False
    return (
        kind == signature[0]
        and openings == signature[1]
        and _near(height, signature[2])
        and _near(radius, signature[3])
        and direction.cross(signature[4]).Length <= TOL
    )


def _discover(op, body, initial, v, frames):
    rule = v.raw["face_rule"]
    if rule == "Selected":
        return []
    if op == "resize_blend":
        if rule != "Connected" or len(initial) != 1:
            raise ValueError("Select one round and choose Selected or Connected")
        from .blend_chain import companions

        return companions(body, initial[0])
    if op not in GROUPS or rule not in ("Mirror", "Clones", "Parallel"):
        raise ValueError("Choose a supported face rule")
    if rule == "Parallel" and op not in ("move_face", "offset_region", "pull_face"):
        raise ValueError("Select explicit details, mirrored details or clones")
    all_faces = body.Faces
    result = []
    for face in initial:
        if rule == "Mirror":
            plane = datum(frames, v, "end_plane")
            matches = [
                i for i, other in enumerate(all_faces, 1) if _mirror_matches(face, other, plane)
            ]
            if len(matches) != 1 or face.isSame(all_faces[matches[0] - 1]):
                raise ValueError("No unique, separate mirror partner. Check the symmetry plane.")
        elif rule == "Clones":
            signature = _signature(body, face)
            matches = [i for i, other in enumerate(all_faces, 1) if _like(body, other, signature)]
        else:
            n = normal(face)
            matches = [
                i
                for i, other in enumerate(all_faces, 1)
                if isinstance(other.Surface, Part.Plane) and n.cross(normal(other)).Length <= TOL
            ]
        for i in matches:
            if any(all_faces[i - 1].isSame(f) for f in initial):
                if rule == "Mirror":
                    raise ValueError("Pick just one side of each mirrored pair")
                continue
            mark = face_seed(body, f"Face{i}")
            if mark not in result:
                result.append(mark)
    if not result:
        raise ValueError("No additional matching faces. Use Selected or choose another face.")
    return sorted(result)


def selected(op, body, v, frames):
    marks = seeds(v.raw)
    initial = []
    for seed in marks:
        face = resolve(body, seed)
        if any(face.isSame(old) for old in initial):
            raise ValueError("Choose each face only once")
        initial.append(face)
    linked = _discover(op, body, initial, v, frames)
    history = v.raw.get("linked_faces")
    identity = dict(rule=v.raw["face_rule"], seeds=marks, target=v.raw["target"])
    if identity["rule"] == "Mirror":
        identity["end_plane"] = v.raw["end_plane"]
    if history is not None:
        if not isinstance(history, dict) or not isinstance(history.get("faces"), list):
            raise ValueError("Invalid saved face group")
        if all(history.get(k) == value for k, value in identity.items()):
            old = history["faces"]
            if len(old) != len(linked) or any(not isinstance(k, str) for k in old):
                raise ValueError("The matching face group changed. Review the selection.")
            # Match by actual support, allowing tiny serialization differences.
            expected = [resolve(body, k) for k in old]
            if any(not any(resolve(body, k).isSame(f) for f in expected) for k in linked):
                raise ValueError("A companion face changed. Reconfirm the selection.")
    return initial, [resolve(body, seed) for seed in linked], dict(identity, faces=linked)


def bind(op, args, shapes, frames, q, record):
    if op not in GROUPS or args.get("face_rule", "Selected") == "Selected":
        args.pop("linked_faces", None)
        record.pop("linked_faces", None)
        return
    from .fields import DEFAULTS

    raw = {**EXTRAS, **DEFAULTS[op], **args}
    body = shapes.get(raw["target"])
    if body is None:
        raise ValueError("Select an earlier solid")
    _, _, metadata = selected(op, body, Inputs(raw, q), frames)
    record["linked_faces"] = args["linked_faces"] = metadata
