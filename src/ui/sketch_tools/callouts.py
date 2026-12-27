"""Move dimension labels, edit in place, and draw angular dimensions in plane."""

from math import atan2, cos, hypot, sin
import re

from PySide6.QtCore import QObject, QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QLineEdit

from sketching.geometry import difference, direction, measure, segment
from ui.parameters.dimensions import Dimensions
from .live import ENTER, ESC


class Events(QObject):
    def __init__(self, owner):
        super().__init__(owner.task)
        self.owner = owner
        self.keys = {}
        self.labels = {}
        self.drag = None
        self.previous = ""
        self.editing = None
        self.error = None

    def watch(self, obj, key):
        self.keys[obj] = key
        obj.installEventFilter(self)

    def forward(self, text):
        """Keep programmatic synchronization separate from unconfirmed user input."""
        obj = self.sender()
        if self.editing is not obj and not obj.isModified() and obj in self.keys:
            entry = self.owner.boxes.get(self.keys[obj])
            if entry and entry[2].text() != text:
                entry[2].setText(text)

    def restore(self):
        t = self.owner.task
        obj = self.editing
        if obj is None:
            return
        if not obj.isReadOnly() and obj.text() != self.previous:
            obj.setText(self.previous)
        if self.error is not None:
            t.feedback.setText(self.error)
            self.error = None
        self.editing = None

    def submit(self, obj, key):
        """Check an isolated candidate first. Invalid input leaves the old shape intact."""
        t = self.owner.task
        text = obj.text().strip()
        if obj.isReadOnly() or self.previous == text:
            return True
        driver = t._drivers.get(key, key)
        raw = t.inputs()
        try:
            if not text:
                raise ValueError("Enter a value or expression.")
            if driver.startswith("D"):
                raw["dimensions"][int(driver[1:]) - 1]["value"] = text
                t.plan_sketch(raw)
            elif t.current is not None:
                raw["elements"][t.current][key] = text
                t.plan_sketch(raw)
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            if self.error is None:
                self.error = t.feedback.text()
            t.feedback.setText(str(exc))
            t.window.prompt.setText(str(exc))
            obj.selectAll()
            return False
        self.error = None
        self.previous = text
        obj.setText(text)
        obj.setModified(False)
        if driver.startswith("D"):
            self.owner.boxes[driver][2].setText(text)
        elif t.fields.get(key) is obj:
            t.accept_fields()
        else:
            t.fields[key].setText(text)
        return True

    def eventFilter(self, obj, event):
        kind = event.type()
        dims = self.owner
        t = dims.task
        if t.building or t.dims is not dims:
            return False
        if obj in self.labels:
            key = self.labels[obj]
            if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                if key not in dims.segments:
                    return False
                t.navigator.highlight(key)
                a, b, dx, dy = dims.segments[key]
                self.drag = event.globalPosition(), a, b, dx, dy
                return True
            if self.drag and kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
                start, a, b, dx, dy = self.drag
                shift = event.globalPosition() - start
                if shift.manhattanLength() >= 2:
                    dx += shift.x()
                    dy += shift.y()
                    dims.segments[key] = (a, b, dx, dy)
                    dims.position()
                    dims.view.update()
                    if kind == QEvent.Type.MouseButtonRelease:
                        t.dimensions[int(key[1:]) - 1]["label_offset"] = [dx, dy]
                        t.applied = False
                        t.refresh()
                if kind == QEvent.Type.MouseButtonRelease:
                    self.drag = None
                return True
            return False
        if obj not in self.keys:
            return False
        name = self.keys[obj]
        if kind == QEvent.Type.MouseButtonDblClick and event.button() == Qt.MouseButton.LeftButton:
            obj.setFocus()
            obj.selectAll()
            return True
        if kind == QEvent.Type.FocusIn:
            if self.editing is not obj:
                self.editing = obj
                self.previous = obj.text()
                self.error = None
            if name.startswith("D"):
                t.navigator.highlight(name)
            if not obj.isReadOnly():
                t.window.prompt.setText("Edit the value. Enter applies it, Esc restores it.")
        if kind == QEvent.Type.FocusOut and obj is self.editing:
            if event.reason() != Qt.FocusReason.PopupFocusReason:
                self.restore()
        if kind not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            return False
        key = event.key()
        if key not in (*ENTER, ESC, Qt.Key.Key_Up, Qt.Key.Key_Down):
            return False
        if kind == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if key in (*ENTER, ESC):
            if key == ESC:
                self.restore()
            elif not self.submit(obj, name):
                return True
            t.focus_canvas()
            t.prompt()
            return True
        if not obj.isReadOnly():
            raw = re.fullmatch(
                r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(mm|cm|m|in|deg|°|rad)?\s*", obj.text()
            )
            if not raw:
                t.window.prompt.setText(
                    "Edit the expression directly to preserve its parameter links."
                )
                return True
            step = 1 if key == Qt.Key.Key_Up else -1
            mods = event.modifiers()
            if mods & Qt.KeyboardModifier.ShiftModifier:
                step *= 10
            if mods & Qt.KeyboardModifier.ControlModifier:
                step /= 10
            value = float(raw[1]) + step
            suffix = " " + raw[2] if raw[2] else ""
            obj.setText(f"{value:.12g}" + suffix)
            obj.selectAll()
        return True


class SketchDimensions(Dimensions):
    def __init__(self, t):
        self.task = t
        super().__init__(t.window.view, t.quantities, interactive=False)
        self.events = Events(self)
        self.highlighted = None
        for key in t.geometry_fields:
            field = t.fields[key]
            if isinstance(field, QLineEdit):
                self.events.watch(field, key)

    def attach(self, key, title, field, reference=False):
        super().attach(key, title, field)
        box, edit, _ = self.boxes[key]
        edit.textChanged.disconnect(field.setText)
        edit.textChanged.connect(self.events.forward)
        self.events.watch(edit, key)
        if key.startswith("D"):
            caption = box.findChild(QLabel)
            self.events.labels[caption] = key
            caption.setCursor(Qt.CursorShape.SizeAllCursor)
            caption.setToolTip("Drag this label to move the dimension")
            caption.installEventFilter(self.events)
        if reference:
            edit.setReadOnly(True)
            edit.setStyleSheet("color:#4b5872;background:#eef2f6")
            edit.setToolTip("Measured reference. Edit the driving geometry to change this value.")
        else:
            edit.setToolTip(
                edit.toolTip()
                + "\nEnter accepts, Esc restores. Up and Down step simple values. Shift ×10, Ctrl ×0.1."
            )
        self.tint(key, False)

    def tint(self, key, selected):
        if key not in self.boxes:
            return
        box = self.boxes[key][0]
        if not hasattr(box, "base_style"):
            box.base_style = box.styleSheet()
        box.setStyleSheet(
            box.base_style
            + ("#callout {border:1px solid #d78215;background:#fff1cf}" if selected else "")
        )

    def highlight(self, key):
        if key != self.highlighted:
            self.tint(self.highlighted, False)
            self.highlighted = key
            self.tint(key, True)

    def close(self):
        for field in self.events.keys:
            field.removeEventFilter(self.events)
        self.events.deleteLater()
        super().close()

    def collecting(self):
        t = self.task
        # Even a first point can be under an existing dimension. The live
        # input bar owns the stroke until the drawing tool releases the view.
        return t.drawing or t.rules.target is not None or t.rapid.active or t.quick.mode or t.pick_role

    def position(self):
        # An edit box can completely cover a nearby curve. Keep every
        # reference pickable while a command is asking for geometry.
        if self.collecting():
            for box, _, _ in self.boxes.values():
                box.hide()
            return
        super().position()

    def paint(self):
        if self.collecting():
            return
        angular = {
            f"D{i}": r
            for i, r in enumerate(self.task.dimensions, 1)
            if r["type"] in ("angle", "sweep") and f"D{i}" in self.segments and f"D{i}" in self.boxes
        }
        if not angular:
            return super().paint()
        before = self.segments
        try:
            self.segments = {k: v for k, v in before.items() if k not in angular}
            super().paint()
        finally:
            self.segments = before
        p = self.view.p
        p.save()
        try:
            frame = self.task.frame()
            local = self.task.rules.local()
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#116b71"), 1.2))

            def projected(point):
                return self.view.project(frame.point((*point, 0)))

            for key, record in angular.items():
                refs = record["refs"]
                if record["type"] == "sweep":
                    curve = local[int(refs[0]) - 1]
                    origin = curve["x"], curve["y"]
                    start = curve["start"]
                    angle = curve["end"] - start
                    length = curve["radius"] + 18 / self.view.scale
                else:
                    origin = segment(local, refs[-1])[0]
                    first = (1, 0) if len(refs) == 1 else direction(local, refs[0])
                    angle = measure(local, "angle", refs)
                    start = atan2(first[1], first[0])
                    length = 32 / self.view.scale
                if len(refs) == 2:
                    # Draw at the intersection of the two infinite support lines.
                    a = segment(local, refs[0])[0]
                    u, v = first, direction(local, refs[1])
                    den = u[0] * v[1] - u[1] * v[0]
                    if abs(den) > 1e-6 * hypot(*u) * hypot(*v):
                        delta = difference(origin, a)
                        t = (delta[0] * v[1] - delta[1] * v[0]) / den
                        crossing = (a[0] + u[0] * t, a[1] + u[1] * t)
                        if abs(t) < 20:
                            origin = crossing
                def at(t):
                    return projected((origin[0] + length * cos(t), origin[1] + length * sin(t)))

                arc = QPolygonF([at(start + angle * i / 32) for i in range(33)])
                p.drawPolyline(arc)
                p.drawLine(projected(origin), arc[0])
                p.drawLine(projected(origin), arc[-1])
                p.drawLine(arc[16], QPointF(self.boxes[key][0].geometry().center()))
        except (KeyError, IndexError, ValueError):
            pass
        finally:
            p.restore()
