"""Numerical edge stations with associative datum-point locations."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from core.dimension_inputs import reference
from ui.parameters.dimension_inputs import attach
from ui.editor import button, combo, row


class Stations(QWidget):
    changed = Signal()

    def __init__(self, panel, data, quantities):
        super().__init__()
        self.q = quantities
        self.points = [("", "Pick point"), *panel.window.frame_options("point", panel.uid)]
        self.rows = []
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.outer.setSpacing(3)
        self.new = button("Add location", lambda: self.add("Percent", 50, reference(panel.value("angle"))))
        self.pick = button("Pick point", lambda: panel.arm("variable_point"))
        self.outer.addWidget(row(self.new, self.pick))
        self.set_value(data)

    def add(self, mode, location, angle):
        choice = combo([("Percent", "%"), ("Arc length", "Length"), ("Point", "Point")], mode)
        choice.setAccessibleName("Location method")
        value = QLineEdit(str(location) if mode != "Point" else "50")
        value.setAccessibleName("Location along stationary edge")
        ref = combo(self.points, location if mode == "Point" else "")
        ref.setAccessibleName("Point on stationary edge")
        degrees = QLineEdit(str(angle))
        degrees.setAccessibleName("Variable angle")
        attach(degrees, "angle", self.q)
        erase = button("×", lambda: self.remove(strip))
        erase.setFixedWidth(28)
        erase.setAccessibleName("Remove draft location")
        strip = row(choice, value, ref, degrees, erase)
        self.rows.append((strip, choice, value, ref, degrees))
        self.outer.addWidget(strip)

        def switch():
            point = choice.currentData() == "Point"
            value.setVisible(not point)
            ref.setVisible(point)
            attach(value, "scalar" if choice.currentData() == "Percent" else "length", self.q)
            self.changed.emit()

        choice.currentIndexChanged.connect(switch)
        ref.currentIndexChanged.connect(lambda *_: self.changed.emit())
        for field in (degrees, value):
            field.textChanged.connect(lambda *_: self.changed.emit())
        switch()

    def remove(self, strip):
        self.rows = [r for r in self.rows if r[0] is not strip]
        strip.hide()
        strip.deleteLater()
        self.changed.emit()

    def value(self):
        return [dict(mode=mode.currentData(), angle=angle.text(),
                     location=point.currentData() if mode.currentData() == "Point" else pos.text())
                for _, mode, pos, point, angle in self.rows]

    def set_value(self, items):
        previous = self.blockSignals(True)
        try:
            for strip, *_ in list(self.rows):
                self.remove(strip)
            for item in items:
                self.add(item["mode"], item["location"], item["angle"])
        finally:
            self.blockSignals(previous)
        self.changed.emit()
        return True
