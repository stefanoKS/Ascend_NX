"""Exact work-part geometry for wall features, including older single-face records."""

import Part
from core.frames import ABS, children
from core.geometry_datums import face_by_token
from modeling.sections import Inputs
from .solids import solid
from .wall_fields import DEFAULTS, MAX_OVERRIDES


def face_list(data):
    faces = data["face"]
    if isinstance(faces, str):
        return [faces] if faces else []
    if not isinstance(faces, (list, tuple)):
        raise ValueError("Choose a set of faces")
    return list(faces)


def _faces(body, keys):
    result = []
    for seed in keys:
        if not isinstance(seed, str) or not seed.strip():
            raise ValueError("Choose a face on the target solid")
        face = face_by_token(body, seed)
        if any(face.isSame(f) for f in result):
            raise ValueError("Choose each face only once")
        result.append(face)
    return result


def _build(op, args, q, frames, shapes):
    raw = {**DEFAULTS[op], **args}
    if "face" not in args and (raw.get("closed") or raw.get("all_walls")):
        raw["face"] = []
    if raw["target"] not in shapes:
        raise ValueError("Choose a solid in the Work Part")
    body = solid(shapes[raw["target"]].copy())
    data = Inputs(raw, q)
    available = {"ABS": ABS, **{"ABS." + k: v for k, v in children(ABS).items()}, **frames}
    rows = raw["overrides"]
    if (
        not isinstance(rows, list)
        or len(rows) > MAX_OVERRIDES
        or not all(isinstance(r, dict) and "face" in r for r in rows)
    ):
        raise ValueError(f"Choose up to {MAX_OVERRIDES} individual wall settings")
    custom = list(zip(_faces(body, [r["face"] for r in rows]), [Inputs(r, q) for r in rows]))
    faces = _faces(body, face_list(raw))
    if op == "shell":
        from .wall_shell import shell

        return shell(body, faces, data, custom)
    from .wall_draft import draft

    return draft(body, faces, data, custom, available)


def build(op, args, q, frames, shapes):
    if op not in DEFAULTS or not isinstance(args, dict):
        raise ValueError("Choose Draft Faces or Shell")
    try:
        result = solid(_build(op, args, q, frames, shapes))
        result.check(True)
        return result
    except (Part.OCCError, RuntimeError, TypeError, KeyError, ArithmeticError, IndexError) as exc:
        message = (
            "The wall offsets intersect or collapse. Reduce thickness or change openings."
            if op == "shell"
            else "The taper crosses a neighboring face. Check angles and the stationary section."
        )
        raise ValueError(message) from exc
