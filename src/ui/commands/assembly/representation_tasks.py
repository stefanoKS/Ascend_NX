"""Occurrence-scoped detail levels and saved inspection contexts."""

from dataclasses import replace

from PySide6.QtCore import QSignalBlocker, QTimer, Qt
from PySide6.QtWidgets import QDialog, QListWidget, QListWidgetItem, QVBoxLayout

from assembly.components import representation as rep
from ui.commands.review.display_tasks import snapshot, restore
from ui.editor import label, button, row
from ui.task import Task
from ui.view import View


MODES = {
    "simplify_assembly": "Omit",
    "wrapped_envelope": "Envelope",
    "exterior_representation": "Exterior",
    "component_outline": "Outline",
}
GUIDES = {
    "Omit": "Hide the selected occurrences or output bodies. All source geometry remains editable.",
    "Before detail": "Show each body as it was before its final hole, pocket, fillet, slot, chamfer, groove or thread.",
    "Envelope": "Approximate convex wrap around each selected solid body. Support planes enclose the source with the requested clearance.",
    "Exterior": "Show only the exact outside skin of the selected solids. Internal components, closed cavities and contact faces are removed.",
    "Outline": "Show each convex envelope as a three-dimensional wire outline. This approximation does not represent individual edges.",
}


class InspectionView(QDialog):
    """A second camera on the same document. Keep verified edits visible without a model copy."""

    def __init__(self, w, members):
        super().__init__(w)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Inspect components")
        self.resize(720, 540)
        self.host = w
        self.doc = w.doc
        self.paths = {k: w.doc.model.owners[k] for k in members}
        self.model = None
        layout = QVBoxLayout(self)
        self.info = label("")
        self.view = View()
        self.view.flags.update({k: False for k in self.view.flags})
        layout.addWidget(self.info)
        layout.addWidget(self.view, 1)
        layout.addWidget(row(button("Fit", self.view.fit), button("Close", self.close)))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.refresh()
        self.timer.start(250)

    def refresh(self):
        if self.host.doc is not self.doc or self.doc.host is None:
            self.close()
            return
        if self.model is self.doc.model:
            return
        first = self.model is None
        self.model = self.doc.model
        valid = {p for p, owner in self.paths.items() if self.model.owners.get(p) == owner}
        missing = set(self.paths) - valid
        entries = [
            entry
            for entry in self.model.scene(include_hidden=True)
            if rep._selected(entry["path"], valid)
        ]
        self.info.setText(
            f"Exact geometry · Solved positions · {len(entries)} items"
            + (f" · {len(missing)} missing occurrences" if missing else "")
        )
        self.view.result = replace(self.doc.result, frames={})
        self.view.scene.set_items(entries)
        if first:
            self.view.fit()
        self.view.update()

    def closeEvent(self, event):
        self.timer.stop()
        self.view.scene.close()
        super().closeEvent(event)


class RepresentationTask(Task):
    def __init__(self, w, k, uid=None):
        super().__init__(w, k, apply=False)
        model = self.d.model
        self.rules = {v["name"]: v for v in model.representations.values()}
        self.contexts = {v["name"]: v for v in model.contexts.values()}
        self.original = snapshot(w)
        self.isolation = w.view.isolation
        self.transient = False
        self.key = None
        self.message = ""
        self.note = label("")
        self.paths = {path: model.label(path) for path in model.occurrences}
        self.outputs = {}
        for path, owner in model.owners.items():
            for fid, rec in model.parts[owner].outputs.items():
                self.outputs[path + "@" + fid] = model.label(path) + " · " + rec["name"]
        self.chosen = {i.data(0, Qt.UserRole) for i in w.assembly.selectedItems()}
        key = w.view.selected.partition(":")[0]
        if key.startswith("F") and "@" not in key:
            key = self.d.work + "@" + key
        path = key.partition("@")[0]
        if path in self.paths:
            self.chosen.add(path)
        if key in self.outputs:
            self.chosen.add(key)
        if k == "manage_representations":
            current = model.display.get("active_representation", "")
            self.field("action", "Show", ["Show", "Refresh", "Full", "Delete"])
            self.field(
                "name",
                current or next(iter(self.rules), ""),
                list(self.rules) or [("", "No representations")],
                text="Saved",
            )
            self.form.addRow(self.note)
            self.form.addRow(
                label(
                    "Full returns to the source geometry. Refresh rebuilds a changed selection against its current geometry."
                )
            )
            return
        if k in MODES:
            kind = MODES[k]
            self.field("name", f"{kind} {len(self.rules) + 1}")
            if k == "simplify_assembly":
                self.field("method", "Omit", ["Omit", "Before detail"])
            self.field(
                "scope", "Bodies" if key in self.outputs else "Components", ["Components", "Bodies"]
            )
            if k == "wrapped_envelope":
                self.field("clearance", 0, text="Clearance")
            self.field("replace", False, text="Replace saved representation")
            self.form.addRow(self.note)
        elif k == "work_context":
            default = model.display.get("active_context", "")
            self.field(
                "action",
                "Restore" if self.contexts else "Save",
                ["Save", "Add", "Update", "Restore", "All", "Delete"],
            )
            self.field(
                "saved",
                default or next(iter(self.contexts), ""),
                list(self.contexts) or [("", "No contexts")],
                text="Saved context",
            )
            self.field("name", f"Context {len(self.contexts) + 1}")
            self.form.addRow(
                label(
                    "Save a camera, visibility settings and selected components. Add keeps the saved camera. All shows every available occurrence."
                )
            )
        else:
            self.ok.setText("Open view")
            self.form.addRow(
                label(
                    "Inspect the selected components in another window. The view follows committed edits at solved positions."
                )
            )
        self.members = QListWidget()
        self.members.setMinimumHeight(150)
        self.members.itemChanged.connect(self.input_changed)
        self.form.addRow(self.members)
        self.selection = row(
            button("Select all", lambda: self._check(True)),
            button("Clear", lambda: self._check(False)),
        )
        self.form.addRow(self.selection)
        if k in ("work_context", "inspect_context"):
            self.field("distance", 0, text="Within")
            self.add_nearby = button("Add nearby components", self.neighbors)
            self.form.addRow(self.add_nearby)
        if k == "inspect_context":
            self._populate(self.paths, self.chosen)

    def _populate(self, options, checked):
        self.options = options
        checked = set(checked)
        with QSignalBlocker(self.members):
            self.members.clear()
            for key, title in options.items():
                item = QListWidgetItem(title, self.members)
                item.setData(Qt.UserRole, key)
                item.setToolTip(key)
                item.setCheckState(Qt.Checked if key in checked else Qt.Unchecked)

    def _check(self, checked):
        self._populate(self.options, self.options if checked else [])
        self.input_changed()

    def selected(self):
        return [
            self.members.item(i).data(Qt.UserRole)
            for i in range(self.members.count())
            if self.members.item(i).checkState() == Qt.Checked
        ]

    def take(self, uid):
        if not hasattr(self, "members"):
            return
        key = uid.partition(":")[0]
        if key.startswith("F") and "@" not in key:
            key = self.d.work + "@" + key
        if "@" in key and self.options is self.paths:
            key = key.partition("@")[0]
        for i in range(self.members.count()):
            if self.members.item(i).data(Qt.UserRole) == key:
                self.members.item(i).setCheckState(Qt.Checked)
                break

    def neighbors(self):
        try:
            chosen = self.selected()
            found = rep.neighbors(self.d, chosen, self.value("distance"))
            self._populate(self.paths, chosen + found)
            self.input_changed()
        except (ValueError, RuntimeError) as exc:
            self.invalid(exc)

    def _context(self):
        action = self.value("action")
        name = self.value("name" if action == "Save" else "saved")
        current = self.contexts.get(name, {})
        self.show_field("name", action == "Save")
        self.show_field("saved", action not in ("Save", "All"))
        selecting = action in ("Save", "Update", "Add")
        for widget in (self.members, self.add_nearby, self.selection):
            self.form.setRowVisible(widget, selecting)
        self.show_field("distance", selecting)
        key = action, self.value("saved")
        if key != self.key:
            self.key = key
            checked = self.chosen if action == "Save" else current.get("members", [])
            self._populate(self.paths, checked)
        change = rep.work_context(self.d, name, self.selected(), self.original, action=action)
        if action == "Restore":
            restore(self.window, current["state"])
            self.transient = True
        self.message = (
            f"{len(change.model.context_paths)} selected paths"
            if change.model.context_paths
            else "All available paths"
        )
        return change

    def _manage(self):
        action = self.value("action")
        name = self.value("name")
        self.show_field("name", action != "Full")
        entry = self.rules.get(name)
        self.note.clear()
        if entry and action != "Full":
            self.note.setText(
                f"{entry['kind']} · Source revision {entry['revision']} · {len(entry['members'])} selections\n"
                + GUIDES[entry["kind"]]
            )
        change = rep.manage(self.d, name, action)
        self.message = rep.display_note(change.model) or "Full source geometry"
        return change

    def prepare(self):
        if self.kind == "manage_representations":
            return self._manage()
        if self.kind == "work_context":
            return self._context()
        if self.kind == "inspect_context":
            count = len(self.selected())
            if not count:
                raise ValueError("Select at least one occurrence")
            self.message = f"{count} occurrences · Independent camera"
            return self.selected()
        mode = self.value("method") if self.kind == "simplify_assembly" else MODES[self.kind]
        scope = self.value("scope")
        if self.key != scope:
            self.key = scope
            self._populate(self.paths if scope == "Components" else self.outputs, self.chosen)
        self.note.setText(GUIDES[mode])
        gap = self.value("clearance") if "clearance" in self.fields else 0
        change = rep.save_representation(
            self.d, self.value("name"), mode, self.selected(), gap, replace=self.value("replace")
        )
        self.message = f"Display only · {len(change.model.proxy)} affected bodies\nMeasurement and default STEP use full exact geometry."
        return change

    def status(self, c):
        return self.message

    def preview(self, c):
        if self.kind != "inspect_context":
            super().preview(c)

    def _reset(self):
        if self.transient:
            self.transient = False
            restore(self.window, self.original)
            self.window.view.isolation = self.isolation
            self.window.refresh_scene()

    def refresh(self):
        self._reset()
        super().refresh()

    def apply_now(self, close=False):
        if self.kind == "inspect_context":
            if self.change:
                view = InspectionView(self.window, self.change)
                self.window.cancel()
                view.show()
                view.view.fit()
            return
        super().apply_now(close)

    def after_commit(self, uid, close):
        self.transient = False
        super().after_commit(uid, close)

    def dispose(self):
        self._reset()
