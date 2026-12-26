"""Temporary inspection controls. The section belongs to the viewport only."""

from math import hypot

from PySide6.QtCore import QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QSlider

from core.frames import add, dot, mul, sub
from core.units import Quantities, UNITS
from ui.editor import button, label
from ui.task import Task


class _SliceHandle:
    """A normal drag, with vertical travel for a plane seen head on."""

    def __init__(self, clip, center):
        self.clip = clip
        self.center = center
        self.grip = None

    def draw(self, view):
        axis = self.clip.frame.z
        center = add(self.center, mul(axis, self.clip.offset))
        base = view.project(center)
        eye = view.eye_distance
        z = dot(view.camera.z, sub(center, view.focus))
        self.convergence = dot(view.camera.z, axis) / (eye - z) if eye and z < eye else 0
        # Derivative of the projected normal at the current cutting station.
        scale = view.scale / (1 - z / eye) if eye and z < eye else view.scale
        motion = QPointF(dot(axis, view.camera.x), -dot(axis, view.camera.y)) * scale
        motion += (base - view.project(view.focus)) * self.convergence
        self.rate = hypot(motion.x(), motion.y())
        if self.rate < view.scale * 0.15:
            self.unit = QPointF(0, -1)
            self.rate = view.scale
            self.convergence = 0
        else:
            self.unit = motion / self.rate
        self.grip = base + self.unit * 41
        view.p.save()
        view.pen("#ffffff", 6)
        view.p.drawLine(base, self.grip)
        view.arrow(base, self.grip, "#9c4100", 2.8)
        view.pen("#ffffff", 2)
        view.p.setBrush(QColor("#bd5103"))
        view.p.drawEllipse(self.grip, 6, 6)
        view.p.restore()

    def hit(self, point):
        return self.grip is not None and (self.grip - point).manhattanLength() <= 13

    def begin(self, point):
        self.start = point

    def move(self, point):
        travel = QPointF.dotProduct(point - self.start, self.unit)
        denom = self.rate + travel * self.convergence
        return self.clip.offset + travel / max(denom, self.rate * 0.05)


class ClipTask(Task):
    def __init__(self, window):
        super().__init__(window, "clip_section", title="Clip Section")
        self.view = window.view
        self.saved = self.view.clip
        self.saved_selection = self.view.selected
        self.units = UNITS[self.d.units][0]
        self.q = Quantities(self.d.units, self.d.meta["parameters"])
        self.target.setText("Displayed geometry    ·    " + self.d.units + "    ·    View only")
        choices = window.frame_options("plane")
        initial = self.saved
        selected = None
        if initial:
            key = initial.ref
            if key not in dict(choices):
                key = ""
                choices.append(("", "Current section plane"))
        else:
            try:
                selected = window.preselected_plane()
            except ValueError:
                selected = None
            key = selected or "ABS.XY"
        self.fixed = initial.frame if initial else None
        self.field("enabled", True, text="Show section")
        self.field("plane", key, choices, text="Plane")
        self.field("offset", "0", text="Offset")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("clip_position")
        self.slider.setRange(0, 1000)
        self.slider.setPageStep(50)
        self.slider.valueChanged.connect(self.slide)
        self.form.addRow(self.slider)
        self.range_label = label("")
        self.form.addRow(self.range_label)
        self.form.addRow(button("Center on displayed geometry", self.center))
        self.field("flip", bool(initial and initial.flip), text="Keep the opposite side")
        self.field("contours", not initial or initial.contours, text="Highlight the cut")
        self.form.addRow(
            label(
                "Drag the orange grip or slider to move the section. "
                "Positive offsets follow the plane normal. Use Section Analysis for exact measurements."
            )
        )
        self.place_range()
        if initial:
            self.adjust(initial.offset)
        elif not selected:
            self.center()

    def plane(self):
        key = self.value("plane")
        return self.d.active.frames.get(key) if key else self.fixed

    def place_range(self):
        plane = self.plane()
        if plane is None:
            raise ValueError("Choose a plane in the work part")
        corners = self.view.scene.points()
        local = [plane.local_point(p) for p in corners] or [(-1, -1, -10), (1, 1, 10)]
        limits = [(min(c), max(c)) for c in zip(*local)]
        self.origin = plane.point((sum(limits[0]) / 2, sum(limits[1]) / 2, 0))
        self.low, self.high = limits[2]
        if self.high - self.low < 1e-9:
            pad = max(1.0, *(0.1 * (b - a) for a, b in limits[:2]))
            self.low -= pad
            self.high += pad
        self.range_label.setText(
            f"Range   {self.low / self.units:.6g}  to  {self.high / self.units:.6g} {self.d.units}"
        )

    def adjust(self, offset):
        self.set_value("offset", f"{offset / self.units:.12g}")

    def slide(self, position):
        self.adjust(self.low + (self.high - self.low) * position / 1000)

    def center(self):
        self.adjust((self.low + self.high) / 2)

    def take(self, uid):
        if ":Face" in uid:
            try:
                uid = self.window.face_support(uid)
            except ValueError as exc:
                self.feedback.setText(str(exc))
                return
        self.set_value("plane", uid)

    def refresh(self):
        if self.building:
            return
        enabled = self.value("enabled")
        self.slider.setEnabled(enabled)
        try:
            if enabled:
                plane = self.plane()
                self.place_range()
                offset = self.q.read(self.value("offset"), "length")
                with QSignalBlocker(self.slider):
                    value = (offset - self.low) / (self.high - self.low)
                    self.slider.setValue(round(1000 * min(1.0, max(0.0, value))))
                self.view.set_clip(
                    plane, offset, self.value("flip"), self.value("contours"), self.value("plane")
                )
                self.view.handle = _SliceHandle(self.view.clip, self.origin)
                direction = "positive" if self.view.clip.flip else "negative"
                message = (
                    f"Keeping the {direction} side at {offset / self.units:.8g} {self.d.units}."
                )
            else:
                self.view.set_clip()
                self.view.handle = None
                message = "The full model is visible."
            self.feedback.setStyleSheet("")
            self.feedback.setText(message)
            self.ok.setEnabled(True)
            self.apply.setEnabled(True)
            self.view.update()
        except (ArithmeticError, ValueError) as exc:
            self.feedback.setText(str(exc))
            self.feedback.setStyleSheet("background:#fff1de;color:#843e10;")
            self.ok.setEnabled(False)
            self.apply.setEnabled(False)

    def apply_now(self, close=False):
        if not self.ok.isEnabled():
            return
        self.saved = self.view.clip
        if close:
            self.window.cancel()
        else:
            self.apply.setEnabled(False)
            self.feedback.setText("Section applied. Cancel will restore this view.")

    def dispose(self):
        self.view.handle = None
        self.view.clip = self.saved
        if self.view.selected != self.saved_selection:
            self.window.select(self.saved_selection)
        self.view.update()
