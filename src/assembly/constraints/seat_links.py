"""Follow specifically opted-in assembly references across unbranched direct edits."""

from core.topology import axis_reference, line_frame, same_line
from direct.seeds import resolve as face_for, key, _encode, _same
from direct.wall_links import TRACKED


def _new_output(records, after, source):
    if source in after.outputs:
        return source
    current = source
    for rec in records:
        if rec.get("suppressed") or rec["op"] not in TRACKED:
            continue
        if rec["args"].get("target") == current and not rec["args"].get("keep_original"):
            current = rec["id"]
            if current in after.outputs:
                return current
    if current != source:
        raise ValueError("The direct-edit chain has no final support. Review the attachment.")
    return source


def _origin(state, owner, frame):
    hits = []
    for origin, mark in state.dimension_walls.get(owner, {}).items():
        if same_line(frame, line_frame(face_for(state.shapes[owner], mark).Surface)):
            hits.append(origin)
    if len(hits) > 1:
        raise ValueError("Several edited walls share this axis. Reselect the attachment.")
    if hits:
        return hits[0]
    import Part

    walls = [
        face
        for face in state.shapes[owner].Faces
        if isinstance(face.Surface, Part.Cylinder) and same_line(frame, line_frame(face.Surface))
    ]
    # A stepped shaft can keep its common centerline, but a single modified
    # step must never act as its sole origin.
    if len(walls) == 1:
        return (owner, _encode(key(walls[0])))
    return None


def _trace(old, modern, records, ref):
    if old is None or ref not in old.frames:
        return ref
    source, _, role = ref.partition(".")
    if source not in old.outputs or source not in modern.shapes:
        return ref
    target = _new_output(records, modern, source)
    if source == target and old.versions.get(source) is modern.versions.get(target):
        return ref
    if target == source and target not in modern.outputs:
        return ref
    if role.startswith("Axis ") or role.startswith("Axis") and role[4:].isdigit():
        initial = _origin(old, source, old.frames[ref])
        if initial is not None:
            owner, seed = initial
            label, *values = seed.split()
            wanted = label, tuple(map(float, values))
            matches = []
            for (origin, mark), actual in modern.dimension_walls.get(target, {}).items():
                if origin != owner:
                    continue
                kind, *coordinates = mark.split()
                if _same(wanted, (kind, tuple(map(float, coordinates)))):
                    matches.append(actual)
            if len(matches) > 1:
                raise ValueError("Several selected cylinders match the attachment")
            if matches:
                face = face_for(modern.shapes[target], matches[0])
                return axis_reference(modern, target, face)
            if initial in old.dimension_walls.get(source, {}):
                raise ValueError("The edited wall used by this constraint is no longer unique")
    updated = target + "." + role
    if updated in modern.frames:
        return updated
    # A feature may already refer to a stable semantic datum of its parent.
    if ref in modern.frames and not role.startswith(("Axis ", "Plane ")):
        return ref
    raise ValueError("The selected assembly support changed. Reselect it before continuing.")


def refresh(parent, parent_id, design, parts, previous):
    if previous is None:
        return
    children = {c["id"]: c["definition"] for c in parent["components"]}
    children[""] = parent_id
    for m in parent["mates"]:
        if not m.get("follow_edits") or m["kind"] not in ("Coaxial", "Touch"):
            continue
        try:
            for side, which in (("moving", "local"), ("reference", "remote")):
                pid = children[m[side]]
                m[which] = _trace(
                    previous.parts.get(pid), parts[pid], design[pid]["features"], m[which]
                )
        except (ValueError, KeyError) as exc:
            raise ValueError(m["name"] + " · " + str(exc)) from exc
