"""Restructure components while preserving world poses and explicit relationships."""

from copy import deepcopy
from dataclasses import dataclass, field
from math import dist

from core.design import index, token
from core.rigid import relative, pose, unpack
from assembly.actions import remap
from assembly.configuration import extra_ids, regroup_patterns
from .removal import removal_impact as removal_impact, remove_occurrences as remove_occurrences
from .structure_paths import follow_paths


def path_under(parent, child):
    return "/".join(filter(None, (parent, child)))


def targets(doc, source=None):
    owner = doc.model.owners[source] if source is not None else doc.target
    return [p for p in doc.model.world if doc.model.owners[p] != owner]


@dataclass
class Transfer:
    source: str
    destination: str
    ids: set
    patterns: list
    transform: object
    affected: list = field(default_factory=list)
    internal: list = field(default_factory=list)
    external: list = field(default_factory=list)
    arrangements: list = field(default_factory=list)
    exploded: list = field(default_factory=list)
    options: dict = field(default_factory=dict)


def _external_choices(doc, graph, source, destination, ids, m):
    """Only another occurrence of the same definition carries identical references."""
    moving = m["moving"] in ids
    parent = destination if moving else source
    original = graph[doc.model.owners[source]]
    if m["reference"]:
        previous = index(original["components"])[m["reference"]]["definition"]
    else:
        previous = doc.model.owners[source]
    return [
        (c["id"], c["name"])
        for c in graph[doc.model.owners[parent]]["components"]
        if c["definition"] == previous
        and c["id"] not in ids
        and c["id"] != m["moving"]
        and c["id"] in doc.model.at(parent).poses
    ]


def transfer_impact(doc, members, destination, *, source=None, copy=False, design=None):
    source = doc.work if source is None else source
    if source not in doc.model.owners or destination not in targets(doc, source):
        raise ValueError("Choose a different active assembly as the destination")
    graph = doc.design if design is None else design
    model = doc.model
    owner = model.owners[source]
    new = model.owners[destination]
    part = graph[owner]
    entries = index(part["components"])
    ids = set(members)
    if not ids or not ids.issubset(model.at(source).poses):
        raise ValueError("Select one or more active children of the source assembly")
    transform = relative(model.world[source], model.world[destination])
    grouped = {}
    ids = regroup_patterns(deepcopy(part), grouped, ids, transform)
    if any(entries[cid].get("hand_driver") for cid in ids):
        raise ValueError("Linked members belong to their mirrored subassembly")
    if any(entries[cid].get("placement_rule") for cid in ids):
        raise ValueError("Remove the parent placement rule before transferring its component")
    if ids.intersection(destination.split("/")):
        raise ValueError("An assembly cannot contain itself")
    if not copy and ids.intersection(doc.work.split("/")):
        raise ValueError("Make the source parent the Work Part before moving its active branch")
    plan = Transfer(source, destination, ids, grouped.get("patterns", []), transform)
    for pid in [new] if copy else [owner, new]:
        paths = model.uses(pid)
        if len(paths) > 1:
            plan.affected.extend(paths)
    for m in part["mates"]:
        moving = m["moving"] in ids
        remote = m["reference"] in ids
        if not moving and (not remote or copy):
            continue
        rule = deepcopy(m)
        if moving and remote:
            pass
        elif moving and m["reference"] and path_under(source, m["reference"]) == destination:
            rule["reference"] = ""
        elif moving and not m["reference"] and source and source.rpartition("/")[0] == destination:
            rule["reference"] = source.split("/")[-1]
        else:
            plan.external.append(rule)
            plan.options[m["id"]] = _external_choices(doc, graph, source, destination, ids, m)
            continue
        plan.internal.append(rule)
    all_components = ids | {c["id"] for r in plan.patterns for c in r["retired"]}
    mates = set(index(plan.internal + plan.external))
    plan.arrangements = [
        a
        for a in part.get("arrangements", [])
        if all_components.intersection(index(a["components"]))
        or mates.intersection(index(a["mates"]))
    ]
    if not copy:
        plan.exploded = [
            view["name"]
            for view in part.get("explosions", [])
            if any(s["component"] in ids for s in view["steps"])
        ]
    return plan


def _relations(doc, plan, detach, mapping):
    migrated = list(plan.internal)
    retained = {}
    unresolved = []
    if not (set(mapping) | detach) <= index(plan.external).keys() or set(mapping) & detach:
        raise ValueError("Choose one resolution for each external constraint")
    for m in plan.external:
        mid = m["id"]
        if mid in detach:
            continue
        if mid not in mapping:
            unresolved.append(m["name"])
            continue
        ref = mapping[mid]
        if ref not in dict(plan.options[mid]):
            raise ValueError(m["name"] + " · Choose a matching reference occurrence")
        m["reference"] = ref
        moving = m["moving"] in plan.ids
        if m["kind"] == "Bond":
            parent = plan.destination if moving else plan.source
            basis = doc.model.world[path_under(parent, ref)]
            placed = doc.model.world.get(path_under(plan.source, m["moving"]))
            if placed is None:
                raise ValueError(m["name"] + " · Restore the component before remapping its bond")
            m["bond"] = pose(relative(basis, placed))
        if moving:
            migrated.append(m)
        else:
            retained[mid] = m
    if unresolved:
        raise ValueError("External constraints need a decision · " + ", ".join(unresolved))
    return migrated, retained


def _convert(item, mapping, frame):
    updated = remap(item, mapping)
    updated["pose"] = pose(relative(frame, unpack(item["pose"])))
    return updated


def _snapshots(dst, plan, mapping, migrated, detach, copy):
    moved = {m["id"] for m in migrated}
    ids = plan.ids | {c["id"] for r in plan.patterns for c in r["retired"]}
    for entry in plan.arrangements:
        components = [
            _convert(row, mapping, plan.transform)
            for row in entry["components"]
            if row["id"] in ids
        ]
        mates = [remap(row, mapping) for row in entry["mates"] if row["id"] in moved]
        if not copy:
            entry["components"] = [row for row in entry["components"] if row["id"] not in ids]
            entry["mates"] = [row for row in entry["mates"] if row["id"] not in moved | detach]
        if not components and not mates:
            continue
        arrangements = dst.setdefault("arrangements", [])
        current = next(
            (a for a in arrangements if a["name"].casefold() == entry["name"].casefold()), None
        )
        if not current:
            current = dict(name=entry["name"], components=[], mates=[])
            arrangements.append(current)
        current["components"].extend(components)
        current["mates"].extend(mates)


def _check_pose(model, built, before, after, name):
    a, b = model.world.get(before), built.world.get(after)
    if a is None and b is None:
        return
    if a is None or b is None or any(dist(s, t) > 1e-6 for s, t in zip(pose(a), pose(b))):
        raise ValueError("Cannot retain the location of " + name + ". Review the mapped relations.")


def finish_group(doc, design, subassembly, added, ids, frame, arrangements):
    """Use the same arrangement and path policy when creating the destination."""
    part = design[doc.target]
    target = path_under(doc.work, added["id"])
    rules = subassembly.get("patterns", [])
    plan = Transfer(doc.work, target, ids, rules, frame)
    transferred = ids | {c["id"] for r in rules for c in r["retired"]}
    plan.arrangements = [
        a for a in part.get("arrangements", []) if transferred.intersection(index(a["components"]))
    ]
    if plan.arrangements:
        if not arrangements:
            raise ValueError(
                "Transfer saved arrangements · " + ", ".join(a["name"] for a in plan.arrangements)
            )
        _snapshots(subassembly, plan, {}, subassembly["mates"], set(), False)
    follow_paths(design, doc.model, doc.work, target, ids, set(index(rules)))
    result = doc.plan_design(design, added["id"])
    for c in subassembly["components"]:
        _check_pose(
            doc.model,
            result.model,
            path_under(doc.work, c["id"]),
            path_under(target, c["id"]),
            c["name"],
        )
    return result


def reparent(
    doc,
    members,
    destination,
    *,
    source=None,
    detach=(),
    mapping=None,
    shared=False,
    copy=False,
    arrangements=False,
):
    """Move or copy between assemblies. Preserve the exact selected pair of world frames."""
    design = doc.design
    model = doc.model
    plan = transfer_impact(doc, members, destination, source=source, copy=copy, design=design)
    source = plan.source
    src, dst = design[model.owners[source]], design[model.owners[destination]]
    if plan.affected and not shared:
        raise ValueError("The change affects multiple occurrences. Review the shared edit first.")
    if plan.exploded:
        raise ValueError("Update the affected exploded steps first · " + ", ".join(plan.exploded))
    if plan.arrangements and not copy and not arrangements:
        raise ValueError(
            "Transfer saved arrangements · " + ", ".join(a["name"] for a in plan.arrangements)
        )
    detach = set(detach)
    migrated, retained = _relations(doc, plan, detach, mapping or {})
    old = index(src["components"])
    new_ids = {}
    if copy:
        new_ids.update({cid: token("C") for cid in plan.ids})
        new_ids.update({m["id"]: token("M") for m in migrated})
        new_ids.update(extra_ids({"patterns": plan.patterns}))
    moved = set(index(migrated))
    if not copy:
        src["components"] = [c for c in src["components"] if c["id"] not in plan.ids]
        src["mates"] = [
            retained.get(m["id"], m) for m in src["mates"] if m["id"] not in moved | detach
        ]
        if plan.patterns:
            src["patterns"] = [r for r in src["patterns"] if r["id"] not in index(plan.patterns)]
    for r in plan.patterns:
        rule = remap(r, new_ids)
        names = {a["name"].casefold() for a in dst.get("patterns", [])}
        n = 1
        while rule["name"].casefold() in names:
            n += 1
            rule["name"] = r["name"][:90] + " " + str(n)
        dst.setdefault("patterns", []).append(rule)
    if arrangements:
        _snapshots(dst, plan, new_ids, migrated, detach, copy)
    added = {}
    for cid, c in old.items():
        if cid not in plan.ids:
            continue
        item = remap(c, new_ids)
        if copy:
            item["name"] = item["name"][:95] + " copy"
        local = model.at(source).poses.get(cid) or unpack(c["pose"])
        item["pose"] = pose(relative(plan.transform, local))
        dst["components"].append(item)
        added[cid] = item["id"]
    dst["mates"].extend(remap(m, new_ids) for m in migrated)
    for part in (src, dst):
        valid = set(index(part["mates"]))
        for m in part["mates"]:
            driver = m.get("motion", {}).get("source")
            if driver and driver not in valid:
                raise ValueError(
                    m["name"] + " · Move both coupled joints together or disconnect the drive"
                )
    if not copy:
        follow_paths(design, model, source, destination, plan.ids, set(index(plan.patterns)))
    choice = path_under(destination, next(iter(added.values())))
    result = doc.plan_design(design, choice)
    for old_id, new_id in added.items():
        a = path_under(source, old_id)
        b = path_under(destination, new_id)
        _check_pose(model, result.model, a, b, old[old_id]["name"])
    for rule in retained.values():
        path = path_under(source, rule["moving"])
        _check_pose(model, result.model, path, path, rule["name"])
    return result
