"""Integrated placement, family table and provisional replacement commands."""

import json
from collections import Counter

from PySide6.QtWidgets import (
    QFileDialog,
    QMessageBox,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
)

from assembly.components import insert
from assembly.components.parts_library import FAMILIES, mm, preset, table
from assembly.components.parts_placement import locate, place, substitute
from core.design import index
from ui.editor import button, label, row
from ui.task import Task


LABELS = dict(
    diameter="Diameter",
    bore="Bore",
    length="Length",
    flats="Across flats",
    head_height="Head height",
    thickness="Thickness",
    width="Width",
    height="Height",
)


def _templates(doc):
    graph = doc.design
    # Exclude every definition that could introduce a cycle, even if suppressed.
    blocked = {doc.target}
    while True:
        count = len(blocked)
        blocked.update(
            pid
            for pid, p in graph.items()
            if any(c["definition"] in blocked for c in p["components"])
        )
        if len(blocked) == count:
            break
    names = Counter(p["name"] for p in graph.values())
    for pid, p in graph.items():
        if pid in blocked or p.get("family", {}).get("provisional"):
            continue
        name = p["name"]
        yield pid, name if names[name] == 1 else f"{name} · {pid[1:8]}"


def _set_items(box, items, current):
    old = box.blockSignals(True)
    box.clear()
    for key, text in items:
        box.addItem(text, key)
    box.setCurrentIndex(max(0, box.findData(current)))
    box.blockSignals(old)


class PartsTask(Task):
    def __init__(self, window, kind):
        super().__init__(window, kind, apply=kind != "placeholder_component")
        self.path_colors = {}
        self.staged = None
        self.last_kind = ""
        self.last_preset = None
        self.table_mode = kind == "part_family"
        self.shapes = kind in ("shape_component", "placeholder_component")
        self.product = kind == "insert_product"
        self.replacement = kind == "placeholder_component"
        if self.table_mode:
            self._table_controls()
        elif self.replacement:
            self._replacement_controls()
        else:
            self._placement_controls()

    def _replacement_controls(self):
        graph = self.d.design
        proxies = [
            (c["id"], c["name"])
            for c in graph[self.d.target]["components"]
            if c["id"] in self.d.active.poses
            and graph[c["definition"]].get("family", {}).get("provisional")
        ]
        selected = self.window.selected_id()
        if len(proxies) > 1:
            proxies.insert(0, ("", "Choose placeholder"))
        self.field("placeholder", selected, proxies or [("", "No placeholders")], text="Replace")
        self.field(
            "definition", "", [("", "Select project part"), *_templates(self.d)], text="With"
        )
        self.form.addRow(
            label(
                "Shape Component creates a provisional volume. Choose its replacement "
                "from this project. Update Part Family can add a size without placing it."
            )
        )
        self.form.addRow(
            label(
                "The occurrence keeps its position and constraints. Other uses of the "
                "placeholder stay unchanged."
            )
        )

    def _family_controls(self, selected=""):
        families = [
            (k, f.label)
            for k, f in FAMILIES.items()
            if self.table_mode or f.provisional == self.shapes
        ]
        self.field("family", selected, families)
        self.field("sample", 1, [], text="Size preset")
        self.note = label("")
        self.form.addRow(self.note)

    def _table_controls(self):
        graph = self.d.design
        selected = self.window.selected_id()
        pid = (
            index(graph[self.d.target]["components"])
            .get(selected, {})
            .get("definition", self.d.target)
        )
        family = graph[pid].get("family", {}).get("kind")
        if not family:
            family = next((p["family"]["kind"] for p in graph.values() if p.get("family")), "")
        self._family_controls(family)
        self.grid = QTableWidget()
        self.grid.setFixedHeight(180)
        self.grid.setMinimumWidth(60)
        self.grid.itemChanged.connect(self.input_changed)
        self.form.addRow(self.grid)
        self.form.addRow(
            row(button("Add preset row", self.add_row), button("Reset table", self.reset))
        )
        self.form.addRow(
            label(
                "Edit cells to update every use of a member. New rows become project parts "
                "in Parts Library. Sizes capture the current value in mm."
            )
        )
        self.uses = QPlainTextEdit()
        self.uses.setReadOnly(True)
        self.uses.setFixedHeight(90)
        self.uses.setPlaceholderText("Affected occurrences will appear here")
        self.form.addRow(self.uses)
        self._sync_family()
        self._select_row(pid)

    def _load_grid(self, family):
        keys = FAMILIES[family].fields
        self.grid.clear()
        self.grid.setColumnCount(1 + len(keys))
        self.grid.setRowCount(0)
        self.grid.setHorizontalHeaderLabels(["Member"] + [LABELS[k] for k in keys])
        self.initial_rows = {}
        for pid, p in self.d.design.items():
            info = p.get("family", {})
            if info.get("kind") == family:
                self._append_row(pid, p["name"], {k: mm(info["sizes"][k]) for k in keys})
        self.grid.resizeColumnsToContents()
        for col in range(self.grid.columnCount()):
            width = self.grid.columnWidth(col)
            self.grid.setColumnWidth(col, max(80, min(160, width + 6)))
        self.grid.scrollToTop()

    def _append_row(self, pid, name, forms):
        i = self.grid.rowCount()
        self.grid.insertRow(i)
        if pid:
            self.initial_rows[i] = (pid, name, forms)
        for j, text in enumerate([name, *forms.values()]):
            item = QTableWidgetItem(text)
            item.setToolTip("Part name" if j == 0 else "Length · blank units use " + self.d.units)
            self.grid.setItem(i, j, item)
        self.grid.setCurrentCell(i, 0)

    def _select_row(self, pid):
        for i, (member, _, _) in self.initial_rows.items():
            if member == pid:
                self.grid.setCurrentCell(i, 0)
                self.grid.scrollToItem(self.grid.item(i, 0))
                return

    def add_row(self):
        self.building = True
        self._append_row("", "", preset(self.value("family"), self.value("sample")))
        self.building = False
        self.input_changed()

    def reset(self):
        self.last_kind = ""
        self.input_changed()

    def _changed_rows(self):
        keys = FAMILIES[self.value("family")].fields
        changed = []
        for i in range(self.grid.rowCount()):
            original = self.initial_rows.get(i)
            name = self.grid.item(i, 0).text().strip()
            forms = {key: self.grid.item(i, j + 1).text().strip() for j, key in enumerate(keys)}
            current = (original[0] if original else "", name, forms)
            if current != original:
                changed.append(current)
        self.fields["family"].setEnabled(not changed)
        return changed

    def _placement_controls(self):
        if not self.shapes:
            initial = "Choose project part" if self.product else "Size a library part"
            self.field("definition", "", [("", initial), *_templates(self.d)], text="Source")
        if self.product:
            self.form.addRow(button("Browse native project or STEP…", self.browse))
            self.form.addRow(
                label(
                    "The project embeds a copy. A quantity above one shares that product "
                    "and all nested members."
                )
            )
        else:
            self._family_controls()
            for key, title in LABELS.items():
                self.field(key, "", text=title)
            self._sync_family()
        self.field("name", "", text="Occurrence").setPlaceholderText("Use part name")
        self.field("quantity", 1)
        self.field("axis", "X", ["X", "Y", "Z"], text="Row along")
        self.field("pitch", "40 mm")
        self.form.addRow(label("Initial placement", "heading"))
        refs = {}
        for category in ("csys", "point", "plane", "axis"):
            refs.update(self.window.frame_options(category))
        refs.update((p, self.d.model.label(p)) for p in self.d.model.world if p)
        self.field("anchor", "ABS", list(refs.items()), text="At")
        self.form.addRow(
            label(
                "Select a CSYS or point, or pick a flat face, vertex or round rim. "
                "Offsets use its local axes. Add constraints later for live alignment."
            )
        )
        self.field("flip", False, text="Reverse seating direction")
        for k in "xyz":
            self.field(k, 0, text="Offset " + k.upper())
        for k in "xyz":
            self.field("r" + k, 0, text="Rotate " + k.upper())
        self.field("fixed", False, text="Fix at this position")
        uid = self.window.view.selected
        if uid in refs or ":" in uid:
            self.take(uid)

    def browse(self):
        from ui.transfer import show_report

        path, _ = QFileDialog.getOpenFileName(
            self, "Insert Product", "", "Parts and assemblies (*.FCStd *.step *.stp)"
        )
        if not path:
            return
        try:
            source = insert.stage(path)
            if source["report"] and not show_report(self.window, source["report"], accept=True):
                return
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Cannot load product", str(exc))
            return
        self.staged = source
        _set_items(
            self.fields["definition"],
            [("external", "Embed " + source["name"]), *_templates(self.d)],
            "external",
        )
        self.input_changed()

    def _sync_family(self):
        family = self.value("family")
        spec = FAMILIES[family]
        previous = self.building
        self.building = True
        try:
            if self.last_kind != family:
                options = [
                    (i, " × ".join(map(str, values)) + " mm")
                    for i, values in enumerate(spec.presets)
                ]
                _set_items(self.fields["sample"], options, 1)
                self.note.setText(spec.note + " Synthetic sizes use current values in mm.")
                if self.table_mode:
                    self._load_grid(family)
                self.last_kind = family
                self.last_preset = None
            n = self.value("sample")
            if not self.table_mode and n != self.last_preset:
                for k, v in preset(family, n).items():
                    self.set_value(k, v)
                self.last_preset = n
            if not self.table_mode:
                sizing = self.shapes or not self.value("definition")
                for k in ("family", "sample"):
                    self.show_field(k, sizing)
                self.note.setVisible(sizing)
                for k in LABELS:
                    self.show_field(k, sizing and k in spec.fields)
        finally:
            self.building = previous

    def take(self, uid):
        if self.table_mode or self.replacement:
            path = uid.partition("@")[0]
            if path not in self.d.model.owners:
                return
            pid = self.d.model.owners[path]
            info = self.d.design[pid].get("family", {})
            if self.table_mode:
                if info and self.fields["family"].isEnabled():
                    self.set_value("family", info["kind"])
                    self._select_row(pid)
            elif info.get("provisional"):
                self.set_value("placeholder", path.rsplit("/", 1)[-1])
            else:
                self.set_value("definition", pid)
            return
        box = self.fields["anchor"]
        if box.findData(uid) < 0:
            if ":" not in uid and uid not in self.d.model.world:
                return
            box.addItem(self.window.title_for(uid), uid)
        self.set_value("anchor", uid)

    def _edit_table(self):
        self._sync_family()
        rows = self._changed_rows()
        self.uses.clear()
        if not rows:
            raise ValueError("Edit a size or add a preset row")
        paths = [p for pid, _, _ in rows if pid for p in self.d.model.uses(pid)]
        self.uses.setPlainText(
            "\n".join(self.d.model.label(p) for p in paths) or "No placed occurrences"
        )
        change = table(self.d, self.value("family"), rows)
        self.path_colors = {p: (0.15, 0.72, 0.68) for p in paths}
        self.summary = f"{len(rows)} changed rows · {len(paths)} affected occurrences"
        return change

    def prepare(self):
        self.path_colors = {}
        if self.table_mode:
            return self._edit_table()
        if self.replacement:
            self.summary = "The replacement keeps the original pose."
            return substitute(self.d, self.value("placeholder"), self.value("definition"))
        if not self.product:
            self._sync_family()
        v = self.inputs()
        multiple = self.d.result.quantities.read(v["quantity"], None) != 1
        self.show_field("axis", multiple)
        self.show_field("pitch", multiple)
        frame = locate(
            self.d, v["anchor"], [v[k] for k in "xyz"], [v["r" + k] for k in "xyz"], v["flip"]
        )
        pid = v.get("definition", "")
        if pid == "external":
            source = dict(source=self.staged)
        elif pid:
            source = dict(definition=pid)
        elif self.product:
            raise ValueError("Browse a saved project or choose a part from this project")
        else:
            family = v["family"]
            source = dict(kind=family, forms={k: v[k] for k in FAMILIES[family].fields})
        layout = {k: v[k] for k in ("quantity", "pitch", "axis", "name", "fixed")}
        change = place(self.d, frame=frame, **source, **layout)
        graph = json.loads(change.design)
        added = graph[self.d.target]["components"][
            len(self.d.design[self.d.target]["components"]) :
        ]
        pid = added[0]["definition"]
        self.path_colors = {
            "/".join(filter(None, (path, c["id"]))): (0.15, 0.72, 0.68)
            for path in self.d.model.uses(self.d.target)
            for c in added
        }
        action = "Reuse" if pid in self.d.model.parts else "Create"
        self.summary = f"{action} {graph[pid]['name']}\n{len(added)} placements · {len(change.model.uses(pid))} total uses"
        return change

    def status(self, change):
        return self.summary

    def after_commit(self, uid, close):
        self.path_colors = {}
        if not close and not self.replacement:
            self.building = True
            try:
                if self.table_mode:
                    self.last_kind = ""
                    self._sync_family()
                    self._select_row(uid)
                    self.fields["family"].setEnabled(True)
                    self.uses.clear()
                elif not self.shapes:
                    pid = index(self.d.design[self.d.target]["components"])[uid]["definition"]
                    select = pid if self.product else self.value("definition")
                    initial = "Choose project part" if self.product else "Size a library part"
                    _set_items(
                        self.fields["definition"], [("", initial), *_templates(self.d)], select
                    )
                    self.staged = None
            finally:
                self.building = False
        if self.table_mode:
            uid = self.window.view.selected
        super().after_commit(uid, close or self.replacement)
