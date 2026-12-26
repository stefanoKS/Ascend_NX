"""Divide Curve picking, station lists, and recovery feedback."""

from core.cad_values import point
from modeling.curve.curve_division import METHODS, source_path, station_at
from modeling.curve.curve_limits import nearest_on_view
from .curve_inputs import _pick_key, _support
from ui.editor import button, label
from ui.selection.intent_bar import SelectRow
from ui.selection.selections import ObjectList

dimensions = (("count", 0, -90, -58), ("spacing", 0, -90, -58), ("distance", 0, -90, -58))


def split(p):
    p.curve_supports = {}


def mount(p):
    d = p.path_extra
    if p.uid and d.get("source_key"):
        _support(p, "source", p.args["source"], d["source_key"])
    p.source_step = SelectRow(p, "source", "Pick source edge", lambda: p.collector.arm_edge("source"))
    p.pick_edge = p.source_step.select
    p.form.insertRow(p.form.getWidgetPosition(p.fields["source"])[0], p.source_step)
    p.source_step.details.setChecked(True)
    p.field("method", d.get("method", METHODS[0]), METHODS, text="Divide by")
    p.field("one_only", d.get("one_only", False), text="Use numbered location")
    p.field("spacing", d.get("spacing", 10), text="Step")
    p.field("distance", d.get("distance", 10))
    values = d.get("percentages", "")
    if isinstance(values, (tuple, list)):
        values = ", ".join(map(str, values))
    p.field("percentages", values, text="At %").setPlaceholderText("25, 50, 75")
    p.pick_cut = button(
        "Add cut in view",
        lambda: p.window.prompt.setText("Click the path to add a cut. Toggle again to finish."),
    )
    p.pick_cut.setCheckable(True)
    p.form.addRow(p.pick_cut)
    refs = d.get("point_refs", [])
    points = ObjectList(p.window.frame_options("point", p.uid), refs)
    p.field("point_refs", refs, widget=points, text="Points")
    p.field("project", d.get("project", False), text="Project to nearest")
    p.field("plane", d.get("plane", p.window.preselected_plane() or "ABS.XY"), p.options("plane"))
    tools = [("", "Select a boundary")] + [
        (uid, p.entries[uid]["name"])
        for uid in reversed(p.eligible)
        if uid in p.d.active.shapes and p.d.active.shapes[uid].Edges
    ]
    p.field("second", d.get("second", ""), tools, text="Boundary")
    p.field("reverse", d.get("reverse", False), text="Measure from end")
    p.field("separate", d.get("separate", False), text="Separate paths")
    p.field("keep_inputs", d.get("keep_inputs", False), text="Keep original")
    p.form.addRow(
        label(
            "Enter percentages or choose points along the curve. Markers show resulting vertices including existing joins."
        )
    )
    if not p.uid and ":Edge" in p.window.view.selected:
        p.active = "source"
        take(p, p.window.view.selected)


def take(p, uid):
    mode = p.value("method")
    if mode == "Points" and p.fields["point_refs"].add(uid):
        return True
    if mode == "Plane" and p.set_value("plane", uid):
        return True
    if mode == "Object" and p.active != "source" and p.set_value("second", uid.partition(":")[0]):
        return True
    try:
        if (
            uid in p.eligible
            and p.fields["source"].findData(uid) >= 0
            and not p.d.active.shapes[uid].Faces
        ):
            _support(p, "source", uid, "")
        else:
            _support(p, "source", *_pick_key(p, uid))
        if mode == "Object":
            p.active = "second"
    except (ValueError, KeyError, RuntimeError, AttributeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    def field(key, on):
        p.show_field(key, on)
        if on:
            args[key] = p.value(key)
        else:
            args.pop(key, None)

    mode = p.value("method")
    args["method"] = mode
    body, token = p.curve_supports.get("source", ("", ""))
    edge = body == args["source"] and bool(token)
    if edge:
        args["source_key"] = token
    field("keep_inputs", not edge)
    if edge:
        args["keep_inputs"] = True
    numbered = mode in ("Corners", "Knot points")
    field("one_only", numbered)
    key = "count"
    field(key, mode.startswith("Equal") or numbered and args["one_only"])
    p.form.labelForField(p.fields[key]).setText("Number" if numbered else "Count")
    for method, key in (
        ("Length step", "spacing"),
        ("Arc length", "distance"),
        ("Percentages", "percentages"),
        ("Plane", "plane"),
        ("Object", "second"),
        ("Points", "point_refs"),
        ("Points", "project"),
    ):
        field(key, mode == method)
    p.form.setRowVisible(p.pick_cut, mode == "Percentages")
    if mode != "Percentages":
        p.pick_cut.setChecked(False)
    field("reverse", True)
    field("separate", mode != "Corners")
    return args


def place(p, pos):
    if not p.pick_cut.isChecked():
        return False
    try:
        path = source_path(arguments(p, {"source": p.value("source")}), p.d.active.shapes)
        if p.value("reverse"):
            path.reverse()
        xyz = nearest_on_view(path, p.window.view.project, pos)
        value = 100 * station_at(path, xyz) / path.Length
        if not 1e-7 < value < 100 - 1e-7:
            raise ValueError("Pick inside the path away from endpoints")
        text = str(p.value("percentages")).strip()
        p.set_value("percentages", (text + ", " if text else "") + f"{value:.12g}")
        p.window.prompt.setText(
            "Added a cut. Click the path again or toggle Add cut in view to finish."
        )
    except (ValueError, RuntimeError, KeyError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def markers(shape):
    if len(shape.Edges) > 128:
        return []
    points = []
    for path in shape.Wires:
        for vertex in path.OrderedVertexes:
            xyz = tuple(point(vertex))
            if not points or points[-1] != xyz:
                points.append(xyz)
    return points


def summary(p, c, shape):
    return f"Edges {len(shape.Edges)} · Paths {len(shape.Wires)}"
