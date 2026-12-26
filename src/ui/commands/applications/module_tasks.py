"""Module and data-only template tasks in the active Work Part."""

from math import degrees

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem

from assembly.links import member_kind
from core.design import index
from modules import commands, templates
from modules.procedure import RAIL, rail
from modules.schema import DIMENSIONS, fields

from ui.editor import button, label, row
from ui.task import Task


def _grid(columns, height, changed):
    grid = QTableWidget(0, len(columns))
    grid.setHorizontalHeaderLabels(columns)
    grid.setMinimumWidth(50)
    grid.setFixedHeight(height)
    grid.verticalHeader().hide()
    grid.itemChanged.connect(changed)
    return grid


def _entry(grid, name, enabled, text, *extra):
    i = grid.rowCount()
    grid.insertRow(i)
    check = QTableWidgetItem(name)
    check.setFlags((check.flags() & ~Qt.ItemIsEditable) | Qt.ItemIsUserCheckable)
    check.setCheckState(Qt.Checked if enabled else Qt.Unchecked)
    check.setToolTip(name)
    grid.setItem(i, 0, check)
    for j, value in enumerate([text, *extra], 1):
        grid.setItem(i, j, QTableWidgetItem(str(value)))


def _checked(grid, rows):
    for i, key in enumerate(rows):
        if grid.item(i, 0).checkState() == Qt.Checked:
            yield (key, *(grid.item(i, j).text().strip() for j in range(1, grid.columnCount())))


def _items(box, options, value):
    old = box.blockSignals(True)
    box.clear()
    for k, name in options:
        box.addItem(name, k)
    box.setCurrentIndex(max(0, box.findData(value)))
    box.blockSignals(old)


class ModuleTask(Task):
    def __init__(self, window, kind):
        super().__init__(window, kind, apply=kind in ("feature_template", "insert_module"))
        self.graph = self.d.design
        self.part = self.graph[self.d.target]
        self.entries = index(self.part["features"])
        self.features = list(self.entries)
        self.selected = window.selected_id()
        self.publishers = {key: (pid, info) for pid, key, info in commands.publishers(self.d)}
        self.instances = dict(commands.instances(self.d))
        self.source_id = self.port_id = self.loaded = self.output_id = None
        self.ports = []
        self.reference_fields = []
        self.info = label("")
        if kind in ("feature_template", "publish_module"):
            self._author()
        elif kind == "algorithmic_modeling":
            self.field("name", "Rail", text="Prefix")
            self.field("plane", "ABS.XY", window.frame_options("plane"))
            self.field("count", 4, text="Holes")
            for key, value in RAIL.items():
                self.field(key, value)
            self.form.addRow(
                label(
                    "Drilled rail · Bores span the length between equal end insets. "
                    "Edit the five named expressions to regenerate the feature chain."
                )
            )
        elif kind == "insert_module":
            items = [
                (fid, self.graph[pid]["name"] + " · " + pub["name"])
                for fid, (pid, pub) in self.publishers.items()
            ]
            self.field(
                "publisher", self.selected, items or [("", "Publish a module first")], text="Module"
            )
            self.field("name", "", text="Instance")
        else:
            entries = [(fid, link["name"]) for fid, link in self.instances.items()]
            selected = self.entries.get(self.selected, {}).get("module_anchor", self.selected)
            self.field("instance", selected, entries or [("", "No local instances")])
            if kind == "module_outputs":
                self.field("output", "", [])
                self.field("name", "", text="Result name")
            if kind == "update_modules":
                self.field("action", "Regenerate", ["Regenerate", "Reset overrides", "Detach"])
                self.form.addRow(
                    label(
                        "Changes propagate automatically. Regenerate verifies every linked "
                        "instance. Detach keeps the ordinary features and named outputs."
                    )
                )
        self.form.addRow(self.info)

    def _author(self):
        template = self.kind == "feature_template"
        ids = [
            (fid, r["name"])
            for fid, r in self.entries.items()
            if fid in self.d.active.shapes
            and r["op"] in (templates.SUPPORTED if template else DIMENSIONS)
        ]
        chosen = [fid for fid, _ in ids if fid in self.window.selected_ids()]
        last = self.selected if self.selected in dict(ids) else (ids[-1][0] if ids else "")
        if template:
            self.field("feature", last, ids or [("", "Load a template")])
            self.form.addRow(
                row(
                    button("Load template…", self.load_file),
                    button("Save template…", self.save_file),
                )
            )
        else:
            self.field("first", chosen[0] if chosen else last, ids or [("", "Select features")])
            self.field("last", chosen[-1] if chosen else last, ids or [("", "Select features")])
        self.field("name", "", text="Name")
        self.help = label(
            "Check dimensions to expose. Edit the names and inclusive limits in the table."
        )
        self.form.addRow(self.help)
        self.grid = _grid(["Dimension", "Name", "Min", "Max"], 172, self.input_changed)
        self.form.addRow(self.grid)
        if not template:
            self.form.addRow(label("Named results", "heading"))
            self.results = _grid(["Member", "Output name"], 110, self.input_changed)
            self.form.addRow(self.results)
        self.slots = []
        self.members = []

    def _setup_range(self):
        if self.kind == "feature_template":
            first = last = self.value("feature")
            self.grid.setVisible(first != "external")
            self.help.setVisible(first != "external")
            if first == "external":
                return
        else:
            first, last = self.value("first"), self.value("last")
        if not first or not last:
            raise ValueError("Choose an active feature or load a feature template")
        if self.source_id == (first, last):
            return
        members = self.features[self.features.index(first) : self.features.index(last) + 1]
        if not 1 <= len(members) <= 64:
            raise ValueError("Select one to 64 ordered history members")
        self.building = True
        try:
            self.slots = []
            self.grid.setRowCount(0)
            if self.kind == "publish_module":
                self.results.setRowCount(0)
            for fid in members:
                rec = self.entries[fid]
                if self.kind == "publish_module":
                    _entry(self.results, rec["name"], fid == last, rec["name"])
                for key, (kind, raw) in fields(rec).items():
                    n = self.d.result.quantities.read(raw, kind)
                    if kind == "angle":
                        n = degrees(n)
                    unit = " deg" if kind == "angle" else " mm"
                    name = key.replace("_", " ").title()
                    if len(members) > 1:
                        name = rec["name"] + " " + name
                    low = min(n * 2, -1) if n <= 0 else n / 2
                    high = max(n * 2, 1)
                    _entry(
                        self.grid,
                        f"{name} · {n:.6g}{unit}",
                        False,
                        name,
                        f"{low:.10g}{unit}",
                        f"{high:.10g}{unit}",
                    )
                    self.slots.append((fid, key))
            for i, size in enumerate((130, 105, 82, 82)):
                self.grid.setColumnWidth(i, size)
            self.set_value(
                "name",
                self.entries[last]["name"]
                + (" copy" if self.kind == "feature_template" else " module"),
            )
            self.members = members
            self.source_id = (first, last)
        finally:
            self.building = False

    def _capture(self):
        if self.value("feature") == "external":
            return self.loaded
        self._setup_range()
        inputs = [(key, name, lo, hi) for (_, key), name, lo, hi in _checked(self.grid, self.slots)]
        return templates.capture(self.d, self.value("feature"), self.value("name"), inputs)

    def save_file(self):
        try:
            data = self._capture()
            path, _ = QFileDialog.getSaveFileName(
                self, "Save Feature Template", "", "Feature template (*.json)"
            )
            if path:
                templates.save(data, path)
                self.feedback.setText("Saved feature template")
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Cannot save template", str(exc))

    def load_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Feature Template", "", "Feature template (*.json)"
        )
        if not path:
            return
        try:
            self.loaded = templates.load(path)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Cannot load template", str(exc))
            return
        self.building = True
        box = self.fields["feature"]
        i = box.findData("external")
        if i >= 0:
            box.removeItem(i)
        box.addItem(self.loaded["name"] + " · file", "external")
        self.set_value("feature", "external")
        self.set_value("name", self.loaded["name"])
        self.port_id = self.source_id = None
        self.building = False
        self.input_changed()

    def _choices(self, kind):
        if kind in ("point", "axis", "plane", "csys"):
            return self.window.frame_options(kind)
        return [
            (key, self.entries[key]["name"])
            for key in self.d.active.shapes
            if key in self.entries and member_kind(self.d, self.d.target, key) == kind
        ]

    def _bindings(self, uid, record, link=None, portable=False):
        identity = (
            uid,
            tuple((s["field"], s["name"], s["low"], s["high"]) for s in record["inputs"]),
        )
        if self.port_id != identity:
            self.building = True
            try:
                prior = (
                    {k: self.value(k) for k in self.ports}
                    if self.port_id and self.port_id[0] == uid
                    else {}
                )
                for key in self.ports:
                    self.form.removeRow(self.fields.pop(key))
                    del self.rows[key], self.initial[key]
                self.ports = []
                self.reference_fields = []
                for i, spec in enumerate(record["references"]):
                    key = f"ref_{i}"
                    choices = self._choices(spec["kind"])
                    initial = (
                        link["references"][i]
                        if link
                        else (self.selected if self.selected in dict(choices) else "")
                    )
                    box = self.field(
                        key,
                        prior.get(key, initial),
                        [("", "Choose " + spec["kind"]), *choices],
                        text=spec["name"][:19],
                    )
                    box.setToolTip(spec["name"])
                    self.ports.append(key)
                    self.reference_fields.append(key)
                for i, spec in enumerate(record["inputs"]):
                    key = f"input_{i}"
                    if portable:
                        initial = templates.canonical(
                            record["dimensions"][spec["field"]], spec["kind"]
                        )
                        limits = [
                            templates.canonical(spec[k], spec["kind"]) for k in ("low", "high")
                        ]
                    else:
                        initial = link["values"][i] if link else ""
                        limits = [str(spec[k]) for k in ("low", "high")]
                    box = self.field(key, prior.get(key, initial), text=spec["name"][:19])
                    box.setPlaceholderText("Follow source")
                    box.setToolTip(spec["name"] + " · " + " to ".join(limits))
                    self.ports.append(key)
                if self.kind == "insert_module":
                    self.set_value("name", record["name"] + " " + str(len(self.instances) + 1))
                self.port_id = identity
                self.active = self.reference_fields[0] if self.reference_fields else ""
            finally:
                self.building = False
        refs = [self.value(k) for k in self.reference_fields]
        values = [self.value(f"input_{i}") for i, _ in enumerate(record["inputs"])]
        return refs, values

    def _results(self, uid, link):
        outputs = index(self.part["interfaces"])
        if self.port_id != uid:
            choices = [(k, outputs[k]["name"]) for k in link["interfaces"]]
            _items(self.fields["output"], choices, choices[0][0])
            self.port_id = uid
        selected = self.value("output")
        out = outputs[selected]
        if selected != self.output_id:
            self.building = True
            self.set_value("name", out["name"])
            self.building = False
            self.output_id = selected
        self.info.setText(
            "Use this " + out["kind"] + " in later features or as a linked product interface. "
            "Renaming keeps existing references."
        )
        return commands.rename_output(self.d, uid, selected, self.value("name"))

    def prepare(self):
        self.message = "Ready to apply"
        if self.kind == "algorithmic_modeling":
            return rail(
                self.d,
                self.value("name"),
                self.value("plane"),
                self.value("count"),
                {k: self.value(k) for k in RAIL},
            )
        if self.kind == "publish_module":
            self._setup_range()
            exposed = [
                (*pair, name, lo, hi) for pair, name, lo, hi in _checked(self.grid, self.slots)
            ]
            outputs = list(_checked(self.results, self.members))
            self.message = (
                f"{len(self.members)} features · {len(exposed)} dimensions · {len(outputs)} results"
            )
            return commands.publish(self.d, self.value("name"), self.members, exposed, outputs)
        if self.kind == "feature_template":
            self._setup_range()
            data = self._capture()
            self.info.setText(
                "Choose replacement references and values. Saved files contain numeric sizes in mm or radians."
            )
            refs, values = self._bindings(self.value("feature"), data, portable=True)
            return templates.place(self.d, data, self.value("name"), refs, values)
        if self.kind == "insert_module":
            uid = self.value("publisher")
            if uid not in self.publishers:
                raise ValueError("Publish a module from existing features first")
            owner, pub = self.publishers[uid]
            self.info.setText(
                "Choose work references. Blank dimensions follow the publisher.\nResults · "
                + ", ".join(o["name"] for o in pub["outputs"])
            )
            refs, values = self._bindings(uid, pub)
            return commands.instantiate(self.d, owner, uid, self.value("name"), refs, values)
        uid = self.value("instance")
        if self.kind == "update_modules":
            self.message = (
                "Verified all linked features"
                if self.value("action") == "Regenerate"
                else self.value("action")
            )
            return commands.update(self.d, uid, action=self.value("action"))
        if uid not in self.instances:
            raise ValueError("Insert a module in this Work Part first")
        link = self.instances[uid]
        if self.kind == "module_outputs":
            return self._results(uid, link)
        pub = commands.publication(self.graph, link["source"], link["publication"])
        self.info.setText(
            "Source · " + pub["name"] + "\nClear a dimension to restore its published value."
        )
        refs, values = self._bindings(uid, pub, link)
        return commands.bind(self.d, uid, refs, values)

    def status(self, change):
        return self.message

    def take(self, uid):
        key = self.active
        if self.reference_fields:
            if key not in self.reference_fields:
                key = next(
                    (k for k in self.reference_fields if not self.value(k)),
                    self.reference_fields[0],
                )
            if ":Face" in uid:
                try:
                    uid = self.window.face_support(uid)
                except ValueError as exc:
                    self.invalid(exc)
                    return
            if self.set_value(key, uid):
                self.active = next((k for k in self.reference_fields if not self.value(k)), key)
            return
        if "instance" in self.fields:
            self.set_value("instance", self.entries.get(uid, {}).get("module_anchor", uid))
        elif "feature" in self.fields:
            self.set_value("feature", uid)
        else:
            super().take(uid)

    def after_commit(self, uid, close):
        if not close and self.kind == "insert_module":
            self.instances = dict(commands.instances(self.d))
            self.building = True
            pub = self.publishers[self.value("publisher")][1]
            self.set_value("name", pub["name"] + " " + str(len(self.instances) + 1))
            self.building = False
        super().after_commit(uid, close)
