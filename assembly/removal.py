"""Inspect and remove occurrence records without deleting their part definitions."""

from dataclasses import dataclass, field

from core.design import index


MODES = ("Remove", "Suppress", "Exclude", "Remove pattern", "Keep copies")


@dataclass
class Impact:
    parent: str
    owner: str
    uses: list
    ids: set
    patterns: list = field(default_factory=list)
    retired: set = field(default_factory=set)
    mates: list = field(default_factory=list)
    arrangements: list = field(default_factory=list)
    views: list = field(default_factory=list)
    drives: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def _hits(value, ids):
    if isinstance(value, str):
        return any(k in ids for k in value.partition("@")[0].split("/"))
    if isinstance(value, dict):
        return any(_hits(v, ids) or _hits(k, ids) for k, v in value.items())
    if isinstance(value, list):
        return any(_hits(v, ids) for v in value)
    return False


def _selection(doc, design, members, parent):
    parent = doc.work if parent is None else parent
    if parent not in doc.model.owners:
        raise ValueError("Choose the parent of the occurrence")
    owner = doc.model.owners[parent]
    p = design[owner]
    ids = set(members)
    if not ids or not ids <= index(p["components"]).keys():
        raise ValueError("Select one or more components under the same parent")
    return Impact(parent, owner, doc.model.uses(owner), ids)


def removal_impact(doc, members, *, parent=None, mode="Remove", design=None):
    if mode not in MODES:
        raise ValueError("Choose a removal action")
    if design is None:
        design = doc.design
    plan = _selection(doc, design, members, parent)
    part = design[plan.owner]
    components = index(part["components"])
    selected = plan.ids.copy()
    for r in part.get("patterns", []):
        is_seed = r["seed"] in selected
        used = selected.intersection(r["members"])
        if not is_seed and not used:
            continue
        plan.patterns.append(r)
        if mode in ("Remove pattern", "Keep copies") and is_seed:
            plan.retired.update(c["id"] for c in r["retired"])
            if mode == "Remove pattern":
                plan.ids.update(components.keys() & set(r["members"]))
    if mode == "Suppress":
        # Generated members inherit suppression from their seed.
        changed = True
        while changed:
            before = len(plan.ids)
            for r in part.get("patterns", []):
                if r["seed"] in plan.ids:
                    plan.ids.update(components.keys() & set(r["members"]))
            changed = len(plan.ids) != before
    if plan.ids.intersection(doc.work.split("/")):
        raise ValueError("Make the parent the Work Part before removing its active branch")
    for m in part["mates"]:
        if m["moving"] in plan.ids or m["reference"] in plan.ids:
            if mode != "Suppress" or not m.get("suppressed"):
                plan.mates.append(m)
    affected_mates = set(index(plan.mates))
    plan.drives = [
        m
        for m in part["mates"]
        if m.get("motion", {}).get("source") in affected_mates and m["id"] not in affected_mates
    ]
    if mode != "Suppress":
        lost = set() if mode == "Exclude" else plan.ids | plan.retired
        plan.arrangements = [
            a
            for a in part.get("arrangements", [])
            if lost.intersection(index(a["components"]))
            or affected_mates.intersection(index(a["mates"]))
        ]
        plan.views = [
            view
            for view in part.get("explosions", [])
            if any(step["component"] in plan.ids for step in view["steps"])
        ]
    root = design["root"]
    for key, label in (
        ("display", "Saved displays and work contexts"),
        ("annotations", "3D annotations"),
        ("studies", "Clearance studies"),
    ):
        if _hits(root.get(key), plan.ids):
            plan.warnings.append(label + " may need updated selections.")
    return plan


def _validate_patterns(p, selected, plan, mode):
    if mode == "Suppress":
        return
    patterns = p.get("patterns", [])
    if mode == "Exclude":
        affected = set()
        for r in patterns:
            affected.update(plan.ids.intersection(r["members"]))
        if affected != plan.ids:
            raise ValueError("Exclude only driven pattern members. Keep the seed.")
    if mode in ("Keep copies", "Remove pattern") and not any(
        r["seed"] in selected for r in patterns
    ):
        raise ValueError("Select a pattern seed for this action")
    for r in list(patterns):
        if r["seed"] in plan.ids:
            if mode not in ("Keep copies", "Remove pattern") or r["seed"] not in selected:
                raise ValueError(r["name"] + " · The seed drives copies. Choose a pattern action.")
            patterns.remove(r)
            if mode == "Keep copies":
                for c in p["components"]:
                    if c.get("pattern") == r["id"]:
                        c.pop("pattern")
                        c.pop("station")
                        if c.pop("seed_suppressed", False):
                            c["suppressed"] = c.pop("before_seed", False)
            continue
        if r.get("layout") == "Reference" and plan.ids.intersection(r["options"]["carrier"]):
            raise ValueError(
                r["name"] + " · Keep its reference component or remove this pattern first"
            )
        hits = plan.ids.intersection(r["members"])
        if not hits:
            continue
        if mode != "Exclude":
            raise ValueError(r["name"] + " · Use exclusions to remove a driven member")
        slots = [r["members"].index(k) for k in hits]
        if r.get("layout"):
            r["skips"].extend(r["slots"][slot] for slot in slots)
        else:
            r["exclude"] = sorted(set(r["exclude"]) | {i + 2 for i in slots})


def _prune_views(part, plan):
    for view in plan.views:
        active = part.get("explosion", {})
        old = view["steps"]
        view["steps"] = [s for s in old if s["component"] not in plan.ids]
        if active.get("name") == view["name"]:
            active["step"] = sum(s["component"] not in plan.ids for s in old[: active["step"]])
            if not view["steps"]:
                part.pop("explosion")
        if not view["steps"]:
            part["explosions"].remove(view)


def remove_occurrences(
    doc,
    members,
    *,
    parent=None,
    mode="Remove",
    release=(),
    shared=False,
    update_arrangements=False,
    update_views=False,
    disconnect=False,
):
    """Plan one reversible transaction. Require a decision for every discarded relation."""
    selected = set(members)
    design = doc.design
    plan = removal_impact(doc, selected, parent=parent, mode=mode, design=design)
    p = design[plan.owner]
    if len(plan.uses) > 1 and not shared:
        raise ValueError("This parent has shared occurrences. Review all affected uses first.")
    if any(c.get("hand_driver") for c in p["components"] if c["id"] in plan.ids):
        raise ValueError("Edit the original assembly of the linked hand")
    if mode != "Suppress":
        for owner in design.values():
            for feature in owner["features"]:
                ctx = feature["args"].get("context")
                if isinstance(ctx, dict) and plan.ids.intersection(
                    [*ctx.get("origin", []), *ctx.get("destination", [])]
                ):
                    raise ValueError(
                        feature["name"]
                        + " · Repair or detach the linked geometry before removing this occurrence"
                    )
    _validate_patterns(p, selected, plan, mode)
    decisions = set(release)
    if decisions - index(plan.mates).keys():
        raise ValueError("Release only constraints that refer to the selection")
    missing = [m["name"] for m in plan.mates if m["id"] not in decisions]
    if missing:
        raise ValueError("Review the dependent constraints · " + ", ".join(missing))
    if plan.drives and not disconnect:
        raise ValueError(
            "Disconnect dependent drives · " + ", ".join(m["name"] for m in plan.drives)
        )
    if plan.arrangements and not update_arrangements:
        raise ValueError(
            "Update saved arrangements · " + ", ".join(a["name"] for a in plan.arrangements)
        )
    if plan.views and not update_views:
        raise ValueError(
            "Update the steps with missing components in "
            + ", ".join(v["name"] for v in plan.views)
        )
    for m in plan.drives:
        m.pop("motion", None)
    if mode == "Suppress":
        for c in p["components"]:
            if c["id"] in selected:
                if c.get("suppression_rule") or c.get("seed_suppressed"):
                    raise ValueError(c["name"] + " · Edit the suppression rule or seed")
                c["suppressed"] = True
        for m in p["mates"]:
            if m["id"] in decisions:
                m["suppressed"] = True
        return doc.plan_design(design)
    p["mates"] = [m for m in p["mates"] if m["id"] not in decisions]
    lost = set() if mode == "Exclude" else plan.ids | plan.retired
    p["components"] = [c for c in p["components"] if c["id"] not in lost]
    for a in plan.arrangements:
        a["components"] = [row for row in a["components"] if row["id"] not in lost]
        a["mates"] = [row for row in a["mates"] if row["id"] not in decisions]
    _prune_views(p, plan)
    return doc.plan_design(design)
