"""Bridge Curve controls in the shared part task, with editable 3D tangent grips."""

from math import isfinite

import Part
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QPen, QPainter
from PySide6.QtWidgets import QSlider, QWidget

from core.frames import add, basis, cross, mul, sub
from core.units import UNITS
from modeling.surface.bridge import ENDS, ORDERS, SHAPES
from ui.parameters.callout_controls import NUMBER
from ui.commands.curves.curve_inputs import _support, _pick_key
from ui.parameters.dimension_inputs import set_number
from ui.editor import button, label
from ui.commands.modeling.primitive_tasks import plane_point

MODES = ("start_type", "end_type")
MATCH = ("continuity", "end_continuity")


def split(p):
    p.bridge_data, p.args = p.args, {}
    p.curve_supports = {}
    p.curve_buttons = {}
    p.station_sliders = {}


def _arm(p, source):
    p.active = source
    p.window.set_filter("edge")
    p.window.display()
    p.window.prompt.setText("Select an edge on a body, or a curve in the work part.")


def _move(p, key, value):
    set_number(p, key, value / 10)


def mount(p):
    data = p.bridge_data
    paths = [
        (k, p.entries[k]["name"])
        for k in reversed(p.eligible)
        if k in p.d.active.shapes and p.d.active.shapes[k].Edges and not p.d.active.shapes[k].Faces
    ]
    points = [("", "Select point")] + p.window.frame_options("point", p.uid)
    axes = [("", "Select axis")] + p.window.frame_options("axis", p.uid)
    selected = p.window.view.selected if not p.uid else ""
    for i, (source, point, axis, reverse, pct, flip, scale) in enumerate(ENDS):
        title = "End" if i else "Start"
        p.field(MODES[i], "Point" if data.get(point) else "Curve", ("Curve", "Point"), text=title)
        p.field(source, data.get(source, ""), [("", "Choose a path")] + paths, text="Support")
        if data.get(source) and data.get(source + "_key"):
            _support(p, source, data[source], data[source + "_key"])
        pick = button("Pick " + title.lower() + " edge", lambda k=source: _arm(p, k))
        p.curve_buttons[source] = pick
        p.form.addRow(pick)
        p.field(reverse, data[reverse], text="Reverse " + title.lower() + " path")
        p.field(pct, data.get(pct, 0 if i else 100), text="At %")
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setObjectName("slider_" + pct)
        slider.setRange(0, 1000)
        slider.setPageStep(50)
        slider.valueChanged.connect(lambda value, k=pct: _move(p, k, value))
        slider.setToolTip("Slide along the oriented path by arc length")
        p.station_sliders[pct] = slider
        p.form.addRow(slider)
        p.field(point, data.get(point, ""), points, text="Point")
        p.field(
            MATCH[i],
            data.get(MATCH[i], "Same" if i else "G1"),
            (("Same",) + ORDERS if i else ORDERS),
            text="Match",
        )
        p.field(axis, data.get(axis, ""), axes, text="Axis")
        p.field(flip, data.get(flip, False), text="Flip " + title.lower() + " tangent")
        p.field(scale, data.get(scale, 1), text="Scale")
    p.field("shape_control", data.get("shape_control", SHAPES[0]), SHAPES, text="Shape")
    p.field("direction", data.get("direction", "ABS.Z"), axes, text="Depth axis")
    p.field("depth", data.get("depth", 5), text="Depth")
    p.field("parameter", data.get("parameter", 50), text="Skew %")
    p.field("ratio", data.get("ratio", 0.5), text="Rho")
    p.field("origin", data.get("origin", ""), points, text="Through")
    p.field("handles", True, text="Tangent handles")
    p.form.addRow(
        label(
            "G0 fixes position. G1 adds tangent, G2 adds curvature and G3 matches its rate. Drag a handle to change tangent strength."
        )
    )
    p.handles = Handles(p)
    if ":Edge" in selected:
        p.active = "source"
        take(p, selected)


def take(p, uid):
    if (
        p.active in ("start_ref", "end_ref", "axis", "axis2", "origin", "direction")
        and p.form.isRowVisible(p.fields[p.active])
        and p.set_value(p.active, uid)
    ):
        return True
    # Complete unfilled selections first so consecutive picks fill opposite ends.
    candidates = [
        key
        for i, (_, point, axis, *_) in enumerate(ENDS)
        if p.value(MODES[i]) == "Point"
        for key in (point, axis)
    ]
    candidates += ["origin", "direction"]
    for key in sorted(candidates, key=lambda k: bool(p.value(k))):
        if p.form.isRowVisible(p.fields[key]) and p.set_value(key, uid):
            return True
    choices = [source for i, (source, *_) in enumerate(ENDS) if p.value(MODES[i]) == "Curve"]
    if not choices:
        return True
    key = (
        p.active
        if p.active in choices
        else next((k for k in choices if not p.value(k)), choices[0])
    )
    try:
        if uid in p.eligible and uid in p.d.active.shapes and not p.d.active.shapes[uid].Faces:
            if p.fields[key].findData(uid) < 0:
                raise ValueError("Select one curve or a connected path")
            _support(p, key, uid, "")
        else:
            _support(p, key, *_pick_key(p, uid))
        if key == "source" and "second" in choices:
            p.active = "second"
    except (ValueError, RuntimeError, AttributeError, KeyError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p):
    p.handles.ends = {}
    p.handles.update()
    p.show_dims.setText("Edit values in view")
    shape = p.value("shape_control")
    args = {"shape_control": shape, "continuity": p.value("continuity")}
    if p.value("end_continuity") != "Same":
        args["end_continuity"] = p.value("end_continuity")

    def show(name, on):
        p.show_field(name, on)
        if on:
            args[name] = p.value(name)

    for i, (source, point, axis, reverse, pct, flip, scale) in enumerate(ENDS):
        curve = p.value(MODES[i]) == "Curve"
        match = args.get(MATCH[i], args["continuity"])
        tangent = match != "G0"
        show(source, curve)
        p.form.setRowVisible(p.curve_buttons[source], curve)
        show(pct, curve)
        show(reverse, curve)
        show(point, not curve)
        show(axis, not curve and tangent)
        show(flip, tangent)
        show(scale, tangent and shape != "Conic")
        slider = p.station_sliders[pct]
        p.form.setRowVisible(slider, curve)
        if curve:
            match = NUMBER.fullmatch(p.fields[pct].text().strip())
            slider.setEnabled(bool(match and not match[2]))
            if slider.isEnabled():
                _slide(slider, float(p.value(pct)))
            body, token = p.curve_supports.get(source, ("", ""))
            if body == args[source] and token:
                args[source + "_key"] = token
    for k in ("direction", "depth", "parameter"):
        show(k, shape == "Depth and skew")
    show("origin", shape == "Through point")
    show("ratio", shape == "Conic")
    p.show_field("handles", shape != "Conic")
    return args


def _slide(slider, value):
    if isfinite(value) and 0 <= value <= 100:
        slider.blockSignals(True)
        try:
            slider.setValue(round(10 * value))
        finally:
            slider.blockSignals(False)


def dimensions(p, args, dims, model, uid):
    dims.clear()
    edge = model.shapes[uid].Edges[0]
    a, b = edge.ParameterRange
    for i, t in enumerate((a, b)):
        pt = tuple(edge.valueAt(t))
        for key, y in ((ENDS[i][4], 64), (ENDS[i][6], -64)):
            if key in args:
                dims[key] = (pt, pt, 122 if i else -122, y)
    mid = tuple(edge.valueAt((a + b) / 2))
    for key, y in (("ratio", -86), ("depth", -102), ("parameter", 102)):
        if key in args:
            dims[key] = (mid, mid, 0, y)


def status(p, c):
    args = p.proposed
    edge = c.model.parts[p.d.target].shapes[c.uid].Edges[0]
    a, b = edge.ParameterRange
    curve = edge.Curve
    degree = getattr(curve, "Degree", 1)
    q = c.result.quantities
    ends = {}
    for i, (source, point, axis, reverse, pct, flip, scale) in enumerate(ENDS):
        if pct in args:
            _slide(p.station_sliders[pct], q.read(args[pct], None))
        if scale in args and degree > 1 and p.value("handles"):
            pos = tuple(edge.valueAt(b if i else a))
            pole = tuple(curve.getPole(degree if i else 2))
            ends[scale] = (pos, pole, q.read(args[scale], None))
    p.handles.ends = ends
    p.handles.update()
    peak = 0
    if degree > 1:
        for i in range(81):
            try:
                peak = max(peak, edge.curvatureAt(a + (b - a) * i / 80))
            except (RuntimeError, ArithmeticError, Part.OCCError, ValueError):
                pass
    unit = UNITS[p.d.units][0]
    info = f"Degree {degree} · {edge.Length / unit:.6g} {p.d.units}"
    if peak > 1e-12:
        info += f" · sampled min R {1 / peak / unit:.5g} {p.d.units}"
    return info


class Handles(QWidget):
    def __init__(self, p):
        self.panel = p
        self.view = p.window.view
        super().__init__(self.view)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setGeometry(self.view.rect())
        self.view.changed.connect(self.update)
        self.ends = {}
        self.drag = None
        self.view.installEventFilter(self)
        self.show()

    def dispose(self):
        self.view.removeEventFilter(self)
        self.view.changed.disconnect(self.update)
        self.drag = None
        self.hide()
        self.deleteLater()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.Resize:
            self.setGeometry(self.view.rect())
        if self.panel.window.editor is not self.panel:
            return False
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            hit = [
                key
                for key, (_, pole, _) in self.ends.items()
                if (self.view.project(pole) - pos).manhattanLength() <= 12
            ]
            if len(hit) > 1:
                self.panel.window.prompt.setText("Turn the view to separate the tangent handles")
                return True
            if not hit:
                return False
            key = hit[0]
            anchor, pole, scale = self.ends[key]
            sight = self.view.camera.z
            if self.view.perspective:
                sight = sub(add(self.view.focus, mul(sight, self.view.eye_distance)), pole)
            arm = sub(pole, anchor)
            try:
                plane = basis(anchor, arm, cross(sight, arm))
                length = plane.local_point(pole)[0]
                if length < 1e-10:
                    raise ValueError()
                grab = plane_point(self.view, pos, plane)[0]
                self.drag = (key, plane, grab, scale, length)
            except ValueError:
                self.panel.window.prompt.setText("Turn the view to see the handle direction")
            return True
        if self.drag and kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
            release = kind == QEvent.Type.MouseButtonRelease
            if release or event.buttons() & Qt.MouseButton.LeftButton:
                key, plane, grab, scale, length = self.drag
                try:
                    delta = plane_point(self.view, event.position(), plane)[0] - grab
                    set_number(self.panel, key, max(0.01, min(20, scale * (1 + delta / length))))
                except ValueError as exc:
                    self.panel.window.prompt.setText(str(exc))
                if release:
                    self.drag = None
                return True
            self.drag = None
        return False

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for key, (anchor, pole, _) in self.ends.items():
                color = QColor("#156975" if key == "influence" else "#af4e21")
                a, b = self.view.project(anchor), self.view.project(pole)
                painter.setPen(QPen(color, 1.7, Qt.PenStyle.DashLine))
                painter.drawLine(a, b)
                painter.setBrush(color)
                painter.setPen(QPen(QColor("#ffffff"), 1.6))
                painter.drawEllipse(a, 4, 4)
                painter.drawEllipse(b, 6, 6)
                painter.setPen(color)
                painter.drawText(b + QPointF(7, -6), "Start" if key == "influence" else "End")
        finally:
            painter.end()
