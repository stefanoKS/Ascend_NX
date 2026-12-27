"""Input-specific hit testing. Leave idle and non-curve selection unchanged."""
from .filtering import type_of_curve


FACE_RULES = {"Face edges", "Perimeter", "Outer edges of faces", "section_face"}
INDIVIDUAL = {"Single", "Tangent", "Connected", "Loop", "Chain", "Sheet edges", "Body edges"}
PATHS = {"path_input", "composite", "section"}


def kinds_for(target, key, rule):
    """The selection filter describes the seed, not every possible result."""
    if not target or key != target.field or not rule:
        return ()
    if target.family == "surface" and key == "chain":
        if rule in ("edge", "Loop"):
            return ("edge",)
        return ("curve",) if rule == "curve" else ("face",)
    if target.family in PATHS:
        if rule in FACE_RULES:
            return ("face",)
        if rule in ("Feature", "Group"):
            return ("curve", "feature")
        if rule in ("region_pick", "region_toggle"):
            return ("curve", "feature", "face")
        if rule in ("Sheet edges", "Body edges"):
            return ("edge",)
        if rule in INDIVIDUAL:
            return ("edge", "curve")
    if target.family in ("edge", "extract", "explicit") and key == "edges":
        if rule in FACE_RULES:
            return ("face",)
        if rule in ("Chain", "Loop"):
            return ("face", "edge")
        return ("edge",)
    return ()


def active_rule(w):
    p = w.editor
    target = getattr(p, "collector", None)
    if (not target or target.family not in PATHS or target.show_result
            or target is not w.intent.target or p.applied):
        return ""
    if target.family == "section" and p.active != "section_keys" and not target.inferring:
        return ""
    if target.family == "path_input" and not target.field:
        return ""
    return w.intent.rule.currentData() or ""


def candidates(w, ids, pos, mode, rule):
    """Infer a whole sketch, an individual body edge, or a planar support.

    Only collapse alternate representations of one owner. Separate objects
    under the cursor still go through the normal QuickPick path.
    """
    if not rule or mode not in ("all", "curve"):
        return ids
    p = w.editor
    shapes = p.d.active.shapes
    if rule in ("Feature", "Group"):
        return [key for key in ids if key in shapes and not shapes[key].Faces]
    if rule == "Infer" and mode == "curve" and p.kind == "extrude" and not p.uid and not p.nested:
        return p.edge_hover.sketch_hits(ids, pos)
    if rule == "Infer" and mode == "all":
        owners = {uid for uid in ids if uid in shapes}
        if p.kind == "extrude":
            from .inference import front_details

            edge_hits, face_hits = front_details(w.view, pos, shapes)
        else:
            edge_hits = w.view.scene.hits(w.view, pos, "edge")
            face_hits = w.view.scene.hits(w.view, pos, "face")
        edges = [key for key in edge_hits
                 if (owner := key.partition(":")[0]) in shapes and shapes[owner].Faces]
        seen = {key.partition(":")[0] for key in edges}
        faces = []
        for key in face_hits:
            owner = key.partition(":")[0]
            if owner not in owners or owner in seen:
                continue
            try:
                w.face_support(key)
            except (ValueError, IndexError, RuntimeError, KeyError):
                continue
            faces.append(key)
        curves = [key for key in ids if key in owners and not shapes[key].Faces]
        if curves and p.kind == "extrude" and not p.uid and not p.nested:
            curves = p.edge_hover.sketch_hits(curves, pos)
        return curves + edges + faces
    if rule in INDIVIDUAL:
        if p.kind == "extrude" and p.nested:
            from ui.commands.extents.extent_sections import source_shapes
            shapes = source_shapes(p)
        return [uid for uid in w.view.scene.hits(w.view, pos, "edge")
                if (key := uid.partition(":")[0]) in shapes
                and (mode != "curve" or not shapes[key].Faces)]
    if rule in FACE_RULES and mode == "all":
        return w.view.scene.hits(w.view, pos, "face")
    return ids


def curve_seed(w, uid):
    """A curve subtype on a multi-curve sketch must match the hit edge itself."""
    owner, _, sub = uid.partition(":")
    if not sub.startswith("Edge"):
        return None
    if getattr(w.editor, "kind", None) == "studio_spline" and "curve" in w.filters.rules:
        if "edge" in w.filters.rules and w.filters.allows(uid):
            return True
    elif w.view.pick_filter != "curve":
        return None
    else:
        rule = active_rule(w)
        if rule not in INDIVIDUAL and not (rule == "Infer" and w.editor.kind == "extrude"):
            return None
    row = w.scene_ids.get(owner)
    if not row or row["shape"].Faces or not w.filters.allows(owner):
        return False
    try:
        curve = type_of_curve(row["shape"].getElement(sub))
    except (KeyError, IndexError, ValueError, RuntimeError):
        return False
    limit = w.filters.rules.get("curve")
    return not limit or curve in limit
