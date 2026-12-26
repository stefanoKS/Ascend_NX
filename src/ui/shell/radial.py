"""Pointer-driven command palette rendered inside the modeling view."""

from math import atan2, hypot, sin, cos, pi
from PySide6.QtCore import Qt, QPointF, QRectF, QRect
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ui.style import icon


class Wheel(QWidget):
    def __init__(self, view):
        super().__init__(view)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAccessibleName("Radial commands")
        self.hide()
        self.choice = None
        self.bank = 0
        self.held = False
        self.names = {}
        self.commands = []

    def present(self, bank, commands, names, at):
        view = self.parentWidget()
        self.bank = bank
        self.commands = commands
        self.names = names
        self.icons = [icon(key if not key.startswith("@") else "standard") for key in commands]
        self.choice = None
        self.anchor = QPointF(at)
        self.held = True
        size = min(view.width() - 8, view.height() - 8, 396)
        x = min(max(4, int(at.x() - size / 2)), view.width() - size - 4)
        y = min(max(4, int(at.y() - size / 2)), view.height() - size - 4)
        self.setGeometry(x, y, size, size)
        self.center = QPointF(x + size / 2, y + size / 2)
        self.units = size / 396
        self.show()
        self.raise_()
        self.update()

    def reset(self):
        self.hide()
        self.choice = None
        self.held = False

    def point(self, pt):
        d = pt - (self.anchor if self.held else self.center)
        distance = hypot(d.x(), d.y())
        choice = None
        if (
            self.held
            and distance >= 16
            or not self.held
            and 50 * self.units < distance < 194 * self.units
        ):
            choice = int((atan2(d.x(), -d.y()) + 2 * pi + pi / 8) / (pi / 4)) % 8
        if choice != self.choice:
            self.choice = choice
            self.update()

    def release(self, pt):
        self.point(pt)
        choice = self.choice
        if choice is not None:
            key = self.commands[choice]
            self.reset()
            return key
        if self.held:
            self.held = False
            self.update()
        else:
            self.reset()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(self.units, self.units)
        p.translate(198, 198)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(9, 38, 61, 60))
        p.drawEllipse(QPointF(0, 2), 195, 195)
        p.setBrush(QColor("#143047"))
        p.drawEllipse(QPointF(), 192, 192)
        outer = QRectF(-190, -190, 380, 380)
        inner = QRectF(-60, -60, 120, 120)
        font = QFont("Segoe UI")
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        for i, key in enumerate(self.commands):
            angle = 90 - 45 * i
            a = angle * pi / 180
            x, y = 126 * cos(a), -126 * sin(a)
            wedge = QPainterPath()
            wedge.arcMoveTo(outer, angle - 22)
            wedge.arcTo(outer, angle - 22, 44)
            wedge.arcTo(inner, angle + 22, -44)
            wedge.closeSubpath()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#91e6da" if self.choice == i else "#f5fbff"))
            p.drawPath(wedge)
            self.icons[i].paint(p, QRect(int(x - 15), int(y - 25), 30, 30))
            p.setPen(QColor("#14344a"))
            name = self.names[key]
            words = name.split()
            if len(words) > 1 and p.fontMetrics().horizontalAdvance(name) > 78:
                split = min(
                    range(1, len(words)),
                    key=lambda pos: abs(len(" ".join(words[:pos])) - len(" ".join(words[pos:]))),
                )
                lines = [" ".join(words[:split]), " ".join(words[split:])]
            else:
                lines = [name]
            title = "\n".join(p.fontMetrics().elidedText(t, Qt.ElideRight, 86) for t in lines)
            p.drawText(QRectF(x - 45, y + 7, 90, 34), Qt.AlignHCenter | Qt.AlignTop, title)
        p.setPen(QColor("#e5f6fc"))
        name = ("Modeling", "Assembly", "View", "Sketch")[self.bank]
        if self.choice is not None:
            name = self.names[self.commands[self.choice]]
        p.drawText(QRectF(-49, -31, 98, 54), Qt.AlignCenter | Qt.TextWordWrap, name)
        font.setPixelSize(10)
        p.setFont(font)
        p.setPen(QColor("#91e6da"))
        p.drawText(
            QRectF(-51, 22, 102, 17), Qt.AlignCenter, "Release" if self.held else "Click   ·   Esc"
        )
        p.end()


class Pivot(QWidget):
    def __init__(self, view):
        super().__init__(view)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(42, 42)
        self.hide()

    def mark(self, point):
        self.move(round(point.x()) - 21, round(point.y()) - 21)
        self.show()
        self.raise_()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for color, width in (("#ffffff", 4), ("#027483", 2)):
            p.setPen(QPen(QColor(color), width))
            for radius in (6, 15):
                p.drawEllipse(QPointF(21, 21), radius, radius)
            p.drawLine(21, 1, 21, 10)
            p.drawLine(21, 32, 21, 41)
            p.drawLine(1, 21, 10, 21)
            p.drawLine(32, 21, 41, 21)
        p.end()
