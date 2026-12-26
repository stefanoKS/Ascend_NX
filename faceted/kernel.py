"""Evaluate a faceted or measured feature and return its transient report."""

import Part

from core.frames import ABS, children
from modeling.sections import Inputs
from .fields import DEFAULTS, MESH_OPS

_ABS = {"ABS": ABS, **{"ABS." + key: f for key, f in children(ABS).items()}}


def build(op, args, q, frames, shapes):
    if op not in DEFAULTS or not isinstance(args, dict):
        raise ValueError("Choose a supported measured geometry operation")
    raw = DEFAULTS[op] | args
    v = Inputs(raw, q)

    def frame(key):
        uid = raw[key]
        if uid in frames:
            return frames[uid]
        if uid in _ABS:
            return _ABS[uid]
        raise ValueError(f"Missing {key} reference")

    def shape(key):
        if raw[key] not in shapes:
            raise ValueError("Select the source geometry")
        return shapes[raw[key]]

    try:
        if op in MESH_OPS:
            from .fields_eval import build as field

            return field(op, v, frame("frame"))
        if op == "mesh_repair":
            from .repair import repair

            return repair(shape("target") if raw["target"] else None, v)
        if op == "subdivision_shape":
            from .structures import subdivision

            return subdivision(frame("frame"), v)
        if op == "lattice":
            from .structures import lattice

            return lattice(shape("target"), frame("frame"), v)
        from .scans import cloud, fit

        if op == "point_cloud":
            return cloud(v, frame("frame"), frame("plane"))
        return fit(op, shape("source"), frame("frame"), v)
    except (RuntimeError, TypeError, KeyError, IndexError, ArithmeticError, Part.OCCError) as exc:
        raise ValueError(f"Geometry evaluation failed. {exc}") from exc
