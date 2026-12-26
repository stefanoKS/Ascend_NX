"""A small portable feature data format. No script, expression or BRep payloads."""

import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from assembly.links import member_kind
from core.design import index, valid_name
from core.history import FRAME_KEYS, REFERENCES
from modeling.fields import CHOICES, DEFAULTS
from .commands import validate_references
from .schema import arguments, checked, fields


FORMAT = "GPT_NX/Feature/1"
SUPPORTED = (
    "block",
    "cylinder",
    "cone",
    "sphere",
    "hole",
    "extrude",
    "revolve",
    "curve_arc",
    "curve_circle",
    "curve_line",
    "ellipse",
    "tube",
)
NUMERIC_LIMIT = 1e7


def canonical(value, kind):
    return f"{value:.16g} " + ("mm" if kind == "length" else "rad")


def capture(doc, fid, name, inputs):
    """Capture a self-contained feature, freezing source expressions into base units."""
    rec = index(doc.design[doc.target]["features"]).get(fid)
    if not rec or rec["op"] not in SUPPORTED or fid not in doc.active.shapes:
        raise ValueError("Select a supported, active feature")
    args = arguments(rec)
    op = rec["op"]
    if args.get("limit", "Value") != "Value":
        raise ValueError("Use numeric start and end limits for a portable template")
    q = doc.result.quantities
    options = fields(rec)
    data = dict(
        format=FORMAT,
        name=valid_name(name.strip()),
        op=op,
        dimensions={},
        settings={},
        inputs=[],
        references=[],
    )
    for key, (kind, value) in options.items():
        data["dimensions"][key] = q.read(value, kind)
    for key, value in args.items():
        if key in options:
            continue
        if key in FRAME_KEYS + REFERENCES:
            if value:
                data["references"].append(
                    dict(
                        name=key.replace("_", " ").title(),
                        field=key,
                        kind=member_kind(doc, doc.target, value),
                    )
                )
        elif key in DEFAULTS[op]:
            data["settings"][key] = value
        elif value and key != "limit":
            raise ValueError("Unsupported portable feature setting · " + key)
    for field, name, low, high in inputs:
        if field not in options:
            raise ValueError("Select a dimension of this feature")
        kind = options[field][0]
        data["inputs"].append(
            dict(
                name=name.strip(),
                field=field,
                kind=kind,
                low=q.read(low, kind),
                high=q.read(high, kind),
            )
        )
    return validate(data)


def number(n):
    if (
        type(n) not in (int, float)
        or not -NUMERIC_LIMIT <= n <= NUMERIC_LIMIT
        or not math.isfinite(n)
    ):
        raise ValueError("Expected a bounded, finite number")
    return n


def _validate(data):
    if (
        set(data) != {"format", "name", "op", "dimensions", "settings", "inputs", "references"}
        or data["format"] != FORMAT
    ):
        raise ValueError("Unsupported feature template format")
    op = data["op"]
    if op not in SUPPORTED:
        raise ValueError("Unsupported template operation")
    valid_name(data["name"])
    options = fields(dict(op=op, args={}))
    if set(options) != set(data["dimensions"]):
        raise ValueError("Incorrect template dimensions")
    for value in data["dimensions"].values():
        number(value)
    defaults = DEFAULTS[op]
    settings = data["settings"]
    if set(settings) != set(defaults) - set(options) - set(FRAME_KEYS + REFERENCES):
        raise ValueError("Unexpected template settings")
    for key, value in settings.items():
        if key in CHOICES and value in CHOICES[key]:
            continue
        if type(defaults[key]) is not bool or type(value) is not bool:
            raise ValueError("Invalid template setting")
    roles = set()
    for ref in data["references"]:
        key = ref["field"]
        if set(ref) != {"field", "kind", "name"} or key in roles:
            raise ValueError("Invalid template reference")
        valid_name(ref["name"])
        if key not in (
            "plane",
            "axis",
            "frame",
            "direction",
            "position",
            "start_ref",
            "end_ref",
            "section",
            "guide",
            "target",
        ):
            raise ValueError("Unknown reference role")
        if key not in defaults and (op, key) not in (
            ("extrude", "direction"),
            ("hole", "position"),
        ):
            raise ValueError("Unexpected reference")
        expected = dict(
            plane=("plane",),
            axis=("axis",),
            frame=("csys",),
            direction=("axis",),
            position=("point",),
            start_ref=("point",),
            end_ref=("point",),
            guide=("curve",),
            section=("curve", "plane"),
            target=("solid", "sheet"),
        )
        if ref["kind"] not in expected[key]:
            raise ValueError("Incorrect reference type")
        roles.add(key)
    required = set(defaults) & {"plane", "frame", "axis", "section", "guide"}
    if op == "hole" or settings.get("boolean", "New") != "New":
        required.add("target")
    if not required <= roles:
        raise ValueError("Missing required template reference")
    exposed = set()
    labels = set()
    for item in data["inputs"]:
        key = item["field"]
        name = valid_name(item["name"]).casefold()
        if (
            set(item) != {"name", "field", "kind", "low", "high"}
            or key in exposed
            or name in labels
        ):
            raise ValueError("Choose distinct template input names and dimensions")
        if item["kind"] != options[key][0]:
            raise ValueError("Invalid template dimension type")
        low, high = number(item["low"]), number(item["high"])
        if not low < high or not low <= data["dimensions"][key] <= high:
            raise ValueError(
                item["name"] + " · The source value must be inside the specified range"
            )
        exposed.add(key)
        labels.add(name)
    return data


def validate(data):
    try:
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("inputs"), list)
            or not isinstance(data.get("references"), list)
        ):
            raise ValueError("Invalid template structure")
        return _validate(data)
    except (TypeError, KeyError, AttributeError, IndexError, OverflowError) as exc:
        raise ValueError("Invalid feature template data") from exc


def save(data, path):
    path = Path(path)
    content = json.dumps(validate(data), allow_nan=False, ensure_ascii=False, indent=2).encode(
        "utf-8"
    )
    if len(content) > 65536:
        raise ValueError("Oversized feature template")
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        tmp = Path(output.name)
        output.write(content)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def load(path):
    with Path(path).open("rb") as source:
        raw = source.read(65537)
    if len(raw) > 65536:
        raise ValueError("Oversized feature template")

    def pairs(items):
        if len(dict(items)) != len(items):
            raise ValueError("Duplicate template keys")
        return dict(items)

    try:
        return validate(json.loads(raw.decode("utf-8"), object_pairs_hook=pairs))
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"Invalid feature template · {exc}") from exc


def place(doc, data, name, references, values):
    validate(data)
    validate_references(doc, data["references"], references)
    options = fields(dict(op=data["op"], args={}))
    args = dict(data["settings"])
    for key, value in data["dimensions"].items():
        args[key] = canonical(value, options[key][0])
    for spec, key in zip(data["references"], references, strict=True):
        args[spec["field"]] = key
    limits = []
    for spec, value in zip(data["inputs"], values, strict=True):
        kind = spec["kind"]
        constraint = dict(
            spec, low=canonical(spec["low"], kind), high=canonical(spec["high"], kind)
        )
        limits.append(constraint)
        checked(doc.result.quantities, constraint, value)
        args[spec["field"]] = value
    return doc.plan_feature(data["op"], valid_name(name.strip()), args, template_limits=limits)
