"""Common disposable feedback for curve definitions inside the part task."""

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core.cad_values import point
from core.units import UNITS
from modeling.fields import DEFAULTS
from . import curve_division, composite_path, helix_options

MODULES = {"divide_curve": curve_division, "composite": composite_path, "helix": helix_options}


def split(p):
    p.path_extra = {k: p.args.pop(k) for k in tuple(p.args) if k not in DEFAULTS[p.kind]}
    MODULES[p.kind].split(p)


def mount(p):
    MODULES[p.kind].mount(p)
    p.path_markers = PathMarkers(p.window.view)


def arguments(p):
    p.path_markers.show_points([])
    p.show_dims.setText("Edit values in view")
    data = MODULES[p.kind].arguments(p, {k: p.value(k) for k in p.args})
    return data


def dimensions(p, args, model, dims, uid):
    dims.clear()
    shape = model.shapes[uid]
    sites = [tuple(point(v)) for v in shape.Vertexes]
    for key, ix, dx, dy in MODULES[p.kind].dimensions:
        if key in args and sites:
            pt = sites[ix]
            dims[key] = (pt, pt, dx, dy)


def status(p, c):
    shape = c.model.parts[p.d.target].shapes[c.uid]
    points = MODULES[p.kind].markers(shape)
    p.path_markers.show_points(points)
    info = MODULES[p.kind].summary(p, c, shape)
    length = sum(edge.Length for edge in shape.Edges) if p.kind == "composite" else shape.Length
    return f"{info} · {length / UNITS[p.d.units][0]:.7g} {p.d.units}"


class PathMarkers(QWidget):
    def __init__(self, view):
        self.view = view
        super().__init__(view)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.points = []
        self.view.changed.connect(self.refresh)
        self.refresh()
        self.show()

    def refresh(self):
        self.setGeometry(self.view.rect())
        self.update()

    def show_points(self, points):
        self.points = points
        self.refresh()

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for i, pt in enumerate(self.points):
                pixel = self.view.project(pt)
                painter.setBrush(QColor("#c65b1d" if i == 0 else "#126f79"))
                painter.setPen(QPen(QColor("#ffffff"), 1.5))
                painter.drawEllipse(pixel, 4, 4)
                if len(self.points) <= 20:
                    painter.setPen(QColor("#234153"))
                    painter.drawText(pixel + QPointF(6, -5), str(i + 1))
        finally:
            painter.end()

    def dispose(self):
        self.view.changed.disconnect(self.refresh)
        self.hide()
        self.deleteLater()
