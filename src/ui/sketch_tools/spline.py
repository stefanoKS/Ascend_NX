"""Explicit, unambiguous continuity choices for picked and typed sketch splines."""

from math import dist

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox

from core.units import Quantities
from sketching.geometry import point, refs, resolved
from .menus import method_icon


ORDERS = (
    ("coincident", "G0 · Position"),
    ("smooth", "G1 · Tangent"),
    ("curvature", "G2 · Curvature"),
    ("curvature_rate", "G3 · Curvature rate"),
)


def order_box(name):
    box = QComboBox()
    box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    box.setAccessibleName(name + " continuity")
    box.setToolTip(
        f"{name} continuity. Pick a unique endpoint on an existing open curve, "
        "or choose Free to draw independently."
    )
    box.setProperty("continuityChoice", True)
    box.addItem(method_icon("free"), name + " · Free", "")
    for kind, label in ORDERS:
        box.addItem(method_icon(kind), f"{name} · {label}", kind)
    return box


def requested_joins(t, entry, drivers=()):
    if entry["type"] not in ("spline", "pole_spline") or t.current is not None or not t.live:
        return []
    kinds = [box.currentData() for box in t.live.orders]
    if not any(kinds):
        return []
    if entry.get("closed"):
        raise ValueError("A closed spline has no free ends. Use Free at both ends or End open.")
    args = t.inputs()
    args["elements"].append(entry)
    args["dimensions"].extend(drivers)
    clean, params = t.candidate(args)
    points = resolved(clean["elements"][-1], Quantities(t.d.units, params))["points"]
    local = t.rules.local()
    available = [k for k, roles in refs(local).items() if "end" in roles]
    result = []
    for i, kind in enumerate(kinds):
        if not kind:
            continue
        target = points[-1] if i else points[0]
        matches = [ref for ref in available if dist(target, point(local, ref)) <= 1e-7]
        if len(matches) != 1:
            end = "end" if i else "start"
            raise ValueError(
                f"Pick a unique existing endpoint for the spline {end}, "
                "or choose Free and select named references in Constraints."
            )
        key = f"{len(args['elements'])}.p{len(points) if i else 1}"
        result.append(dict(type=kind, refs=[key, matches[0]]))
    args["relations"].extend(result)
    # Leave the picks intact if the shape lacks the requested freedom.
    t.plan_sketch(args)
    return result
