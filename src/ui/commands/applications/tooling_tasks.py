"""Mold and progressive strip tools in the shared Work Part view."""

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
)

from core.design import index
from core.dimension_inputs import assign
from core.frames import ABS
from core.history import referenced
from core.units import UNITS
from tooling.fields import DEFAULTS, CORE_OUTPUTS, STRIP_OUTPUTS, DIE_OUTPUTS, FIELDS

from ui.catalog import NAMES
from ui.parameters.dimension_inputs import attach, quantities
from ui.parameters.dimensions import Dimensions
from ui.editor import button, label, row
from ui.parameters.linked_values import LinkedValues
from ui.task import Task


CALLOUTS = {
    "offset": ("Split", 54, -52),
    "end_margin": ("End", -50, -56),
    "side_margin": ("Side", 48, 53),
    "core_stock": ("Core", -76, 38),
    "cavity_stock": ("Cavity", 80, -42),
    "opening": ("Open", -84, 8),
    "shrinkage": ("Shrink %", 28, -50),
    "factor": ("Scale", 28, -50),
    "web": ("Min web", 50, 59),
    "carrier": ("Rail", -56, 48),
    "thickness": ("Gauge", -60, 0),
    "pitch": ("Pitch", 0, -54),
    "angle": ("Turn", -52, -48),
    "pilot_diameter": ("Pilot", 55, 64),
    "depth": ("Die", -52, 45),
    "height": ("Punch", 84, -32),
    "clearance": ("Gap", 45, 50),
}


class ToolingTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, uid)
        self.setFixedWidth(400)
        self.linked_values = LinkedValues(self)
        self.mold = kind == "mold_split"
        self.original_filter = window.filter.currentData()
        self.picking = ""
        self.report = None
        self.segments = {}
        self.cached_q = None
        self.skip = set()
        records = index(self.d.design[self.d.target]["features"])
        original = records.get(uid, {})
        self.raw = {**DEFAULTS[kind], **original.get("args", {})}
        history = list(records)
        self.consumers = set()
        if uid:
            self.consumers.add(uid)
            for fid in history[history.index(uid) + 1 :]:
                if self.consumers.intersection(referenced(records[fid]["args"])):
                    self.consumers.add(fid)
            history = history[: history.index(uid)]
        built = self.d.active
        sources = [("", "Choose product" if self.mold else "Choose blank")]
        for fid in reversed(history):
            if fid in built.facets or (fid not in built.outputs and fid != self.raw["target"]):
                continue
            source = built.shapes.get(fid)
            if source is not None and (
                len(source.Solids) == 1
                or (not self.mold and not source.Solids and len(source.Faces) <= 1 and source.Edges)
            ):
                sources.append((fid, records[fid]["name"]))
        if not uid and len(sources) > 1:
            selected = window.selected_id()
            self.raw["target"] = (
                selected if selected and selected in dict(sources) else sources[1][0]
            )
            if selected == self.raw["target"] and ":Face" in window.view.selected:
                try:
                    self.raw["plane"] = window.face_support(window.view.selected)
                except ValueError:
                    pass
        names = {r["name"] for r in records.values()}
        name = next(
            f"{NAMES[kind]} {i}"
            for i in range(1, len(names) + 2)
            if f"{NAMES[kind]} {i}" not in names
        )
        self.name = self.field("name", original.get("name", name))
        self.add("target", "Product" if self.mold else "Blank", sources)
        self.add("output", "Result", CORE_OUTPUTS if self.mold else STRIP_OUTPUTS)
        self.add(
            "plane",
            "Parting plane" if self.mold else "Feed plane",
            window.frame_options("plane", uid),
        )
        self.pick_target = button(
            "Pick product" if self.mold else "Pick blank", lambda: self.arm("target")
        )
        self.pick_plane = button("Pick face", lambda: self.arm("plane"))
        self.form.addRow(
            row(self.pick_target, self.pick_plane, button("Fit preview", window.view.fit))
        )
        if self.mold:
            self.mold_options()
        else:
            self.strip_options()
        self.add("keep_original", "Keep original geometry visible and exportable")
        self.show_dims = QCheckBox("Edit dimensions in view")
        self.show_dims.setChecked(True)
        self.show_dims.toggled.connect(self.locate)
        self.form.addRow(self.show_dims)
        self.dimensions = Dimensions(window.view, lambda: quantities(self), panel=self)
        for key, (title, _, _) in CALLOUTS.items():
            if key in self.fields:
                self.dimensions.attach(key, title, self.fields[key])

    def add(self, key, title, options=None):
        box = self.field(key, self.raw[key], options, text=title)
        if key in FIELDS:
            attach(box, FIELDS[key], lambda: quantities(self), self.linked_values)
            box.returnPressed.connect(self.window.confirm)
        return box

    def mold_options(self):
        self.add("centered", "Use the product midpoint as split reference")
        self.add("offset", "Split offset")
        self.add("reverse", "Reverse core and cavity")
        self.add("compensation", "Compensation", ["Shrinkage", "Scale", "None"])
        self.add("shrinkage", "Shrinkage %")
        self.add("factor", "Scale factor")
        self.add(
            "origin",
            "Scale about",
            [("", "Product center")] + self.window.frame_options("point", self.uid),
        )
        self.add(
            "pins",
            "Bore pins",
            [
                ("Split", "Meet at split"),
                ("Core", "Extend from core"),
                ("Cavity", "Extend from cavity"),
            ],
        )
        self.add("end_margin", "X margin")
        self.add("side_margin", "Y margin")
        self.add("core_stock", "Core backing")
        self.add("cavity_stock", "Cavity backing")
        self.add("opening", "Open by")
        self.form.addRow(
            label(
                "The core is on the negative normal side. Pin extensions require full circular through-holes. The opening moves the cavity in the model."
            )
        )

    def strip_options(self):
        self.add("reverse", "Reverse feed along plane X")
        self.add("angle", "Blank rotation")
        self.add("thickness", "Gauge")
        self.add("stations", "Stations")
        self.add("rows", "Rows")
        self.add("alternate", "Rotate alternate rows by 180°")
        self.add("automatic_pitch", "Set pitch from blank and web")
        self.add("pitch", "Pitch")
        self.add("web", "Minimum web")
        self.add("carrier", "Carrier width")
        self.add("pilots", "Pilot rails", ["None", "Near", "Far", "Both"])
        self.add("pilot_diameter", "Pilot diameter")
        self.add("pierce", "Pierce at")
        self.add("blank_last", "Blank at last station")
        self.add("blank", "Blank at")
        self.add("clearance", "Radial clearance")
        self.add("depth", "Die thickness")
        self.add("height", "Punch length")
        self.add("opening", "Open each side")
        self.schedule = QTableWidget(0, 3)
        self.schedule.setHorizontalHeaderLabels(["Station", "Action", "Strip"])
        self.schedule.verticalHeader().hide()
        self.schedule.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.schedule.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.schedule.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.schedule.setAlternatingRowColors(True)
        self.schedule.setFixedHeight(155)
        header = self.schedule.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.form.addRow(self.schedule)
        self.pierce_here = button("Pierce here", lambda: self.station("pierce"))
        self.blank_here = button("Blank here", lambda: self.station("blank"))
        self.form.addRow(row(self.pierce_here, self.blank_here))
        self.form.addRow(
            label(
                "Use one flat solid or closed profile. Set pitch along plane X. Select a station row to move an operation there."
            )
        )

    def station(self, key):
        i = self.schedule.currentRow() + 1
        if i < 1:
            self.feedback.setText("Select a station first.")
            return
        if key == "blank":
            with QSignalBlocker(self.fields["blank_last"]):
                self.set_value("blank_last", False)
        self.set_value(key, i)
        if key == "blank" and "blank" in self.skip:
            self.input_changed()

    def fill_schedule(self):
        schedule = self.report["schedule"]
        previous = max(0, self.schedule.currentRow())
        self.schedule.setRowCount(len(schedule))
        for i, stage in enumerate(schedule):
            actions = []
            for key, title in (("pilots", "Pilot"), ("holes", "Pierce"), ("blanks", "Blank")):
                if stage[key]:
                    actions.append(f"{title} ×{stage[key]}")
            values = (str(stage["station"]), " + ".join(actions) or "Idle", stage["state"])
            for j, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.schedule.setItem(i, j, item)
        self.schedule.selectRow(min(previous, len(schedule) - 1))
        self.pierce_here.setEnabled("pierce" not in self.skip)
        self.blank_here.setEnabled(True)

    def configure(self):
        skip = set()
        output = self.value("output")
        if self.mold:
            if self.value("compensation") != "Shrinkage":
                skip.add("shrinkage")
            if self.value("compensation") != "Scale":
                skip.add("factor")
            if self.value("compensation") == "None":
                skip.add("origin")
            if output != "Pair":
                skip.add("opening")
            if output not in ("Pair", "Core", "Cavity"):
                skip.update(("core_stock", "cavity_stock"))
            if output == "Compensated part":
                skip.update(("pins", "end_margin", "side_margin", "offset", "centered", "reverse"))
        else:
            shape = self.d.active.shapes.get(self.value("target"))
            if shape is not None:
                if shape.Solids:
                    skip.add("thickness")
                if (shape.Faces and not any(len(f.Wires) > 1 for f in shape.Faces)) or (
                    not shape.Faces and len(shape.Wires) <= 1
                ):
                    skip.add("pierce")
            if self.value("automatic_pitch"):
                skip.add("pitch")
            if self.value("blank_last"):
                skip.add("blank")
            if self.value("pilots") == "None":
                skip.add("pilot_diameter")
            if output not in DIE_OUTPUTS:
                skip.update(("clearance", "height", "depth", "opening"))
        for key in self.skip | skip:
            self.show_field(key, key not in skip)
        self.skip = skip

    def arm(self, key):
        if self.picking == key:
            self.refresh()
            return
        self.picking = key
        self.apply.setEnabled(False)
        self.ok.setEnabled(False)
        self.locate()
        w = self.window
        w.display()
        target = self.value("target")
        if target and target not in w.scene_ids:
            w.scene_ids = {
                k: item
                for k, item in w.scene_ids.items()
                if item["path"] != self.d.work or item["feature"] not in self.consumers
            }
            w.scene_ids[target] = dict(
                id=target,
                path=self.d.work,
                feature=target,
                shape=self.d.active.shapes[target],
                frame=ABS,
                color=(0.72, 0.77, 0.82),
                preview=False,
                context=False,
            )
            w.view.scene.set_items(list(w.scene_ids.values()))
            w.view.update()
        w.set_filter("face" if key == "plane" else "body" if self.mold else "all")
        self.feedback.setText(
            "Pick a planar face or datum plane."
            if key == "plane"
            else "Select a source in the Work Part."
        )

    def take(self, uid):
        if not self.picking:
            return super().take(uid)
        try:
            if self.picking == "plane":
                key = self.window.face_support(uid) if ":Face" in uid else uid
            else:
                key = uid.partition(":")[0]
            if not self.set_value(self.picking, key):
                raise ValueError("Choose geometry in this Work Part before the current operation")
            if self.picking:
                self.refresh()
        except (ValueError, RuntimeError) as exc:
            self.feedback.setText(str(exc))

    def prepare(self):
        if self.picking:
            self.picking = ""
            self.window.set_filter(self.original_filter)
        self.configure()
        args = {k: self.value(k) for k in self.fields if k not in self.skip and k != "name"}
        params = self.d.meta["parameters"]
        candidate = self.linked_values.parameters()
        for key in args:
            if key in FIELDS:
                args[key] = assign(candidate, args[key], FIELDS[key])
        self.proposed = args
        return self.d.plan_feature(
            self.kind,
            self.name.text().strip(),
            args,
            self.uid,
            parameters=candidate if candidate != params else None,
        )

    def invalid(self, exc):
        super().invalid(exc)
        if not self.mold:
            self.schedule.setRowCount(0)
            self.pierce_here.setEnabled(False)
            self.blank_here.setEnabled(False)
        self.report = None
        if not any(edit.hasFocus() for _, edit, _ in self.dimensions.boxes.values()):
            self.segments = {}
            self.locate()

    def preview(self, c):
        super().preview(c)
        self.report = c.model.parts[self.d.target].tooling[c.uid]
        self.segments = {
            key: (*pair, *CALLOUTS[key][1:])
            for key, pair in self.report["dimensions"].items()
            if key not in self.skip
        }
        self.cached_q = c.result.quantities
        self.locate()
        if not self.mold:
            self.fill_schedule()

    def locate(self, *_):
        show = self.show_dims.isChecked() and not self.picking
        self.dimensions.locate(self.segments if show else {}, quantities=self.cached_q)

    def status(self, c):
        r = self.report
        unit = self.d.units
        scale = UNITS[unit][0]
        if self.mold:
            if "core_volume" not in r:
                if "line_count" in r:
                    return f"{r['line_count']} loops · {r['shutoffs']} shutoffs · {r['parting_length'] / scale:.6g} {unit}"
                return f"Scale ×{r['factor']:.7g} · {r['product_volume'] / scale**3:,.5g} {unit}³"
            msg = f"Core {r['core_volume'] / scale**3:,.6g} · Cavity {r['cavity_volume'] / scale**3:,.6g} {unit}³"
            sides = [
                title
                for key, title in (("core_overlap", "core"), ("cavity_overlap", "cavity"))
                if r.get(key, 0) > 1e-6
            ]
            if sides:
                msg += "\nProduct overlaps the " + " and ".join(sides) + " at the tested offset."
            return msg
        size = " × ".join(f"{v / scale:.5g}" for v in r["size"])
        return f"{size} {unit}\nPitch {r['pitch'] / scale:.5g} {unit} · Net use {100 * r['utilization']:.2f}%"

    def after_commit(self, uid, close):
        self.linked_values.committed()
        if not close:
            self.uid = uid
            self.consumers.add(uid)
            self.building = True
            for key in self.proposed:
                if key in FIELDS:
                    self.set_value(key, self.proposed[key])
            self.building = False
            self.locate()
        super().after_commit(uid, close)

    def dispose(self):
        self.linked_values.close()
        self.dimensions.close()
        self.window.set_filter(self.original_filter)
