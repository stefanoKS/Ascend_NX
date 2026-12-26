"""Evaluate tooling features in local millimetres and return exact assembly geometry."""

from math import pi
import Part

from core.frames import ABS, children
from core.rigid import inverse
from modeling.sections import Inputs, TOL, placed

from .fields import DEFAULTS


class Values(Inputs):
    def nonnegative(self, key):
        value = self.number(key)
        if value < 0:
            raise ValueError(f"Enter a nonnegative {key.replace('_', ' ')}")
        return value

    def select(self, key, choices):
        result = self.raw[key]
        if result not in choices:
            raise ValueError(f"Choose {key} from {', '.join(choices)}")
        return result


def build(op, args, q, frames, shapes):
    if op not in DEFAULTS or not isinstance(args, dict):
        raise ValueError("Choose a mold or strip operation")
    raw = {**DEFAULTS[op], **args}
    v = Values(raw, q)
    refs = {"ABS": ABS, **{"ABS." + k: f for k, f in children(ABS).items()}, **frames}
    try:
        if raw["target"] not in shapes:
            raise ValueError("Select a source in the Work Part")
        source = shapes[raw["target"]]
        if source.isNull() or not source.isValid():
            raise ValueError("Choose valid reference geometry")
        v.flag("keep_original")
        frame = refs.get(raw["plane"])
        if frame is None:
            raise ValueError("Select a valid datum plane or planar face")
        reverse = v.flag("reverse")
        if reverse:
            frame = frame.reversed() if op == "mold_split" else frame.offset((0, 0, 0), (0, 0, pi))
        local = placed(source.copy(), inverse(frame))
        if op == "mold_split":
            from .mold import inserts

            anchor = None
            if raw["origin"]:
                if raw["origin"] not in refs:
                    raise ValueError("Select a valid scale origin")
                anchor = frame.local_point(refs[raw["origin"]].o)
            shape, report = inserts(local, v, anchor)
        else:
            from .strip import layout

            shape, report = layout(local, v)
        if shape.isNull() or not shape.isValid() or not shape.Edges:
            raise ValueError("The tooling result is invalid")
        if shape.Solids and any(not s.isClosed() or s.Volume <= TOL for s in shape.Solids):
            raise ValueError("The tooling result contains invalid solid geometry")
        report["dimensions"] = {
            key: tuple(frame.point(tuple(point)) for point in pair)
            for key, pair in report["dimensions"].items()
        }
        return placed(shape, frame), report
    except (
        Part.OCCError,
        RuntimeError,
        IndexError,
        KeyError,
        ArithmeticError,
        AttributeError,
        TypeError,
    ) as exc:
        message = (
            "Choose a closed solid and a parting plane crossing its interior."
            if op == "mold_split"
            else "Check the flat profile, pitch and tool clearances."
        )
        raise ValueError("Tooling geometry failed. " + message) from exc
