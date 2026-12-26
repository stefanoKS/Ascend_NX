"""Display-only layers, reference sets, appearance and named views."""

from math import dist, isfinite

from .design import ROOT, index, valid_name
from .frames import Frame
from .rigid import compose, pose, relative, unpack

STYLES = ("Shaded with Edges", "Shaded", "Wireframe", "Studio")


def _layer(value):
    if not str(value).isdecimal() or not 1 <= int(value) <= 256:
        raise ValueError("Select a layer number from 1 to 256")
    return int(value)


def _collection(part, key):
    entries = {}
    for item in part.get(key, []):
        name = valid_name(item["name"])
        if name.casefold() in entries:
            raise ValueError("Choose distinct names for " + key.replace("_", " "))
        entries[name.casefold()] = item
    return entries


def _edit(part, key, name, action, settings):
    name = valid_name(name.strip())
    found = _collection(part, key).get(name.casefold())
    data = part.setdefault(key, [])
    if action == "Save":
        if found:
            raise ValueError("Name already exists. Use Update or choose another name")
        data.append(dict(name=name, **settings))
    elif not found:
        raise ValueError("Select a saved entry")
    elif action == "Update":
        found.update(settings)
    elif action == "Delete":
        data.remove(found)
    else:
        raise ValueError("Choose Save, Update or Delete")


def _appearance(color, opacity):
    if (
        len(color) != 3
        or not all(type(v) in (int, float) and 0 <= v <= 1 for v in color)
        or type(opacity) not in (int, float)
        or not 0 <= opacity <= 1
    ):
        raise ValueError("Choose a color and transparency between 0 and 100 percent")
    return dict(color=list(color), opacity=opacity)


def _view(v):
    unpack(v["camera"])
    if v["style"] not in STYLES or v["projection"] not in ("Orthographic", "Perspective"):
        raise ValueError("Choose a supported display style and projection")
    if (
        len(v["pan"]) != 2
        or not all(isfinite(a) for a in [v["scale"], *v["pan"]])
        or v["scale"] <= 0
    ):
        raise ValueError("Invalid camera zoom or pan")
    if not isinstance(v["hidden"], list) or not all(isinstance(key, str) for key in v["hidden"]):
        raise ValueError("Invalid hidden object list")
    for number in v["hidden_layers"]:
        if type(number) is not int or _layer(number) != number:
            raise ValueError("Invalid layer in named view")
    if (
        not isinstance(v["flags"], dict)
        or not all(type(b) is bool for b in v["flags"].values())
        or type(v["supports"]) is not bool
    ):
        raise ValueError("Invalid saved view switches")


def work_layer(design):
    return design[ROOT].get("display", {}).get("work_layer", 1)


def configure_display(model, design):
    model.display = design[ROOT].get("display", {})
    # A sketch used as a section retains its exact shape, but no longer
    # belongs to the product outputs. Keep this optional display intent
    # separate from the geometry graph, including during edit previews.
    model.shown_sketches = {}
    if type(work_layer(design)) is not int:
        raise ValueError("Invalid work layer")
    _layer(work_layer(design))
    for key, category in model.display.get("layers", {}).items():
        _layer(key)
        valid_name(category)
    for view in _collection(model.display, "views").values():
        _view(view)
    for style in model.display.get("appearance", {}).values():
        if set(style) != {"color", "opacity"}:
            raise ValueError("Expected color and opacity for the selected object")
        _appearance(style["color"], style["opacity"])
    for entry in model.display.get("assignments", {}).values():
        if not isinstance(entry.get("owner"), str):
            raise ValueError("Invalid reference set owner")
        valid_name(entry["name"])
    model.subsets = {}
    for owner, p in design.items():
        for item in (*p["features"], *p["components"]):
            if "show_consumed" in item:
                if item.get("op")!="sketch" or type(item["show_consumed"]) is not bool:
                    raise ValueError("Expected a sketch visibility switch")
                if item["show_consumed"] and not item.get("suppressed"):
                    model.shown_sketches.setdefault(owner,{})[item["id"]] = item
            if "layer" in item and type(item["layer"]) is not int:
                raise ValueError("Invalid object layer")
            if "layer" in item:
                _layer(item["layer"])
        for record in _collection(p, "reference_sets").values():
            if not record["members"] or not all(isinstance(k, str) for k in record["members"]):
                raise ValueError("Choose one or more reference set members")
            from .feature_groups import expand
            model.subsets[owner, record["name"]] = set(expand(index(p["groups"]),record["members"]))


def _subset(model, path):
    assignment = model.display.get("assignments", {}).get(path)
    if assignment and model.owners.get(path) == assignment["owner"]:
        return model.subsets.get((assignment["owner"], assignment["name"]))


def apply_display(model, item, record=None):
    """Filter only viewport entries. Measurements and STEP still use the full product graph."""
    path, fid = item["path"], item["feature"]
    body = record if record is not None else model.parts[model.owners[path]].outputs[fid]
    styles = model.display.get("appearance", {})
    layers = [body.get("layer", 1)]
    parent = ""
    for cid in path.split("/") if path else ():
        members = _subset(model, parent)
        if members is not None and cid not in members and not item["preview"]:
            return False
        parent = parent + "/" + cid if parent else cid
        layers.append(model.occurrences[parent].get("layer", 1))
        if parent in styles:
            item.update(styles[parent])
    members = _subset(model, path)
    if members is not None and fid not in members and not item["preview"]:
        return False
    key = path + "@" + fid
    if key in styles:
        item.update(styles[key])
    item["layers"] = layers
    return True


def reference_set(doc, name, members=(), *, action="Save"):
    design = doc.design
    part=design[doc.target]
    choices=set(doc.active.outputs) | set(index(part["components"])) | set(index(part["groups"]))
    if action=="Update":
        previous=next((r["members"] for r in part.get("reference_sets",[]) if r["name"]==name),[])
        choices.update(f["id"] for f in part["features"] if f.get("suppressed") and f["id"] in previous)
    ids = list(dict.fromkeys(members))
    if action != "Delete" and (not ids or not set(ids) <= choices):
        raise ValueError("Select output geometry, feature groups or immediate components of this work part")
    if action == "Delete":
        for assignment in design[ROOT].get("display", {}).get("assignments", {}).values():
            if (
                assignment["owner"] == doc.target
                and assignment["name"].casefold() == name.casefold()
            ):
                raise ValueError(
                    "Restore the full model on assigned occurrences before deleting this set"
                )
    _edit(design[doc.target], "reference_sets", name, action, dict(members=ids))
    return doc.plan_design(design)


def assign_reference_set(doc, path, name):
    design = doc.design
    if not path or path not in doc.model.owners:
        raise ValueError("Choose an active occurrence")
    assignments = design[ROOT].setdefault("display", {}).setdefault("assignments", {})
    if name:
        owner = doc.model.owners[path]
        if (owner, name) not in doc.model.subsets:
            raise ValueError("Choose a reference set defined on this occurrence's part")
        assignments[path] = dict(owner=owner, name=name)
    else:
        assignments.pop(path, None)
    return doc.plan_design(design)


def layer(doc, number, *, action="Assign", target="", category=""):
    design = doc.design
    n = _layer(number)
    settings = design[ROOT].setdefault("display", {})
    if action == "Work":
        settings["work_layer"] = n
    elif action == "Category":
        categories = settings.setdefault("layers", {})
        if category.strip():
            categories[str(n)] = valid_name(category.strip())
        else:
            categories.pop(str(n), None)
    elif action == "Assign":
        p = design[doc.target]
        item = index(p["features"] + p["components"]).get(target)
        if not item:
            raise ValueError("Select a work-part feature or immediate occurrence")
        item["layer"] = n
    else:
        raise ValueError("Assign a layer, set the work layer or name a category")
    return doc.plan_design(design)


def _keys(doc):
    return set(doc.model.occurrences) | {
        path + "@" + uid
        for path, key in doc.model.owners.items()
        for uid in doc.model.parts[key].outputs
    }


def appearance(doc, target, color=None, transparency=0):
    design = doc.design
    if target not in _keys(doc):
        raise ValueError("Select an occurrence or output feature")
    styles = design[ROOT].setdefault("display", {}).setdefault("appearance", {})
    if color is None:
        styles.pop(target, None)
    else:
        styles[target] = _appearance(color, 1 - float(transparency) / 100)
    return doc.plan_design(design)


def display_issues(doc):
    model = doc.model
    known = _keys(doc)
    design = doc.design
    messages = []
    for path in model.display.get("appearance", {}):
        if path not in known:
            messages.append("Unavailable appearance override · " + path)
    for path, assignment in model.display.get("assignments", {}).items():
        if _subset(model, path) is None:
            messages.append("Unavailable reference set " + assignment["name"] + " · " + path)
    for (owner, name), members in model.subsets.items():
        choices = set(model.parts[owner].outputs) | set(index(design[owner]["components"]))
        if members - choices:
            messages.append(
                f"{design[owner]['name']} / {name} · {len(members - choices)} missing members"
            )
    for view in model.display.get("views", []):
        missing = [
            key
            for key in view["hidden"]
            if key not in known and key.partition(".")[0] not in doc.result.frames
        ]
        if missing:
            messages.append(f"{view['name']} · {len(missing)} unavailable hidden objects")
    from assembly.components.representation import representation_issues
    messages.extend(representation_issues(model))
    return messages


def clear_unavailable(doc):
    """Explicitly prune display overrides. Never silently rebind to a similarly named path."""
    design = doc.design
    data = design[ROOT].get("display", {})
    known = _keys(doc)
    for path in list(data.get("assignments", {})):
        if _subset(doc.model, path) is None:
            del data["assignments"][path]
    for path in list(data.get("appearance", {})):
        if path not in known:
            del data["appearance"][path]
    for view in data.get("views", []):
        view["hidden"] = [
            key
            for key in view["hidden"]
            if key in known or key.partition(".")[0] in doc.result.frames
        ]
    return doc.plan_design(design)


def canonical(work, uid):
    """Disambiguate a local feature pick from an occurrence path or datum."""
    key = uid.partition(":")[0]
    return work + "@" + key if key.startswith("F") and "@" not in key else key


def named_view(doc, name, state=None, *, action="Save"):
    design = doc.design
    if action != "Delete":
        if not state:
            raise ValueError("Choose a camera and visible layers")
        _view(state)
    _edit(design[ROOT].setdefault("display", {}), "views", name, action, state or {})
    return doc.plan_design(design)


def saved_view(doc, name):
    return next((v for v in doc.model.display.get("views", []) if v["name"] == name), None)


def set_hidden(doc, name, key, hide):
    design = doc.design
    entry = _collection(design[ROOT].get("display", {}), "views").get(name.casefold())
    if not entry:
        raise ValueError("Choose a saved view")
    hidden = set(entry["hidden"])
    if hide:
        hidden.add(key)
    else:
        hidden.discard(key)
    entry["hidden"] = sorted(hidden)
    return doc.plan_design(design)


def camera_state(doc, camera, focus, pan, scale, style, hidden, hidden_layers, flags, supports, *,
                 perspective=False):
    world = compose(doc.model.world[doc.work], Frame(tuple(focus), camera.x, camera.y, camera.z))
    return dict(
        camera=pose(world),
        projection="Perspective" if perspective else "Orthographic",
        pan=list(pan),
        scale=scale,
        style=style,
        hidden=sorted({canonical(doc.work, k) for k in hidden}),
        hidden_layers=sorted(hidden_layers),
        flags=dict(flags),
        supports=supports,
    )


def local_camera(doc, state):
    world = unpack(state["camera"])
    camera = relative(doc.model.world[doc.work], world)
    return camera.o, Frame((0, 0, 0), camera.x, camera.y, camera.z)


def find_components(doc, text="", field="All"):
    """Search unsuppressed paths, occurrence and definition names and typed attributes."""
    design = doc.design
    needle = text.strip().casefold().replace(" / ", "/")
    hits = []
    for path, occ in doc.model.occurrences.items():
        part = design[occ["definition"]]
        attributes = [
            f"{k}={a['value']}" for rec in (part, occ) for k, a in rec.get("attributes", {}).items()
        ]
        label = doc.model.label(path)
        options = dict(Name=[occ["name"], part["name"]], Path=[label, path], Attribute=attributes)
        values = (
            options.get(field)
            if field != "All"
            else [v for items in options.values() for v in items]
        )
        if values is None:
            raise ValueError("Choose a search field")
        if not needle or any(needle in v.casefold().replace(" / ", "/") for v in values):
            hits.append(
                dict(path=path, label=label, definition=part["name"], attributes=attributes)
            )
    return hits


def compare_assemblies(doc, first, second):
    """Compare active descendants by unique sibling name in their respective parent frames."""
    if first == second or first not in doc.model.owners or second not in doc.model.owners:
        raise ValueError("Choose two different assembly roots")
    design = doc.design
    changes = []

    def children(path):
        owner = doc.model.owners[path]
        result = {}
        for c in design[owner]["components"]:
            key = "/".join(filter(None, [path, c["id"]]))
            if key in doc.model.owners:
                result.setdefault(c["name"], []).append(key)
        return result

    def visit(a, b):
        left, right = children(a), children(b)
        for name in sorted(left.keys() | right.keys()):
            if len(left.get(name, [])) > 1 or len(right.get(name, [])) > 1:
                changes.append(("Ambiguous name", name, a, b))
                continue
            if name not in left:
                changes.append(("Added", name, "", right[name][0]))
                continue
            if name not in right:
                changes.append(("Removed", name, left[name][0], ""))
                continue
            old, new = left[name][0], right[name][0]
            if doc.model.owners[old] != doc.model.owners[new]:
                changes.append(("Different definition", name, old, new))
            f = relative(doc.model.world[a], doc.model.world[old])
            g = relative(doc.model.world[b], doc.model.world[new])
            if any(dist(x, y) > 1e-7 for x, y in zip(pose(f), pose(g))):
                changes.append(("Repositioned", name, old, new))
            visit(old, new)

    visit(first, second)
    return changes
