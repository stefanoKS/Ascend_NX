"""Occurrence-scoped display geometry and named inspection contexts."""

from hashlib import sha256
from math import isfinite
import re

from core.design import ROOT, valid_name
from core.display import _view
from core.rigid import pose


MODES = ("Omit", "Before detail", "Envelope", "Exterior", "Outline")
PATH = r"C[0-9a-f]{32}(?:/C[0-9a-f]{32})*"
MEMBER = rf"(?:{PATH})(?:@F[0-9a-f]{{32}})?|@F[0-9a-f]{{32}}"


def _parents(path):
    while path:
        yield path
        path = path.rpartition("/")[0]


def _selected(path, members):
    return any(parent in members for parent in _parents(path))


def _sources(model, members):
    """Resolve selected occurrences, subassemblies or exact output bodies."""
    members = set(members)
    missing = members.copy()
    sources = {}
    for path, owner in model.owners.items():
        part = model.at(path)
        parents = members.intersection(_parents(path))
        for uid, rec in part.outputs.items():
            key = path + "@" + uid
            if not parents and key not in members:
                continue
            missing.discard(key)
            missing.difference_update(parents)
            sources[key] = (owner, rec, part.shapes[uid])
    if missing:
        raise ValueError("Missing source · " + ", ".join(sorted(missing)[:3]))
    return sources


def _fingerprint(model, sources):
    """Record exact geometry and solved placements, independently of scene styling."""
    digest = sha256()
    cache = {}
    for key, (owner, rec, shape) in sorted(sources.items()):
        path = key.partition("@")[0]
        uid = (rec["id"],getattr(model.at(path),"installed_key",owner))
        if uid not in cache:
            cache[uid] = sha256(shape.exportBrepToString().encode("ascii")).digest()
        digest.update((key + owner).encode("ascii"))
        digest.update(cache[uid])
        for v in pose(model.world[path]):
            digest.update(str(tuple(round(t, 9) or 0 for t in v)).encode("ascii"))
    return digest.hexdigest()


def _members(record, pattern):
    ids = record.get("members")
    if (
        not isinstance(ids, list)
        or not ids
        or not all(isinstance(k, str) and re.fullmatch(pattern, k) for k in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("Choose distinct members of the assembly")


def _records(display, key):
    items = display.get(key, [])
    if not isinstance(items, list):
        raise ValueError("Invalid display collection")
    result = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Invalid display record")
        name = valid_name(item.get("name"))
        if name.casefold() in result:
            raise ValueError("Choose distinct saved names")
        result[name.casefold()] = item
    return result


def _validate(record):
    if (
        set(record) != {"name", "members", "kind", "revision", "signature", "clearance_mm"}
        or record["kind"] not in MODES
    ):
        raise ValueError("Invalid assembly representation")
    _members(record, MEMBER)
    gap = record["clearance_mm"]
    if type(gap) not in (float, int) or not isfinite(gap) or gap < 0 or gap > 1e9:
        raise ValueError("Enter nonnegative envelope clearance")
    if (
        type(record["revision"]) is not int
        or record["revision"] < 0
        or not isinstance(record["signature"], str)
        or not re.fullmatch("[0-9a-f]{64}", record["signature"])
    ):
        raise ValueError("Invalid source revision")


def _context_missing(model, record):
    return [
        path
        for path, owner in zip(record["members"], record["owners"])
        if model.owners.get(path) != owner
    ]


def _resolve(model, record):
    sources = _sources(model, record["members"])
    if _fingerprint(model, sources) != record["signature"]:
        raise ValueError("Source changed. Refresh this representation")
    return sources


def configure_representations(model, design):
    """A broken saved view must never prevent editing the authoritative design."""
    display = model.display
    model.representations = _records(display, "representations")
    model.contexts = _records(display, "contexts")
    model.proxy = {}
    model.rep_warning = ""
    model.context_paths = frozenset()
    model.approximate = False
    for item in model.representations.values():
        _validate(item)
    for item in model.contexts.values():
        if set(item) != {"name", "members", "owners", "state"} or not isinstance(
            item["state"], dict
        ):
            raise ValueError("Invalid working context")
        _members(item, PATH)
        ids = item["owners"]
        if (
            not isinstance(ids, list)
            or len(ids) != len(item["members"])
            or not all(isinstance(k, str) and re.fullmatch("P[0-9a-f]{32}", k) for k in ids)
        ):
            raise ValueError("Invalid context owners")
        _view(item["state"])
    for key, entries in (
        ("active_representation", model.representations),
        ("active_context", model.contexts),
    ):
        if key in display:
            name = valid_name(display[key])
            if name.casefold() not in entries:
                raise ValueError("Select an existing saved view")
    if display.get("active_context"):
        context = model.contexts[display["active_context"].casefold()]
        if not _context_missing(model, context):
            model.context_paths = frozenset(context["members"])
        else:
            model.rep_warning = "Context unavailable · Check saved paths"
    if display.get("active_representation"):
        entry = model.representations[display["active_representation"].casefold()]
        try:
            sources = _resolve(model, entry)
            from .representation_geometry import build

            model.proxy = build(model, entry, sources)
            model.approximate = entry["kind"] in ("Envelope", "Outline")
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            model.rep_warning = entry["name"] + " · " + str(exc)


def representation_issues(model):
    issues = []
    for record in model.representations.values():
        try:
            _resolve(model, record)
        except ValueError as exc:
            issues.append(record["name"] + " · " + str(exc))
    for record in model.contexts.values():
        missing = _context_missing(model, record)
        if missing:
            issues.append(record["name"] + " · Missing context paths · " + ", ".join(missing[:3]))
    if model.rep_warning and model.rep_warning not in issues:
        issues.append(model.rep_warning)
    return issues


def display_note(model):
    notes = []
    if model.rep_warning:
        notes.append(model.rep_warning)
    if model.context_paths:
        notes.append("Context · " + model.display["active_context"])
    if model.proxy:
        mode = "Display only · Approximate" if model.approximate else "Display only"
        notes.append(mode + " · " + model.display["active_representation"])
    return "   /   ".join(notes)


def apply_representation(model, item, work):
    if item["preview"]:
        return True
    path = item["path"]
    if model.context_paths and not _selected(path, model.context_paths):
        return False
    key = path + "@" + item["feature"]
    if key not in model.proxy:
        return True
    proxy = model.proxy[key]
    if proxy is None:
        return False
    item.update(
        shape=proxy,
        representation=model.display["active_representation"],
        approximate=model.approximate,
        pickable=False,
    )
    return True


def _record(doc, kind, name, members, gap):
    members = list(dict.fromkeys(members))
    record = dict(name=name, kind=kind, members=members, revision=doc.revision, clearance_mm=gap)
    _members(record, MEMBER)
    sources = _sources(doc.model, members)
    record["signature"] = _fingerprint(doc.model, sources)
    _validate(record)
    if kind == "Omit":
        remaining = [
            key
            for path, owner in doc.model.owners.items()
            for key in doc.model.parts[owner].outputs
            if path + "@" + key not in sources
        ]
        if not remaining:
            raise ValueError("Keep at least one output in the simplified assembly")
    return record


def save_representation(doc, name, kind, members, clearance=0, *, replace=False):
    """Record a deterministic display recipe. Save only after exact checks pass."""
    name = valid_name(name.strip())
    design = doc.design
    display = design[ROOT].setdefault("display", {})
    found = _records(display, "representations").get(name.casefold())
    if found and not replace:
        raise ValueError("Name already exists. Choose another or replace the saved view")
    if found:
        display["representations"].remove(found)
    if kind not in MODES:
        raise ValueError("Choose a supported representation")
    gap = doc.result.quantities.read(clearance, "length") if kind == "Envelope" else 0
    display.setdefault("representations", []).append(_record(doc, kind, name, members, gap))
    display["active_representation"] = name
    change = doc.plan_design(design)
    if not change.model.proxy:
        raise ValueError(change.model.rep_warning or "No display geometry")
    return change


def manage(doc, name="", action="Show"):
    design = doc.design
    display = design[ROOT].setdefault("display", {})
    if action == "Full":
        display.pop("active_representation", None)
        return doc.plan_design(design)
    entry = _records(display, "representations").get(name.casefold())
    if entry is None:
        raise ValueError("Choose a saved representation")
    if action == "Delete":
        display["representations"].remove(entry)
        if display.get("active_representation", "").casefold() == name.casefold():
            display.pop("active_representation")
    elif action in ("Show", "Refresh"):
        if action == "Refresh":
            entry.update(
                _record(doc, entry["kind"], entry["name"], entry["members"], entry["clearance_mm"])
            )
        display["active_representation"] = entry["name"]
    else:
        raise ValueError("Choose Show, Refresh, Full or Delete")
    change = doc.plan_design(design)
    if action in ("Show", "Refresh") and not change.model.proxy:
        raise ValueError(change.model.rep_warning or "No display geometry")
    return change


def work_context(doc, name="", members=(), state=None, *, action="Save"):
    design = doc.design
    display = design[ROOT].setdefault("display", {})
    if action == "All":
        display.pop("active_context", None)
        return doc.plan_design(design)
    name = valid_name(name.strip())
    entries = _records(display, "contexts")
    item = entries.get(name.casefold())
    if action == "Save":
        if item:
            raise ValueError("Choose a new context name or update the existing one")
        item = dict(name=name)
        display.setdefault("contexts", []).append(item)
    elif not item:
        raise ValueError("Choose a saved context")
    if action == "Delete":
        display["contexts"].remove(item)
        if display.get("active_context", "").casefold() == name.casefold():
            display.pop("active_context")
        return doc.plan_design(design)
    if action in ("Restore", "Add"):
        missing = _context_missing(doc.model, item)
        if missing:
            raise ValueError("Missing context paths · " + ", ".join(missing[:3]))
    if action in ("Save", "Update", "Add"):
        paths = list(dict.fromkeys((item["members"] if action == "Add" else []) + list(members)))
        if not paths or any(p not in doc.model.occurrences for p in paths):
            raise ValueError("Select active assembly occurrences")
        if action != "Add":
            if not state:
                raise ValueError("Capture the current camera and display settings")
            item["state"] = state
        item.update(members=paths, owners=[doc.model.owners[p] for p in paths])
    elif action != "Restore":
        raise ValueError("Choose a supported context action")
    display["active_context"] = item["name"]
    return doc.plan_design(design)


def neighbors(doc, paths, distance):
    """Find adjacent occurrences with exact shape distances in the solved assembly."""
    from .representation_geometry import _placed

    limit = doc.result.quantities.read(distance, "length")
    if limit < 0:
        raise ValueError("Enter a nonnegative neighbor distance")
    selected = []
    candidates = []
    for item in doc.model.scene(include_hidden=True):
        path = item["path"]
        if not path or not item["shape"].Faces:
            continue
        entry = (path, _placed(item["shape"], item["frame"]))
        (selected if _selected(path, paths) else candidates).append(entry)
    if not selected:
        raise ValueError("Select a component with a solid or sheet first")
    result = set()
    for path, shape in candidates:
        if path not in result and any(
            shape.distToShape(ref)[0] <= limit + 1e-7 for _, ref in selected
        ):
            result.add(path)
    return sorted(result)
