"""Native work-part metadata. Every write returns an ordinary design preview."""

from math import isfinite
import re

from .design import index, valid_name

ATTRIBUTE_TYPES = ("Text", "Integer", "Real", "Boolean")
# Illustrative starting values in g/cm³. Users can store measured values
# for their own grades and stock in each work part.
EXAMPLES = {"Steel": 7.85, "Aluminum": 2.70, "Brass": 8.50, "ABS plastic": 1.05}
DENSITY_UNITS = {"g/cm³": 1.0, "kg/m³": 0.001}


def _name(value):
    if not isinstance(value, str):
        raise ValueError("Supply a name")
    return valid_name(value.strip())


def _typed(kind, value):
    if kind == "Text" and isinstance(value, str) and len(value) <= 1024 and value.isprintable():
        return value
    if kind == "Integer" and re.fullmatch(r"[+-]?[0-9]+", str(value)):
        return int(value)
    if kind == "Boolean":
        normalized = str(value).casefold()
        if normalized in ("true", "false", "yes", "no", "1", "0"):
            return normalized in ("true", "yes", "1")
    if kind == "Real" and not isinstance(value, bool):
        try:
            number = float(value)
            if isfinite(number):
                return number
        except (TypeError, ValueError, OverflowError):
            pass
    raise ValueError("Supply a valid " + str(kind) + " value")


def _check_attributes(record):
    attrs = record.get("attributes", {})
    if not isinstance(attrs, dict):
        raise ValueError("Invalid attributes for " + record["name"])
    seen = set()
    for title, item in attrs.items():
        normalized = _name(title).casefold()
        if normalized in seen or not isinstance(item, dict) or set(item) != {"type", "value"}:
            raise ValueError("Duplicate or invalid attribute " + title)
        seen.add(normalized)
        if type(_typed(item["type"], item["value"])) is not type(item["value"]):
            raise ValueError("Wrong type for attribute " + title)


def catalog(part):
    materials = dict(EXAMPLES)
    seen = {name.casefold() for name in materials}
    if not isinstance(part.get("materials", []), list):
        raise ValueError("Expected a list of local materials")
    for item in part.get("materials", []):
        if not isinstance(item, dict) or set(item) != {"name", "density"}:
            raise ValueError("Each material needs a name and density")
        name = _name(item["name"])
        density = item["density"]
        if name.casefold() in seen:
            raise ValueError("Choose a distinct material name")
        if type(density) not in (int, float) or not isfinite(density) or density <= 0:
            raise ValueError("Material density must be a positive finite number")
        seen.add(name.casefold())
        materials[name] = density
    return materials


def validate_metadata(design, q):
    """Validate typed payloads while allowing stale selection IDs to be repaired."""
    for p in design.values():
        materials = catalog(p)
        _check_attributes(p)
        for c in p["components"]:
            _check_attributes(c)
        for pattern in p.get("patterns", []):
            for c in pattern.get("retired", []):
                _check_attributes(c)
        for f in p["features"]:
            _check_attributes(f)
            material = f.get("material")
            density = None
            if "density" in f:
                density = q.read(f["density"], None)
                if density <= 0:
                    raise ValueError(f["name"] + " · Density must be positive in g/cm³")
            if material and (material not in materials or density != materials[material]):
                raise ValueError(f["name"] + " · Reselect the missing or changed material")
        names = set()
        if not isinstance(p.get("selection_sets", []), list):
            raise ValueError("Expected a list of selection sets")
        for group in p.get("selection_sets", []):
            if not isinstance(group, dict) or set(group) != {"name", "members"}:
                raise ValueError("Selection sets need a name and members")
            name = _name(group["name"]).casefold()
            members = group["members"]
            if name in names or not isinstance(members, list) or not members:
                raise ValueError("Choose a unique selection name and at least one member")
            names.add(name)
            if not all(
                isinstance(k, str) and re.fullmatch(r"[CDFMG][0-9a-f]{32}", k) for k in members
            ) or len(set(members)) != len(members):
                raise ValueError("Invalid selection set members")


def objects(part, owner):
    return {owner: part, **index(part["features"]), **index(part["components"])}


def attribute(doc, uid, title, kind="Text", value="", *, remove=False, previous=None):
    design = doc.design
    obj = objects(design[doc.target], doc.target).get(uid)
    if not obj:
        raise ValueError("Choose the work part, a local feature or an immediate component")
    attrs = obj.setdefault("attributes", {})
    title = _name(title)
    if previous is not None or remove:
        old = previous if previous is not None else title
        if old not in attrs:
            raise ValueError("Select an existing attribute")
        del attrs[old]
        if not remove and title in attrs:
            raise ValueError("An attribute already uses this title")
    if not remove:
        attrs[title] = dict(type=kind, value=_typed(kind, value))
    if not attrs:
        obj.pop("attributes", None)
    return doc.plan_design(design, uid)


def search_attributes(doc, query="", kind=None):
    """Search part definitions and their feature and occurrence records by text or type."""
    needle = query.strip().casefold()
    hits = []
    for owner, part in doc.design.items():
        for uid, obj in objects(part, owner).items():
            for title, attr in obj.get("attributes", {}).items():
                if kind and kind != attr["type"]:
                    continue
                if (
                    needle
                    in " ".join([part["name"], obj["name"], title, str(attr["value"])]).casefold()
                ):
                    hits.append(
                        dict(
                            owner=owner,
                            id=uid,
                            name=obj["name"],
                            part=part["name"],
                            title=title,
                            **attr,
                        )
                    )
    return hits


def material(doc, name, density=None, unit="g/cm³", *, remove=False):
    """Create or revise a local grade and propagate its density to assigned features."""
    design = doc.design
    p = design[doc.target]
    name = _name(name)
    if name in EXAMPLES:
        raise ValueError("Use a new name to customize an example material")
    library = p.setdefault("materials", [])
    existing = next((item for item in library if item["name"] == name), None)
    users = [f for f in p["features"] if f.get("material") == name]
    if remove:
        if users:
            raise ValueError("Clear or change the material on " + users[0]["name"] + " first")
        if not existing:
            raise ValueError("Select a local material")
        library.remove(existing)
    else:
        if unit not in DENSITY_UNITS:
            raise ValueError("Choose density units")
        value = doc.result.quantities.read(density, None) * DENSITY_UNITS[unit]
        if value <= 0:
            raise ValueError("Material density must be positive")
        if existing is None:
            existing = dict(name=name)
            library.append(existing)
        existing["density"] = value
        for item in users:
            item["density"] = value
    return doc.plan_design(design)


def assign_material(doc, uid, name):
    design = doc.design
    p = design[doc.target]
    rec = index(p["features"]).get(uid)
    if not rec:
        raise ValueError("Select a local solid body")
    if name:
        if uid not in doc.active.shapes or not doc.active.shapes[uid].Solids:
            raise ValueError("Select a solid body to assign density")
        materials = catalog(p)
        if name not in materials:
            raise ValueError("Choose a material")
        rec.update(material=name, density=materials[name])
    else:
        rec.pop("material", None)
        rec.pop("density", None)
    return doc.plan_design(design, uid)


def selectable(doc):
    p = doc.design[doc.target]
    entries = dict(doc.local_nodes)
    for key in ("features", "groups", "mates", "components"):
        entries.update(index(p[key]))
    return entries


def selection_set(doc, name, members=(), *, action="Save"):
    design = doc.design
    sets = design[doc.target].setdefault("selection_sets", [])
    name = _name(name)
    old = next((s for s in sets if s["name"].casefold() == name.casefold()), None)
    if action == "Save":
        if old:
            raise ValueError("Use Update or choose a distinct selection name")
        old = {"name": name}
        sets.append(old)
    elif not old:
        raise ValueError("Choose an existing selection set")
    if action in ("Save", "Update"):
        members = list(dict.fromkeys(members))
        if not members or not set(members) <= set(selectable(doc)):
            raise ValueError("Select work-part objects that still exist")
        old["members"] = members
    elif action == "Delete":
        sets.remove(old)
    else:
        raise ValueError("Save, update or delete a selection set")
    return doc.plan_design(design)


def recall(doc, name):
    """Return live and stale identities separately, without matching by label."""
    selected = next(
        (s for s in doc.design[doc.target].get("selection_sets", []) if s["name"] == name), None
    )
    if not selected:
        raise ValueError("Choose an existing selection set")
    available = selectable(doc)
    live, stale = [], []
    for member in selected["members"]:
        (live if member in available else stale).append(member)
    return live, stale
