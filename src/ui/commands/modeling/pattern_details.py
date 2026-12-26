"""Part-only station controls. The original face and assembly panels stay independent."""

from math import tau
from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QLineEdit
from core.geometry_datums import choices, face_token
from modeling.detail.patterns_layout import EXTRA, MODEL_LAYOUTS as MODEL_LAYOUTS, OPTIONS
from modeling.detail.pattern_spacing import HELIX, LABELS, SPACING, series
from modeling.sections import Inputs
from ui.editor import button, label, row
from ui.selection.selections import ObjectList

COMMANDS = ("pattern", "geometry_pattern", "body_pattern")
SPACINGS = tuple((k, LABELS[k]) for k in SPACING)
DIRECTIONS = (("Follow", "Follow pattern"), ("Fixed", "Same as input"),
              "Normal to Path", "CSYS to CSYS")


def split(p):
    p.args.pop("whole_seed", None)
    p.pattern_extra = {k: p.args.pop(k, value) for k, value in EXTRA.items()}
    for k in ("pitches", "pitches2", "deleted"):
        if isinstance(p.pattern_extra[k], (tuple, list)):
            p.pattern_extra[k] = ", ".join(map(str, p.pattern_extra[k]))


def _arm(p, key, mode):
    p.arm(key)
    p.window.set_filter(mode)
    p.window.prompt.setText("Select a boundary face or curve" if key == "other"
                            else "Select a destination point or coordinate system")


def _delete(p):
    n = str(p.station_number.value())
    numbers = [s.strip() for s in p.value("deleted").split(",") if s.strip()]
    if n in numbers:
        numbers.remove(n)
    else:
        if n in [s.strip() for s in p.value("skip").split(",")]:
            p.window.prompt.setText("Restore the suppressed copy before deleting it")
            return
        if any(r and str(r[0]) == n for k in ("overrides", "variances") for r in p.value(k)):
            p.window.prompt.setText("Clear this instance's edits before deleting it")
            return
        numbers.append(n)
    p.set_value("deleted", ", ".join(numbers))


def _vary(p):
    n = str(p.station_number.value())
    rows = list(p.value("variances"))
    index = next((i for i, r in enumerate(rows) if r and str(r[0]) == n), None)
    value = p.station_value.text().strip()
    if index is not None:
        rows.pop(index)
    if value and p.value("vary") == "None":
        p.set_value("vary", "Diameter" if p.kind == "pattern" else "Scale")
    if value:
        rows.append([n, value])
    p.set_value("variances", rows)


def _clock(p, clear=False):
    n = str(p.station_number.value())
    entries = [r for r in p.value("overrides") if r and str(r[0]) != n]
    if not clear:
        entries.append([n, *(box.text().strip() or "0" for box in p.station_delta)])
    p.set_value("overrides", entries)


def _read_station(p):
    n = str(p.station_number.value())
    def values(key):
        return next((r[1:] for r in p.value(key) if r and str(r[0]) == n), [])
    deltas = values("overrides")
    for i, box in enumerate(p.station_delta):
        box.setText(str(deltas[i]) if i < len(deltas) else "")
    p.station_value.setText(str((values("variances") or [""])[0]))


def _hint(p):
    n = str(p.station_number.value())
    deleted = n in [s.strip() for s in p.value("deleted").split(",")]
    skipped = n in [s.strip() for s in p.value("skip").split(",")]
    p.delete_station.setText("Undelete" if deleted else "Delete")
    p.toggle_station.setEnabled(not deleted)
    p.edit_station.setEnabled(not (deleted or skipped))
    p.clock_button.setEnabled(not (deleted or skipped))
    p.vary_station.setEnabled(not (deleted or skipped))


def mount(p):
    old = p.pattern_extra
    def field(k, caption, items=None):
        return p.field(k, old[k], items, text=caption)

    field("spacing2", "Row spacing", [s for s in SPACINGS if s[0] not in ("Fill", "Points")])
    p.resolved_count = label("")
    p.resolved_count.setAccessibleName("Calculated count")
    p.form.addRow(p.resolved_count)
    field("location", "Location", (("Length", "Arc length"), ("Percent", "% arc length")))
    field("helix_method", "Helix size", HELIX)
    field("spiral_method", "Spiral size", ("Angular", "Turns", "Total angle"))
    field("side_method", "Along side", (("Count", "Count per side"), ("Pitch", "Pitch along side")))
    field("turns", "Turns")
    field("step_height", "Step distance")
    field("helix_span", "Helix span")
    field("side_pitch", "Side pitch")
    field("path_pitch", "Pitch along spiral")
    field("simplified", "Fill the planar boundary")
    field("grid", "Grid", ("Square", "Triangle", "Diamond"))
    field("rotation_angle", "Grid rotation")
    field("span2", "Row span")
    for k in ("pitches", "pitches2"):
        field(k, "Pitch list").setPlaceholderText("10, 15, 20")
    field("reverse2", "Reverse second direction")
    field("stagger_columns", "Stagger alternate columns")
    field("frame_only", "Keep only perimeter stations")
    field("located", "Enter seed coordinates in the work part")
    for k in "xyz":
        field("ref_" + k, "Seed " + k.upper())
    field("frame", "From CSYS", p.options("frame"))
    field("destination", "To CSYS", p.options("destination"))
    refs = p.window.frame_options("point", p.uid) + p.options("frame")
    p.field("point_refs", old["point_refs"], widget=ObjectList(refs, old["point_refs"]),
            text="Destinations")
    p.pick_points = button("Pick destinations", lambda: _arm(p, "point_refs", "all"))
    p.form.addRow(p.pick_points)
    refs = [(k, p.entries[k]["name"]) for k in p.eligible if p.entries[k]["op"] in COMMANDS
            and p.entries[k]["args"].get("layout") != "Reference"]
    field("source", "Pattern", [("", "Choose earlier pattern"), *refs])
    field("second_path", "Translate rows along another curve")
    field("boundary", "Boundary", ("None", "Face", "Curve", "Exclude"))
    shapes = p.d.active.shapes
    choices = [(k, p.entries[k]["name"]) for k in p.eligible if k in shapes and shapes[k].Edges]
    field("other", "Support", [("", "Select a support"), *choices])
    p.pick_boundary = button("Pick boundary", lambda: _arm(p, "other",
                             "face" if p.value("boundary") == "Face" else "curve"))
    p.form.addRow(p.pick_boundary)
    p.face_owner_id = None
    field("face_key", "Support face", [("", "Select face")])
    field("tool", "Exclude curve", [("", "None"), *[(k, t) for k,t in choices if not shapes[k].Faces]])
    field("margin", "Margin")
    field("inner_margin", "Apply margin to internal boundaries")
    field("follow_face", "Project copies and follow face normal")
    field("projection", "Project along", ("Face normal", "Pattern normal", "Vector"))
    field("direction", "Vector", p.options("direction"))
    field("deleted", "Deleted").setPlaceholderText("3, 5")
    modes = ("None", "Diameter", "Depth", "Scale") if p.kind == "pattern" else ("None", "Scale")
    field("vary", "Vary", modes)
    field("increment", "Increment")
    field("variances", "Overrides").setPlaceholderText("Instance, new value")
    p.delete_station = button("Delete", lambda: _delete(p))
    p.station_delta = [QLineEdit() for _ in range(4)]
    for box, title in zip(p.station_delta, ("X", "Y", "Z", "Angle")):
        box.setPlaceholderText(title)
        box.setAccessibleName("Instance adjustment " + title)
        box.setMinimumWidth(32)
    p.clock_delta = row(*p.station_delta)
    p.form.addRow(p.clock_delta)
    p.clock_button = button("Clock", lambda: _clock(p))
    p.unclock_button = button("Unclock", lambda: _clock(p, True))
    p.station_actions = row(p.delete_station, p.clock_button, p.unclock_button)
    p.form.addRow(p.station_actions)
    p.station_value = QLineEdit()
    p.station_value.setMinimumWidth(44)
    p.station_value.setAccessibleName("Instance variance value")
    p.station_value.setPlaceholderText("Blank clears value")
    p.vary_station = button("Set variance", lambda: _vary(p))
    p.variance_row = row(p.station_value, p.vary_station)
    p.form.addRow(p.variance_row)
    p.station_number.valueChanged.connect(lambda: _hint(p))
    p.station_number.valueChanged.connect(lambda: _read_station(p))
    for key in ("overrides", "variances"):
        p.fields[key].textChanged.connect(lambda: _read_station(p))
    _read_station(p)
    # Move each complete form row, preserving its original label and signals.
    for key in ("layout source path axis spiral_method helix_method spacing point_refs pick_points "
                "location count pitch span angle sweep_angle pitches resolved_count reverse symmetric side_method "
                "per_side side_pitch turns path_pitch radial_pitch rise step_height helix_span spacing2 count2 "
                "pitch2 span2 pitches2 second_path axis2 reverse2 taper stagger stagger_columns "
                "symmetric2 frame_only position located ref_x ref_y ref_z orientation frame destination "
                "boundary other face_key pick_boundary tool margin inner_margin simplified grid rotation_angle follow_face projection "
                "direction station_row clock_delta station_actions skip deleted restore_all overrides vary increment "
                "variance_row variances pattern_note").split():
        box = p.fields[key] if key in p.fields else getattr(p, key)
        item = p.form.takeRow(box)
        if key == "station_row":
            item.labelItem.widget().deleteLater()
            p.station_number.setAccessibleName("Instance number")
            p.station_number.setPrefix("# ")
            p.form.addRow(box)
        elif item.labelItem:
            p.form.addRow(item.labelItem.widget(), box)
        else:
            p.form.addRow(box)
    p.fields["targets"].list.setFixedHeight(54)
    p.fields["point_refs"].list.setFixedHeight(60)
    for key in ("overrides", "variances"):
        p.fields[key].setFixedHeight(55)
    groups = [
        ("target" if p.kind != "geometry_pattern" else "targets", "Seed objects", True),
        ("layout", "Layout and spacing", True),
        ("position", "Reference point and orientation", True),
        ("boundary", "Boundary", old["boundary"] != "None"),
    ]
    p.form.split_sections([(p.fields[k], title, on) for k, title, on in groups]
                          + [(p.station_row, "Instance points", True)])


def _faces(p):
    owner = p.value("other")
    if owner == p.face_owner_id:
        return
    box = p.fields["face_key"]
    with QSignalBlocker(box):
        shape = p.d.active.shapes.get(owner)
        box.clear()
        box.addItem("Select face", "")
        if shape is not None and shape.Faces:
            for token, title in choices(shape):
                box.addItem(title, token)
            if len(shape.Faces) == 1 or p.face_owner_id is None:
                box.setCurrentIndex(max(0, box.findData(p.pattern_extra["face_key"])))
    p.face_owner_id = owner


def _caption(p, key, title):
    p.form.labelForField(p.fields[key]).setText(title)


def arguments(p, args):
    _hint(p)
    value = p.value
    if p.kind == "pattern":
        rec = p.entries.get(value("target"), {})
        whole = not value("base")
        if whole and rec.get("args", {}).get("target"):
            args["whole_seed"] = True
        hole = not whole and rec.get("op") == "hole" and not value("targets")
        model = p.fields["vary"].model()
        model.item(1).setEnabled(hole)
        model.item(2).setEnabled(hole and not rec.get("args", {}).get("through", True))
        model.item(3).setEnabled(whole)
    layout = value("layout")
    linear, axial, along = layout == "Linear", layout == "Axial", layout == "Along Curve"
    polygon, circular = layout == "Polygon", layout == "Circular"
    general, reference = layout == "General", layout == "Reference"
    if layout != getattr(p, "_previous_layout", layout):
        if (linear and value("spacing") == "Fill" or
                not (linear or along) and value("spacing") == "Points"):
            with QSignalBlocker(p.fields["spacing"]):
                p.set_value("spacing", "Pitch")
        if (not along and value("orientation") == "Normal to Path" or
                (general or along) and value("orientation") == "CSYS to CSYS"):
            with QSignalBlocker(p.fields["orientation"]):
                p.set_value("orientation", "Follow")
    p._previous_layout = layout
    angular = circular or axial or layout in ("Spiral", "Helix")
    hm, sm = value("helix_method"), value("spiral_method")
    hx = layout=="Helix" and hm!="Angular"
    spiral = layout=="Spiral" and sm!="Angular"
    planar = (linear or circular or polygon or layout=="Spiral") and value("boundary") in ("Face","Curve")
    auto = planar and value("simplified")
    fill = auto and linear
    radial_fill = auto and (polygon or circular)
    spiral_fill = auto and layout=="Spiral"
    spiral = spiral or spiral_fill
    spaced = (angular or linear or along) and not (hx or spiral or fill)
    space, second = value("spacing"), value("spacing2")
    rings = polygon or circular or axial
    grid = (rings or linear or along) and not (auto or polygon and value("side_method")=="Pitch")
    rows = grid and (second == "Pitch and Span" or value("count2") not in (1, "1"))
    bound = not (general or reference or along)
    boundary = value("boundary") if bound else "None"
    face = boundary == "Face"
    if face:
        _faces(p)
    project = face and value("follow_face")
    path2 = along and rows and value("second_path")
    csys = value("orientation") == "CSYS to CSYS" and not reference and not general
    _caption(p, "count", "Sides" if polygon else "Count")
    percent = along and value("location")=="Percent" and space not in ("List","Points","Fill")
    _caption(p, "pitch", "Pitch (%)" if percent else "Pitch distance")
    _caption(p, "span", "Span (%)" if percent else "Span distance")
    _caption(p, "count2", "Rings" if rings else "Rows")
    _caption(p, "pitch2", "Axial pitch" if axial else "Radial pitch" if rings else "Row pitch")
    _caption(p, "span2", "Axial span" if axial else "Radial span" if rings else "Row span")
    _caption(p, "other", "Second path" if path2 else "Boundary object")
    _caption(p, "increment", "Scale increment" if value("vary") == "Scale" else "Length increment")
    p.fields["spacing"].model().item(p.fields["spacing"].findData("Fill")).setEnabled(not linear)
    p.fields["spacing"].model().item(p.fields["spacing"].findData("Points")).setEnabled(along or linear)
    p.fields["orientation"].model().item(2).setEnabled(along)
    p.fields["orientation"].model().item(3).setEnabled(not general and not along)
    p.form.setRowVisible(p.pick_boundary, boundary != "None" or path2)
    p.form.setRowVisible(p.variance_row, value("vary") != "None")
    points = general or spaced and space == "Points"
    p.form.setRowVisible(p.pick_points, points)
    p.pick_boundary.setText("Pick second path" if path2 else "Pick boundary")
    visible = dict(
        layout=True, source=reference, point_refs=points, axis=not (reference or general)
        or bool(value("overrides")), path=along, spacing=spaced,
        count=polygon or spaced and space not in ("Pitch and Span", "Points") or hx and hm.startswith("Count"),
        span=(linear or along) and not fill and space in ("Span", "Pitch and Span"),
        pitch=fill or (linear or along) and space in ("Pitch", "Pitch and Span"),
        angle=angular and spaced and space in ("Pitch", "Pitch and Span") or hx and hm in (HELIX[1], *HELIX[4:]),
        sweep_angle=angular and spaced and space in ("Span", "Pitch and Span") or spiral and not spiral_fill and sm=="Total angle",
        pitches=spaced and space == "List", reverse=not (reference or general or fill),
        symmetric=linear and not fill and space not in ("List","Points"),
        side_method=polygon and not auto, per_side=polygon and (auto or value("side_method")=="Count"),
        side_pitch=polygon and not auto and value("side_method")=="Pitch", radial_pitch=layout=="Spiral",
        rise=layout=="Helix" and hm!=HELIX[1], spacing2=grid, count2=grid and second!="Pitch and Span",
        helix_method=layout=="Helix", spiral_method=layout=="Spiral" and not auto, step_height=hx and hm==HELIX[1],
        turns=hx and hm.endswith("turns") or spiral and not auto and sm=="Turns", helix_span=hx and hm.endswith("span"),
        path_pitch=spiral, location=along and space not in ("List","Points","Fill"),
        simplified=planar, grid=fill, rotation_angle=fill,
        pitch2=radial_fill or rows and second in ("Pitch", "Pitch and Span"),
        span2=rows and second in ("Span", "Pitch and Span"), pitches2=rows and second=="List",
        second_path=along and rows, axis2=(linear and (rows or project)) or along and rows and not path2,
        reverse2=rows, taper=axial and rows, stagger=rows and (linear or axial or circular),
        stagger_columns=rows and linear, symmetric2=rows and not along and second!="List",
        frame_only=linear and rows, position=not reference and not value("located"),
        located=not reference, orientation=not reference,
        frame=csys or general and value("orientation")=="Follow", destination=csys,
        boundary=bound, other=boundary!="None" or path2, face_key=face,
        tool=boundary in ("Face","Curve"), margin=boundary!="None",
        inner_margin=boundary in ("Face","Curve"), follow_face=face, projection=project,
        direction=project and value("projection")=="Vector",
        vary=True, increment=value("vary")!="None", variances=value("vary")!="None",
        skip=True, deleted=True, overrides=True,
    )
    for k in "xyz":
        visible["ref_"+k] = visible["located"] and value("located")
    defaults = OPTIONS | EXTRA
    for key, on in visible.items():
        p.show_field(key, on)
        if not on:
            args.pop(key, None)
        elif (key in ("axis", "count", "pitch", "layout", "span", "angle", "sweep_angle",
                      "side_pitch", "turns", "step_height", "helix_span", "path_pitch", "span2")
              or value(key) != defaults.get(key, 0)):
            args[key] = value(key)
    if visible["ref_x"]:
        for k in ("ref_x", "ref_y", "ref_z"):
            args[k] = value(k)
    if csys or visible["frame"]:
        args["frame"] = value("frame")
    if csys:
        args["destination"] = value("destination")
    if linear and not fill and space == "Fill":
        raise ValueError("Choose count, pitch, span or a pitch list for linear spacing")
    if value("orientation") == "CSYS to CSYS" and (general or along):
        raise ValueError("Choose a supported orientation for this layout")
    note = "The seed is 1. Clock a copy with X, Y, Z and an angle about the pattern axis."
    p.form.setRowVisible(p.resolved_count, False)
    if space == "Pitch and Span" and spaced:
        note += " Only complete pitches fit within the span."
        try:
            v = Inputs(OPTIONS | args, p.d.result.quantities)
            path = p.d.active.shapes.get(args.get("path")) if along else None
            length = path.Length if path else 0.
            closed = tau if circular or axial else length if path and path.isClosed() else 0.
            count = len(series(v, angle=angular, length=length, closed=closed))
        except (ValueError, ArithmeticError, RuntimeError):
            # Full validation uses the proposed expression table during preview.
            pass
        else:
            p.resolved_count.setText(f"Count including seed    {count}")
            p.form.setRowVisible(p.resolved_count, True)
    if space == "List" and spaced:
        note += " Enter comma-separated pitches. The sequence repeats to reach the count."
    if value("vary") != "None":
        note += " Increment follows station number. Each override gives an absolute value."
    p.pattern_note.setText(note)
    return args


def take(p, uid):
    owner, _, sub = uid.partition(":")
    if p.active == "point_refs":
        if not p.fields["point_refs"].add(uid):
            p.window.prompt.setText("Choose a new destination point or coordinate system")
        return True
    if p.active == "other":
        if not p.set_value("other", owner):
            p.window.prompt.setText("Choose an earlier face or boundary curve")
        elif p.value("boundary") == "Face" and sub.startswith("Face"):
            try:
                p.set_value("face_key", face_token(p.d.active.shapes[owner], sub))
            except (ValueError, RuntimeError) as exc:
                p.window.prompt.setText(str(exc))
        return True
    return False
