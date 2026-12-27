"""Resolve the current selection to displayed occurrences or exact subobject bounds."""

from itertools import product

from PySide6.QtCore import Qt

from core.features import reference_type


def selection(w, pointed=""):
    """Respect multi-picks in the viewport and extended selection in either navigator."""
    selected = w.view.selected
    ids = (selected,) if selected else ()
    if not w.editor:
        picks = w.gestures.picks.current()
        if len(picks)>1:
            ids = picks
        else:
            for tree in (w.tree,w.assembly):
                rows = tuple(filter(None,(item.data(0,Qt.UserRole) for item in tree.selectedItems())))
                if len(rows)>1 and selected in rows:
                    ids = rows
                    break
    if pointed and not any(pointed in (uid,uid.partition(":")[0],uid.partition("@")[0]) for uid in ids):
        return (pointed,)
    return ids


def _members(w,uid):
    """Resolve a consumed feature or explicit group to its remaining visible result IDs."""
    key = uid.partition(":")[0]
    if key in w.assembly_records:
        if key in w.doc.model.world:
            yield key
    elif "@" in key:
        path = key.partition("@")[0]
        yield path if path and w.view.pick_filter=="component" else key
    elif key in w.view.feature_groups:
        for child in w.view.feature_groups[key]:
            yield from _members(w,child)
    elif key in w.doc.active.shapes:
        for result in w.part_nav.links.get(key,{key}):
            yield w.doc.work+"@"+result
    elif key in w.view.result.frames:
        yield key


def change(w, mode, ids):
    from . import section_display
    v = w.view
    keys = {key for uid in ids for key in _members(w,uid)}
    if not keys:
        w.prompt.setText("Select a body, component, curve or datum")
        return
    # The visibility resource can also store the local, unqualified body ID.
    local = w.doc.work+"@"
    aliases = {key:key[len(local):] for key in keys if key.startswith(local)}
    datums = {key for key in keys if key in v.result.frames and reference_type(v.nodes,key)}
    # Don't change a masked datum behind a layer, occurrence or isolation.
    blocked = {key for key in datums if key.partition(".")[0] in v.blocked_datums
               or v.isolation and not v.visible(key)}
    datums.difference_update(blocked)
    keys.difference_update(blocked)
    if not keys:
        return
    sketches = tuple(uid for uid in ids if section_display.local_sketch(w,uid))
    hidden = all(key in v.hidden or aliases.get(key) in v.hidden
                 or key in datums and not v.datum_enabled(key)
                 or aliases.get(key) in sketches and section_display.hidden(w,aliases[key])
                 for key in keys)
    show = mode=="show" or mode=="toggle" and hidden
    # A one-pick Hide is temporary. An explicit sketch eye, Show or
    # Show Sketch restores the retained section in the native project.
    if sketches and mode in ("show","toggle"):
        if not section_display.set_visibility(w,sketches,show):
            return
        if not show:
            # Duplicating the native hide in the transient mask defeats Undo.
            keys.difference_update(local+uid for uid in sketches)
    if show:
        v.hidden.difference_update(keys)
        v.hidden.difference_update(aliases.values())
        if not v.supports_enabled:
            v.shown_datums.update(key for key in datums if v.visible(key))
    else:
        v.hidden.update(keys)
        v.shown_datums.difference_update(datums)
    v.set_hover("")


def _geometry_bounds(w,uid):
    body,_,name = uid.partition(":")
    item = w.scene_ids.get(body)
    if item is None or not name.startswith(("Face","Edge","Vertex")):
        return
    try:
        bounds = item["shape"].getElement(name).BoundBox
    except (IndexError,ValueError,RuntimeError):
        return
    for p in product((bounds.XMin,bounds.XMax),(bounds.YMin,bounds.YMax),(bounds.ZMin,bounds.ZMax)):
        yield item["frame"].point(p)


def fit_positions(w,ids):
    """Use placed display bounds for bodies and exact transformed bounds for topology."""
    v = w.view
    keys = set()
    for uid in ids:
        if ":" in uid:
            yield from _geometry_bounds(w,uid)
            continue
        if uid in v.result.frames and uid not in w.doc.active.shapes:
            frame = v.result.frames[uid]
            kind = reference_type(v.nodes,uid)
            if kind=="plane":
                yield from v.patch(uid,frame)
            elif kind=="axis":
                for z in v.result.extents.get(uid,(0,38)):
                    yield frame.point((0,0,z))
            else:
                yield frame.o
            continue
        keys.update(_members(w,uid))
    if not keys:
        return
    paths = keys.intersection(w.assembly_records)
    prefixes = tuple(path+"/" for path in paths)
    for item in v.scene.items:
        row = w.scene_ids.get(item.uid)
        if row is None:
            continue
        path = row["path"]
        if path in paths or path.startswith(prefixes) or path+"@"+row["feature"] in keys:
            for point in item.mesh.bounds:
                yield tuple(map(float,point))
