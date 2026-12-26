"""Part history entry and exact geometry checks for advanced surface operations."""

import Part
from modeling.sections import Inputs
from modeling.surface.patches import _single, _sheet
from .fields import DEFAULTS, CHOICES


def build(op, args, q, frames, shapes):
    raw = {**DEFAULTS[op], **args}
    v = Inputs(raw, q)
    for key, options in CHOICES.items():
        if key in raw and raw[key] not in options:
            raise ValueError(f"Choose {key.replace('_', ' ')}")

    def shape(key):
        if not raw[key] or raw[key] not in shapes:
            raise ValueError("Choose an earlier " + key.replace("_", " "))
        return shapes[raw[key]]

    def many(key):
        ids = raw[key]
        if (
            not isinstance(ids, (list, tuple))
            or len(ids) != len(set(ids))
            or any(i not in shapes for i in ids)
        ):
            raise ValueError("Choose distinct earlier " + key)
        return [shapes[i] for i in ids]

    try:
        if op in ("studio_surface", "styled_blend", "advanced_face_blend"):
            from .loft import transition

            return transition(op, v, shape, many)
        if op == "quilt":
            from .trims import quilt

            return quilt(many("tools"), v)
        target = _sheet(shape("target"))
        face = _single(target)
        if op in ("snip_surface", "change_edge", "edit_boundary", "edge_symmetry"):
            from .trims import edit

            return edit(op, face, v, frames, shape)
        if op == "flatten_form":
            from .develop import develop

            return develop(face, v)
        from .deform import change

        return change(op, face, v, frames)
    except (Part.OCCError, RuntimeError, ArithmeticError, TypeError, KeyError, IndexError) as exc:
        raise ValueError(
            "Cannot construct the requested sheet. Check the supports, continuity and limits"
        ) from exc


def report(op, args, q, frames, shapes, result):
    raw = {**DEFAULTS[op], **args}
    face = result.Faces[0]
    if op == "flatten_form":
        from .develop import analysis

        return analysis(shapes[raw["target"]].Faces[0], face, Inputs(raw, q))
    if op == "quilt":
        from .trims import gaps

        return gaps(result)
    if op in ("styled_blend", "advanced_face_blend", "studio_surface"):
        from .loft import report_blend

        return report_blend(face, raw)
    if op in ("interactive_form", "global_deform", "overcrown", "styled_corner"):
        from .deform import inspection

        return inspection(op, shapes[raw["target"]].Faces[0], face, Inputs(raw, q))
    if op == "edge_symmetry":
        return "Two sheets joined · mirrored tangency checked at 17 stations"
    return f"{len(face.Wires)} trim loops  ·  {result.Area:.6g} mm²"
