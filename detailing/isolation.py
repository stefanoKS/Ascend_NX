"""Independent geometry from selected active work-part definitions."""

from core.design import feature, index, packed_shape, valid_name, token
from core.display import work_layer
from core.rigid import pose


def selected(targets):
    if (
        not isinstance(targets, (list, tuple))
        or not targets
        or not all(isinstance(uid, str) and uid for uid in targets)
    ):
        raise ValueError("Select at least one item of work part geometry")
    if len(set(targets)) != len(targets):
        raise ValueError("Select each item only once")
    return targets


def geometry_members(shape):
    """Visit independent placed objects while keeping shells and wires whole."""
    if shape.ShapeType in ("Compound", "CompSolid"):
        for child in shape.childShapes():
            yield from geometry_members(child)
    else:
        yield shape


def plan_isolation(doc, name, targets, keep_original=True, *, separate=False, group_result=False):
    """Capture independent B-reps and an optional organization group in a single change."""
    title = valid_name(name).strip()
    if not all(type(flag) is bool for flag in (keep_original, separate, group_result)):
        raise ValueError("Choose whether to keep, separate and group the copies")
    design = doc.design
    part = design[doc.target]
    records = part["features"]
    entries = index(records)
    layer = work_layer(design)
    work = []
    for uid in selected(targets):
        if uid not in entries or uid not in doc.active.shapes:
            raise ValueError("Choose available geometry in the active work part")
        if uid in doc.active.facets:
            raise ValueError("Use Convert Mesh before isolating geometry")
        if not keep_original and uid not in doc.active.outputs:
            raise ValueError("Only current outputs can be replaced by independent copies")
        shape = doc.active.shapes[uid]
        members = list(geometry_members(shape)) if separate else [shape]
        if not members or len(work) + len(members) > 2000:
            raise ValueError("Choose between one and 2000 independent objects")
        work.extend((uid, item, len(members) == 1) for item in members)
    if separate and len(work) == len(targets):
        raise ValueError("Select a multi-body result or clear Separate objects")
    copies = []
    for i, (uid, shape, single) in enumerate(work, 1):
        source = entries[uid]
        args = {"brep": packed_shape(shape)}
        if not keep_original:
            args["consumed_inputs"] = [uid]
        if single and uid + ".Axis" in doc.active.anchors:
            args["frozen_anchors"] = {"Axis": pose(doc.active.anchors[uid + ".Axis"])}
        label = title if len(work) == 1 else f"{title} {i}"
        copy = feature("imported", valid_name(label), args)
        if layer != 1:
            copy["layer"] = layer
        if "color" in source:
            copy["color"] = list(source["color"])
        if "density" in source:
            copy["density"] = doc.result.quantities.read(source["density"], None)
        copies.append(copy)
    records.extend(copies)
    if group_result:
        part["groups"].append(dict(id=token("G"), name=title, members=[c["id"] for c in copies]))
    return doc.plan_design(design, copies[0]["id"])
