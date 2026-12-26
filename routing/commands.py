"""History operations for route bodies and their associative assembly references."""

from copy import deepcopy
import json

from assembly import links
from core.design import feature, index, valid_name
from core.display import work_layer
from core.rigid import compose, relative
from .geometry import OPS, settings


def _locations(args, resolve):
    # An alternating set of XYZ rows and referenced points stays in user order.
    # point_refs also informs the shared history signature and dependency checks.
    for key, title in (("start_ref", "Start port"), ("end_ref", "End port")):
        if args[key]:
            args[key] = resolve(args[key], title)
    args["via"] = [
        resolve(row, f"Point {n}") if isinstance(row, str) else row
        for n, row in enumerate(args["via"], 1)
    ]
    args["point_refs"] = [row for row in args["via"] if isinstance(row, str)]
    return args


def external(doc, path, key):
    """An in-panel selection. The persistent record uses ordinary linked datums."""
    return key if path == doc.work else path + "@" + key


def frame_at(doc, ref):
    path, sep, key = ref.partition("@")
    if not sep:
        path, key = doc.work, ref
    if path not in doc.model.owners:
        raise ValueError("The selected port occurrence is unavailable")
    part = doc.model.parts[doc.model.owners[path]]
    if key not in part.frames:
        raise ValueError("Select a current coordinate system, axis or point")
    if path == doc.work:
        return part.frames[key]
    return compose(relative(doc.model.world[doc.work], doc.model.world[path]), part.frames[key])


def edit_args(doc, record):
    history = index(doc.design[doc.target]["features"])

    def expand(ref, title):
        helper = history.get(ref, {})
        if helper.get("route_owner") == record["id"]:
            a = helper["args"]
            pairs = links.occurrence_pairs(doc.model, doc.target, a)
            preferred = links.preferred_pair(pairs, doc.work)
            if preferred:
                return external(doc, preferred[0], a["feature"])
        return ref

    return _locations(settings(record["op"], deepcopy(record["args"])), expand)


def plan(doc, op, name, args, uid=None):
    if op not in OPS:
        raise ValueError("Choose a tube or harness route")
    name = valid_name(name.strip())
    graph = doc.design
    part = graph[doc.target]
    history = part["features"]
    if uid:
        current = index(history).get(uid)
        if not current or current["op"] != op:
            raise ValueError("Select a matching route in the current Work Part")
    else:
        color = [0.83, 0.47, 0.19] if op == "tube_route" else [0.18, 0.47, 0.62]
        current = feature(op, name, {}, color=color)
        layer = work_layer(graph)
        if layer != 1:
            current["layer"] = layer
        history.append(current)
    fid = current["id"]
    prior = [r for r in history if r.get("route_owner") == fid]
    keep = set()
    helpers = {}

    def resolve(ref, title):
        if not isinstance(ref, str) or not ref:
            raise ValueError("Choose a valid route reference")
        path, sep, key = ref.partition("@")
        if not sep:
            keep.add(ref)
            return ref
        if ref in helpers:
            return helpers[ref]["id"]
        frame_at(doc, ref)
        if path == doc.work:
            return key
        owner = doc.model.owners[path]
        if owner == doc.target:
            raise ValueError("A shared part cannot take a route port from another copy of itself")
        if getattr(doc.model.at(path), "installed_key", None):
            raise ValueError("Use an assembly datum to locate a deformable port")
        kind = links.member_kind(doc, owner, key)
        if kind not in ("point", "axis", "csys"):
            raise ValueError("Choose a port point, axis or coordinate system")
        context = links.relative_context(doc.model, path, doc.work)
        spec = dict(definition=owner, feature=key, entry_kind=kind, context=context)
        old = next((r for r in prior if all(r["args"].get(k) == v for k, v in spec.items())), None)
        if old:
            keep.add(old["id"])
            helpers[ref] = old
            return old["id"]
        datum = feature(
            "linked_datum",
            (name[:75] + " · " + title)[:100],
            spec,
            construction=True,
            hidden=True,
            route_owner=fid,
        )
        history.insert(history.index(current), datum)
        helpers[ref] = datum
        return datum["id"]

    values = settings(op, deepcopy(args))
    current.update(name=name, args=_locations(values, resolve))
    keep.update(helper["id"] for helper in helpers.values())
    prune(graph, doc.target, fid, keep)
    return doc.plan_design(graph, fid)


def prune(graph, owner, fid, keep=()):
    """Detach externally reused port links and remove unreferenced generated inputs."""
    history = graph[owner]["features"]
    for old in [rec for rec in history if rec.get("route_owner") == fid]:
        if old["id"] in keep:
            continue
        i = history.index(old)
        history.pop(i)
        # Leave a normal linked datum if a downstream feature or mate uses it.
        if old["id"] in json.dumps(graph):
            old.pop("route_owner", None)
            history.insert(i, old)


def port_name(doc, path, rec, side):
    args = rec["args"]
    key = args.get(side + "_ref")
    if not key:
        return "XYZ"
    model = doc.model
    features = doc.design[model.owners[path]]["features"]
    helper = index(features).get(key, {})
    if helper.get("route_owner") == rec["id"]:
        a = helper["args"]
        pairs = links.occurrence_pairs(model, model.owners[path], a)
        pair = links.preferred_pair(pairs, path)
        if pair:
            path, key = pair[0], a["feature"]
    parent, _, suffix = key.partition(".")
    names = {k: v["name"] for k, v in doc.nodes.items()}
    names.update({r["id"]: r["name"] for r in doc.design[model.owners[path]]["features"]})
    local = names.get(parent, parent) + ("." + suffix if suffix else "")
    return model.label(path) + " · " + local
