"""Compare evaluated board geometry while keeping unrelated native formulas."""

from copy import deepcopy
from math import hypot

from .fields import ROWS
from .idf import native


def _loop(path):
    if len(path) == 2 and path[1][2] == 360:
        (x, y, _), (u, v, _) = path
        return (round(x, 6), round(y, 6), round(hypot(x - u, y - v), 6))
    # Normalize the start vertex but retain winding and arc direction.
    points = [tuple(round(n, 6) for n in (a[0], a[1], b[2])) for a, b in zip(path, path[1:])]
    j = points.index(min(points))
    return tuple(points[j:] + points[:j])


def _key(value):
    if isinstance(value, list):
        return tuple(_key(item) for item in value)
    if isinstance(value, dict):
        return tuple(
            (key, tuple(_loop(p) for p in data) if key == "outline" else _key(data))
            for key, data in sorted(value.items())
        )
    return round(value, 6) if isinstance(value, float) else value


def _description(part):
    return f"{part['package']} / {part['part']} · {part['side']} ({part['x']:.6g}, {part['y']:.6g}) · {part['angle']:.6g}°"


def _different(a, b):
    return [k for k in a if _key({k: a[k]}) != _key({k: b[k]})]


def changes(old, new):
    """Return a checklist with stable scopes. Mechanical ownership protects local edits."""
    result = []

    def add(scope, title, summary, protected):
        result.append(dict(scope=scope, title=title, summary=summary, protected=protected))

    boundary = _different({k: old[k] for k in ("owner", "outline")}, new)
    if boundary:
        add(
            "outline",
            "Board boundary",
            ", ".join(boundary) + f" → {new['owner']} · {len(new['outline'])} loops",
            old["owner"] == "MCAD",
        )
    if _key(old["thickness"]) != _key(new["thickness"]):
        add(
            "thickness",
            "Thickness",
            f"{old['thickness']:.6g} → {new['thickness']:.6g} mm",
            old["owner"] == "MCAD",
        )
    for key, title in (("holes", "Drilled holes"), ("keepouts", "Placement keep-outs")):
        if _key(old[key]) != _key(new[key]):
            protected = any(rec["owner"] == "MCAD" for rec in old[key])
            detail = [
                f"{i} " + ", ".join(_different(a, b))
                for i, (a, b) in enumerate(zip(old[key], new[key]), 1)
                if _key(a) != _key(b)
            ]
            summary = f"{len(old[key])} → {len(new[key])} entries"
            add(key, title, " · ".join([summary, *detail[:5]]), protected)
    before = {c["ref"]: c for c in old["components"]}
    after = {c["ref"]: c for c in new["components"]}
    for ref in sorted(set(before) | set(after)):
        a, b = before.get(ref), after.get(ref)
        if _key(a) == _key(b):
            continue
        if a is None:
            text = "Add " + _description(b)
        elif b is None:
            text = "Remove " + _description(a)
        else:
            keys = _different(a, b)
            text = ", ".join(keys) + " → " + _description(b)
        add("part:" + ref, ref, text, bool(a and a["status"] == "MCAD"))
    return result


def merge(inputs, current, incoming, selected):
    available = {r["scope"] for r in changes(current, incoming) if not r["protected"]}
    keys = set(selected)
    if not keys or not keys <= available:
        raise ValueError("Select one or more available changes. MCAD entries are protected.")
    data = deepcopy(inputs)
    new = native(incoming)
    for key in ("thickness", "holes", "keepouts"):
        if key in keys:
            data[key] = new[key]
    if "outline" in keys:
        data.update(mode="Outline", section="", outline=new["outline"], owner=new["owner"])
    incoming_parts = {item["ref"]: item for item in new["components"]}
    reference = {item["ref"]: item for item in current["components"]}
    updates = {item["ref"]: item for item in incoming["components"]}
    components = []
    for item in data["components"]:
        ref = item.get("ref", ROWS["components"]["ref"]).strip()
        if "part:" + ref not in keys:
            components.append(item)
        elif ref in incoming_parts:
            # Moving a package should not erase its native height, size or stand-off expressions.
            revised = incoming_parts.pop(ref)
            for field in _different(reference[ref], updates[ref]):
                if field == "outline":
                    item.pop("length", None)
                    item.pop("width", None)
                item[field] = revised[field]
            components.append(item)
    components.extend(item for ref, item in incoming_parts.items() if "part:" + ref in keys)
    data["components"] = components
    return data
