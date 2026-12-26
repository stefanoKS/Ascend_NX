"""Keep generated occurrence links and the member that owns them in one transaction."""

import json
from core.design import feature, index
from core.display import work_layer


def prune(graph, owner, fid, keep=()):
    history = graph[owner]["features"]
    for rec in [r for r in history if r.get("structure_owner") == fid]:
        if rec["id"] in keep:
            continue
        i = history.index(rec)
        history.pop(i)
        if rec["id"] in json.dumps(graph):
            rec.pop("structure_owner", None)
            history.insert(i, rec)


def plan(doc, kind, name, settings, uid, staged):
    attrs = {"color": [0.84, 0.53, 0.19]} if kind == "fillet_weld" and not uid else {}
    refs = {settings.get(key) for key in ("source", "other")}
    pending = [r for k, r in staged.items() if k in refs]
    if not pending and not uid:
        return doc.plan_feature(kind, name, settings, **attrs)
    design = doc.design
    history = design[doc.target]["features"]
    if uid:
        rec = index(history)[uid]
        if rec["op"] != kind:
            raise ValueError("The feature type has changed")
        rec.update(name=name, args=settings)
    else:
        rec = feature(kind, name, settings, **attrs)
        if work_layer(design) != 1:
            rec["layer"] = work_layer(design)
        history.append(rec)
    i = history.index(rec)
    history[i:i] = [dict(helper, structure_owner=rec["id"]) for helper in pending]
    prune(design, doc.target, rec["id"], refs)
    return doc.plan_design(design, rec["id"])
