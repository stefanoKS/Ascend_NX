"""Pattern controls in the common feature task, including selected seed groups."""

from modeling.detail.patterns import OPERATIONS as OPERATIONS, FEATURES, MIRRORS
from modeling.detail.patterns_layout import PART_LAYOUTS, OPTIONS, SPACING, ORIENT
from PySide6.QtWidgets import QSpinBox
from ui.editor import button, label, row
from ui.selection.selections import ObjectList
from . import pattern_details as details


def split(p, preset=""):
    args = p.args
    p.classic = p.kind == "pattern_face" and (
        preset == "Classic" or bool(args.pop("classic", False))
    )
    if p.kind == "pattern_face":
        p.pattern_plane = args.pop("plane", "ABS.YZ") if p.uid else "ABS.YZ"
    if p.classic:
        p.heading.setText(("Edit " if p.uid else "") + "Pattern Face · Classic")
    p.pattern_options = {}
    p.pattern_group = p.kind in (*FEATURES, "body_pattern")
    if p.pattern_group:
        earlier = args.pop("targets", [])
        if not p.uid:
            from core.feature_groups import expand
            from core.design import index

            groups = index(p.d.design[p.d.target]["groups"])
            keys = p.window.selected_ids()
            selected = set(expand(groups, keys))
            if p.kind == "body_pattern" and any(k in groups for k in keys):
                selected.difference_update(p.d.active.consumed)
            seeds = [
                uid
                for uid in p.eligible
                if uid in selected and uid in p.d.active.shapes and p.d.active.shapes[uid].Solids
            ]
            if len(seeds) > 1 or (seeds and any(k in groups for k in keys)):
                args["target"] = seeds[-1]
                earlier = seeds[:-1]
            if p.kind in FEATURES:
                rec = p.entries.get(args.get("target"), {})
                if p.kind == "pattern" or earlier or rec.get("op") in ("hole", "threaded_hole"):
                    args["base"] = rec.get("args", {}).get("target", "")
        p.pattern_options["targets"] = earlier
    if p.kind in MIRRORS:
        return
    if p.kind in details.COMMANDS:
        details.split(p)
    for key, value in OPTIONS.items():
        if key not in ("pitch", "count", "axis"):
            p.pattern_options[key] = args.pop(key, value)
    p.pattern_options["taper"] = args.pop("taper", 0)
    if isinstance(p.pattern_options["skip"], (list, tuple)):
        p.pattern_options["skip"] = ", ".join(map(str, p.pattern_options["skip"]))


def mount(p):
    old = p.pattern_options
    if p.pattern_group:
        opts = [pair for pair in p.options("target") if pair[0]]
        features = p.kind in FEATURES
        if features:
            opts = [(key, name) for key, name in opts if p.entries[key]["args"].get("target")]
            p.form.addRow(
                label(
                    "Choose the last feature and its input body. Add earlier changes on the same body to repeat them together."
                )
            )
        p.field(
            "targets",
            old["targets"],
            widget=ObjectList(opts, old["targets"]),
            text="Earlier features" if features else "More bodies",
        )
        p.pick_extra = button(
            "Pick earlier features" if features else "Pick more bodies",
            lambda: p.arm_list("targets"),
        )
        p.form.addRow(p.pick_extra)
        if features:
            p.fields["target"].currentIndexChanged.connect(lambda: _choose_input(p))
    if p.kind in MIRRORS:
        return
    layouts = details.MODEL_LAYOUTS if p.kind in details.COMMANDS else PART_LAYOUTS
    if p.kind == "pattern_face":
        layouts = (
            (("Linear", "Rectangular"), "Circular", "Mirror")
            if p.classic
            else (*PART_LAYOUTS, "Mirror")
        )
        p.field("plane", p.pattern_plane, p.options("plane"), text="Mirror plane")
    p.field("layout", old["layout"], layouts)
    p.field("taper", old["taper"], text="Cone half-angle")
    p.field("spacing", old["spacing"], details.SPACINGS if p.kind in details.COMMANDS else SPACING)
    p.field("span", old["span"], text="Total length")
    p.field("angle", old["angle"], text="Pitch angle")
    p.field("sweep_angle", old["sweep_angle"], text="Total angle")
    p.field("orientation", old["orientation"], details.DIRECTIONS if p.kind in details.COMMANDS else ORIENT, text="Orientation")
    p.field(
        "position",
        old["position"],
        [("", "Seed centre"), *p.window.frame_options("point", p.uid)],
        text="Reference point",
    )
    p.field("path", old["path"], p.options("path"), text="Path curve")
    p.field("reverse", old["reverse"], text="Reverse travel")
    p.field("per_side", old["per_side"], text="Stations / side")
    p.field("radial_pitch", old["radial_pitch"], text="Radial pitch / turn")
    p.field("rise", old["rise"], text="Rise / turn")
    p.field("symmetric", old["symmetric"], text="Symmetric about seed")
    p.field("count2", old["count2"], text="Rows")
    p.field("axis2", old["axis2"], p.options("axis2"), text="Row direction")
    p.field("pitch2", old["pitch2"], text="Row pitch")
    p.field("symmetric2", old["symmetric2"], text="Symmetric rows")
    p.field("stagger", old["stagger"], text="Stagger alternate rows by half a pitch")
    p.field("skip", old["skip"], text="Skip").setPlaceholderText("2, 5, 6")
    p.station_number = QSpinBox()
    p.station_number.setRange(2, 1000)
    p.toggle_station = button("Suppress", lambda: _toggle(p))
    p.edit_station = button("Adjust", lambda: _edit(p))
    p.station_row = row(p.station_number, p.toggle_station, p.edit_station)
    p.form.addRow("Instance", p.station_row)
    p.restore_all = button("Restore omitted stations", lambda: p.set_value("skip", ""))
    p.form.addRow(p.restore_all)
    p.station_number.valueChanged.connect(lambda: _hint(p))
    p.field("overrides", old["overrides"], text="Adjustments").setPlaceholderText(
        "Instance, ΔX, ΔY, ΔZ, rotation\n3, 5, 0, 0, 15"
    )
    p.fields["overrides"].setToolTip(
        "One adjustment per line. Instance number, part X, Y, Z shift, then degrees about the pattern axis through that copy."
    )
    p.pattern_note = label("")
    p.form.addRow(p.pattern_note)
    if p.kind in details.COMMANDS:
        return details.mount(p)
    for i, key in enumerate(
        ("layout", "path", "axis", "spacing", "count", "pitch", "span", "angle", "sweep_angle"), 1
    ):
        box = p.fields[key]
        item = p.form.takeRow(box)
        p.form.insertRow(i, item.labelItem.widget(), box)


def _choose_input(p):
    rec = p.entries.get(p.value("target"), {})
    infer = p.kind == "pattern" or rec.get("op") in ("hole", "threaded_hole") or p.value("targets")
    p.set_value("base", rec.get("args", {}).get("target", "") if infer else "")


def _skips(p):
    return [s.strip() for s in p.value("skip").split(",") if s.strip()]


def _hint(p):
    n = str(p.station_number.value())
    hidden = n in _skips(p)
    p.restore_all.setEnabled(bool(_skips(p)))
    p.toggle_station.setText("Restore" if hidden else "Suppress")
    p.edit_station.setEnabled(not hidden)


def _toggle(p):
    n = str(p.station_number.value())
    ids = _skips(p)
    if n in ids:
        ids.remove(n)
    elif any(str(r[0]) == n for key in ("overrides", "variances") if key in p.fields
             for r in p.value(key) if r):
        p.window.prompt.setText("Remove the adjustment or variance before suppressing this instance")
        return
    else:
        ids.append(n)
    p.set_value("skip", ", ".join(ids))


def _edit(p):
    n = str(p.station_number.value())
    entries = list(p.value("overrides"))
    i = next((i for i, entry in enumerate(entries) if entry and str(entry[0]) == n), None)
    if i is None:
        i = len(entries)
        entries.append([n, 0, 0, 0, 0])
        p.set_value("overrides", entries)
    editor = p.fields["overrides"]
    cursor = editor.textCursor()
    cursor.setPosition(editor.document().findBlockByNumber(i).position() + len(n) + 2)
    editor.setTextCursor(cursor)
    editor.setFocus()


def arguments(p, args):
    if p.pattern_group:
        extra = p.value("targets")
        if extra:
            args["targets"] = extra
    if p.kind in MIRRORS:
        return args
    _hint(p)
    if p.kind in details.COMMANDS:
        return details.arguments(p, args)
    layout = p.value("layout")
    linear = layout == "Linear"
    axial = layout == "Axial"
    mirror = layout == "Mirror"
    along = layout == "Along Curve"
    polygon = layout == "Polygon"
    angle = not (linear or along or polygon)
    space = p.value("spacing") if not (polygon or p.classic) else "Pitch"
    rows = (linear or axial) and p.value("count2") not in (1, "1")
    if p.kind == "pattern_face":
        p.show_field("plane", mirror)
    p.form.setRowVisible(p.station_row, not mirror)
    p.form.setRowVisible(p.restore_all, not mirror)
    p.edit_station.setVisible(not p.classic)
    for k in ("axis", "count", "skip"):
        p.show_field(k, not mirror)
    label = p.form.labelForField(p.fields["count2"])
    if label:
        label.setText("Rings" if axial else "Rows")
    label = p.form.labelForField(p.fields["pitch2"])
    if label:
        label.setText("Axial pitch" if axial else "Row pitch")
    visible = dict(
        layout=True,
        spacing=not (polygon or p.classic),
        span=(linear or along) and space == "Span",
        pitch=(linear or along) and space == "Pitch",
        angle=angle and space == "Pitch",
        sweep_angle=angle and space == "Span",
        orientation=not linear and not p.classic,
        position=not p.classic and (not linear or bool(p.value("overrides"))),
        path=along,
        reverse=not (linear or p.classic),
        per_side=polygon,
        radial_pitch=layout == "Spiral",
        rise=layout == "Helix",
        symmetric=linear and not p.classic,
        count2=linear or axial,
        axis2=rows and linear,
        taper=axial and rows,
        pitch2=rows,
        symmetric2=rows and not p.classic,
        stagger=rows and not p.classic,
        overrides=not p.classic,
    )
    for k, on in visible.items():
        p.show_field(k, on and (not mirror or k == "layout"))
    if p.classic:
        args["classic"] = True
    if mirror:
        p.pattern_note.setText(
            "Reflect the selected detail across the plane. The original stays on the body."
        )
        return {k: args[k] for k in ("target", "face", "classic") if k in args} | {
            "layout": "Mirror",
            "plane": p.value("plane"),
        }
    for k in p.pattern_options:
        if k == "targets" or not visible.get(k, True):
            continue
        value = p.value(k)
        if value != OPTIONS.get(k, 0) or k in ("layout", "angle", "span", "sweep_angle"):
            args[k] = value
    if not visible["pitch"]:
        args.pop("pitch", None)
    notes = [
        "The seed is instance 1. Skip by number. Each adjustment uses number, X, Y, Z and rotation in degrees."
    ]
    if p.classic:
        notes = [
            "Includes the original detail. Omit or restore copies by station number. Renew Feature enables additional layouts."
        ]
    if axial:
        notes.append(
            "Count is per ring. Ring pitch is measured parallel to the axis. Taper changes the radius at each ring. Stagger shifts alternate rings by half an angle."
        )
    if linear:
        notes.append(
            "Count includes the seed. Symmetric rows use odd counts and alternate + and −. Numbering runs across each row before the next."
        )
    if polygon:
        notes.append("Count gives the number of sides. Each side starts at its own vertex.")
    if along:
        notes.append(
            "Distances follow arc length from the first point. Follow rotates in the path plane. Set its normal as the axis."
        )
    if angle and not p.classic:
        notes.append("Fill spaces stations around a full circle. Span includes the last station.")
    p.pattern_note.setText("\n".join(notes))
    return args


def take(p, uid):
    if p.kind in details.COMMANDS and details.take(p, uid):
        return True
    if p.active == "targets" and p.pattern_group:
        p.fields["targets"].add(uid.partition(":")[0])
        return True
    if p.kind in FEATURES and p.active == "target":
        ref = uid.partition(":")[0]
        if p.set_value("target", ref):
            rec = p.entries.get(ref, {})
            before = rec.get("args", {}).get("target", "")
            if p.kind == "pattern" or rec.get("op") in ("hole", "threaded_hole"):
                p.set_value("base", before)
            return True
    return False


def dimensions(p, args, dims, v, model, uid):
    if p.kind in MIRRORS or args.get("layout") == "Mirror":
        return
    from core.cad_values import center, bounds

    origin = tuple(center(bounds(model.shapes[uid])))
    for key in ("pitch", "angle"):
        if not p.form.isRowVisible(p.fields[key]):
            dims.pop(key, None)
    for k, x, y in (
        ("span", 88, -55),
        ("sweep_angle", 88, -55),
        ("pitch2", -96, 54),
        ("span2", -96, 54),
        ("radial_pitch", 98, 57),
        ("rise", 98, 57),
        ("taper", -112, -54),
    ):
        if k in p.fields and p.form.isRowVisible(p.fields[k]):
            dims.setdefault(k, (origin, origin, x, y))
