"""Part-local feature groups. Membership is independent from the evaluation graph."""

from collections import deque

from .design import index


def child_first(groups):
    """Return bottom-up presentation order regardless of native insertion order."""
    lookup = index(groups)
    parent = {}
    remaining = {}
    for g in groups:
        members = g["members"]
        if not isinstance(members, list) or not members:
            raise ValueError("Select features for the group")
        remaining[g["id"]] = 0
        for key in members:
            if not isinstance(key, str) or key in parent:
                raise ValueError("A grouped feature is missing or already grouped")
            parent[key] = g["id"]
            if key in lookup:
                remaining[g["id"]] += 1
    queue = deque(uid for uid, count in remaining.items() if count == 0)
    result = []
    while queue:
        uid = queue.popleft()
        result.append(lookup[uid])
        pid = parent.get(uid)
        if pid:
            remaining[pid] -= 1
            if remaining[pid] == 0:
                queue.append(pid)
    if len(result) != len(groups):
        raise ValueError("A group cannot include itself or one of its parents")
    return result


def expand(groups, members):
    """Return leaf IDs. Only call on a validated group forest."""
    result = []
    seen = set()
    pending = list(reversed(members))
    while pending:
        uid = pending.pop()
        if uid in seen:
            continue
        seen.add(uid)
        if uid in groups:
            pending.extend(reversed(groups[uid]["members"]))
        else:
            result.append(uid)
    return result


def _set_mask(feature, field, original, active):
    # Rollback has precedence over the group. Preserve the value that would
    # be in effect with the cursor rolled forward.
    key = "before_rollback" if field == "suppressed" and "before_rollback" in feature else field
    if (
        original in feature
        and type(feature[original]) is not bool
        and feature[original] is not None
    ):
        raise ValueError("Invalid saved state for " + feature["name"])
    if active:
        feature.setdefault(original, feature.get(key))
        feature[key] = True
    elif original in feature:
        prev = feature.pop(original)
        if prev is None and key == field:
            feature.pop(key, None)
        else:
            feature[key] = prev


def validate(part, available):
    _groups(part,available)
    from .suppression import apply_masks
    apply_masks(part)


def _groups(part, available):
    """Enforce single membership, nesting and timestamp constraints before regeneration."""
    groups = part["groups"]
    features = part["features"]
    if not groups and not any("before_group" in r or "before_group_hide" in r for r in features):
        return
    order = child_first(groups)
    positions = {r["id"]: i for i, r in enumerate(features)}
    ranges = {key: (i, i, 1) for key, i in positions.items()}
    for g in order:
        for key in ("timestamped", "suppressed", "hidden"):
            if key in g and type(g[key]) is not bool:
                raise ValueError("Invalid group state for " + g["name"])
        for uid in g["members"]:
            if uid not in available:
                raise ValueError("A grouped feature is missing or already grouped")
            available.remove(uid)
        available.add(g["id"])
        spans = [ranges[k] for k in g["members"] if k in ranges]
        if len(spans) == len(g["members"]):
            lo = min(s[0] for s in spans)
            hi = max(s[1] for s in spans)
            count = sum(s[2] for s in spans)
            ranges[g["id"]] = (lo, hi, count)
            if g.get("timestamped") and hi - lo + 1 != count:
                raise ValueError("Keep " + g["name"] + " consecutive or change it to Floating")
        elif g.get("timestamped") or g.get("suppressed") or g.get("hidden"):
            raise ValueError(
                "Groups with reference datums must remain floating and active. Toggle their visibility in the view."
            )
    muted = set()
    hidden = set()
    for g in reversed(order):
        if g.get("suppressed") or g["id"] in muted:
            muted.update(g["members"])
        if g.get("hidden") or g["id"] in hidden:
            hidden.update(g["members"])
    for r in features:
        _set_mask(r, "suppressed", "before_group", r["id"] in muted)
        _set_mask(r, "hidden", "before_group_hide", r["id"] in hidden)


def consecutive(part, uid, parents):
    """Make a stable block with its necessary external predecessors placed first."""
    groups = index(part["groups"])
    child_first(part["groups"])
    selected = set(expand(groups, [uid]))
    entries = index(part["features"])
    if not selected <= entries.keys():
        raise ValueError("Use Floating for groups containing reference datums")
    dependencies = set()

    def inputs(key):
        return set(parents.get(key, ())) | set(entries[key]["args"].get("consumed_inputs", ()))

    needed = set()
    for key in selected:
        needed.update(inputs(key) - selected)
    while needed:
        key = needed.pop()
        if key in dependencies or key not in entries:
            continue
        if key in selected:
            raise ValueError(
                "An intervening dependent feature prevents a consecutive group. Include it or use Floating."
            )
        dependencies.add(key)
        needed.update(inputs(key))
    before = []
    block = []
    after = []
    for r in part["features"]:
        if r["id"] in selected:
            block.append(r)
        elif not block or r["id"] in dependencies:
            before.append(r)
        else:
            after.append(r)
    new = before + block + after
    if new != part["features"] and any("before_rollback" in r for r in new):
        raise ValueError("Roll Forward before moving features")
    part["features"] = new


def release(part, uid, *, disband=False):
    """Remove a member or release one group, preserving subgroups and reference sets."""
    entries = index(part["groups"])
    parent = {u: g for g in part["groups"] for u in g["members"]}
    replace = list(entries[uid]["members"]) if disband else []
    if disband:
        part["groups"].remove(entries[uid])
    while uid:
        if uid in entries:
            for record in part.get("reference_sets", []):
                if uid in record["members"]:
                    record["members"] = list(
                        dict.fromkeys(
                            x for k in record["members"] for x in (replace if k == uid else [k])
                        )
                    )
                    if not record["members"]:
                        raise ValueError(
                            "Edit reference set "
                            + record["name"]
                            + " before deleting its last member"
                        )
        g = parent.get(uid)
        if g is None:
            return
        i = g["members"].index(uid)
        g["members"][i : i + 1] = replace
        if g["members"]:
            return
        uid = g["id"]
        part["groups"].remove(g)
        replace = []
