"""Direct editing of one solid using exact OCCT face offsets and defeaturing."""

from math import hypot, isfinite

from . import face_edit, face_rules, driving
import Part

from modeling.sections import Inputs, TOL
from .details import _sides, _wall, detail
from .fields import DEFAULTS, DUAL_FACE, MULTI_FACE
from .planes import planar_edit
from .reuse import coaxial, repeat
from .seeds import _encode, cylinder_kind, face_options, face_seed, key, resolve
from . import advanced, refine, transitions

__all__ = ["build", "face_options", "face_seed"]


def _solid(shape):
    if (
        shape is None
        or shape.isNull()
        or len(shape.Solids) != 1
        or len(shape.Faces) != len(shape.Solids[0].Faces)
        or len(shape.Edges) != len(shape.Solids[0].Edges)
        or len(shape.Vertexes) != len(shape.Solids[0].Vertexes)
        or not shape.isValid()
        or not shape.Solids[0].isClosed()
        or shape.Volume <= 0
    ):
        raise ValueError("The edit needs one valid closed solid. Check the target and dimensions")
    return shape.Solids[0]


def _round_walls(body, face):
    height, _ = _wall(face)
    if cylinder_kind(face) not in ("Round", "InsideRound"):
        raise ValueError("Select a straight quarter-round for the radius")
    return _sides(body, face, height)


def radius_source(shape, seed, supports=None):
    """Identify a donor by its two tangent planes as well as its original cylinder."""
    if shape is None or not isinstance(seed, str) or not seed:
        raise ValueError("Select a blend to inherit its radius")
    body = _solid(shape)
    if supports is None:
        face = resolve(body, seed)
        supports = sorted(_encode(key(side)) for side in _round_walls(body, face))
    if (not isinstance(supports, (list, tuple)) or len(supports) != 2
            or not all(isinstance(s, str) and s.startswith("Plane ") for s in supports)):
        raise ValueError("The radius source needs two tangent support planes")
    # Plane keys include the signed position, so moving just one wall must fail.
    sides = [resolve(body, token) for token in supports]
    if abs(sides[0].normalAt(0, 0).dot(sides[1].normalAt(0, 0))) > TOL:
        raise ValueError("Select two independent perpendicular radius supports")
    parts = seed.split()
    if len(parts) != 8 or parts[0] not in ("Round", "InsideRound"):
        raise ValueError("Select a straight quarter-round for the radius")
    radius, *cylinder = map(float, parts[1:])
    if (radius <= TOL or not all(map(isfinite, (radius, *cylinder)))
            or abs(hypot(*cylinder[3:])-1) > TOL):
        raise ValueError("Invalid radius source")
    # Plane normals point out of the solid. A convex arc lies on the
    # material side of both planes, an internal arc on the opposite side.
    # Checking only the magnitude would also accept a reflected cylinder.
    expected = -radius if parts[0] == "Round" else radius
    for side in sides:
        nx, ny, nz, distance = key(side)[1]
        normal = (nx, ny, nz)
        old_distance = sum(a*b for a,b in zip(normal, cylinder))-distance
        slope = sum(a*b for a,b in zip(normal, cylinder[3:]))
        if abs(old_distance-expected) > TOL or abs(slope) > TOL:
            raise ValueError("The saved blend no longer matches its radius supports")

    matches = []
    for i, candidate in enumerate(body.Faces, 1):
        if not isinstance(candidate.Surface, Part.Cylinder) or cylinder_kind(candidate) != parts[0]:
            continue
        try:
            walls = _round_walls(body, candidate)
        except ValueError:
            continue
        if all(any(wall.isSame(side) for wall in walls) for side in sides):
            matches.append((candidate, i))
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous radius source. Select the blend again")
    donor, i = matches[0]
    return donor, face_seed(body, f"Face{i}"), list(supports)


def _replace_round(body, face, args, shapes, q):
    if args["replacement"] != "Round":
        raise ValueError("Unknown blend replacement method")
    if "face2" in args:
        if "radius" in args:
            raise ValueError("Use either an inherited or an explicit radius")
        source = args.get("base") or args["target"]
        same = source == args["target"]
        donor, _, _ = radius_source(body if same else shapes.get(source),
                                    args["face2"], args.get("radius_supports"))
        if same and donor.isSame(face):
            raise ValueError("Select a different blend to inherit its radius")
        # OCCT exposes the fitted radius in millimeters regardless of the part unit.
        radius = f"{donor.Surface.Radius:.17g} mm"
    else:
        if "base" in args or "radius_supports" in args:
            raise ValueError("Select the face supplying the radius")
        radius = args.get("radius", "")
    return detail(body, face, "resize_blend", Inputs({"radius": radius}, q))


def build(op, args, q, frames, shapes):
    """Return an edited copy in part coordinates, leaving the prior feature intact."""
    if op not in DEFAULTS or not isinstance(args, dict):
        raise ValueError("Choose a direct-edit command and target")
    try:
        raw = {**DEFAULTS[op], **args}
        if op in face_rules.OPERATIONS:
            raw = {**face_rules.EXTRAS, "motion": "XYZ" if op == "copy_face" else "Normal", **raw}
            if op == "paste_face" and "angle" not in args:
                raw["angle"] = 0
        target = shapes.get(raw["target"])
        if target is None:
            raise ValueError("Choose a target solid")
        solid = _solid(target.copy())
        values = Inputs(raw, q)
        seeds = raw.get("face", [])
        if not isinstance(seeds, (list, tuple)):
            seeds = [seeds]
        no_face = op in ("optimize_face", "move_edge", "offset_edge")
        if (not seeds and not no_face) or (len(seeds) > 1 and op not in MULTI_FACE):
            raise ValueError("Select the required number of faces")
        if op in face_rules.OPERATIONS:
            values.flag("keep_original")
            primary, linked, _ = face_rules.selected(op, solid, values, frames)
            faces = primary + linked
        else:
            faces = []
            for seed in seeds:
                face = resolve(solid, seed)
                if any(f.isSame(face) for f in faces):
                    raise ValueError("Choose each face only once")
                faces.append(face)
        ref = None
        if (
            op in DUAL_FACE
            and (op != "replace_face" or raw["replacement"] == "Face")
            and (op != "angular_dimension" or raw.get("angle_type") == "From reference")
        ):
            other = raw.get("base") or raw["target"]
            if other not in shapes:
                raise ValueError("Choose a valid reference body")
            same = other == raw["target"]
            reference = solid if same else shapes[other]
            if op == "paste_face" and not same:
                reference = _solid(reference.copy())
            ref = resolve(reference, raw.get("face2"))
            if same and any(ref.isSame(f) for f in faces):
                raise ValueError("Choose distinct moving and fixed faces")
        if op == "optimize_face":
            result = _solid(refine.optimize(solid, values))
        elif op in ("move_edge", "offset_edge"):
            result = _solid(refine.edge_edit(op, solid, values))
        elif op in ("adaptive_shell", "shell_faces"):
            result = _solid(refine.shell(op, solid, faces, values))
        elif op in ("move_face", "pull_face", "offset_region", "copy_face"):
            result = _solid(face_edit.move(solid, primary, linked, op, values, frames))
        elif op == "replace_face":
            result = _solid(face_edit.replace(solid, faces[0], ref, values, frames))
        elif op == "resize_hole":
            result = _solid(face_edit.resize(solid, faces, values))
        elif op == "resize_blend" and len(faces) > 1:
            from .blend_chain import resize

            result = _solid(resize(solid, faces, values.positive("radius")))
        elif op == "delete_face":
            result = _solid(face_edit.delete(solid, faces, values))
        elif op == "radiate_face":
            result = _solid(advanced.radiate(solid, faces[0], values, frames))
        elif op == "edit_cross_section":
            advanced.section(faces)
            result = _solid(
                face_edit.offset_faces(solid, faces, [values.number("distance")] * len(faces))
            )
        elif op == "resize_pattern":
            result = _solid(advanced.resize_pattern(solid, faces, values, frames))
        elif op == "cut_face":
            result = _solid(advanced.cut(solid, faces))
        elif op == "paste_face":
            result = _solid(advanced.paste(solid, faces[0], reference, ref, values, frames))
        elif op == "replace_blend" and "replacement" in raw:
            result = _solid(_replace_round(solid, faces[0], raw, shapes, q))
        elif op in ("resize_chamfer", "replace_blend"):
            # Unmarked native features always mean the original two-setback bevel.
            result = _solid(transitions.transition(solid, faces[0], op, values))
        elif op == "reorder_blends":
            result = _solid(transitions.reorder(solid, faces, values))
        elif op in ("group_faces", "mirror_face", "pattern_face"):
            result = _solid(repeat(op, solid, faces, values, frames))
        elif op == "make_coaxial":
            result = _solid(coaxial(solid, faces[0], ref, values, frames))
        elif op == "linear_dimension":
            result = _solid(driving.linear(solid, faces[0], ref, values, frames))
        elif op == "angular_dimension":
            result = _solid(driving.angular(solid, faces[0], ref, values, frames))
        elif op == "radial_dimension":
            result = _solid(driving.radial(solid, faces[0], values))
        elif op in DUAL_FACE:
            result = _solid(planar_edit(op, solid, faces[0], ref, values, frames))
        else:
            result = _solid(detail(solid, faces[0], op, values))
        # Include the Boolean-operation check. Basic B-rep validity alone
        # does not reject every overlap after a wall moves across a bore.
        try:
            result.check(True)
        except ValueError as exc:
            raise ValueError(
                "A moved wall touches or intersects another face. Reduce the travel or dimension."
            ) from exc
        return result
    except (Part.OCCError, RuntimeError, ArithmeticError, TypeError, IndexError) as exc:
        raise ValueError(
            f"{op} could not preserve the solid. Check neighboring faces and dimensions"
        ) from exc
