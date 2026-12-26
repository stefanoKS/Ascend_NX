"""In-context geometry and published inputs. Every link names its occurrence pair.

Geometry is evaluated in local part coordinates. Captured transforms describe
the actual placement used for the last rebuild. They are checked again after
solving constraints.
"""

from math import dist
from core.design import index, token, valid_name, packed_shape, ROOT
from core.features import reference_type
from core.rigid import unpack, pose, compose, relative
from core.frames import ABS, children
from core.topology import kind_of


def segments(path):
    return path.split("/") if path else []


def context(from_path, to_path, base=ROOT):
    return dict(base=base, origin=segments(from_path), destination=segments(to_path))


def relative_context(model, source, destination):
    """Record the shared assembly once, relative to its local origin."""
    first, second = segments(source), segments(destination)
    n = 0
    while n < min(len(first), len(second)) and first[n] == second[n]:
        n += 1
    base = model.owners["/".join(first[:n])]
    return dict(base=base, origin=first[n:], destination=second[n:])


def occurrence_pairs(model, owner, args):
    """Return complete source and target paths for every installed context."""
    ctx = args.get("context")
    if not ctx:
        return [(path, None) for path in model.uses(args["definition"])]
    pairs = []
    for base in model.uses(ctx["base"]):
        source = "/".join([*segments(base), *ctx["origin"]])
        target = "/".join([*segments(base), *ctx["destination"]])
        if model.owners.get(source) == args["definition"] and model.owners.get(target) == owner:
            pairs.append((source, target))
    return pairs


def preferred_pair(pairs, work):
    """An ambiguous use needs a pick, even if several occurrences have equal names."""
    if len(pairs) == 1:
        return pairs[0]
    matches = [pair for pair in pairs if work in pair]
    if len(matches) == 1:
        return matches[0]
    if work:
        matches = [
            pair for pair in pairs if any(path and path.startswith(work + "/") for path in pair)
        ]
        if len(matches) == 1:
            return matches[0]
    return None


def locator(design, base, components):
    world = ABS
    path = base
    for cid in components:
        item = index(design[path]["components"]).get(cid)
        if item is None:
            raise ValueError("Occurrence path no longer exists. Repair the association.")
        path = item["definition"]
        world = compose(world, unpack(item["pose"]))
    return path, world


def alignment(design, owner, args):
    ctx = args["context"]
    source, a = locator(design, ctx["base"], ctx["origin"])
    target, b = locator(design, ctx["base"], ctx["destination"])
    if source != args["definition"] or target != owner:
        raise ValueError("Part identity changed. Relink the geometry to a verified occurrence.")
    return relative(b, a)


def synchronize(design, links):
    changed = False
    for pid, rec in links:
        args = rec["args"]
        try:
            if args.get("interface"):
                interface = index(design[args["definition"]].get("interfaces", [])).get(
                    args["interface"]
                )
                if not interface:
                    raise ValueError("The source publication is missing")
                if interface["kind"] != args["entry_kind"]:
                    raise ValueError("The published object has changed type. Repair the link.")
                args["feature"] = interface["item"]
            f = alignment(design, pid, args)
            data = pose(f)
            if "transform" not in args or any(
                dist(a, b) > 1e-9 for a, b in zip(pose(unpack(args["transform"])), data)
            ):
                args["transform"] = data
                changed = True
        except (ValueError, KeyError) as exc:
            raise ValueError(rec["name"] + " · " + str(exc)) from exc
    return changed


def context_links(design):
    return [
        (pid, f)
        for pid, p in design.items()
        for f in p["features"]
        if f["op"] in ("linked", "linked_datum")
        and "context" in f["args"]
        and not f.get("suppressed")
    ]


def linked_shape(shape, args):
    from core.model import placement

    if args.get("edge_token"):
        from core.geometry_datums import edge_by_token

        shape = edge_by_token(shape, args["edge_token"])
    if args.get("face_token"):
        from core.geometry_datums import face_by_token

        shape = face_by_token(shape, args["face_token"])
    shape = shape.copy()
    if args.get("reflect"):
        from FreeCAD import Vector

        shape = shape.mirror(Vector(), Vector(1, 0, 0))
    if args.get("transform"):
        shape.Placement = placement(unpack(args["transform"])).multiply(shape.Placement)
    return shape


def linked_frame(built, rec, src):
    args = rec["args"]
    key = args["feature"]
    if key not in src.frames:
        raise ValueError("The source datum is missing")
    kind = args["entry_kind"]
    if kind not in ("axis", "point", "plane", "csys"):
        raise ValueError("Unknown linked datum type")
    uid = rec["id"]
    f = compose(unpack(args["transform"]), src.frames[key])
    built.frames[uid] = f
    built.geometry_datums[uid] = {"kind": kind, "name": rec["name"]}
    if kind == "csys":
        built.frames.update({uid + "." + k: v for k, v in children(f).items()})
    built.versions[uid] = f


def member_kind(doc, owner, key):
    body = doc.model.parts[owner]
    if key in body.shapes:
        shape = body.shapes[key]
        return (
            "solid"
            if shape.Solids
            else "sheet"
            if shape.Faces
            else "curve"
            if shape.Edges
            else "points"
        )
    if key.startswith("=") and key[1:] in doc.meta["parameters"]:
        return "expression"
    if key in body.frames:
        nodes = {**doc.nodes, **body.geometry_datums}
        return reference_type(nodes, key) or kind_of(key)
    raise ValueError("Select a current feature, datum or expression")


def publish(doc, name, item, *, uid=None, remove=False):
    design = doc.design
    records = design[doc.target].setdefault("interfaces", [])
    existing = index(records).get(uid)
    if uid and existing is None:
        raise ValueError("Select an existing publication")
    if remove:
        if not existing:
            raise ValueError("Choose a publication to remove")
        if any(f["args"].get("interface") == uid for p in design.values() for f in p["features"]):
            raise ValueError("Relink users of this publication before removing it")
        if any(
            e.get("interface") == uid
            for p in design.values()
            for e in p.get("linked_parameters", [])
        ):
            raise ValueError("A linked expression still uses this publication")
        records.remove(existing)
        return doc.plan_design(design)
    name = valid_name(name.strip())
    if any(p["name"].casefold() == name.casefold() and p["id"] != uid for p in records):
        raise ValueError("Use a different publication name")
    kind = member_kind(doc, doc.target, item)
    if existing:
        if existing["kind"] != kind:
            raise ValueError("Keep the published input type when changing its source")
        if kind == "expression" and existing["item"] != item:
            raise ValueError("Publish the other expression under a new name")
        existing.update(name=name, item=item)
    else:
        existing = dict(id=token("I"), kind=kind, item=item, name=name)
        records.append(existing)
    return doc.plan_design(design, existing["id"])


def check_publications(design, model, q):
    seen = set()
    for owner, p in design.items():
        state = model.parts[owner]
        for rec in p.get("interfaces", []):
            valid_name(rec["name"])
            uid = rec["id"]
            if uid in seen:
                raise ValueError("Duplicate product interface identity")
            seen.add(uid)
            key = rec["item"]
            if (
                key not in state.shapes
                and key not in state.frames
                and not (key.startswith("=") and key[1:] in q.values)
            ):
                raise ValueError(
                    rec["name"] + " · Published input is missing. Update the product interface."
                )
        for link in p.get("linked_parameters", []):
            src = index(design[link["source"]].get("interfaces", [])).get(link["interface"])
            if not src or src["kind"] != "expression" or link["name"] not in q.values:
                raise ValueError("Repair a missing interface expression")


def link(
    doc,
    name,
    source,
    item=None,
    *,
    interface=None,
    subname="",
    uid=None,
    construction=False,
    snapshot=False,
):
    if source not in doc.model.owners:
        raise ValueError("Choose a source occurrence")
    owner = doc.model.owners[source]
    if owner == doc.target:
        raise ValueError("The source must be a different part definition")
    design = doc.design
    name = valid_name(name.strip())
    if interface:
        record = index(design[owner].get("interfaces", [])).get(interface)
        if not record:
            raise ValueError("Choose a published input")
        item = record["item"]
        subname = ""
    kind = member_kind(doc, owner, item)
    if snapshot and (uid or kind in ("expression", "point", "axis", "plane", "csys")):
        raise ValueError("A snapshot requires a new geometry selection")
    if kind == "expression":
        if uid:
            raise ValueError("A geometry or datum link cannot be replaced by an expression")
        if not interface:
            raise ValueError("Select the expression through its product interface")
        params = doc.meta["parameters"]
        if not name.isidentifier() or name in params:
            raise ValueError("Give the new expression an unused identifier")
        params[name] = [params[item[1:]][0], item[1:]]
        p = design[doc.target]
        p.setdefault("linked_parameters", []).append(
            dict(source=owner, interface=interface, name=name)
        )
        return doc.plan_design(design, parameters=params)
    op = "linked_datum" if kind in ("point", "axis", "plane", "csys") else "linked"
    args = dict(
        definition=owner,
        feature=item,
        entry_kind=kind,
        context=relative_context(doc.model, source, doc.work),
    )
    if interface:
        args["interface"] = interface
    if subname:
        from core.geometry_datums import face_token, edge_token

        shape = (doc.model.at(source) if snapshot else doc.model.parts[owner]).shapes[item]
        if subname.startswith("Face"):
            args["face_token"] = face_token(shape, subname)
        elif subname.startswith("Edge"):
            args["edge_token"] = edge_token(shape, subname)
        else:
            raise ValueError("Pick an edge or a face on the source")
    if snapshot:
        state = doc.model.at(source)
        if item in state.facets:
            raise ValueError("Choose exact geometry for a snapshot")
        args["transform"] = pose(relative(doc.model.world[doc.work], doc.model.world[source]))
        captured = linked_shape(state.shapes[item], args)
        return doc.plan_feature(
            "imported", name, dict(brep=packed_shape(captured)), construction=bool(construction)
        )
    if uid:
        old = index(design[doc.target]["features"]).get(uid)
        if not old or "context" not in old["args"] or op != old["op"]:
            raise ValueError("Relink an existing association of the same type")
        if op == "linked_datum" and old["args"]["entry_kind"] != kind:
            raise ValueError("Choose the same datum type")
        if op == "linked":
            before = doc.active.shapes.get(uid)
            if before is not None:
                expected = (
                    "sheet" if "face_token" in args else "curve" if "edge_token" in args else kind
                )
                if member_kind(doc, doc.target, uid) != expected:
                    raise ValueError("Choose a source with the same geometry type")
    return doc.plan_feature(op, name, args, uid, construction=bool(construction))


def associations(doc):
    for owner, p in doc.design.items():
        for rec in p["features"]:
            if rec["op"] in ("linked", "linked_datum"):
                yield owner, rec
