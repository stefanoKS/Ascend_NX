"""Local command recording, validation and non-mutating history playback."""

import json
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QLineEdit,
    QPlainTextEdit,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
)

from assembly.links import member_kind
from automation_api import plan, recipes
from automation_api.batch import validate_folder
from automation_api.timeline import Timeline
from ui.editor import button, label, row
from ui.task import Task


def _text(minimum=140):
    pane = QPlainTextEdit()
    pane.setReadOnly(True)
    pane.setMinimumHeight(minimum)
    pane.setMinimumWidth(50)
    return pane


def _stop(window):
    marker = getattr(window, "record_marker", None)
    if marker is not None:
        marker.hide()
        marker.deleteLater()
        window.record_marker = None
    window.recording = None


def _start(window):
    window.recording = recipes.Recording(window.doc)
    marker = button("● Finish recording", lambda: window.command("stop_recording"))
    marker.setToolTip(
        "Record new datums and features in this Work Part. Finish to save the accepted branch."
    )
    marker.setStyleSheet("color:#a03827;font-weight:600;")
    window.record_marker = marker
    status = getattr(window, "detail_level", None) or window.hint
    status.parentWidget().layout().insertWidget(0, marker)
    clock = QTimer(marker)

    def synchronize():
        if window.record_marker is marker and window.doc.owner != window.recording.identity[0]:
            _stop(window)

    clock.timeout.connect(synchronize)
    clock.start(500)
    window.prompt.setText("Recording new datums and features in the Work Part")


def automation_action(window, key):
    active = getattr(window, "recording", None)
    if active and active.identity[0] != window.doc.owner:
        _stop(window)
        active = None
    if key == "record_commands" and not active:
        return _start(window)
    if key in ("record_commands", "stop_recording"):
        if not active:
            raise ValueError("Start Recording before adding the features to replay")
        return window.install(FinishRecording(window))
    cls = {
        "replay_history": HistoryTask,
        "scripting_api": ScriptTask,
        "replay_commands": ReplayTask,
        "batch_validate": BatchTask,
    }[key]
    return window.install(cls(window, key))


class ReadOnly(Task):
    def __init__(self, window, kind):
        super().__init__(window, kind, apply=False)
        self.ok.hide()
        self.cancel.setText("Close")

    def start(self):
        self.building = False

    def take(self, uid):
        pass


class FinishRecording(ReadOnly):
    def __init__(self, window):
        super().__init__(window, "stop_recording")
        self.data = None
        summary = _text(200)
        try:
            self.data = window.recording.finish(self.d)
            lines = [r["name"] + " · " + r["kind"] for r in self.data["datums"].values()]
            lines.extend(r["name"] + " · " + r["op"] for r in self.data["features"])
            summary.setPlainText("\n".join(lines))
            self.feedback.setText(
                f"{len(lines)} commands · {len(self.data['parameters'])} parameters"
            )
        except ValueError as exc:
            self.feedback.setText(str(exc))
        self.form.addRow(
            label(
                "Only accepted new features and datums in this part are included. "
                "Closing this panel continues recording."
            )
        )
        self.form.addRow(summary)
        self.save_button = button("Save commands…", self.save, True)
        self.save_button.setEnabled(bool(self.data))
        self.form.addRow(self.save_button)
        self.form.addRow(button("Discard recording", self.discard))
        self.cancel.setText("Continue recording")

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Commands", "", "Command files (*.json)")
        if not path:
            return
        try:
            recipes.save(self.data, path)
        except (ValueError, OSError) as exc:
            self.feedback.setText(str(exc))
            return
        self.discard()
        self.window.prompt.setText("Saved " + Path(path).name)

    def discard(self):
        _stop(self.window)
        self.window.cancel()


class ReplayTask(Task):
    def __init__(self, window, kind):
        super().__init__(window, kind, apply=False)
        self.data = None
        self.form.addRow(button("Open command file…", self.browse))
        self.info = label("Choose a JSON recording from Start Recording.")
        self.form.addRow(self.info)
        self.field("prefix", "Replay", text="Name prefix")
        self.dynamic = []
        self.table = None
        self.mapping = {}
        self.parameters = {}
        self.options = []

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Replay Commands", "", "Command files (*.json)")
        if path:
            self.load_file(path)

    def load_file(self, path):
        try:
            data = recipes.load(path)
        except (ValueError, OSError) as exc:
            self.data = None
            self.invalid(exc)
            return
        self.building = True
        try:
            for k in self.dynamic:
                self.form.removeRow(self.fields.pop(k))
                del self.rows[k], self.initial[k]
            self.dynamic.clear()
            self.mapping.clear()
            self.parameters.clear()
            if self.table is not None:
                self.form.removeRow(self.table)
                self.table = None
            self.data = data
            count = len(data["datums"]) + len(data["features"])
            self.info.setText(
                f"{Path(path).name} · {count} commands · {data['units']}\n"
                "Choose replacement references. Blank parameters use the recording. "
                "Edit a dimension cell to override that input."
            )
            for i, spec in enumerate(data["references"]):
                kind, src = spec["kind"], spec["source"]
                if kind in ("point", "axis", "plane", "csys"):
                    choices = self.window.frame_options(kind)
                else:
                    choices = [
                        (key, self.window.title_for(key))
                        for key in self.d.active.shapes
                        if member_kind(self.d, self.d.target, key) == kind
                    ]
                selected = src if src.partition(".")[0] == "ABS" else ""
                key = f"reference_{i}"
                box = self.field(
                    key, selected, [("", "Choose " + kind), *choices], text=spec["name"][:18]
                )
                box.setToolTip(spec["name"] + " · " + kind)
                self.dynamic.append(key)
                self.mapping[src] = key
            for i, (name, (kind, form)) in enumerate(data["parameters"].items()):
                key = f"parameter_{i}"
                box = self.field(key, "", text=name[:18])
                box.setPlaceholderText(str(form))
                box.setToolTip(f"{name} · {kind} · {form}")
                self.dynamic.append(key)
                self.parameters[name] = key
            self.options = list(recipes.dimensions(data))
            if self.options:
                grid = self.table = QTableWidget(len(self.options), 2)
                grid.setMinimumWidth(60)
                grid.setFixedHeight(202)
                grid.setHorizontalHeaderLabels(["Input", "Override"])
                grid.verticalHeader().hide()
                for i, (_, name, kind, value) in enumerate(self.options):
                    title = QTableWidgetItem(name + " · " + str(value))
                    title.setFlags(title.flags() & ~Qt.ItemIsEditable)
                    title.setToolTip(name + " · " + kind + " · " + str(value))
                    grid.setItem(i, 0, title)
                    grid.setItem(i, 1, QTableWidgetItem(""))
                grid.setColumnWidth(0, 177)
                grid.setColumnWidth(1, 90)
                grid.itemChanged.connect(self.input_changed)
                self.form.addRow(grid)
            self.active = next((k for k in self.mapping.values() if not self.value(k)), "")
        finally:
            self.building = False
        self.input_changed()

    def prepare(self):
        if not self.data:
            raise ValueError("Open a recorded command file")
        overrides = {
            key: self.table.item(i, 1).text().strip()
            for i, (key, *_) in enumerate(self.options)
            if self.table.item(i, 1).text().strip()
        }
        return recipes.replay(
            self.d,
            self.data,
            prefix=self.value("prefix"),
            references={ref: self.value(k) for ref, k in self.mapping.items()},
            values={name: self.value(k) for name, k in self.parameters.items()},
            overrides=overrides,
        )

    def take(self, uid):
        if self.active not in self.mapping.values():
            return
        key = self.active
        if ":Face" in uid and self.fields[key].findData(uid.partition(":")[0]) < 0:
            try:
                uid = self.window.face_support(uid)
            except ValueError as exc:
                self.invalid(exc)
                return
        if self.set_value(key, uid.partition(":")[0]):
            self.active = next((k for k in self.mapping.values() if not self.value(k)), "")

    def status(self, change):
        return "Ready · One undo restores the current part"


class ScriptTask(Task):
    """A built-in callable demonstrates the trusted API. No script loader."""

    def __init__(self, window, kind):
        super().__init__(window, kind, apply=False)
        self.form.addRow(
            label(
                "This example stages a trusted Python callback on a disposable document. "
                "Use the API in your own trusted Python process. The commands below are read-only."
            )
        )
        self.field("width", "30 mm")
        self.example = _text(235)
        self.form.addRow(self.example)
        self.form.addRow(
            button(
                "Copy Python example",
                lambda: QApplication.clipboard().setText(self.example.toPlainText()),
            )
        )
        self.ok.setText("Create example")

    def prepare(self):
        width = self.value("width")
        self.example.setPlainText(
            "from automation_api import run\n\n"
            "def fixture(stage):\n"
            "    return stage.create(\n"
            "        'block', 'API block',\n"
            "        length='60 mm',\n"
            f"        width={width!r},\n"
            "        height='8 mm')\n\n"
            "run(doc, fixture)"
        )

        def fixture(stage):
            return stage.create("block", "API block", length="60 mm", width=width, height="8 mm")

        return plan(self.d, fixture)


class HistoryTask(ReadOnly):
    def __init__(self, window, kind):
        super().__init__(window, kind)
        self.timeline = Timeline(self.d)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, len(self.timeline.steps))
        self.slider.valueChanged.connect(self.show_step)
        self.form.addRow(self.slider)
        self.play = button("Play", self.toggle, True)
        self.form.addRow(
            row(
                button("Back", lambda: self.step(-1)),
                self.play,
                button("Next", lambda: self.step(1)),
            )
        )
        self.interval = QSpinBox()
        self.interval.setRange(100, 10000)
        self.interval.setSuffix(" ms")
        self.interval.setValue(1000)
        self.interval.valueChanged.connect(self.timer.setInterval)
        self.form.addRow("Step delay", self.interval)
        self.form.addRow(
            label(
                "Plays the active feature history at the current parameter values. "
                "Assembly positions stay solved. Close to return to the current result."
            )
        )
        self.steps = _text(150)
        self.steps.setPlainText(
            "\n".join(f"{i}. {s['name']}" for i, s in enumerate(self.timeline.steps, 1))
        )
        self.form.addRow(self.steps)
        self.play.setEnabled(bool(self.timeline.steps))

    def start(self):
        super().start()
        self.show_step(0)

    def show_step(self, n):
        try:
            preview = self.timeline.preview(n)
            self.window.refresh_scene(preview, highlight=False)
            title = self.timeline.steps[n - 1]["name"] if n else "Before the first feature"
            self.feedback.setText(f"{n} of {len(self.timeline.steps)} · {title}")
        except (ValueError, RuntimeError) as exc:
            self.pause()
            self.invalid(exc)
        if n == len(self.timeline.steps):
            self.pause()

    def step(self, delta):
        self.pause()
        self.slider.setValue(self.slider.value() + delta)

    def advance(self):
        if self.timer.isActive():
            self.slider.setValue(self.slider.value() + 1)

    def toggle(self):
        if self.timer.isActive():
            self.pause()
        else:
            if self.slider.value() == self.slider.maximum():
                self.slider.setValue(0)
            self.timer.start(self.interval.value())
            self.play.setText("Pause")

    def pause(self):
        self.timer.stop()
        self.play.setText("Resume" if 0 < self.slider.value() < self.slider.maximum() else "Play")

    def dispose(self):
        self.timer.stop()


class BatchTask(ReadOnly):
    def __init__(self, window, kind):
        super().__init__(window, kind)
        self.folder = QLineEdit()
        self.form.addRow("Folder", self.folder)
        self.form.addRow(button("Choose folder…", self.browse))
        self.recursive = QCheckBox("Include subfolders")
        self.form.addRow(self.recursive)
        self.form.addRow(
            label("Read native projects and STEP files in order. The report stays in this window.")
        )
        self.run = button("Validate", self.begin, True)
        self.stop = button("Stop", self.halt)
        self.stop.setEnabled(False)
        self.form.addRow(row(self.run, self.stop))
        self.report = _text(215)
        self.form.addRow(self.report)
        self.form.addRow(button("Copy JSON report", self.copy_report))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.next_file)
        self.results = []

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "Choose a folder")
        if path:
            self.folder.setText(path)

    def begin(self):
        if not self.folder.text().strip():
            self.feedback.setText("Choose a folder to validate")
            return
        self.stream = validate_folder(self.folder.text().strip(), self.recursive.isChecked())
        self.results.clear()
        self.report.clear()
        self.run.setEnabled(False)
        self.stop.setEnabled(True)
        self.feedback.setText("Checking files…")
        self.timer.start(1)

    def next_file(self):
        if not self.timer.isActive():
            return
        try:
            item = next(self.stream)
        except StopIteration:
            self.halt("Finished")
            return
        except (OSError, ValueError) as exc:
            self.halt(str(exc))
            return
        self.results.append(item)
        message = [item["status"] + " · " + item["path"]]
        message.extend(i["name"] + " · " + i["message"] for i in item["issues"])
        self.report.appendPlainText("\n".join(message))
        self.feedback.setText(f"{len(self.results)} checked")

    def halt(self, status="Stopped"):
        self.timer.stop()
        self.run.setEnabled(True)
        self.stop.setEnabled(False)
        counts = [
            sum(item["status"] == key for item in self.results)
            for key in ("Passed", "Review", "Failed")
        ]
        self.feedback.setText(
            status + f" · {counts[0]} passed · {counts[1]} review · {counts[2]} failed"
        )

    def copy_report(self):
        QApplication.clipboard().setText(
            json.dumps(self.results, ensure_ascii=False, indent=2, default=str)
        )

    def dispose(self):
        self.timer.stop()
