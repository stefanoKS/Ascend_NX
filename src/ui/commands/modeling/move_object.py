"""Move and copy features with the same local handles as the datum controls."""

from math import degrees
from PySide6.QtCore import QSignalBlocker
from core.design import index
from core.feature_groups import expand
from core.frames import add, mul
from core.units import UNITS
from detailing.move_object import COLUMNS, DEFAULTS, DELTAS, METHODS, PIVOTS, SEPARATE, compute
from ui.editor import button, row, label
from ui.viewport.manipulator import Handle
from ui.parameters.placement import PlacementControls
from ui.selection.selections import ObjectList

HELP = {
    "Dynamic": "Drag or click the triad on the object. Local moves are applied in order after any XYZ values.",
    "Delta XYZ": "Translate along the axes of the selected frame. The orientation stays fixed.",
    "Distance": "Translate along the selected axis.",
    "Angle": "Rotate around the selected axis. Positive angles follow the right-hand rule.",
    "Distance and angle": "Turn around an axis and advance along it in the same step.",
    "Point to point": "Apply the displacement between two points to every object.",
    "Between points": "Measure the distance between two points, add the allowance and translate along an axis.",
    "Rotate by three points": "Choose the center, then two points. Turn the first ray toward the second without changing the radius.",
    "Align axes": "Move the first axis origin onto the second and align their directions by the shortest rotation.",
    "CSYS to CSYS": "Map the source frame onto the destination. Offsets use the destination axes.",
    "Radial distance": "Move outward from the axis. Use a point or the selection center to define the radial direction.",
    "Along curve": "Use two fractions of arc length. Follow tangent turns the object by the shortest angle between the tangents. Roll adds rotation about the final tangent.",
    "Fixed": "These transforms were captured when the move was saved. Switch methods to define new placement references.",
}


def _members(p, selection):
    groups = index(p.d.design[p.d.target].get("groups", []))
    leaves = expand(groups, [k.partition(":")[0] for k in selection])
    return list(
        dict.fromkeys(
            k for k in leaves if k in p.move_options and (k in p.d.active.outputs or k in selection)
        )
    )


def split(p, preset):
    d, p.args = {**DEFAULTS, **p.args}, {}
    p.move_options = {
        f: p.window.title_for(f)
        for f in reversed(p.eligible)
        if f in p.d.active.shapes and f not in p.d.active.facets
    }
    if p.uid:
        if "method" not in p.original.get("args", {}):
            d["method"] = "CSYS to CSYS"
    else:
        selected = _members(p, p.window.selected_ids())
        if selected:
            d["target"], d["targets"] = selected[0], selected[1:]
        elif not d.get("target"):
            d["target"] = next((u for u in p.move_options if u in p.d.active.outputs), "")
        if preset == "Copy":
            d["copy"] = True
        if preset in METHODS:
            d["method"] = preset
    p.move_data = d


def arm(p, key):
    p.active = key
    if key:
        p.window.set_filter("all")
        p.window.prompt.setText(
            "Select objects or feature groups"
            if key == "targets"
            else "Select geometry in the Work Part"
        )


def mount(p):
    d = p.move_data
    p.form.setVerticalSpacing(5)
    p.setFixedWidth(376)
    p.field(
        "target", d["target"], [("", "Select an object"), *p.move_options.items()], text="Object"
    )
    p.more = button("More objects", lambda: more(p))
    p.form.addRow(row(button("Pick object", lambda: arm(p, "target")), p.more))
    p.multi = bool(d["targets"])
    p.field(
        "targets",
        d["targets"],
        widget=ObjectList(list(p.move_options.items()), d["targets"]),
        text="Also move",
    )
    methods = METHODS + (("Fixed",) if "transforms" in d else ())
    p.field("method", d["method"], methods, text="Motion")
    p.hint = label("")
    p.form.addRow(p.hint)
    p.placement = PlacementControls(p)
    p.placement.history = [[step] for step in d["motions"]]
    p.placement.describe()
    p.form.addRow(p.placement)
    p.field("pivot", d["pivot"], PIVOTS, text="Pivot")
    for key, caption, kind in (
        ("frame", "From CSYS", "csys"),
        ("destination", "To CSYS", "csys"),
        ("axis", "Axis", "axis"),
        ("axis2", "To axis", "axis"),
        ("origin", "Center", "point"),
        ("start_ref", "From point", "point"),
        ("end_ref", "To point", "point"),
    ):
        choices = p.window.frame_options(kind, p.uid)
        if kind == "point":
            choices.insert(0, ("", "Select point"))
        p.field(key, d[key], choices, text=caption)
    p.field("path", d["path"], p.options("path"), text="Guide curve")
    p.field("path_start", d["path_start"], text="Start fraction")
    p.field("path_end", d["path_end"], text="End fraction")
    p.field("follow", d["follow"], text="Follow tangent")
    p.field("distance", d["distance"], text="Distance")
    p.field("angle", d["angle"], text="Angle")
    p.field("reverse", d["reverse"], text="Reverse motion")
    for k in DELTAS:
        p.field(k, d[k], text=("Δ" + k.upper() if len(k) == 1 else "Rotate " + k[1].upper()))
    p.field("copy", d["copy"], text="Copy objects")
    p.field("count", d.get("count", 1), text="Copies")
    p.field("distribution", d["distribution"], ("Repeat", "Divide span"), text="Spacing")
    p.field("associative", d["method"] != "Fixed", text="Keep placement references").setToolTip(
        "Clear to keep the evaluated transforms without references to positioning planes, axes or expressions. The moved shapes stay linked."
    )
    p.show_path = button("Show center trace", lambda: None)
    p.show_path.setCheckable(True)
    p.show_path.toggled.connect(p.input_changed)
    p.form.addRow(p.show_path)
    p.active = "target"


def more(p):
    p.multi = not p.multi or bool(p.value("targets"))
    arm(p, "targets" if p.multi else "target")
    p.refresh()


def take(p, uid):
    key = p.active
    if key in (
        "origin",
        "start_ref",
        "end_ref",
        "axis",
        "axis2",
        "frame",
        "destination",
        "path",
    ) and p.form.isRowVisible(p.fields[key]):
        if p.set_value(key, uid):
            if key in ("origin", "start_ref", "axis", "frame"):
                next_key = dict(
                    origin="start_ref", start_ref="end_ref", axis="axis2", frame="destination"
                )[key]
                if p.form.isRowVisible(p.fields[next_key]):
                    p.active = next_key
            return True
    ids = _members(p, [uid.partition(":")[0]])
    if not ids:
        p.window.prompt.setText("Choose a matching datum or local shape")
        return False
    if key == "targets":
        p.multi = True
        for extra in ids:
            if extra != p.value("target"):
                p.fields["targets"].add(extra)
    else:
        p.multi = len(ids) > 1 or p.multi
        p.set_value("target", ids[0])
        if len(ids) > 1:
            p.set_value("targets", ids[1:])
    return True


def arguments(p):
    m = p.value("method")
    if getattr(p, "move_method", m) != m:
        if m == "Along curve" and p.value("angle") == DEFAULTS["angle"]:
            with QSignalBlocker(p.fields["angle"]):
                p.set_value("angle", 0)
        if m == "Between points" and p.value("distance") == DEFAULTS["distance"]:
            with QSignalBlocker(p.fields["distance"]):
                p.set_value("distance", 0)
    p.move_method = m
    fields = list(COLUMNS.get(m, ()))
    if "pivot" in fields and p.value("pivot") == "Point":
        fields.append("origin")
    if "motions" in fields:
        fields.remove("motions")
    p.show_field("targets", p.multi or bool(p.value("targets")))
    p.more.setText("Pick more" if p.multi else "More objects")
    p.placement.setVisible(m == "Dynamic")
    p.hint.setText(HELP[m])
    for name in (
        "pivot",
        "origin",
        "start_ref",
        "end_ref",
        "axis",
        "axis2",
        "frame",
        "destination",
        "path",
        "path_start",
        "path_end",
        "follow",
        "distance",
        "angle",
        "reverse",
        *DELTAS,
    ):
        p.show_field(name, name in fields)
    for name, caption in (
        ("frame", "From CSYS" if m == "CSYS to CSYS" else "Axes"),
        ("angle", "Roll" if m == "Along curve" else "Angle"),
        ("distance", "Allowance" if m == "Between points" else "Distance"),
    ):
        p.form.labelForField(p.fields[name]).setText(caption)
    copying = p.value("copy")
    p.show_field("copy", m != "Fixed")
    p.show_field("associative", m != "Fixed")
    p.show_field("count", m != "Fixed" and copying)
    p.show_field("distribution", copying and m in SEPARATE and m != "Along curve")
    args = {k: p.value(k) for k in ("target", "targets", "method", "copy", *fields)}
    if m == "Fixed":
        args["transforms"] = p.move_data["transforms"]
        return args
    if m == "Dynamic":
        args["motions"] = p.placement.motions()
    if copying:
        args["count"] = p.value("count")
        if m in SEPARATE:
            args["distribution"] = p.value("distribution") if m != "Along curve" else "Divide span"
    if not p.value("associative"):
        args["associative"] = False
    return args


def bind(p, args, model, dims, view, c, q):
    r = compute(args, q, model.frames, model.shapes)
    method = args["method"]
    view.triad = None
    view.motion_trace = None
    p.move_count = len(r.sources), len(r.placements)
    if p.show_path.isChecked():
        from ui.commands.assembly.articulation import PointTrace

        t = PointTrace()
        t.points = dict(enumerate(r.trace()))
        t.index = len(t.points) - 1
        view.motion_trace = t
    if method == "Dynamic" and p.placement.automatic.isChecked():
        p.placement.triad.bind(r.first, c.uid)
        view.triad = p.placement.triad
    if not p.show_dims.isChecked():
        return
    dims.clear()
    sign = -1 if args.get("reverse") else 1
    visible = COLUMNS.get(method, ())
    p.move_drag = None
    if "distance" in visible:
        a = model.frames[args["axis"]]
        value = q.read(args["distance"], "length")
        if method == "Radial distance":
            anchor = (
                model.frames[args["origin"]].o
                if args.get("origin")
                else (r.center if args["pivot"] == "Object center" else (0, 0, 0))
            )
            from core.frames import along, dot, sub

            delta = sub(anchor, a.o)
            direction = along(r.center, sub(delta, mul(a.z, dot(delta, a.z))))
        else:
            from core.frames import Frame

            direction = Frame(r.center, a.x, a.y, a.z)
        view.handle = Handle("translate", direction, value, sign < 0)
        dims["distance"] = (r.center, add(r.center, mul(direction.z, value * sign)), 78, -62)
        p.move_drag = "distance"
    if "angle" in visible:
        if method == "Angle":
            axis = model.frames[args["axis"]]
            view.handle = Handle("rotate", axis, q.read(args["angle"], "angle"), sign < 0)
            p.move_drag = "angle"
        dims["angle"] = (r.center, r.first.o, 87, 36)
    if "x" in visible:
        base = model.frames[args["destination"]] if method == "CSYS to CSYS" else r.base
        start = base.o
        for key, axis, pair in zip(
            "xyz", (base.x, base.y, base.z), ((95, 52), (-98, -48), (97, -68))
        ):
            end = add(start, mul(axis, q.read(args[key], "length")))
            dims[key] = (start, end, *pair)
            start = end
    if "count" in args:
        dims["count"] = (r.trace()[-1], r.trace()[-1], -94, 67)
    view.update()


def adjust(p, value):
    from ui.parameters.dimension_inputs import set_number

    key = getattr(p, "move_drag", None)
    if key:
        set_number(p, key, degrees(value) if key == "angle" else value / UNITS[p.d.units][0])


def status(p):
    num, count = p.move_count
    result = f"{num} object{'s' if num > 1 else ''}"
    if p.value("copy"):
        result += f"   ·   {num * count} copies"
    else:
        result += "   ·   Move original"
    return result


def invalid(p):
    # A zero-distance copy is invalid, but the user still needs a handle
    # to drag a first copy away from the original.
    v = p.window.view
    v.motion_trace = None
    if (
        (p.d.owner, p.d.revision, p.d.work) != p.epoch
        or p.value("method") != "Dynamic"
        or not p.placement.automatic.isChecked()
    ):
        return
    try:
        fields = {
            "target": p.value("target"),
            "targets": p.value("targets"),
            "frame": p.value("frame"),
            "pivot": p.value("pivot"),
            "origin": p.value("origin"),
        }
        r = compute(fields, p.d.result.quantities, p.d.active.frames, p.d.active.shapes)
        p.placement.triad.bind(r.base, p.uid)
        v.triad = p.placement.triad
        v.update()
    except (ValueError, RuntimeError, KeyError):
        return


def dispose(p):
    p.placement.dispose_entry()
    p.window.view.motion_trace = None
    p.window.view.triad = None
