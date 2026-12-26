"""Draw local motion arrows and rotation arcs directly in work coordinates."""

from math import cos, hypot, pi, sin
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF
from core.frames import along, add, mul

SLIDE = QColor("#1468b4")
TURN = QColor("#ac3683")


def _length(p):
    return hypot(p.x(), p.y())


def _head(p, a, b, color):
    v = b - a
    if _length(v) < 0.1:
        return
    u = v / _length(v)
    n = QPointF(-u.y(), u.x())
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPolygon(QPolygonF([b, b - u * 9 + n * 4, b - u * 9 - n * 4]))
    p.setBrush(Qt.BrushStyle.NoBrush)


def _line(p, points, color):
    path = QPolygonF(points)
    p.setPen(QPen(QColor(250, 253, 255, 210), 4.8))
    p.drawPolyline(path)
    p.setPen(QPen(color, 2.5))
    p.drawPolyline(path)
    _head(p, points[1], points[0], color)
    _head(p, points[-2], points[-1], color)


def draw(view, axes):
    p = view.p
    p.save()
    try:
        for axis in axes:
            center = view.project(axis.origin)
            if not (
                -110 <= center.x() <= view.width() + 110
                and -110 <= center.y() <= view.height() + 110
            ):
                continue
            step = 1 / max(0.000001, view.scale)
            delta = view.project(add(axis.origin, mul(axis.direction, step))) - center
            length = _length(delta)
            if axis.kind == "Slide":
                if length < 0.04:
                    # Nearly parallel to sight. Mark an axis through the screen.
                    p.setBrush(QColor(251, 253, 255, 225))
                    p.setPen(QPen(SLIDE, 2.5))
                    p.drawEllipse(center, 13, 13)
                    p.setBrush(SLIDE)
                    p.drawEllipse(center, 2.2, 2.2)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                else:
                    offset = delta * (52 / length)
                    _line(p, [center - offset, center + offset], SLIDE)
                continue
            frame = along(axis.origin, axis.direction)
            x = view.project(frame.point((step, 0, 0))) - center
            y = view.project(frame.point((0, step, 0))) - center
            scale = 32 / max(0.000001, _length(x), _length(y))
            arc = []
            for i in range(41):
                t = pi * (0.14 + 1.60 * i / 40)
                arc.append(center + (x * cos(t) + y * sin(t)) * scale)
            if length > 0.04:
                tick = delta * (36 / length)
                p.setPen(QPen(TURN, 1.4, Qt.PenStyle.DashLine))
                p.drawLine(center - tick, center + tick)
            p.setPen(QPen(TURN, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(center, 4, 4)
            _line(p, arc, TURN)
    finally:
        p.restore()
