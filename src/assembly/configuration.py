"""Associative assembly patterns and named component arrangements."""

from copy import deepcopy
from math import remainder, tau
import re

from core.design import component, index, token, valid_name
from core.frames import Frame, mul
from core.rigid import compose, inverse, pose, relative, unpack
from .config_rules import condition
from .components import arrays
from . import arrangement_values


def _exclusions(value):
    if isinstance(value, str):
        value = value.replace(",", " ").split()
    ids = []
    for item in value:
        if not str(item).isdecimal() or int(item) in ids:
            raise ValueError("Enter distinct whole instance numbers separated by commas")
        ids.append(int(item))
    return sorted(ids)


def _stations(record, q):
    count = q.read(record["count"], None)
    if not count.is_integer() or not 2 <= count <= 1000:
        raise ValueError("Use 2 to 1000 components, including the seed")
    count = int(count)
    excluded = set(_exclusions(record["exclude"]))
    if any(n < 2 or n > count for n in excluded):
        raise ValueError(f"Exclude instances from 2 through {count}")
    stations = [n for n in range(2, count + 1) if n not in excluded]
    if not stations:
        raise ValueError("The exclusions remove every new component")
    circular = record["circular"]
    if type(circular) is not bool:
        raise ValueError("Choose a linear or circular pattern")
    pitch = q.read(record["spacing"], "angle" if circular else "length")
    if abs(pitch) <= (1e-9 if circular else 1e-7):
        raise ValueError("Enter nonzero spacing")
    if circular:
        all_stations = [1, *stations]
        angles = sorted((n - 1) * pitch % tau for n in all_stations)
        if any(abs(remainder(b - a, tau)) < 1e-9 for a, b in zip(angles, angles[1:] + angles[:1])):
            raise ValueError(
                "The pitch angle repeats an instance. Change the count, angle or exclusions"
            )
    return stations, pitch


def _protected(p, cid):
    for m in p["mates"]:
        if cid in (m["moving"], m["reference"]):
            raise ValueError(
                "Resolve the dependent constraint " + m["name"] + " before excluding this instance"
            )
    for r in p.get("patterns", []):
        if r["seed"] == cid or (r.get("layout") == "Reference" and cid in r["options"]["carrier"]):
            raise ValueError(
                "This component drives pattern " + r["name"] + ". Change that pattern first"
            )


def _materialize(p, r, q):
    """Keep each station's identity, including its metadata across exclusion and undo."""
    if r.get("layout"):
        stations = r["active"]
        if (
            not isinstance(stations, list)
            or not 1 <= len(stations) <= 999
            or any(type(n) is not int or not 2 <= n <= len(r["slots"]) + 1 for n in stations)
            or len(set(stations)) != len(stations)
            or len(r["slots"]) > 4095
        ):
            raise ValueError("Invalid active component stations")
    else:
        stations, _ = _stations(r, q)
    active = index(p["components"])
    seed = active.get(r["seed"])
    if seed is None:
        raise ValueError(r["name"] + " · Restore the missing pattern seed")
    retired = index(r["retired"])
    if set(retired) & set(active) or len(retired) != len(r["retired"]):
        raise ValueError("Duplicate component in pattern history")
    members = r["members"]
    if len(set(members)) != len(members) or len(members) > (4095 if r.get("layout") else 999):
        raise ValueError("Duplicate or excessive pattern members")
    if not set(retired) <= set(members):
        raise ValueError("Unrecognized excluded member in " + r["name"])
    previous = r["definition"]
    capacity = len(r["slots"]) if r.get("layout") else max(stations) - 1
    while len(members) < capacity:
        number = len(members) + 2
        c = component(
            previous, seed["name"][:94] + " " + str(number), pattern=r["id"], station=number
        )
        members.append(c["id"])
        retired[c["id"]] = c
    selected = set(stations)
    remove = set()
    for station, cid in enumerate(members, 2):
        c = active.get(cid, retired.get(cid))
        if not c or c.get("pattern") != r["id"] or c.get("station") != station:
            raise ValueError(
                r["name"]
                + " · Edit pattern exclusions instead of deleting or regrouping a driven instance"
            )
        if c["definition"] != previous:
            raise ValueError("Pattern members share one definition. Replace or edit the seed")
        c["definition"] = seed["definition"]
        if station in selected:
            if cid in retired:
                p["components"].append(retired.pop(cid))
        elif cid in active:
            _protected(p, cid)
            retired[cid] = c
            remove.add(cid)
    if remove:
        p["components"] = [c for c in p["components"] if c["id"] not in remove]
    r["retired"] = list(retired.values())
    r["definition"] = seed["definition"]
    return members[stations[-1] - 2]


def find_pattern(p, uid):
    """Resolve a pattern ID, driven component ID or unique seed."""
    patterns = p.get("patterns", [])
    for r in patterns:
        if r["id"] == uid or uid in r["members"]:
            return r
    records = [r for r in patterns if r["seed"] == uid]
    if len(records) != 1:
        raise ValueError("Select one pattern or a driven occurrence")
    return records[0]


def pattern(
    doc,
    cid,
    axis="ABS.X",
    count=2,
    spacing=10,
    *,
    circular=False,
    exclude=(),
    uid=None,
    name=None,
    layout=None,
    options=None,
):
    """Preview a pattern. Numeric API pitches are mm or radians, formulas use part units."""
    design = doc.design
    p = design[doc.target]
    seed = index(p["components"]).get(cid)
    if not seed:
        raise ValueError("Choose an immediate component as the seed")
    if uid:
        r = find_pattern(p, uid)
        if r["seed"] != cid:
            raise ValueError("Edit this pattern using its original seed")
        if axis != r["axis"]:
            r.pop("axis_basis", None)
    else:
        stem = seed["name"][:85] + " pattern"
        existing = {r["name"].casefold() for r in p.get("patterns", [])}
        initial = stem
        i = 1
        while initial.casefold() in existing:
            i += 1
            initial = f"{stem} {i}"
        r = dict(
            id=token("Y"),
            seed=cid,
            definition=seed["definition"],
            members=[],
            retired=[],
            name=initial,
        )
        p.setdefault("patterns", []).append(r)
    if layout:
        circular = layout in ("Circular", "Helix", "Spiral", "Polygon", "Axial")
    if not isinstance(spacing, str):
        spacing = f"{spacing} " + ("rad" if circular else "mm")
    if name is not None:
        r["name"] = valid_name(name.strip())
    if any(
        other is not r and other["name"].casefold() == r["name"].casefold()
        for other in p["patterns"]
    ):
        raise ValueError("Use a distinct name for this pattern")
    if layout:
        if not isinstance(options, (dict, type(None))):
            raise ValueError("Choose valid component layout settings")
        opts = deepcopy(arrays.DEFAULTS | r.get("options", {}) | (options or {}))
        if isinstance(opts["carrier"], str):
            opts["carrier"] = opts["carrier"].split("/") if opts["carrier"] else []
        if layout == "Mirror":
            opts["overrides"] = []
        axes = None
        if layout == "Reference":
            axes = arrays.reference_axes(p, doc.active, doc.model.parts, design, opts)
        same_layout = layout == r.get("layout")
        keep_skips = same_layout and _exclusions(exclude) == r["exclude"]
        keep_edits = same_layout and opts["overrides"] == r["options"]["overrides"]
        r.update(layout=layout, options=opts, count=count, spacing=spacing, axis=axis)
        arrays.configure(
            r,
            doc.result.quantities,
            axes,
            exclusions=None if keep_skips else exclude,
            adjustments=None if keep_edits else opts["overrides"],
        )
        count = r["count"]
        exclude = r["exclude"]
    elif r.get("layout"):
        raise ValueError("Choose a component layout when editing this array")
    elif options:
        raise ValueError("Choose a layout before editing advanced settings")
    r.update(
        axis=axis, count=count, spacing=spacing, circular=circular, exclude=_exclusions(exclude)
    )
    last = _materialize(p, r, doc.result.quantities)
    return doc.plan_design(design, last)


def edit_pattern(doc, uid, **updates):
    r = find_pattern(doc.design[doc.target], uid)
    fields = {key: r[key] for key in ("axis", "count", "spacing", "circular", "exclude", "name")}
    fields.update(layout=r.get("layout"), options=None)
    if (
        "circular" in updates
        and "layout" not in updates
        and r.get("layout") in ("Linear", "Circular")
    ):
        fields["layout"] = "Circular" if updates["circular"] else "Linear"
    if set(updates) - set(fields):
        raise ValueError("Unknown component pattern field")
    return pattern(doc, r["seed"], uid=r["id"], **(fields | updates))


def _manual(c):
    return c.get("before_rule", c.get("before_seed", c.get("suppressed", False)))


def _release(c):
    manual = _manual(c)
    for k in ("suppression_rule", "before_rule", "before_seed", "seed_suppressed"):
        c.pop(k, None)
    c["suppressed"] = manual


def suppression_rule(doc, cid, expression):
    """Blank clears the rule and restores the manual state preceding it."""
    design = doc.design
    c = index(design[doc.target]["components"]).get(cid)
    if not c:
        raise ValueError("Select an immediate component in this work part")
    _release(c)
    if expression.strip():
        c.update(suppression_rule=expression.strip(), before_rule=c["suppressed"])
    return doc.plan_design(design, cid)


def _all_components(p):
    return [*p["components"], *(c for r in p.get("patterns", []) for c in r["retired"])]


def _check_arrangements(p, q):
    names = set()
    components = index(_all_components(p))
    mates = index(p["mates"])
    for arrangement in p.get("arrangements", []):
        name = valid_name(arrangement["name"])
        if name.casefold() in names:
            raise ValueError("Use a different arrangement name")
        names.add(name.casefold())
        for item in arrangement["components"]:
            if item["id"] not in components:
                raise ValueError(
                    "Remove or revise arrangement "
                    + name
                    + " before removing a referenced component"
                )
            unpack(item["pose"])
        if any(item["id"] not in mates for item in arrangement["mates"]):
            raise ValueError(
                "A constraint belongs to arrangement " + name + ". Resolve the arrangement first"
            )
        arrangement_values.check(arrangement, mates, q)


def arrangement(doc, name, action="Save", *, policies=None, restore_values=True, strict=False):
    """Capture poses, suppression and optional constraint values for this definition."""
    if type(restore_values) is not bool or type(strict) is not bool:
        raise ValueError("Choose valid restore options")
    if policies is not None and action not in ("Save", "Update"):
        raise ValueError("Change constraint choices when saving or updating an arrangement")
    name = valid_name(name.strip())
    design = doc.design
    p = design[doc.target]
    entries = p.setdefault("arrangements", [])
    existing = next((item for item in entries if item["name"].casefold() == name.casefold()), None)
    if action == "Save":
        if existing:
            raise ValueError("This arrangement already exists. Use Update or a different name")
        existing = {"name": name}
        entries.append(existing)
    elif not existing:
        raise ValueError("Select a saved arrangement")
    if action in ("Save", "Update"):
        if not p["components"]:
            raise ValueError("Add a component to this assembly first")
        existing["components"] = [
            dict(
                id=c["id"],
                pose=deepcopy(c["pose"]),
                suppressed=_manual(c),
                fixed=c.get("fixed", False),
                rule=c.get("suppression_rule", ""),
            )
            for c in _all_components(p)
        ]
        existing["mates"] = arrangement_values.capture(
            p, existing if action == "Update" else None, policies
        )
    elif action == "Restore":
        components = index(_all_components(p))
        for item in existing["components"]:
            c = components[item["id"]]
            _release(c)
            c.update(
                pose=deepcopy(item["pose"]), fixed=item["fixed"], suppressed=item["suppressed"]
            )
            if item["rule"]:
                c.update(suppression_rule=item["rule"], before_rule=item["suppressed"])
        mates = index(p["mates"])
        for item in existing["mates"]:
            mates[item["id"]]["suppressed"] = item["suppressed"]
            if restore_values and "settings" in item:
                arrangement_values.restore(mates[item["id"]], item["settings"])
    elif action == "Delete":
        entries.remove(existing)
    else:
        raise ValueError("Save, update, restore or delete an arrangement")
    plan = doc.plan_design(design)
    if action == "Restore" and strict:
        changed = arrangement_values.differences(existing, plan.model.parts[doc.target].poses)
        if changed:
            names = ", ".join(components[c]["name"] for c in list(changed)[:8])
            raise ValueError(
                "Recorded positions differ for "
                + names
                + ". Check current expressions, constraints and placement rules."
            )
    return plan


def prepare(design, q):
    """Materialize the proposed configurations before graph validation."""
    for p in design.values():
        records = p.get("patterns", [])
        if len(index(records)) != len(records):
            raise ValueError("Duplicate pattern identity")
        driven = {}
        for r in records:
            valid_name(r["name"])
            if not re.fullmatch(r"Y[0-9a-f]{32}", r["id"]):
                raise ValueError("Invalid component pattern identity")
            _materialize(p, r, q)
            for cid in r["members"]:
                driven[cid] = r
        if p.get("arrangements"):
            _check_arrangements(p, q)
        by_id = index(p["components"])
        for m in p["mates"]:
            if m["moving"] in driven and not m.get("suppressed"):
                raise ValueError(
                    "A pattern drives this instance. Use it as a reference or constrain the seed"
                )
        visiting = set()
        done = set()

        def sync(cid):
            if cid in done:
                return
            if cid in visiting:
                raise ValueError("Circular component pattern dependency")
            visiting.add(cid)
            c = by_id[cid]
            if c.pop("seed_suppressed", False):
                c["suppressed"] = c.pop("before_seed", False)
            if c.get("suppression_rule"):
                try:
                    c["suppressed"] = condition(c["suppression_rule"], q)
                except ValueError as exc:
                    raise ValueError(c["name"] + " · Suppression rule · " + str(exc)) from exc
            if c.get("pattern") and cid not in driven:
                raise ValueError("Missing pattern for " + c["name"])
            if c.get("mirror_rule"):
                original = c["mirror_rule"]["source"]
                if original not in by_id:
                    raise ValueError(
                        c["name"] + " · Restore the mirror source or release the mirror placement"
                    )
                sync(original)
                if by_id[original].get("suppressed"):
                    c["seed_suppressed"] = True
                    c["before_seed"] = c.get("suppressed", False)
                    c["suppressed"] = True
            if cid in driven:
                if c.get("fixed"):
                    raise ValueError("A pattern instance is driven. Fix the seed instead")
                seed = driven[cid]["seed"]
                sync(seed)
                if by_id[seed].get("suppressed"):
                    c["seed_suppressed"] = True
                    c["before_seed"] = c.get("suppressed", False)
                    c["suppressed"] = True
            done.add(cid)
            visiting.remove(cid)

        for cid in by_id:
            sync(cid)
    if "root" in design and any(p.get("hand_source") for p in design.values()):
        from .kinematics.hands import synchronize

        synchronize(design)


def drivers(p, result, q, parts):
    """Map driven occurrences to their seed and parent-space transformation."""
    out = {}
    for r in p.get("patterns", []):
        if r.get("layout"):
            try:
                arrays.drivers(out, p, result, parts, r, q)
            except ValueError as exc:
                raise ValueError(r["name"] + " · " + str(exc)) from exc
            continue
        if r["axis"] not in result.frames:
            raise ValueError(r["name"] + " · Reselect the missing pattern axis")
        axis = result.frames[r["axis"]]
        if "axis_basis" in r:
            axis = compose(unpack(r["axis_basis"]), axis)
        stations, pitch = _stations(r, q)
        for station in stations:
            step = (station - 1) * pitch
            if r["circular"]:
                transform = compose(axis.offset((0, 0, 0), (0, 0, step)), inverse(axis))
            else:
                transform = Frame(mul(axis.z, step))
            out[r["members"][station - 2]] = arrays.Driver(
                (r["seed"],), lambda seed, t=transform: compose(t, seed)
            )
    if any(c.get("mirror_rule") for c in p["components"]):
        from .components.mirrors import drivers as mirror_drivers

        mirror_drivers(out, p, result, parts)
    return out


def regroup_patterns(p, subassembly, ids, frame):
    """Move each selected seed and its derived siblings together, preserving world geometry."""
    ids = set(ids)
    active = set(index(p["components"]))
    for r in list(p.get("patterns", [])):
        if r["seed"] not in ids:
            continue
        if r.get("layout") == "Reference":
            carrier = r["options"]["carrier"]
            if not carrier or carrier[0] not in ids:
                raise ValueError("Group the reference component with the seed of " + r["name"])
        elif r.get("layout") == "Along Curve":
            raise ValueError("The guide curve belongs to this work part. Keep the pattern here")
        elif r["axis"] not in ("ABS.X", "ABS.Y", "ABS.Z"):
            raise ValueError("Use a principal axis on " + r["name"] + " before grouping its seed")
        ids.update(set(r["members"]) & active)
        p["patterns"].remove(r)
        basis = unpack(r["axis_basis"]) if "axis_basis" in r else Frame()
        r["axis_basis"] = pose(relative(frame, basis))
        subassembly.setdefault("patterns", []).append(r)
    if any(ids.intersection(r["members"]) for r in p.get("patterns", [])):
        raise ValueError("Group the seed to include the complete component pattern")
    return ids


def extra_ids(p):
    """Additional identities to allocate when rekeying a definition."""
    mapping = {}
    for r in p.get("patterns", []):
        mapping[r["id"]] = token("Y")
        mapping.update({c["id"]: token("C") for c in r["retired"]})
    return mapping
