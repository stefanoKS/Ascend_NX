"""Move a selection with its rigid partners or copy its internal assembly relations."""

from copy import deepcopy
from math import dist

from core.design import index, token
from core.rigid import compose, inverse, pose, relative, unpack
from assembly.configuration import regroup_patterns, extra_ids
from assembly.solver import mate


COPY_MODES = ("Free", "Internal mates", "Bond as group")


def grip_steps(frame, steps, q, frames, pivot=None):
    """Apply incremental local twists about the optional fixed parent-space pivot."""
    from core.features import apply_motions
    from core.frames import Frame, sub

    def resolve(key, _):
        return frames[key]

    if pivot is None:
        return apply_motions(frame, steps, q, resolve, [])
    if len(steps) > 64:
        raise ValueError("Limit each placement to 64 positioning steps")
    for step in steps:
        before = frame
        frame = apply_motions(frame, [step], q, resolve, [])
        if step["type"] == "rotate":
            # Preserve the pivot's local coordinates across the change in basis.
            origin = sub(pivot, frame.vector(before.local_point(pivot)))
            frame = Frame(origin, frame.x, frame.y, frame.z)
    return frame


def members(doc, lead, more, rigid=False):
    ids = dict.fromkeys((lead, *more))
    if not ids.keys() <= doc.active.poses.keys():
        raise ValueError("Select active components of the Work Part")
    if rigid:
        graph = doc.design[doc.target]
        while True:
            old = len(ids)
            for m in graph["mates"]:
                if m.get("suppressed") or not m.get("reference"):
                    continue
                kind = m.get("inferred", m["kind"])
                if kind not in ("Bond", "Rigid") and not (
                    kind in ("Hinge", "Concentric") and m.get("lock")
                ):
                    continue
                a, b = m["moving"], m["reference"]
                if (a in ids or b in ids) and a in doc.active.poses and b in doc.active.poses:
                    ids[a] = ids[b] = None
            if len(ids) == old:
                break
    return tuple(ids)


def duplicate(doc, lead, goal, *, more=(), mode="Free", copy_sets=True):
    """Every copy uses a new occurrence ID and the existing part definition."""
    from assembly.actions import remap

    if mode not in COPY_MODES:
        raise ValueError("Choose a supported copy mode")
    selected = members(doc, lead, more)
    graph = doc.design
    owner = graph[doc.target]
    existing = index(owner["components"])
    ids = set(selected)
    transform = compose(goal, inverse(doc.active.poses[lead]))
    expanded = {}
    if mode == "Internal mates":
        ids = regroup_patterns(deepcopy(owner), expanded, ids, inverse(transform))
    mapping = {key: token("C") for key in ids}
    mapping.update(extra_ids(expanded))
    internal = [m for m in owner["mates"] if m["moving"] in ids and m["reference"] in ids]
    mapping.update({m["id"]: token("M") for m in internal})
    expected = {}
    for key in [*selected, *(k for k in existing if k in ids and k not in selected)]:
        old = existing[key]
        item = remap(old, mapping)
        item["name"] = item["name"][:95] + " copy"
        item["fixed"] = False
        for field in ("placement_rule", "hand_driver", "mirror_rule"):
            item.pop(field, None)
        if mode != "Internal mates":
            for field in (
                "pattern",
                "station",
                "before_seed",
                "seed_suppressed",
                "suppression_rule",
                "before_rule",
            ):
                item.pop(field, None)
        frame = doc.active.poses.get(key) or unpack(item["pose"])
        item["pose"] = pose(compose(transform, frame))
        if key in doc.active.poses:
            expected[item["id"]] = item["pose"]
        owner["components"].append(item)
    if mode == "Internal mates":
        for relation in internal:
            driver = relation.get("motion", {}).get("source")
            if driver and driver not in mapping:
                raise ValueError(
                    relation["name"] + " · Include the driving joint or choose a free copy"
                )
            rule = remap(relation, mapping)
            rule["name"] = rule["name"][:95] + " copy"
            owner["mates"].append(rule)
        for rule in expanded.get("patterns", []):
            copied = remap(rule, mapping)
            names = {r["name"].casefold() for r in owner["patterns"]}
            name = rule["name"][:88] + " copy"
            i = 1
            while name.casefold() in names:
                i += 1
                name = rule["name"][:88] + f" copy {i}"
            copied["name"] = name
            owner["patterns"].append(copied)
    if mode == "Bond as group":
        if len(selected) < 2:
            raise ValueError("Select two or more components to bond the copies")
        for key in selected[1:]:
            link = relative(doc.active.poses[lead], doc.active.poses[key])
            owner["mates"].append(
                mate(
                    "Bond",
                    mapping[key],
                    mapping[lead],
                    "ABS",
                    "ABS",
                    bond=pose(link),
                    name=existing[key]["name"][:80] + " copy bond",
                )
            )
    if copy_sets:
        from assembly.components.reference_sets import assignments

        assignments(doc, graph, {k: mapping[k] for k in ids})
    change = doc.plan_design(graph, mapping[lead])
    poses = change.model.parts[doc.target].poses
    for cid, requested in expected.items():
        if cid not in poses or any(dist(a, b) > 1e-6 for a, b in zip(requested, pose(poses[cid]))):
            raise ValueError(
                "The copied group cannot retain its requested pose. Check its internal constraints."
            )
    return change
