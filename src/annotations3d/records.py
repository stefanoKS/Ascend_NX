"""Editable occurrence-specific annotations, regenerated after assembly solving."""

from math import degrees, isfinite
import re

import Part

from core.design import ROOT, valid_name, token, index
from core.units import Quantities
from .anchors import anchor, axes, measurement, MEASURES, PAIRS, PLANES

STYLES = ("Workshop", "Inspection", "Compact")
CONTROLS = ("Flatness", "Position", "Parallelism", "Perpendicularity", "Cylindricity", "Runout")
RULES = dict(style="Workshop", precision=3, units="mm", require_tolerance=False)
COMMON = dict(
    target="",
    face="Body",
    plane="Screen",
    flip=False,
    dx=75,
    dy=45,
    view="",
    style="Inherit",
    hidden=False,
)
FIELDS = {
    "annotation_dimension": dict(
        measure="Length X", other="", face2="Body", upper="", lower="", fit=""
    ),
    "inspection_datum": dict(label="A"),
    "feature_control": dict(
        control="Flatness", tolerance="0.05 mm", primary="", secondary="", tertiary=""
    ),
    "annotation_note": dict(text="Inspect {name}"),
    "surface_finish": dict(text="Ra 1.6 µm"),
    "linked_annotation": dict(source="", text="See {source}"),
}
_REFS = ("primary", "secondary", "tertiary")
_ID = re.compile(r"PMI[0-9a-f]{32}")


def _text(value, limit=300):
    if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 for c in value):
        raise ValueError(f"Use at most {limit} printable characters")
    return value


def _rules(raw):
    if not isinstance(raw, dict) or raw.keys() - RULES.keys():
        raise ValueError("Invalid annotation rules")
    r = {**RULES, **raw}
    if (
        r["style"] not in STYLES
        or r["units"] not in ("mm", "in")
        or type(r["require_tolerance"]) is not bool
        or type(r["precision"]) is not int
        or not 0 <= r["precision"] <= 6
    ):
        raise ValueError("Select a style, length unit and 0–6 decimal places")
    return r


def _normalize(item):
    if not isinstance(item, dict) or item.get("kind") not in FIELDS:
        raise ValueError("Choose a supported annotation")
    kind = item["kind"]
    if not _ID.fullmatch(item.get("id", "")):
        raise ValueError("Invalid annotation identity")
    allowed = COMMON.keys() | FIELDS[kind].keys() | {"kind", "id", "name"}
    if item.keys() - allowed:
        raise ValueError("Unsupported annotation properties")
    r = {**COMMON, **FIELDS[kind], **item}
    valid_name(r["name"])
    for key in (
        "face",
        "plane",
        "target",
        "view",
        "style",
        "face2",
        "other",
        "source",
        "label",
        "text",
        "fit",
        *_REFS,
    ):
        if key in r:
            _text(r[key], 4096 if key in ("target", "other") else 300)
    if (
        any(type(r[key]) is not bool for key in ("flip", "hidden"))
        or r["plane"] not in PLANES
        or r["style"] not in ("Inherit", *STYLES)
    ):
        raise ValueError("Choose a valid annotation plane, orientation and style")
    if any(
        type(n) not in (float, int) or not isfinite(n) or abs(n) > 20000 for n in (r["dx"], r["dy"])
    ):
        raise ValueError("Use a finite label offset up to 20000 pixels")
    if "text" in r and not r["text"].strip():
        raise ValueError("Enter the annotation text")
    if kind == "annotation_dimension" and r["measure"] not in MEASURES:
        raise ValueError("Choose a supported measurement")
    if kind == "inspection_datum" and not re.fullmatch("[A-Z][A-Z0-9]{0,3}", r["label"]):
        raise ValueError(
            "Start the inspection label with an uppercase letter and use up to four characters"
        )
    if kind == "feature_control" and r["control"] not in CONTROLS:
        raise ValueError("Select the geometric control")
    return r


def _read(q, value, angular=False):
    raw = q.read(value, "angle" if angular else "length")
    return degrees(raw) if angular else raw


def _format(value, rules, angular=False, signed=False):
    number = value if angular or rules["units"] == "mm" else value / 25.4
    digits = rules["precision"]
    sign = "+" if signed else ""
    result = f"{number:{sign}.{digits}f}"
    # Tiny limits cannot be printed as zero without changing their meaning.
    if signed and float(result) != number:
        return f"{number:+.12g}"
    return result


def _dimension(row, rules, q, a, b, model):
    mode = row["measure"]
    nominal, points = measurement(model, a, mode, b)
    angular = mode == "Angle"
    symbol = {"Diameter": "Ø", "Radius": "R"}.get(mode, "")
    units = "°" if angular else " " + rules["units"]
    text = symbol + _format(nominal, rules, angular) + units
    row.update(value=nominal, points=points)
    if (row["lower"] == "") != (row["upper"] == ""):
        raise ValueError("Set both upper and lower deviations")
    if row["lower"] != "":
        lower, upper = (_read(q, row[k], angular) for k in ("lower", "upper"))
        if lower > upper:
            raise ValueError("Lower deviation exceeds the upper deviation")
        row["limits"] = (lower, upper)
        text += (
            "  "
            + _format(upper, rules, angular, True)
            + " / "
            + _format(lower, rules, angular, True)
        )
    elif rules["require_tolerance"]:
        row["issues"].append("Missing deviations")
    if row["fit"]:
        text += "  " + _text(row["fit"], 24)
    return text


def _control(row, rules, q, a, refs):
    control = row["control"]
    wall = isinstance(a.shape.Surface, Part.Cylinder)
    if control in ("Cylindricity", "Runout") and not wall:
        raise ValueError("Choose a cylindrical feature")
    if control == "Flatness" and wall:
        raise ValueError("Flatness needs a plane")
    if control in ("Flatness", "Cylindricity"):
        if refs:
            raise ValueError("Remove the datum references from this form control")
    elif not refs:
        raise ValueError("Choose a primary datum reference")
    limit = _read(q, row["tolerance"])
    if limit <= 0:
        raise ValueError("Use a positive control tolerance")
    number = limit if rules["units"] == "mm" else limit / 25.4
    row["cells"] = [control, f"{number:.12g} " + rules["units"], *[item["label"] for item in refs]]
    return " | ".join(row["cells"])


def resolve(model, data, q):
    if not isinstance(data, dict) or data.keys() - {"items", "rules"}:
        raise ValueError("Invalid annotation collection")
    rules = model.annotation_rules = _rules(data.get("rules", {}))
    raw = data.get("items", [])
    if not isinstance(raw, list) or len(raw) > 5000:
        raise ValueError("Use at most 5000 annotations")
    records = model.annotations
    labels = set()
    for item in raw:
        r = _normalize(item)
        if r["id"] in records:
            raise ValueError("Duplicate annotation ID")
        if "label" in r:
            if r["label"] in labels:
                raise ValueError("Inspection labels must be unique")
            labels.add(r["label"])
        records[r["id"]] = r
    q = q or Quantities("mm", {})
    views = {v["name"] for v in model.display.get("views", [])}
    cache = {}
    active = set()

    def support(target, face):
        if (target, face) not in cache:
            cache[target, face] = anchor(model, target, face)
        return cache[target, face]

    def visit(uid):
        if uid in active:
            raise ValueError("Circular annotation link")
        if uid not in records:
            return None
        row = records[uid]
        if "issues" in row:
            return row
        if len(active) > 100:
            raise ValueError("Break the long chain of linked annotations")
        active.add(uid)
        kind = row["kind"]
        row.update(issues=[], errors=[], points=[], axes=None, appearance=rules["style"])
        if row["style"] != "Inherit":
            row["appearance"] = row["style"]
            if row["appearance"] != rules["style"]:
                row["issues"].append("Local style differs from the chosen rule")
        if row["view"] and row["view"] not in views:
            row["issues"].append("Model view no longer exists")
        linked = visit(row["source"]) if kind == "linked_annotation" else None
        ids = [row[k] for k in _REFS if row.get(k)]
        refs = [visit(k) for k in ids]
        try:
            a = support(row["target"], row["face"])
            row["points"] = [(a.target, a.point)]
            row["axes"] = axes(a, row["plane"])
            if (
                kind in ("inspection_datum", "feature_control", "surface_finish")
                and a.face_frame is None
            ):
                raise ValueError("Attach this annotation to a face")
            if kind == "annotation_dimension":
                b = None
                if row["measure"] in PAIRS:
                    if not row["other"] or (row["other"], row["face2"]) == (
                        row["target"],
                        row["face"],
                    ):
                        raise ValueError("Choose a distinct second reference")
                    b = support(row["other"], row["face2"])
                row["text"] = _dimension(row, rules, q, a, b, model)
            elif kind == "inspection_datum":
                row["text"] = row["label"]
            elif kind == "feature_control":
                if len(set(ids)) != len(ids) or ids != [row[k] for k in _REFS[: len(ids)]]:
                    raise ValueError("Use distinct datum references in sequence")
                if any(not r or r["kind"] != "inspection_datum" or r["errors"] for r in refs):
                    raise ValueError("Inspection datum is missing or detached")
                row["text"] = _control(row, rules, q, a, refs)
            else:
                if kind == "linked_annotation" and (not linked or linked["errors"]):
                    raise ValueError("Linked annotation is missing or detached")
                path, _, fid = a.target.partition("@")
                content = dict(name=model.at(path).outputs[fid]["name"], path=model.label(path))
                if linked:
                    content["source"] = linked["text"]
                    if "{source}" not in row["text"]:
                        raise ValueError("Include {source} for the linked value")
                text = re.sub(
                    r"\{(source|name|path)\}",
                    lambda match: content.get(match[1], match[0]),
                    row["text"],
                )
                if len(text) > 600:
                    raise ValueError("Shorten linked text to 600 characters")
                row["text"] = text
        except (ValueError, Part.OCCError, RuntimeError, ArithmeticError) as exc:
            row["errors"].append(str(exc))
            row["issues"].append(str(exc))
            row["text"] = "Detached · " + row["name"]
        active.remove(uid)
        return row

    for uid in records:
        visit(uid)


def issues(model):
    return [r["name"] + " · " + msg for r in model.annotations.values() for msg in r["issues"]]


def plan(doc, kind, name, uid=None, **fields):
    design = doc.design
    items = design[ROOT].setdefault("annotations", {}).setdefault("items", [])
    if uid is not None:
        old = index(items).get(uid)
        if old is None or old["kind"] != kind:
            raise ValueError("Select an annotation of the same kind")
        rec = {**old, **fields, "name": name.strip()}
        items[items.index(old)] = rec
    else:
        uid = token("PMI")
        items.append(dict(fields, id=uid, kind=kind, name=name.strip()))
    c = doc.plan_design(design, uid)
    row = c.model.annotations[uid]
    if row["errors"]:
        raise ValueError(row["errors"][0])
    if row["view"] and not any(v["name"] == row["view"] for v in c.model.display.get("views", [])):
        raise ValueError("Choose an existing model view")
    return c


def manage(doc, uid, action):
    design = doc.design
    items = design[ROOT].get("annotations", {}).get("items", [])
    item = index(items).get(uid)
    if not item:
        raise ValueError("Choose an annotation")
    if action == "Delete":
        items.remove(item)
    elif action in ("Show", "Hide"):
        item["hidden"] = action == "Hide"
    else:
        raise ValueError("Select Show, Hide or Delete")
    return doc.plan_design(design, uid if action != "Delete" else "")


def rules(doc, clear_overrides=False, **updates):
    design = doc.design
    data = design[ROOT].setdefault("annotations", {})
    data["rules"] = {**data.get("rules", {}), **updates}
    if clear_overrides:
        for item in data.get("items", []):
            item.pop("style", None)
    return doc.plan_design(design)
