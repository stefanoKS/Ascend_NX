"""Transactional history changes and their regeneration hooks."""

from .design import feature, index, packed_shape, token, valid_name
from .rigid import pose, unpack


EDGE_RULES = ("All", "Straight", "Circular", "Parallel X", "Parallel Y", "Parallel Z")


def prepare_history(records, q):
    """Check native inputs even on suppressed records. Rollback masks a live rule."""
    from assembly.config_rules import condition

    prior = set()
    for rec in records:
        op, args = rec["op"], rec["args"]
        try:
            for key in ("before_rule", "before_rollback", "suppressed"):
                if (
                    key in rec
                    and type(rec[key]) is not bool
                    and (key == "suppressed" or rec[key] is not None)
                ):
                    raise ValueError("Invalid suppression state")
            if "suppression_rule" in rec:
                state = condition(rec["suppression_rule"], q)
                if "before_parent" in rec:
                    rec["before_parent"] = state
                elif "before_group" in rec:
                    rec["before_group"] = state
                elif "before_rollback" in rec:
                    rec["before_rollback"] = state
                rec["suppressed"] = state or "before_rollback" in rec or "before_group" in rec or "before_parent" in rec
            elif "before_rule" in rec:
                raise ValueError("Missing suppression rule")
            if "before_rollback" in rec and not rec.get("suppressed"):
                raise ValueError("Rolled-back feature cannot be active")
            if "consumed_inputs" in args or "frozen_anchors" in args:
                if op != "imported":
                    raise ValueError("Only explicit geometry may store frozen inputs")
                consumed = args.get("consumed_inputs", [])
                if (
                    not isinstance(consumed, list)
                    or any(not isinstance(v, str) or v not in prior for v in consumed)
                    or len(set(consumed)) != len(consumed)
                ):
                    raise ValueError("Frozen inputs must be unique earlier features")
                axes = args.get("frozen_anchors", {})
                if not isinstance(axes, dict) or set(axes) - {"Axis"}:
                    raise ValueError("Unexpected frozen anchor")
                for data in axes.values():
                    unpack(data)
            if op == "delete_body" and (
                set(args) != {"target"}
                or not isinstance(args["target"], str)
                or args["target"] not in prior
            ):
                raise ValueError("Delete Body needs one earlier target")
        except ValueError as exc:
            raise ValueError(f"{rec['name']} · {exc}") from exc
        prior.add(rec["id"])


def restore_anchors(built, fid, args):
    """Principal faces and geometry-derived axes regenerate from the BRep."""
    for key, data in args.get("frozen_anchors", {}).items():
        ref = fid + "." + key
        built.frames[ref] = built.anchors[ref] = unpack(data)


def _body(built, fid):
    shape = built.shapes.get(fid)
    if shape is None or not shape.Faces:
        raise ValueError("Choose an active solid or sheet feature")
    return shape


def delete_output(built, fid, args):
    target = args["target"]
    shape = _body(built, target)
    if target in built.consumed or target not in built.outputs:
        raise ValueError("The body has already been consumed or deleted")
    bodies = shape.Solids or shape.Shells or shape.Faces
    if len(bodies) != 1 or len(bodies[0].Faces) != len(shape.Faces):
        raise ValueError("Separate multiple bodies before deleting an individual body")
    built.consumed.add(target)


def edges_for(built, target, rule):
    """Resolve a rule against current exact geometry, without saved edge numbers."""
    import Part

    shape = _body(built, target)
    if rule not in EDGE_RULES:
        raise ValueError("Choose a supported edge rule")

    def matches(edge):
        if rule == "All":
            return True
        if rule == "Circular":
            return isinstance(edge.Curve, Part.Circle)
        if not isinstance(edge.Curve, Part.Line):
            return False
        return (
            rule == "Straight" or abs(tuple(edge.Curve.Direction)["XYZ".index(rule[-1])]) > 1 - 1e-9
        )

    return [edge for edge in shape.Edges if edge.Length > 1e-9 and matches(edge)]


def validate_groups(part, built):
    groups = part.get("edge_groups", [])
    if not isinstance(groups, list):
        raise ValueError("Invalid edge group list")
    names = set()
    records = index(part["features"])
    for item in groups:
        if (
            not isinstance(item, dict)
            or set(item) != {"target", "name", "rule"}
            or item["rule"] not in EDGE_RULES
        ):
            raise ValueError("Invalid edge rule")
        name = valid_name(item["name"]).strip().casefold()
        uid = item["target"]
        if name in names or not isinstance(uid, str) or uid not in records:
            raise ValueError("Duplicate edge group or missing owner")
        names.add(name)
        if not records[uid].get("suppressed"):
            _body(built, uid)
    for group in part["groups"]:
        if "body_group" in group and type(group["body_group"]) is not bool:
            raise ValueError("Invalid body group")
        if group.get("body_group"):
            for uid in group["members"]:
                if uid not in records:
                    raise ValueError("Body groups require modeling features")
                if not records[uid].get("suppressed"):
                    _body(built, uid)


def _entry(part, uid):
    rec = index(part["features"]).get(uid)
    if not rec:
        raise ValueError("Select a feature in this work part")
    return rec


def _set(rec, key, value):
    if value is None:
        rec.pop(key, None)
    else:
        rec[key] = value


def feature_rule(doc, uid, expression):
    design = doc.design
    rec = _entry(design[doc.target], uid)
    if rec.get("include_dependents"):
        raise ValueError("Resume dependent features before applying a rule")
    key = next((k for k in ("before_parent","before_group","before_rollback") if k in rec),"suppressed")
    if expression.strip():
        rec.setdefault("before_rule", rec.get(key))
        rec["suppression_rule"] = expression.strip()
    elif "suppression_rule" in rec:
        rec.pop("suppression_rule")
        _set(rec, key, rec.pop("before_rule", None))
        if key != "suppressed":
            rec.setdefault(key, None)
    else:
        raise ValueError("Enter a suppression comparison")
    return doc.plan_design(design, uid)


def remove_parameters(doc, uid):
    """Freeze the evaluated BRep, retaining the feature identity and output ownership."""
    from .history import consumed

    design = doc.design
    part = design[doc.target]
    rec = _entry(part, uid)
    shape = _body(doc.active, uid)
    if rec["op"]=="facet_mesh":
        raise ValueError("Use Convert Mesh before removing parameters")
    if rec["op"] == "imported":
        raise ValueError("The shape is already explicit geometry")
    if rec.get("suppression_rule"):
        raise ValueError("Clear the suppression rule before removing parameters")
    used = consumed(rec["op"], rec["args"])
    args = {"brep": packed_shape(shape)}
    inputs = [item["id"] for item in part["features"] if item["id"] in used]
    if inputs:
        args["consumed_inputs"] = inputs
    if uid + ".Axis" in doc.active.anchors:
        args["frozen_anchors"] = {"Axis": pose(doc.active.anchors[uid + ".Axis"])}
    rec.update(op="imported", args=args)
    return doc.plan_design(design, uid)


def delete_body(doc, uid, name="Delete Body"):
    design = doc.design
    part = design[doc.target]
    _entry(part, uid)
    _body(doc.active, uid)
    item = feature("delete_body", name.strip(), dict(target=uid))
    part["features"].append(item)
    return doc.plan_design(design, item["id"])


def _slots(rec):
    """Writable geometry fields only. Expressions and labels are never text-replaced."""
    from .history import REFERENCES, FRAME_KEYS

    args = rec["args"]
    for key in REFERENCES + FRAME_KEYS:
        if isinstance(args.get(key), str) and args[key]:
            yield key, args, key, key in FRAME_KEYS
    for i,_ in enumerate(args.get("point_refs",())):
        yield f"Hole position {i+1}",args["point_refs"],i,True
    for key in ("sections", "guides", "tools", "targets"):
        for i, _ in enumerate(args.get(key, ())):
            yield f"{key} {i + 1}", args[key], i, False
    for snap in args.get("curve_snaps", ()):
        yield f"Spline point {snap['row']}", snap, "owner", False
        if snap["kind"] == "intersection":
            yield f"Crossing curve {snap['row']}", snap["other"], "owner", False
    for i, _ in enumerate(args.get("station_sources", ())):
        yield f"Station source {i + 1}", args["station_sources"], i, False
    if rec["op"] == "sketch":
        for i, element in enumerate(args["elements"]):
            if element.get("link"):
                yield f"projection {i + 1}", element["link"], "source", False


def references(rec):
    return {slot: container[key] for slot, container, key, _ in _slots(rec)}


def _kind(doc, ref):
    from .features import reference_type
    from .topology import kind_of

    return reference_type(doc.reference_nodes, ref) or kind_of(ref)


def alternatives(doc, rec, slot):
    """Only references that precede the consumer are valid in linear history."""
    eligible = set(doc.local_nodes) | {"ABS"}
    for item in doc.design[doc.target]["features"]:
        if item["id"] == rec["id"]:
            break
        eligible.add(item["id"])
    for name, obj, key, frame in _slots(rec):
        if name != slot:
            continue
        old = obj[key]
        if frame:
            kind = _kind(doc, old)
            if slot in ("x_plane", "y_plane", "head_plane", "start_plane"):
                kind = "plane"
            elif old not in doc.active.frames and "." not in old:
                if slot in ("position", "origin", "start_ref", "end_ref"):
                    kind = "point"
                elif slot in ("frame", "destination"):
                    kind = "csys"
                elif slot in ("axis", "axis2", "direction", "horizontal"):
                    kind = "axis"
            return [
                k
                for k in doc.active.frames
                if k.partition(".")[0] in eligible and _kind(doc, k) == kind
            ]
        result = [fid for fid in doc.active.shapes if fid in eligible]
        if slot == "section" and rec["op"] in ("extrude", "revolve"):
            result.extend(
                k
                for k in doc.active.frames
                if k.partition(".")[0] in doc.active.shapes
                and k.partition(".")[0] in eligible
                and _kind(doc, k) == "plane"
            )
        return result
    return []


def repair_references(doc, uid, slot, replacement, *, resume=False, suppress_parent=False):
    design = doc.design
    part = design[doc.target]
    rec = _entry(part, uid)
    if replacement not in alternatives(doc, rec, slot):
        raise ValueError("Select a compatible earlier support in this part")
    for name, obj, key, _ in _slots(rec):
        if name == slot:
            old = obj[key]
            if old == replacement:
                raise ValueError("Select a different support")
            obj[key] = replacement
            break
    if resume:
        if "before_rollback" in rec or rec.get("suppression_rule"):
            raise ValueError("Restore the timeline or clear the suppression rule first")
        rec.pop("suppressed", None)
    if suppress_parent:
        parent = _entry(part, old.partition(".")[0])
        if "before_rollback" in parent or parent.get("suppression_rule"):
            raise ValueError("The previous support is controlled by the timeline or a rule")
        parent["suppressed"] = True
    return doc.plan_design(design, uid)


def _category(doc, uid):
    shape = doc.active.shapes.get(uid)
    if shape is None:
        raise ValueError("Choose an active geometry feature")
    if shape.Solids:
        return "solid"
    if shape.Faces:
        return "sheet"
    return "curve" if shape.Edges else "point"


def replace_feature(doc, uid, replacement):
    """Substitute one existing feature and re-evaluate semantic support names and picks."""
    from assembly.actions import remap

    design = doc.design
    part = design[doc.target]
    if not replacement:
        raise ValueError("Select the replacement feature")
    rec, other = _entry(part, uid), _entry(part, replacement)
    if uid == replacement or _category(doc, uid) != _category(doc, replacement):
        raise ValueError("Choose a different feature of the same geometry type")
    if replacement in doc.active.consumed and uid not in doc.active.consumed:
        raise ValueError("The replacement has already been consumed")
    records = part["features"]
    order = records.index(rec)
    if records.index(other) > order:
        records.remove(other)
        records.insert(order, other)
    records.remove(rec)
    # IDs are unique across definitions. Keep cross-part links and mate ends in sync.
    for p in design.values():
        for item in p["features"]:
            if item["op"] == "linked" and item["args"]["feature"] == uid:
                item["args"]["feature"] = replacement
            for _, obj, k, _ in _slots(item):
                ref = obj[k]
                if isinstance(ref, str) and ref.partition(".")[0] == uid:
                    new = replacement + ref[len(uid) :]
                    if "." in ref and new not in doc.active.frames:
                        raise ValueError(
                            f"{item['name']} · Missing or ambiguous {ref.partition('.')[2]} support"
                        )
                    obj[k] = new
            if "consumed_inputs" in item["args"]:
                item["args"]["consumed_inputs"] = list(
                    dict.fromkeys(remap(item["args"]["consumed_inputs"], {uid: replacement}))
                )
        for key in (
            "mates",
            "patterns",
            "groups",
            "selection_sets",
            "reference_sets",
            "edge_groups",
            "hand_anchors",
        ):
            if key in p:
                p[key] = remap(p[key], {uid: replacement})
        for key in ("groups", "selection_sets", "reference_sets"):
            for g in p.get(key, []):
                g["members"] = list(dict.fromkeys(g["members"]))
    change = doc.plan_design(design, replacement)
    renewed = change.model.parts[doc.target]
    exposed = set(renewed.outputs) - set(doc.active.outputs)
    unexpected = [
        r["name"]
        for fid, r in renewed.outputs.items()
        if fid in exposed and fid != replacement and renewed.shapes[fid].Faces
    ]
    if unexpected:
        raise ValueError("Replacement would restore consumed bodies · " + ", ".join(unexpected))
    return change


def independent_sketch(doc, uid, name, consumers=()):
    from assembly.actions import independent_parameters, remap

    design = doc.design
    part = design[doc.target]
    source = _entry(part, uid)
    if source["op"] != "sketch" or uid not in doc.active.shapes:
        raise ValueError("Select an active sketch")
    copy, params = independent_parameters(doc, name, source)
    new = token("F")
    copy.update(id=new, name=name.strip())
    records = part["features"]
    records.insert(records.index(source) + 1, copy)
    for fid in set(consumers):
        item = _entry(part, fid)
        if uid not in doc.active.parents.get(fid, ()):
            raise ValueError(item["name"] + " · Choose a direct consumer of the sketch")
        item["args"] = remap(item["args"], {uid: new})
    return doc.plan_design(design, new, parameters=params)


def timeline(doc, action):
    from .organize import rollback

    records = doc.design[doc.target]["features"]
    if not records:
        raise ValueError("The work part has no modeling history")
    last = len(records) - 1
    current = next((i - 1 for i, r in enumerate(records) if "before_rollback" in r), last)
    if action == "next_boolean":

        def material(item):
            return (
                item["op"]
                in (
                    "boolean",
                    "unite",
                    "subtract",
                    "intersect",
                    "hole",
                    "threaded_hole",
                    "pocket",
                    "groove",
                    "boss",
                    "rib",
                    "slot_cut",
                )
                or item["args"].get("boolean", "New") != "New"
            )

        pos = next((i for i, r in enumerate(records) if i > current and material(r)), None)
        if pos is None:
            raise ValueError("No later material operation")
    else:
        pos = {
            "first_feature": 0,
            "previous_feature": max(0, current - 1),
            "next_feature": min(last, current + 1),
            "last_feature": last,
        }.get(action)
        if pos is None:
            raise ValueError("Unknown history action")
    return rollback(doc, records[pos]["id"])


def update_model(doc):
    """Re-evaluate the native graph with normal signature caching and no edit transaction."""
    change = doc.plan_design(doc.design)
    rebuilt = sum(
        1
        for pid, p in change.model.parts.items()
        for fid, v in p.versions.items()
        if doc.model.parts[pid].versions.get(fid) is not v
    )
    doc.host.recompute()
    doc.model = change.model
    doc.result = change.result
    return rebuilt


def body_group(doc, name, members, uid=None):
    design = doc.design
    part = design[doc.target]
    members = list(dict.fromkeys(members))
    for item in members:
        _body(doc.active, item)
    if uid:
        group = index(part["groups"]).get(uid)
        if not group or not group.get("body_group"):
            raise ValueError("Select an existing body group")
    else:
        group = {"id": token("G"), "body_group": True}
        part["groups"].append(group)
    group.update(name=name.strip(), members=members)
    return doc.plan_design(design, group["id"])


def edge_group(doc, name, target="", rule="All", *, previous=None, remove=False):
    design = doc.design
    groups = design[doc.target].setdefault("edge_groups", [])
    if previous:
        item = next((g for g in groups if g["name"] == previous), None)
        if item is None:
            raise ValueError("Choose a saved edge group")
        groups.remove(item)
    elif remove:
        raise ValueError("Choose a saved edge group")
    if not remove:
        if not edges_for(doc.active, target, rule):
            raise ValueError("No edges match the rule")
        groups.append(dict(name=name.strip(), target=target, rule=rule))
    return doc.plan_design(design, target if not remove else "")
