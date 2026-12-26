"""Translate a face set along the chosen coordinate system without replacing formulas."""

import Part
from PySide6.QtWidgets import QCheckBox
from core.cad_values import center_of_mass
from core.frames import Frame
from core.units import UNITS
from direct.seeds import resolve
from ui.parameters.dimension_inputs import set_number
from ui.editor import row
from ui.parameters.placement import PlacementControls
from ui.viewport.triad import Triad, ORIGIN


class FaceTranslation:
    entry = None
    snap_target = PlacementControls.snap_target

    def __init__(self, panel):
        self.editor = panel
        self.units = panel.d.units
        self.triad = Triad(self, rotations=False)
        self.enabled = QCheckBox("Drag XYZ in view")
        self.enabled.setChecked(True)
        self.snap = QCheckBox("Snap to points")
        self.snap.setToolTip("Snap the center to a visible datum point. Hold Ctrl to bypass.")
        self.enabled.toggled.connect(self.snap.setEnabled)
        self.enabled.toggled.connect(panel.input_changed)
        self.controls = row(self.enabled, self.snap)
        panel.form.addRow(self.controls)
        self.active = None
        self.base = (0, 0, 0)

    def bind(self, change=None):
        p = self.editor
        v = p.window.view
        v.triad = None
        active = p.value("motion") == "XYZ"
        p.form.setRowVisible(self.controls, active)
        if (
            not self.enabled.isChecked()
            or not active
            or p.epoch != (p.d.owner, p.d.revision, p.d.work)
        ):
            return
        try:
            ref = p.value("target")
            marks = p.value("face")
            key = marks[0] if isinstance(marks, (tuple, list)) else marks
            model = (change.model if change else p.d.model).parts[p.d.target]
            frame = model.frames[p.value("frame")]
            support = resolve(model.shapes[ref], key)
            center = tuple(center_of_mass(support))
            # Recover from a failed preview by grabbing the original position.
            # Never add an old invalid displacement to a new drag.
            vals = (0, 0, 0)
            if change:
                vals = tuple(change.result.quantities.read(p.proposed[k], "length") for k in "xyz")
            self.base = tuple(x / UNITS[self.units][0] for x in vals)
            start = Frame(center, frame.x, frame.y, frame.z)
            # An invalid displacement must leave an accessible grip on the input.
            location = start.offset(vals, (0, 0, 0)) if change else start
            self.triad.bind(location, p.uid)
            v.triad = self.triad
        except (
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            RuntimeError,
            AttributeError,
            Part.OCCError,
        ):
            return
        v.update()

    def begin(self, key):
        self.active = key
        self.editor.arm("")
        self.values = dict(zip("XYZ", self.base, strict=True))
        self.keys = "XYZ" if key == ORIGIN else key

    def set_values(self, deltas):
        p = self.editor
        p.building = True
        try:
            for axis, delta in zip(self.keys, deltas, strict=True):
                set_number(p, axis.lower(), self.values[axis] + delta)
        finally:
            p.building = False
        p.input_changed()

    def readout(self):
        return "  ".join(self.editor.fields[k.lower()].text() for k in self.keys)

    def focus_value(self, click):
        if not click:
            return
        p = self.editor
        name = self.keys[0].lower()
        field = p.fields[name]
        dims = p.dimensions
        if dims and name in dims.boxes and dims.boxes[name][0].isVisible():
            field = dims.boxes[name][1]
        field.setFocus()
        field.selectAll()
