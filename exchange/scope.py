"""Resolve STEP scope from the active product and optional viewport visibility."""

from .compound_scope import filtered


def visible_items(window):
    """Body IDs by occurrence. Ignore clipped triangles, exploded offsets and symbols."""
    return {
        (row["path"], row["feature"])
        for row in window.scene_ids.values()
        if (row.get("pickable", True) or row.get("representation")) and not row.get("preview")
    }


def products(
    doc,
    scope="displayed",
    visible_only=False,
    selection=None,
    *,
    display_root="",
    visible=None,
    include_curves=False,
):
    if scope not in ("displayed", "work", "selection"):
        raise ValueError("Select the displayed assembly, work part or a body")
    if scope == "selection" and not selection:
        raise ValueError("Choose at least one body or component")
    model = doc.model
    path = display_root if scope == "displayed" else doc.work
    if path not in model.owners:
        raise ValueError("Selected display root is unavailable")
    owner = model.owners[path]
    design = doc.design
    selected = selection if scope == "selection" else None
    if visible_only and visible is None and model.unloaded:
        visible = {
            (row["path"], row["feature"])
            for row in model.scene()
            if row.get("pickable", True) or row.get("representation")
        }
    if not visible_only or visible is None:
        notes = []
        if any(path == key or key.startswith(path + "/") or not path for key in model.unloaded):
            notes.append(
                "Exact geometry of unloaded components is resolved for the requested scope."
            )
        return (
            owner,
            filtered(
                model.products(
                    design, owner, visible_only, selected, include_curves=include_curves
                ),
                include_curves,
                notes,
            ),
            notes,
        )
    # A given part may occur with two distinct reference sets. Preserve all
    # occurrences, share identical subsets and explicitly count split products.
    result = {}
    identifiers = {}
    variants = {}

    def visit(node):
        pid = model.owners[node]
        definition = model.at(node)
        variant = getattr(definition, "installed_key", pid)
        limited = selected if node == path else None
        bodies = []
        ids = []
        children = []
        keys = []
        for fid, r in definition.outputs.items():
            if (node, fid) not in visible or limited is not None and fid not in limited:
                continue
            shape = definition.shapes[fid]
            if r.get("construction") or (not shape.Faces and not (include_curves and shape.Edges)):
                continue
            ids.append(fid)
            from ._precision import attach_body
            bodies.append(
                attach_body(r, dict(name=r["name"], shape=shape,
                                    color=list(r.get("color", (0.61, 0.73, 0.81)))))
            )
        for c in design[pid]["components"]:
            cid = c["id"]
            if cid not in definition.poses or limited is not None and cid not in limited:
                continue
            child = visit("/".join(filter(None, (node, cid))))
            if child:
                children.append(dict(name=c["name"], definition=child, frame=definition.poses[cid]))
                keys.append((cid, child))
        if not (bodies or children):
            return None
        key = variant, tuple(ids), tuple(keys)
        if key in identifiers:
            return identifiers[key]
        count = variants.get(variant, 0) + 1
        variants[variant] = count
        uid = variant if count == 1 else variant + "_visible_" + str(count)
        identifiers[key] = uid
        name = design[pid]["name"]
        if variant != pid:
            suffix = f" ({definition.installed_length:.8g} mm)"
            name = name[: 100 - len(suffix)] + suffix
        result[uid] = dict(name=name, bodies=bodies, children=children)
        return uid

    root = visit(path)
    if not root:
        raise ValueError(
            "No visible geometry in the selected product scope"
            if include_curves
            else "No visible solids or sheets in the selected product scope"
        )
    warnings = ["Visible-only export used solved placements and entire unclipped bodies."]
    if model.unloaded:
        warnings.append("Unloaded components were excluded by visible-only export.")
    if getattr(model, "proxy", None):
        warnings.append("Visible simplified bodies use the full source geometry.")
    for pid, n in variants.items():
        if n > 1:
            warnings.append(
                f"{result[pid]['name']} has {n} visibility variants. Identical subsets share a STEP product."
            )
    return root, filtered(result, include_curves, warnings), warnings
