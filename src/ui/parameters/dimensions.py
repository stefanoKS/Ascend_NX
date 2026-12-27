"""Editable dimension callouts anchored in part coordinates."""

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF
from PySide6.QtGui import QColor, QPen, QPolygonF, QRegion
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QWidget
from .callout_controls import Caption, DimensionEdit, Result


class Dimensions(QObject):
    def __init__(self, view, quantity_source=None, *, interactive=True, panel=None):
        super().__init__()
        self.interactive = interactive
        self.panel = panel
        self.results = {}
        self.manual = {}
        self.q = None
        self.quantity_source = quantity_source
        self.view = view
        self.boxes = {}
        self.segments = {}
        view.dimensions = self
        view.changed.connect(self.position)
        self.host = getattr(view.window(), "command_host", None) if panel is not None else None
        if self.host:
            self.host.installEventFilter(self)
            view.window().installEventFilter(self)

    def eventFilter(self, obj, event):
        if (event.type() in (QEvent.Move, QEvent.Resize, QEvent.Show, QEvent.Hide)
                and self.view.dimensions is self and self.host.panel is self.panel and self.segments):
            self.position()
            self.view.update()
        return False

    def clear(self):
        for box, _, _ in self.boxes.values():
            box.hide()
            box.deleteLater()
        self.boxes.clear()
        self.segments.clear()
        self.results.clear()
        self.manual.clear()

    def close(self):
        if self.host:
            self.host.removeEventFilter(self)
            self.view.window().removeEventFilter(self)
        self.clear()
        self.view.changed.disconnect(self.position)
        if self.view.dimensions is self:
            self.view.dimensions = None
        self.view.update()

    def attach(self, key, title, field):
        box = QWidget(self.view)
        box.setObjectName("callout")
        box.setStyleSheet(
            "#callout { background:#f8ffff;border:1px solid #19817f;border-radius:5px;} "
            "#callout QLabel { color:#146566; font-size:12px; font-weight:600; } "
            "#callout QLineEdit {padding:1px 4px;min-height:19px;font-size:13px;}"
        )
        row = QHBoxLayout(box)
        row.setContentsMargins(6, 3, 4, 3)
        row.setSpacing(4)
        row.addWidget(Caption(self, key, title) if self.interactive else QLabel(title))
        edit = (
            DimensionEdit(self, key, field.text()) if self.interactive else QLineEdit(field.text())
        )
        edit.setObjectName("dimension_" + key)
        edit.setAccessibleName(key.replace("_", " ") + " dimension")
        edit.setClearButtonEnabled(False)
        edit.setFixedWidth(75)
        edit.setToolTip("Driving dimension · enter a value, unit or expression")
        if self.quantity_source is not None:
            from .dimension_inputs import attach

            attach(
                edit,
                field.property("dimensionKind"),
                self.quantity_source,
                getattr(self.panel, "linked_values", None),
            )
        # Qt drops these slot connections automatically when either control is deleted.
        edit.textChanged.connect(field.setText)
        field.textChanged.connect(edit.setText)
        edit.textChanged.connect(self.resize_fields)
        row.addWidget(edit)
        if self.interactive:
            edit.setToolTip(
                edit.toolTip()
                + "\nEnter keeps this field. Esc restores it. Tab cycles. Up and Down step by 1, Shift ×10, Ctrl ×0.1."
            )
            self.results[key] = Result(self, key)
            row.addWidget(self.results[key])
        box.adjustSize()
        self.boxes[key] = (box, edit, field)

    def valid(self):
        if self.panel is None:
            return True
        return self.panel.ok.isEnabled()

    def can_edit(self, text, kind):
        links = getattr(self.panel, "linked_values", None)
        return bool(links and links.can_edit(text, kind))

    def open_value(self, key):
        result = self.results.get(key)
        if result and result.name:
            self.panel.linked_values.open(result.name, self.boxes[key][0])

    def cycle(self, key, direction):
        visible = [
            name
            for name in self.segments
            if name in self.boxes
            and not self.boxes[name][0].isHidden()
            and not self.boxes[name][1].isReadOnly()
        ]
        if key in visible:
            edit = self.boxes[visible[(visible.index(key) + direction) % len(visible)]][1]
            edit.setFocus()
            edit.selectAll()

    def place(self, key, center):
        if key not in self.segments:
            return
        if center is None:
            self.manual.pop(key, None)
        else:
            a, b, _, _ = self.segments[key]
            self.manual[key] = center - (self.view.project(a) + self.view.project(b)) / 2
        self.position()
        self.view.update()

    def update_results(self):
        if not self.results or self.quantity_source is None:
            return
        q = self.q if self.q is not None else self.quantity_source()
        for key, output in self.results.items():
            if key in self.segments and key in self.boxes:
                output.update_value(q, self.boxes[key][1])

    def resize_fields(self, *_):
        self.update_results()
        self.position()
        self.view.update()

    def locate(self, values, quantities=None):
        self.segments = values
        self.q = quantities
        self.update_results()
        self.position()
        self.view.update()

    def _controls(self):
        """The modeless host is a separate window. Measure it in view coordinates."""
        if not self.host or self.host.panel is not self.panel:
            return []
        view = self.view
        owner = view.window()
        controls = []
        if self.host.isFloating() and self.host.isVisible():
            frame = self.host.frameGeometry()
            frame.moveTopLeft(view.mapFromGlobal(frame.topLeft()))
            controls.append(frame)
        for widget in (owner.intent, owner.intent.pointer, owner.active_selection):
            if widget.isVisible():
                controls.append(QRect(view.mapFromGlobal(widget.mapToGlobal(QPoint())), widget.size()))
        return controls

    def _clear_position(self, rect, occupied, anchor):
        """Keep the nearest free top left for the entire editor, including its caption."""
        view = self.view.rect()
        if view.contains(rect) and not any(rect.intersects(r.adjusted(-4, -4, 4, 4)) for r in occupied):
            return rect.topLeft()
        w, h = rect.width(), rect.height()

        def blocked(r, gap=4):
            return r.adjusted(1 - w - gap, 1 - h - gap, gap, gap)

        # Reserve a border where possible. A narrow view may only have room
        # for the editor itself. If even that fails, leave the panel usable.
        for gap, area in ((4, view.adjusted(6, 32, -w - 5, -h - 5)),
                          (0, view.adjusted(0, 0, 1 - w, 1 - h))):
            if area.isEmpty():
                continue
            free = QRegion(area)
            for other in occupied:
                free -= blocked(other, gap)
            if not free.isEmpty():
                break
        else:
            return None
        # A displaced label must not cover the active pick, axes or witness points.
        clear = QRegion(free)
        if anchor is not None:
            clear -= blocked(anchor, 0)
        for a, b, *_ in self.segments.values():
            line = QRectF(self.view.project(a), self.view.project(b)).normalized()
            line = line.adjusted(-18, -18, 18, 18).intersected(QRectF(self.view.rect()))
            if not line.isEmpty():
                clear -= blocked(line.toAlignedRect(), 0)
        if not clear.isEmpty():
            free = clear
        origin = rect.topLeft()
        candidates = (QPoint(max(r.left(), min(r.right(), origin.x())),
                             max(r.top(), min(r.bottom(), origin.y()))) for r in free)
        return min(candidates, key=lambda p: QPoint.dotProduct(p - origin, p - origin))

    def position(self):
        controls = self._controls()
        rects = []
        for key in sorted(self.boxes, key=lambda k: k not in self.manual):
            box, edit, _ = self.boxes[key]
            if key not in self.segments:
                box.hide()
                continue
            a, b, dx, dy = self.segments[key]
            if key in self.manual:
                dx, dy = self.manual[key].toTuple()
            midpoint = (self.view.project(a) + self.view.project(b)) / 2
            edit.setFixedWidth(
                max(
                    75,
                    min(
                        260,
                        self.view.width() // 2,
                        edit.fontMetrics().horizontalAdvance(edit.text()) + 24,
                    ),
                )
            )
            box.adjustSize()
            if (
                key in self.results
                and not self.results[key].isHidden()
                and box.width() + 12 > self.view.width()
            ):
                self.results[key].hide()
                box.adjustSize()
            w, h = box.width(), box.height()
            x = max(6, min(self.view.width() - w - 6, round(midpoint.x() + dx - w / 2)))
            y = max(32, min(self.view.height() - h - 6, round(midpoint.y() + dy - h / 2)))
            # Keep the center and local axes available to the pointer. Keep
            # manual offsets relative to geometry when the dialog moves.
            triad = getattr(self.view, "triad", None)
            anchor = self.view.project(triad.frame.o) if triad and triad.frame else None
            # A short preselected wire can be entirely behind Start and End.
            # Keep the center pickable while the section edge collector is active.
            if anchor is None and getattr(self.panel, "active", None) == "section_keys":
                anchor = self.view.rect().center()
            if anchor is not None:
                cx = max(122, min(self.view.width() - 122, anchor.x()))
                cy = max(122, min(self.view.height() - 122, anchor.y()))
            for _ in range(16):
                on_grip = (
                    anchor is not None
                    and key not in self.manual
                    and x < cx + 110
                    and x + w > cx - 110
                    and y < cy + 110
                    and y + h > cy - 110
                )
                if not on_grip and not any(QRect(x, y, w, h).intersects(r.adjusted(-4, -4, 4, 4))
                                           for r in rects):
                    break
                if y + h + 42 > self.view.height():
                    y = 33
                else:
                    y += h + 5
            place = getattr(self.panel, "position_callout", None)
            if place and key not in self.manual:
                x, y = place(key, QRect(x, y, w, h)).toTuple()
            elif controls:
                keep = (QRect(round(cx) - 110, round(cy) - 110, 220, 220)
                        if anchor is not None and key not in self.manual else None)
                target = self._clear_position(QRect(x, y, w, h), controls + rects, keep)
                if target is None:
                    box.hide()
                    continue
                x, y = target.toTuple()
            box.move(x, y)
            box.show()
            rects.append(QRect(x, y, w, h))
        links = getattr(self.panel, "linked_values", None)
        if links and links.popup:
            links.popup.place()

    def paint(self):
        v = self.view
        p = v.p
        p.save()
        color = QColor("#116b71")
        for key, (a, b, dx, dy) in self.segments.items():
            if key not in self.boxes or self.boxes[key][0].isHidden():
                continue
            a, b = v.project(a), v.project(b)
            box = self.boxes[key][0]
            c = QPointF(box.geometry().center())
            line = b - a
            size = (line.x() ** 2 + line.y() ** 2) ** 0.5
            if size < 2:
                p.setPen(QPen(color, 1.3))
                p.drawLine(a, c)
                continue
            u = line / size
            n = QPointF(-u.y(), u.x())
            offset = n * QPointF.dotProduct(n, c - a)
            aa, bb = a + offset, b + offset
            p.setPen(QPen(color, 1.1))
            p.drawLine(a, aa)
            p.drawLine(b, bb)
            p.drawLine(aa, bb)
            p.setBrush(color)
            for start, d in ((aa, u), (bb, -u)):
                end = start + d * min(8, size / 3)
                p.drawPolygon(QPolygonF([start, end + n * 2.4, end - n * 2.4]))
            along = QPointF.dotProduct(c - aa, u)
            if along < 0 or along > size:
                p.drawLine(aa if along < 0 else bb, c)
        p.restore()
