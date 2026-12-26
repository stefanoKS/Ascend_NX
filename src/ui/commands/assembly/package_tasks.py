"""Export and insert portable, self-contained project packages."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QListWidget, QListWidgetItem, QProgressDialog

from assembly.components import insert, package, parts_placement
from core.design import ROOT
from ui.editor import button, label, row
from ui.task import Task


def package_action(window, kind):
    return window.install(ExportTask(window) if kind == "package_project" else ImportTask(window))


def _progress(task, title, run):
    dialog = QProgressDialog(title, "Cancel", 0, 1000, task)
    dialog.setMinimumDuration(450)
    dialog.setWindowModality(Qt.WindowModal)

    def step(i, n):
        dialog.setValue(i * 1000 // n)
        return not dialog.wasCanceled()

    try:
        return run(step)
    finally:
        dialog.close()
        dialog.deleteLater()


class ExportTask(Task):
    def __init__(self, w):
        super().__init__(w, "package_project", apply=False)
        self.ok.setText("Package")
        graph = self.d.design
        self.target.setText("Complete project · " + graph[ROOT]["name"])
        self.form.addRow(
            label(
                f"{len(graph)} definitions, {len(self.d.model.occurrences)} active occurrences. "
                "Includes hidden parts, parameters, mates and native history."
            )
        )
        self.field("destination", "", text="New folder").setPlaceholderText("Choose a new location")
        self.form.addRow(button("Choose parent folder…", self.browse))
        self.form.addRow(
            label(
                "Move the complete folder. Open Project.FCStd for the original editable project. "
                "Choose manifest.json in Import Package to insert the assembly into another project."
            )
        )

    def browse(self):
        folder = QFileDialog.getExistingDirectory(self, "Select a parent folder")
        if folder:
            path = Path(folder) / "Project package"
            i = 1
            while path.exists():
                i += 1
                path = Path(folder) / f"Project package {i}"
            self.set_value("destination", str(path))

    def refresh(self):
        ready = bool(self.value("destination").strip())
        self.ok.setEnabled(ready)
        self.feedback.setText(
            "Existing folders will be kept unchanged." if ready else "Select a new package folder."
        )

    def apply_now(self, close=True):
        try:
            if self.epoch != (self.d.owner, self.d.revision, self.d.work):
                raise ValueError("Project changed. Reopen Package Project")
            manifest = _progress(
                self,
                "Packaging definitions…",
                lambda step: package.export(self.d, self.value("destination").strip(), step),
            )
        except (OSError, ValueError, RuntimeError) as exc:
            self.feedback.setText(str(exc))
            return
        self.window.cancel()
        self.window.prompt.setText("Package saved in " + str(manifest.parent))


class ImportTask(Task):
    def __init__(self, w):
        super().__init__(w, "import_package", apply=False)
        self.bundle = None
        self.source = None
        self.replacement = None
        self.ok.setText("Insert")
        self.form.addRow(button("Choose manifest.json…", self.browse, True))
        self.location = label("Only selected local package records are read.")
        self.form.addRow(self.location)
        self.list = QListWidget()
        self.list.setMinimumHeight(125)
        self.list.currentRowChanged.connect(self.describe)
        self.form.addRow(self.list)
        self.detail = label("")
        self.form.addRow(self.detail)
        self.locate = button("Locate…", self.browse_record)
        self.confirm = button("Confirm relink", self.relink)
        self.repair = row(self.locate, self.confirm)
        self.form.addRow(self.repair)
        self.confirm.setEnabled(False)
        self.locate.setEnabled(False)
        self.notice = label("")
        self.form.addRow(self.notice)
        self.field("name", "", text="Occurrence")
        refs = {"ABS": "Work Part origin"}
        refs.update(w.frame_options("csys"))
        self.field("frame", "ABS", list(refs.items()), text="Place at")
        for key in "xyz":
            self.field(key, 0, text="Offset " + key.upper())
        self.field("quantity", 1)
        self.field("pitch", "100 mm", text="Local X pitch")
        self.field("fixed", False, text="Fix placements")
        self.form.addRow(
            label(
                "Each placement shares this imported definition. The project remains self-contained. "
                "Relinking verifies the selected revision for this import only."
            )
        )

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a package manifest", "", "Package manifest (*.json)"
        )
        if path:
            self.open_manifest(path)

    def open_manifest(self, path):
        self.bundle = self.source = self.replacement = None
        self.list.clear()
        self.location.setText(str(path))
        self.detail.clear()
        self.notice.clear()
        self.form.setRowVisible(self.repair, False)
        try:
            self.bundle = _progress(
                self, "Checking definitions…", lambda step: package.load(path, step)
            )
            self.rebuild()
        except (OSError, ValueError, RuntimeError) as exc:
            self.invalid(exc)

    def rebuild(self):
        self.source = None
        self.replacement = None
        self.list.clear()
        bundle = self.bundle
        for uid, r in bundle.entries.items():
            status = (
                "Missing or changed"
                if uid in bundle.issues
                else "Relinked"
                if uid in bundle.relocated
                else "Verified"
            )
            item = QListWidgetItem(f"{status} · {r['name']}", self.list)
            item.setData(Qt.UserRole, uid)
            item.setToolTip(r["path"] + "\n" + r["sha256"])
        self.form.setRowVisible(self.repair, bool(bundle.issues))
        if bundle.issues:
            key = next(iter(bundle.issues))
            self.list.setCurrentRow(list(bundle.entries).index(key))
            self.notice.setText(
                "If a record is unavailable, open Project.FCStd separately to recover the saved project."
            )
        else:
            self.list.setCurrentRow(0)
            self.source = bundle.stage()
            self.set_value("name", self.source["name"])
            names = insert.parameter_names(self.source["parameters"], self.d.meta["parameters"])
            notes = [f"{key} → {value}" for key, value in names.items() if key != value]
            notes.extend(insert.insertion_notes(self.source))
            self.notice.setText("\n".join(notes) or "Every dependency is available.")
        self.input_changed()

    def selected(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def describe(self, *_):
        self.replacement = None
        self.confirm.setEnabled(False)
        uid = self.selected()
        self.locate.setEnabled(bool(self.bundle and uid in self.bundle.issues))
        if uid:
            r = self.bundle.entries[uid]
            note = self.bundle.issues.get(uid, "Verified")
            self.detail.setText(f"{note} · {r['name']}\n{uid} · {r['sha256'][:14]}")

    def browse_record(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Locate the original definition", "", "Definition (*.json)"
        )
        if path:
            self.check_replacement(path)

    def check_replacement(self, path):
        self.describe()
        try:
            name = self.bundle.locate(self.selected(), path)
            self.replacement = path
            self.confirm.setEnabled(True)
            self.feedback.setText(
                f"{name} · identity and revision match. Confirm relinking to {path}"
            )
        except (OSError, ValueError, RuntimeError) as exc:
            self.invalid(exc)

    def relink(self):
        if not self.replacement:
            return
        try:
            self.bundle.locate(self.selected(), self.replacement, confirm=True)
            self.rebuild()
        except (OSError, ValueError, RuntimeError) as exc:
            self.describe()
            self.invalid(exc)

    def prepare(self):
        if self.bundle and self.bundle.issues:
            raise ValueError(
                f"{len(self.bundle.issues)} unresolved definitions. Locate the originals to continue."
            )
        if not self.source:
            raise ValueError("Choose a complete package to preview")
        q = self.d.result.quantities
        frame = self.d.active.frames[self.value("frame")]
        frame = frame.offset(tuple(q.read(self.value(k), "length") for k in "xyz"), (0, 0, 0))
        count = q.read(self.value("quantity"), None)
        self.show_field("pitch", count > 1)
        return parts_placement.place(
            self.d,
            source=self.source,
            name=self.value("name"),
            frame=frame,
            quantity=count,
            pitch=self.value("pitch"),
            fixed=self.value("fixed"),
        )

    def status(self, change):
        return f"{len(self.bundle.entries)} embedded definitions · {len(self.source['nodes'])} datums · {len(self.bundle.relocated)} relinked"
