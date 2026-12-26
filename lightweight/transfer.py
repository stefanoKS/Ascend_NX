"""Build an embedded, display-only assembly under the current Work Part."""

from core.design import ROOT, component, feature, part, token
from core.display import work_layer
from core.frames import ABS
from core.rigid import compose, pose
from neutral_io import facets
from .common import MAX_IMPORT
from .reader import read


def plan(doc, scene, *, frame=ABS):
    design = doc.design
    layer = work_layer(design)
    active = design[doc.target]
    cache = {}
    total = 0
    members = {}

    def definition(i):
        nonlocal total
        node = scene.nodes[i]
        mid = node.get("mesh")
        mesh = scene.meshes[mid] if mid is not None else ()
        children = node.get("children", [])
        nested = [
            (definition(child), scene.nodes[child]["name"], scene.frames[child])
            for child in children
        ]
        extras = node.get("extras")
        tag = extras.get("gptNxDefinition") if isinstance(extras, dict) else None
        name = scene.names[mid] if mesh else node["name"]
        # Never collapse two different geometries based only on an optional hint.
        if type(tag) is int and 0 <= tag < 10000:
            local = tuple(
                (key, title, tuple(tuple(v) for v in pose(f))) for key, title, f in nested
            )
            principal = tuple(m.key for m in mesh)
            key = "product", tag, principal, local
            label = extras.get("definitionName")
            if isinstance(label, str) and label.isprintable() and label.strip():
                name = label.strip()[:100]
        elif not children:
            key = "mesh", mid
        else:
            key = "occurrence", i
        if key not in cache:
            pid = cache[key] = token("P")
            design[pid] = owner = part(name)
            for item in mesh:
                total += len(item.data[1])
                if total > MAX_IMPORT:
                    raise ValueError("Choose a scene with at most 50,000 distinct native triangles")
                args = facets.encode(item.data, "GLB", "m")
                owner["features"].append(
                    feature(
                        "facet_mesh",
                        item.name,
                        args,
                        construction=True,
                        color=item.color,
                        layer=layer,
                    )
                )
            for child, title, f in nested:
                owner["components"].append(component(child, title, f, layer=layer))
        members[i] = cache[key]
        return cache[key]

    def colors(i, path):
        owner = design[members[i]]
        node = scene.nodes[i]
        if "mesh" in node:
            for record, item in zip(owner["features"], scene.meshes[node["mesh"]], strict=True):
                if record["color"] != item.color or item.opacity != 1:
                    styles = design[ROOT].setdefault("display", {}).setdefault("appearance", {})
                    styles[path + "@" + record["id"]] = dict(color=item.color, opacity=item.opacity)
        for child, use in zip(node.get("children", []), owner["components"], strict=True):
            colors(child, path + "/" + use["id"])

    first = ""
    for root in scene.roots:
        key = definition(root)
        record = component(
            key, scene.nodes[root]["name"], compose(frame, scene.frames[root]), layer=layer
        )
        active["components"].append(record)
        first = first or record["id"]
        for path in doc.model.uses(doc.target):
            colors(root, "/".join(filter(None, (path, record["id"]))))
    return doc.plan_design(design, first)


def plan_import(doc, path, *, frame=ABS):
    scene = read(path)
    return plan(doc, scene, frame=frame), scene.report
