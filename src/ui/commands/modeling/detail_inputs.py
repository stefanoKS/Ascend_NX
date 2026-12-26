"""Placement, dimensions and profile options for pockets, slots, bosses and grooves."""

from PySide6.QtCore import QPointF

from core.cad_values import center, center_of_mass
from core.frames import ABS, mul, sub
from core.topology import axis_reference
from core.units import UNITS
from detailing.fields import CUT_CHOICES, CUT_OPTIONS, DEFAULTS

from ui.editor import button, label, row
from .primitive_tasks import plane_point

OPERATIONS = tuple(CUT_OPTIONS)
_SIZE = {
    "pocket": "pocket_type profile length width diameter depth taper corner_radius floor_radius",
    "slot_cut": "slot_type slot_limit anchor end_plane length width depth floor_radius head_width thickness angle",
    "boss": "diameter height taper radius root_radius bore bore_depth",
    "groove": "wall groove_type width depth_mode depth diameter floor_radius end_plane reverse anchor start",
}
_LABELS = {
    "pocket_type": "Shape",
    "slot_type": "Section",
    "slot_limit": "Extent",
    "groove_type": "Section",
    "position": "Locate at",
    "center_on_body": "Use body centroid as origin",
    "anchor": "Locate by",
    "x": "X offset",
    "y": "Y offset",
    "x_plane": "X from",
    "y_plane": "Y from",
    "direction": "Along",
    "radius": "Top radius",
    "thickness": "Head depth",
    "angle": "Side angle",
    "bore": "Bore Ø",
    "reverse": "Reverse axis",
    "depth_mode": "Specify",
    "start": "Offset",
    "end_plane": "Stop at",
}


def _wall(p, uid):
    import Part
    from detailing.slot_shapes import wall_seed

    fid, _, sub = uid.partition(":")
    active = p.d.active
    if fid not in active.shapes or not sub.startswith("Face"):
        raise ValueError("Pick a cylindrical face in the work part")
    face = active.shapes[fid].getElement(sub)
    if not isinstance(face.Surface, Part.Cylinder):
        raise ValueError("Pick the cylindrical shaft or bore wall")
    inside = face.normalAt(0, 0).dot(face.valueAt(0, 0) - center(face.Surface)) < 0
    axis = axis_reference(active, fid, face)
    return dict(
        target=fid,
        axis=axis,
        wall="Internal" if inside else "External",
        wall_seed=wall_seed(active.shapes[fid], active.frames[axis], inside, sub),
    )


def split(p):
    """Reorder the legacy fields with the corresponding new options."""
    p.cut_pick = ""
    data = CUT_OPTIONS[p.kind] | p.args
    if p.kind == "pocket" and data["profile"] and "pocket_type" not in p.original.get("args", {}):
        data["pocket_type"] = "Profile"
    if not p.uid:
        selected = p.window.view.selected
        if p.kind == "groove":
            axis = data["target"] + ".Axis"
            if axis in dict(p.options("axis")) and selected not in dict(p.options("axis")):
                data["axis"] = axis
            if ":Face" in selected:
                data.update(_wall(p, selected))
            data["floor_radius"] = 0.5
        else:
            data["plane"] = p.window.preselected_plane() or data["plane"]
            if p.kind == "pocket" and selected and selected in dict(p.options("profile")):
                data.update(pocket_type="Profile", profile=selected)
            if selected and selected in dict(p.options("position")):
                data["position"] = selected
            data["center_on_body"] = not data["position"] and not data.get("profile")
            if p.kind == "slot_cut":
                data["floor_radius"] = 1
    p.args = {k: data.pop(k) for k in ("target", "plane", "axis") if k in data}
    p.cut_seed = data.pop("wall_seed", "")
    p.cut_source = (p.args["target"], p.args.get("axis"), data.get("wall"))
    p.cut_extra = data


def _arm(p, role):
    if p.cut_pick == role:
        _accept(p, {})
        return
    p.arm_face()
    p.cut_pick = role
    p.apply.setEnabled(False)
    p.ok.setEnabled(False)
    owner = p.value("target")
    window = p.window
    if owner in p.d.active.shapes and owner not in window.scene_ids:
        # A feature under edit often consumed its original support. Restore
        # only that input in this occurrence while preserving assembly context.
        from core.history import referenced

        replaced = {owner}
        for fid, item in p.entries.items():
            if replaced.intersection(referenced(item["args"])):
                replaced.add(fid)
        entries = {
            k: item
            for k, item in window.scene_ids.items()
            if item["path"] != p.d.work or item["feature"] not in replaced
        }
        entries[owner] = dict(
            id=owner,
            feature=owner,
            path=p.d.work,
            frame=ABS,
            shape=p.d.active.shapes[owner],
            color=(0.71, 0.78, 0.83),
            context=False,
            preview=False,
        )
        window.scene_ids = entries
        window.view.scene.set_items(list(entries.values()))
        window.view.update()
    if p.dimensions:
        p.dimensions.locate({})
    p.window.prompt.setText(
        {
            "center": "Pick a location on a planar entry face",
            "end_plane": "Pick a planar stop face or select a datum plane",
            "wall": "Pick the cylindrical shaft or bore wall",
            "x_plane": "Pick a side face normal to the entry plane's X direction",
            "y_plane": "Pick a side face normal to the entry plane's Y direction",
        }[role]
    )


def mount(p):
    groove = p.kind == "groove"
    if groove:
        p.wall_button = button("Pick shaft or bore wall", lambda: _arm(p, "wall"))
        p.form.addRow(p.wall_button)
        p.field("wall_lock", bool(p.cut_seed), text="Stay on picked wall")
    else:
        p.center_button = button("Pick location on a face", lambda: _arm(p, "center"))
        p.form.addRow(p.center_button)
    order = _SIZE[p.kind].split()
    if not groove:
        order += ["position", "center_on_body", "x_plane", "x", "y_plane", "y"]
        if p.kind != "boss":
            order += ["direction", "rotation"]
    for k in order:
        options = CUT_CHOICES.get(k)
        title = _LABELS.get(k)
        if k in ("x_plane", "y_plane"):
            options = [("", "Location origin")] + p.window.frame_options("plane", p.uid)
        elif k in ("end_plane", "position", "direction", "profile"):
            options = p.options(k)
            if k == "profile":
                options[0] = ("", "Select closed curve")
            elif k == "end_plane" and groove:
                title = "Station plane"
                options[0] = ("", "Axis origin")
        if k == "diameter" and groove:
            title = "Root Ø"
        p.field(k, p.cut_extra[k], options, text=title)
        if k == "y":
            p.x_button = button("Pick X plane", lambda: _arm(p, "x_plane"))
            p.y_button = button("Pick Y plane", lambda: _arm(p, "y_plane"))
            p.form.addRow(row(p.x_button, p.y_button))
        if k == "end_plane":
            p.stop_button = button(
                "Pick station face" if groove else "Pick stop face", lambda: _arm(p, "end_plane")
            )
            p.form.addRow(p.stop_button)
    if p.kind == "slot_cut":
        p.form.addRow(
            label(
                "Through spans the part along the slot. Depth runs into the face. Ball end gives a semicircular floor. Round ends gives a capsule outline."
            )
        )
    if groove:
        p.form.addRow(
            label(
                "Offset locates the chosen edge or center along the axis. Keep both edges inside one uninterrupted cylindrical wall."
            )
        )


def arguments(p, args):
    if p.cut_pick:
        p.cut_pick = ""
        p.window.set_filter(p.original_filter)
    data = args | {k: p.value(k) for k in p.cut_extra}

    def show(key, visible):
        p.show_field(key, visible)
        if not visible:
            data.pop(key, None)

    if p.kind == "pocket":
        kind = data["pocket_type"]
        show("profile", kind == "Profile")
        show("diameter", kind == "Circular")
        for k in ("length", "width", "corner_radius"):
            show(k, kind == "Rectangular")
        for k in ("direction", "rotation"):
            show(k, kind != "Circular")
    if p.kind == "boss":
        show("bore_depth", str(data["bore"]).strip() not in ("0", "0.0", ""))
    if p.kind == "slot_cut":
        kind = data["slot_type"]
        show("angle", kind == "Dovetail")
        show("floor_radius", kind == "U")
        for k in ("head_width", "thickness"):
            show(k, kind == "T")
        for k in ("length", "anchor"):
            show(k, data["slot_limit"] == "Length")
        stop = data["slot_limit"] == "To plane"
        show("end_plane", stop)
        p.form.setRowVisible(p.stop_button, stop)
        p.form.labelForField(p.fields["width"]).setText(
            "Mouth width"
            if kind in ("T", "Dovetail")
            else "Ball Ø"
            if kind == "Ball end"
            else "Width"
        )
    if p.kind == "groove":
        match = bool(p.cut_seed and p.cut_source == (data["target"], data["axis"], data["wall"]))
        p.show_field("wall_lock", match)
        if match and p.value("wall_lock"):
            data["wall_seed"] = p.cut_seed
        show("floor_radius", data["groove_type"] == "U")
        show("diameter", data["depth_mode"] == "Root diameter")
        show("depth", data["depth_mode"] == "Depth")
    else:
        use_origin = not (data["x_plane"] and data["y_plane"])
        show("position", use_origin)
        show(
            "center_on_body",
            use_origin and not data.get("position") and data.get("pocket_type") != "Profile",
        )
    return data


def _accept(p, data):
    seed = data.pop("wall_seed", "")
    # Reject a late or ambiguous reference before touching any other fields.
    for k, v in data.items():
        field = p.fields[k]
        if hasattr(field, "findData") and field.findData(v) < 0:
            raise ValueError("Choose an eligible earlier " + k.replace("_", " "))
    p.building = True
    try:
        for k, v in data.items():
            p.set_value(k, v)
        if seed:
            p.cut_seed = seed
            p.cut_source = (data["target"], data["axis"], data["wall"])
            p.set_value("wall_lock", True)
    finally:
        p.building = False
    p.cut_pick = ""
    p.active = ""
    p.window.set_filter(p.original_filter)
    p.window.prompt.setText("Adjust the dimensions or pick another reference")
    p.input_changed()


def place(p, pos):
    if p.cut_pick != "center":
        return False
    view = p.window.view
    try:
        hits = view.scene.hits(view, QPointF(pos), "Face")
        if not hits:
            raise ValueError("Pick inside a visible planar face")
        ref = p.window.face_support(hits[0])
        plane = p.d.active.frames[ref]
        x, y, _ = plane_point(view, pos, plane)
        if p.kind == "pocket" and p.value("pocket_type") == "Profile":
            profile = _profile(p.d.active, p.value("profile"), plane)
            u, w, _ = plane.local_point(tuple(center_of_mass(profile)))
            x, y = x - u, y - w
        factor = UNITS[p.d.units][0]
        _accept(
            p,
            dict(
                target=hits[0].partition(":")[0],
                plane=ref,
                position="",
                x_plane="",
                y_plane="",
                center_on_body=False,
                x=f"{x / factor:.12g}",
                y=f"{y / factor:.12g}",
            ),
        )
    except (ValueError, RuntimeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def take(p, uid):
    face = ":Face" in uid
    try:
        if p.cut_pick in ("x_plane", "y_plane"):
            from detailing.cut_options import plane_coordinate

            key = p.cut_pick
            ref = p.window.face_support(uid) if face else uid
            if p.fields[key].findData(ref) < 0:
                raise ValueError("Pick a planar face or a datum plane in this part")
            frames = p.d.active.frames
            plane_coordinate(frames[p.value("plane")], frames[ref], key)
            _accept(p, {key: ref})
        elif p.cut_pick == "end_plane" or (
            face and p.active == "end_plane" and p.form.isRowVisible(p.fields["end_plane"])
        ):
            _accept(p, dict(end_plane=p.window.face_support(uid) if face else uid))
        elif p.cut_pick == "wall" or (p.kind == "groove" and face):
            _accept(p, _wall(p, uid))
        elif face and p.cut_pick != "center":
            _accept(p, dict(plane=p.window.face_support(uid), target=uid.partition(":")[0]))
        elif p.kind == "pocket" and uid and p.fields["profile"].findData(uid) >= 0:
            _accept(p, dict(pocket_type="Profile", profile=uid))
        else:
            return False
    except (ValueError, RuntimeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def _profile(model, key, plane):
    from FreeCAD import Vector
    from detailing.profiles import footprint

    if key not in model.shapes:
        raise ValueError("Choose the closed profile first")
    return footprint(model.shapes[key].copy(), Vector(*plane.z))


def dimensions(p, args, dims, view, model, uid, q):
    from detailing.cut_options import values, placement
    from detailing.slot_shapes import slot_range, groove_layout

    dims.clear()
    v = values(p.kind, DEFAULTS[p.kind] | args, q)
    n = v.number
    body = model.shapes[args["target"]]

    def ref(key):
        return model.frames.get(args.get(key))

    def put(key, start, end, x, y):
        if key in args:
            dims[key] = (frame.point(start), frame.point(end), x, y)

    if p.kind == "groove":
        frame, z, width, radius, depth = groove_layout(body, ref("axis"), v, ref("end_plane"))
        root = radius + depth
        station = z + width / 2
        put("start", (radius, 0, 0), (radius, 0, n("start")), -112, 67)
        put("width", (radius, 0, z), (radius, 0, z + width), 105, -62)
        put("depth", (radius, 0, station), (root, 0, station), 105, 55)
        put("diameter", (-root, 0, station), (root, 0, station), 0, -75)
        if "floor_radius" in args:
            put("floor_radius", (root, 0, z), (root, 0, z + n("floor_radius")), -106, -70)
        return
    plane = ref("plane")
    profile = _profile(model, args["profile"], plane) if args.get("profile") else None
    frame = placement(
        body, plane, v, ref("position"), ref("direction"), profile, ref("x_plane"), ref("y_plane")
    )
    if ref("x_plane"):
        dims["x"] = (sub(frame.o, mul(plane.x, n("x"))), frame.o, 0, 126)
    if ref("y_plane"):
        dims["y"] = (sub(frame.o, mul(plane.y, n("y"))), frame.o, -118, -120)
    if p.kind == "boss":
        r, h = n("diameter") / 2, n("height")
        put("diameter", (-r, 0, 0), (r, 0, 0), -85, 58)
        put("height", (r, 0, 0), (r, 0, h), 107, -8)
        b = n("bore") / 2
        put("bore", (-b, 0, h), (b, 0, h), 0, -73)
        if b:
            put("bore_depth", (b, 0, h), (b, 0, h - n("bore_depth")), 108, -67)
        put("taper", (-r, 0, 0), (-r, 0, 0), -116, -8)
        if n("root_radius"):
            put("root_radius", (r, 0, 0), (r + n("root_radius"), 0, 0), 108, 63)
        if n("radius"):
            put("radius", (-r, 0, h), (-r + n("radius"), 0, h), -109, -69)
        return
    depth = n("depth")
    lo = hi = b = 0
    if p.kind == "slot_cut":
        lo, hi = slot_range(body, frame, v, ref("end_plane"))
        if args["slot_limit"] == "Through":
            lo = hi = 0
    elif "length" in args:
        hi = n("length") / 2
        lo = -hi
    if "width" in args:
        b = n("width") / 2
        put("width", (lo, -b, 0), (lo, b, 0), -111, 0)
        put("length", (lo, b, 0), (hi, b, 0), 0, -65)
    if "diameter" in args:
        r = n("diameter") / 2
        put("diameter", (-r, 0, 0), (r, 0, 0), 0, -65)
    put("depth", (hi, 0, 0), (hi, 0, -depth), 107, 25)
    put("angle", (lo, b, 0), (lo, b, 0), -108, -62)
    put("taper", (lo, b, 0), (lo, b, 0), -108, -62)
    if "floor_radius" in args:
        put("floor_radius", (lo, -b, -depth), (lo, -b, -depth + n("floor_radius")), -106, 70)
    if "corner_radius" in args:
        put("corner_radius", (hi, b, 0), (hi - n("corner_radius"), b, 0), 110, -64)
    if "head_width" in args:
        r = n("head_width") / 2
        put("head_width", (lo, -r, -depth), (lo, r, -depth), -60, 74)
        put("thickness", (hi, -r, -depth), (hi, -r, n("thickness") - depth), 107, 87)


def status(p, c):
    shapes = c.model.parts[p.d.target].shapes
    delta = shapes[c.uid].Volume - shapes[p.value("target")].Volume
    u = p.d.units
    change = "added" if delta > 0 else "removed"
    return f"1 solid   ·   {abs(delta) / UNITS[u][0] ** 3:,.6g} {u}³ {change}"
