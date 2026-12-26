"""History adapter. Display-only thread wires never enter the manufacturing solid."""

import FreeCAD  # noqa: F401  Register the bundled Part module.
import Part

from core.frames import ABS, children
from detailing.solids import solid
from modeling.sections import Inputs
from .fields import DEFAULTS
from .finishing import blend, draft_body
from .threads import on_wall, pilot
from .hole_options import advanced

_ABSOLUTE = {"ABS." + k: f for k, f in children(ABS).items()}


def _inputs(op, args, q, frames, shapes):
    if op not in DEFAULTS or not isinstance(args, dict):
        raise ValueError("Choose a machining feature")
    raw = DEFAULTS[op] | args
    source = shapes.get(raw["target"])
    if source is None:
        raise ValueError("Choose a target solid")
    plane = None
    if "plane" in raw:
        plane = frames.get(raw["plane"], _ABSOLUTE.get(raw["plane"]))
        if plane is None:
            raise ValueError("Select a valid support or parting plane")
    return solid(source.copy()), Inputs(raw, q), plane


def symbolic_curve(op, args, q, frames, shapes):
    """Return the symbolic helix in part coordinates, or None for a modeled feature."""
    if op not in ("thread", "threaded_hole") or args.get("representation") != "Symbolic":
        return None
    if op == "threaded_hole" and advanced(op, args):
        from .hole_cut import drill

        return drill(op, args, q, frames, shapes, symbols=True)
    body, v, plane = _inputs(op, args, q, frames, shapes)
    spec = on_wall(body, v) if op == "thread" else pilot(body, v, plane, display=True)[1]
    return spec.curve()


def build(op, args, q, frames, shapes):
    try:
        if op in ("hole", "threaded_hole") and advanced(op, args):
            from .hole_cut import drill

            return drill(op, args, q, frames, shapes)
        if op == "hole":
            from modeling.kernel import build as standard

            return standard(op, args, q, frames, shapes)
        body, v, plane = _inputs(op, args, q, frames, shapes)
        if op == "face_blend":
            result = blend(body, v)
        elif op == "draft_body":
            result = draft_body(body, v, plane)
        else:
            if op == "threaded_hole":
                body, spec = pilot(body, v, plane)
            else:
                spec = on_wall(body, v)
            symbolic = v.raw["representation"] == "Symbolic"
            result = spec.machine(body, symbolic)
            if not symbolic:
                return result  # machine() also performs the strict Boolean check.
        result.check(True)
        return result
    except (Part.OCCError, RuntimeError, ArithmeticError, TypeError, IndexError) as exc:
        raise ValueError(
            f"{op} could not preserve a closed solid. Check dimensions and neighboring faces."
        ) from exc
