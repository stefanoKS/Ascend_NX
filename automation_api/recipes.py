"""Data-only command sequences with typed references and isolated expressions."""

import json
from copy import deepcopy
from math import isfinite
from pathlib import Path
import re

from assembly.links import member_kind
from core.design import ROOT, index, token, valid_name
from core.features import MODES, FIELDS, fields as datum_fields, key as datum_key
from core.history import FRAME_KEYS, REFERENCES
from core.units import Quantities
from modeling.fields import DEFAULTS
from modules.schema import DIMENSIONS, arguments, assign, fields
from sketching.geometry import ANGLES, ELEMENTS


FORMAT = "GPT_NX/Commands/1"
MAX_BYTES = 2 * 1024 * 1024
OPERATIONS = tuple(DIMENSIONS)
EXTRA = {
    "direction",
    "limit",
    "limit_offset",
    "end_plane",
    "horizontal",
    "origin",
    "flip_normal",
    "position",
    "dimensions",
    "relations",
    "keep_inputs",
    "retain_tool",
    "reverse",
    "copy",
    "start_ref",
    "end_ref",
    "frame",
}
IDENTIFIER = re.compile(r"\b[^\W\d]\w*\b")
KINDS = {"csys", "point", "axis", "plane", "solid", "curve", "sheet", "points"}


def _content(value, depth=0):
    if depth > 20:
        raise ValueError("Command input nesting is too deep")
    if isinstance(value, dict):
        for key, item in value.items():
            if (
                not isinstance(key, str)
                or len(key) > 128
                or key.lower() in ("script", "python", "exec", "code", "brep")
            ):
                raise ValueError("Unexpected command field")
            _content(item, depth + 1)
    elif isinstance(value, list):
        if len(value) > 4096:
            raise ValueError("Oversized input list")
        for item in value:
            _content(item, depth + 1)
    elif isinstance(value, str):
        if len(value) > 1024:
            raise ValueError("Oversized command value")
    elif type(value) in (float, int):
        if not -1e15 <= value <= 1e15 or not isfinite(value):
            raise ValueError("Use finite numbers within ±1e15")
    elif value is not None and type(value) is not bool:
        raise ValueError("Use ordinary JSON values")


def _references(data):
    """Yield the containers of typed references so rebinding cannot rewrite other strings."""
    for node in data["datums"].values():
        for item in datum_fields(node["kind"], node["mode"]):
            field = datum_key(item)
            kind = FIELDS[item][0]
            if kind in MODES or kind == "vector" and isinstance(node.get(field), str):
                yield node, field
        for motion in node.get("motions", []):
            if not motion["axis"].startswith("self."):
                yield motion, "axis"
    for rec in data["features"]:
        args = rec["args"]
        for field in REFERENCES + FRAME_KEYS:
            if isinstance(args.get(field), str) and args[field]:
                yield args, field


def _external(data):
    own = set(data["datums"]) | set(index(data["features"]))
    return list(
        dict.fromkeys(
            container[key]
            for container, key in _references(data)
            if container[key].partition(".")[0] not in own
        )
    )


def _quantities(data):
    """Only numeric input fields may be expressions. Labels and references stay literal."""
    for node in data["datums"].values():
        for item in datum_fields(node["kind"], node["mode"]):
            field = datum_key(item)
            kind = FIELDS[item][0]
            if kind in ("length", "angle", "scalar", "integer"):
                yield node, field, kind if kind in ("length", "angle") else None
            elif kind in ("xyz", "angles", "vector", "coeff") and not isinstance(node[field], str):
                for i in range(3):
                    yield node[field], i, {"xyz": "length", "angles": "angle"}.get(kind)
        for motion in node.get("motions", []):
            angle = motion["type"] == "rotate"
            yield motion, "angle" if angle else "distance", "angle" if angle else "length"
        settings = node.get("grid_options", {})
        for name in ("origin_x", "origin_y", "rotation"):
            if name in settings:
                yield settings, name, "angle" if name == "rotation" else "length"
    for rec in data["features"]:
        args = rec["args"]
        if rec["op"] == "sketch":
            for element in args["elements"]:
                if element["type"] not in ELEMENTS or element.get("link"):
                    raise ValueError("Use an ordinary sketch without external geometry links")
                for key in ELEMENTS[element["type"]]:
                    if key not in element or key == "closed":
                        continue
                    if key == "points":
                        for point in element[key]:
                            for i in range(2):
                                yield point, i, "length"
                    else:
                        kind = (
                            None
                            if key in ("sides", "weight")
                            else "angle"
                            if key in ANGLES
                            else "length"
                        )
                        yield element, key, kind
            for dim in args.get("dimensions", []):
                yield dim, "value", "angle" if dim["type"] == "angle" else "length"
        else:
            for key, (kind, _) in fields(rec).items():
                if key in args:
                    yield args, key, kind
            for key in ("turns", "count", "limit_offset"):
                if key in args:
                    yield args, key, "length" if key == "limit_offset" else None


def _source_form(q, target_units, kind, form, rename):
    """Carry implicit model lengths across unit systems without scaling angles or ratios."""
    if q.units != target_units and kind == "length":
        try:
            q.read(form, None)
        except ValueError:
            pass  # Already dimensioned by a unit or by a named length.
        else:
            form = f"({form}) * 1 {q.units}"
    if isinstance(form, str):
        return IDENTIFIER.sub(lambda m: rename.get(m.group(), m.group()), form)
    return form


def _validate(data):
    _content(data)
    if (
        set(data) != {"format", "units", "datums", "features", "parameters", "references"}
        or data["format"] != FORMAT
        or data["units"] not in ("mm", "in")
    ):
        raise ValueError("Unsupported CAD command file")
    nodes, records = data["datums"], data["features"]
    if (
        not isinstance(nodes, dict)
        or not isinstance(records, list)
        or not 1 <= len(nodes) + len(records) <= 128
    ):
        raise ValueError("Record between 1 and 128 datums or features")
    if not isinstance(data["parameters"], dict) or len(data["parameters"]) > 128:
        raise ValueError("Use up to 128 parameters")
    q = Quantities(data["units"], data["parameters"])
    for uid, node in nodes.items():
        if not re.fullmatch("D[0-9a-f]{32}", uid) or node["mode"] not in MODES[node["kind"]]:
            raise ValueError("Unknown datum type or identifier")
        valid_name(node["name"])
        options = {datum_key(f) for f in datum_fields(node["kind"], node["mode"])}
        if set(node) - options - {"name", "kind", "mode", "motions", "capture", "grid_options"}:
            raise ValueError("Unexpected datum fields")
    seen = set()
    for rec in records:
        op, fid = rec["op"], rec["id"]
        if (
            op not in OPERATIONS
            or not re.fullmatch("F[0-9a-f]{32}", fid)
            or fid in seen
            or set(rec) - {"id", "op", "args", "name", "construction"}
        ):
            raise ValueError("Unsupported or duplicate feature command")
        seen.add(fid)
        valid_name(rec["name"])
        if type(rec.get("construction", False)) is not bool:
            raise ValueError("Construction flag must be boolean")
        if (
            not isinstance(rec["args"], dict)
            or set(rec["args"]) - set(DEFAULTS[op]) - EXTRA
            or set(DEFAULTS[op]) - set(rec["args"])
        ):
            raise ValueError(rec["name"] + " · Unexpected feature inputs")
        fields(rec)
    for container, key, kind in _quantities(data):
        q.read(container[key], kind)
    refs = data["references"]
    if not isinstance(refs, list) or [r["source"] for r in refs] != _external(data):
        raise ValueError("The external reference list is incomplete")
    for r in refs:
        if set(r) != {"source", "kind", "name"} or r["kind"] not in KINDS:
            raise ValueError("Unexpected reference role")
        valid_name(r["name"])
    return data


def validate(data):
    try:
        if not isinstance(data, dict):
            raise ValueError("Choose a recorded command sequence")
        return _validate(data)
    except (
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        ArithmeticError,
        RecursionError,
    ) as exc:
        raise ValueError("Invalid recorded command data") from exc


def save(data, path):
    """Exclusively create a JSON recording, never overwrite a project or prior recording."""
    path = Path(path)
    if path.suffix.lower() != ".json":
        raise ValueError("Save a .json command file")
    raw = json.dumps(validate(data), allow_nan=False, ensure_ascii=False, indent=2).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("Command file exceeds 2 MiB")
    with path.open("xb") as stream:
        stream.write(raw)


def load(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Command file exceeds 2 MiB")

    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError("Duplicate command fields")
        return dict(items)

    try:
        return validate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError("Choose a complete UTF-8 JSON recording") from exc


def _used(data, parameters):
    words = set()
    for container, key, _ in _quantities(data):
        words.update(IDENTIFIER.findall(str(container[key])))
    names = set(parameters)
    used = set()
    while words & names - used:
        for k in (words & names) - used:
            used.add(k)
            words.update(IDENTIFIER.findall(str(parameters[k][1])))
    return {k: parameters[k] for k in parameters if k in used}


class Recording:
    """Record the accepted append-only branch in one Work Part.

    Undo, redo and abandoned previews never leave spurious actions in the file.
    Editing a newly inserted feature records the final authored inputs once.
    """

    def __init__(self, doc):
        self.identity = doc.owner, doc.work, doc.target
        self.graph = doc.design
        self.nodes = doc.nodes
        self.prior = self.graph[doc.target]["features"]
        if any("before_rollback" in r for r in self.prior):
            raise ValueError("Roll forward to the end before recording")

    def finish(self, doc):
        if self.identity != (doc.owner, doc.work, doc.target):
            raise ValueError("Return to the original document and Work Part")
        graph, nodes = doc.design, doc.nodes
        records = graph[doc.target]["features"]
        if records[: len(self.prior)] != self.prior or any(
            nodes.get(k) != v for k, v in self.nodes.items()
        ):
            raise ValueError("Existing history changed. Undo that edit or start a new recording.")
        current = {k: v for k, v in doc.local_nodes.items() if k not in self.nodes}
        if set(nodes) - set(self.nodes) != set(current):
            raise ValueError("Record one Work Part at a time")
        before, after = deepcopy(self.graph), deepcopy(graph)
        for snapshot in (before, after):
            for pid, p in snapshot.items():
                if pid == doc.target:
                    p.pop("datums")
                    p.pop("features")
        if before != after:
            raise ValueError("Record only new local datums and features in one Work Part")
        data = dict(format=FORMAT, units=doc.units, datums=current, features=[])
        for rec in records[len(self.prior) :]:
            if (
                rec["op"] not in OPERATIONS
                or rec.get("suppressed")
                or any(
                    key in rec
                    for key in (
                        "module_anchor",
                        "module_export",
                        "rail_rule",
                        "template_limits",
                        "suppression_rule",
                        "before_rollback",
                    )
                )
            ):
                raise ValueError(rec["name"] + " · This operation cannot be recorded")
            data["features"].append(
                dict(
                    id=rec["id"],
                    name=rec["name"],
                    op=rec["op"],
                    args=arguments(rec),
                    construction=rec.get("construction", False),
                )
            )
        data["parameters"] = _used(data, doc.meta["parameters"])
        labels = {k: n["name"] for k, n in doc.reference_nodes.items()}
        labels.update({f["id"]: f["name"] for f in records})
        data["references"] = []
        for ref in _external(data):
            base, _, suffix = ref.partition(".")
            label = labels.get(base, base) + (" · " + suffix if suffix else "")
            data["references"].append(
                dict(source=ref, kind=member_kind(doc, doc.target, ref), name=label[:100])
            )
        return validate(data)


def dimensions(data):
    """Editable scalar identities for literal or expression-based feature overrides."""
    for rec in data["features"]:
        for field, (kind, value) in fields(rec).items():
            if rec["op"] == "sketch" and field.rsplit(".", 1)[-1] in ANGLES:
                kind = "angle"
            yield rec["id"] + "." + field, rec["name"] + " · " + field, kind, value


def replay(doc, data, *, references=None, values=None, overrides=None, prefix="Replay"):
    """Plan one atomic replay. Empty parameter overrides use the recorded expressions."""
    recipe = deepcopy(validate(data))
    q = Quantities(recipe["units"], recipe["parameters"])
    if not prefix.isidentifier() or prefix.startswith("_") or len(prefix) > 32:
        raise ValueError("Use a short instance prefix beginning with a letter")
    references, values, overrides = references or {}, values or {}, overrides or {}
    if set(values) - set(recipe["parameters"]) or set(overrides) - {
        k for k, *_ in dimensions(recipe)
    }:
        raise ValueError("Unknown parameter or dimension override")
    graph = doc.design
    part = graph[doc.target]
    if any("before_rollback" in rec for rec in part["features"]):
        raise ValueError("Roll forward to the end before replay")
    definitions = recipe["parameters"]
    params = doc.meta["parameters"]
    labels = {entry["name"] for entry in part["features"]} | {
        node["name"] for node in doc.local_nodes.values()
    }
    suffix = 1
    while True:
        label = prefix + (str(suffix) if suffix > 1 else "")
        rename = {key: label + "_" + key for key in definitions}
        if not set(rename.values()).intersection(params) and not any(
            title.startswith(label + " · ") for title in labels
        ):
            break
        suffix += 1
    for key, (kind, form) in definitions.items():
        override = values.get(key, "")
        params[rename[key]] = [
            kind,
            override if override != "" else _source_form(q, doc.units, kind, form, rename),
        ]
    for container, key, kind in _quantities(recipe):
        container[key] = _source_form(q, doc.units, kind, container[key], rename)
    external = {}
    for spec in recipe["references"]:
        src = spec["source"]
        dest = references.get(src, src if src.partition(".")[0] == "ABS" else "")
        if not dest or member_kind(doc, doc.target, dest) != spec["kind"]:
            raise ValueError(spec["name"] + " · Choose a replacement " + spec["kind"])
        external[src] = dest
    if set(references) - set(external):
        raise ValueError("Unknown reference override")
    ids = {uid: token("D") for uid in recipe["datums"]}
    ids.update({f["id"]: token("F") for f in recipe["features"]})
    for container, key in _references(recipe):
        ref = container[key]
        base, sep, sub = ref.partition(".")
        container[key] = external[ref] if ref in external else ids[base] + sep + sub
    nodes = doc.nodes
    for uid, node in recipe["datums"].items():
        cloned = node
        cloned["name"] = (label + " · " + node["name"])[:100]
        nodes[ids[uid]] = cloned
        if doc.target != ROOT:
            part["datums"].append(ids[uid])
    for rec in recipe["features"]:
        clone = dict(rec)
        clone["id"] = ids[rec["id"]]
        clone["name"] = (label + " · " + rec["name"])[:100]
        for key in fields(rec):
            override = rec["id"] + "." + key
            if override in overrides:
                assign(clone["args"], key, overrides[override])
        part["features"].append(clone)
    return doc.plan_design(graph, list(ids.values())[-1], nodes, params)
