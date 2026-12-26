"""Direct editing of one solid using exact OCCT face offsets and defeaturing."""

from . import face_edit, face_rules, driving
import Part

from modeling.sections import Inputs
from .details import detail
from .fields import DEFAULTS, DUAL_FACE, MULTI_FACE
from .planes import planar_edit
from .reuse import coaxial, repeat
from .seeds import face_options, face_seed, resolve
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
        elif op in ("resize_chamfer", "replace_blend"):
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
