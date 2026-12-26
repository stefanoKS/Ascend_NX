"""Plan multiple work-part results as one disposable preview and one undo step."""

from core.design import feature, index, packed_shape, token, valid_name
from core.display import work_layer
from core.features import evaluate

from .part_mirror import bind, build, prepare, seeds
from .part_mirror_geometry import collection, objects


def plan_mirror(doc, name, arguments, uid=None, parameters=None):
    raw = dict(arguments)
    options = {}
    for key, default in (("associative", True), ("separate", False), ("group_result", False),
                         ("inherit_color", False), ("inherit_material", False)):
        options[key] = raw.pop(key, default)
        if type(options[key]) is not bool:
            raise ValueError("Choose a valid mirror output option")
    independent = not options["associative"]
    separate = options["separate"]
    if not (independent or separate or options["group_result"] or options["inherit_color"]
            or options["inherit_material"]):
        return doc.plan_feature("mirror", name, raw, uid, parameters=parameters)
    if uid:
        raise ValueError("Create a new mirror to change result organization or associativity")
    if raw["method"] == "Features" or raw.get("join", "None") != "None":
        raise ValueError("Only unjoined copies support these output settings")
    keys = seeds(raw)
    design = doc.design
    part = design[doc.target]
    entries = index(part["features"])
    layer = work_layer(design)
    q = (doc.result.quantities if parameters is None else
         evaluate(doc.nodes, doc.units, parameters).quantities)
    if raw["method"] == "Geometry" and independent:
        if raw.get("point_refs"):
            raise ValueError("Keep datum references associative or select only physical geometry")
        jobs = [dict(raw, **collection([item])) for item in objects(raw, keys)]
        for job in jobs:
            if entries.get(job["target"], {}).get("op") != "helix" or job["geometry"][0][1] != "whole":
                job.pop("maintain_helix", None)
    elif separate:
        if raw["method"] != "Bodies" or len(keys) < 2:
            raise ValueError("Choose two or more body features to create separate results")
        jobs = [dict(raw, target=key, targets=[]) for key in keys]
    else:
        jobs = [raw]
    if options["group_result"] and len(jobs) < 2:
        raise ValueError("Select more than one separate result to create a group")
    if len(keys) > 1 and len(jobs) == 1 and (options["inherit_color"] or options["inherit_material"]):
        raise ValueError("Use separate results to inherit individual body properties")
    title = valid_name(name).strip()
    results = []
    for n, job in enumerate(jobs, 1):
        attrs = {"layer": layer} if layer != 1 else {}
        source = entries.get(job["target"], {})
        if options["inherit_color"] and "color" in source:
            attrs["color"] = list(source["color"])
        if options["inherit_material"]:
            for key in ("density", "material"):
                if key in source:
                    attrs[key] = source[key]
        label = valid_name(f"{title} {n}") if len(jobs) > 1 else title
        if independent:
            prepare("mirror", job, entries, doc.active)
            shape = build("mirror", job, q, doc.active.frames, doc.active.shapes)
            result = feature("imported", label, dict(brep=packed_shape(shape)), **attrs)
        else:
            result = feature("mirror", label, bind(job, {}), **attrs)
        results.append(result)
    part["features"].extend(results)
    if options["group_result"]:
        part["groups"].append(dict(id=token("G"), name=title, members=[r["id"] for r in results]))
    return doc.plan_design(design, results[0]["id"], parameters=parameters)
