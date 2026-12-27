"""Independent sweep starts, ends and target selection in the normal part task."""

from core.feature_inputs import section_plane
from core.frames import Frame
from PySide6.QtCore import QSignalBlocker, QTimer

from modeling.limits import EXTENSIONS, SELECTED, STOPS, REGIONS, OFFSETS, vector_frame
from . import extent_options, extent_rows, extent_sections
from ui.editor import label, button
from ui.viewport.manipulator import Handle
from ui.selection.selections import ObjectList


def split(p):
    if p.args.get("section_keys") or p.args.get("section_intents"):
        p.args.pop("keep_inputs", None)
    p.extent = {
        k: p.args.pop(k, v)
        for k, v in EXTENSIONS.items()
        if k not in ("limit", "end_plane", "limit_offset")
    }
    if p.kind == "revolve":
        for key in ("limit", "end_plane", "limit_offset"):
            p.extent[key] = p.args.pop(key, EXTENSIONS[key])
    elif p.args.get("limit") == "Through All" and "start_limit" not in p.original.get("args", {}):
        p.extent["start_limit"] = "Through All"
        p.extent["start_offset"] = p.args.get("limit_offset", 0)


def mount(p):
    linear = p.kind == "extrude"
    old = p.extent
    stops = [(fid, "Body · " + p.entries[fid]["name"]) for fid in reversed(p.eligible)
             if fid in p.d.active.shapes and p.d.active.shapes[fid].Faces]
    planes = p.window.frame_options("plane", p.uid)
    refs = [("", "Choose face, plane or body"), *planes, *stops]
    vector = "direction" if linear else "axis"
    for ref, title in planes:
        p.fields[vector].addItem("Normal · " + title, ref)
    p.set_value(vector, p.args[vector])
    if linear:
        p.fields["output"].activated.connect(lambda index: _keep_body_type_visible(p, index))
        box = p.fields["limit"]
        box.clear()
        for mode in ("Value", "From Start", "Symmetric", "Until Next", "Until Selected",
                     "Until Extended", "Offset from Selected", "Through All"):
            box.addItem(_label(mode), mode)
        p.set_value("limit", p.args["limit"])
        for ref, name in stops:
            p.fields["end_plane"].addItem(name, ref)
        p.set_value("end_plane", p.args["end_plane"])
        p.field("tools", old["tools"], widget=ObjectList(stops, old["tools"]), text="Limit bodies")
        p.field("vector_method", "Two Points" if old["point_refs"] else "Vector",
                ("Vector", "Two Points"), text="Method")
        p.field("point_refs", old["point_refs"],
                widget=ObjectList(p.window.frame_options("point", p.uid), old["point_refs"]),
                text="From / To")
    else:
        p.field("limit", old["limit"], [(k, _label(k)) for k in STOPS], text="End limit")
        p.field("end_plane", old["end_plane"], refs, text="End object")
        p.field("limit_offset", old["limit_offset"], text="End offset (°)")
        p.field("origin", old["origin"],
                [("", "Axis origin"), *p.window.frame_options("point", p.uid)], text="Axis point")
        p.field("bounded_limits", old["bounded_limits"] if p.uid else True,
                text="Respect face boundaries")
    starts = (("Value", "Symmetric", "Until Next", "Until Selected", "Until Extended",
               "Offset from Selected", "Through All") if linear else
              ("Value", "Symmetric", "Until Selected"))
    p.field("start_limit", old["start_limit"], [(k, _label(k)) for k in starts], text="Start limit")
    p.field("start_ref", old["start_ref"], refs, text="Start object")
    p.field("start_offset", old["start_offset"], text="Start offset" if linear else "Start offset (°)")
    p.field("reverse", old["reverse"], text="Reverse direction")
    p.field("reverse_section", old["reverse_section"], text="Reverse offset direction")
    tolerance = old["tolerance"]
    if not linear:
        if not p.uid:
            tolerance = getattr(p.window, "revolve_tolerance", "")
        for action in (p.ok, p.apply):
            action.clicked.connect(lambda *_: _remember_tolerance(p))
    p.field("tolerance", tolerance, text="Distance tolerance").setPlaceholderText("Kernel default")
    targets = [x for x in p.options("target") if x[0]]
    p.field("targets", old["targets"], widget=ObjectList(targets, old["targets"]), text="More bodies")
    p.fields["boolean"].setItemText(p.fields["boolean"].findData("New"), "None (New Body)")
    options = (
        ("As drawn", "Join ends", "Via origin", "Left of line", "Right of line")
        if linear
        else ("As drawn", "Join ends", "To axis", "Inside radius", "Outside radius")
    )
    p.field("closure", old["closure"], options, text="Open profile").setToolTip(
        "For an open line, extend to cover the target and choose the material side "
        "with Subtract or Intersect.")
    p.pick_boundary = button("Pick section face", lambda: extent_options.arm_boundary(p))
    p.form.addRow(p.pick_boundary)
    p.field("region", old["region"], REGIONS, text="Section region")
    p.pick_region = button("Region Boundary Curves", lambda: extent_options.arm_region(p))
    p.form.addRow(p.pick_region)
    p.region_picker = extent_options.RegionPicker(p)
    p.begin_section.pressed.connect(lambda: extent_options.cancel_region(p))
    p.field(
        "position",
        old["position"],
        [("", "Choose a point"), *p.window.frame_options("point", p.uid)],
        text="Inside point",
    )
    p.field("region_x", old["region_x"], text="Region X")
    p.field("region_y", old["region_y"], text="Region Y")
    from .extent_cells import Cells

    p.region_cells = Cells(p)
    extent_sections.mount(p)
    from ui.selection.selection_art import decorate_rule_button, decorate_rules
    decorate_rule_button(p.pick_boundary, "section_face", p.window.tabs.dark, family="section")
    decorate_rule_button(p.pick_region, "region_pick", p.window.tabs.dark, family="section")
    decorate_rules(p.fields["extent_rule"], p.window.tabs.dark, family="section")
    modes = OFFSETS if linear else ("Single", "Two-Sided", "Symmetric", "Two offsets")
    names = {"Single": "None / Profile shift", "Symmetric per side": "Symmetric",
             "Symmetric": "Total thickness", "Two offsets": "Two offsets (legacy)"}
    p.field("offset_mode", old["offset_mode"], [(k, names.get(k, k)) for k in modes], text="Offset")
    p.field("section_offset", old["section_offset"], text="Profile offset")
    p.field("thickness", old["thickness"], text="Wall thickness")
    p.field("first_offset", old["first_offset"], text="Start offset")
    p.field("second_offset", old["second_offset"], text="End offset")
    if linear:
        p.field("draft_from", old["draft_from"], [
            ("Section", "From Section"), ("Start", "From Start Limit"),
            ("Independent", "Asymmetric Angle"), ("Symmetric", "Symmetric Angle"),
            ("Matched ends", "Matched Ends"), ("End", "From End Limit")], text="Draft method")
        p.field("draft_sense", old["draft_sense"] if p.uid else "Inward",
                ("Inward", "Outward"), text="Positive angle")
        p.field("match_reference", old["match_reference"] if p.uid else "Start",
                ("Start", "Positive"), text="Driving limit")
        p.field("angle_option", old["angle_option"], ("Single", "Multiple"), text="Angle option")
        p.field("draft_angle", old["draft_angle"], text="Draft angle (°)")
        p.field("back_angle", old["back_angle"], text="Back angle (°)")
        table = p.field("chain_angles", old["chain_angles"], text="Side angles (°)")
        table.setPlaceholderText("One row per side\nFront, back for asymmetric")
        table.setToolTip("Start at the first outward normal from local +X, counterclockwise. "
                         "Enter one angle per row, or front, back for independent sides.")
    p.extent_note = label("")
    p.form.addRow(p.extent_note)
    extent_rows.mount(p, linear)
    from .extent_gestures import Gestures

    p.extent_gestures = Gestures(p)


def _keep_body_type_visible(p, index):
    """After a user choice, let both the Boolean rows and feedback settle."""
    box = p.fields["output"]

    def reveal():
        if (p.window.editor is p and p.focusWidget() is box
                and box.isVisible() and box.currentIndex() == index):
            p.scroll.ensureWidgetVisible(box, 0, 6)

    QTimer.singleShot(0, box, reveal)


def _remember_tolerance(p):
    """Retain only the committed physical value. Named expressions belong to their part."""
    if p.applied:
        text = p.proposed.get("tolerance", "")
        p.window.revolve_tolerance = (f"{p.d.result.quantities.read(text, 'length'):.16g} mm"
                                      if text != "" else "")


def _label(key):
    return {"From Start": "Value From Start Limit", "Symmetric": "Symmetric Value"}.get(key, key)


def validate_inferred_section(p, change):
    """Count endpoints on the proposed section, not the entire source sketch."""
    from modeling.curve.path_selection import _Path
    from modeling.limits import profile_source

    shapes = change.model.parts[p.d.target].shapes
    edges = profile_source(p.proposed, shapes, change.result.quantities).Edges
    if len(edges) < 3:
        return
    # Reuse Connected Curves' spatial index and tolerance across independent
    # wires. A closed curve's seam is not a pair of free endpoints.
    graph = _Path(topology=False, tangent=False, limit=0, follow_fillet=False)
    for index, edge in enumerate(edges):
        if not edge.isClosed():
            graph.add(index, edge)
    for key, side in graph.ends:
        if len({other for other, _ in graph.neighbors(key, side)}) > 1:
            raise ValueError("Three or more section curves share an endpoint. Choose individual curves.")


def _automatic_vector(p, args):
    """Resolve an edge-on section without overriding a chosen vector or sketch support."""
    if (p.uid or not args.get("section") or args.get("direction") or args.get("point_refs")
            or args["section"] not in p.d.active.shapes or "." in args["section"]
            or p.entries[args["section"]]["op"] == "sketch"):
        return
    from modeling.limits import profile_source, transversal_axis

    # Interpret an uncommitted tangent expression just as the selection preview
    # does. Keep the declaration intact for the eventual feature transaction.
    profile = dict(args, angle=extent_sections._angle(p)) if "angle" in args else args
    shape = profile_source(profile, p.d.active.shapes, p.d.result.quantities)
    if shape is not None and shape.Edges:
        frames = p.d.active.frames
        ref = transversal_axis(shape, args.get("plane", "ABS.XY"), frames)
        if ref:
            args["direction"] = ref


def _wall_body_type(p, args, mode, side_offsets):
    """Require caps for an extrusion wall, keeping saved offset sheets editable."""
    original = p.original.get("args", {})
    legacy_sheet = (original.get("offset_mode") == "Symmetric"
                    and original.get("output") == "Sheet")
    total = p.kind == "extrude" and mode == "Symmetric" and not legacy_sheet
    capped = side_offsets or total
    combo = p.fields["output"]
    if capped:
        if args["output"] == "Sheet":
            # Removing an uncommitted offset must bring back the previous sheet.
            p.restore_offset_sheet = True
            with QSignalBlocker(combo):
                p.set_value("output", "Solid")
        args["output"] = "Solid"
    elif getattr(p, "restore_offset_sheet", False):
        p.restore_offset_sheet = False
        if args["output"] == "Solid":
            with QSignalBlocker(combo):
                p.set_value("output", "Sheet")
            args["output"] = "Sheet"
    combo.setEnabled(not capped)


def arguments(p, args):
    p.region_picker.check_inputs()
    if p.extent_owner and p.extent_owner != args["section"]:
        extent_sections.reset(p)
    linear = p.kind == "extrude"
    limit = p.value("limit")
    start = p.value("start_limit")
    if start == "Symmetric":
        with QSignalBlocker(p.fields["limit"]), QSignalBlocker(p.fields["start_limit"]):
            p.set_value("start_limit", "Value")
            p.set_value("limit", "Symmetric")
        start, limit = "Value", "Symmetric"
    symmetric = limit == "Symmetric"
    trim = ("Through All", "Until Next")
    scoped = linear and (limit in trim or (not symmetric and start in trim))
    need_body = args["boolean"] != "New" or (scoped and not p.value("tools"))
    multiple = linear and p.value("angle_option") == "Multiple"
    mode = p.value("offset_mode")
    points = linear and p.value("vector_method") == "Two Points"
    wall = mode in ("Single-Sided", "Two-Sided", "Symmetric per side")
    _wall_body_type(p, args, mode, wall)
    if linear and mode in ("Single-Sided", "Two-Sided"):
        # Do not swap sides on an existing signed wall when opening its editor.
        # New signed offsets follow the picked path and the extrusion arrow.
        saved = p.original.get("args", {})
        legacy = saved.get("offset_mode") in ("Single-Sided", "Two-Sided", "Two offsets")
        if saved.get("offset_follows_vector", not legacy):
            args["offset_follows_vector"] = True
    visibility = dict(
        point_refs=points,
        direction=linear and not points,
        extent_rule=p.active in ("section_keys", "extent_rule", "angle") or bool(p.extent_owner),
        angle=p.value("extent_rule") == "Tangent" and (
            p.active in ("section_keys", "extent_rule", "angle") or bool(p.extent_owner)),
        section_keys=True,
        position=p.value("region") == "Datum point",
        region_x=p.value("region") == "Inside point",
        region_y=p.value("region") == "Inside point",
        section_offset=mode == "Single",
        thickness=mode == "Symmetric",
        first_offset=mode in ("Two offsets", "Two-Sided"),
        second_offset=wall or mode == "Two offsets",
        reverse_section=mode not in ("Symmetric", "Symmetric per side") and (
            mode != "Single" or p.value("section_offset") not in (0, "0", "")),
        draft_angle=linear and not multiple,
        match_reference=linear and p.value("draft_from") == "Matched ends",
        back_angle=linear and not multiple and p.value("draft_from") == "Independent",
        chain_angles=multiple,
        bounded_limits=not linear and "Until Selected" in (limit, start) and not symmetric,
        tools=scoped,
        start_limit=not symmetric,
        start=not symmetric and start == "Value",
        start_ref=not symmetric and start in SELECTED,
        start_offset=not symmetric and start != "Value",
        end=limit in ("Symmetric", "Value", "From Start"),
        end_plane=limit in SELECTED,
        limit_offset=limit in SELECTED + trim,
        target=need_body,
        targets=need_body,
        plane=False,
    )
    for k, visible in visibility.items():
        p.show_field(k, visible)
    extent_rows.sync(p, visibility)
    args.update(limit=limit)
    for key in ("start", "end"):
        if not visibility[key]:
            try:
                p.d.result.quantities.read(args[key], "length" if linear else "angle")
            except ValueError:
                args[key] = 0 if key == "start" else (10 if linear else 360)
    for k in ("target", "end_plane", "limit_offset"):
        if k in args and not visibility[k]:
            args[k] = "" if k != "limit_offset" else 0
    for k in p.extent:
        if k in ("section_keys", "sections", "angle"):
            continue
        if not visibility.get(k, True) or k not in p.fields:
            continue
        value = p.value(k)
        if (
            value != EXTENSIONS[k]
            or k
            in ("region_x", "region_y", "thickness", "first_offset", "second_offset", "back_angle")
            or k == "draft_angle"
            and p.value("draft_from") != "Section"
            or k in ("start_offset", "limit_offset")
            or (k == "start_limit" and limit in ("Through All", "Until Selected"))
        ):
            args[k] = value
    args.update(extent_sections.inputs(p, args["section"]))
    p.region_cells.arguments(args)
    if p.region_cells.active:
        p.show_field("region_x", False)
        p.show_field("region_y", False)
    if points:
        args["direction"] = ""
        if len(p.value("point_refs")) != 2 and args["section"]:
            raise ValueError("Select two points in order for the extrusion direction")
    notes = []
    if linear and not points and not p.value("direction"):
        _automatic_vector(p, args)
        if args.get("direction"):
            notes.append("Automatic direction · " + p.window.title_for(args["direction"]))
    if scoped:
        notes.append("Limit bodies control travel separately. Leave empty to use the targets.")
    if multiple:
        notes.append("Enter one row per side, starting at the first outward normal counterclockwise "
                     "from local +X. For asymmetric draft enter front, back.")
    if args.get("tolerance"):
        notes.append("Tolerance permits a short straight return across one open gap and controls Boolean joining.")
    if "Until Next" in (start, limit):
        notes.append("Next uses the first complete planar crossing from the section.")
    if "Through All" in (start, limit):
        notes.append(
            "Through All extends only the side you choose. Set both sides for the whole depth."
        )
    if linear and any(k in SELECTED for k in (start, limit)):
        notes.append(
            "Pick a plane, planar face or complete body stop. Positive offsets follow the vector."
        )
    if not linear and "Until Selected" in (start, limit):
        notes.append(
            "Choose a plane through the axis. The start sweeps back and the end sweeps forward to the next radial plane."
        )
    notes.extend(extent_options.notes(args))
    p.extent_note.setText("\n".join(notes))
    return args


def take(p, uid):
    if extent_options.take(p, uid):
        return True
    return extent_rows.take(p, uid)


def dimensions(p, args, dims, v, model, uid, q):
    for key in list(dims):
        if key in p.fields and not p.form.isRowVisible(p.fields[key]):
            dims.pop(key)
    linear = p.kind == "extrude"
    if linear:
        records = dict(p.entries)
        if p.nested:
            records[p.nested["id"]] = p.nested
        base = vector_frame(args, section_plane(args, records, model.frames, q), model.frames)
        origin = extent_options.handle_origin(p, args, model, q)
        axis = Frame(origin, base.x, base.y, base.z)
    else:
        from modeling.extents.revolution_limits import axis_frame

        axis = axis_frame(args, model.frames)
    if args.get("reverse"):
        axis = axis.reversed()
    limit = args["limit"]
    v.handle = None
    if limit in ("Value", "From Start", "Symmetric"):
        value = q.read(args["end"], "length" if linear else "angle")
        base = 0
        if limit == "From Start" and args.get("start_limit", "Value") == "Value":
            base = q.read(args["start"], "length" if linear else "angle")
        if linear:
            end = value / 2 if limit == "Symmetric" else value + base
            near = -end if limit == "Symmetric" else base
            dims["end"] = (axis.point((0, 0, near)), axis.point((0, 0, end)), 96, 0)
            if limit == "Value" or (limit == "From Start" and not args.get("start_limit")):
                v.handle = Handle(
                    "translate", Frame(axis.point((0, 0, base)), axis.x, axis.y, axis.z), value
                )
        else:
            dims["end"] = (axis.o, axis.o, 95, -72)
            if limit != "From Start" or not args.get("start_limit"):
                v.handle = Handle("rotate", axis.offset((0, 0, 0), (0, 0, base)), value)
    if "start" in dims and linear:
        dims["start"] = (axis.o, axis.point((0, 0, q.read(args["start"], "length"))), -94, 0)
    for key, x, y in (
        ("start_offset", -94, 68),
        ("limit_offset", 94, 68),
        ("draft_angle", -94, -68),
        ("section_offset", 0, 100),
        ("thickness", 0, 100),
        ("first_offset", -98, 124),
        ("second_offset", 98, 124),
        ("back_angle", 94, -118),
    ):
        if (
            key in args
            and key in p.fields
            and p.form.isRowVisible(p.fields[key])
            and (args[key] or key not in ("section_offset", "draft_angle") or "draft_from" in args)
        ):
            dims.setdefault(key, (axis.o, axis.o, x, y))
    extent_options.dimensions(p, args, model, q, dims)
    p.extent_gestures.bind(args, v, axis, model, q)


def place(p, pos):
    return extent_options.place(p, pos)
