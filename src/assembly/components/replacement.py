"""Dependency checks for replacing occurrences without discarding mates by accident."""

from collections import defaultdict, deque

from core.design import ROOT, index
from assembly.kinematics.pose_review import difference
from assembly.constraints.constraint_refs import resolve, edge_kind
from assembly.constraints.relations import category

POLICIES = ("Keep", "Suppress", "Release")


def affected(part, ids):
    """Include rigid bonds and inactive constraints, even without transferable geometry."""
    return {m["id"]: m for m in part["mates"] if m["moving"] in ids or m["reference"] in ids}


def impact(part, decisions):
    released = {key for key, value in decisions.items() if value == "Release"}
    suppressed = {key for key, value in decisions.items() if value == "Suppress"}
    arrangements = [
        a for a in part.get("arrangements", ()) if released.intersection(index(a["mates"]))
    ]
    dependents = defaultdict(list)
    for m in part["mates"]:
        parent = m.get("motion", {}).get("source")
        if parent:
            dependents[parent].append(m)
    removed = set(released)
    pending = deque(sorted(released))
    drives = []
    # A suppressed joint still exists. Its active follower needs an explicit
    # decision, or the motion will no longer solve.
    for key in sorted(suppressed):
        for m in dependents[key]:
            if m["id"] not in removed and m["id"] not in suppressed and not m.get("suppressed"):
                removed.add(m["id"])
                pending.append(m["id"])
                drives.append(m)
    while pending:
        key = pending.popleft()
        for m in dependents[key]:
            if m["id"] not in removed:
                removed.add(m["id"])
                pending.append(m["id"])
                drives.append(m)
    return arrangements, drives


def apply_choices(part, ids, decisions, *, update_arrangements=False, disconnect=False):
    if set(decisions) - affected(part, ids).keys() or any(
        v not in POLICIES for v in decisions.values()
    ):
        raise ValueError("Choose Keep, Suppress or Release for a constraint on this selection")
    arranged, drives = impact(part, decisions)
    if arranged and not update_arrangements:
        raise ValueError(
            "Update saved arrangements before releasing constraints · "
            + ", ".join(a["name"] for a in arranged)
        )
    if drives and not disconnect:
        raise ValueError(
            "Disconnect affected joint drives or keep the original driver · "
            + ", ".join(m["name"] for m in drives)
        )
    released = {key for key, value in decisions.items() if value == "Release"}
    for m in drives:
        m.pop("motion", None)
    for m in part["mates"]:
        if decisions.get(m["id"]) == "Suppress":
            m["suppressed"] = True
    part["mates"] = [m for m in part["mates"] if m["id"] not in released]
    for arrangement in arranged:
        arrangement["mates"] = [row for row in arrangement["mates"] if row["id"] not in released]
    return released


def reference(nodes, target, m, ref, key):
    if not isinstance(key, str) or not key:
        raise ValueError(m["name"] + " · Match the missing replacement reference")
    if category(nodes, key) != category(nodes, m[ref]):
        raise ValueError(m["name"] + " · Choose a compatible replacement reference")
    if edge_kind(key) and ref in ("seat", "station"):
        raise ValueError(m["name"] + " · Choose a named pattern reference")
    try:
        resolve(target, key)
        if ref == "station":
            from core.topology import named_axis

            if not named_axis(key.partition(".")[2]):
                raise ValueError("Choose the axis of a hole or pattern")
        if m.get("kind") == "Fit":
            from assembly.constraints.fit import wall

            wall(target, key)
    except (KeyError, ValueError) as exc:
        raise ValueError(m["name"] + " · Match the missing replacement reference") from exc


def overrides(design, ids):
    table = design[ROOT].get("display", {}).get("assignments", {})
    return {path: r for path, r in table.items() if ids.intersection(path.split("/"))}


def assign(doc, design, owner, ids, source, definition, choice):
    """None matches existing names, an empty string explicitly restores the full model."""
    active = overrides(design, ids)
    if not active and choice in ("", None):
        return
    if choice is not None and not isinstance(choice, str):
        raise ValueError("Choose a reference set for the replacement")
    table = design[ROOT].setdefault("display", {}).setdefault("assignments", {})
    if choice == "":
        for path in active:
            del table[path]
        return
    for path, entry in active.items():
        if path.split("/")[-1] not in ids:
            raise ValueError(
                "Nested display overrides would lose their paths. Choose Full model to clear them."
            )
        if entry["owner"] != source:
            raise ValueError(
                "A reference set belongs to an old definition. Choose Full model to clear it."
            )
    paths = set(active)
    if choice:
        paths.update(
            "/".join(filter(None, (prefix, k)))
            for prefix in doc.model.uses(owner)
            for k in ids
            if k in doc.model.parts[owner].poses
        )
    state = doc.model.parts[definition]
    available = set(state.outputs) | index(design[definition]["components"]).keys()
    for path in paths:
        name = choice or active[path]["name"]
        members = doc.model.subsets.get((definition, name))
        if not members or not members <= available:
            raise ValueError(name + " · Choose a complete replacement reference set or Full model")
        table[path] = dict(owner=definition, name=name)


def moved(doc, change, owner):
    """Linear and angular pose differences in the replaced component's parent."""
    prior = doc.model.parts[owner]
    after = change.model.parts[owner]
    for cid, f in prior.poses.items():
        if cid not in after.poses:
            continue
        delta = difference(f, after.poses[cid])
        if delta:
            yield (cid, *delta)
