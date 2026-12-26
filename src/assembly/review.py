"""Assembly review utilities. Solve moves through the ordinary Work Part transaction."""

from math import dist

from core.design import index
from core.rigid import compose, pose, relative

from . import actions, solver
from .kinematics import studies
from .kinematics.loops import BlockedMove
from .motion import driven_rows


def context_paths(model, name):
    """Expand a named local work context, with the original owner checks."""
    entry = model.contexts.get(name.casefold())
    if entry is None:
        raise ValueError("Select a saved work context")
    paths = set()
    for path, owner in zip(entry["members"], entry["owners"], strict=True):
        if model.owners.get(path) != owner:
            raise ValueError("Missing or replaced component. Update this work context first")
        paths.update(model.paths(path))
    return paths


def _changed(a, b):
    return any(dist(v, w) > 1e-7 for v, w in zip(pose(a), pose(b)))


def project(doc, cid, goal, more=()):
    """Use the moving group's rigid frame as the unknown for external relations.

    A mate between two group members already holds under a common rigid transform.
    A mate to an outside reference is expressed at the lead component instead,
    retaining e.g. offsets between a pinned shaft and a selected lever. The final
    actions.move call still verifies every pose against the full solved graph.
    """
    graph = doc.design[doc.target]
    built = doc.active
    components = index(graph["components"])
    group = dict.fromkeys([cid, *more])
    rows, names = [], []
    for member in group:
        if member not in built.poses:
            raise ValueError("Select active components of the Work Part")
        c = components[member]
        if c.get("fixed"):
            raise ValueError(c["name"] + " is fixed. Unfix before moving.")
        if any(c.get(k) for k in ("pattern", "hand_driver", "placement_rule")):
            raise ValueError(c["name"] + " · Edit the driving placement instead")
        records = [
            m
            for m in graph["mates"]
            if m["moving"] == member and not m.get("suppressed") and m["reference"] not in group
        ]
        if not records:
            continue
        local = relative(built.poses[cid], built.poses[member])
        rules = solver.constraints(
            graph, built, doc.model.parts, doc.result.quantities, member, components, records
        )
        for kind, a, *rest in driven_rows(records, rules, built.motion_values):
            rows.append((kind, compose(local, a), *rest))
        names.extend(m["name"] for m in records)
    if not rows:
        return goal, ()
    try:
        actual, _, _ = solver.solve_pose(goal, rows, False)
    except ValueError as exc:
        raise ValueError(", ".join(names) + " · " + str(exc)) from exc
    if _changed(goal, actual) and not _changed(built.poses[cid], actual):
        raise ValueError("Motion blocked by " + ", ".join(names) + ". Try a free direction.")
    return actual, names if _changed(goal, actual) else ()


def moved_others(doc, change, selected):
    """Identify solved sibling displacements outside the explicit movement group."""
    previous = doc.active.poses
    next_poses = change.model.parts[doc.target].poses
    selected = set(selected)
    return [
        uid
        for uid, frame in previous.items()
        if uid not in selected and uid in next_poses and _changed(frame, next_poses[uid])
    ]


def follower_names(doc, followers):
    entries = index(doc.design[doc.target]["components"])
    names = [entries[k]["name"] for k in followers[:6]]
    if len(followers) > 6:
        names.append(f"+{len(followers) - 6} more")
    return ", ".join(names)


def move(
    doc,
    cid,
    goal,
    *,
    more=(),
    duplicate=False,
    follow=False,
    copy_mode="Free",
    rigid=False,
    hold_others=False,
    copy_sets=True,
):
    """Keep the original strict behavior unless projection was explicitly enabled."""
    from .kinematics.group_motion import members as selected

    members = selected(doc, cid, more, rigid)[1:]
    constraints = ()

    def result(change):
        if hold_others and not duplicate:
            followers = moved_others(doc, change, (cid, *members))
            if followers:
                raise ValueError(
                    "Hold other components blocked movement of "
                    + follower_names(doc, followers)
                    + ". Include those components or clear Hold other components."
                )
        return change, constraints

    if follow and not duplicate:
        if any(k in getattr(doc.active, "loop_groups", {}) for k in (cid, *members)):
            # Closed references may be followers of the dragged member. Try the
            # simultaneous solution before projecting onto stationary references.
            try:
                return result(actions.move(doc, cid, goal, more=members))
            except BlockedMove:
                pass
        goal, constraints = project(doc, cid, goal, members)
    return result(
        actions.move(
            doc,
            cid,
            goal,
            duplicate=duplicate,
            more=members,
            copy_mode=copy_mode,
            copy_sets=copy_sets,
        )
    )


def _changed_pairs(previous, current):
    """Visit each affected pair once, avoiding the stationary-by-stationary product."""
    old, new = previous.world, current.world
    paths, moved, reshaped = [], {}, set()
    for path in new:
        part = current.at(path)
        if next(studies._solids(part), None) is None:
            continue
        if path in old:
            prior = previous.at(path)
            if (
                getattr(part, "installed_key", None) != getattr(prior, "installed_key", None)
                or part.versions != prior.versions
            ):
                reshaped.add(path)
        if path in reshaped or path not in old or _changed(old[path], new[path]):
            moved[path] = len(paths)
        paths.append(path)
    for i, a in enumerate(paths):
        others = range(i + 1, len(paths)) if a in moved else (k for k in moved.values() if k > i)
        for j in others:
            b = paths[j]
            if (
                a in moved
                and b in moved
                and a in old
                and b in old
                and a not in reshaped
                and b not in reshaped
                and not _changed(relative(old[a], old[b]), relative(new[a], new[b]))
            ):
                continue
            yield a, b


def check_position(doc, change, minimum=0):
    """Measure pairs whose relative pose changed at the proposed endpoint.

    Includes inserted copies, nested children, reused definitions, and indirect
    changes from pattern and constraint drivers throughout the displayed product.
    Hidden components count. This is not continuous collision detection.
    """
    import Part

    if (doc.owner, doc.revision, doc.work) != (change.owner, change.revision, change.work):
        raise ValueError("Stale move. Select the component again.")
    threshold = doc.result.quantities.read(minimum, "length")
    if threshold < 0:
        raise ValueError("Enter a nonnegative minimum gap")
    current = change.model
    bodies, rows = {}, []
    for a, b in _changed_pairs(doc.model, current):
        try:
            for path in (a, b):
                if path not in bodies:
                    bodies[path] = studies.placed_body(current, path)
            pair = studies._compare(bodies[a], bodies[b], threshold)
        except (ValueError, RuntimeError, Part.OCCError) as exc:
            raise ValueError(f"{current.label(a)} / {current.label(b)} · {exc}") from exc
        blocked = pair["kind"] == "Penetration" or pair["gap_mm"] + studies.TOL < threshold
        rows.append(dict(a=a, b=b, blocked=blocked, **pair))
    return sorted(rows, key=lambda r: (not r["blocked"], -r["volume_mm3"], r["gap_mm"]))
