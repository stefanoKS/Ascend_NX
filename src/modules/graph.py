"""Synchronize published histories before ordinary regeneration.

The last member owns the link. Feature identities and downstream references
survive updates. Every mutation here is on the document's disposable proposal.
"""

from core.design import index


def _shape_kind(shape):
    if shape.Solids:
        return "solid"
    if shape.Faces:
        return "sheet"
    if shape.Edges:
        return "curve"
    return "points"


def check_modules(design, model, q):
    """Check actual output types and detect a removed, suppressed or retargeted member."""
    for pid, part in design.items():
        state = model.parts[pid]
        records = None
        for rec in part["features"]:
            if rec.get("rail_rule"):
                from .procedure import check_rail

                check_rail(q, rec["rail_rule"])
            if rec.get("template_limits"):
                from .schema import fields, checked

                options = fields(rec)
                for limit in rec["template_limits"]:
                    checked(q, limit, options[limit["field"]][1])
            pub = rec.get("module_export")
            if pub:
                if pub["planes"]:
                    from .supports import check_planes

                    if records is None:
                        records = index(part["features"])
                    check_planes(state, records, pub)
                for out in pub["outputs"]:
                    shape = state.shapes.get(out["feature"])
                    if shape is None or _shape_kind(shape) != out["kind"]:
                        raise ValueError(pub["name"] + " · Restore the published output type")
            link = rec.get("module_instance")
            if link:
                interfaces = index(part.get("interfaces", []))
                for uid in link["interfaces"]:
                    out = interfaces[uid]
                    shape = state.shapes.get(out["item"])
                    if shape is None or _shape_kind(shape) != out["kind"]:
                        raise ValueError(out["name"] + " · Module output type has changed")


def synchronize_modules(design, q):
    if not any(
        "module_export" in f or "module_instance" in f or "module_anchor" in f
        for p in design.values()
        for f in p["features"]
    ):
        return
    from .schema import compile_inputs, validate_export

    records = {pid: index(p["features"]) for pid, p in design.items()}
    providers = {}
    links = {}
    exports = {}
    for pid, entries in records.items():
        for fid, rec in entries.items():
            if "module_export" in rec:
                exports[pid, fid] = rec["module_export"]
            if "module_instance" not in rec:
                continue
            link = links[pid, fid] = rec["module_instance"]
            if not link["members"] or link["members"][-1] != fid:
                raise ValueError("A module instance has lost its last feature")
            for member in link["members"]:
                if member not in entries or (pid, member) in providers:
                    raise ValueError("A module member is missing or belongs to two instances")
                providers[pid, member] = (pid, fid)
        for fid, rec in entries.items():
            if rec.get("module_anchor") and providers.get((pid, fid)) != (
                pid,
                rec["module_anchor"],
            ):
                raise ValueError(
                    rec["name"] + " · Restore the whole module or detach it before removal"
                )

    checked = set()
    visiting = set()

    def publication(key):
        pub = exports.get(key)
        if not pub:
            raise ValueError("Missing module publisher. Restore it or detach its instances.")
        owner, fid = key
        if key not in checked:
            for member in pub["members"]:
                upstream = providers.get((owner, member))
                if upstream:
                    update(upstream)
            validate_export(records[owner], fid, pub, q)
            checked.add(key)
        return pub

    done = set()

    def update(key):
        if key in done:
            return
        if key in visiting:
            raise ValueError("Circular module dependency")
        visiting.add(key)
        pid, fid = key
        link = links[key]
        try:
            if link.get("local"):
                # Make Unique rekeys all local features, including the publication.
                link["source"] = pid
            source = link["source"]
            pub = publication((source, link["publication"]))
            args = compile_inputs(records[source], pub, link, q)
            if len(link["baseline"]) != len(args):
                raise ValueError("Incomplete module history")
            for member, old, new, src in zip(
                link["members"], link["baseline"], args, pub["members"], strict=True
            ):
                current = records[pid][member]
                if current["op"] != records[source][src]["op"] or current["args"] != old:
                    raise ValueError(
                        "Edit the module inputs or detach the instance before editing its features"
                    )
                current["args"] = new
            link["baseline"] = args
            outputs = index(design[pid].get("interfaces", []))
            mapping = dict(zip(pub["members"], link["members"], strict=True))
            for uid, out in zip(link["interfaces"], pub["outputs"], strict=True):
                record = outputs.get(uid)
                if (
                    not record
                    or record["item"] != mapping[out["feature"]]
                    or record["kind"] != out["kind"]
                ):
                    raise ValueError("Restore the module output interface")
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(records[pid][fid]["name"] + " · " + str(exc)) from exc
        visiting.remove(key)
        done.add(key)

    for key in links:
        update(key)
    for key in exports:
        publication(key)
