"""Dependent choices, ordered work-part bodies and locator picks for Hole."""

from core.frames import ABS
from core.units import UNITS
from machining.hole_options import CHOICES, EXTRA
from ui.editor import button, row, label
from ui.selection.selections import ObjectList

PLANES = ("x_plane", "y_plane", "head_plane", "start_plane", "end_plane")
TITLES = {
    "head_plane": "Seat plane",
    "head_offset": "Seat offset",
    "head_limit": "Seat depth",
    "entry_diameter": "First Ø",
    "middle_diameter": "Middle Ø",
    "series": "Bodies",
    "step_diameter": "Step Ø",
    "step_depth": "Step length",
    "drill_size": "Drill size",
    "x_plane": "X from",
    "y_plane": "Y from",
    "start_plane": "Start plane",
    "start_chamfer": "Entry offset",
    "neck_chamfer": "Neck offset",
    "end_chamfer": "Exit offset",
    "chamfer_angle": "From axis",
    "hole_boolean": "Boolean",
    "hole_direction": "Hole direction",
    "project_point": "Project point onto target",
    "extend_start": "Extend start",
    "match_clearance": "Match first and middle sizes",
    "series_fit": "Stack fit",
    "relief": "Apply relief",
    "relief_width": "Relief diameter",
    "half_angle": "Relief angle",
    "first_offset": "Rim offset",
    "angle2": "Rim angle",
    "independent_angles": "Separate angles",
    "start_angle": "Entry angle",
    "back_angle": "Neck angle",
    "end_angle": "Exit angle",
    "radial_engage": "Radial engage",
}


def _expose(p):
    """Expose inputs obscured by a consuming feature only during picking."""
    from core.history import referenced

    w = p.window
    p.surface_grip.reset()
    w.display()
    p.ok.setEnabled(False)
    p.apply.setEnabled(False)
    if p.dimensions:
        p.dimensions.locate({})
    ids = [p.value("target")]
    if p.value("series") != "Single":
        ids.extend(p.value("targets"))
    missing = [fid for fid in ids if fid in p.d.active.shapes and fid not in w.scene_ids]
    if not missing:
        return
    replaced = set(missing)
    for fid, rec in p.entries.items():
        if replaced.intersection(referenced(rec["args"])):
            replaced.add(fid)
    entries = {
        k: r
        for k, r in w.scene_ids.items()
        if r["path"] != p.d.work or r["feature"] not in replaced
    }
    for owner in missing:
        entries[owner] = dict(
            id=owner,
            feature=owner,
            path=p.d.work,
            frame=ABS,
            shape=p.d.active.shapes[owner],
            color=(0.72, 0.78, 0.83),
            context=False,
            preview=False,
        )
    w.scene_ids = entries
    w.view.scene.set_items(list(entries.values()))
    w.view.update()


def arm_center(p):
    p.hole_pick = ""
    _highlight(p)
    p.adding_centers = True
    p.picking_center = True
    _expose(p)
    if p.value("placement") == "Face point":
        p.window.prompt.setText("Pick inside a plane, cylinder or sphere")


def arm(p, key):
    if p.hole_pick == key:
        p.hole_pick = ""
        p.active = ""
        _highlight(p)
        p.window.set_filter("face")
        p.input_changed()
        return
    p.adding_centers = p.picking_center = False
    p.hole_pick = key
    p.active = key
    _highlight(p)
    _expose(p)
    if key in p.hole_steps:
        mode, prompt = {
            "target": ("body", "Select the solid to drill"),
            "position": ("point", "Select a datum point or sketch point"),
            "direction": ("axis", "Select the axis pointing into the solid"),
            "plane": ("face", "Select a planar face or a datum plane"),
        }[key]
        p.window.set_filter(mode)
        p.window.prompt.setText(prompt)
        return
    p.window.set_filter("body" if key == "targets" else "face")
    p.window.prompt.setText(
        "Select additional solids in order from the entry. Press the same button to finish."
        if key == "targets"
        else "Choose a planar face or datum plane for " + TITLES.get(key, "end plane").lower()
    )


def _highlight(p):
    for key, step in p.hole_steps.items():
        step.active(p.hole_pick == key)


def reset(p, key):
    p.hole_pick = p.active = ""
    _highlight(p)
    p.window.set_filter("face")
    value = "ABS.XY" if key == "plane" else ""
    if p.value(key) == value:
        p.input_changed()
    else:
        p.set_value(key, value)


def take(p, uid):
    key = p.hole_pick
    if not key:
        return False
    try:
        if key in p.hole_steps:
            ref = uid
            if key == "target":
                ref = uid.partition(":")[0]
            elif key == "plane" and ":Face" in uid:
                ref = p.window.face_support(uid)
            if not ref or p.fields[key].findData(ref) < 0:
                raise ValueError("Choose an earlier work-part " + {
                    "target": "solid", "position": "point", "direction": "axis", "plane": "plane"
                }[key])
            p.hole_pick = p.active = ""
            _highlight(p)
            p.window.set_filter("face")
            if p.value(key) == ref:
                p.input_changed()
            else:
                p.set_value(key, ref)
            p.window.prompt.setText("Check the position, direction and hole size")
            return True
        if key == "targets":
            body = uid.partition(":")[0]
            if body == p.value("target") or not p.fields["targets"].add(body):
                raise ValueError("Choose another eligible solid in the work part")
            _expose(p)
            return True
        ref = p.window.face_support(uid) if ":Face" in uid else uid
        if p.fields[key].findData(ref) < 0:
            raise ValueError("Choose an earlier planar face or datum plane")
        frame = p.d.active.frames[ref]
        plane = p.d.active.frames[p.value("plane")]
        if key in ("x_plane", "y_plane"):
            from detailing.cut_options import plane_coordinate

            plane_coordinate(plane, frame, key)
        elif abs(plane.local_vector(frame.z)[2]) < 1 - 1e-10:
            raise ValueError("Select a plane parallel to the placement plane")
        p.hole_pick = p.active = ""
        p.window.set_filter("face")
        if p.value(key) == ref:
            p.input_changed()
        else:
            p.set_value(key, ref)
        p.window.prompt.setText("Adjust dimensions or pick another reference")
    except (ValueError, RuntimeError, KeyError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def extend(p):
    from ui.parameters.reference_steps import ReferenceStep

    old = p.hole_options
    threaded = p.kind == "threaded_hole"
    p.hole_pick = ""
    p.hole_steps = {}
    if not threaded:
        box = p.fields["style"]
        for style in CHOICES["style"]:
            if box.findData(style) < 0:
                box.addItem(style, style)
        p.set_value("style", p.args["style"])
    p.center_button.clicked.connect(lambda: arm_center(p))
    p.field("direction", old["direction"],
            [("", "Choose axis"), *p.window.frame_options("axis", p.uid)])
    choices = p.window.frame_options("plane", p.uid)
    for key in ("x_plane", "y_plane", "head_plane", "start_plane"):
        title = "Plane origin" if key in ("x_plane", "y_plane") else "Select a plane"
        p.field(key, old[key], [("", title), *choices], text=TITLES[key])
    p.pick_planes = {}
    for key in PLANES:
        title = {
            "x_plane": "Pick X plane",
            "y_plane": "Pick Y plane",
            "head_plane": "Pick seat plane",
            "start_plane": "Pick start plane",
            "end_plane": "Pick end plane",
        }[key]
        p.pick_planes[key] = button(title, lambda key=key: arm(p, key))
        if key not in ("x_plane", "y_plane"):
            p.form.addRow(p.pick_planes[key])
    p.sides = row(p.pick_planes["x_plane"], p.pick_planes["y_plane"])
    p.form.addRow(p.sides)
    for key in (
        "hole_boolean",
        "hole_direction",
        "project_point",
        "tolerance",
        "extend_start",
        "match_clearance",
        "series_fit",
        "relief",
        "relief_depth",
        "independent_angles",
        "start_angle",
        "back_angle",
        "end_angle",
        "series",
        "entry_diameter",
        "middle_diameter",
        "head_limit",
        "head_offset",
        "step_diameter",
        "step_depth",
        "start_chamfer",
        "neck_chamfer",
        "end_chamfer",
        "chamfer_angle",
    ):
        if key == "hole_boolean" and threaded:
            continue
        choices = CHOICES.get(key)
        if key == "series" and threaded:
            choices = ("Single", "Series")
        p.field(key, old[key], choices, text=TITLES.get(key))
    if not threaded:
        p.field("taper", old["taper"])
    p.normal_note = label("Normal to the picked face, pointing into the body.")
    p.form.addRow(p.normal_note)
    p.field(
        "rim_chamfers",
        any(old[k] != EXTRA[k] for k in ("start_chamfer", "end_chamfer", "neck_chamfer")),
        text="Edge chamfers",
    )
    objects = [
        (uid, title)
        for uid, title in p.options("target")
        if uid
        and uid in p.d.active.shapes
        and len(p.d.active.shapes[uid].Solids) == 1
        and (uid in p.d.active.outputs or uid in old["targets"] or uid == p.args["target"])
    ]
    p.field(
        "targets", old["targets"], widget=ObjectList(objects, old["targets"]), text="Next bodies"
    )
    p.stack_button = button("Pick bodies in order", lambda: arm(p, "targets"))
    p.form.addRow(p.stack_button)
    if threaded:
        p.form.labelForField(p.fields["pitch_multiplier"]).setText("Extra pitches")
        p.form.labelForField(p.fields["starts"]).setText("Thread starts")
        p.fields["both_ends"].setText("Thread both ends")
        p.fields["depth_from_thread"].setText("Drive depth from thread")
    positioning = [
        "plane",
        "placement",
        "position",
        p.center_button,
        "u",
        "v",
        p.multi_button,
        "centers",
        "point_refs",
        p.refs_button,
        "source",
        "x_plane",
        "x",
        "y_plane",
        "y",
        p.sides,
        "hole_direction",
        p.normal_note,
        "direction",
        "reverse",
        "project_point",
        "tolerance",
        "extend_start",
    ]
    order = [
        "style",
        "hole_size",
        "fastener",
        "radial_engage",
        "fit",
        "drill_size",
        "diameter",
        "clearance",
        "entry_diameter",
        "middle_diameter",
        "taper",
        "head_diameter",
        "head_limit",
        "head_plane",
        p.pick_planes["head_plane"],
        "head_offset",
        "head_depth",
        "angle",
        "step_diameter",
        "step_depth",
        "relief",
        "relief_width",
        "relief_depth",
        "half_angle",
        "relief_chamfer",
        "first_offset",
        "angle2",
        "rim_chamfers",
        "independent_angles",
        "start_chamfer",
        "start_angle",
        "neck_chamfer",
        "back_angle",
        "end_chamfer",
        "end_angle",
        "chamfer_angle",
        *positioning,
        "through",
        "depth",
        "advanced_hole",
        "start_mode",
        "start_plane",
        p.pick_planes["start_plane"],
        "start_offset",
        "termination",
        "end_plane",
        p.pick_planes["end_plane"],
        "end_offset",
        "bottom",
        "tip_angle",
        "depth_to",
        "hole_boolean",
        "target",
        "series",
        p.stack_button,
        "targets",
        "match_clearance",
        "series_fit",
        "representation",
        "hand",
        "starts",
        "pitch",
        "thread_depth",
        "start",
        "thread_span",
        "length",
        "turns",
        "both_ends",
        "runout",
        "depth_from_thread",
        "pitch_multiplier",
    ]
    titles = {"target": "Body", "position": "Point", "direction": "Axis", "plane": "Plane"}
    i = 1
    for key in order:
        widget = p.fields.get(key) if isinstance(key, str) else key
        if widget is None:
            continue
        item = p.form.takeRow(widget)
        if key in titles:
            item.labelItem.widget().hide()
            item.labelItem.widget().deleteLater()
            step = ReferenceStep(key, titles[key], widget, lambda k: arm(p, k), lambda k: reset(p, k), panel=p,
                                 required=key != "position", restore=key == "plane")
            p.hole_steps[key] = step
            p.form.insertRow(i, step, widget)
        elif item.labelItem:
            p.form.insertRow(i, item.labelItem.widget(), widget)
        else:
            p.form.insertRow(i, widget)
        i += 1
    if not p.uid:
        _default_position(p)
    p.form.labelForField(p.fields["style"]).setText("Entrance" if threaded else "Type")
    p.form.labelForField(p.fields["placement"]).setText("Method")
    p.option_groups = [
        ("style", "Form", True),
        ("relief", "Relief and chamfers", bool(old["relief"] or p.value("rim_chamfers"))),
        ("plane", "Position", True),
        ("hole_direction", "Direction", True),
        ("through", "Limit", True),
        ("target" if threaded else "hole_boolean", "Boolean and bodies", True),
    ]
    if threaded:
        p.option_groups.append(("representation", "Thread", True))


def _default_position(p):
    # Keep the legacy plate coordinates when they already fall inside the
    # stock bounds. Other parts can start with a centered preview.
    from core.cad_values import bounds, center
    from FreeCAD import Vector

    target = p.d.active.shapes.get(p.value("target"))
    plane = p.d.active.frames.get(p.value("plane"))
    if target is None or not plane or p.value("position"):
        return
    scale = UNITS[p.d.units][0]
    box = bounds(target)
    local = plane.local_point(tuple(center(box)))
    at = plane.point((float(p.value("x")) * scale, float(p.value("y")) * scale, local[2]))
    radius = float(p.value("diameter")) * scale / 2
    extent = [Vector(*at) + Vector(*a) * r for a in (plane.x, plane.y) for r in (radius, -radius)]
    if not all(box.isInside(vertex) for vertex in extent):
        for key, n in zip(("x", "y"), local):
            p.set_value(key, f"{n / scale:.12g}")


def apply_options(p, args, notes):
    thread = p.kind == "threaded_hole"
    single = p.value("placement") == "Single"

    def use(k, on):
        p.show_field(k, on)
        if k in p.pick_planes and k not in ("x_plane", "y_plane"):
            p.form.setRowVisible(p.pick_planes[k], on)
        if on:
            args[k] = p.value(k)
        else:
            args.pop(k, None)

    coord = single and not args.get("position")
    positive = args.get("hole_boolean") == "None"
    p.show_field("target", not positive)
    p.show_field("series", not positive)
    on_face = p.value("placement") == "Face point"
    mode = "Normal to face" if on_face else p.value("hole_direction")
    p.show_field("hole_direction", not on_face)
    p.form.setRowVisible(p.normal_note, on_face)
    directed = mode != "Placement normal"
    vector = mode == "Along vector"
    if directed:
        args["hole_direction"] = mode
    use("direction", vector)
    use("project_point", directed and not positive and not on_face)
    if on_face:
        args["project_point"] = False
    use("tolerance", directed and not positive and not on_face and not args.get("project_point"))
    use("extend_start", vector and not positive and not thread and args["style"] == "Simple")
    p.show_field("reverse", vector or not directed or args.get("project_point", False))
    if directed and not vector and not args.get("project_point"):
        args["reverse"] = False
    if positive:
        notes.append("Creates separate solid tools from each point with the specified depth.")
    elif directed and not on_face:
        notes.append("Projection follows the selected axis or the inward placement normal."
                     if args["project_point"] else "Place the point within tolerance of one face.")
    for key in ("x_plane", "y_plane", "x", "y"):
        use(key, coord)
    p.form.setRowVisible(p.sides, coord)
    metric = p.value("fastener") != "Custom"
    fixed = False
    if not thread:
        p.show_field("fastener", metric)
        use("drill_size", not metric and p.value("drill_size") != "Custom")
        fixed = args.get("drill_size", "Custom") != "Custom"
    if thread:
        use("radial_engage", metric)
    custom_tap = args.get("radial_engage") == "Custom"
    use("diameter", custom_tap or not metric and not fixed)
    args["series"] = "Single" if positive else p.value("series")
    stack = args["series"] != "Single"
    use("targets", stack)
    p.form.setRowVisible(p.stack_button, stack)
    stepped_stack = args["series"] == "Series"
    use("match_clearance", stepped_stack and metric)
    matched = args.get("match_clearance", False)
    use("series_fit", matched)
    use("entry_diameter", stepped_stack and not matched)
    use("middle_diameter", stepped_stack and not matched and len(args.get("targets", ())) > 1)
    p.form.labelForField(p.fields["diameter"]).setText(
        "Last pilot Ø" if stepped_stack else "Diameter"
    )
    if stack:
        notes.append(
            "Target is the first body. Add the rest in axis order. The seat is on the first body. Depth, end settings and threads apply to the last."
        )
    if custom_tap:
        p.form.labelForField(p.fields["diameter"]).setText("Tap drill diameter")
    style = args["style"]
    head = style in ("Counterbore", "Stepped")
    if not thread:
        use("taper", style == "Tapered")
    use("head_diameter", head or style == "Countersink")
    use("angle", style == "Countersink")
    use("head_limit", head)
    use("head_depth", head and args["head_limit"] == "Value")
    use("head_plane", head and args["head_limit"] != "Value")
    use("head_offset", head and args["head_limit"] == "Offset from plane")
    for key in ("step_depth", "step_diameter"):
        use(key, style == "Stepped")
    limit = args.get("termination", "Through or depth")
    ordinary = limit == "Through or depth"
    through = ordinary and args.get("through", True)
    blind = ordinary and not through
    if thread:
        if directed:
            notes.append(
                "On a curved face, thread start is measured from the first complete "
                "wall at the major diameter. Hole depth is measured from the picked point."
            )
        for key in ("thread_depth", "pitch"):
            use(key, not metric)
        span = p.value("thread_span")
        use("turns", span == "Turns")
        use("length", span == "Length")
        use("both_ends", through and span != "Full wall")
        use("depth_from_thread", blind and span != "Full wall")
        use("pitch_multiplier", args.get("depth_from_thread", False))
        if args.get("depth_from_thread"):
            notes.append(
                "Shoulder depth follows the seat, start, thread length and additional pitches."
            )
    linked = args.get("depth_from_thread")
    use("depth", (blind and not linked) or limit == "Symmetric")
    if linked:
        for key in ("start_mode", "start_offset", "depth_to"):
            use(key, False)
    use("start_plane", args.get("start_mode") == "Selected plane")
    p.form.setRowVisible(p.pick_planes["end_plane"], limit == "Until selected")
    use("relief", style == ("Simple" if thread else "Countersink"))
    relief = args.get("relief", False)
    use("relief_depth", relief)
    if thread:
        for key in ("relief_width", "half_angle", "relief_chamfer"):
            use(key, relief)
        for key in ("first_offset", "angle2"):
            use(key, relief and args.get("relief_chamfer", False))
    if relief:
        notes.append("Relief depth measures the straight recess from the entrance. "
                     "The cone continues below this level.")
    entrance = style != "Countersink" and not (thread and relief)
    rims = style != "Tapered" and (entrance or through)
    p.show_field("rim_chamfers", rims)
    chamfer = rims and p.value("rim_chamfers")
    use("start_chamfer", chamfer and entrance)
    use("neck_chamfer", chamfer and head)
    use("end_chamfer", chamfer and through)
    use("independent_angles", chamfer)
    separate = args.get("independent_angles", False)
    use("chamfer_angle", chamfer and not separate)
    for key, available in (("start_angle", entrance), ("back_angle", head), ("end_angle", through)):
        use(key, separate and available)
    if chamfer:
        notes.append(
            "Chamfer offsets increase the opening radius. Angles are measured from the hole axis."
        )
    if style == "Tapered":
        notes.append("The given diameter is at the entrance. Positive taper narrows the hole.")
