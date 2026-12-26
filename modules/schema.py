"""Typed, bounded module inputs. Values are read by the project's quantity parser."""

from copy import deepcopy

from assembly.actions import remap
from core.design import valid_name
from core.history import REFERENCES, FRAME_KEYS
from modeling.fields import DEFAULTS, ELEMENTS


# Scalar inputs a publisher can expose. Other source fields still propagate
# with the authored feature, for example the boolean operation and hole style.
DIMENSIONS = {
    "block": "x y z length width height",
    "cylinder": "x y z diameter height",
    "sphere": "x y z diameter",
    "cone": "x y z diameter top_diameter height",
    "sketch": "",
    "extrude": "start end",
    "revolve": "start end",
    "hole": "x y diameter depth head_diameter head_depth angle",
    "boolean": "",
    "trim": "",
    "mirror": "",
    "pattern": "pitch",
    "tube": "diameter bore",
    "sweep": "",
    "curve_line": "x y z x2 y2 z2",
    "curve_circle": "x y z radius",
    "curve_arc": "x y z radius start end",
    "ellipse": "x y z major minor rotation",
    "helix": "pitch radius taper",
    "offset_curve": "distance",
    "ruled": "",
}


def arguments(rec):
    op = rec["op"]
    if op not in DIMENSIONS:
        raise ValueError(rec["name"] + " · This feature cannot be published in a module")
    return {**deepcopy(DEFAULTS[op]), **deepcopy(rec["args"])}


def fields(rec):
    """Return field path -> (unit kind, authored value), including sketch elements."""
    op = rec["op"]
    args = arguments(rec)
    result = {}
    for field in DIMENSIONS[op].split():
        if field not in args:
            continue
        angle = field in ("angle", "rotation", "taper") or (
            op in ("revolve", "curve_arc") and field in ("start", "end")
        )
        result[field] = ("angle" if angle else "length", args[field])
    if op == "sketch":
        for i, element in enumerate(args["elements"]):
            if element.get("link") or element.get("type") == "pattern":
                raise ValueError("Publish a sketch without linked geometry or pattern references")
            for key in ELEMENTS.get(element["type"], {}):
                if key not in element or key in ("closed", "points", "sides"):
                    continue
                kind = "angle" if key == "rotation" else "length"
                result[f"elements.{i}.{key}"] = (kind, element[key])
    return result


def assign(args, field, value):
    if field.startswith("elements."):
        _, pos, key = field.split(".")
        args["elements"][int(pos)][key] = value
    else:
        args[field] = value


def external(entries, members):
    """Discover explicit external references, grouping repeated uses of one support."""
    inside = set(members)
    targets = {}
    for fid in members:
        rec = entries[fid]
        args = arguments(rec)
        for key in REFERENCES + FRAME_KEYS:
            ref = args.get(key)
            if not isinstance(ref, str) or not ref:
                continue
            if ref.partition(".")[0] in inside:
                continue
            targets.setdefault(ref, []).append(dict(feature=fid, field=key))
    return targets


def checked(q, spec, value):
    try:
        kind = spec["kind"]
        if kind not in ("length", "angle"):
            raise ValueError("Choose a length or an angle")
        lo = q.read(spec["low"], kind)
        hi = q.read(spec["high"], kind)
        if lo >= hi:
            raise ValueError("Minimum must be smaller than maximum")
        x = q.read(value, kind)
        if not lo <= x <= hi:
            raise ValueError(f"Enter a value between {spec['low']} and {spec['high']}")
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{spec['name']} · {exc}") from exc


def validate_export(entries, fid, pub, q):
    valid_name(pub["name"])
    members = pub["members"]
    if (
        not 1 <= len(members) <= 64
        or members[-1] != fid
        or [key for key in entries if key in members] != members
    ):
        raise ValueError(pub["name"] + " · Restore the published history and feature order")
    options = {}
    for key in members:
        rec = entries[key]
        if rec.get("suppressed"):
            raise ValueError(rec["name"] + " · A published member cannot be suppressed")
        options[key] = fields(rec)
    labels = set()
    exposed = set()
    for spec in pub["inputs"]:
        pair = spec["feature"], spec["field"]
        label = valid_name(spec["name"]).casefold()
        if label in labels or pair in exposed:
            raise ValueError("Expose each dimension once with a distinct name")
        labels.add(label)
        exposed.add(pair)
        item = options.get(pair[0], {}).get(pair[1])
        if not item or item[0] != spec["kind"]:
            raise ValueError(spec["name"] + " · Restore the published dimension")
        checked(q, spec, item[1])
    targets = external(entries, members)
    if list(targets.values()) != [spec["targets"] for spec in pub["references"]]:
        raise ValueError("The external references changed. Restore the published roles.")
    names = set()
    if not pub["outputs"]:
        raise ValueError("Publish a named result")
    for out in pub["outputs"]:
        name = valid_name(out["name"]).casefold()
        if name in names or out["feature"] not in members:
            raise ValueError("Choose a member and a distinct output name")
        names.add(name)


def compile_inputs(entries, pub, link, q):
    """Build recipient arguments, rebinding by role rather than feature labels."""
    mapping = dict(zip(pub["members"], link["members"], strict=True))
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("A module member appears twice")
    args = {fid: remap(arguments(entries[fid]), mapping) for fid in pub["members"]}
    for spec, ref in zip(pub["references"], link["references"], strict=True):
        if not isinstance(ref, str) or not ref:
            raise ValueError("Choose a reference for " + spec["name"])
        for pair in spec["targets"]:
            args[pair["feature"]][pair["field"]] = ref
    for spec in pub["planes"]:
        for pair in spec["targets"]:
            args[pair["feature"]][pair["field"]] = mapping[spec["feature"]] + "." + spec["suffix"]
    for spec, value in zip(pub["inputs"], link["values"], strict=True):
        if value in ("", None):
            continue
        checked(q, spec, value)
        assign(args[spec["feature"]], spec["field"], value)
    return list(args.values())
