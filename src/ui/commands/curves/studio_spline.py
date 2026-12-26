"""Studio Spline tools integrated into the same Modeling task and 3D view."""

from math import isfinite

import Part

from core.units import UNITS
from modeling.curve.studio_spline import METHODS, ENDS, SPACING, condition, positions, links
from ui.editor import row, button, label
from .spline_points import Rows, Grips, number, edit_rows, insert_at


END_FIELDS = (
    ("start_condition", "axis", "source", "contact", "influence", "reverse"),
    ("end_condition", "axis2", "second", "contact2", "end_influence", "reverse_second"),
)


def _arm_edge(p, key):
    p.active = key
    p.add_points.setChecked(False)
    p.window.set_filter("edge")
    p.window.display()
    p.window.prompt.setText("Choose one open curve or edge to match.")


def _link(p, ref):
    if not ref:
        p.window.prompt.setText("Choose a point datum first.")
        return
    table = p.fields["points"]
    rows = table.records()
    i = table.currentRow()
    if i < 0 or p.add_points.isChecked():
        rows.append(([0, 0, 0], 1, ref))
        i = len(rows) - 1
    else:
        rows[i] = (*rows[i][:2], ref)
    table.fill(rows, i)
    p.window.prompt.setText("Linked row " + str(i + 1) + " to " + p.window.title_for(ref))


def _toggle(p):
    if p.add_points.isChecked():
        p.window.prompt.setText(
            "Click to append points. Toggle Add in view again to finish placing."
        )
    else:
        p.window.prompt.setText("Drag a point or edit the coordinates in the table.")


def mount(p):
    from .curve_inputs import _support

    data = p.curve_values
    p.field("method", data.get("method", METHODS[0]), METHODS, text="Definition")
    p.field("frame", data["frame"], p.options("frame"), text="Frame")
    p.field("degree", data.get("degree", 0), text="Degree").setToolTip(
        "Enter 0 for automatic degree or 1 through 12."
    )
    p.field("single_segment", data.get("single_segment", False), text="Single segment")
    p.field("closed", data["closed"], text="Periodic")
    p.field("spacing_rule", data.get("spacing_rule", SPACING[0]), SPACING, text="Spacing")
    refs = links(data)
    weights = data.get("weights", [1] * len(data["points"]))
    table = Rows([(xyz, weights[i], refs.get(i, "")) for i, xyz in enumerate(data["points"])])
    p.fields["points"] = table
    p.initial["points"] = data["points"]
    table.setObjectName("field_points")
    p.form.addRow(table)
    table.changed.connect(p.input_changed)

    p.add_points = button("Add in view", lambda: _toggle(p))
    p.add_points.setCheckable(True)
    p.spline_tools = {}
    for op, name in (
        ("clear", "New path"),
        ("insert", "Insert"),
        ("delete", "Remove"),
        ("up", "↑"),
        ("down", "↓"),
        ("unlink", "Release"),
    ):
        p.spline_tools[op] = button(name, lambda op=op: edit_rows(p, op))
    tools = p.spline_tools
    tools["up"].setToolTip("Move selected row up")
    tools["down"].setToolTip("Move selected row down")
    p.form.addRow(row(p.add_points, tools["clear"]))
    p.form.addRow(row(tools["insert"], tools["delete"], tools["up"], tools["down"]))
    p.field("draw_plane", "XY", ("XY", "YZ", "ZX", "View"), text="Place on")
    p.field("level", 0, text="Offset")
    p.field("movement", "View", ("View", "XY", "YZ", "ZX", "X", "Y", "Z"), text="Drag")
    p.field(
        "link_point",
        "",
        [("", "Choose a point")] + p.window.frame_options("point", p.uid),
        text="Datum",
    )
    p.link_row = button("Link row", lambda: _link(p, p.value("link_point")))
    p.form.addRow(row(p.link_row, tools["unlink"]))
    p.form.addRow(
        label(
            "Click a row or drag a numbered point. Squares follow references. Double-click a cell for a coordinate or expression."
        )
    )
    p.field("polygon", True, text="Show point polygon")
    p.field("net", False, text="Show spline poles")
    p.field("comb", False, text="Show curvature comb")

    axes = [("", "Choose an axis")] + p.window.frame_options("axis", p.uid)
    curves = [("", "Select curve or edge")] + [
        (k, p.entries[k]["name"])
        for k in reversed(p.eligible)
        if k in p.d.active.shapes
        and len(p.d.active.shapes[k].Edges) == 1
        and not p.d.active.shapes[k].Faces
    ]
    for last, (mode, axis, source, contact, scale, reverse) in enumerate(END_FIELDS):
        title = "End" if last else "Start"
        p.field(mode, condition(data, last), ENDS, text=title)
        p.field(axis, data.get(axis, ""), axes, text="Direction")
        p.field(source, data.get(source, ""), curves, text="Curve")
        if data.get(source) and data.get(source + "_key"):
            _support(p, source, data[source], data[source + "_key"])
        pick = button("Pick " + title.lower() + " edge", lambda key=source: _arm_edge(p, key))
        p.curve_buttons[source] = pick
        p.form.addRow(pick)
        p.field(
            contact,
            data.get(contact, "Start" if last else "End"),
            ("Start", "End"),
            text="Connect to",
        )
        p.field(reverse, data.get(reverse, False), text="Reverse " + title.lower() + " tangent")
        p.field(scale, data.get(scale, 1), text="Scale")
    p.spline_hint = label("")
    p.form.addRow(p.spline_hint)
    p.grips = Grips(p)


def dispose(p):
    if getattr(p, "grips", None):
        p.grips.dispose()
        p.grips = None


def _update(p, args, frames, q, edge=None):
    table = p.fields["points"]
    pts = positions(args, q, frames, edge)
    p.grips.xyz = [tuple(pt) for pt in pts]
    base = frames[args["frame"]]
    for i in table.locked:
        if table.refs[i] or edge is not None:
            table.update_xyz(
                i, [number(x, p.d.units) for x in base.local_point(tuple(pts[i]))], False
            )
    p.grips.update()


def arguments(p):
    table = p.fields["points"]
    p.show_dims.setText("Edit scales in view")
    keys = ["method", "frame", "closed", "degree", "points"]
    closed = p.value("closed")
    poles = p.value("method") == "By poles"
    table.setColumnHidden(3, not poles)
    p.show_field("spacing_rule", not poles)
    p.show_field("single_segment", not closed)
    p.show_field("net", not poles)
    if not closed:
        keys.append("single_segment")
    if not poles:
        keys.append("spacing_rule")
    args = {k: p.value(k) for k in keys}
    if poles:
        args["weights"] = [r[1] for r in table.records()]
    linked = [(i, k) for i, k in enumerate(table.refs) if k]
    locked = {i for i, _ in linked}
    if linked:
        args["point_refs"] = [k for i, k in linked]
        args["point_rows"] = [i + 1 for i, k in linked]

    def show(k, yes):
        p.show_field(k, yes)
        if yes:
            args[k] = p.value(k)

    for last, (mode, axis, source, contact, scale, reverse) in enumerate(END_FIELDS):
        show(mode, not poles and not closed)
        kind = args.get(mode, "Free")
        match = kind in ("Tangent", "Curvature")
        show(axis, kind == "Direction")
        show(source, match)
        p.form.setRowVisible(p.curve_buttons[source], match)
        show(contact, match)
        show(scale, kind != "Free")
        show(reverse, kind != "Free")
        if match and len(table.refs):
            locked.add(len(table.refs) - 1 if last else 0)
            uid, token = p.curve_supports.get(source, ("", ""))
            if token and args[source] == uid:
                args[source + "_key"] = token
    table.protect(locked)
    p.grips.samples = []
    p.grips.poles = []
    p.grips.xyz = []
    p.grips.update()
    _update(p, args, p.d.active.frames, p.d.result.quantities)
    p.spline_hint.setText(
        "Weights pull the curve toward each pole. A periodic definition joins the first and last spans."
        if poles
        else "Direction follows an axis. Tangent and Curvature position the end on a neighboring curve. Scale adjusts tangent strength."
    )
    return args


def take(p, uid):
    from .curve_inputs import _pick_key, _support

    if (
        p.active in ("frame", "axis", "axis2", "link_point")
        and p.form.isRowVisible(p.fields[p.active])
        and p.set_value(p.active, uid)
    ):
        return True
    if p.set_value("link_point", uid):
        _link(p, uid)
        return True
    if p.set_value("frame", uid):
        return True
    for mode, axis, *_ in END_FIELDS:
        if (
            p.form.isRowVisible(p.fields[mode])
            and not p.value(axis)
            and p.fields[axis].findData(uid) >= 0
        ):
            p.set_value(mode, "Direction")
            p.set_value(axis, uid)
            return True
    sources = [name for _, _, name, *_ in END_FIELDS if p.form.isRowVisible(p.fields[name])]
    if sources:
        key = (
            p.active
            if p.active in sources
            else next((k for k in sources if not p.value(k)), sources[0])
        )
        try:
            _support(p, key, *_pick_key(p, uid))
        except (KeyError, RuntimeError, ValueError, AttributeError) as exc:
            p.window.prompt.setText(str(exc))
    return True


def place(p, pos):
    if not p.add_points.isChecked():
        return False
    try:
        insert_at(p, pos)
        p.window.prompt.setText("Point added. Click again to add more or drag a point.")
    except (ValueError, KeyError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def dimensions(p, args, dims, model, uid):
    from modeling.curves import endpoint

    dims.clear()
    e = model.shapes[uid].Edges[0]
    for last, key in enumerate(("influence", "end_influence")):
        if key in args:
            pos = tuple(endpoint(e, last)[0])
            dims[key] = (pos, pos, 95 if last else -95, -58)


def status(p, c):
    built = c.model.parts[p.d.target]
    edge = built.shapes[c.uid].Edges[0]
    curve = edge.Curve
    _update(p, p.proposed, built.frames, c.result.quantities, edge)
    if p.value("net") and p.value("method") == "Through points":
        p.grips.poles = [tuple(pt) for pt in curve.getPoles()]
    if p.value("comb"):
        a, b = edge.ParameterRange
        samples = []
        for i in range(49):
            u = a + (b - a) * i / 48
            try:
                point = edge.valueAt(u)
                k = edge.curvatureAt(u)
                if k > 1e-12 and isfinite(k):
                    curvature = (edge.centerOfCurvatureAt(u) - point) * (k * k)
                    samples.append((point, curvature))
            except (Part.OCCError, RuntimeError, ValueError, ArithmeticError):
                continue
        peak = max((v.Length for _, v in samples), default=0)
        if peak > 1e-12 and isfinite(peak):
            scale = 0.15 * edge.Length / peak
            p.grips.samples = [(tuple(pt), tuple(pt + v * scale)) for pt, v in samples]
    p.grips.update()
    units = p.d.units
    return f"Degree {curve.Degree} · {curve.NbPoles} poles · {edge.Length / UNITS[units][0]:.6g} {units}"
