"""Collect only typed sketch inputs into a private candidate expression table."""

from copy import deepcopy
from core.dimension_inputs import assign
from core.feature_inputs import SKETCH_OFFSETS, SKETCH_ROTATIONS
from .geometry import ELEMENTS


def dimension(key):
    if key in ("rotation", "start", "end", "angle", "sweep", *SKETCH_ROTATIONS):
        return "angle"
    if key in ("weight", "sides", "count", "fraction"):
        return "scalar"
    return "length"


def _element(entry, params):
    kind = entry["type"]
    if kind in ("corner", "pattern"):
        options = entry["options"]
        for field in ("dx", "dy", "size", "angle", "count"):
            if field in options:
                options[field] = assign(params, options[field], dimension(field))
        return
    # The turn is panel-only metadata for a picked arc crossing its zero.
    turns = entry.pop("_turns", {})
    for field in ELEMENTS.get(kind, {}):
        if field not in entry or field == "closed":
            continue
        if field == "points":
            entry[field] = [[assign(params, x, "length") for x in p] for p in entry[field]]
            continue
        raw = entry[field]
        value = assign(params, raw, dimension(field))
        if field in turns and turns[field][0] == raw:
            value = f"({value}) {turns[field][1]:+d} deg"
        entry[field] = value


def normalize(args, parameters):
    """Return an independent feature payload. A failed collection publishes no names.

    The caller owns the candidate parameters. Collect the entire set before
    constructing Quantities so values can refer to later fields in the sketch.
    """
    clean = deepcopy(args)
    table = parameters.copy()
    for k in (*SKETCH_OFFSETS, *SKETCH_ROTATIONS):
        if k in clean:
            clean[k] = assign(table, clean[k], dimension(k))
    for i, entry in enumerate(clean.get("elements", ()), 1):
        try:
            _element(entry, table)
        except ValueError as exc:
            raise ValueError(f"Sketch element {i} · {exc}") from exc
    for i, record in enumerate(clean.get("dimensions", ()), 1):
        if record.get("reference"):
            record.pop("value", None)
        elif "value" in record:
            try:
                record["value"] = assign(table, record["value"], dimension(record["type"]))
            except ValueError as exc:
                raise ValueError(f"D{i} · {exc}") from exc
    parameters.update(table)
    return clean


def locked(stages, parameters):
    """Collect a chain of incomplete picks without publishing any parameter."""
    table = parameters.copy()
    clean = []
    for stage in stages:
        clean.append({k: assign(table, value, dimension(k)) for k, value in stage.items()})
    return clean, table


def keep_bindings(solved, original, normalized):
    """Restore the editable declaration text on dimensions a grip left unchanged."""
    result = deepcopy(solved)
    for entry, raw, clean in zip(result, original, normalized):
        if "link" in raw:
            continue
        for k, old in raw.items():
            if k == "_turns":
                entry[k] = deepcopy(old)
            elif k == "points":
                for j, p in enumerate(old):
                    for i, text in enumerate(p):
                        if entry[k][j][i] == clean[k][j][i]:
                            entry[k][j][i] = text
            elif k in entry and entry[k] == clean.get(k):
                entry[k] = deepcopy(old)
    return result
