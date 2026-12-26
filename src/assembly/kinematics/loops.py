"""Closed assembly relations in the parent frame.

Only a strongly connected group is solved simultaneously. Acyclic references,
pattern rules, fixed components and driven coordinates keep their direction.
"""

from collections import deque
from math import dist

from core.frames import ABS
from core.rigid import compose, inverse, pose, relative, unpack

from assembly import solver
from assembly.motion import driven_rows


class BlockedMove(ValueError):
    """The exact requested pose cannot satisfy all closed relations."""


def groups(cs, records, driven):
    """Kosaraju traversal, dependency first and stable in component order."""
    edges = {cid: [] for cid, c in cs.items() if not c.get("suppressed")}
    parents = {cid: [] for cid in edges}
    for cid in edges:
        for m in records[cid]:
            ref = m["reference"]
            if not ref:
                continue
            if ref not in edges:
                raise ValueError(m["name"] + " · Suppress this constraint or restore its reference")
            edges[cid].append(ref)
        if cid in driven:
            for ref in driven[cid].sources:
                if ref not in edges or ref == cid:
                    raise ValueError(cs[cid]["name"] + " · Restore an independent pattern source")
                edges[cid].append(ref)
        for ref in edges[cid]:
            parents[ref].append(cid)

    visited, done = set(), []
    for start in edges:
        stack = [(start, False)]
        while stack:
            uid, returning = stack.pop()
            if returning:
                done.append(uid)
            elif uid not in visited:
                visited.add(uid)
                stack.append((uid, True))
                stack.extend((ref, False) for ref in reversed(edges[uid]))
    order = {uid: i for i, uid in enumerate(edges)}
    batches = []
    for start in reversed(done):
        if start not in visited:
            continue
        members, todo = [], [start]
        while todo:
            uid = todo.pop()
            if uid in visited:
                visited.remove(uid)
                members.append(uid)
                todo.extend(parents[uid])
        batches.append(sorted(members, key=order.get))
    return reversed(batches)


def _equations(group, p, result, parts, q, cs, drives):
    """Resolve geometry and units once. Keep internal targets in reference-local coordinates."""
    members = set(group)
    mates = [m for m in p["mates"] if m["moving"] in members and not m.get("suppressed")]
    rows = []
    for m in mates:
        try:
            rows.extend(
                solver.constraints(p, result, parts, q, m["moving"], cs, [m], local_refs=members)
            )
        except ValueError as exc:
            raise ValueError(m["name"] + " · " + str(exc)) from exc
    return [(m, row) for m, row in zip(mates, driven_rows(mates, rows, drives), strict=True)]


def _pattern_order(group, driven):
    waiting = {cid: driven[cid] for cid in group if cid in driven}
    order = []
    while waiting:
        ready = [cid for cid, rule in waiting.items() if not any(k in waiting for k in rule.sources)]
        if not ready:
            raise ValueError("Circular component pattern. Select an independent seed.")
        for cid in ready:
            order.append((cid, waiting.pop(cid)))
    return order


def _equation(poses, m, row, *, mobility=False):
    # External reference frames have already been placed in parent coordinates.
    f = poses[m["moving"]]
    if m["reference"] in poses:
        f = relative(poses[m["reference"]], f)
    return solver.residuals(f, [row], mobility=mobility)


def _errors(poses, rules, *, mobility=False):
    return [value for m, row in rules for value in _equation(poses, m, row, mobility=mobility)]


def _pattern(poses, patterns, parents):
    for cid, rule in patterns:
        poses[cid] = rule.solved(poses, parents)
    return poses


def _propagate(poses, free, rules):
    """Eliminate rigid links connected to known frames, in either direction.

    A rigid relation between two local anchors defines an exact component
    transform. Propagating this transform avoids singular half-turn starts,
    drift in bonded groups and numerical fitting of prescribed drive angles.
    """
    neighbors = {uid: [] for uid in ("", *poses)}
    for m, (kind, a, b, angle, distance, _) in rules:
        if kind != "Rigid":
            continue
        target = b.offset((0, 0, distance), (0, 0, angle))
        transform = compose(target, inverse(a))
        ref = m["reference"] if m["reference"] in poses else ""
        cid = m["moving"]
        neighbors[ref].append((cid, transform))
        neighbors[cid].append((ref, inverse(transform)))
    remaining = set(free)
    queue = deque(cid for cid in neighbors if cid not in remaining)
    while queue:
        cid = queue.popleft()
        base = poses[cid] if cid else ABS
        for dest, transform in neighbors[cid]:
            if dest in remaining:
                poses[dest] = compose(base, transform)
                remaining.remove(dest)
                queue.append(dest)
    return [cid for cid in free if cid in remaining]


def _rigid_freedom(poses, free, rules, notes, result):
    """Rigid rings have six common freedoms, or zero if tied to ground."""
    parent = {uid: uid if uid in free else "" for uid in ("", *poses)}

    def root(uid):
        while parent[uid] != uid:
            parent[uid] = parent[parent[uid]]
            uid = parent[uid]
        return uid

    for m, _ in rules:
        a = root(m["moving"])
        b = root(m["reference"] if m["reference"] in poses else "")
        if a == b:
            notes[m["moving"]].append("Redundant relation " + m["name"])
            result.redundant_mates.add(m["id"])
        elif a:
            parent[a] = b
        else:
            parent[b] = a
    return {cid: 6 if root(cid) else 0 for cid in poses}


def _predict(start, free, rules):
    """A second start for exact half-turns, where the initial Jacobian can be singular."""
    poses = dict(start)
    for m, (kind, a, b, angle, distance, lock) in rules:
        cid, ref = m["moving"], m["reference"]
        if cid not in free:
            continue
        target = compose(poses[ref], b) if ref in poses else b
        poses[cid] = solver.seed_pose(poses[cid], [(kind, a, target, angle, distance, lock)])
    return poses


def _fit(initial, free, rules, patterns, parents):
    """Prefer the saved branch. The small regularizer only resolves free directions."""
    import numpy as np
    from scipy.optimize import least_squares

    if not free:
        return initial
    best = initial
    error = max(map(abs, _errors(best, rules)))
    for attempt in range(2):
        seed = _predict(initial, free, rules) if attempt else initial

        def poses(x):
            frames = dict(seed)
            for i, cid in enumerate(free):
                frames[cid] = solver.perturb(seed[cid], x[6 * i : 6 * i + 6])
            return _pattern(frames, patterns, parents)

        def objective(x):
            return np.concatenate((_errors(poses(x), rules), 1e-6 * x))

        x0 = np.zeros(6 * len(free))
        if attempt and max(map(abs, _errors(poses(x0), rules))) <= 1e-8:
            return poses(x0)
        solution = least_squares(
            objective,
            x0,
            method="trf",
            jac="3-point",
            ftol=1e-12,
            xtol=1e-12,
            gtol=1e-12,
            max_nfev=120,
        )
        current = poses(solution.x)
        peak = max(map(abs, _errors(current, rules)))
        if peak < error:
            best, error = current, peak
        if error <= 1e-8:
            break
    return best


def _freedom(poses, free, rules, patterns, parents, result):
    """Rank the projection of the global tangent nullspace onto each body's twist."""
    import numpy as np

    dofs = dict.fromkeys(poses, 0)
    notes = {cid: [] if cid in free else ["Fixed"] for cid in poses}
    if not patterns and all(row[0] == "Rigid" for _, row in rules):
        return _rigid_freedom(poses, free, rules, notes, result), notes
    if not free:
        return dofs, notes
    columns = []
    step = 1e-6
    for cid in free:
        for direction in np.eye(6) * step:

            def sample(delta):
                frame = solver.perturb(poses[cid], delta)
                updated = _pattern({**poses, cid: frame}, patterns, parents)
                return np.asarray(_errors(updated, rules, mobility=True))

            columns.append((sample(direction) - sample(-direction)) / (2 * step))
    jac = np.asarray(columns).T
    jac /= np.maximum(1, np.linalg.norm(jac, axis=1))[:, None]
    _, singular, right = np.linalg.svd(jac, full_matrices=jac.shape[0] < jac.shape[1])
    null = right[np.count_nonzero(singular > 1e-7) :].T
    for i, cid in enumerate(free):
        block = null[6 * i : 6 * i + 6]
        if block.size:
            directions, singular, _ = np.linalg.svd(block, full_matrices=False)
            dofs[cid] = int(np.count_nonzero(singular > 1e-7))
            if 0 < dofs[cid] < 6:
                result.loop_tangents[cid] = directions[:, :dofs[cid]].copy()
    end = rank = 0
    for m, row in rules:
        end += len(_equation(poses, m, row))
        new = int(np.linalg.matrix_rank(jac[:end], tol=1e-7))
        if new == rank:
            notes[m["moving"]].append("Redundant relation " + m["name"])
            result.redundant_mates.add(m["id"])
        rank = new
    return dofs, notes


def solve_group(group, p, result, parts, q, cs, placements, driven, drives, previous):
    rules = _equations(group, p, result, parts, q, cs, drives)
    patterns = _pattern_order(group, driven)
    seeds = {
        cid: placements[cid] if cid in placements else unpack(cs[cid]["pose"]) for cid in group
    }
    free = [
        cid
        for cid in group
        if cid not in placements and cid not in driven and not cs[cid].get("fixed")
    ]
    prior = previous.poses if previous else {}
    requested = {
        cid
        for cid in free
        if cid in prior
        and any(dist(a, b) > 1e-8 for a, b in zip(pose(seeds[cid]), pose(prior[cid])))
    }
    poses = _pattern(seeds, patterns, result.poses)
    if max(map(abs, _errors(poses, rules))) > 1e-8:
        # A requested move is a temporary goal, never a permanent ground relation.
        # A floating group without a goal can retain its first absolute frame.
        held = set(requested)
        if not held and len(free) == len(group) and all(m["reference"] in poses for m, _ in rules):
            held.add(free[0])
        unknown = [cid for cid in free if cid not in held]
        if not patterns:
            unknown = _propagate(poses, unknown, rules)
        if unknown and max(map(abs, _errors(poses, rules))) > 1e-8:
            poses = _fit(poses, unknown, rules, patterns, result.poses)
    peak, name = max((max(map(abs, _equation(poses, m, row))), m["name"]) for m, row in rules)
    if peak > 1e-7:
        names = ", ".join(m["name"] for m, _ in rules)
        components = ", ".join(cs[cid]["name"] for cid in group)
        message = f"{components} · {names} · {name} has remaining error {peak:.5g}"
        if requested:
            raise BlockedMove("Motion blocked by " + message)
        raise solver.MateConflict("Constraint conflict in " + message, [m["id"] for m, _ in rules])
    dofs, notes = _freedom(poses, free, rules, patterns, result.poses, result)
    result.poses.update(poses)
    result.freedom.update(dofs)
    result.diagnostics.update(notes)
    if not hasattr(result, "loop_groups"):
        result.loop_groups = {}
    members = tuple(group)
    result.loop_groups.update(dict.fromkeys(group, members))
