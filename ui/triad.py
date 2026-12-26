"""Seven-grip dynamic CSYS. The drag basis is fixed at mouse-down."""

from dataclasses import dataclass
from math import atan2, cos, degrees, hypot, pi, remainder, sin, tau

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen, QPolygonF

from core.frames import children, dot, sub
from core.units import UNITS

COLORS = dict(X="#c63e30", Y="#087d55", Z="#2166cc")
ORIGIN = "origin"


def length(v):
    return hypot(v.x(), v.y())


def cross2(a, b):
    return a.x() * b.y() - a.y() * b.x()


def projected(camera, v):
    return QPointF(dot(camera.x, v), -dot(camera.y, v))


def segment_distance(p, v):
    return length(p - v * max(0, min(1, QPointF.dotProduct(p, v) / QPointF.dotProduct(v, v))))


def grip_name(key):
    if key == ORIGIN:
        return "Move origin"
    return ("Rotate about " if key.startswith("r") else "Move along ") + key[-1]


@dataclass
class Dial:
    u: QPointF
    v: QPointF
    start: float
    radius: float

    def at(self, t):
        return (self.u * cos(t) + self.v * sin(t)) * self.radius

    def angle(self, p):
        return atan2(cross2(self.u, p), cross2(p, self.v))


def layout_grips(camera, frame, shift=QPointF()):
    """Spread the controls without changing the model axes or their scale."""
    arrows = {}
    directions = {}
    rods = {}
    for k, basis in children(frame).items():
        if k not in ("X", "Y", "Z"):
            continue
        a = projected(camera, basis.z)
        directions[k] = a
        if length(a) >= 0.16:
            rods[k] = a / length(a)
    for k in "XYZ":
        if k not in rods:
            # End-on axis. Choose the least crowded available direction.
            candidates = [QPointF(cos(t * pi / 12), sin(t * pi / 12)) for t in range(24)]
            rods[k] = max(candidates, key=lambda d: min(length(d - v) for v in rods.values()))
            directions[k] = rods[k]
        end = rods[k] * 99
        if any(length(end - other) < 26 for other in arrows.values()):
            end = rods[k] * 67
        arrows[k] = end

    dials = {}
    chosen = []
    for k in "XYZ":
        basis = children(frame)[k]
        u = projected(camera, basis.x)
        v = projected(camera, basis.y)
        if abs(cross2(u, v)) < 0.26:
            # A nearly edge-on ring would project to a line.
            u, v = QPointF(1, 0), QPointF(0, -1)
        dial = Dial(u, v, 0.0, 69.0)

        def score(t, dial=dial):
            p = dial.at(t)
            clearance = min(
                [segment_distance(p + shift, end) for end in arrows.values()]
                + [length(p - q) for q in chosen]
                + [length(p) * 0.72]
            )
            return clearance + 3 * cos(t - pi / 4)

        dial.start = max((i * tau / 48 for i in range(48)), key=score)
        chosen.append(dial.at(dial.start))
        dials[k] = dial
    return arrows, directions, dials


class Triad:
    """Screen geometry and drag math only. The editor owns the uncommitted moves."""

    def __init__(self, panel, *, rotations=True):
        self.panel = panel
        self.rotations = rotations
        self.frame = None
        self.owner = None
        self.grips = {}
        self.hover = None
        self.active = None
        self.snapped = None
        self.cache = None
        self.dragged = False
        self.rotation_center = None

    def bind(self, frame, owner, *, rotation_center=None):
        self.frame = frame
        self.owner = owner
        self.rotation_center = rotation_center
        if self.panel.entry is not None:
            self.panel.entry.position()

    def draw(self, view):
        p = view.p
        p.save()
        try:
            self._paint(view, p)
        finally:
            p.restore()

    def _paint(self, view, p):
        center = view.project(self.frame.o)
        c = QPointF(
            max(122, min(view.width() - 122, center.x())),
            max(122, min(view.height() - 122, center.y())),
        )
        self.center = c
        dial_center = c
        if self.rotation_center is not None:
            pole = view.project(self.rotation_center)
            dial_center = QPointF(
                max(90, min(view.width() - 90, pole.x())),
                max(90, min(view.height() - 90, pole.y())),
            )
            p.setPen(QPen(QColor("#94511b"), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(c, dial_center)
            gap = length(pole - dial_center)
            if gap > 0.5:
                p.drawLine(
                    dial_center, dial_center + (pole - dial_center) * min(1, 2 * view.width() / gap)
                )
            p.setPen(QPen(QColor("#94511b"), 2))
            p.setBrush(QColor("#fff9ee"))
            p.drawEllipse(dial_center, 5, 5)
        self.dial_center = dial_center
        shift = dial_center - c
        key = (view.camera, self.frame.x, self.frame.y, self.frame.z, shift)
        if self.cache != key:
            self.arrows, self.directions, self.dials = layout_grips(view.camera, self.frame, shift)
            if not self.rotations:
                self.dials = {}
            self.cache = key
        self.grips = {ORIGIN: c}
        if length(center - c) > 0.5:
            p.setPen(QPen(QColor("#457487"), 1.6, Qt.PenStyle.DashLine))
            p.drawLine(c, c + (center - c) * min(1, 2 * view.width() / length(center - c)))
        focus = self.active or self.hover
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        white = QColor("#ffffff")
        for axis, endpoint in self.arrows.items():
            end = c + endpoint
            self.grips[axis] = end
            color = QColor(COLORS[axis])
            vec = endpoint / length(endpoint)
            side = QPointF(-vec.y(), vec.x())
            tip = QPolygonF([end + vec * 5, end - vec * 12 + side * 7, end - vec * 12 - side * 7])
            p.setPen(QPen(white, 7))
            p.drawLine(c, end)
            p.setPen(QPen(color, 5 if focus == axis else 3.5))
            p.drawLine(c, end)
            p.setPen(QPen(white, 1.4))
            p.setBrush(color)
            p.drawPolygon(tip)
            label = end + vec * 16
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(white)
            p.drawEllipse(label, 10, 10)
            p.setPen(color)
            p.drawText(
                QRectF(label.x() - 10, label.y() - 10, 20, 20), Qt.AlignmentFlag.AlignCenter, axis
            )
        for axis, dial in self.dials.items():
            key = "r" + axis
            color = QColor(COLORS[axis])
            moving = self.active == key
            if moving:
                dial = self.drag_dial
            angle = dial.start + (self.turn if moving else 0.0)
            grip = dial_center + dial.at(angle)
            self.grips[key] = grip
            half = pi if focus == key else 0.39
            steps = 96 if focus == key else 18
            arc = QPolygonF(
                [
                    dial_center + dial.at(angle + half * (2 * i / steps - 1))
                    for i in range(steps + 1)
                ]
            )
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(white, 5))
            p.drawPolyline(arc)
            p.setPen(QPen(color, 2.8))
            p.drawPolyline(arc)
            if moving:
                p.setPen(QPen(color, 1.5, Qt.PenStyle.DashLine))
                p.drawLine(dial_center, grip)
            p.setPen(QPen(white, 2))
            p.setBrush(color)
            radius = 10 if focus == key else 8
            p.drawEllipse(grip, radius, radius)
            p.setBrush(white)
            p.drawEllipse(grip, 2, 2)
        p.setPen(QPen(white, 2.2))
        p.setBrush(QColor("#db710a"))
        radius = 12 if focus == ORIGIN else 10
        p.drawEllipse(c, radius, radius)
        p.setBrush(white)
        p.drawEllipse(c, 2, 2)
        if focus:
            text = grip_name(focus)
            if self.snapped:
                text += "  ·  " + self.snapped
            elif self.active and self.dragged:
                text += "   " + self.panel.readout()
            width = min(p.fontMetrics().horizontalAdvance(text) + 20, view.width() - 16)
            rect = QRectF(
                max(8, min(view.width() - width - 8, c.x() - width / 2)),
                min(view.height() - 30, c.y() + 120),
                width,
                26,
            )
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#15374d"))
            p.drawRoundedRect(rect, 5, 5)
            p.setPen(white)
            p.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter,
                p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(width) - 10),
            )

    def hit(self, p):
        if not self.grips:
            return None
        closest = min(self.grips, key=lambda k: length(p - self.grips[k]))
        if length(p - self.grips[closest]) <= 13:
            return closest
        # The colored shafts also constrain the motion.
        for axis, arrow in self.arrows.items():
            if segment_distance(p - self.center, arrow) <= 5:
                return axis
        return None

    def begin(self, view, key, pos):
        self.active = key
        self.start = pos
        self.initial = self.frame
        self.camera = view.camera
        self.scale = view.scale
        self.dragged = False
        self.snapped = None
        if key.startswith("r"):
            self.drag_dial = self.dials[key[-1]]
            self.turn = 0.0
            self.radial = self.grips[key] - self.dial_center
            self.last = self.drag_dial.angle(self.radial)
        elif key != ORIGIN:
            self.per_mm = self.directions[key] * view.scale
        self.panel.begin(key)
        view.update()

    def move(self, view, pos, modifiers):
        delta = pos - self.start
        if not self.dragged and length(delta) < 2:
            return
        self.dragged = True
        key = self.active
        step = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        scale = UNITS[self.panel.units][0]
        if key == ORIGIN:
            world = self.camera.vector((delta.x() / self.scale, -delta.y() / self.scale, 0))
            target = None
            self.snapped = None
            if self.panel.snap.isChecked() and not modifiers & Qt.KeyboardModifier.ControlModifier:
                target = self.panel.snap_target(view, view.project(self.initial.o) + delta)
            if target:
                point, self.snapped = target
                world = sub(point, self.initial.o)
            result = [v / scale for v in self.initial.local_vector(world)]
            if step and not target:
                result = [round(x) for x in result]
        elif key.startswith("r"):
            radial = self.radial + delta
            if length(radial) > 4:
                angle = self.drag_dial.angle(radial)
                self.turn += remainder(angle - self.last, tau)
                self.last = angle
            value = degrees(self.turn)
            result = [5 * round(value / 5) if step else value]
        else:
            direction = self.per_mm
            value = (
                QPointF.dotProduct(delta, direction)
                / QPointF.dotProduct(direction, direction)
                / scale
            )
            result = [round(value) if step else value]
        self.panel.set_values(result)

    def end(self):
        self.active = None
        self.snapped = None
        self.hover = None
        self.panel.focus_value(not self.dragged)
