"""Suggest construction methods from reference types, without guessing a solution."""

from core.features import reference_type
from core.options import FIELDS, MODES, WCS_MODES


def suggestions(kind, nodes, picks):
    if not picks:
        return []
    methods = WCS_MODES if kind == "wcs" else MODES[kind]
    candidates = []
    for method, (title, keys) in methods.items():
        if method == "series":
            continue
        slots = {}
        for key in keys.split():
            dtype = FIELDS[key][0]
            if dtype in MODES or dtype == "vector":
                slots[key] = "axis" if dtype == "vector" else dtype
        bound = {}
        for pick in picks:
            match = next(
                (
                    k
                    for k, t in slots.items()
                    if k not in bound and t == reference_type(nodes, pick)
                ),
                None,
            )
            if not match:
                break
            bound[match] = pick
        else:
            candidates.append((len(slots) - len(bound), method, title, bound))
    return sorted(candidates, key=lambda c: c[0])
