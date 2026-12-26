"""Mirror sibling occurrences using proper rotations and optional live positioning."""

from copy import deepcopy
from math import dist

from core.design import component, index, token
from core.frames import ABS, Frame, mul
from core.rigid import compose, inverse, mirrored, pose, relative
from .arrays import Driver
from assembly.constraints.constraint_refs import resolve
from assembly.kinematics.hands import _mirror_motion, anchor, opposite, mirror_cylindrical
from assembly.constraints.cylindrical import FIELDS as CYLINDRICAL_FIELDS
from assembly.constraints.relations import category

METHODS = ("Reuse", "Linked hand", "Independent hand", "Existing hand")
GENERATED = ("Linked hand", "Independent hand")


def aligned(seed, plane, source=ABS, target=ABS, normal="X"):
    """Orient a selected target frame at the reflected source frame."""
    f = mirrored(compose(seed, source), plane)
    if normal == "Y":
        f = Frame(f.o, mul(f.x, -1), mul(f.y, -1), f.z)
    elif normal == "Z":
        f = Frame(f.o, mul(f.x, -1), f.y, mul(f.z, -1))
    elif normal != "X":
        raise ValueError("Choose X, Y or Z as the derived direction")
    return compose(f, inverse(target))


def _aligner(rule, result, parts):
    try:
        plane = result.frames[rule["plane"]]
        a = resolve(parts[rule["source_part"]], rule["source_frame"])
        b = (
            resolve(parts[rule["target_part"]], rule["target_frame"])
            if rule["target_frame"] != "ABS"
            else ABS
        )
    except (KeyError, ValueError) as exc:
        raise ValueError("Reselect the mirror plane and matching references") from exc
    return lambda seed: aligned(seed, plane, a, b, rule["normal"])


def drivers(out, p, result, parts):
    cs = index(p["components"])
    for item in cs.values():
        rule = item.get("mirror_rule")
        if not rule:
            continue
        cid = item["id"]
        name = item["name"] + " · "
        ref = rule["source"]
        if ref not in cs or ref == cid or rule["source_part"] != cs[ref]["definition"]:
            raise ValueError(name + "Restore the source component or release its mirror placement")
        if rule["target_part"] != item["definition"] or rule["method"] not in METHODS:
            raise ValueError(name + "Restore the opposite component or edit Mirror Component")
        if cid in out or item.get("fixed") or item.get("placement_rule") or item.get("hand_driver"):
            raise ValueError(name + "Release the mirror placement before assigning another driver")
        if any(m["moving"] == cid and not m.get("suppressed") for m in p["mates"]):
            raise ValueError(
                name + "Release the mirror placement before constraining this component"
            )
        out[cid] = Driver((ref,), _aligner(rule, result, parts))


def rekey(design, owner, cid, key, refs):
    for item in owner["components"]:
        r = item.get("mirror_rule")
        if not r:
            continue
        for side, member in (("source", r["source"]), ("target", item["id"])):
            if member == cid:
                if side == "source" and r["method"] == "Linked hand":
                    # A source made unique must not keep pointing its follower
                    # at the original shape or change any other use of that shape.
                    from core.design import part

                    old = design[r["target_part"]]
                    if (
                        any(not f.get("hand_body") for f in old["features"])
                        or any(not c.get("hand_driver") for c in old["components"])
                        or old["mates"]
                        or old["datums"]
                        or old.get("hand_anchors")
                    ):
                        raise ValueError(
                            "Release the customized mirror placement before making its source unique"
                        )
                    target = token("P")
                    new = part((old["name"][:88] + " independent")[:100])
                    new["hand_source"] = dict(series=target, source=key)
                    design[target] = new
                    item["definition"] = r["target_part"] = target
                r[side + "_part"] = key
                old, sep, part = r[side + "_frame"].partition(".")
                r[side + "_frame"] = refs.get(old, old) + sep + part


def _mates(doc, p, design, selected, created, mapping):
    originals = index(p["mates"])
    included = {
        mid: token("M")
        for mid, m in originals.items()
        if m["moving"] in selected and not m.get("suppressed")
    }
    for mid, new_id in included.items():
        old = originals[mid]
        cid = old["moving"]
        internal = old["reference"] in selected
        target = created[cid]
        new = deepcopy(old)
        new.update(id=new_id, moving=target["id"], name=(target["name"] + " " + old["kind"])[:100])
        if internal:
            new["reference"] = created[old["reference"]]["id"]
        for side, fields in (
            ("moving", ("local", "local2")),
            ("reference", ("remote", "remote2", "about")),
        ):
            member = old[side]
            for field in fields:
                if not old.get(field) or new["kind"] == "Bond":
                    continue
                if side == "reference" and not internal:
                    suffix = {"remote": "", "remote2": "2", "about": "_about"}[field]
                    value = mapping.get(mid + suffix)
                    if not value:
                        raise ValueError("Resolve the mirrored mate " + old["name"])
                    new[field] = value
                    continue
                method = selected[member]
                if method == "Existing hand":
                    raise ValueError(
                        "Place an existing hand by its alignment references. Add mates after placement."
                    )
                if method in GENERATED:
                    if new["kind"] == "Fit":
                        raise ValueError("Reconnect the mirrored Fit using its new wall references")
                    source = index(p["components"])[member]["definition"]
                    new[field] = anchor(
                        doc,
                        design,
                        created[member]["definition"],
                        source,
                        old[field],
                        method == "Linked hand",
                    )
        if old["kind"] == "Bond":
            from core.rigid import unpack

            parent = (
                unpack(created[old["reference"]]["pose"])
                if internal
                else doc.active.poses.get(old["reference"], ABS)
            )
            new["bond"] = pose(relative(parent, unpack(target["pose"])))
        if "motion" in new:
            if new["motion"].get("source") and new["motion"]["source"] not in included:
                raise ValueError("Include the driving joint for " + old["name"])
            _mirror_motion(new, included, originals)
        reflected_pair = internal and selected[cid] in GENERATED and selected[old["reference"]] in GENERATED
        if new["kind"] == "Cylindrical":
            if reflected_pair:
                mirror_cylindrical(new)
            elif any(field in new for field in CYLINDRICAL_FIELDS):
                raise ValueError(
                    old["name"] + " · Mirror both hands or add the cylindrical limits and values after placement"
                )
        if reflected_pair:
            if (
                new.get("about")
                or new.get("lock")
                or new["kind"] in ("Rigid", "Slide", "Lock rotation")
            ):
                new["angle"] = "-(" + str(old.get("angle", 0)) + ")"
        p["mates"].append(new)


def mirror(
    doc,
    cid,
    plane,
    name,
    method="Reuse",
    *,
    mapping=None,
    existing="",
    source_frame="ABS",
    target_frame="ABS",
    normal="X",
    follow=False,
    uid="",
    additional=None,
    copy_sets=True,
):
    design = doc.design
    p = design[doc.target]
    cs = index(p["components"])
    if plane not in doc.active.frames or category(doc.nodes, plane) != "plane":
        raise ValueError("Choose a mirror plane on the Work Part")
    if cid in (additional or {}):
        raise ValueError("Choose each component only once")
    selected = {cid: method, **(additional or {})}
    if follow and mapping is not None:
        raise ValueError("Choose either a mirror placement or mapped constraints")
    if uid and (uid not in cs or not cs[uid].get("mirror_rule") or uid in selected or additional):
        raise ValueError("Edit a single retained mirror placement")
    if uid and mapping is not None:
        raise ValueError("Release the mirror placement before adding constraints")
    if method == "Existing hand" and (existing not in design or existing == doc.target):
        raise ValueError("Choose the existing opposite part")
    created = {}
    memos = {key: {} for key in GENERATED}
    display_ids = {key: {} for key in GENERATED}
    for src, mode in selected.items():
        if src not in cs or src not in doc.active.poses or mode not in METHODS:
            raise ValueError("Choose an active component and its mirror method")
        if mode == "Existing hand" and src != cid:
            raise ValueError("Select the existing opposite as the first component")
        source = cs[src]
        key = source["definition"]
        title = name if src == cid else source["name"][:93] + " mirror"
        first, second, direction = (
            (source_frame, target_frame, normal)
            if src == cid and mode not in GENERATED
            else ("ABS", "ABS", "X")
        )
        if source.get("deformation") and mode in GENERATED:
            raise ValueError(
                title + " · Create a separate part for the installed size before reflecting it"
            )
        if mode == "Existing hand":
            key = existing
        elif mode in GENERATED:
            if (
                uid
                and cs[uid]["mirror_rule"]["method"] == mode
                and cs[uid]["mirror_rule"]["source"] == src
            ):
                key = cs[uid]["definition"]
            else:
                key = opposite(
                    doc,
                    design,
                    key,
                    title,
                    mode == "Linked hand",
                    memo=memos[mode],
                    display_ids=display_ids[mode] if copy_sets and not uid else None,
                )
        rule = dict(
            source=src,
            source_part=source["definition"],
            target_part=key,
            method=mode,
            plane=plane,
            source_frame=first,
            target_frame=second,
            normal=direction,
        )
        transform = _aligner(rule, doc.active, doc.model.parts)
        frame = transform(doc.active.poses[src])
        if uid:
            item = cs[uid]
            item.update(name=title, definition=key, pose=pose(frame))
            item.pop("mirror_rule", None)
            item.pop("deformation", None)
        else:
            item = component(key, title, frame)
            p["components"].append(item)
        if mode == "Reuse" and source.get("deformation"):
            item["deformation"] = deepcopy(source["deformation"])
        if follow:
            item["mirror_rule"] = rule
        created[src] = item
    if copy_sets and not uid:
        from .reference_sets import assignments

        for kind in ("Reuse", *GENERATED):
            pairs = {k: created[k]["id"] for k in selected if selected[k] == kind}
            assignments(
                doc, design, pairs, owners=memos.get(kind), descendants=display_ids.get(kind)
            )
    if mapping is not None:
        _mates(doc, p, design, selected, created, mapping)
    parameters = None
    if memos["Independent hand"]:
        # Clone only dimensions in independent internal mates. Definition,
        # component and source IDs are never parameter expressions.
        from assembly.actions import independent_parameters

        records = [m for key in memos["Independent hand"].values() for m in design[key]["mates"]]
        quantities = [{k: m[k] for k in (*CYLINDRICAL_FIELDS, "motion") if k in m} for m in records]
        copied, parameters = independent_parameters(doc, name, quantities)
        for record, settings in zip(records, copied):
            record.update(settings)
    change = doc.plan_design(design, created[cid]["id"], parameters=parameters)
    if mapping is not None:
        for output in created.values():
            requested = output["pose"]
            solved = pose(change.model.parts[doc.target].poses[output["id"]])
            if dist(requested[0], solved[0]) > 1e-6:
                raise ValueError(
                    output["name"]
                    + " · The mapped mates move this component away from its mirrored position"
                )
    return change
