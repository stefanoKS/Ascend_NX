"""Geometric review, checkpoints and playback in the shared Work Part scene."""

from PySide6.QtCore import QSignalBlocker, QTimer, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHeaderView,
    QListWidget,
    QListWidgetItem,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from cam_review.fields import DEFAULTS, KINDS, MARGINS, MAX_FIXTURES, MAX_STAGES, SIDES
from core.design import index
from core.dimension_inputs import assign
from core.frames import ABS
from core.units import UNITS

from ui.parameters.dimension_inputs import attach, quantities
from ui.parameters.dimensions import Dimensions
from ui.editor import button, combo, label, row
from ui.parameters.linked_values import LinkedValues
from ui.task import Task

COLOURS = {
    "remaining": (0.36, 0.65, 0.77),
    "kept": (0.43, 0.68, 0.82),
    "residual": (0.96, 0.66, 0.22),
    "gouge": (0.88, 0.18, 0.14),
    "shortage": (0.70, 0.23, 0.72),
    "removed": (0.06, 0.67, 0.53),
    "fixture": (0.36, 0.46, 0.54),
    "overlap": (0.98, 0.19, 0.39),
}
OFFSETS = ((-62, 36), (60, -35), (0, 65), (0, -65), (-66, -24), (66, 30))


class BodyList(QWidget):
    """An ordered collector of earlier, independently selectable Work Part solids."""

    changed = Signal()

    def __init__(self, panel, key, values):
        super().__init__()
        self.panel = panel
        self.key = key
        self.limit = MAX_STAGES if key == "tools" else MAX_FIXTURES
        self.names = panel.names
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.choice = combo(self.names.items())
        self.choice.setMinimumWidth(130)
        self.add_button = button("Add", lambda: self.add(self.choice.currentData()))
        self.pick_button = button("Pick", lambda: panel.arm(key))
        self.remove = button("Remove", self.delete)
        self.up = button("Earlier", lambda: self.reorder(-1))
        self.down = button("Later", lambda: self.reorder(1))
        self.list = QListWidget()
        self.list.setFixedHeight(72)
        self.list.currentRowChanged.connect(self.selection)
        layout.addWidget(row(self.choice, self.add_button, self.pick_button))
        layout.addWidget(self.list)
        layout.addWidget(row(self.up, self.down, self.remove))
        self.up.setVisible(key == "tools")
        self.down.setVisible(key == "tools")
        self.set_value(values)

    def value(self):
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]

    def set_value(self, values):
        if (
            not isinstance(values, list)
            or len(values) > self.limit
            or not all(k in self.names for k in values)
        ):
            return False
        with QSignalBlocker(self.list):
            self.list.clear()
            for i, k in enumerate(values, 1):
                item = QListWidgetItem(f"{i}    {self.names[k]}")
                item.setData(Qt.ItemDataRole.UserRole, k)
                self.list.addItem(item)
            self.list.setCurrentRow(len(values) - 1)
        self.selection(self.list.currentRow())
        self.changed.emit()
        return True

    def selection(self, i):
        n = self.list.count()
        self.up.setEnabled(i > 0)
        self.down.setEnabled(0 <= i < n - 1)
        self.remove.setEnabled(i >= 0)
        self.add_button.setEnabled(bool(self.names) and n < self.limit)
        self.pick_button.setEnabled(self.add_button.isEnabled())

    def add(self, uid):
        if uid not in self.names or uid in self.value():
            self.panel.feedback.setText("Choose a distinct earlier solid in the Work Part.")
            return False
        return self.set_value(self.value() + [uid])

    def delete(self):
        values = self.value()
        i = self.list.currentRow()
        if i >= 0:
            del values[i]
            self.set_value(values)
            self.list.setCurrentRow(min(i, len(values) - 1))

    def reorder(self, delta):
        i = self.list.currentRow()
        j = i + delta
        values = self.value()
        if i >= 0 and 0 <= j < len(values):
            values[i], values[j] = values[j], values[i]
            self.set_value(values)
            self.list.setCurrentRow(j)


class StockTask(Task):
    def __init__(self, window, uid=None):
        super().__init__(window, "stock_plan", uid)
        self.setFixedWidth(448)
        self.linked_values = LinkedValues(self)
        self.previous_filter = window.filter.currentData()
        self.picking = ""
        self.report = None
        self.graphics = []
        self.skip = set()
        self.cached_q = None
        self.scale = UNITS[self.d.units][0]
        self.timer = QTimer(self)
        self.timer.setInterval(650)
        self.timer.timeout.connect(self.advance)
        records = index(self.d.design[self.d.target]["features"])
        original = records.get(uid, {})
        raw = {**DEFAULTS, **original.get("args", {})}
        history = list(records)
        if uid:
            history = history[: history.index(uid)]
        built = self.d.active
        self.names = {
            fid: records[fid]["name"]
            for fid in reversed(history)
            if fid not in built.facets
            and fid in built.shapes
            and len(built.shapes[fid].Solids) == 1
        }
        if not uid:
            selected = window.selected_id()
            raw["source"] = (
                selected
                if selected and selected in self.names
                else next(
                    (
                        fid
                        for fid in self.names
                        if fid in built.outputs and not records[fid].get("construction")
                    ),
                    "",
                )
            )
        used = {r["name"] for r in records.values()}
        name = next(
            f"Stock review {i}" for i in range(1, len(used) + 2) if f"Stock review {i}" not in used
        )
        self.name = self.field("name", original.get("name", name))
        options = [("", "Select a body"), *self.names.items()]
        self.field("source", raw["source"], options, text="Intended part")
        frames = {"ABS": "Work Part origin", **dict(window.frame_options("csys", uid))}
        self.field("frame", raw["frame"], frames.items(), text="Setup CSYS")
        self.pick_source = button("Pick part", lambda: self.arm("source"))
        self.pick_stock = button("Pick stock", lambda: self.arm("tool"))
        self.fit = button("Fit preview", window.view.fit)
        self.form.addRow(row(self.pick_source, self.pick_stock, self.fit))
        self.field(
            "stock",
            raw["stock"],
            [("Box", "Box around part"), ("Body", "Earlier body")],
            text="Blank",
        )
        self.field("tool", raw["tool"], options, text="Stock body")
        self.field(
            "strategy",
            raw["strategy"],
            [
                ("Slices", "Difference slices"),
                ("Volumes", "Removal bodies"),
                ("Compare", "Compare only"),
            ],
            text="Review",
        )
        self.field("side", raw["side"], list(SIDES), text="First side")
        self.numeric("count", raw, "Slices")
        self.numeric("turn", raw, "CSYS roll °")
        for k in MARGINS:
            self.numeric(k, raw, "Margin " + self.margin(k))
        self.collectors = {}
        for k, title in (("tools", "Removal order"), ("targets", "Fixture checks")):
            collector = BodyList(self, k, raw[k])
            self.collectors[k] = self.fields[k] = collector
            collector.changed.connect(self.input_changed)
            self.form.addRow(title, collector)
            self.rows[k] = collector
        self.stop = raw["stop"]
        self.stop_at = combo(
            [
                (-1, "All stages"),
                (0, "Blank only"),
                *[(i, f"After stage {i}") for i in range(1, MAX_STAGES + 1)],
            ],
            self.stop,
        )
        self.stop_at.currentIndexChanged.connect(
            lambda *_: self.set_stop(self.stop_at.currentData())
        )
        self.form.addRow("Saved result", self.stop_at)
        self.form.addRow(
            label(
                "Geometric review only. No machine motion, accessibility or physical safety assessment. The saved result is hidden construction geometry."
            )
        )
        self.table = QTableWidget(0, 4)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setHorizontalHeaderLabels(["Stage", "Removed", "Excess", "Gouge"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setFixedHeight(138)
        self.table.currentCellChanged.connect(self.from_table)
        self.form.addRow(self.table)
        self.coordinates = label("")
        self.form.addRow(self.coordinates)
        self.issues = label("")
        self.form.addRow(self.issues)
        self.player_controls()
        self.dimensions = Dimensions(window.view, lambda: quantities(self), panel=self)
        for key in MARGINS:
            self.dimensions.attach(key, self.margin(key), self.fields[key])

    def margin(self, key):
        return ("−" if key.endswith("min") else "+") + key[0].upper()

    def numeric(self, key, raw, title):
        field = self.field(key, raw[key], text=title)
        attach(field, KINDS[key], lambda: quantities(self), self.linked_values)
        field.returnPressed.connect(self.window.confirm)

    def player_controls(self):
        self.controls = QWidget()
        layout = QVBoxLayout(self.controls)
        layout.setContentsMargins(0, 1, 0, 0)
        layout.setSpacing(4)
        self.display_mode = combo(
            [
                ("compare", "Compare"),
                ("remaining", "Stock"),
                ("removed", "Stage removal"),
                ("fixtures", "Fixtures"),
                ("loss", "Missing material"),
            ]
        )
        self.display_mode.setMinimumWidth(145)
        self.display_mode.currentIndexChanged.connect(self.draw_state)
        self.show_dims = QCheckBox("Margins")
        self.show_dims.setChecked(True)
        self.show_dims.toggled.connect(self.locate)
        self.show_fixtures = QCheckBox("Fixtures")
        self.show_fixtures.setChecked(True)
        self.show_fixtures.toggled.connect(self.draw_state)
        layout.addWidget(row(self.display_mode, self.show_dims, self.show_fixtures))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setMinimumWidth(170)
        self.slider.setAccessibleName("Material review stage")
        self.slider.valueChanged.connect(self.state_changed)
        self.slider.sliderPressed.connect(self.pause)
        self.play = button("Play", self.toggle)
        self.position = label("0 / 0")
        self.position.setMinimumWidth(56)
        self.previous = button("‹", lambda: self.seek(-1))
        self.next = button("›", lambda: self.seek(1))
        for b, title in ((self.previous, "Previous stage"), (self.next, "Next stage")):
            b.setFixedWidth(32)
            b.setToolTip(title)
        layout.addWidget(row(self.play, self.previous, self.slider, self.next, self.position))
        self.checkpoint = button("Stop here", lambda: self.set_stop(self.slider.value()))
        self.resume = button("All stages", lambda: self.set_stop(-1))
        self.checkpoint.setToolTip(
            "Use this material state as the plan result. Later stages remain editable."
        )
        self.legend = label("")
        self.details = label("")
        layout.addWidget(self.legend)
        layout.addWidget(self.details)
        layout.addWidget(row(self.checkpoint, self.resume))
        self.layout_main.insertWidget(self.layout_main.count() - 2, self.controls)

    def arm(self, key):
        if self.picking == key:
            self.refresh()
            return
        self.pause()
        self.picking = key
        self.apply.setEnabled(False)
        self.ok.setEnabled(False)
        self.controls.setEnabled(False)
        self.locate()
        self.window.display()
        self.window.set_filter("body")
        role = {
            "source": "intended part",
            "tool": "blank",
            "tools": "next removal",
            "targets": "fixture",
        }[key]
        self.feedback.setText("Select an earlier Work Part solid for the " + role + ".")

    def take(self, uid):
        if not self.picking:
            return super().take(uid)
        key = self.picking
        fid = uid.partition(":")[0]
        if fid not in self.names:
            self.feedback.setText("Choose an earlier closed solid in the Work Part.")
            return
        if key in self.collectors:
            if not self.collectors[key].add(fid):
                return
        elif key == "tool":
            with QSignalBlocker(self.fields["stock"]):
                self.set_value("stock", "Body")
            self.set_value(key, fid)
            if self.picking:
                self.input_changed()
        else:
            self.set_value(key, fid)
        if self.picking:
            self.refresh()

    def set_stop(self, i):
        self.stop = i
        self.input_changed()

    def prepare(self):
        self.pause()
        if self.picking:
            self.picking = ""
            self.window.set_filter(self.previous_filter)
        self.controls.setEnabled(True)
        box = self.value("stock") == "Box"
        strategy = self.value("strategy")
        skip = {"tool"} if box else set(MARGINS)
        if strategy != "Volumes":
            skip.add("tools")
        if strategy != "Slices":
            skip.update(("count", "side"))
        for key in self.skip | skip:
            self.show_field(key, key not in skip)
        self.skip = skip
        if strategy == "Compare":
            self.stop = -1
        with QSignalBlocker(self.stop_at):
            self.stop_at.setCurrentIndex(self.stop_at.findData(self.stop))
        self.stop_at.setEnabled(strategy != "Compare")
        self.show_dims.setEnabled(box)
        args = {k: self.value(k) for k in self.fields if k != "name" and k not in skip}
        args["stop"] = self.stop
        candidate = self.linked_values.parameters()
        for key in args:
            if key in KINDS:
                args[key] = assign(candidate, args[key], KINDS[key])
        self.proposed = args
        return self.d.plan_feature(
            self.kind,
            self.name.text().strip(),
            args,
            self.uid,
            parameters=candidate if candidate != self.d.meta["parameters"] else None,
        )

    def invalid(self, exc):
        self.pause()
        super().invalid(exc)
        self.report = None
        self.graphics = []
        self.table.setRowCount(0)
        self.coordinates.clear()
        self.issues.clear()
        self.details.clear()
        self.legend.clear()
        self.position.setText("—")
        self.controls.setEnabled(True)
        for w in (self.play, self.previous, self.next, self.slider, self.checkpoint):
            w.setEnabled(False)
        self.resume.setEnabled(self.stop != -1)
        if not any(box.hasFocus() for _, box, _ in self.dimensions.boxes.values()):
            self.dimensions.locate({})

    def preview(self, c):
        super().preview(c)
        self.report = c.model.parts[self.d.target].stock_plans[c.uid]
        self.cached_q = c.result.quantities
        self.configure_scene(c.uid)
        self.refresh_stages()

    def configure_scene(self, uid):
        args = self.proposed
        hidden = {
            uid,
            args["source"],
            args.get("tool"),
            *args.get("tools", []),
            *args.get("targets", []),
        }
        self.graphics = [
            item
            for item in self.window.scene_ids.values()
            if item["path"] != self.d.work or item["feature"] not in hidden
        ]

    def volume(self, n):
        return f"{n / self.scale**3:,.6g}"

    def refresh_stages(self):
        report = self.report
        levels = report["stages"]
        with QSignalBlocker(self.table):
            self.table.setRowCount(len(levels))
            for i, step in enumerate(levels):
                title = "Blank" if i == 0 else str(i)
                if step["uid"]:
                    title += " · " + self.names[step["uid"]]
                fields = [title, *[self.volume(step[k]) for k in ("removed", "residual", "gouge")]]
                for col, text in enumerate(fields):
                    item = QTableWidgetItem(text)
                    item.setToolTip(text)
                    if (col == 3 and step["gouge"]) or (
                        col == 0 and (step["removal_overlap"] or step["fixture_overlap"])
                    ):
                        item.setForeground(QColor("#b43024"))
                    self.table.setItem(i, col, item)
        with QSignalBlocker(self.slider):
            self.slider.setRange(0, report["stop"])
            self.slider.setValue(report["stop"])
        low, high = report["bounds"]

        def xyz(p):
            return "  ".join(f"{v / self.scale:.6g}" for v in p)

        self.coordinates.setText(
            f"Stock limits in setup XYZ · {self.d.units}\nLow   {xyz(low)}\nHigh   {xyz(high)}"
        )
        notes = report["issues"]
        self.issues.setText("\n".join(notes))
        self.issues.setStyleSheet("color:#ac3d1d" if notes else "")
        self.state_changed()

    def toggle(self):
        if self.timer.isActive():
            self.pause()
        elif self.report and self.slider.maximum() > 0:
            if self.slider.value() == self.slider.maximum():
                self.slider.setValue(0)
            self.timer.start()
            self.play.setText("Pause")

    def pause(self):
        self.timer.stop()
        self.play.setText("Play")

    def seek(self, delta):
        self.pause()
        self.slider.setValue(self.slider.value() + delta)

    def advance(self):
        self.slider.setValue(self.slider.value() + 1)
        if self.slider.value() >= self.slider.maximum():
            self.pause()

    def from_table(self, i, *_):
        if i >= 0 and self.report and not self.picking:
            self.pause()
            self.slider.setValue(i)

    def state_changed(self, *_):
        if not self.report or self.picking:
            return
        i = self.slider.value()
        n = self.slider.maximum()
        step = self.report["stages"][i]
        with QSignalBlocker(self.table):
            self.table.selectRow(i)
        self.position.setText(f"{i} / {n}")
        self.slider.setEnabled(n > 0)
        self.play.setEnabled(n > 0)
        self.previous.setEnabled(i > 0)
        self.next.setEnabled(i < n)
        self.checkpoint.setEnabled(i < n)
        self.resume.setEnabled(self.stop != -1)
        a = step["levels"]
        title = self.names.get(step["uid"], "Blank" if i == 0 else "Difference")
        if a:
            title += f" {self.proposed['side']} · {a[0] / self.scale:.4g} to {a[1] / self.scale:.4g} {self.d.units}"
        contacts = []
        for role, key in (("Stock", "fixture_overlap"), ("Removal", "removal_overlap")):
            contacts.extend(
                f"{role} / {self.names[uid]} · {self.volume(volume)}"
                for uid, volume in step[key].items()
            )
        lines = [
            title + "    ·    Volumes in " + self.d.units + "³",
            f"Removed {self.volume(step['removed'])} (+{self.volume(step['delta'])})   ·   Stock left {self.volume(step['remaining'])}",
            f"Excess {self.volume(step['residual'])}   ·   Gouge {self.volume(step['gouge'])}   ·   Short {self.volume(self.report['shortage'])}",
        ]
        self.details.setText("\n".join([*lines, *contacts[:2]]))
        self.details.setToolTip("\n".join([*lines, *contacts]))
        self.draw_state()
        self.locate()

    def draw_state(self, *_):
        if not self.report or self.picking:
            return
        step = self.report["stages"][self.slider.value()]
        shapes = step["shapes"]
        entries = list(self.graphics)
        mode = self.display_mode.currentData()

        def show(shape, color, opacity=1.0):
            if shape is not None:
                entries.append(
                    dict(
                        id=f"StockReview{len(entries)}",
                        shape=shape,
                        frame=ABS,
                        color=COLOURS[color],
                        pickable=False,
                        opacity=opacity,
                    )
                )

        if mode == "compare":
            show(shapes["kept"], "kept")
            show(shapes["residual"], "residual")
            show(shapes["gouge"], "gouge")
            show(self.report["shortage_shape"], "shortage")
            text = "Blue retained   ·   Amber excess   ·   Red gouge   ·   Purple short"
        elif mode == "remaining":
            show(shapes["remaining"], "remaining")
            text = "Current material"
        elif mode == "removed":
            show(shapes["removed"], "removed")
            text = (
                "Green · Material removed in this stage"
                if shapes["removed"]
                else "No removal at this stage"
            )
        elif mode == "loss":
            show(shapes["gouge"], "gouge")
            show(self.report["shortage_shape"], "shortage")
            text = (
                "Red gouge   ·   Purple initial shortage"
                if step["gouge"] or self.report["shortage"]
                else "No missing material at this stage"
            )
        else:
            show(shapes["remaining"], "remaining", 0.25)
            text = "Pink · Volumetric fixture overlap at this stage"
        if mode == "fixtures" or self.show_fixtures.isChecked():
            for shape in self.report["fixtures"].values():
                show(shape, "fixture", 0.38)
            for key in ("stock_hits", "change_hits"):
                for overlap in shapes[key].values():
                    show(overlap, "overlap")
        self.legend.setText(text)
        self.window.view.scene.set_items(entries)
        self.window.view.update()

    def locate(self, *_):
        values = {}
        if self.show_dims.isChecked() and self.report and not self.picking:
            values = {
                k: (*pair, *OFFSETS[MARGINS.index(k)])
                for k, pair in self.report["dimensions"].items()
            }
        self.dimensions.locate(values, quantities=self.cached_q)

    def status(self, c):
        report = self.report
        notes = report["issues"]
        label = (
            "All stages" if self.stop == -1 else f"Through {self.stop} of {report['count']} stages"
        )
        return (
            label
            + f"   ·   Part {self.volume(report['part'])}   ·   Planned {self.volume(report['planned'])} {self.d.units}³"
            + (f"\n{len(notes)} findings · " + notes[0] if notes else "")
        )

    def after_commit(self, uid, close):
        self.linked_values.committed()
        self.pause()
        if not close:
            self.uid = uid
            self.building = True
            for key in self.proposed:
                if key in KINDS:
                    self.set_value(key, self.proposed[key])
            self.building = False
        super().after_commit(uid, close)
        if not close:
            self.configure_scene(uid)
            self.state_changed()

    def dispose(self):
        self.pause()
        self.linked_values.close()
        self.dimensions.close()
        self.window.set_filter(self.previous_filter)
