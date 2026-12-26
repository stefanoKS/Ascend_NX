"""Atomic module publication, instantiation, input edits and output naming."""

from copy import deepcopy

from assembly.links import member_kind
from core.design import feature, index, token, valid_name
from core.display import work_layer
from .schema import compile_inputs, external, fields, validate_export
from .supports import capture_planes


def publishers(doc):
    for pid, p in doc.design.items():
        for f in p["features"]:
            if "module_export" in f:
                yield pid, f["id"], f["module_export"]


def instances(doc):
    for f in doc.design[doc.target]["features"]:
        if "module_instance" in f:
            yield f["id"], f["module_instance"]


def publish(doc, name, members, inputs, outputs):
    """Inputs use (feature, field, label, lower, upper). Outputs use (feature, label)."""
    graph = doc.design
    part = graph[doc.target]
    entries = index(part["features"])
    if not members or any(k not in entries for k in members):
        raise ValueError("Select work part features for the module")
    last = entries[members[-1]]
    if last.get("module_export"):
        raise ValueError("The final feature already publishes a module")
    name = valid_name(name.strip())
    if any(
        pid == doc.target and p["name"].casefold() == name.casefold()
        for pid, _, p in publishers(doc)
    ):
        raise ValueError("Use a distinct module name")
    pub = dict(name=name, members=list(members), inputs=[], references=[], outputs=[])
    for fid, key, label, lower, upper in inputs:
        if fid not in members or key not in fields(entries[fid]):
            raise ValueError("Select a supported input on a module feature")
        kind, _ = fields(entries[fid])[key]
        pub["inputs"].append(
            dict(
                feature=fid,
                field=key,
                name=valid_name(label.strip()),
                kind=kind,
                low=lower,
                high=upper,
            )
        )
    for key, targets in external(entries, members).items():
        kind = member_kind(doc, doc.target, key)
        first = targets[0]
        label = entries[first["feature"]]["name"] + " · " + first["field"].replace("_", " ")
        pub["references"].append(dict(name=label, kind=kind, targets=targets))
    for fid, label in outputs:
        pub["outputs"].append(
            dict(
                feature=fid, name=valid_name(label.strip()), kind=member_kind(doc, doc.target, fid)
            )
        )
    pub["planes"] = capture_planes(doc.active, entries, members)
    validate_export(entries, last["id"], pub, doc.result.quantities)
    last["module_export"] = pub
    return doc.plan_design(graph, last["id"])


def publication(graph, owner, uid):
    rec = index(graph.get(owner, {}).get("features", [])).get(uid)
    if not rec or "module_export" not in rec:
        raise ValueError("Select a published module")
    return rec["module_export"]


def validate_references(doc, specs, refs):
    if len(specs) != len(refs):
        raise ValueError("Choose a work reference for each module input")
    for spec, key in zip(specs, refs, strict=True):
        if not key or member_kind(doc, doc.target, key) != spec["kind"]:
            raise ValueError(f"Choose a {spec['kind']} for {spec['name']}")


def new_interface(part, name, fid, kind):
    items = part.setdefault("interfaces", [])
    name = valid_name(name.strip())
    if any(i["name"].casefold() == name.casefold() for i in items):
        raise ValueError("Use a distinct output name or instance label")
    uid = token("I")
    items.append(dict(id=uid, name=name, item=fid, kind=kind))
    return uid


def instantiate(doc, source, publication_id, name, references, values=None):
    graph = doc.design
    pub = publication(graph, source, publication_id)
    validate_references(doc, pub["references"], references)
    if values is None:
        values = [""] * len(pub["inputs"])
    name = valid_name(name.strip())
    if len(values) != len(pub["inputs"]):
        raise ValueError("Supply one value or a blank for each module dimension")
    part = graph[doc.target]
    members = [token("F") for _ in pub["members"]]
    link = dict(
        name=name,
        source=source,
        local=source == doc.target,
        publication=publication_id,
        members=members,
        references=list(references),
        values=list(values),
        interfaces=[],
    )
    entries = index(graph[source]["features"])
    link["baseline"] = compile_inputs(entries, pub, link, doc.result.quantities)
    layer = work_layer(graph)
    mapping = dict(zip(pub["members"], members, strict=True))
    names = {}
    for spec in pub["outputs"]:
        label = name + " · " + spec["name"]
        key = spec["feature"]
        link["interfaces"].append(new_interface(part, label, mapping[key], spec["kind"]))
        names.setdefault(key, label)
    for fid, args in zip(pub["members"], link["baseline"], strict=True):
        src = entries[fid]
        rec = feature(
            src["op"],
            names.get(fid, name + " · " + src["name"]),
            args,
            mapping[fid],
            module_anchor=members[-1],
        )
        if layer != 1:
            rec["layer"] = layer
        if src.get("construction"):
            rec["construction"] = True
        if src.get("template_limits"):
            rec["template_limits"] = deepcopy(src["template_limits"])
        planes = [
            dict(suffix=spec["suffix"], basis=spec["basis"])
            for spec in pub["planes"]
            if spec["feature"] == fid
        ]
        if planes:
            rec["module_planes"] = planes
        part["features"].append(rec)
    part["features"][-1]["module_instance"] = link
    return doc.plan_design(graph, members[-1])


def _instance(part, uid):
    if not uid:
        raise ValueError("Choose a module instance in the Work Part")
    rec = index(part["features"]).get(uid, {})
    if "module_instance" not in rec:
        raise ValueError("Choose the instance's final feature")
    return rec["module_instance"]


def bind(doc, uid, references, values):
    graph = doc.design
    link = _instance(graph[doc.target], uid)
    pub = publication(graph, link["source"], link["publication"])
    validate_references(doc, pub["references"], references)
    if len(values) != len(pub["inputs"]):
        raise ValueError("Supply a value or a blank for each dimension")
    link.update(references=list(references), values=list(values))
    return doc.plan_design(graph, uid)


def rename_output(doc, uid, interface, name):
    graph = doc.design
    part = graph[doc.target]
    link = _instance(part, uid)
    if interface not in link["interfaces"]:
        raise ValueError("Choose a published result of this instance")
    name = valid_name(name.strip())
    outputs = index(part["interfaces"])
    if any(i != interface and o["name"].casefold() == name.casefold() for i, o in outputs.items()):
        raise ValueError("Use a distinct output name")
    output = outputs[interface]
    output["name"] = name
    index(part["features"])[output["item"]]["name"] = name
    return doc.plan_design(graph, output["item"])


def update(doc, uid="", *, action="Regenerate"):
    graph = doc.design
    if action == "Regenerate":
        return doc.plan_design(graph, uid)
    part = graph[doc.target]
    link = _instance(part, uid)
    if action == "Reset overrides":
        link["values"] = [""] * len(link["values"])
    elif action == "Detach":
        entries = index(part["features"])
        for key in link["members"]:
            entries[key].pop("module_anchor", None)
        del entries[uid]["module_instance"]
    else:
        raise ValueError("Select a module update action")
    return doc.plan_design(graph, uid)
