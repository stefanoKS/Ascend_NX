"""Screen controls for one datum preview parameter, in mm or radians."""

from math import atan2, cos, hypot, isfinite, remainder, sin, tau

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from core.frames import dot

_TEAL = QColor("#007875")
_ORANGE = QColor("#d45f09")
_WHITE = QColor("#ffffff")
_RADIUS = 52
_REACH = 78


def _length(v):
    return hypot(v.x(), v.y())


def _cross(a, b):
    return a.x() * b.y() - a.y() * b.x()


def _direction(camera, v):
    return QPointF(dot(camera.x, v), -dot(camera.y, v))


def _pivot(p, projected, margin):
    """Keep the grip accessible at the viewport edge. A leader marks any displacement."""
    rect = p.viewport()

    def inset(x, lo, size):
        border = min(size / 2, margin)
        return min(lo + size - border, max(lo + border, x))

    center = QPointF(
        inset(projected.x(), rect.x(), rect.width()),
        inset(projected.y(), rect.y(), rect.height()),
    )
    offset = projected - center
    if _length(offset) > 0:
        # A remote pivot may project billions of pixels outside the painter's range.
        end = center + offset * min(1, hypot(rect.width(), rect.height()) / _length(offset))
        p.setPen(QPen(_TEAL, 1.4, Qt.PenStyle.DashLine))
        p.drawLine(center, end)
        p.setBrush(_TEAL)
        p.drawEllipse(end, 2.5, 2.5)
    return center


class Handle:
    """Draw before hit testing. Retain the pressed handle until the drag finishes."""

    def __init__(self, kind, axis, value, flip=False):
        if kind not in ("translate", "rotate") or not isfinite(value):
            raise ValueError("Expected an offset or rotation with a finite value")
        self.kind, self.axis, self.value, self.flip = kind, axis, value, flip
        self._sign = -1 if flip else 1
        self.knob = self.pivot = None

    def draw(self, view):
        p = view.p
        p.save()
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            margin = _RADIUS + 12 if self.kind == "rotate" else _REACH + 23
            self.pivot = _pivot(p, view.project(self.axis.o), margin)
            if self.kind == "rotate":
                self._dial(p, view.camera)
            else:
                self._arrow(p, view.camera, view.scale)
            p.setPen(QPen(_WHITE, 2))
            p.setBrush(_TEAL)
            p.drawEllipse(self.pivot, 5, 5)
            p.setBrush(_ORANGE)
            p.drawEllipse(self.knob, 7, 7)
            p.setBrush(_WHITE)
            p.drawEllipse(self.knob, 1.3, 1.3)
        finally:
            p.restore()

    def _dial(self, p, camera):
        u, v = _direction(camera, self.axis.x), _direction(camera, self.axis.y)
        if abs(_cross(u, v)) < 0.28:
            # A nearly edge-on ellipse is ambiguous. Show a face-on dial instead.
            u, v = QPointF(1, 0), QPointF(0, -1)
        self._u, self._v = u, v

        def point(angle):
            return self.pivot + (u * cos(angle) + v * sin(angle)) * _RADIUS

        def arc(sweep):
            return QPolygonF([point(sweep * i / 72) for i in range(73)])

        angle = self.value * self._sign
        self.knob = point(angle)
        ring = arc(tau)
        p.setPen(QPen(_WHITE, 3.6))
        p.drawPolyline(ring)
        p.setPen(QPen(_TEAL, 1.6))
        p.drawPolyline(ring)
        p.setPen(QPen(_TEAL, 1.2, Qt.PenStyle.DashLine))
        p.drawLine(self.pivot, point(0))
        p.setPen(QPen(_ORANGE, 3))
        p.drawPolyline(arc(max(-tau, min(tau, angle))))
        p.setPen(QPen(_ORANGE, 1.8))
        p.drawLine(self.pivot, self.knob)

    def _arrow(self, p, camera, scale):
        direction = _direction(camera, self.axis.z)
        if _length(direction) < 0.2:
            # For an end-on axis, up means toward the viewer.
            direction = QPointF(0, -1 if dot(self.axis.z, camera.z) > 0 else 1)
        self._per_mm = direction * scale
        unit = direction / _length(direction)
        side = QPointF(-unit.y(), unit.x())
        length = max(-_REACH, min(_REACH, self.value * self._sign * _length(self._per_mm)))
        foot = self.pivot + unit * length
        # Offset the grip to one side so zero can be crossed without covering the pivot.
        self.knob = foot + side * 18
        forward = unit * (self._sign if self.value >= 0 else -self._sign)
        tip = self.pivot + forward * max(34, abs(length) + 16)
        p.setPen(QPen(_WHITE, 4.5))
        p.drawLine(self.pivot, tip)
        p.setPen(QPen(_TEAL, 2.4))
        p.drawLine(self.pivot, tip)
        p.setBrush(_TEAL)
        base = tip - forward * 9
        p.drawPolygon(QPolygonF([tip, base + side * 3.5, base - side * 3.5]))
        p.setPen(QPen(_ORANGE, 2))
        p.drawLine(foot, self.knob)

    def hit(self, pos):
        return self.knob is not None and _length(pos - self.knob) <= 10

    def begin(self, pos):
        self._press = QPointF(pos)
        if self.kind == "translate":
            self._drag_axis = self._per_mm
        else:
            self._radial = self.knob - self.pivot
            self._drag_u, self._drag_v = self._u, self._v
            self._last = self._angle(self._radial)
            self._turn = 0.0

    def _angle(self, radial):
        # Invert the projected basis. Its common determinant cancels in angle differences.
        return atan2(_cross(self._drag_u, radial), _cross(radial, self._drag_v))

    def move(self, pos):
        """Return the updated editor value, leaving its reverse switch untouched."""
        delta = pos - self._press
        if self.kind == "translate":
            d = self._drag_axis
            change = QPointF.dotProduct(delta, d) / QPointF.dotProduct(d, d)
        else:
            radial = self._radial + delta
            if _length(radial) >= 4:
                angle = self._angle(radial)
                self._turn += remainder(angle - self._last, tau)
                self._last = angle
            change = self._turn
        return self.value + self._sign * change
