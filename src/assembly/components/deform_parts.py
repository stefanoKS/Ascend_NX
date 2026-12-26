"""Nominal coil histories and occurrence-level dimension controls."""

from math import hypot, pi

from core.design import component, feature, index, part, token, valid_name
from core.display import work_layer
from core.frames import ABS
from assembly.actions import occurrence
from .parts_placement import positions

SPRING = dict(length="46 mm", diameter="16 mm", wire="2 mm", turns=4, left=False)
FIELDS = {
    "cylinder": ("height", "diameter"),
    "block": ("height", "length", "width"),
    "sphere": ("diameter",),
    "cone": ("height", "diameter"),
    "helix": ("pitch", "radius"),
    "tube": ("diameter",),
    "extrude": ("end",),
    "hole": ("diameter",),
}


def mm(value):
    return f"{value:.16g} mm"


def validate(forms, q):
    dims = {key: q.read(forms[key], "length") for key in ("length", "wire", "diameter")}
    turns = q.read(forms["turns"], None)
    if not turns.is_integer() or not 2 <= turns <= 24:
        raise ValueError("Choose a whole number of turns from 2 to 24")
    wire, diameter = dims["wire"], dims["diameter"]
    if wire <= 0 or diameter <= wire or dims["length"] <= 0:
        raise ValueError("Use positive dimensions and a mean diameter larger than the wire")
    # The end cuts are normal to the helical tangent. The projected wire
    # diameter contributes Dwire*cos(helix angle) to the total axial length.
    path_height = dims["length"]
    run = pi * diameter * turns
    for _ in range(16):
        path_height = dims["length"] - wire * run / hypot(path_height, run)
    pitch = path_height / turns
    circumference = pi * diameter
    if pitch * circumference / hypot(pitch, circumference) <= wire * 1.001:
        raise ValueError(
            "Coils would touch. Increase the installed length or reduce the wire diameter."
        )
    return dims, int(turns), path_height


def capture(forms, q):
    dims, turns, _ = validate(forms, q)
    return dict(
        **{key: mm(value) for key, value in dims.items()}, turns=turns, left=bool(forms["left"])
    )


def spring_records(forms, roles, q):
    """Sweep round wire and move the lowest point onto the seating plane."""
    dims, turns, path_height = validate(forms, q)
    records = []

    def add(role, op, label, **args):
        rec = feature(op, label, args, roles.get(role))
        roles[role] = rec["id"]
        records.append(rec)
        return rec["id"]

    helix = add(
        "helix",
        "helix",
        "Coil path",
        axis="ABS.Z",
        pitch=mm(path_height / turns),
        turns=turns,
        radius=mm(dims["diameter"] / 2),
        taper=0,
        left=forms["left"],
    )
    coil = add("coil", "tube", "Wire", guide=helix, diameter=forms["wire"], bore=0, boolean="New")
    add(
        "result",
        "move_body",
        "Seated coil",
        target=coil,
        frame="ABS",
        destination="ABS",
        x=0,
        y=0,
        z=mm((dims["length"] - path_height) / 2),
        rx=0,
        ry=0,
        rz=0,
        copy=False,
    )
    return records


def check_master(part, q):
    spec = part["spring"]
    validate(spec["forms"], q)
    current = index(part["features"])
    for rec in spring_records(spec["forms"], dict(spec["roles"]), q):
        old = current.get(rec["id"], {})
        if old.get("op") != rec["op"] or old.get("args") != rec["args"] or old.get("suppressed"):
            raise ValueError("Edit the spring dimensions in Deformable Component · Edit nominal")


def options(part):
    if part.get("spring"):
        yield part["spring"]["roles"]["helix"], "length", "Seat separation"
        return
    if part["components"] or any(f["op"] in ("linked", "linked_datum") for f in part["features"]):
        return
    for rec in part["features"]:
        if rec.get("suppressed") or rec.get("module_anchor"):
            continue
        for key in FIELDS.get(rec["op"], ()):
            if key in rec["args"]:
                yield rec["id"], key, rec["name"] + " · " + key


def override(records, part, spec, value, q):
    fid, field = spec["feature"], spec["field"]
    if (fid, field) not in {(f, k) for f, k, _ in options(part)}:
        raise ValueError("Choose a current editable size in this part")
    entries = index(records)
    if part.get("spring"):
        master = part["spring"]
        forms = dict(master["forms"], length=mm(value))
        for rec in spring_records(forms, dict(master["roles"]), q):
            entries[rec["id"]]["args"] = rec["args"]
    else:
        rec = entries[fid]
        for limit in rec.get("template_limits", []):
            if limit["field"] == field:
                from modules.schema import checked

                checked(q, limit, mm(value))
        rec["args"][field] = mm(value)


def spring(
    doc, name, forms, *, definition="", lengths=(), frame=ABS, pitch="30 mm", axis="X", fixed=False
):
    """Create a nominal definition or reuse an existing spring at one or more lengths."""
    graph = doc.design
    if definition:
        nominal = graph.get(definition, {}).get("spring")
        if not nominal:
            raise ValueError("Choose a nominal spring")
        label = valid_name(name.strip() or graph[definition]["name"])
    else:
        label = valid_name(name.strip())
        forms = capture({**SPRING, **forms}, doc.result.quantities)
        definition = token("P")
        graph[definition] = p = part(label)
        nominal = p["spring"] = dict(forms=forms, roles={})
        p["features"] = spring_records(forms, nominal["roles"], doc.result.quantities)
    frames = positions(doc, frame=frame, quantity=len(lengths), pitch=pitch, axis=axis)
    siblings = graph[doc.target]["components"]
    first = None
    used = {c["name"] for c in siblings}
    n = 1
    for pose, value in zip(frames, lengths, strict=True):
        while True:
            suffix = f" ({n})"
            n += 1
            title = label[: 100 - len(suffix)] + suffix
            if title not in used:
                break
        used.add(title)
        c = component(definition, title, pose, fixed=fixed)
        if value not in (None, ""):
            c["deformation"] = dict(feature=nominal["roles"]["helix"], field="length", value=value)
        if work_layer(graph) != 1:
            c["layer"] = work_layer(graph)
        siblings.append(c)
        first = first or c["id"]
    return doc.plan_design(graph, first)


def edit_nominal(doc, definition, forms):
    graph = doc.design
    p = graph.get(definition)
    if not p or not p.get("spring"):
        raise ValueError("Choose a nominal spring")
    forms = capture(forms, doc.result.quantities)
    master = p["spring"]
    master["forms"] = forms
    history = index(p["features"])
    for rec in spring_records(forms, dict(master["roles"]), doc.result.quantities):
        history[rec["id"]]["args"] = rec["args"]
    return doc.plan_design(graph, master["roles"]["result"])


def install(doc, cid, value=None, *, feature="", field=""):
    graph = doc.design
    c = occurrence(doc, graph, cid)
    if value is None:
        if not c.pop("deformation", None):
            raise ValueError("Select an occurrence with an installed size")
    else:
        p = graph[c["definition"]]
        if not feature and p.get("spring"):
            feature, field = p["spring"]["roles"]["helix"], "length"
        c["deformation"] = dict(feature=feature, field=field, value=value)
    return doc.plan_design(graph, cid)
