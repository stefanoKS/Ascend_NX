"""Work-part collectors and plane construction rows shared by mirror modes."""

import json

from core.feature_groups import expand
from modeling.detail.part_mirror_geometry import CSYS, DATUMS, PLANES, collection, pick
from ui.editor import button, row
from ui.selection.selections import ObjectList


def arm(p, key, message, filter_key="all"):
    p.active = key
    p.window.set_filter(filter_key)
    p.window.display()
    p.window.prompt.setText(message)


def _id(item):
    return json.dumps(item, separators=(",", ":"))


def _items(p, uid):
    if uid in p.mirror_datums:
        return [[uid, p.mirror_datums[uid][0], ""]]
    if uid in p.mirror_groups:
        members = expand(p.mirror_groups, [uid])
        group = [x for x in members if x not in p.d.active.consumed]
        if not group:
            raise ValueError("Select a group with current geometry")
        return [item for x in group for item in _items(p, x)]
    key = uid.partition(":")[0]
    if key not in p.mirror_shapes:
        raise ValueError("Select earlier geometry or a datum in the work part")
    return [pick(p.d.active.shapes, uid)]


def _caption(p, item):
    key, kind, token = item
    if kind in DATUMS:
        return p.mirror_datums.get(key, ("", "Missing datum"))[1] + " · " + kind
    title = p.mirror_shapes.get(key, "Missing source")
    if kind == "whole":
        return title
    from modeling.detail.part_mirror_geometry import _detail
    try:
        shape = p.d.active.shapes[key]
        sub = _detail(shape, kind, token)
        choices = {"edge": shape.Edges, "face": shape.Faces, "vertex": shape.Vertexes}[kind]
        n = next(i for i, obj in enumerate(choices, 1) if obj.isSame(sub))
        return f"{title} · {kind} {n}"
    except (StopIteration, KeyError, ValueError, RuntimeError):
        return f"{title} · reselect {kind}"


def geometry_rows(p, d):
    p.mirror_shapes = {key: p.entries[key]["name"] for key in reversed(p.eligible)
                       if key in p.d.active.shapes and key not in p.d.active.facets}
    datums = p.d.reference_nodes
    p.mirror_datums = {k: (kind, title) for kind in DATUMS
                       for k, title in p.window.frame_options(kind, p.uid)
                       if k.partition(".")[0] in datums or k.startswith("ABS")
                       or k.endswith(".CSYS") or ".Point" in k
                       or ".Datum" in k or ".Axis98" in k}
    chosen = list(d.get("geometry", []))
    if p.uid and not chosen and d["method"] == "Geometry":
        chosen = [[k, "whole", ""] for k in [d["target"], *d.get("targets", [])] if k]
    p.mirror_error = ""
    if not p.uid:
        selection = p.window.selected_ids()
        selected = p.window.view.selected
        if ":" in selected or selected in p.mirror_datums:
            selection = [selected]
        if d["method"] == "Geometry":
            d["plane"] = "ABS.YZ"
        try:
            chosen = [obj for uid in selection for obj in _items(p, uid)]
        except (RuntimeError, ValueError) as exc:
            p.mirror_error = str(exc)
    choices = [[key, "whole", ""] for key in p.mirror_shapes]
    choices.extend([key, kind, ""] for key, (kind, _) in p.mirror_datums.items())
    choices.extend(item for item in chosen if item[1] not in (*DATUMS, "whole"))
    options = {_id(item): _caption(p, item) for item in choices}
    selected = [_id(item) for item in chosen]
    p.field("geometry", selected, widget=ObjectList(list(options.items()), selected), text="Objects")
    p.fields["geometry"].list.setFixedHeight(68)
    p.geometry_buttons = {}
    for key, title in (("all", "Object"), ("face", "Face"), ("edge", "Edge"), ("point", "Point")):
        p.geometry_buttons[key] = button(title, lambda k=key: arm(
            p, "geometry", "Pick geometry to add. Remove items in Objects.", k))
    p.pick_geometry = row(*p.geometry_buttons.values())
    p.form.addRow(p.pick_geometry)
    p.field("csys_method", d.get("csys_method", "YZ"),
            [(s, f"Mirror {s[0]}, {s[1]} · derive {next(k for k in 'XYZ' if k not in s)}")
             for s in CSYS], text="CSYS method")
    p.field("maintain_helix", d.get("maintain_helix", False), text="Maintain helix handedness")


def collect(p, uid):
    widget = p.fields["geometry"]
    try:
        items = _items(p, uid)
        previous = widget.value()
        for item in items:
            value = _id(item)
            if value not in widget.options:
                title = _caption(p, item)
                widget.options[value] = title
                widget.menu.addItem(title, value)
        merged = list(dict.fromkeys([*previous, *map(_id, items)]))
        if previous == merged:
            p.window.prompt.setText("Already selected")
        else:
            widget.set_value(merged)
    except (ValueError, RuntimeError, IndexError, AttributeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def geometry_arguments(p, enabled):
    chosen = [json.loads(item) for item in p.value("geometry")] if enabled else []
    csys = any(kind == "csys" for _, kind, _ in chosen)
    helix = any(kind == "whole" and p.entries.get(key, {}).get("op") == "helix"
                for key, kind, _ in chosen)
    p.show_field("csys_method", csys)
    p.show_field("maintain_helix", helix)
    p.show_field("geometry", enabled)
    p.form.setRowVisible(p.pick_geometry, enabled)
    if not enabled:
        return {}
    args = collection(chosen)
    if csys:
        args["csys_method"] = p.value("csys_method")
    if helix:
        args["maintain_helix"] = p.value("maintain_helix")
    return args


def plane_rows(p, d):
    points = p.window.frame_options("point", p.uid)
    axes = p.window.frame_options("axis", p.uid)
    planes = p.options("plane")
    p.field("position", d.get("position", ""), [("", "Infer from change"), *points],
            text="Reference point")
    p.pick_reference = button("Pick reference point", lambda: arm(
        p, "position", "Select the source reference point", "point"))
    p.form.addRow(p.pick_reference)
    p.field("reuse_plane", bool(d.get("start_plane")), text="Reuse source placement plane")
    p.field("plane_method", d.get("plane_method", "Existing"), PLANES, text="Plane method")
    p.field("plane", d.get("plane", "ABS.YZ"), planes, text="Mirror plane")
    p.pick_plane = button("Pick plane or face", lambda: arm(
        p, "plane", "Select a datum plane or a planar face"))
    p.form.addRow(p.pick_plane)
    p.field("end_plane", d.get("end_plane", ""), [("", "Select plane"), *planes], text="Second plane")
    p.pick_second = button("Pick second plane", lambda: arm(
        p, "end_plane", "Select the second parallel plane or face"))
    p.form.addRow(p.pick_second)
    p.plane_picks = {}
    for key, label in (("origin", "First point"), ("start_ref", "Second point"),
                       ("end_ref", "Third point"), ("direction", "Normal axis")):
        axis = key == "direction"
        options = axes if axis else points
        prompt = "Components" if axis else "Coordinates" if key == "origin" else "Select point"
        p.field(key, d.get(key, ""), [("", prompt), *options], text=label)
        btn = button("Pick " + label.lower(), lambda k=key, t=label, a=axis:
                     arm(p, k, "Select " + t.lower(), "axis" if a else "point"))
        p.form.addRow(btn)
        p.plane_picks[key] = btn
        if key in ("origin", "direction"):
            for component in "xyz":
                name = "n" + component if axis else component
                p.field(name, d.get(name, int(name == "nx")),
                        text=("Normal " if axis else "Origin ") + component.upper())
    p.field("offset", d.get("offset", 0), text="Plane offset")
    p.field("reverse", d.get("reverse", False), text="Reverse offset direction")


def plane_arguments(p):
    mode = p.value("plane_method")
    mid = mode == "Midplane"
    normal = mode == "Point and normal"
    three = mode == "Three points"
    show = {"plane": mid or mode == "Existing", "end_plane": mid, "origin": normal or three,
            "start_ref": three, "end_ref": three, "direction": normal}
    p.form.setRowVisible(p.pick_plane, show["plane"])
    p.form.setRowVisible(p.pick_second, mid)
    for key, btn in p.plane_picks.items():
        p.form.setRowVisible(btn, show[key])
    for component in "xyz":
        show[component] = normal and not p.value("origin")
        show["n" + component] = normal and not p.value("direction")
    args = dict(plane_method=mode, offset=p.value("offset"), reverse=p.value("reverse"))
    for key, visible in show.items():
        p.show_field(key, visible)
        if visible:
            args[key] = p.value(key)
    if three and not args.get("origin"):
        raise ValueError("Select three different reference points")
    return args
