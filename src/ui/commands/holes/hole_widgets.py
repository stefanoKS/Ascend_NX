"""Location collectors and option dependencies for the shared part command task."""

from PySide6.QtCore import QPointF, QSignalBlocker
from core.units import UNITS
from machining.hole_options import CHOICES, EXTRA, THREADED
from ui.editor import label, button, combo
from ui.selection.selections import ObjectList
from . import hole_controls
from ui.commands.modeling.primitive_tasks import plane_point


def _sizing(p):
    """Provide one size selector while retaining the existing saved sizing keys."""
    drill, screw = p.fields["drill_size"], p.fields["fastener"]
    method = combo([(name, name) for name in ("Custom", "Drill size", "Screw clearance")])
    last = {"drill_size": "6 mm", "fastener": "M6"}

    def sync():
        for key in last:
            if p.value(key) != "Custom":
                last[key] = p.value(key)
        selection = ("Screw clearance" if p.value("fastener") != "Custom" else
                     "Drill size" if p.value("drill_size") != "Custom" else "Custom")
        with QSignalBlocker(method):
            method.setCurrentIndex(method.findData(selection))

    def select():
        with QSignalBlocker(screw), QSignalBlocker(drill):
            for key, name in (("drill_size", "Drill size"), ("fastener", "Screw clearance")):
                p.set_value(key, last[key] if method.currentData() == name else "Custom")

    sync()
    method.currentIndexChanged.connect(select)
    p.field("hole_size", method.currentData(), widget=method, text="Hole size")
    drill.currentIndexChanged.connect(sync)
    screw.currentIndexChanged.connect(sync)


def controls(p):
    old = p.hole_options
    p.adding_centers = False
    opts = p.window.frame_options("point", p.uid)
    sources = [
        (key, p.entries[key]["name"])
        for key in p.eligible
        if p.entries[key]["op"] in ("sketch", "point_set", "curve_point")
        and key in p.d.active.shapes
    ]
    if not p.uid:
        points = [uid for uid in p.window.selected_ids() if uid in dict(opts)]
        selected = p.window.selected_id()
        if len(points) > 1:
            old["point_refs"] = points
        elif selected in dict(sources) and any(
            key.startswith(selected + ".Point") for key, _ in opts
        ):
            old["source"] = selected
    method = (
        "Feature"
        if old["source"]
        else ("Locations" if old["centers"] or old["point_refs"] else "Single")
    )
    if old["hole_face"]:
        method = "Face point"
    p.field("placement", method, ("Single", "Locations", "Feature", "Face point"), text="Positions")
    p.hole_face = old["hole_face"]
    p.hole_face_owner = p.args["target"]
    p.field("u", old["u"], text="Face U (%)")
    p.field("v", old["v"], text="Face V (%)")
    p.multi_button = button("Pick multiple centres", lambda: _arm(p))
    p.form.addRow(p.multi_button)
    p.field("centers", old["centers"], text="X, Y pairs").setPlaceholderText("10, 15\n30, 15")
    p.field(
        "point_refs", old["point_refs"], widget=ObjectList(opts, old["point_refs"]), text="Points"
    )
    p.refs_button = button("Pick datum points", lambda: _arm_refs(p))
    p.form.addRow(p.refs_button)
    p.field("source", old["source"], [("", "Choose sketch or set"), *sources], text="Point feature")
    p.field("fastener", old["fastener"], CHOICES["fastener"], text="Metric size")
    p.field("fit", old["fit"], CHOICES["fit"], text="Clearance")
    advanced = any(
        old[k] != EXTRA[k] for k in ("start_mode", "start_offset", "termination", "bottom")
    )
    if p.kind == "threaded_hole":
        advanced = advanced or old["style"] != "Simple" or old["thread_span"] != "Length"
        for key in THREADED:
            p.field(key, old[key], CHOICES["style"][:-1] if key == "style" else CHOICES.get(key),
                    text=hole_controls.TITLES.get(key))
    else:
        p.field("drill_size", old["drill_size"], CHOICES["drill_size"], text="Drill size")
        _sizing(p)
    p.field("advanced_hole", advanced, text="Advanced start, end and drill point")
    p.field("start_mode", old["start_mode"], CHOICES["start_mode"], text="Start from")
    p.field("start_offset", old["start_offset"], text="Start above")
    p.field("termination", old["termination"], CHOICES["termination"], text="End")
    p.field(
        "end_plane",
        old["end_plane"],
        [("", "Choose end plane"), *p.window.frame_options("plane", p.uid)],
    )
    p.field("end_offset", old["end_offset"])
    p.field("bottom", old["bottom"], CHOICES["bottom"])
    p.field("tip_angle", old["tip_angle"], text="Tip angle")
    p.field("depth_to", old["depth_to"], CHOICES["depth_to"], text="Depth to")
    hole_controls.extend(p)
    p.hole_note = label("")
    p.form.addRow(p.hole_note)


def _arm(p):
    p.hole_pick = ""
    hole_controls._highlight(p)
    p.adding_centers = not p.adding_centers
    p.picking_center = False
    p.multi_button.setText("Finish picking" if p.adding_centers else "Pick multiple centres")
    if p.adding_centers:
        p.arm_face()
        hole_controls._expose(p)
        p.window.prompt.setText("Pick hole centres on the same entry plane, then finish picking.")
    else:
        p.input_changed()


def _arm_refs(p):
    p.hole_pick = ""
    hole_controls._highlight(p)
    if p.adding_centers:
        _arm(p)
    p.window.set_filter("point")
    p.active = "point_refs"
    p.window.prompt.setText("Select datum or sketch points in order")


def take_reference(p, uid):
    if hole_controls.take(p, uid):
        return True
    if p.active == "end_plane" and ":Face" in uid:
        try:
            ref = p.window.face_support(uid)
            if not p.set_value("end_plane", ref):
                raise ValueError("Choose an earlier support face")
        except ValueError as exc:
            p.window.prompt.setText(str(exc))
        return True
    if p.value("placement") == "Locations":
        if uid in p.fields["point_refs"].options:
            p.fields["point_refs"].add(uid)
            return True
    if p.value("placement") == "Feature" and p.set_value("source", uid):
        return True
    return False


def pick_center(p, pos):
    import Part
    from FreeCAD import Vector

    view = p.window.view
    pairs = list(p.value("centers"))
    single = p.value("placement") == "Single"
    try:
        target = p.value("target")
        ref = p.value("plane")
        if p.value("placement") == "Face point":
            return _face_point(p, pos)
        hits = view.scene.hits(view, QPointF(pos), "Face")
        if not hits:
            raise ValueError("Pick inside a target face")
        first = single or not pairs and not p.value("point_refs")
        if first:
            target = hits[0].partition(":")[0]
            try:
                ref = p.window.face_support(hits[0])
            except ValueError:
                if single:
                    return _face_point(p, pos)
                raise
        support = p.d.active.frames[ref]
        point = plane_point(view, pos, support)
        if not first:
            body, _, sub = hits[0].partition(":")
            allowed = {target}
            if p.change:
                allowed.add(p.change.uid)
            if body not in allowed or not sub.startswith("Face"):
                raise ValueError("Continue on the same target face")
            face = p.window.scene_ids[body]["shape"].getElement(sub)
            if (not isinstance(face.Surface, Part.Plane)
                    or abs(face.normalAt(0, 0).dot(Vector(*support.z))) < 1 - 1e-8
                    or ref.startswith(target + ".") and
                    not face.isInside(Vector(*support.point(point)), 1e-6, False)):
                raise ValueError("Continue on the same entry plane")
        xy = [f"{n / UNITS[p.d.units][0]:.12g}" for n in point[:2]]
        if p.fields["target"].findData(target) < 0 or p.fields["plane"].findData(ref) < 0:
            raise ValueError("Choose a face on an earlier body in the work part")
        p.building = True
        try:
            if not p.set_value("target", target) or not p.set_value("plane", ref):
                raise ValueError("Choose a face on an earlier work part body")
            if single:
                p.set_value("position", "")
                p.set_value("x_plane", "")
                p.set_value("y_plane", "")
                p.set_value("x", xy[0])
                p.set_value("y", xy[1])
                p.adding_centers = p.picking_center = False
            else:
                p.set_value("centers", [*pairs, xy])
        finally:
            p.building = False
        p.input_changed()
        p.window.prompt.setText(
            "Adjust the hole location or size."
            if single
            else "Pick another centre or finish picking. Edit the coordinate list to remove a point."
        )
    except (ValueError, RuntimeError, KeyError, Part.OCCError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def _face_point(p, pos):
    """Intersect the picked face with the camera ray, then retain its surface parameters."""
    from FreeCAD import Vector
    import Part
    from core.geometry_datums import face_token
    from core.frames import Frame
    from curve_tools.surface import fractions

    view = p.window.view
    hits = view.scene.hits(view, QPointF(pos), "Face")
    if not hits:
        raise ValueError("Pick inside a target face")
    body, _, sub = hits[0].partition(":")
    if not sub.startswith("Face") or p.fields["target"].findData(body) < 0:
        raise ValueError("Choose an earlier solid in the work part")
    shape = p.d.active.shapes[body]
    face = shape.getElement(sub)
    if not isinstance(face.Surface, (Part.Plane, Part.Cylinder, Part.Sphere)):
        raise ValueError("Choose a planar, cylindrical or spherical face")
    token = face_token(shape, sub)
    camera = Frame(tuple(view.focus), view.camera.x, view.camera.y, view.camera.z)
    at = Vector(*camera.point(plane_point(view, pos, camera)))
    ray = Vector(*camera.z)
    if view.perspective:
        ray = (Vector(*view.focus) + ray * view.eye_distance - at).normalize()
    span = (at - face.BoundBox.Center).Length + face.BoundBox.DiagonalLength + 1
    cross = face.section(Part.makeLine(at - ray * span, at + ray * span))
    if not cross.Vertexes:
        raise ValueError("Pick inside the visible face")
    point = max((v.Point for v in cross.Vertexes), key=ray.dot)
    u, v = fractions(face, point)
    p.building = True
    try:
        p.hole_face, p.hole_face_owner = token, body
        p.set_value("placement", "Face point")
        p.set_value("target", body)
        p.set_value("u", f"{u:.13g}")
        p.set_value("v", f"{v:.13g}")
        p.adding_centers = p.picking_center = False
    finally:
        p.building = False
    p.input_changed()
    p.window.prompt.setText("Adjust face U and V or pick another point")
    return True


def read(p, args):
    if p.hole_pick and p.hole_pick != "targets":
        p.hole_pick = p.active = ""
        hole_controls._highlight(p)
        p.window.set_filter("face")
    if p.hole_pick == "targets" and (p.value("series") == "Single" or
            p.kind == "hole" and p.value("hole_boolean") == "None"):
        p.hole_pick = ""
        p.active = ""
        p.window.set_filter("face")
    single = p.value("placement") == "Single"
    many = p.value("placement") == "Locations"
    on_face = p.value("placement") == "Face point"
    thread = p.kind == "threaded_hole"
    positive = not thread and p.value("hole_boolean") == "None"
    if positive:
        args.update(hole_boolean="None", through=False, target="")
    if not many or positive:
        if not on_face or positive:
            p.adding_centers = p.picking_center = False
        p.multi_button.setText("Pick multiple centres")
    p.show_field("plane", not on_face)
    p.show_field("u", on_face)
    p.show_field("v", on_face)
    p.center_button.setText("Pick point on target face" if on_face else "Pick center on a face")
    p.form.setRowVisible(p.multi_button, many and not positive)
    p.form.setRowVisible(p.refs_button, many)
    p.form.setRowVisible(p.center_button, (single or on_face) and not positive)
    p.show_field("position", single)
    for k in ("x", "y"):
        p.show_field(k, single and not args.get("position"))
    p.show_field("centers", many)
    p.show_field("point_refs", many)
    p.show_field("source", not single and not many and not on_face)
    if not single:
        p.picking_center = False
        args["position"] = ""
        if on_face:
            args.update(hole_face=p.hole_face, u=p.value("u"), v=p.value("v"), plane="ABS.XY")
        elif many:
            args.update(centers=p.value("centers"), point_refs=p.value("point_refs"))
        else:
            args["source"] = p.value("source")
            if args["source"] == p.hole_options["source"] and p.source_points:
                args["source_points"] = p.source_points
    metric = p.value("fastener") != "Custom"
    p.show_field("fit", not thread and metric)
    if metric:
        args["fastener"] = p.value("fastener")
        if not thread:
            args["fit"] = p.value("fit")
    if thread:
        args.update({k: p.value(k) for k in THREADED})
    advanced = p.value("advanced_hole")
    directed = on_face or p.value("hole_direction") != "Placement normal"
    limit = p.value("termination") if advanced and not positive else "Through or depth"
    selected = limit == "Until selected"
    symmetric = limit == "Symmetric"
    normal = limit == "Through or depth"
    blind = (normal and not args["through"]) or selected or limit == "Offset from exit"
    p.show_field("through", normal and not positive)
    p.show_field("depth", (normal and not args["through"]) or symmetric)
    active = {
        "termination": advanced and not positive,
        "start_mode": advanced and blind and not positive and not directed,
        "start_offset": advanced and (blind or symmetric) and not positive,
        "end_plane": selected,
        "end_offset": selected or limit == "Offset from exit",
        "bottom": advanced and blind,
        "tip_angle": advanced and blind and p.value("bottom") == "Conical",
        "depth_to": advanced and blind and p.value("bottom") == "Conical",
    }
    for key, visible in active.items():
        p.show_field(key, visible)
        if visible:
            args[key] = p.value(key)
    notes = []
    if many:
        notes.append(
            "XY rows come first, followed by the selected points."
        )
    if on_face:
        notes.append("U and V are percentages on the selected face.")
    elif not single and not many:
        notes.append("Use sketch points, a point set or a sketch containing full circles.")
    if metric:
        notes.append(
            "Metric coarse pitch. Engagement estimates the tap size before radial clearance."
            if thread
            else "Metric clearance diameter only. Set any seat dimensions separately."
        )
    if advanced and not positive:
        notes.append(
            {
                "Offset from exit": "Positive end offset leaves material before the first exit.",
                "Until selected": "Positive end offset extends the cut beyond a parallel end plane.",
                "Symmetric": "Use total depth centred on the placement plane. Start above shifts that centre outwards.",
                "To next": "Cut only the first continuous thickness.",
            }.get(
                limit,
                "Positive start offset moves the start above the selected level. Blind depth includes that approach.",
            )
        )
    hole_controls.apply_options(p, args, notes)
    p.hole_note.setText("\n".join(notes))
    if args["series"] != "Single" and not args.get("targets"):
        raise ValueError("Add at least one more solid to the body stack")
    if many and not args["centers"] and not args["point_refs"]:
        raise ValueError("Pick one or more centres, enter XY rows or select points")
    if on_face and (not p.hole_face or args["target"] != p.hole_face_owner):
        raise ValueError("Pick a point on a target face in Subtract mode")
    if not single and not many and not on_face and not args["source"]:
        raise ValueError("Choose a point set or sketch")
    return args
