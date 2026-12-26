"""Shared part-panel controls for analytic curves and associative picks."""

from math import degrees, pi

import Part
from PySide6.QtWidgets import QComboBox

from core.cad_values import location
from core.dimension_inputs import reference
from core.geometry_datums import edge_token, edge_by_token
from core.units import UNITS
from modeling.curve.curve_inputs import METHODS, OPERATIONS as ANALYTIC, EXTRA, LIMITS, POINT_LINES
from modeling.curves import endpoint
from ui.parameters.dimension_inputs import quantities
from ui.editor import button, label
from ui.commands.modeling.primitive_tasks import plane_point
from . import studio_spline


OPERATIONS = (*ANALYTIC, "studio_spline")
ENDS = ("Tangent at endpoint", "Normal at endpoint")
SUPPORTS = (*ENDS, "Tangent to circle", "Two tangents", "Common tangent", "Normal to curve")
PICKS = ("position", "start_ref", "origin", "end_ref")


def split(p):
    p.curve_values, p.args = p.args, {}
    p.pick_curve_point = ""
    p.curve_buttons = {}
    p.curve_keys = []
    p.curve_active = set()
    p.curve_order = []
    p.curve_supports = {}


def _pick_key(p, uid):
    body, _, detail = uid.partition(":")
    if body not in p.eligible or body not in p.d.active.shapes:
        raise ValueError("Pick an earlier curve or edge in the work part")
    shape = p.d.active.shapes[body]
    token = edge_token(shape, detail) if detail.startswith("Edge") else ""
    edge_by_token(shape, token)
    return body, token


def _support(p, key, body, token):
    box = p.fields[key]
    text = p.entries[body]["name"]
    if token:
        text += " · picked edge"
    p.curve_supports[key] = (body, token)
    index = box.findData(body)
    if index < 0:
        box.addItem(text, body)
    else:
        box.setItemText(index, text)
    if box.currentData() == body:
        p.input_changed()
    else:
        p.set_value(key, body)


def mount(p):
    if p.kind == "studio_spline":
        return studio_spline.mount(p)
    op = p.kind
    values = EXTRA | p.curve_values
    line = op == "curve_line"
    oval = op == "ellipse"
    values.setdefault("method", METHODS[op][0])
    values.setdefault("axis", "")
    values.setdefault("direction", "ABS.XY")
    values.setdefault("end_plane", "")
    values.setdefault("plane", "ABS.XY")
    point_options = [("", "Coordinates")] + p.window.frame_options("point", p.uid)
    plane_options = p.window.frame_options("plane", p.uid)
    axis_options = [("", "Choose axis")] + p.window.frame_options("axis", p.uid)
    if not p.uid:
        selected = p.window.view.selected
        if not line:
            try:
                values["plane"] = p.window.preselected_plane() or values["plane"]
            except ValueError:
                pass
        if selected and selected in dict(point_options):
            values["start_ref" if line else "position"] = selected
        if line and selected and selected in dict(axis_options):
            values.update(axis=selected, method="Along axis")

    def field(key, title, options=None):
        p.curve_keys.append(key)
        return p.field(key, values.get(key, ""), options, text=title)

    def place_button(key, title):
        pick = button(title, lambda: _arm(p, key))
        p.form.addRow(pick)
        p.curve_buttons[key] = pick

    field("method", "Definition", METHODS[op])
    if line:
        field("frame", "Coordinates", p.options("frame"))
        field("axis", "Reference axis", axis_options)
        field("direction", "Normal to", plane_options)
        field("angle", "Angle")
    else:
        field("plane", "Work plane", plane_options)
    if not oval:
        options = [("", "Select curve or edge")] + [
            (uid, p.entries[uid]["name"])
            for uid in reversed(p.eligible)
            if uid in p.d.active.shapes
            and not p.d.active.shapes[uid].Faces
            and len(p.d.active.shapes[uid].Edges) == 1
        ]
        for key, title in (("source", "First curve"), ("second", "Second curve")):
            field(key, title, options)
            old = values.get(key, "")
            token = values[key + "_key"]
            if old and token:
                _support(p, key, old, token)
            if not p.uid and p.window.view.selected and key == "source":
                try:
                    body, token = _pick_key(p, p.window.view.selected)
                    _support(p, key, body, token)
                except (KeyError, RuntimeError, ValueError, AttributeError):
                    pass
            place_button(key, "Pick " + title.lower() + " or edge")
        field("contact", "Join at", ("End", "Start"))
        field("other_side", "Other side of first curve")
        field("other_side2", "Other side of second curve")
        field("alternate", "Other intersection")
        if line:
            field("crossed", "Cross between centers")
        field("major_arc", "Long arc")

    if not line:
        field("position", "Center", point_options)
        place_button("position", "Place center")
    if not oval:
        field("start_ref", "Start point", point_options)
        place_button("start_ref", "Place start")
    for key in "xyz":
        field(key, key.upper())

    def intermediate():
        field("origin", "Minor point" if oval else "Middle point", point_options)
        field("middle", "Point XYZ")
        place_button("origin", "Place minor point" if oval else "Place middle")

    if not line and not oval:
        intermediate()
    field("end_ref", "Major point" if oval else "End point", point_options)
    for key in "xyz":
        field(key + "2", ("Major " if oval else "End ") + key.upper())
    place_button("end_ref", "Place major point" if oval else "Place end")
    if oval:
        intermediate()

    if line:
        field("length", "Length")
        field("symmetric", "Center on start point")
        field("start_limit", "Start limit", LIMITS)
        field("plane", "Start plane", plane_options)
        field("start_offset", "Start offset")
        field("end_limit", "End limit", LIMITS)
        field("end_plane", "End plane", [("", "Choose end plane")] + plane_options)
        field("limit_offset", "End offset")
    else:
        if oval:
            field("major", "Major radius")
            field("minor", "Minor radius")
            field("rotation", "Rotation")
        else:
            field("size_by", "Size by", ("Radius", "Diameter"))
            field("radius", "Radius")
            field("diameter", "Diameter")
        if op != "curve_arc":
            field("trim", "Set angular limits")
        field("start", "Start angle")
        field("end", "End angle")
    field("reverse", "Reverse direction")
    p.curve_hint = label("")
    p.form.addRow(p.curve_hint)


def _arm(p, key):
    p.active = key
    if key in PICKS:
        p.pick_curve_point = key
        p.window.prompt.setText(
            "Click on the construction plane at the current local Z. Choose a datum in the list for a linked point."
        )
    else:
        p.pick_curve_point = ""
        p.window.set_filter("edge")
        p.window.display()
        p.window.prompt.setText("Pick a curve in the tree or an edge in the work part")


def _point_inputs(p, method):
    if p.kind == "curve_line":
        if method == "Two points":
            return ["start_ref", "end_ref"]
        return [] if method in (*ENDS, "Common tangent") else ["start_ref"]
    return {
        "Center": ["position"],
        "Center and point": ["position", "end_ref"],
        "Axis points": ["position", "end_ref", "origin"],
        "Three points": ["start_ref", "origin", "end_ref"],
        "Chord and radius": ["start_ref", "end_ref"],
        "Tangent at endpoint": ["end_ref"],
        "Two tangents": [],
    }[method]


def arguments(p, args):
    if p.kind == "studio_spline":
        return studio_spline.arguments(p)
    values = {key: p.value(key) for key in p.curve_keys}
    method = values["method"]
    active = {"method", "reverse"}
    p.curve_order = _point_inputs(p, method)
    for key in p.curve_order:
        active.add(key)
        if not values[key]:
            active.update(
                {
                    "position": "xyz",
                    "start_ref": "xyz",
                    "origin": ["middle"],
                    "end_ref": ["x2", "y2", "z2"],
                }[key]
            )
    if method in SUPPORTS:
        active.add("source")
    if method in ENDS:
        active.add("contact")
    if method in ("Two tangents", "Tangent to circle", "Common tangent"):
        active.add("alternate")
    if method == "Common tangent":
        active.update(("crossed", "second"))
    if method == "Two tangents":
        active.update(("second", "other_side", "other_side2"))
    if method == "Chord and radius":
        active.add("other_side")
    if method in ("Chord and radius", "Two tangents") and p.kind == "curve_arc":
        active.add("major_arc")

    if p.kind == "curve_line":
        active.add("frame")
        p.fields["axis"].setItemText(0, "Local X" if method == "At angle" else "Choose axis")
        if method in ("Along axis", "At angle"):
            active.add("axis")
        if method == "At angle":
            active.add("angle")
        if method == "Normal to plane":
            active.add("direction")
        if method not in POINT_LINES and values["end_limit"] != "Until plane":
            active.add("length")
            if values["start_limit"] == values["end_limit"] == "Original":
                active.add("symmetric")
        for key, stop, offset in (
            ("start_limit", "plane", "start_offset"),
            ("end_limit", "end_plane", "limit_offset"),
        ):
            active.add(key)
            if values[key] == "Until plane":
                active.add(stop)
            if values[key] != "Original":
                active.add(offset)
    else:
        active.add("plane")
        if p.kind == "ellipse":
            if method == "Center":
                active.update(("major", "minor", "rotation"))
        elif method in ("Center", "Chord and radius", "Two tangents"):
            active.update(("size_by", values["size_by"].lower()))
        if method in ("Center", "Center and point", "Axis points"):
            if p.kind != "curve_arc":
                active.add("trim")
            if p.kind == "curve_arc" or values.get("trim"):
                active.update(("start", "end"))

    p.curve_active = active
    if p.pick_curve_point not in active:
        p.pick_curve_point = ""
    for key in p.curve_keys:
        p.show_field(key, key in active)
        if key in p.curve_buttons:
            p.form.setRowVisible(p.curve_buttons[key], key in active)
    if "other_side" in p.fields:
        p.fields["other_side"].setText(
            "Other side of chord" if method == "Chord and radius" else "Other side of first curve"
        )
    p.curve_hint.setText(_hint(p, method))
    args = {key: value for key, value in values.items() if key in active}
    for key, (uid, token) in p.curve_supports.items():
        if args.get(key) == uid and token:
            args[key + "_key"] = token
    return args


def _hint(p, method):
    if method == "Common tangent":
        return "Pick two circles or arcs. Cross between centers for the inner tangent. Other intersection switches sides."
    if method == "Normal to curve":
        return "Project the start point to a line or circle. The nearest perpendicular foot must lie on the selected curve."
    if method == "Two tangents":
        return "Choose two coplanar lines or circular arcs. Switch a side for internal contact or the other side of a line."
    if method in ENDS:
        return "Use an open curve. Start or end chooses which tangent to continue."
    if method == "Axis points":
        return "Place center, major endpoint, then minor point. The last point sets the perpendicular distance from the major axis."
    if method == "Center and point":
        return "The second point sets radius and the zero angle of the arc."
    if method == "Three points":
        return "Choose three point datums or place start, middle and end in order. The points define the plane."
    if method == "At angle":
        return "Measured from local X or the selected projected axis, toward local Y. Offsets follow line direction."
    if p.kind == "curve_line":
        return "Use point datums for association or place coordinates at each local Z. Positive offsets move along the line."
    return "Pick a center on the work plane or choose a point datum. Dimensions accept units and named values."


def take(p, uid):
    if p.kind == "studio_spline":
        return studio_spline.take(p, uid)
    active = p.curve_active
    focus = p.active if p.active in active else ""
    if ":Face" in uid:
        candidates = [
            key
            for key in (focus, "plane", "direction", "end_plane")
            if key in active and key in ("plane", "direction", "end_plane")
        ]
        if candidates:
            try:
                ref = p.window.face_support(uid)
                if not p.set_value(candidates[0], ref):
                    raise ValueError("Select an earlier plane in the work part")
            except ValueError as exc:
                p.window.prompt.setText(str(exc))
            return True
    if focus and isinstance(p.fields[focus], QComboBox) and focus not in ("source", "second"):
        if p.set_value(focus, uid):
            p.pick_curve_point = ""
            if focus in p.curve_order:
                i = p.curve_order.index(focus) + 1
                if i < len(p.curve_order):
                    p.active = p.curve_order[i]
            return True
    points = p.curve_order
    for key in [k for k in points if not p.value(k)] + points:
        if p.set_value(key, uid):
            p.pick_curve_point = ""
            return True
    for key in ("axis", "frame", "direction", "plane", "end_plane"):
        if key in active and p.set_value(key, uid):
            return True
    if "source" in active:
        key = (
            "second"
            if "second" in active
            and (
                focus == "second"
                or focus != "source"
                and p.value("source")
                and not p.value("second")
            )
            else "source"
        )
        try:
            body, token = _pick_key(p, uid)
            _support(p, key, body, token)
            if key == "source" and "second" in active:
                p.active = "second"
        except (KeyError, RuntimeError, ValueError, AttributeError) as exc:
            p.window.prompt.setText(str(exc))
        return True
    return True


def place(p, pos):
    if p.kind == "studio_spline":
        return studio_spline.place(p, pos)
    key = p.pick_curve_point
    if not key:
        return False
    try:
        base = p.d.active.frames[p.value("frame" if p.kind == "curve_line" else "plane")]
        if key == "origin":
            xyz = p.value("middle")
            if len(xyz) != 3:
                raise ValueError("Enter three coordinates, including a local Z")
            raw = xyz[2]
        else:
            raw = p.value("z2" if key == "end_ref" else "z")
        h = quantities(p).read(reference(raw), "length")
        x, y, _ = plane_point(p.window.view, pos, base, h)
        values = [f"{n / UNITS[p.d.units][0]:.12g}" for n in (x, y)]
        p.building = True
        try:
            p.set_value(key, "")
            if key == "origin":
                p.set_value("middle", [*values, raw])
            else:
                suffix = "2" if key == "end_ref" else ""
                for name, value in zip("xy", values):
                    p.set_value(name + suffix, value)
        finally:
            p.building = False
        p.pick_curve_point = ""
        p.input_changed()
        i = p.curve_order.index(key) + 1
        if i < len(p.curve_order) and not p.value(p.curve_order[i]):
            _arm(p, p.curve_order[i])
            target = p.curve_buttons[p.pick_curve_point].text()
            p.window.prompt.setText(target + " at the current local Z, or edit its coordinates")
        else:
            p.window.prompt.setText("Review the curve and its dimensions")
    except (ValueError, KeyError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def dimensions(p, args, dims, view, model, uid, q):
    if p.kind == "studio_spline":
        return studio_spline.dimensions(p, args, dims, model, uid)
    dims.clear()
    edge = model.shapes[uid].Edges[0]
    a, b = endpoint(edge)[0], endpoint(edge, True)[0]

    def add(key, start, end, x, y):
        if key in args:
            dims[key] = (tuple(start), tuple(end), x, y)

    if p.kind == "curve_line":
        add("length", a, b, 0, -65)
        add("angle", a, a, -95, -58)
        add("start_offset", a, a, -90, 60)
        add("limit_offset", b, b, 90, 60)
        if args["method"] == "Two points":
            # Limits can move either endpoint away from its defining coordinates.
            frame = model.frames[args["frame"]]
            for suffix, offset in (("", -100), ("2", 100)):
                if "x" + suffix not in args:
                    continue
                pos = frame.point(tuple(q.read(args[k + suffix], "length") for k in "xyz"))
                for i, k in enumerate("xyz"):
                    add(k + suffix, pos, pos, offset, (i - 1) * 45)
        return
    curve = edge.Curve
    c = location(curve)
    if isinstance(curve, Part.Circle):
        add("radius", c, a, 76, -64)
        add("diameter", c * 2 - a, a, 64, -65)
    else:
        add("major", c, curve.value(0), 62, -48)
        add("minor", c, curve.value(pi / 2), -62, 48)
        add("rotation", c, c, -110, -62)
    if args["reverse"]:
        a, b = b, a
    add("start", a, a, 92, 40)
    add("end", b, b, -95, -48)


def status(p, c):
    if p.kind == "studio_spline":
        return studio_spline.status(p, c)
    s = c.model.parts[p.d.target].shapes[c.uid]
    units = p.d.units
    factor = UNITS[units][0]
    curve = s.Edges[0].Curve
    text = f"Length {s.Length / factor:.6g} {units}"
    if isinstance(curve, Part.Circle):
        text += f" · R {curve.Radius / factor:.6g} {units}"
        if not s.isClosed():
            text += f" · {degrees(s.Length / curve.Radius):.6g}°"
    if isinstance(curve, Part.Ellipse):
        text += (
            f" · Radii {curve.MajorRadius / factor:.6g}, {curve.MinorRadius / factor:.6g} {units}"
        )
    return text
