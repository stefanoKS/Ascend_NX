"""Local, explicitly sized part families made from ordinary editable features.

Rows belong to definitions, so assembly cloning and native insertion remap their
feature IDs with the other references. Sizes are captured in millimetres. No
vendor dimensions, tolerance classes or load ratings are implied.
"""

from dataclasses import dataclass
from math import sqrt

from core.design import feature, index, part, token, valid_name


@dataclass(frozen=True)
class Family:
    label: str
    fields: tuple
    presets: tuple
    note: str
    provisional: bool = False


FAMILIES = {
    "hex_bolt": Family(
        "Hex bolt",
        ("diameter", "length", "flats", "head_height"),
        ((4, 16, 7, 3), (6, 24, 11, 4), (8, 40, 14, 6)),
        "Plain shank extends along −Z. The underside of the head seats at the origin.",
    ),
    "hex_nut": Family(
        "Hex nut",
        ("bore", "flats", "thickness"),
        ((4.2, 7, 3), (6.2, 11, 5), (8.2, 14, 6)),
        "Plain bore. The seating face starts at the origin and the nut extends along +Z.",
    ),
    "washer": Family(
        "Flat washer",
        ("bore", "diameter", "thickness"),
        ((4.5, 9, 1), (6.5, 13, 1.5), (8.5, 18, 2)),
        "The bore is centered at the origin. Thickness extends along +Z.",
    ),
    "round": Family(
        "Round stock",
        ("diameter", "length"),
        ((6, 40), (12, 80), (24, 120)),
        "Length extends along +Z from the center of the round end.",
    ),
    "rectangular": Family(
        "Rectangular stock",
        ("length", "width", "height"),
        ((40, 20, 6), (80, 40, 10), (120, 60, 16)),
        "Length, width and height extend from one corner along +X, +Y and +Z.",
    ),
    "box_proxy": Family(
        "Box placeholder",
        ("length", "width", "height"),
        ((20, 10, 8), (40, 30, 20), (80, 40, 30)),
        "Editable envelope extending from the insertion corner along +X, +Y and +Z.",
        True,
    ),
    "round_proxy": Family(
        "Cylinder placeholder",
        ("diameter", "length"),
        ((8, 12), (20, 40), (40, 60)),
        "Editable envelope extending along +Z from the center of one end.",
        True,
    ),
    "sphere_proxy": Family(
        "Sphere placeholder",
        ("diameter",),
        ((12,), (24,), (48,)),
        "Editable envelope centered at the insertion point.",
        True,
    ),
}


def mm(value):
    return f"{value:.13g} mm"


def preset(kind, row=1):
    spec = FAMILIES[kind]
    return dict(zip(spec.fields, map(mm, spec.presets[row]), strict=True))


def sizes(q, kind, forms):
    """Resolve input units once, including part-unit numbers and named expressions."""
    spec = FAMILIES.get(kind)
    if not spec or not isinstance(forms, dict) or forms.keys() != set(spec.fields):
        raise ValueError("Choose a family and supply each size in its table")
    values = {}
    for key in spec.fields:
        try:
            value = q.read(forms[key], "length")
            if value < 1e-5:
                raise ValueError("Enter a positive size of at least 0.00001 mm")
        except (ValueError, TypeError) as exc:
            raise ValueError(f"{key.replace('_', ' ').title()} · {exc}") from exc
        values[key] = float(f"{value:.13g}")
    if kind == "hex_bolt" and values["flats"] <= values["diameter"]:
        raise ValueError("Width across flats must exceed shank diameter")
    if "bore" in values and values["bore"] >= values.get("flats", values.get("diameter")):
        raise ValueError("Bore must be smaller than the outside width")
    return values


def title(kind, values):
    return (
        FAMILIES[kind].label
        + " · "
        + " × ".join(f"{values[k]:.7g}" for k in FAMILIES[kind].fields)
        + " mm"
    )


def _history(kind, values, roles):
    """Reproduce role-based inputs without replacing IDs or user presentation attributes."""
    records = []
    v = {k: mm(n) for k, n in values.items()}

    def add(role, op, label, **args):
        rec = feature(op, label, dict(plane="ABS.XY", **args), roles.get(role))
        roles[role] = rec["id"]
        records.append(rec)
        return rec["id"]

    if kind in ("rectangular", "box_proxy"):
        add("stock", "block", "Block", x=0, y=0, z=0, **v)
    elif kind in ("round", "round_proxy"):
        add(
            "stock",
            "cylinder",
            "Cylinder",
            x=0,
            y=0,
            z=0,
            diameter=v["diameter"],
            height=v["length"],
        )
    elif kind == "sphere_proxy":
        add("stock", "sphere", "Sphere", x=0, y=0, z=0, **v)
    else:
        target = ""
        if kind == "hex_bolt":
            target = add(
                "shank",
                "cylinder",
                "Shank",
                x=0,
                y=0,
                z=mm(-values["length"]),
                diameter=v["diameter"],
                height=v["length"],
            )
        if "flats" in v:
            outline = dict(
                type="polygon", x=0, y=0, sides=6, rotation=0, radius=mm(values["flats"] / sqrt(3))
            )
        else:
            outline = dict(type="circle", x=0, y=0, diameter=v["diameter"])
        sections = [outline]
        if "bore" in v:
            sections.append(dict(type="circle", x=0, y=0, diameter=v["bore"]))
        profile = add(
            "outline", "sketch", "Head outline" if target else "Profile", elements=sections
        )
        add(
            "extrusion",
            "extrude",
            "Hex head" if target else "Thickness",
            section=profile,
            start=0,
            end=v["head_height" if target else "thickness"],
            output="Solid",
            boolean="Unite" if target else "New",
            target=target,
        )
    return records


def _new(graph, kind, values, name=""):
    pid = token("P")
    roles = {}
    p = part(valid_name(name.strip() or title(kind, values)))
    p["features"] = _history(kind, values, roles)
    p["family"] = dict(kind=kind, sizes=values, roles=roles, provisional=FAMILIES[kind].provisional)
    if FAMILIES[kind].provisional:
        p["features"][-1]["color"] = [0.91, 0.65, 0.32]
    graph[pid] = p
    return pid


def _check_row(p):
    row = p["family"]
    records = index(p["features"])
    for rec in _history(row["kind"], row["sizes"], dict(row["roles"])):
        actual = records.get(rec["id"], {})
        if (
            actual.get("op") != rec["op"]
            or actual.get("args") != rec["args"]
            or actual.get("suppressed")
        ):
            raise ValueError(
                p["name"] + " · Family features were edited separately. "
                "Reuse the existing part or create a new size."
            )


def member(graph, kind, values):
    """Use one matching unmodified row. Ambiguous copies require explicit selection."""
    found = []
    for pid, p in graph.items():
        row = p.get("family", {})
        if row.get("kind") != kind or row.get("sizes") != values:
            continue
        if p["components"] or len(p["features"]) != len(row["roles"]):
            continue
        try:
            _check_row(p)
        except ValueError:
            continue
        found.append(pid)
    if len(found) > 1:
        raise ValueError(
            "Multiple members have this size. Choose an existing project part by name."
        )
    return found[0] if found else _new(graph, kind, values)


def table(doc, kind, rows):
    """Plan changed or new rows (definition ID or blank, name, sizes) as one edit.

    Omitting a definition leaves it untouched. Renaming an existing row preserves
    occurrence labels. A new row can be placed later, including in another assembly.
    """
    if kind not in FAMILIES or not rows:
        raise ValueError("Add or edit a family row")
    graph = doc.design
    changed = []
    renamed = set()
    for i, (pid, name, forms) in enumerate(rows, 1):
        label = name.strip() or f"Change {i}"
        try:
            values = sizes(doc.result.quantities, kind, forms)
            if pid:
                p = graph.get(pid)
                if not p or p.get("family", {}).get("kind") != kind or pid in changed:
                    raise ValueError("Choose a distinct member of this family")
                _check_row(p)
                row = p["family"]
                if name == title(kind, row["sizes"]):
                    name = ""
                replacement = valid_name(name.strip() or title(kind, values))
                if replacement != p["name"]:
                    renamed.add(pid)
                    p["name"] = replacement
                records = index(p["features"])
                for rec in _history(kind, values, row["roles"]):
                    records[rec["id"]]["args"] = rec["args"]
                row["sizes"] = values
            else:
                pid = _new(graph, kind, values, name)
                renamed.add(pid)
            changed.append(pid)
        except ValueError as exc:
            raise ValueError(f"{label} · {exc}") from exc
    # Compare final names so a batch may legitimately exchange two labels.
    names = {}
    for pid, p in graph.items():
        key = p["name"].casefold()
        if key in names and (pid in renamed or names[key] in renamed):
            raise ValueError(f"{p['name']} · Choose a distinct part name")
        names[key] = pid
    return doc.plan_design(graph, changed[0])
