"""Suggest construction methods from reference types, without guessing a solution."""

from core.features import reference_type
from core.options import FIELDS, MODES, WCS_MODES


def prefer_model_csys(window, candidates, accepted=(), *, whole=False):
    """Prefer a visible model CSYS over the identical absolute graphic.

    Only collapse a matching ABS identity at the same 3D frame. Keep other
    model owners, projected overlaps and explicit ABS choices distinct.
    """
    view = window.view
    frames = view.result.frames
    ids = list(candidates)
    for uid in candidates:
        owner, dot, suffix = uid.partition(".")
        if owner == "ABS" or not (dot or whole) or reference_type(view.nodes, owner) != "csys":
            continue
        absolute = "ABS" + dot + suffix
        if (absolute in ids and uid in frames and frames[uid] == frames.get(absolute)
                and (uid in accepted or window.selection.accepts(uid))):
            ids.remove(absolute)
    return ids


def front_details(view, pos, shapes):
    """Do not infer a rear rim through the front face of the same body.

    Keep ties and independent owners available to the normal choice list. The
    delayed Select from List action can still expose the underlying geometry.
    """
    faces = view.scene.hits(view, pos, "face", front_only=True)
    edges = view.scene.hits(view, pos, "edge", front_only=True)
    visible = []
    for uid in edges:
        owner, _, name = uid.partition(":")
        nearby = [face.partition(":")[2] for face in faces if face.partition(":")[0] == owner]
        if nearby and owner in shapes:
            shape = shapes[owner]
            if not name.startswith("Edge") or not name[4:].isdigit():
                continue
            if not 1 <= int(name[4:]) <= len(shape.Edges):
                continue
            edge = shape.getElement(name)
            if not any(edge.isSame(e) for face in nearby if face.startswith("Face")
                       and face[4:].isdigit() and 1 <= int(face[4:]) <= len(shape.Faces)
                       for e in shape.getElement(face).Edges):
                continue
        visible.append(uid)
    return visible, faces


def suggestions(kind, nodes, picks):
    if not picks:
        return []
    methods = WCS_MODES if kind == "wcs" else MODES[kind]
    candidates = []
    for method, (title, keys) in methods.items():
        if method == "series":
            continue
        slots = {}
        for key in keys.split():
            dtype = FIELDS[key][0]
            if dtype in MODES or dtype == "vector":
                slots[key] = "axis" if dtype == "vector" else dtype
        bound = {}
        for pick in picks:
            match = next(
                (
                    k
                    for k, t in slots.items()
                    if k not in bound and t == reference_type(nodes, pick)
                ),
                None,
            )
            if not match:
                break
            bound[match] = pick
        else:
            candidates.append((len(slots) - len(bound), method, title, bound))
    return sorted(candidates, key=lambda c: c[0])
