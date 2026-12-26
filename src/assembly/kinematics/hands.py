"""Handed subassemblies with proper component rotations and exact mirrored geometry."""

from copy import deepcopy
from core.design import packed_shape, part, feature, component, token, index
from core.frames import children, ABS
from core.rigid import mirrored, pose, unpack
from assembly.constraints.relations import category, labels
from assembly.constraints.constraint_refs import resolve

MIRROR = children(ABS)["YZ"]


def reflected(f):
    return mirrored(f, MIRROR)


def anchor(doc, design, pid, source, key, linked):
    if key == "ABS":
        return key
    p = design[pid]
    records = p.setdefault("hand_anchors", [])
    for ref in records:
        if ref["original"] == key:
            return ref["key"]
    src = doc.model.parts[source]
    try:
        frame = resolve(src, key)
    except (KeyError, ValueError) as exc:
        raise ValueError("Resolve the original mate before mirroring its component") from exc
    kind = category(doc.nodes, key)
    role = {"csys": "CSYS", "point": "Point", "axis": "Axis", "plane": "Plane"}[kind]
    uid = token("R")
    owner, _, suffix = key.partition(".")
    label = labels(doc, source).get(owner, owner)
    rec = dict(
        key=uid + "." + role,
        original=key,
        name="Opposite " + label + (" · " + suffix if suffix else ""),
    )
    if linked:
        rec["source"] = source
    else:
        rec["pose"] = pose(reflected(frame))
    records.append(rec)
    return rec["key"]


def opposite(doc, design, source, name, linked, *, memo=None, display_ids=None):
    """Clone each referenced definition once, so repeated subparts stay shared."""
    from FreeCAD import Vector

    memo = {} if memo is None else memo
    if source in memo:
        return memo[source]
    body_count = 0

    def copy_part(key, title):
        nonlocal body_count
        if key in memo:
            return memo[key]
        memo[key] = pid = token("P")
        design[pid] = p = part(title)
        original = design[key]
        if linked:
            p["hand_source"] = dict(source=key, series=next(iter(memo.values())))
        for field in ("attributes", "materials"):
            if field in original:
                p[field] = deepcopy(original[field])
        built = doc.model.parts[key]
        members = {}
        for fid, r in built.outputs.items():
            shape = built.shapes[fid]
            if not shape.Faces:
                continue
            body_count += 1
            if linked:
                item = feature(
                    "linked",
                    r["name"],
                    dict(definition=key, feature=fid, reflect=True),
                    hand_body=True,
                )
            else:
                item = feature(
                    "imported",
                    r["name"],
                    dict(brep=packed_shape(shape.mirror(Vector(), Vector(1, 0, 0)))),
                )
            for field in ("color", "attributes", "density", "material", "hidden", "construction"):
                if field in r:
                    item[field] = deepcopy(r[field])
            p["features"].append(item)
            members[fid] = item["id"]
        ids = {}
        children = index(original["components"])
        for cid, src in children.items():
            child = src["definition"]
            new = copy_part(child, (design[child]["name"] + " opposite")[:100])
            f = built.poses.get(cid) or unpack(src["pose"])
            use = component(new, src["name"], reflected(f), fixed=bool(src.get("fixed")))
            for field in ("hidden", "suppressed", "attributes"):
                if field in src:
                    use[field] = deepcopy(src[field])
            if linked:
                use["hand_driver"] = {
                    "owner": key,
                    "member": cid,
                    "definition": child,
                    "target": new,
                }
            elif src.get("pattern"):
                use["fixed"] = True
            ids[cid] = use["id"]
            p["components"].append(use)
        if display_ids is not None:
            from assembly.components.reference_sets import opposite_sets

            display_ids.update(ids)
            opposite_sets(original, p, {**members, **ids})
        if not linked:
            joint_ids = {m["id"]: token("M") for m in original["mates"]}
            for m in original["mates"]:
                mate = deepcopy(m)
                mate.update(
                    id=joint_ids[m["id"]],
                    moving=ids[m["moving"]],
                    reference=ids.get(m["reference"], ""),
                )
                for member, role in (("moving", "local"), ("reference", "remote")):
                    old = children[m[member]]["definition"] if m[member] else key
                    for field in (role, role + "2") + (("about",) if member == "reference" else ()):
                        if m.get(field):
                            mate[field] = anchor(doc, design, memo[old], old, m[field], False)
                if mate.get("bond"):
                    mate["bond"] = pose(reflected(unpack(mate["bond"])))
                if mate["kind"] == "Cylindrical":
                    mirror_cylindrical(mate)
                if (
                    mate["kind"] in ("Lock rotation", "Rigid", "Slide")
                    or mate.get("lock")
                    or mate.get("about")
                ):
                    if m["kind"] == "Angle" and m.get("lock"):
                        raise ValueError(
                            "Resolve locked angular constraint " + m["name"] + " before mirror"
                        )
                    mate["angle"] = _negative(m.get("angle", 0))
                if mate.get("motion"):
                    _mirror_motion(mate, joint_ids, index(original["mates"]))
                p["mates"].append(mate)
        return pid

    key = copy_part(source, name)
    if not body_count:
        raise ValueError("An opposite-hand part needs a body")
    return key


def update_anchors(p, result, build):
    for entry in p.get("hand_anchors", []):
        if "pose" in entry:
            frame = unpack(entry["pose"])
        else:
            built = build(entry["source"])
            try:
                frame = reflected(resolve(built, entry["original"]))
            except (KeyError, ValueError) as exc:
                raise ValueError(entry["name"] + " · Missing mirrored support") from exc
        result.frames[entry["key"]] = frame


def update_placements(p, build, design):
    if p.get("hand_source"):
        source = p["hand_source"]["source"]
        build(source)
        # Reference patterns can materialize new occurrences only after their
        # carrier's feature history has been evaluated. Their parts already exist.
        if any(r.get("layout") == "Reference" for r in design[source].get("patterns", ())):
            _sync_children(p, design, _table(design), allow_new=False)
    for c in p["components"]:
        driver = c.get("hand_driver")
        if not driver:
            continue
        key, cid = driver["owner"], driver["member"]
        src = index(design[key]["components"]).get(cid)
        if not src and p.get("hand_source") and source == key:
            c["suppressed"] = True
            continue
        if not src or src["definition"] != driver["definition"]:
            raise ValueError(
                c["name"] + " · A linked opposite-hand member needs its original component"
            )
        original = build(key)
        c["fixed"] = True
        c["suppressed"] = cid not in original.poses
        if not c["suppressed"]:
            c["pose"] = pose(reflected(original.poses[cid]))


def _negative(value):
    return -value if isinstance(value, (int, float)) else "-(" + value + ")"


def mirror_cylindrical(mate):
    """Both reference frames have changed handedness. Axial travel keeps its sign."""
    if "angle" in mate:
        mate["angle"] = _negative(mate["angle"])
    lo = mate.pop("angle_minimum", None)
    hi = mate.pop("angle_maximum", None)
    if hi is not None:
        mate["angle_minimum"] = _negative(hi)
    if lo is not None:
        mate["angle_maximum"] = _negative(lo)


def _mirror_motion(mate, ids, original):
    """A reflected rotation changes sign. An axial translation does not."""
    data = mate["motion"]
    turn = mate["kind"] == "Hinge"
    if turn:
        for field in ("value", "phase"):
            if field in data:
                data[field] = _negative(data[field])
        lo, hi = data.pop("minimum", None), data.pop("maximum", None)
        if hi is not None:
            data["minimum"] = _negative(hi)
        if lo is not None:
            data["maximum"] = _negative(lo)
    if "source" in data:
        source = data["source"]
        data["source"] = ids[source]
        if (original[source]["kind"] == "Hinge") != turn:
            data["reverse"] = not data.get("reverse", False)


def _table(design):
    lookup = {}
    for pid, p in design.items():
        spec = p.get("hand_source")
        if not spec:
            continue
        key = spec["series"], spec["source"]
        if key in lookup or pid == key[1] or not all(k in design for k in key):
            raise ValueError(p["name"] + " · Restore the original linked definition")
        lookup[key] = pid
    return lookup


def _sync_children(p, design, lookup, *, allow_new):
    source = p["hand_source"]["source"]
    series = p["hand_source"]["series"]
    owner = design[source]
    partners = {}
    for item in p["components"]:
        rule = item.get("hand_driver")
        if rule:
            if (
                rule["owner"] != source
                or rule["member"] in partners
                or item["definition"] != rule.get("target", item["definition"])
            ):
                raise ValueError(item["name"] + " · Repair the linked opposite member")
            partners[rule["member"]] = item
    for item in owner["components"]:
        reference = item["definition"]
        if reference not in design:
            raise ValueError(item["name"] + " · Missing source definition")
        if item.get("deformation"):
            raise ValueError(
                item["name"]
                + " · A nested installed size requires a separate part before mirroring"
            )
        key = series, reference
        if key not in lookup:
            if not allow_new or len(design) >= 20000:
                raise ValueError(item["name"] + " · Rebuild the original source member")
            lookup[key] = token("P")
            fresh = part((design[reference]["name"] + " opposite")[:100])
            fresh["hand_source"] = dict(source=reference, series=series)
            for field in ("attributes", "materials"):
                if field in design[reference]:
                    fresh[field] = deepcopy(design[reference][field])
            design[lookup[key]] = fresh
        target = lookup[key]
        cid = item["id"]
        if cid not in partners:
            use = component(target, item["name"], fixed=True)
            for field in ("hidden", "attributes", "color"):
                if field in item:
                    use[field] = deepcopy(item[field])
            p["components"].append(use)
        else:
            use = partners[cid]
            if use["hand_driver"]["definition"] == reference and use["definition"] != target:
                raise ValueError(item["name"] + " · Restore the missing opposite definition")
            use["definition"] = target
        use["hand_driver"] = dict(owner=source, member=cid, definition=reference, target=target)


def synchronize(design):
    """Expand each linked series exactly once per source definition, before graph validation."""
    lookup = _table(design)
    visited = set()
    visiting = set()

    def visit(pid):
        if pid in visited:
            return
        if pid in visiting or len(visiting) > 60:
            raise ValueError("Circular or over-deep linked assembly")
        visiting.add(pid)
        p = design[pid]
        if p.get("hand_source"):
            reference = p["hand_source"]["source"]
            visit(reference)
            _sync_children(p, design, lookup, allow_new=True)
        for item in p["components"]:
            if item["definition"] not in design:
                raise ValueError(item["name"] + " · Restore the missing linked member")
            visit(item["definition"])
        visiting.remove(pid)
        visited.add(pid)

    for pid in list(lookup.values()):
        visit(pid)


def update_geometry(p, build):
    """Track the current output bodies while preserving the identity of an extended feature chain."""
    source = p["hand_source"]["source"]
    state = build(source)
    old = {f["args"]["feature"]: f for f in p["features"] if f.get("hand_body")}
    local = [f for f in p["features"] if not f.get("hand_body")]
    links = []
    outputs = {fid: rec for fid, rec in state.outputs.items() if state.shapes[fid].Faces}
    if old and not outputs:
        raise ValueError(p["name"] + " · Restore the source body for this linked hand")
    for fid, rec in outputs.items():
        previous = old.pop(fid, None)
        if previous is None:
            seen = set()
            stack = [fid]
            while stack:
                uid = stack.pop()
                if uid in seen:
                    continue
                seen.add(uid)
                stack.extend(state.parents.get(uid, ()))
            candidates = (seen & old.keys()) - outputs.keys()
            if len(candidates) == 1:
                previous = old.pop(next(iter(candidates)))
        args = dict(definition=source, feature=fid, reflect=True)
        if previous is None:
            previous = feature("linked", rec["name"], args, hand_body=True)
            for field in ("color", "attributes", "density", "material", "hidden", "construction"):
                if field in rec:
                    previous[field] = deepcopy(rec[field])
        else:
            previous["args"] = args
        links.append(previous)
    p["features"] = links + local
