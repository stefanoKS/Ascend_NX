"""Dimensioned scalar drives and separate, presentation-only exploded transforms."""

from math import tau

from core.design import index, valid_name
from core.features import apply_motions
from core.frames import ABS, Frame, add
from core.rigid import compose, relative
from core.units import checked


def explode(
    doc,
    name,
    cid="",
    offset=(0, 0, 0),
    angles=(0, 0, 0),
    *,
    space="Parent",
    motions=(),
    label="",
    action="Append",
    step=None,
    previous="",
):
    """One-based step positions. All deltas are incremental within the selected view."""
    design = doc.design
    part = design[doc.target]
    name = valid_name(name.strip())
    views = part.setdefault("explosions", [])
    view = next((v for v in views if v["name"] == (previous or name)), None)
    if view is None:
        if action != "Append" or previous:
            raise ValueError("Choose a saved exploded view")
        view = dict(name=name, steps=[])
        views.append(view)
    if action == "Delete view":
        views.remove(view)
        if part.get("explosion", {}).get("name") == view["name"]:
            part.pop("explosion")
        return doc.plan_design(design)
    view["name"] = name
    steps = view["steps"]
    if action in ("Replace", "Delete step") and (
        type(step) is not int or not 1 <= step <= len(steps)
    ):
        raise ValueError("Choose an existing step")
    if action == "Delete step":
        steps.pop(step - 1)
        if not steps:
            raise ValueError("Delete the view to remove the last step")
    elif action in ("Append", "Replace"):
        component = index(part["components"]).get(cid)
        if component is None or cid not in doc.active.poses:
            raise ValueError("Choose an active occurrence of the work assembly")
        record = dict(
            component=cid,
            offset=offset,
            angles=angles,
            space=space,
            motions=list(motions),
            name=label.strip() or component["name"],
        )
        if action == "Append":
            steps.append(record)
        else:
            steps[step - 1] = record
    elif action != "Rename":
        raise ValueError("Choose a supported explosion edit")
    part["explosion"] = dict(name=name, step=len(steps))
    return doc.plan_design(design, cid if action in ("Append", "Replace") else "")


def sequence(doc, name="", step=None):
    """Show the first N steps, or return to solved positions with no active sequence."""
    design = doc.design
    part = design[doc.target]
    if not name:
        part.pop("explosion", None)
    else:
        view = next((v for v in part.get("explosions", []) if v["name"] == name), None)
        if view is None:
            raise ValueError("Choose a saved exploded view")
        count = len(view["steps"])
        if step is None:
            step = count
        if type(step) is not int or not 0 <= step <= count:
            raise ValueError("Choose a sequence position between zero and " + str(count))
        part["explosion"] = dict(name=name, step=step)
    return doc.plan_design(design)


# (input joint type, output joint type, factor field)
COUPLERS = {
    "Gear": ("Hinge", "Hinge", "ratio"),
    "Rack": ("Hinge", "Slide", "radius"),
    "Screw": ("Hinge", "Slide", "pitch"),
    "Cable": ("Slide", "Slide", "ratio"),
}
UNITS = {"Hinge": "angle", "Slide": "length"}


def _vector(data, kind, q):
    if not isinstance(data, (tuple, list)) or len(data) != 3:
        raise ValueError("Supply three displacements or angles")
    return tuple(q.read(v, kind) for v in data)


def screw_displacement(data, angle, q):
    """Evaluate unwrapped input rotation in radians. Results use millimetres."""
    if "profile" not in data:
        pitch = q.read(data.get("pitch"), "length")
        starts = q.read(data.get("starts", 1), None)
        if pitch <= 0:
            raise ValueError("Screw pitch must be positive")
        if not starts.is_integer() or starts < 1:
            raise ValueError("Enter a positive whole number of starts")
        return pitch * starts * (angle / tau)
    rows = data["profile"]
    if not isinstance(rows, list) or not 2 <= len(rows) <= 10000:
        raise ValueError("Enter between 2 and 10,000 pairs of rotation and travel")
    values = []
    for i, row in enumerate(rows, 1):
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            raise ValueError(f"Row {i} needs an angle and a distance")
        a, x = q.read(row[0], "angle"), q.read(row[1], "length")
        if values and a <= values[-1][0] + 1e-12:
            raise ValueError(f"Row {i} must increase the input rotation")
        values.append((a, x))
    if angle < values[0][0] - 1e-10 or angle > values[-1][0] + 1e-10:
        raise ValueError("The rotation is outside the screw displacement table")
    for (a, x), (b, y) in zip(values, values[1:]):
        if angle <= b:
            return x + (y - x) * max(0, (angle - a) / (b - a))
    return values[-1][1]


def _values(p, q):
    """Resolve a graph of joint scalars before placing any occurrence.

    Angles remain unwrapped in radians, distances in millimetres. A cable
    with ratio R conserves x_driver + x_follower/R across the whole stroke.
    """
    mates = index(p["mates"])
    by_id = index(p["components"])
    active = {}
    visiting = set()

    def visit(uid):
        if uid in active:
            return active[uid]
        if uid in visiting:
            raise ValueError("Circular joint drive")
        visiting.add(uid)
        m = mates[uid]
        data = m.get("motion")
        kind = m["kind"]
        if kind not in UNITS or not isinstance(data, dict):
            raise ValueError("Set a driver on a hinge or slide joint")
        if kind == "Hinge" and m.get("lock"):
            raise ValueError("Unlock rotation before driving a hinge")
        dim = UNITS[kind]
        allowed = {"kind", "minimum", "maximum"}
        mode = data.get("kind")
        if mode == "Driver":
            allowed.add("value")
            value = q.read(data.get("value"), dim)
        elif mode in COUPLERS:
            source, target, key = COUPLERS[mode]
            allowed.update(("source", key, "phase"))
            if mode != "Cable":
                allowed.add("reverse")
            other = data.get("source")
            if not isinstance(other, str) or other not in mates:
                raise ValueError("Reselect the source joint for " + mode)
            joint = mates[other]
            if kind != target or joint["kind"] != source:
                raise ValueError(f"{mode} needs {source} input and {target} output")
            if not m.get("suppressed") and (
                joint.get("suppressed") or by_id[joint["moving"]].get("suppressed")
            ):
                raise ValueError("Restore the driving joint or suppress the follower")
            if type(data.get("reverse", False)) is not bool:
                raise ValueError("Check drive direction")
            driver = visit(other)
            if mode == "Screw":
                if "profile" in data:
                    allowed.remove("pitch")
                    allowed.add("profile")
                else:
                    allowed.add("starts")
                offset = screw_displacement(data, driver, q)
            else:
                factor = q.read(data.get(key), "length" if key == "radius" else None)
                if factor <= 0:
                    raise ValueError("Set a positive " + key)
                offset = factor * driver
            if mode == "Cable" or data.get("reverse", False):
                offset = -offset
            phase = q.read(data.get("phase", 0), dim)
            value = checked(phase + offset)
        else:
            raise ValueError("Choose a joint driver or coupler")
        if data.keys() - allowed:
            raise ValueError("Unexpected motion input")
        lower = q.read(data["minimum"], dim) if "minimum" in data else None
        upper = q.read(data["maximum"], dim) if "maximum" in data else None
        if lower is not None and upper is not None and lower > upper:
            raise ValueError("Lower travel limit exceeds upper limit")
        if (lower is not None and value < lower - 1e-10) or (
            upper is not None and value > upper + 1e-10
        ):
            raise ValueError(m["name"] + " · Joint travel limit exceeded")
        visiting.remove(uid)
        active[uid] = value
        return value

    for m in p["mates"]:
        if "motion" in m:
            try:
                visit(m["id"])
            except (ValueError, TypeError, KeyError, RecursionError) as exc:
                # A follower may have visited its driver first. Retain both
                # relation names in that case, and identify a direct error once.
                if isinstance(exc, ValueError) and str(exc).startswith(m["name"] + " · "):
                    raise
                raise ValueError(f"{m['name']} · {exc}") from exc
    return active


def motion_rules(p, result, q):
    placements = {}
    for c in p["components"]:
        if "placement_rule" not in c:
            continue
        rule = c["placement_rule"]
        if not isinstance(rule, dict) or set(rule) != {"frame", "offset", "angles"}:
            raise ValueError("Invalid placement rule")
        if c.get("fixed") or c.get("pattern") or c.get("hand_driver"):
            raise ValueError(c["name"] + " · Release the existing placement before applying a rule")
        try:
            origin = result.frames[rule["frame"]]
            placements[c["id"]] = origin.offset(
                _vector(rule["offset"], "length", q), _vector(rule["angles"], "angle", q)
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(c["name"] + " · Check placement frame, distances and angles") from exc
    result.motion_values = _values(p, q)
    return placements, result.motion_values


def driven_rows(records, rows, drives):
    """Closing a hinge or slider coordinate leaves a fully specified relative pose."""
    out = []
    for m, row in zip(records, rows, strict=True):
        if m["id"] in drives:
            kind, a, b, angle, distance, _ = row
            value = drives[m["id"]]
            if kind == "Hinge":
                angle = value
            elif kind == "Slide":
                distance = value
            else:
                raise ValueError("Choose a hinge or slide joint")
            row = ("Rigid", a, b, angle, distance, False)
        out.append(row)
    return out


def placement_rule(doc, cid, frame="ABS", offset=(0, 0, 0), angles=(0, 0, 0), *, remove=False):
    design = doc.design
    c = index(design[doc.target]["components"]).get(cid)
    if c is None:
        raise ValueError("Select one component in the work assembly")
    if remove:
        if c.pop("placement_rule", None) is None:
            raise ValueError("No placement rule to remove")
    else:
        c["placement_rule"] = dict(frame=frame, offset=offset, angles=angles)
    return doc.plan_design(design, cid)


def drive(
    doc,
    joint,
    kind="Driver",
    *,
    value=0,
    source="",
    ratio=1,
    radius=10,
    pitch="1 mm",
    starts=1,
    profile=None,
    parameters=None,
    phase=0,
    reverse=None,
    minimum=None,
    maximum=None,
    remove=False,
):
    design = doc.design
    m = index(design[doc.target]["mates"]).get(joint)
    if not m:
        raise ValueError("Select a hinge or slide relation")
    if remove:
        if m.pop("motion", None) is None:
            raise ValueError("No drive to remove")
    else:
        data = {"kind": kind}
        if kind == "Driver":
            data["value"] = value
        elif kind in COUPLERS:
            data.update(source=source, phase=phase)
            if kind == "Rack":
                data["radius"] = radius
            elif kind == "Screw":
                if profile is not None:
                    data["profile"] = profile
                else:
                    data.update(pitch=pitch, starts=starts)
            else:
                data["ratio"] = ratio
            if kind != "Cable":
                data["reverse"] = kind == "Gear" if reverse is None else reverse
        else:
            raise ValueError("Unknown motion type")
        if minimum not in (None, ""):
            data["minimum"] = minimum
        if maximum not in (None, ""):
            data["maximum"] = maximum
        m["motion"] = data
    return doc.plan_design(design, joint, parameters=parameters)


def _step(item, q):
    if not isinstance(item, dict) or set(item) != {
        "component",
        "offset",
        "angles",
        "motions",
        "name",
        "space",
    }:
        raise ValueError("Invalid explosion step")
    if item["space"] not in ("Parent", "Local"):
        raise ValueError("Choose parent or local axes")
    valid_name(item["name"])

    def reject(*_):
        raise ValueError("Use the component handles for local adjustments")

    post = apply_motions(ABS, item["motions"], q, reject, [])
    return (
        _vector(item["offset"], "length", q),
        _vector(item["angles"], "angle", q),
        post,
        item["space"],
    )


def prepare_views(p, result, q):
    """Validate even inactive sequences and evaluate offsets without changing solved poses."""
    views = p.get("explosions", [])
    if not isinstance(views, list):
        raise ValueError("Invalid exploded views")
    active = p.get("explosion", {})
    if "explosion" in p and (
        not isinstance(active, dict)
        or set(active) != {"name", "step"}
        or not isinstance(active["name"], str)
        or type(active["step"]) is not int
    ):
        raise ValueError("Invalid active exploded view")
    lookup = index(p["components"])
    names = set()
    result.exploded = {}
    for view in views:
        if (
            not isinstance(view, dict)
            or set(view) != {"name", "steps"}
            or not isinstance(view["steps"], list)
            or not 1 <= len(view["steps"]) <= 500
        ):
            raise ValueError("Use 1 to 500 steps per exploded view")
        name = valid_name(view["name"])
        if name.casefold() in names:
            raise ValueError("Name each exploded view uniquely")
        names.add(name.casefold())
        shown = name == active.get("name")
        if shown and not 0 <= active["step"] <= len(view["steps"]):
            raise ValueError("Choose an existing sequence position")
        for n, item in enumerate(view["steps"], 1):
            try:
                transform = _step(item, q)
                cid = item["component"]
                if not isinstance(cid, str) or cid not in lookup:
                    raise ValueError("The component is missing. Remove its explosion step first")
                if shown and n <= active["step"]:
                    result.exploded.setdefault(cid, []).append(transform)
            except (TypeError, ValueError, KeyError) as exc:
                raise ValueError(f"{name} · Step {n} · {exc}") from exc
    if active and not any(view["name"] == active["name"] for view in views):
        raise ValueError("The active exploded view is missing")


def _display_world(model, path):
    if not path:
        return model.world[""]
    if not hasattr(model, "display_world"):
        model.display_world = {"": model.world[""]}
    if path not in model.display_world:
        parent, _, cid = path.rpartition("/")
        definition = model.parts[model.owners[parent]]
        frame = definition.poses[cid]
        steps = getattr(definition, "exploded", {}).get(cid, ())
        for delta, angles, post, space in steps:
            if space == "Parent":
                turn = ABS.offset((0, 0, 0), angles)
                frame = Frame(
                    add(frame.o, delta),
                    turn.vector(frame.x),
                    turn.vector(frame.y),
                    turn.vector(frame.z),
                )
            else:
                frame = frame.offset(delta, angles)
            frame = compose(frame, post)
        parent_view = _display_world(model, parent)
        model.display_world[path] = (
            model.world[path]
            if not steps and parent_view is model.world[parent]
            else compose(parent_view, frame)
        )
    return model.display_world[path]


def display_frame(model, work, path):
    """An exploded work occurrence stays at its own origin during local editing."""
    frame = _display_world(model, path)
    if work and _display_world(model, work) is not model.world[work]:
        return compose(model.world[work], relative(_display_world(model, work), frame))
    return frame
