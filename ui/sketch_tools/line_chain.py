"""Place consecutive, dimensionable lines with explicit coincident joints."""

from math import dist
from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QCheckBox
from core.dimension_inputs import reference
from sketching.geometry import point

from ui.editor import button, row


class LineChain:
    def __init__(self, task):
        self.task = task
        self.first = None
        self.profile = False
        self.switch = button("Arc  A", self.switch_segment)
        self.switch.setToolTip("Switch the next profile segment between line and tangent arc")
        self.enabled = QCheckBox("Chain")
        self.enabled.setToolTip(
            "Continue at the last endpoint. Adjacent ends stay joined even with Infer off."
        )
        self.enabled.toggled.connect(self.toggle)
        self.end = button("End chain", self.stop)
        self.close = button("Close loop", self.loop)
        self.box = row(self.enabled, self.switch, self.end, self.close)
        task.form.addRow(self.box)

    def begin_profile(self):
        t = self.task
        if t.clicks or t.live.locked():
            t.feedback.setText("Complete the current element or use Back before starting a profile.")
            return
        self.profile = True
        t._load(None, "line")
        t.focus_canvas()

    def last_point(self):
        local = self.task.rules.local()
        return point(local, f"{len(local)}.end")

    def switch_segment(self):
        t = self.task
        if self.first is None or not self.profile:
            return
        if t.live.locked():
            t.feedback.setText("Release the current values before switching segment type.")
            return
        if t.element_type == "arc":
            self.continue_line(self.first)
        else:
            first = self.first
            construction = t.value("construction")
            t._load(None, "arc")
            self.first = first
            with QSignalBlocker(t.method):
                t.method.setCurrentIndex(t.method.findData("tangent"))
            t.set_value("construction", construction)
            t.live.reset()
            t.prompt()
            t.sync_actions()
        t.focus_canvas()

    def toggle(self, on):
        if not on and self.first is not None:
            self.stop()
        else:
            if self.task.live:
                self.task.live.visible_stage()
            self.task.prompt()

    def stop(self):
        t = self.task
        self.profile = False
        if self.first is not None:
            t._load(len(t.elements) - 1)
            t.window.view.setFocus()
        elif t.drawing and t.elements:
            t._load(len(t.elements)-1)
        elif t.drawing:
            t._load(None, "line")
        else:
            t.prompt()

    def start_point(self):
        a = self.task.rules.local()[self.first]
        return a["x"], a["y"]

    def loop(self):
        t = self.task
        if self.first is None:
            return
        if t.live.locked():
            t.feedback.setText("Release the current locks before closing the loop.")
            return
        t.place_point(self.start_point())

    def show(self):
        t = self.task
        self.enabled.setVisible(not self.profile)
        self.switch.setVisible(self.profile)
        self.switch.setEnabled(self.first is not None)
        self.switch.setText("Line  A" if t.element_type == "arc" else "Arc  A")
        t.form.setRowVisible(self.box, (self.profile or t.element_type == "line")
                             and t.current is None and t.drawing)
        self.end.setEnabled(self.first is not None)
        self.close.setEnabled(self.first is not None and len(t.elements) - self.first >= 2)

    def place(self, points):
        t = self.task
        if t.current is not None or t.element_type != "line" or not (self.profile or self.enabled.isChecked()):
            t.complete(points)
            return
        index = len(t.elements)
        first = index if self.first is None else self.first
        joins = []
        closed = False
        if self.first is not None:
            joins.append([f"{index + 1}.start", f"{index}.end"])
            closed = index - first >= 2 and dist(self.start_point(), points[-1]) <= 1e-7
            if closed:
                joins.append([f"{index + 1}.end", f"{first + 1}.start"])
        repeat = {}
        if t.live.repeat.isChecked() and t.live.input_mode in ("polar", "delta"):
            repeat = {key: reference(value) for key, value in t.live.locked().items()}
        t.complete(points, joins=joins)
        if closed or not t.change:
            self.profile = False
            t.prompt()
            return
        self.continue_line(first, repeat)

    def continue_line(self, first, repeat=None):
        t = self.task
        start = self.last_point()
        construction = t.value("construction")
        t._load(None, "line")
        self.first = first
        t.set_value("construction", construction)
        t.clicks.append(start)
        t.live.history.append({})
        t.live.stage(repeat)
        if repeat:
            t.live.update_cursor()
        t.prompt()
        t.sync_actions()
        t.window.view.setFocus()
