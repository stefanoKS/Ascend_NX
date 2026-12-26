"""Play or inspect solved joint and expression values in the shared viewport."""

from collections import OrderedDict

from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QSlider, QSpinBox

from assembly.kinematics.articulation import Study
from assembly.motion import UNITS as JOINT_UNITS
from core.units import UNITS, value_text
from ui.editor import row, button, label
from ui.task import Task


class PointTrace:
    """Only join consecutive samples. Never draw through an unsolved step."""

    def __init__(self):
        self.points = {}
        self.index = None

    def clear(self):
        self.points.clear()
        self.index = None

    def paint(self, view):
        if self.index not in self.points:
            return
        painter = view.p
        painter.save()
        try:
            painter.setPen(QPen(QColor("#c34413"), 2))

            def project(pt):
                p = view.project(pt)
                if abs(p.x()) < 1e6 and abs(p.y()) < 1e6:
                    return p

            last = prev = None
            for i, x in sorted(self.points.items()):
                pt = project(x)
                if pt is not None and last is not None and prev + 1 == i:
                    painter.drawLine(last, pt)
                last, prev = pt, i
            current = project(self.points[self.index])
            if current is not None:
                painter.setPen(QPen(QColor("white"), 2))
                painter.setBrush(QColor("#bd3a0d"))
                painter.drawEllipse(current, 5, 5)
        finally:
            painter.restore()


class PlayMotion(Task):
    def __init__(self, window, uid=""):
        super().__init__(window, "play_motion", apply=False)
        self.setFixedWidth(367)
        self.form.setVerticalSpacing(4)
        self.study = Study(self.d)
        self.trace = PointTrace()
        self.cache = OrderedDict()
        self.cache_size = 0
        self.previous_input = None
        self.last_good = None
        self.last_step = None
        self.playing = False
        self.direction = 1
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.advance)
        options = [(k, s.label) for k, s in self.study.inputs.items()]
        default = self.study.selected(uid) or next(iter(self.study.inputs), "")
        self.field("source", default, options or [("", "No eligible input")], text="Drive")
        self.notice = label("")
        self.form.addRow(self.notice)
        self.field("first", "0", text="Start")
        self.field("last", "1", text="End")
        self.count = QSpinBox()
        self.count.setRange(1, 10000)
        self.count.setValue(48)
        self.count.setKeyboardTracking(False)
        self.count.valueChanged.connect(self.input_changed)
        self.form.addRow("Intervals", self.count)
        self.field("mode", "Once", ("Once", "Loop", "Retrace"), text="Playback")
        self.delay = QSpinBox()
        self.delay.setRange(0, 10000)
        self.delay.setValue(25)
        self.delay.setSuffix(" ms")
        self.form.addRow("Step delay", self.delay)
        self.line = label("")
        self.form.addRow(self.line)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("Motion step")
        self.slider.setRange(0, self.count.value())
        self.slider.valueChanged.connect(self.seek)
        self.slider.sliderPressed.connect(self.pause)
        self.form.addRow(self.slider)
        self.run = button("Play", self.toggle)
        self.back = button("‹", lambda: self.move(-1))
        self.forward = button("›", lambda: self.move(1))
        self.first = button("|‹", lambda: self.jump(0))
        self.last = button("›|", lambda: self.jump(self.count.value()))
        for b, hint in (
            (self.first, "Start"),
            (self.last, "End"),
            (self.back, "Previous step"),
            (self.forward, "Next step"),
        ):
            b.setToolTip(hint)
            b.setAccessibleName(hint)
            b.setFixedWidth(39)
        self.form.addRow(row(self.first, self.back, self.run, self.forward, self.last))
        self.joints = label("")
        self.joints.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.form.addRow(self.joints)
        paths = [(p, self.d.model.label(p)) for p in self.d.model.world if p]
        self.field("trace", "", [("", "Off")] + paths, text="Trace point")
        self.field("point", [0, 0, 0], text="Local XYZ")
        self.coords = label("")
        self.form.addRow(self.coords)
        self.field("contact", False, text="Stop at a sampled overlap").setToolTip(
            "Checks every pair of solids at each displayed step. Contact is allowed. Events between steps can be missed."
        )
        self.restore = button("Reset to model", self.reset)
        self.recover = button("Last valid step", self.recover_last)
        self.recover.setEnabled(False)
        self.form.addRow(row(self.restore, self.recover))
        self.ok.setText("Keep value")
        self.cancel.setText("Close")
        self.apply.setEnabled(False)

    def start(self):
        self.building = False
        self.window.view.motion_trace = self.trace
        self.input_changed()

    def reset(self):
        self.previous_input = None
        self.input_changed()

    def input_changed(self, *args):
        if self.building:
            return
        self.pause()
        if self.sender() is self.fields["mode"]:
            return
        key = self.value("source")
        src = self.study.inputs.get(key)
        if key != self.previous_input and src:
            with (
                QSignalBlocker(self.fields["first"]),
                QSignalBlocker(self.fields["last"]),
                QSignalBlocker(self.slider),
            ):
                start, end = src.span(self.d)
                self.set_value("first", start)
                self.set_value("last", end)
                self.slider.setValue(0)
            self.previous_input = key
        if src:
            unit = {"scalar": "Number", "length": self.d.units, "angle": "deg"}[src.kind]
            info = f"{unit}   ·   Model value  {src.show(src.value, self.d.units)}"
            if not src.writable:
                info += f"\nPreview only. Edit the input of {src.formula} to preserve the formula."
            elif src.new_drive:
                info += "\nKeep value adds a Joint Driver to the free joint."
            elif not src.joint:
                info += "\nChanges all uses of " + src.name + " in the project."
            self.notice.setText(info)
        else:
            self.notice.setText("Create a hinge, a slide or a named numeric expression first.")
        self.show_field("point", bool(self.value("trace")))
        self.coords.setVisible(bool(self.value("trace")))
        self.trace.clear()
        self.cache.clear()
        self.cache_size = 0
        self.last_step = self.last_good = None
        self.direction = 1
        with QSignalBlocker(self.slider):
            self.slider.setMaximum(self.count.value())
        self.refresh()

    def prepare(self):
        self.study.validate()
        key = self.value("source")
        idx = self.slider.value()
        self.line.setText(f"Step {idx} of {self.count.value()}")
        if idx in self.cache:
            val, change, _ = self.cache[idx]
            self.cache.move_to_end(idx)
        else:
            val, change = self.study.sample(
                key,
                self.value("first"),
                self.value("last"),
                self.count.value(),
                idx,
                check_overlap=self.value("contact"),
            )
            self.remember(idx, val, change)
        src = self.study.inputs[key]
        self.line.setText(
            f"Step {idx} of {self.count.value()}     ·     {src.show(val, self.d.units)}"
        )
        path = self.value("trace")
        if path:
            xyz = self.value("point")
            if isinstance(xyz, str):
                xyz = [s.strip() for s in xyz.split(",")]
            point = self.study.position(change, path, xyz)
            self.trace.points[idx] = point
            self.trace.index = idx
            scale = UNITS[self.d.units][0]
            self.coords.setText(
                "Work XYZ    " + ",  ".join(f"{x / scale:.6g}" for x in point) + " " + self.d.units
            )
        return change

    def remember(self, idx, val, change):
        # Replaying a linkage can reuse a solved pose. Geometry edits must
        # not keep an entire series of separate B-reps alive.
        size = sum(len(x) for x in (change.data, change.design, change.parameters))
        if size > 200000 or len(change.model.world) > 256 or len(change.model.parts) > 96:
            return
        for pid, state in change.model.parts.items():
            before = self.d.model.parts.get(pid)
            if (
                before is None
                or before.versions != state.versions
                or getattr(state, "variants", None)
            ):
                return
        self.cache[idx] = (val, change, size)
        self.cache_size += size
        while len(self.cache) > 96 or self.cache_size > 4_000_000:
            self.cache_size -= self.cache.popitem(last=False)[1][2]

    def preview(self, change):
        super().preview(change)
        state = change.model.parts[self.d.target]
        rows = []
        for mid, mate in self.study.mates.items():
            if (
                mid not in state.motion_values
                or mate.get("suppressed")
                or mate["moving"] not in state.poses
            ):
                continue
            text = value_text((state.motion_values[mid], JOINT_UNITS[mate["kind"]]), self.d.units)
            rows.append(mate["name"] + "     " + text)
        self.joints.setText(
            "\n".join(rows[:5]) + (f"\n+ {len(rows) - 5} more" if len(rows) > 5 else "")
        )
        self.joints.setToolTip("\n".join(rows))
        self.joints.setVisible(bool(rows))
        self.last_good = change
        self.last_step = self.slider.value()
        self.recover.setEnabled(False)
        self.run.setEnabled(True)

    def status(self, c):
        if not self.study.inputs[self.value("source")].writable:
            return "Preview only   ·   Close restores the model"
        return "Preview   ·   Keep value saves this step in one edit"

    def refresh(self):
        super().refresh()
        self.apply.setEnabled(False)
        if self.change:
            src = self.study.inputs[self.value("source")]
            self.ok.setEnabled(src.writable)
            self.ok.setText("Add driver" if src.new_drive else "Keep value")

    def invalid(self, exc):
        self.pause()
        self.change = None
        self.apply.setEnabled(False)
        self.ok.setEnabled(False)
        self.run.setEnabled(False)
        old = self.last_step
        self.recover.setEnabled(old is not None)
        hint = f" · Showing step {old}" if old is not None else ""
        self.feedback.setText(f"Step {self.slider.value()}{hint}\n{exc}")
        self.feedback.setStyleSheet("background:#fff1de;color:#843e10;")
        if old is None:
            self.coords.clear()
            self.joints.clear()
        if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
            self.last_good = None
            self.trace.clear()
            self.recover.setEnabled(False)
        self.window.display(self.last_good)

    def recover_last(self):
        if self.last_step is not None:
            self.jump(self.last_step)

    def jump(self, index):
        self.pause()
        if index == self.slider.value():
            self.refresh()
        else:
            self.slider.setValue(index)

    def move(self, direction):
        self.direction = direction
        self.jump(max(0, min(self.count.value(), self.slider.value() + direction)))

    def seek(self, *args):
        self.refresh()

    def pause(self):
        self.playing = False
        self.timer.stop()
        self.run.setText("Play")

    def toggle(self):
        if self.playing:
            self.pause()
            return
        if not self.change:
            return
        if self.slider.value() == self.count.value() and self.value("mode") != "Retrace":
            self.jump(0)
            if not self.change:
                return
        self.direction = -1 if self.slider.value() == self.count.value() else 1
        self.playing = True
        self.run.setText("Pause")
        self.timer.start(self.delay.value())

    def advance(self):
        if not self.playing:
            return
        n = self.count.value()
        i = self.slider.value()
        mode = self.value("mode")
        if i + self.direction > n or i + self.direction < 0:
            if mode == "Once":
                return self.pause()
            if mode == "Retrace":
                self.direction = -self.direction
            else:
                i = -1
        self.slider.setValue(i + self.direction)
        if self.playing and self.slider.value() == n and mode == "Once":
            return self.pause()
        if self.playing:
            self.timer.start(self.delay.value())

    def take(self, uid):
        path = uid.partition("@")[0]
        if self.active in ("trace", "point") and self.fields["trace"].findData(path) > 0:
            self.set_value("trace", path)
            return
        key = self.study.selected(uid)
        if key:
            self.set_value("source", key)

    def apply_now(self, close=False):
        self.pause()
        if self.change and self.ok.isEnabled():
            return super().apply_now(True)

    def dispose(self):
        self.pause()
        self.window.view.motion_trace = None
        self.cache.clear()
        self.last_good = None
