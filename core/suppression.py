"""Explicit suppression of connected local features in one reversible transaction."""

from .design import index
from .feature_groups import expand


def _closure(features, roots):
    """Walk the local input graph. Suppressed records still have their inputs."""
    from .history import referenced
    from collections import defaultdict, deque

    children = defaultdict(set)
    for rec in features:
        for parent in referenced(rec["args"]):
            children[parent].add(rec["id"])
    queue = deque(roots)
    visited = set(roots)
    while queue:
        for child in children[queue.popleft()]:
            if child not in visited:
                queue.append(child)
                visited.add(child)
    return visited - set(roots)


def affected(part, uid):
    """List followers outside the requested feature or group, in evaluation order."""
    items = part["features"]
    roots = expand(index(part["groups"]), [uid])
    ids = _closure(items, roots)
    return [item for item in items if item["id"] in ids]


def _manual_key(rec):
    if "before_group" in rec:
        return "before_group"
    if "before_rollback" in rec:
        return "before_rollback"
    return "suppressed"


def apply_masks(part):
    """Preserve the underlying switch under group, rollback and expression controls."""
    features = part["features"]
    groups = index(part["groups"])
    roots = set()
    previous = False
    for rec in [*part["groups"], *features]:
        previous |= "before_parent" in rec
        if "include_dependents" not in rec:
            continue
        if (
            rec["include_dependents"] is not True
            or rec.get("suppressed") is not True
            or "suppression_rule" in rec
        ):
            raise ValueError(rec["name"] + " · Invalid suppression of dependent features")
        roots.update(expand(groups, [rec["id"]]))
    if not roots and not previous:
        return
    hide = _closure(features, roots)
    for rec in features:
        key = _manual_key(rec)
        prior = rec.get("before_parent")
        if prior is not None and type(prior) is not bool:
            raise ValueError("Invalid saved suppression for " + rec["name"])
        if rec["id"] in hide:
            rec.setdefault("before_parent", rec.get(key))
            rec[key] = True
        elif "before_parent" in rec:
            rec.pop("before_parent")
            if prior is None and key == "suppressed":
                rec.pop("suppressed", None)
            else:
                rec[key] = prior


def plan(doc, uid, suppressed, *, include=True):
    """An explicit request may include descendants. Normal modification remains strict."""
    from .organize import find

    design = doc.design
    part = design[doc.target]
    kind, record = find(part, uid)
    if kind not in ("groups", "features"):
        raise ValueError("Select a feature or a group of features")
    if type(suppressed) is not bool or type(include) is not bool:
        raise ValueError("Choose a suppression state")
    if "before_parent" in record:
        raise ValueError("Resume the suppressed input feature first")
    if "before_group" in record:
        raise ValueError("Resume the containing group first")
    if "before_rollback" in record:
        raise ValueError("Roll forward before editing this feature")
    if record.get("suppression_rule"):
        raise ValueError("Change this feature's suppression expression")
    if suppressed:
        record["suppressed"] = True
        if include and affected(part, uid):
            record["include_dependents"] = True
        else:
            record.pop("include_dependents", None)
    else:
        record.pop("include_dependents", None)
        record.pop("suppressed", None)
    return doc.plan_design(design, uid)
