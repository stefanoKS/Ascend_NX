"""Move dimension labels, edit in place, and draw angular dimensions in plane."""

from math import atan2, cos, hypot, sin
import re

from PySide6.QtCore import QObject, QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import QLabel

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
        if kind == QEvent.Type.FocusIn:
            self.previous = obj.text()
            if name.startswith("D"):
                t.navigator.highlight(name)
        if kind not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            return False
        key = event.key()
        if key not in (*ENTER, ESC, Qt.Key.Key_Up, Qt.Key.Key_Down):
            return False
        if kind == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if key in (*ENTER, ESC):
            if key == ESC and not obj.isReadOnly():
                obj.setText(self.previous)
            if key == ESC or t.change:
                dims.view.setFocus()
            else:
                obj.selectAll()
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

    def attach(self, key, title, field, reference=False):
        super().attach(key, title, field)
        box, edit, _ = self.boxes[key]
        self.events.keys[edit] = key
        edit.installEventFilter(self.events)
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
        self.events.deleteLater()
        super().close()

    def paint(self):
        angular = {
            f"D{i}": r
            for i, r in enumerate(self.task.dimensions, 1)
            if r["type"] == "angle" and f"D{i}" in self.segments and f"D{i}" in self.boxes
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
                origin = segment(local, refs[-1])[0]
                first = (1, 0) if len(refs) == 1 else direction(local, refs[0])
                angle = measure(local, "angle", refs)
                start = atan2(first[1], first[0])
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
                length = 32 / self.view.scale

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
