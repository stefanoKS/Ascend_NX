"""Session-local stereoscopic model review within the authoring window."""

from dataclasses import replace
from PySide6.QtWidgets import QDoubleSpinBox

from core.design import valid_name
from core.display import STYLES, local_camera
from core.units import UNITS
from immersive.canvas import Canvas
from immersive.stereo import MODES
from ui.editor import button, combo, label, row
from ui.task import Task
from ui.view import VIEWS


class ImmersiveTask(Task):
    def __init__(self, window, kind="immersive_review"):
        super().__init__(window, kind, apply=False)
        self.ok.hide()
        self.cancel.setText("Close review")
        self.ready = False
        self.canvas = Canvas(window.view, dict(window.scene_ids))
        self.canvas.picked.connect(self.select)
        self.canvas.message.connect(self.feedback.setText)
        self.canvas.changed.connect(self.status_text)
        self.parts = []
        self.saved = {}
        self.heading.setText("Stereo Review")
        self.form.addRow(
            label(
                "Desktop display only. Drag to orbit, Shift-drag or middle-drag to pan. Wheel zooms. Double-click to frame one item."
            )
        )
        self.field("mode", MODES[0], MODES, text="Display")
        self.field("swap", False, text="Swap eyes")
        self.field("style", self.canvas.style, STYLES, text="Appearance")
        self.spins = {}

        def spin(k, title, value, lo, hi, step):
            box = QDoubleSpinBox()
            box.setDecimals(2)
            box.setRange(lo, hi)
            box.setSingleStep(step)
            box.setValue(value)
            box.setKeyboardTracking(False)
            box.setObjectName("field_" + k)
            self.spins[k] = box
            box.valueChanged.connect(self.input_changed)
            self.form.addRow(title, box)

        spin("separation", "Eye gap · % R", 8, 0, 30, 1)
        spin("distance", "Distance · R", 3, 1.25, 10, 0.25)
        spin("convergence", "Zero depth · % R", 0, -90, 90, 5)
        self.interocular = label("")
        self.form.addRow(self.interocular)
        self.named = {v["name"]: v for v in self.d.model.display.get("views", [])}
        self.camera_list = combo(
            [("", "Choose orientation")]
            + [(k, k) for k in VIEWS]
            + [("named:" + k, "Saved · " + k) for k in self.named],
            "",
        )
        self.camera_list.currentIndexChanged.connect(self.orient)
        self.form.addRow("Camera", self.camera_list)
        self.fit_button = button("Fit visible", self.fit)
        self.reset_button = button("Original angle", self.reset)
        self.form.addRow(row(self.fit_button, self.reset_button))
        self.field("spin", False, text="Turntable about work Z")
        spin("rate", "Degrees / s", 15, -90, 90, 5)
        self.field(
            "section",
            "Current",
            ["Current", "None", "X", "Y", "Z", "Screen"],
            text="Section normal",
        )
        spin("offset", "Position · % R", 0, -110, 110, 5)
        self.field("flip", False, text="Reverse section")
        for uid, item in self.canvas.entries.items():
            if not item.get("pickable", True) or ":" in uid:
                continue
            path = item.get("path", "")
            feature = item.get("feature", "")
            title = (
                self.d.model.at(path)
                .outputs.get(feature, {})
                .get("name", self.window.title_for(uid))
            )
            if path:
                title = self.d.model.label(path) + " / " + title
            self.parts.append((uid, title))
        self.field("selected", "", [("", "Pick a body")] + self.parts, text="Visible item")
        self.hide_button = button("Hide", self.hide_selected)
        self.only_button = button("Isolate", self.isolate)
        self.all_button = button("Restore", self.restore_visibility)
        self.focus_button = button("Frame selected", self.focus_selected)
        self.form.addRow(row(self.hide_button, self.only_button, self.all_button))
        self.form.addRow(self.focus_button)
        self.form.addRow(
            label(
                "Temporary review positions include camera, visibility and section settings. They last until the document, work context or displayed scene changes."
            )
        )
        key = (
            self.d.owner,
            self.d.revision,
            self.d.work,
            window.display_root,
            tuple(sorted(self.canvas.entries)),
        )
        cache = getattr(window, "_review_positions", None)
        if not cache or cache[0] != key:
            cache = window._review_positions = (key, {})
        self.saved = cache[1]
        self.bookmarks = combo([], "")
        self.form.addRow("Positions", self.bookmarks)
        self.field("name", "Position " + str(1 + len(self.saved)))
        self.store = button("Save", self.save_position)
        self.recall = button("Recall", self.recall_position)
        self.delete = button("Delete", self.delete_position)
        self.form.addRow(row(self.store, self.recall, self.delete))
        self.update_positions()

    def start(self):
        self.building = False
        self.ready = True
        self.refresh()
        self.canvas.show()
        self.canvas.raise_()
        self.canvas.setFocus()

    def refresh(self):
        if self.building:
            return
        c = self.canvas
        r = c.rig
        mode = self.value("mode")
        c.swap = self.value("swap")
        c.style = self.value("style")
        if mode != c.mode:
            old = c.eye_size()
            c.mode = mode
            c.rescale(old)
        r.distance = self.spins["distance"].value()
        r.separation = self.spins["separation"].value() / 100
        r.convergence = self.spins["convergence"].value() / 100
        c.section = self.value("section")
        c.offset = self.spins["offset"].value() / 100
        c.flip = self.value("flip")
        c.selected = self.value("selected")
        c.rate = self.spins["rate"].value()
        running = self.value("spin")
        if running != c.timer.isActive():
            c.spin(running)
        self.spins["offset"].setEnabled(c.section not in ("Current", "None"))
        self.fields["flip"].setEnabled(c.section not in ("Current", "None"))
        for key in ("separation", "convergence"):
            self.spins[key].setEnabled(mode != MODES[2])
        self.fields["swap"].setEnabled(mode != MODES[2])
        self.status_text()
        c.update()

    def status_text(self):
        if not self.ready:
            return
        c = self.canvas
        r = c.rig
        units = self.d.units
        radius = r.radius / UNITS[units][0]
        self.interocular.setText(
            f"Scene radius R = {radius:.4g} {units}\nGap {radius * r.separation:.4g} · zero depth {radius * r.convergence:.4g} {units}"
        )
        for b in (self.hide_button, self.only_button, self.focus_button):
            b.setEnabled(bool(c.selected))
        self.hide_button.setEnabled(bool(c.selected) and self.fields["selected"].count() > 2)
        self.all_button.setEnabled(bool(c.hidden))
        n = self.fields["selected"].count() - 1
        mode = {
            MODES[0]: "Parallel pair",
            MODES[1]: "Red left · cyan right" if not c.swap else "Red right · cyan left",
            MODES[2]: "Center eye",
        }
        self.feedback.setText(
            f"{mode[c.mode]} · {n} items · review only"
            if c.scene.items
            else "Show model geometry before reviewing"
        )

    def select(self, uid):
        if not self.set_value("selected", uid):
            self.set_value("selected", "")

    def take(self, uid):
        self.select(uid.partition(":")[0])

    def visibility(self, hidden, selected=""):
        self.canvas.hidden = set(hidden)
        self.canvas.reload()
        box = self.fields["selected"]
        box.blockSignals(True)
        box.clear()
        box.addItem("Pick a body", "")
        for key, title in self.parts:
            if key not in hidden:
                box.addItem(title, key)
        box.setCurrentIndex(max(0, box.findData(selected)))
        box.blockSignals(False)
        self.refresh()

    def isolate(self):
        selected = self.canvas.selected
        if selected:
            self.visibility({key for key, _ in self.parts if key != selected}, selected)
            self.fit()

    def hide_selected(self):
        if self.canvas.selected:
            self.visibility(self.canvas.hidden | {self.canvas.selected})

    def restore_visibility(self):
        self.visibility(set())
        self.fit()

    def reset(self):
        self.canvas.rig.camera = self.window.view.camera
        self.fit()

    def fit(self):
        self.canvas.fit()

    def focus_selected(self):
        self.canvas.fit(True)

    def orient(self, *_):
        view = self.camera_list.currentData()
        if not view:
            return
        center = None
        if view.startswith("named:"):
            center, angle = local_camera(self.d, self.named[view[6:]])
        else:
            angle = VIEWS[view]
        self.canvas.rig.camera = angle
        self.canvas.fit(focus=center)
        self.camera_list.setCurrentIndex(0)

    def update_positions(self, name=""):
        box = self.bookmarks
        box.clear()
        for k in self.saved:
            box.addItem(k, k)
        box.setCurrentIndex(max(0, box.findData(name)))
        self.recall.setEnabled(bool(self.saved))
        self.delete.setEnabled(bool(self.saved))

    def save_position(self):
        try:
            name = valid_name(self.value("name").strip())
            if name not in self.saved and len(self.saved) >= 32:
                raise ValueError("Save up to 32 positions in a review")
            c = self.canvas
            data = {k: self.value(k) for k in self.fields if k not in ("name", "spin")}
            self.saved[name] = (
                replace(c.rig),
                data,
                {k: b.value() for k, b in self.spins.items()},
                set(c.hidden),
                c.eye_size(),
            )
            self.update_positions(name)
            self.feedback.setText("Saved " + name + " in this session")
        except ValueError as exc:
            self.feedback.setText(str(exc))

    def recall_position(self):
        key = self.bookmarks.currentData()
        rig, data, spins, hidden, size = self.saved[key]
        self.building = True
        self.set_value("name", key)
        self.set_value("spin", False)
        self.visibility(hidden, data["selected"])
        for k, v in data.items():
            self.set_value(k, v)
        for k, v in spins.items():
            self.spins[k].setValue(v)
        self.canvas.mode = data["mode"]
        self.canvas.rig = replace(rig)
        self.canvas.rescale(size)
        self.building = False
        self.refresh()

    def delete_position(self):
        self.saved.pop(self.bookmarks.currentData(), None)
        self.update_positions()

    def dispose(self):
        self.ready = False
        self.canvas.dispose()
