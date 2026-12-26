"""Additional exact detail features. Inputs stay untouched throughout regeneration."""

from FreeCAD import Vector
import Part

from core.frames import ABS, children
from direct.seeds import resolve
from modeling.sections import Inputs, TOL
from .fields import DEFAULTS, PANEL
from .profiles import profile
from .solids import divide, offset, panel, solid, split
from .transform import move, pattern, scale

_ABSOLUTE = {"ABS": ABS, **{"ABS." + key: frame for key, frame in children(ABS).items()}}


def _extract(target, values):
    face = values.raw["face"]
    picked = []
    for point in values.points("edges", 3):
        if face:
            raise ValueError("Choose either faces or edges for this extraction")
        vertex = Part.Vertex(point)
        hits = [edge for edge in target.Edges if edge.distToShape(vertex)[0] <= TOL]
        if len(hits) != 1:
            raise ValueError(
                "Missing or ambiguous edge. Pick a point on one edge away from its endpoints"
            )
        picked.append(hits[0])
    if face:
        seeds = face if isinstance(face, (list, tuple)) else [face]
        picked = [resolve(target, seed) for seed in seeds]
    if not picked:
        return target
    for i, item in enumerate(picked):
        if any(item.isSame(other) for other in picked[:i]):
            raise ValueError("Select each item only once")
    return picked[0] if len(picked) == 1 else Part.makeCompound(picked)


def _build(op, raw, q, frames, shapes):
    v = Inputs(raw, q)

    def frame(k):
        ref = raw[k]
        if ref in frames:
            return frames[ref]
        if ref in _ABSOLUTE:
            return _ABSOLUTE[ref]
        raise ValueError(f"Choose a valid {k} reference")

    def shape(ref):
        if ref not in shapes or shapes[ref].isNull() or not shapes[ref].isValid():
            raise ValueError("Select valid geometry earlier in this part's history")
        return shapes[ref].copy()

    if op == "tooling_box":
        from .isolation import selected
        from .stock import tooling_box

        return tooling_box([shape(ref) for ref in selected(raw["targets"])], frame("frame"), v)
    if op == "geometry_pattern":
        refs = raw["targets"]
        if not isinstance(refs, (list, tuple)) or not refs or len(refs) != len(set(refs)):
            raise ValueError("Choose distinct geometry for the pattern")
        return pattern([shape(ref) for ref in refs], frame("axis"), v)
    if op == "thin_extrude":
        return profile(op, None, shape(raw["section"]), frame("plane"), v)
    target = shape(raw["target"])
    if op == "extract_geometry":
        if "extract" in raw:
            from .extraction import OPTIONS, extract
            return extract(target, Inputs(OPTIONS | raw, q),shapes)
        return _extract(target, v)
    if op == "body_pattern":
        return pattern([solid(target)], frame("axis"), v)
    body = solid(target)
    if op in ("offset_emboss", "emboss_body"):
        from .imprint import emboss, stamp

        if op == "emboss_body":
            if raw["target"] == raw["tool"]:
                raise ValueError("Choose separate target and tool bodies")
            return stamp(body, solid(shape(raw["tool"])), v)
        return emboss(body, shape(raw["section"]), frame("plane"), v)
    if op in PANEL:
        from .panel import detail

        section = shape(raw["profile"]) if op == "blended_pocket" and raw["profile"] else None
        return detail(op, body, resolve(body, raw["face"]), v, section)
    if op == "move_body":
        return move(body, v, frame("frame"), frame("destination"))
    if op == "scale_body":
        return scale(body, v.number("factor", None), frame("frame"))
    if op == "split":
        v.flag("retain_tool")
        if raw["tool"]:
            tool = shape(raw["tool"])
        else:
            f = frame("plane")
            tool = panel(body, Vector(*f.o), Vector(*f.z))
        return split(body, tool)
    if op == "offset_body":
        return offset(body, v.number("distance"))
    if op == "divide_face":
        return divide(body, resolve(body, raw["face"]), shape(raw["section"]))
    if op in ("rib", "emboss"):
        return profile(op, body, shape(raw["section"]), frame("plane"), v)
    if op in ("boss", "pocket", "slot_cut", "groove"):
        from .cut_options import build as cut

        return cut(op, body, raw, q, frame, shape)
    raise ValueError(f"Unknown solid feature {op}")


def build(op, args, q, frames, shapes):
    if op=="move_body" and "method" in args:
        from .move_object import build as move_objects
        return move_objects(args,q,frames,shapes)
    if op in ("shell", "draft"):
        from .wall_kernel import build as build_wall

        return build_wall(op, args, q, frames, shapes)
    if op not in DEFAULTS or not isinstance(args, dict):
        raise ValueError("Choose a supported detail operation")
    try:
        result = _build(op, DEFAULTS[op] | args, q, frames, shapes)
        if result.isNull() or not result.isValid():
            raise ValueError("The detail did not produce valid geometry")
        # Separate pattern members may meet or overlap until explicitly united.
        if op not in ("geometry_pattern", "body_pattern", "split"):
            result.check(True)
        else:
            for body in result.Solids:
                if not body.isClosed() or body.Volume <= 0:
                    raise ValueError("Expected closed solid members with positive volume")
        return result
    except (Part.OCCError, RuntimeError, TypeError, IndexError, ArithmeticError) as exc:
        raise ValueError(f"{op} failed. Check dimensions, adjacent faces and supports") from exc
