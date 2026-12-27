"""Ordered weighted rows, linked point selection and work-frame grip movement."""

from math import isfinite

import Part
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QBrush
from PySide6.QtWidgets import QHeaderView, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QWidget

from core.frames import Frame, add, basis, cross, mul, sub
from core.units import UNITS
from ui.parameters.callout_controls import NUMBER
from ui.parameters.dimension_inputs import quantities
from ui.commands.modeling.primitive_tasks import plane_point
from ui.selection.pick_controls import current
from .spline_snap_bar import MODES, SnapBar, drawing
from .spline_snap import find


PICK_ERRORS = (ValueError, KeyError, IndexError, ArithmeticError, RuntimeError, Part.OCCError)


def number(n, units):
    return f"{n / UNITS[units][0]:.12g}"


class _CoordinateDisplay(QStyledItemDelegate):
    """Shorten only the painted number. Editing and model reads use the original text."""
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        text = option.text
        width = option.rect.width() - 8
        if width <= 0 or option.fontMetrics.horizontalAdvance(text) <= width:
            return
        match = NUMBER.fullmatch(text)
        if not match or not isfinite(value := float(match[1])):
            return
        suffix = (" " + match[2]) if match[2] else ""
        for digits in range(11, 3, -1):
            compact = f"{value:.{digits}g}" + suffix
            if option.fontMetrics.horizontalAdvance(compact) <= width:
                option.text = compact
                return


class _Coordinate(QTableWidgetItem):
    def data(self, role):
        value = super().data(role)
        if role == Qt.ToolTipRole:
            text = super().data(Qt.DisplayRole)
            return f"{text}\n{value}" if value else text
        return value


class Rows(QTableWidget):
    changed = Signal()
    replaced = Signal()

    def __init__(self, records):
        super().__init__(0, 4)
        self.setItemDelegate(_CoordinateDisplay(self))
        self.setHorizontalHeaderLabels(["X", "Y", "Z", "Weight"])
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setMinimumSectionSize(34)
        self.verticalHeader().setDefaultSectionSize(24)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setFixedHeight(112)
        self.setToolTip("Double-click a coordinate or weight. A linked point follows its datum.")
        self.refs = []
        self.locked = set()
        self.fill(records, 0)
        self.itemChanged.connect(lambda *_: self.changed.emit())

    def records(self):
        return [
            (self.coordinates(i), self.item(i, 3).text(), ref) for i, ref in enumerate(self.refs)
        ]

    def coordinates(self, i):
        return [self.item(i, j).text().strip() for j in range(3)]

    def value(self):
        return [self.coordinates(i) for i in range(self.rowCount())]

    def set_value(self, values):
        if not isinstance(values, (list, tuple)) or any(
            not isinstance(r, (list, tuple)) or len(r) != 3 for r in values
        ):
            return False
        self.fill([(v, 1, "") for v in values], 0)
        self.replaced.emit()
        return True

    def fill(self, records, select):
        self.blockSignals(True)
        try:
            self.clearContents()
            self.setRowCount(len(records))
            self.refs = []
            self.locked = set()
            for i, (coords, w, ref) in enumerate(records):
                self.refs.append(ref)
                for j, val in enumerate((*coords, w)):
                    self.setItem(i, j, _Coordinate(str(val)))
            if records:
                self.setCurrentCell(min(max(0, select), len(records) - 1), 0)
        finally:
            self.blockSignals(False)
        self.changed.emit()

    def update_xyz(self, i, values, notify=True):
        self.blockSignals(True)
        try:
            for j, v in enumerate(values):
                self.item(i, j).setText(str(v))
        finally:
            self.blockSignals(False)
        if notify:
            self.changed.emit()

    def protect(self, locked):
        if self.locked == locked:
            return
        self.blockSignals(True)
        try:
            for i in self.locked ^ locked:
                for j in range(3):
                    item = self.item(i, j)
                    flag = Qt.ItemFlag.ItemIsEditable
                    item.setFlags(item.flags() & ~flag if i in locked else item.flags() | flag)
                    item.setBackground(self.palette().alternateBase() if i in locked else QBrush())
                    item.setToolTip("Controlled by geometry or an end condition" if i in locked else "")
            self.locked = locked
        finally:
            self.blockSignals(False)


def edit_rows(p, action):
    table = p.fields["points"]
    rows = table.records()
    i = table.currentRow()
    if action == "clear":
        rows.clear()
        p.add_points.setChecked(True)
        p.spline_pick = ""
        p.window.set_filter(p.original_filter)
        for key in ("source", "second"):
            p.set_value(key, "")
        for key in ("start_condition", "end_condition"):
            p.set_value(key, "Free")
    elif action == "insert":
        if not rows:
            xyz = [0, 0, 0]
        else:
            i = max(0, i)
            a = rows[i][0]
            q = quantities(p)
            try:
                xyz = [q.read(x, "length") for x in a]
                if i + 1 < len(rows):
                    xyz = [(v + q.read(x, "length")) / 2 for v, x in zip(xyz, rows[i + 1][0])]
                else:
                    xyz[0] += 10
                xyz = [number(x, p.d.units) for x in xyz]
            except ValueError:
                p.window.prompt.setText("Finish the coordinates before inserting a point.")
                return
        i = i + 1 if rows else 0
        rows.insert(i, (xyz, 1, ""))
    elif i < 0 or not rows:
        return
    elif action == "delete":
        rows.pop(i)
    elif action == "unlink":
        rows[i] = (*rows[i][:2], "")
    elif action in ("up", "down"):
        j = i + (1 if action == "down" else -1)
        if not 0 <= j < len(rows):
            return
        rows[i], rows[j] = rows[j], rows[i]
        i = j
    table.fill(rows, i)


def plane(p, local, origin):
    if local == "View":
        f = p.window.view.camera
        return Frame(tuple(origin), f.x, f.y, f.z)
    f = p.d.active.frames[p.value("frame")]
    return Frame(
        tuple(origin), *(getattr(f, k) for k in {"XY": "xyz", "YZ": "yzx", "ZX": "zxy"}[local])
    )


def append_point(p, xyz, ref=""):
    """New stations go before an attached end, including a first end picked alone."""
    table = p.fields["points"]
    rows = table.records()
    i = len(rows) - int(bool(rows and p.spline_end_locked))
    rows.insert(i, (xyz, 1, ref))
    table.fill(rows, i)
    return i


def _insert(p, pos, hit):
    base = p.d.active.frames[p.value("frame")]
    ref = ""
    if hit:
        coords = hit.xyz
        if p.value("snap_associative"):
            ref = hit.link(p)
    else:
        support = plane(p, p.value("draw_plane"), base.o)
        h = quantities(p).read(p.value("level"), "length")
        coords = support.point(plane_point(p.window.view, pos, support, h))
    xyz = [number(n, p.d.units) for n in base.local_point(coords)]
    append_point(p, xyz, ref)
    p.grips.clear_hint()
    p.window.prompt.setText(p.window.tabs.caption("Point added. Click again to add more or drag a point."))


def _snap_hits(p, pos, bypass):
    """A View drag and a new point obey the same explicit snap and object filters."""
    if bypass:
        return []
    mode = p.grips.bar.mode
    hits = find(p, pos)
    if not hits and mode != "free" and (mode != "infer" or p.window.view.pick_filter != "all"):
        raise ValueError(p.window.tabs.caption("Choose a matching snap point or hold Alt."))
    return hits


def insert_at(p, pos):
    if not current(p):
        return
    try:
        mode = p.grips.bar.mode
        bypass = p.window.view.pick_modifiers & Qt.AltModifier
        hits = _snap_hits(p, pos, bypass)
        if len(hits) > 1:
            rows = p.fields["points"].records()
            choices = {hit.uid: hit for hit in hits}
            def choose(uid):
                if (not current(p) or rows != p.fields["points"].records()
                        or mode != p.grips.bar.mode):
                    return
                try:
                    if choices[uid] not in find(p, pos):
                        raise ValueError("Selection has changed. Pick again.")
                    _insert(p, pos, choices[uid])
                except PICK_ERRORS as exc:
                    p.window.prompt.setText(str(exc))
            p.window.selection.quick_pick(list(choices), consume=choose)
            return
        _insert(p, pos, hits[0] if hits else None)
    except PICK_ERRORS as exc:
        p.window.prompt.setText(str(exc))


class Grips(QWidget):
    """Paint over the original viewport. The filter consumes only explicit grip drags."""

    def __init__(self, p):
        self.panel = p
        self.view = p.window.view
        super().__init__(self.view)
        self.table = p.fields["points"]
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setGeometry(self.view.rect())
        self.xyz = []
        self.constraints = {}
        self.poles = []
        self.samples = []
        self.drag = None
        self.centers = {}
        self.crossings = {}
        self.snap = None
        self.bar = SnapBar(p)
        p.window.command_host.installEventFilter(self)
        self.view.installEventFilter(self)
        self.view.changed.connect(self.clear_hint)
        self.table.currentCellChanged.connect(self.selection)
        self.show()

    def selection(self, *args):
        i = self.table.currentRow()
        if 0 <= i < len(self.table.refs):
            ref = self.table.refs[i]
            if ref:
                if isinstance(ref, dict):
                    ref = ref["owner"]
                self.panel.window.prompt.setText(
                    f"Row {i + 1} follows {self.panel.window.title_for(ref)}. Release to move it."
                )
        self.update()

    def clear_hint(self, *_):
        self.snap = None
        self.update()

    def dispose(self):
        self.panel.window.command_host.removeEventFilter(self)
        self.bar.hide()
        self.bar.deleteLater()
        self.view.removeEventFilter(self)
        self.view.changed.disconnect(self.clear_hint)
        self.table.currentCellChanged.disconnect(self.selection)
        self.drag = None
        self.hide()
        self.deleteLater()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.Move, QEvent.Type.Resize):
            if obj is self.view:
                self.setGeometry(self.view.rect())
            self.bar.place()
        if obj is not self.view or self.panel.window.editor is not self.panel:
            return False
        if kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress):
            # Moving focus into a number field does not always emit an edit.
            rows = getattr(self.panel, "input_rows", None)
            if rows and rows.armed and not rows.current():
                rows.update()
        if kind == QEvent.Type.Leave:
            self.clear_hint()
        elif kind == QEvent.Type.MouseMove and not event.buttons():
            p = self.panel
            active = drawing(p)
            if active == self.bar.isHidden():
                self.bar.sync()
            hits = []
            if active and not (event.modifiers() & Qt.AltModifier):
                try:
                    hits = find(p, event.position())
                except PICK_ERRORS:
                    pass
            snap = hits[0] if len(hits) == 1 else None
            if self.snap != snap:
                self.snap = snap
                self.update()
            if active and not self.drag:
                # Do not prehighlight a datum axis under a visible arc center.
                self.view.set_hover(snap.uid if snap else "")
                self.view.setCursor(Qt.CrossCursor)
                return True
        if (
            kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
            and event.button() == Qt.MouseButton.LeftButton
        ):
            if self.panel.spline_pick or getattr(getattr(self.panel, "input_rows", None), "armed", ""):
                return False
            pos = event.position()
            hit = sorted(
                ((self.view.project(p) - pos).manhattanLength(), i) for i, p in enumerate(self.xyz)
            )
            if not hit or hit[0][0] > 11:
                return False
            i = hit[0][1]
            if len(hit) > 1 and abs(hit[1][0] - hit[0][0]) < 0.5:
                selected = self.table.currentRow()
                if selected not in {i for d, i in hit if d - hit[0][0] < 0.5}:
                    self.panel.window.prompt.setText(
                        "Overlapping points. Select the intended row first."
                    )
                    return True
                i = selected
            self.table.setCurrentCell(i, 0)
            if i in self.table.locked:
                self.panel.window.prompt.setText(
                    "This row follows a datum or adjoining curve. Edit its parent or release the link."
                )
                return True
            self.drag = (i, pos, tuple(self.xyz[i]), self.table.coordinates(i))
            return True
        if self.drag and kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
            released = kind == QEvent.Type.MouseButtonRelease
            if released or event.buttons() & Qt.MouseButton.LeftButton:
                try:
                    self.move_point(event.position(), released, bool(event.modifiers() & Qt.AltModifier))
                except PICK_ERRORS as exc:
                    i, _, _, raw = self.drag
                    if i < self.table.rowCount() and raw != self.table.coordinates(i):
                        self.table.update_xyz(i, raw)
                    self.clear_hint()
                    self.panel.window.prompt.setText(str(exc))
                if released:
                    self.drag = None
                    self.clear_hint()
                return True
            self.drag = None
        return False

    def move_point(self, pos, released=False, bypass=False):
        p = self.panel
        i, start, origin, raw = self.drag
        if i >= self.table.rowCount() or not current(p):
            return
        if (pos - start).manhattanLength() < 1:
            if raw != self.table.coordinates(i):
                self.table.update_xyz(i, raw)
            return
        base = p.d.active.frames[p.value("frame")]
        mode = p.value("movement")
        # Free movement can land on real 3D geometry. Axis and plane movement
        # retain their existing constraints and never acquire an off-plane link.
        hits = _snap_hits(p, pos, bypass) if mode == "View" else []
        if len(hits) > 1:
            raise ValueError("Overlapping snap points. Choose a specific snap type.")
        hit = hits[0] if hits else None
        if hit:
            location = hit.xyz
        elif len(mode) == 1:
            direction = getattr(base, mode.lower())
            sight = self.view.camera.z
            if self.view.perspective:
                eye = add(self.view.focus, mul(sight, self.view.eye_distance))
                sight = sub(eye, origin)
            # Project onto a plane through the axis, facing the eye at the grab point.
            # A fixed pixels-per-unit estimate drifts along a receding axis.
            try:
                support = basis(origin, direction, cross(sight, direction))
            except ValueError as exc:
                raise ValueError("Turn the view to see this movement axis") from exc
            step = (
                plane_point(self.view, pos, support)[0] - plane_point(self.view, start, support)[0]
            )
            location = add(origin, mul(direction, step))
        else:
            support = plane(p, mode, origin)
            mouse = plane_point(self.view, pos, support)
            initial = plane_point(self.view, start, support)
            location = support.point(tuple(a - b for a, b in zip(mouse, initial)))
        values = base.local_point(location)
        old = base.local_point(origin)
        coords = list(raw)
        for j, (a, b) in enumerate(zip(old, values)):
            if abs(a - b) > 1e-9:
                if not NUMBER.fullmatch(raw[j]):
                    raise ValueError(
                        "Edit the coordinate formula in the table to preserve its link."
                    )
                coords[j] = number(b, p.d.units)
        if hit and released and p.value("snap_associative"):
            if not all(NUMBER.fullmatch(cell) for cell in raw):
                raise ValueError("Edit the coordinate formula in the table to preserve its link.")
            rows = self.table.records()
            rows[i] = (coords, rows[i][1], hit.link(p))
            self.table.fill(rows, i)
        elif coords != self.table.coordinates(i):
            self.table.update_xyz(i, coords)
        self.snap = hit
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        def polyline(points, closed=False):
            line = [self.view.project(p) for p in points]
            if len(line) > 1:
                painter.drawPolyline(QPolygonF(line + line[: int(closed)]))

        try:
            periodic = self.panel.value("closed")
            if self.samples:
                painter.setPen(QPen(QColor("#8f659e"), 1))
                for a, b in self.samples:
                    painter.drawLine(self.view.project(a), self.view.project(b))
                polyline([b for _, b in self.samples])
            if self.poles:
                painter.setPen(QPen(QColor("#4c7386"), 1.15, Qt.PenStyle.DashLine))
                polyline(self.poles, periodic)
            if self.panel.value("polygon"):
                painter.setPen(QPen(QColor("#137d84"), 1.3, Qt.PenStyle.DashLine))
                polyline(self.xyz, periodic)
            for i, pt in enumerate(self.xyz):
                q = self.view.project(pt)
                active = i == self.table.currentRow()
                painter.setPen(QPen(QColor("#ffffff"), 1.6))
                painter.setBrush(
                    QColor(
                        "#eb7026" if active else "#156975" if i in self.table.locked else "#2e73a9"
                    )
                )
                size = 6 if active else 4.5
                if i in self.table.locked:
                    painter.drawRect(QRectF(q.x() - size, q.y() - size, 2 * size, 2 * size))
                else:
                    painter.drawEllipse(q, size, size)
                if len(self.xyz) < 41 or active or i in self.constraints:
                    tag = str(i + 1)
                    if i in self.constraints:
                        tag += "  " + self.constraints[i]
                    metrics = painter.fontMetrics()
                    width = metrics.horizontalAdvance(tag) + 8
                    height = metrics.height() + 2
                    region = QRectF(q.x() + 7, q.y() - height - 4, width, height)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor("#125b65" if i in self.constraints else "#304657"))
                    painter.drawRoundedRect(region, 2, 2)
                    painter.setPen(QColor("white"))
                    painter.drawText(region, Qt.AlignCenter, tag)
            if self.snap is not None:
                q = self.view.project(self.snap.xyz)
                painter.setBrush(Qt.NoBrush)
                painter.setPen(QPen(QColor("#ffffff"), 4))
                painter.drawEllipse(q, 7, 7)
                painter.setPen(QPen(QColor("#007865"), 2))
                painter.drawEllipse(q, 7, 7)
                painter.drawLine(q-QPointF(10,0), q+QPointF(10,0))
                painter.drawLine(q-QPointF(0,10), q+QPointF(0,10))
                kind = {"start": "end", "vertex": "point"}.get(self.snap.kind, self.snap.kind)
                text = self.panel.window.tabs.caption(MODES[kind])
                metrics = painter.fontMetrics()
                width, height = metrics.horizontalAdvance(text) + 14, metrics.height() + 6
                candidates = [QRectF(x, y, width, height)
                              for y in (q.y()+14, q.y()-height-14)
                              for x in (q.x()+14, q.x()-width-14)]
                usable = [box for box in candidates if self.rect().contains(box.toAlignedRect())]
                occupied = [*self.view.tags, QRectF(self.bar.geometry())]
                tag = min(usable or candidates,
                          key=lambda box: sum(box.intersects(other) for other in occupied))
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#006954"))
                painter.drawRoundedRect(tag, 2, 2)
                painter.setPen(QColor("white"))
                painter.drawText(tag, Qt.AlignCenter, text)
        finally:
            painter.end()
