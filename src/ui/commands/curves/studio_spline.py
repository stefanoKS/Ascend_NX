"""Studio Spline tools integrated into the same Modeling task and 3D view."""

from math import isfinite

import Part
from PySide6.QtCore import QPointF

from core.geometry_datums import edge_by_token
from core.units import UNITS
from modeling.curves import parameter
from modeling.curve.studio_spline import METHODS, MATCHES, SPACING, condition, positions, links
from ui.editor import row, button, label
from ui.selection.selection_art import decorate_button, decorate_spline
from modeling.curve.snap_points import curve_links
from .curve_context import studio
from .spline_snap_bar import drawing, point_step
from .spline_points import Rows, Grips, number, edit_rows, append_point, insert_at


END_CHOICES = (("Free", "None"), ("Direction", "Direction")) + tuple(
    (kind, f"G{order} · {kind}" if order < 3 else "G3 · Flow") for order, kind in enumerate(MATCHES)
)
END_FIELDS = (
    ("start_condition", "axis", "source", "contact", "influence", "reverse"),
    ("end_condition", "axis2", "second", "contact2", "end_influence", "reverse_second"),
)


def _arm_edge(p, key):
    p.active = key
    p.spline_pick = key
    p.spline_cursor = None
    p.add_points.setChecked(False)
    p.window.set_filter("edge")
    p.window.display()
    p.window.prompt.setText("Pick near the desired end of an open curve or edge.")


def _choose_mode(p, mode, source):
    if p.value(mode) in MATCHES and not p.value(source):
        _arm_edge(p, source)
    elif p.spline_pick == source:
        p.spline_pick = ""
        p.window.set_filter(p.original_filter)
        p.add_points.setChecked(p.fields["points"].rowCount() < 2)


def _ends(p, body, token):
    edge = edge_by_token(p.d.active.shapes[body], token)
    if edge.isClosed():
        raise ValueError("Select an open curve for the end connection")
    return [edge.valueAt(parameter(edge, station)) for station in (0, edge.Length)]


def _support_selected(p, key, pos=None):
    """Let a support provide a real first or last point, even with an empty table."""
    last = key == "second"
    contact = "contact2" if last else "contact"
    body = p.value(key)
    if not body:
        return
    uid, token = p.curve_supports.get(key, ("", ""))
    ends = _ends(p, body, token if uid == body else "")
    if pos is not None:
        a, b = [(p.window.view.project(tuple(pt)) - QPointF(pos)).manhattanLength() for pt in ends]
        if abs(a - b) >= 1:
            p.set_value(contact, "Start" if a < b else "End")
    table = p.fields["points"]
    rows = table.records()
    if not rows or len(rows) == 1 and key != p.single_anchor and (last or p.spline_end_locked):
        base = p.d.active.frames[p.value("frame")]
        pt = ends[p.value(contact) == "End"]
        xyz = [number(n, p.d.units) for n in base.local_point(tuple(pt))]
        i = len(rows) if last else 0
        rows.insert(i, (xyz, 1, ""))
        table.fill(rows, i)
    p.single_anchor = key if table.rowCount() == 1 else ""
    p.spline_pick = ""
    p.window.set_filter(p.original_filter)
    p.add_points.setChecked(table.rowCount() < 2)
    if p.add_points.isChecked():
        _toggle(p)


def _connect(p, key, pos=None):
    try:
        _support_selected(p, key, pos)
    except (KeyError, ValueError, IndexError, RuntimeError, Part.OCCError) as exc:
        p.window.prompt.setText(str(exc))


def _link(p, ref):
    if not ref:
        p.window.prompt.setText("Choose a point datum first.")
        return
    table = p.fields["points"]
    rows = table.records()
    i = table.currentRow()
    if i < 0 or p.add_points.isChecked():
        i = append_point(p, [0, 0, 0], ref)
    else:
        rows[i] = (*rows[i][:2], ref)
        table.fill(rows, i)
    p.window.prompt.setText("Linked row " + str(i + 1) + " to " + p.window.title_for(ref))


def _toggle(p):
    if p.add_points.isChecked():
        p.spline_pick = ""
        p.active = "points"
        if getattr(p, "input_rows", None):
            p.input_rows.update()
        p.window.filters.restore(getattr(p, "starting_types", None))
        p.grips.bar.sync()
        p.window.prompt.setText(
            "Click to append points. Click the selection row again to finish placing."
        )
    else:
        p.window.prompt.setText("Drag a point or edit the coordinates in the table.")


def mount(p):
    p.opening_height = 620
    from .curve_inputs import _support

    # Keep legacy defaults for API callers. A newly opened task always starts
    # empty. Re-editing uses every saved point, reference and expression.
    data = p.curve_values if p.uid else dict(p.curve_values, points=[])
    if not p.uid:
        selected = p.window.view.selected
        if selected and selected in dict(p.window.frame_options("point", None)):
            data.update(points=[[0, 0, 0]], point_refs=[selected], point_rows=[1])
        p.active = "points"
    p.spline_pick = ""
    p.spline_cursor = None
    p.spline_end_locked = False
    p.single_anchor = ""
    p.curve_context = lambda menu, pos: studio(p, menu, pos)
    dark = p.window.tabs.dark
    methods = p.field("method", data.get("method", METHODS[0]), METHODS, text="Type")
    decorate_spline(methods, dark)
    refs = links(data) | curve_links(data)
    weights = data.get("weights", [1] * len(data["points"]))
    table = Rows([(xyz, weights[i], refs.get(i, "")) for i, xyz in enumerate(data["points"])])
    p.fields["points"] = table
    p.initial["points"] = data["points"]
    table.setObjectName("field_points")
    p.form.addRow(table)
    table.changed.connect(p.input_changed)

    p.add_points = button("Specify Points", lambda: _toggle(p))
    decorate_button(p.add_points, "spline_place", dark)
    p.add_points.setCheckable(True)
    p.add_points.setChecked(not p.uid)
    table.replaced.connect(lambda: p.add_points.setChecked(not table.rowCount()))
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
    for key, art in (("insert","point"), ("delete","remove"), ("unlink","spline_release")):
        decorate_button(tools[key], art, dark)
    tools["up"].setToolTip("Move selected row up")
    tools["down"].setToolTip("Move selected row down")
    p.point_step = point_step(p, table)
    actions = row(tools["insert"], tools["delete"], tools["up"], tools["down"])
    p.form.addRow(actions)
    p.point_step.details.toggled.connect(lambda shown: p.form.setRowVisible(actions, shown))

    for last, (mode, axis, source, *rest) in enumerate(END_FIELDS):
        choice = p.field(mode, condition(data, last), END_CHOICES, text="End" if last else "Start")
        decorate_spline(choice, dark)
        choice.setToolTip("Free or axis direction. G0 matches position, G1 adds tangency, "
                          "G2 adds curvature and G3 adds its rate of change.")
        choice.activated.connect(lambda _, m=mode, s=source: _choose_mode(p, m, s))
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
        p.field(axis, data.get(axis, ""), axes, text=title + " direction")
        curve = p.field(source, data.get(source, ""), curves, text=title + " curve")
        curve.activated.connect(lambda _, key=source: _connect(p, key))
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

    p.field("degree", data.get("degree", 0 if p.uid else 5), text="Degree").setToolTip(
        "Enter 0 for automatic degree or 1 through 12."
    )
    p.field("single_segment", data.get("single_segment", False), text="Single segment")
    p.field("closed", data["closed"], text="Closed")
    spacing = p.field("spacing_rule", data.get("spacing_rule", SPACING[0]), SPACING, text="Spacing")
    decorate_spline(spacing, dark)

    p.field("frame", data["frame"], p.options("frame"), text="Frame")
    p.field("draw_plane", "View", ("View", "XY", "YZ", "ZX"), text="Place on")
    p.field("level", 0, text="Offset")
    p.field("movement", "View", ("View", "XY", "YZ", "ZX", "X", "Y", "Z"), text="Drag")
    p.field(
        "link_point",
        "",
        [("", "Choose a point")] + p.window.frame_options("point", p.uid),
        text="Datum",
    )
    p.form.addRow(tools["clear"])
    p.link_row = button("Link row", lambda: _link(p, p.value("link_point")))
    p.form.addRow(row(p.link_row, tools["unlink"]))
    p.form.addRow(
        label(
            "Click a row or drag a numbered point. Squares follow references. Double-click a cell for a coordinate or expression."
        )
    )
    p.field("snap_associative", True, text="Associative").setToolTip(
        "Link new snap points to geometry. Release a row to edit its coordinates."
    )
    p.field("polygon", True, text="Show point polygon")
    p.field("net", False, text="Show spline poles")
    p.field("comb", False, text="Show curvature comb")

    p.spline_hint = label("")
    p.form.addRow(p.spline_hint)
    p.form.split_sections([
        (p.point_step, "Point Location", True),
        (p.fields["start_condition"], "Constraints", True),
        (p.fields["degree"], "Parameterization", True),
        (p.fields["frame"], "Drawing Plane", True),
        (p.fields["movement"], "Movement", True),
        (p.fields["snap_associative"], "Settings", True),
    ], p.spline_hint)
    p.grips = Grips(p)
    p.point_row_changed = p.grips.bar.sync
    p.add_points.toggled.connect(p.grips.bar.sync)


def dispose(p):
    if getattr(p, "grips", None):
        p.point_row_changed = None
        p.grips.dispose()
        p.grips = None


def _update(p, args, frames, q, edge=None):
    table = p.fields["points"]
    pts = positions(args, q, frames, edge, shapes=p.d.active.shapes)
    # Even before the second point can produce a preview, changing the contact
    # in the dialog must move the one locked grip to the selected endpoint.
    if len(pts) == 1 and p.single_anchor and not table.refs[0]:
        for mode, axis, source, contact, *_ in END_FIELDS:
            if source == p.single_anchor and args.get(mode) in MATCHES and args.get(source):
                ends = _ends(p, args[source], args.get(source + "_key", ""))
                pts[0] = ends[args[contact] == "End"]
    p.grips.xyz = [tuple(pt) for pt in pts]
    base = frames[args["frame"]]
    for i in table.locked:
        if table.refs[i] or edge is not None or len(pts) == 1 and p.single_anchor:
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
    if (not poles and not closed and str(args["degree"]).strip() != "0"
            and p.curve_values.get("balanced_knots", not p.uid)):
        args["balanced_knots"] = True
    if poles:
        args["weights"] = [r[1] for r in table.records()]
    linked = [(i, k) for i, k in enumerate(table.refs) if k and isinstance(k, str)]
    locked = {i for i, k in enumerate(table.refs) if k}
    snaps = [dict(link, row=i+1) for i, link in enumerate(table.refs) if isinstance(link, dict)]
    if snaps:
        args["curve_snaps"] = snaps
    if linked:
        args["point_refs"] = [k for i, k in linked]
        args["point_rows"] = [i + 1 for i, k in linked]

    def show(k, yes):
        p.show_field(k, yes)
        if yes:
            args[k] = p.value(k)

    if table.rowCount() != 1:
        p.single_anchor = ""
    p.grips.constraints = {}
    for last, (mode, axis, source, contact, scale, reverse) in enumerate(END_FIELDS):
        show(mode, not poles and not closed)
        kind = args.get(mode, "Free")
        match = kind in MATCHES
        show(axis, kind == "Direction")
        show(source, match)
        p.form.setRowVisible(p.curve_buttons[source], match)
        show(contact, match)
        show(scale, kind not in ("Free", "Position"))
        show(reverse, kind not in ("Free", "Position"))
        if p.single_anchor == source and not (match and args.get(source)):
            p.single_anchor = ""
        if p.spline_pick == source and not match:
            p.spline_pick = ""
            p.window.set_filter(p.original_filter)
            p.add_points.setChecked(table.rowCount() < 2)
        if last:
            p.spline_end_locked = match and bool(args.get(source))
        if match and args.get(source):
            if len(table.refs):
                index = len(table.refs) - 1 if last else 0
                locked.add(index)
                p.grips.constraints[index] = "G" + str(MATCHES.index(kind))
            uid, token = p.curve_supports.get(source, ("", ""))
            if token and args[source] == uid:
                args[source + "_key"] = token
    table.protect(locked)
    p.grips.bar.sync()
    p.grips.samples = []
    p.grips.poles = []
    p.grips.xyz = []
    p.grips.update()
    _update(p, args, p.d.active.frames, p.d.result.quantities)
    p.spline_hint.setText(
        "Weights pull the curve toward each pole. A periodic definition joins the first and last spans."
        if poles
        else "Select a start or end condition to match a curve. Scale adjusts tangent strength."
    )
    if table.rowCount() < 2:
        if p.spline_pick:
            raise ValueError("Pick near the desired end of a curve or edge.")
        raise ValueError("Click in the view or link a datum to add the "
                         + ("next point." if table.rowCount() else "first point."))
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
        key = p.spline_pick or p.active
        if key not in sources:
            key = next((k for k in sources if not p.value(k)), sources[0])
        try:
            body, token = _pick_key(p, uid)
            _ends(p, body, token)
            _support(p, key, body, token)
            _connect(p, key, p.spline_cursor)
        except (KeyError, RuntimeError, ValueError, AttributeError, Part.OCCError) as exc:
            p.window.prompt.setText(str(exc))
        finally:
            p.spline_cursor = None
    return True


def place(p, pos):
    if not drawing(p):
        p.spline_cursor = pos if p.spline_pick else None
        return False
    insert_at(p, pos)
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
