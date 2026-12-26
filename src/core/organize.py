"""History edits use stable references. An invalid edit never modifies the document."""

from .design import index, token


def find(part, uid):
    for collection in ("features", "groups", "components", "mates", "cuts"):
        item = index(part.get(collection, [])).get(uid)
        if item is not None:
            return collection, item
    raise ValueError("Select a feature, group, component or relation in the work part")


def rename(doc, uid, name):
    name = name.strip()
    if uid in doc.local_nodes:
        return doc._edit(uid, {"name": name})
    design = doc.design
    p = design[doc.target]
    if uid in ("", doc.target):
        p["name"] = name
    else:
        _, record = find(p, uid)
        record["name"] = name
    return doc.plan_design(design, uid)


def rename_many(doc, changes):
    """Update native names in one preview even when datums are part of the selection."""
    from .design import valid_name

    design = doc.design
    p = design[doc.target]
    nodes = doc.nodes
    entries = {**doc.local_nodes}
    for key in ("features", "groups", "components", "mates", "cuts"):
        entries.update(index(p.get(key, [])))
    if not changes or not set(changes) <= entries.keys():
        raise ValueError("Choose objects in the current Work Part")
    for uid, name in changes.items():
        obj = nodes[uid] if uid in nodes else entries[uid]
        obj["name"] = valid_name(name.strip())
    return doc.plan_design(design, next(iter(changes)), nodes=nodes)


def group(doc, name, members, uid=None, *, timestamped=None):
    from .feature_groups import consecutive

    ids = list(dict.fromkeys(members))
    design = doc.design
    p = design[doc.target]
    groups = p["groups"]
    existing = index(groups)
    available = set(doc.local_nodes) | set(index(p["features"])) | set(existing)
    if not ids or not set(ids) <= available:
        raise ValueError("Select one or more features in this part")
    if uid:
        item = existing.get(uid)
        if not item or item.get("body_group"):
            raise ValueError("Select an existing feature group")
        item.update(name=name.strip(), members=ids)
    else:
        uid = token("G")
        item = dict(id=uid, name=name.strip(), members=ids)
        groups.append(item)
    if timestamped is not None:
        item["timestamped"] = timestamped
    if item.get("timestamped"):
        consecutive(p, uid, doc.active.parents)
    return doc.plan_design(design, uid)


def ungroup(doc, uid):
    from .feature_groups import release

    design = doc.design
    p = design[doc.target]
    disband = uid in index(p["groups"])
    if not disband and not any(uid in g["members"] for g in p["groups"]):
        raise ValueError("Select a group or one of its members")
    release(p, uid, disband=disband)
    return doc.plan_design(design)


def modify(doc, uid, **settings):
    design = doc.design
    p = design[doc.target]
    kind, rec = find(p, uid)
    if kind == "cuts":
        if set(settings) != {"suppressed"}:
            raise ValueError("Edit the parent assembly cut to change its targets or tool")
        from assembly.operations import edit_cut

        return edit_cut(doc, uid, suppressed=settings["suppressed"])
    if kind == "components" and "suppressed" in settings:
        if rec.get("suppression_rule"):
            raise ValueError("Change the suppression rule for this component")
        if rec.get("seed_suppressed"):
            raise ValueError("Restore the pattern seed to make this member available")
    if "suppressed" in settings:
        if "before_parent" in rec:
            raise ValueError("Resume the suppressed parent feature first")
        if settings["suppressed"] is False:
            rec.pop("include_dependents",None)
        if rec.get("suppression_rule"):
            raise ValueError("Change the suppression rule on " + rec["name"])
        if "before_rollback" in rec:
            raise ValueError("Restore the timeline before editing " + rec["name"])
        if "before_group" in rec:
            raise ValueError("Resume the containing feature group first")
    if (
        "hidden" in settings
        and "before_group_hide" in rec
        and settings["hidden"] != rec.get("hidden")
    ):
        raise ValueError("Show the containing feature group first")
    if kind == "groups":
        if "color" in settings:
            from .feature_groups import expand

            ids = set(expand(index(p["groups"]), [uid]))
            for feature in p["features"]:
                if feature["id"] in ids:
                    feature["color"] = settings["color"]
        if set(settings) - {"name", "color", "hidden", "suppressed"}:
            raise ValueError("Choose a supported group property")
    rec.update(settings)
    return doc.plan_design(design, uid)


def reorder(doc, uid, delta):
    from .feature_groups import expand

    design = doc.design
    p = design[doc.target]
    kind, rec = find(p, uid)
    if kind == "groups":
        items = set(expand(index(p["groups"]), [uid]))
        if not items <= index(p["features"]).keys():
            raise ValueError("Keep reference datums before the feature timeline")
        records = p["features"]
        active = [r for r in records if r["id"] in items]
        old = records.index(active[0])
        if records[old : old + len(active)] != active:
            raise ValueError("Change this group to Timestamped before moving separated members")
    else:
        records = p[kind]
        active = [rec]
        old = records.index(rec)
    if records is p["features"] and any("before_rollback" in f for f in records):
        raise ValueError("Roll Forward before reordering modeling features")
    pos = max(0, min(len(records) - len(active), old + delta))
    del records[old : old + len(active)]
    records[pos:pos] = active
    return doc.plan_design(design, uid)


def remove(doc, uid):
    design = doc.design
    p = design[doc.target]
    nodes = doc.nodes
    if uid in doc.local_nodes:
        del nodes[uid]
        if uid in p["datums"]:
            p["datums"].remove(uid)
    else:
        kind, rec = find(p, uid)
        if kind == "groups":
            return ungroup(doc, uid)
        if kind == "components":
            from assembly.components.structure import remove_occurrences

            return remove_occurrences(doc, [uid])
        if kind == "cuts":
            from assembly.operations import edit_cut

            return edit_cut(doc, uid, delete=True)
        p[kind].remove(rec)
        if kind == "features" and rec.get("op") in ("tube_route", "harness_route"):
            from routing.commands import prune

            prune(design, doc.target, uid)
        if kind == "features" and rec.get("op") in ("frame_member", "frame_trim", "fillet_weld"):
            from structures.commands import prune as prune_members

            prune_members(design, doc.target, uid)
    for record in p["features"]:
        consumed = record["args"].get("consumed_inputs", [])
        if uid in consumed:
            consumed.remove(uid)
    from .feature_groups import release

    release(p, uid)
    return doc.plan_design(design, nodes=nodes)


def rollback(doc, uid=None):
    """Keep the existing suppression state during a reversible roll back."""
    design = doc.design
    make_current(design[doc.target], uid)
    return doc.plan_design(design, uid or "")


def make_current(part, uid):
    """Apply a timeline position within the caller’s staged graph."""
    records = part["features"]
    if uid and uid not in index(records):
        raise ValueError("Select a modeling feature")
    after = False
    for rec in records:
        if after:
            rec.setdefault("before_rollback", rec.get("suppressed", None))
            rec["suppressed"] = True
        elif "before_rollback" in rec:
            was = rec.pop("before_rollback")
            if was is None:
                rec.pop("suppressed", None)
            else:
                rec["suppressed"] = was
        after = after or rec["id"] == uid
