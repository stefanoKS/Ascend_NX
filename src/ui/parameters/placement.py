"""Dynamic placement belongs to the command preview, never to the view transform."""

from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.features import reference_type

from ui.viewport.triad import ORIGIN, Triad, grip_name, length


class PlacementControls(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.units = editor.d.units
        self.triad = Triad(self)
        self.history = []
        self.current = None
        self.entry = None
        outer = QVBoxLayout(self)
        outer.setSpacing(5)
        outer.setContentsMargins(0, 0, 0, 0)
        header = QHBoxLayout()
        self.automatic = QCheckBox("Automatic")
        self.automatic.setToolTip("Show the Dynamic CSYS handles together in the view")
        self.automatic.setChecked(True)
        self.automatic.toggled.connect(self.toggle)
        self.snap = QCheckBox("Snap")
        self.snap.setToolTip("Snap the origin to a visible point. Hold Ctrl to bypass.")
        self.snap.setChecked(True)
        self.back = QPushButton("Back")
        self.back.setToolTip("Discard the last uncommitted handle movement")
        self.back.clicked.connect(self.step_back)
        self.reset = QPushButton("Reset")
        self.reset.setToolTip("Discard all handle movements in this preview")
        self.reset.clicked.connect(lambda: self.clear(True))
        for control in (self.automatic, self.snap, self.back, self.reset):
            header.addWidget(control)
        outer.addLayout(header)
        self.help = QLabel()
        self.help.setObjectName("small")
        self.help.setWordWrap(True)
        outer.addWidget(self.help)
        self.coordinates = QWidget()
        row = QHBoxLayout(self.coordinates)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.edits = []
        self.labels = []
        for axis in "XYZ":
            caption = QLabel(axis)
            field = QLineEdit("0")
            field.setMinimumWidth(44)
            field.setToolTip(
                "Increment from the start of this move. Units and expressions are accepted."
            )
            field.textChanged.connect(self.entered)
            row.addWidget(caption)
            row.addWidget(field)
            self.labels.append(caption)
            self.edits.append(field)
        outer.addWidget(self.coordinates)
        self.clear()

    def toggle(self, on):
        self.snap.setEnabled(on)
        self.describe()
        self.editor.refresh()

    def describe(self):
        if self.entry and (not self.current or not self.automatic.isChecked()):
            self.entry.hide()
        self.coordinates.setVisible(bool(self.current))
        if self.current:
            text = grip_name(self.current)
            unit = "°" if self.current.startswith("r") else self.units
            self.help.setText(f"{text}   ·   local increment ({unit})")
        elif self.automatic.isChecked():
            self.help.setText(
                "Drag the origin, an arrow or a rotation grip. Click a grip to enter a value."
            )
        else:
            self.help.setText("Select an input to adjust one handle.")
        editable = bool(self.history or self.current)
        self.back.setEnabled(editable)
        self.reset.setEnabled(editable)

    def clear(self, refresh=False):
        self.history.clear()
        self.current = None
        self.describe()
        if refresh:
            self.editor.refresh()

    def step_back(self):
        if self.current:
            self.current = None
        elif self.history:
            self.history.pop()
        self.describe()
        self.editor.refresh()

    def begin(self, key):
        if self.entry:
            self.entry.hide()
        self.editor.arm("")
        group = self._pending()
        if group:
            self.history.append(group)
        self.current = key
        for i, (caption, box) in enumerate(zip(self.labels, self.edits)):
            show = key == ORIGIN or i == 0
            caption.setVisible(show)
            box.setVisible(show)
            caption.setText("XYZ"[i] if key == ORIGIN else "Δ" + key[-1])
            if self.editor.kind in ("csys","geometry_csys","move_body"):
                from .dimension_inputs import attach,quantities
                attach(box,"angle" if key.startswith("r") else "length",lambda:quantities(self.editor))
            box.blockSignals(True)
            box.setText("0")
            box.blockSignals(False)
        self.describe()

    def focus_value(self,focus=True):
        if not self.current:
            return
        if self.entry is None:
            from .placement_entry import GripEntry
            self.entry=GripEntry(self)
        self.entry.show_move(self.current,focus)

    def finish_move(self):
        if not self.current or not self.editor.change:
            return
        group=self._pending()
        if group:
            self.history.append(group)
        self.current=None
        self.describe()
        self.editor.refresh()
        self.editor.window.view.setFocus()

    def hideEvent(self,event):
        if self.entry is not None:
            self.entry.hide()
        super().hideEvent(event)

    def dispose_entry(self):
        if self.entry is not None:
            self.entry.dispose()
            self.entry=None

    def set_values(self, values):
        for box, value in zip(self.edits, values):
            box.blockSignals(True)
            box.setText("0" if abs(value) < 1e-12 else f"{value:.14g}")
            box.blockSignals(False)
        self.entered()

    def entered(self):
        self.editor.refresh()

    def readout(self):
        fields = self.edits if self.current == ORIGIN else self.edits[:1]
        try:
            text = "  ".join(f"{float(box.text()):.4g}" for box in fields)
        except ValueError:
            return "  ".join(box.text() for box in fields)
        return text + ("°" if self.current.startswith("r") else " " + self.units)

    def _pending(self):
        if not self.current:
            return []
        turning = self.current.startswith("r")
        name = "angle" if turning else "distance"
        steps = []
        for axis, field in zip("XYZ" if self.current == ORIGIN else self.current[-1], self.edits):
            raw = field.text().strip()
            if raw in ("0", "0.0", "-0"):
                continue
            steps.append(
                {
                    "type": "rotate" if turning else "translate",
                    "axis": "self." + axis,
                    name: raw,
                    "flip_" + name: False,
                }
            )
        return steps

    def motions(self):
        return [step for group in self.history for step in group] + self._pending()

    def snap_target(self, view, pos):
        # A snap locates this placement. It must not chase its own dependents.
        excluded = {self.triad.owner}
        while True:
            previous = len(excluded)
            excluded.update(
                k for k, parents in view.result.parents.items() if excluded.intersection(parents)
            )
            if len(excluded) == previous:
                break
        matches = []
        for ref, frame in view.result.frames.items():
            if ref.partition(".")[0] in excluded or not view.visible(ref):
                continue
            if reference_type(view.nodes, ref) != "point":
                continue
            gap = length(view.project(frame.o) - pos)
            if gap <= 10:
                matches.append((gap, frame.o, ref))
        if not matches:
            return None
        matches.sort()
        gap, position, ref = matches[0]
        if any(abs(d - gap) < 1 and p != position for d, p, _ in matches[1:]):
            return None
        return position, self.editor.window.title_for(ref)
