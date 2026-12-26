"""Plane grid editor and bounded, orthographic grid display."""

from math import ceil, cos, floor, hypot, remainder, sin

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.grid import DEFAULTS, PLANES

PENS = {
    "solid": Qt.PenStyle.SolidLine,
    "dashed": Qt.PenStyle.DashLine,
    "dotted": Qt.PenStyle.DotLine,
    "dash_dot": Qt.PenStyle.DashDotLine,
}


def color_field(value):
    field = QLineEdit("" if value == "auto" else value)
    field.setPlaceholderText("Auto")
    field.setToolTip("Choose a color or enter #RRGGBB. Clear to follow the plane color.")
    swatch = field.addAction(QIcon(), QLineEdit.ActionPosition.TrailingPosition)
    swatch.setToolTip("Choose line color")

    def update():
        color = QColor(field.text().strip())
        tile = QPixmap(14, 14)
        tile.fill(color if color.isValid() else QColor("#597991"))
        swatch.setIcon(QIcon(tile))

    def choose():
        color = QColorDialog.getColor(QColor(field.text().strip() or "#597991"), field)
        if color.isValid():
            field.setText(color.name())

    update()
    field.textChanged.connect(update)
    swatch.triggered.connect(choose)
    return field


class GridOptions(QWidget):
    changed = Signal()

    def __init__(self, initial_dict, parent=None, *, csys=False):
        super().__init__(parent)
        values = DEFAULTS | (initial_dict or {})
        self.fields = {}
        self.planes = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.toggle = QToolButton()
        self.toggle.setText("Grid settings")
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setCheckable(True)
        self.toggle.setArrowType(Qt.ArrowType.RightArrow)
        layout.addWidget(self.toggle)
        self.panel = QWidget()
        layout.addWidget(self.panel)
        self.panel.hide()
        self.toggle.toggled.connect(self.expand)
        grid = QGridLayout(self.panel)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(5)
        for column in (1, 2):
            grid.setColumnStretch(column, 1)

        def put(key, widget, row, column=1, span=2):
            self.fields[key] = widget
            widget.setObjectName(key)
            widget.setAccessibleName("Grid " + key.replace("_", " "))
            grid.addWidget(widget, row, column, 1, span)

        if csys:
            row = QHBoxLayout()
            for plane in PLANES:
                box = QCheckBox(plane)
                box.setChecked(plane in values["planes"])
                self.planes[plane] = box
                row.addWidget(box)
            grid.addWidget(QLabel("Planes"), 0, 0)
            grid.addLayout(row, 0, 1, 1, 2)
        grid.addWidget(QLabel("Origin X, Y"), 1, 0)
        for col, key in enumerate(("origin_x", "origin_y"), 1):
            edit = QLineEdit(str(values[key]))
            edit.setToolTip("Offset along local " + key[-1].upper() + " in part units")
            put(key, edit, 1, col, 1)
        grid.addWidget(QLabel("Rotation °"), 2, 0)
        put("rotation", QLineEdit(str(values["rotation"])), 2)
        for row, key, label, tip in (
            (3, "major_every", "Major every", "Number of grid spacings between major lines"),
            (4, "subdivisions", "Divisions", "Equal divisions of each grid spacing"),
        ):
            grid.addWidget(QLabel(label), row, 0)
            count = QSpinBox()
            count.setRange(1, 100)
            count.setToolTip(tip)
            count.setValue(values[key])
            put(key, count, row)
        for row, pairs in enumerate(
            (
                (("show_major", "Major lines"), ("on_top", "Draw on top")),
                (("show_origin", "Mark origin"), ("show_labels", "Local labels")),
            ),
            5,
        ):
            line = QHBoxLayout()
            for key, title in pairs:
                box = QCheckBox(title)
                box.setChecked(values[key])
                self.fields[key] = box
                line.addWidget(box)
            grid.addLayout(line, row, 0, 1, 3)
        for row, title in enumerate(("Color", "Style", "Width · px"), 8):
            grid.addWidget(QLabel(title), row, 0)
        for col, group in enumerate(("major", "minor"), 1):
            grid.addWidget(QLabel(group.title()), 7, col)
            put(group + "_color", color_field(values[group + "_color"]), 8, col, 1)
            style = QComboBox()
            for key in PENS:
                style.addItem(key.replace("_", " ").capitalize(), key)
            style.setCurrentIndex(style.findData(values[group + "_style"]))
            put(group + "_style", style, 9, col, 1)
            width = QDoubleSpinBox()
            width.setRange(0.25, 6.0)
            width.setSingleStep(0.25)
            width.setValue(values[group + "_width"])
            put(group + "_width", width, 10, col, 1)

        for widget in (*self.fields.values(), *self.planes.values()):
            if isinstance(widget, QLineEdit):
                signal = widget.textChanged
            elif isinstance(widget, QCheckBox):
                signal = widget.toggled
            elif isinstance(widget, QComboBox):
                signal = widget.currentIndexChanged
            else:
                signal = widget.valueChanged
            signal.connect(lambda *_: self.changed.emit())

    def expand(self, opened):
        self.toggle.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        self.panel.setVisible(opened)

    def value(self):
        values = {}
        for key, widget in self.fields.items():
            if isinstance(widget, QLineEdit):
                value = widget.text().strip()
                if key.endswith("_color") and not value:
                    value = "auto"
            elif isinstance(widget, QCheckBox):
                value = widget.isChecked()
            elif isinstance(widget, QComboBox):
                value = widget.currentData()
            else:
                value = widget.value()
            values[key] = value
        if self.planes:
            values["planes"] = [key for key, box in self.planes.items() if box.isChecked()]
        return values


def _lines(lo, hi, shift, separation, spacing, options):
    """Thin by whole intervals, keeping the grid anchored even outside the patch."""
    divisions = options["subdivisions"]
    period = options["major_every"] * divisions
    pitch = spacing / divisions
    minimum = max((hi - lo) / 180, 4 / separation)
    if pitch >= minimum:
        stride = 1
    elif spacing >= minimum:
        stride = divisions
    else:
        stride = period * ceil(minimum / (spacing * options["major_every"]))
    step = pitch * stride
    phase = remainder(shift, step)
    origin = round(shift / step)
    for number in range(ceil((lo - phase) / step), floor((hi - phase) / step) + 1):
        index = (number - origin) * stride
        yield phase + number * step, index * pitch, index % period == 0


def _pen(options, group, ink):
    value = options[group + "_color"]
    color = QColor(ink if value == "auto" else value)
    if value == "auto":
        color.setAlpha(85 if group == "major" else 58)
    return QPen(color, options[group + "_width"], PENS[options[group + "_style"]])


def draw_grid(view, f, width, height, spacing, options, ink, *, center_xy=(0, 0)):
    """Draw in the plane's local XY, clipped to the patch and the current painter clip."""
    if spacing < 1e-12 or view.scale <= 0:
        return
    painter = view.p
    base = view.project(f.o)
    x = view.project(f.point((1, 0, 0))) - base
    y = view.project(f.point((0, 1, 0))) - base
    cx, cy = center_xy
    center = base + x * cx + y * cy
    c, s = cos(options["rotation"]), sin(options["rotation"])
    u, v = x * c + y * s, y * c - x * s
    det = u.x() * v.y() - v.x() * u.y()
    if abs(det) <= 1e-10 * view.scale**2:
        return
    ox, oy = options["origin_x"] - cx, options["origin_y"] - cy
    du, dv = ox * c + oy * s, oy * c - ox * s
    a, b = x * (width / 2), y * (height / 2)
    clip = QPainterPath()
    clip.addPolygon(QPolygonF([center - a - b, center + a - b, center + a + b, center - a + b]))
    viewport = QRectF(painter.viewport())
    if not clip.boundingRect().intersects(viewport):
        return
    # Restrict the iteration range to the visible part, including at extreme zoom.
    corners = [point - center for point in QPolygonF(viewport)]

    def limits(span, vec, area):
        coords = [(pt.x() * vec.y() - pt.y() * vec.x()) / area for pt in corners]
        return max(-span / 2, min(coords)), min(span / 2, max(coords))

    ul = limits(abs(c) * width + abs(s) * height, v, det)
    vl = limits(abs(s) * width + abs(c) * height, u, -det)
    lines = {"major": [], "minor": []}
    labels = []
    font = painter.fontMetrics()
    for normal, along, bounds, ends, shift, zero in (
        (u, v, ul, vl, du, dv),
        (v, u, vl, ul, dv, du),
    ):
        separation = abs(det) / hypot(along.x(), along.y())
        for pos, value, major in _lines(*bounds, shift, separation, spacing, options):
            pt = center + normal * pos
            group = "major" if major and options["show_major"] else "minor"
            lines[group].append(QLineF(pt + along * ends[0], pt + along * ends[1]))
            if options["show_labels"] and major and ends[0] <= zero <= ends[1]:
                text = f"{value / options['unit_scale']:.5g}"
                p = pt + along * zero + QPointF(5, 4)
                box = QRectF(p.x(), p.y(), font.horizontalAdvance(text) + 5, font.height())
                if clip.contains(box) and not any(box.intersects(r) for r, _ in labels):
                    labels.append((box, text))
    painter.save()
    try:
        painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        for group in ("minor", "major"):
            if lines[group]:
                painter.setPen(_pen(options, group, ink))
                painter.drawLines(lines[group])
        painter.setPen(QPen(QColor(ink), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if options["show_origin"]:
            painter.drawEllipse(center + x * ox + y * oy, 4, 4)
        for box, text in labels:
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
    finally:
        painter.restore()
