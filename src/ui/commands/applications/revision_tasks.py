"""Local project history, exact comparisons and previewed restore or reuse."""

from contextlib import ExitStack, closing
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from revisions import storage
from revisions.compare import compare, export
from ui.editor import button, combo, label, row
from ui.task import Task

ERRORS = (ValueError, OSError, RuntimeError, ArithmeticError)


def revision_action(window):
    return window.install(RevisionTask(window))


class Changes(QDialog):
    def __init__(self, parent, report):
        super().__init__(parent)
        self.report = report
        self.setWindowTitle("Revision comparison")
        self.resize(1000, 555)
        layout = QVBoxLayout(self)
        layout.addWidget(label(report.summary()))
        actions = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Filter part, occurrence, expression or detail")
        groups = sorted({r.kind for r in report.rows})
        self.kind = combo([("", "All changes"), *((key, key) for key in groups)])
        actions.addWidget(self.kind)
        actions.addWidget(self.query, 1)
        actions.addWidget(button("Export all CSV…", self.write))
        layout.addLayout(actions)
        self.table = QTreeWidget()
        self.table.setRootIsDecorated(False)
        self.table.setAlternatingRowColors(True)
        self.table.setUniformRowHeights(True)
        self.table.setHeaderLabels(["Change", "Item", "Before", "After", "Details"])
        for i, width in enumerate((124, 220, 150, 150, 290)):
            self.table.setColumnWidth(i, width)
        layout.addWidget(self.table)
        self.context = label("")
        self.context.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.context)
        layout.addWidget(
            label(
                "Placements are measured in world coordinates. Material differences use local part coordinates. Totals include repeated active occurrences."
            )
        )
        self.status = label("")
        layout.addWidget(row(self.status, button("Close", self.close)))
        self.query.textChanged.connect(self.refresh)
        self.kind.currentIndexChanged.connect(self.refresh)
        self.table.currentItemChanged.connect(self.describe)
        self.refresh()

    def refresh(self, *_):
        query = self.query.text().strip().casefold()
        group = self.kind.currentData()
        self.table.setSortingEnabled(False)
        self.table.clear()
        matches = 0
        for i, r in enumerate(self.report.rows):
            cells = (r.kind, r.name, r.before, r.after, r.detail)
            if (
                group
                and r.kind != group
                or query
                and query not in " ".join((*cells, r.path)).casefold()
            ):
                continue
            matches += 1
            if matches <= 5000:
                item = QTreeWidgetItem(list(cells))
                item.setData(0, Qt.ItemDataRole.UserRole, i)
                self.table.addTopLevelItem(item)
        self.table.setSortingEnabled(True)
        self.table.sortItems(0, Qt.SortOrder.AscendingOrder)
        self.status.setText(
            f"{matches} matching changes" + (" · first 5,000 shown" if matches > 5000 else "")
        )
        if matches:
            self.table.setCurrentItem(self.table.topLevelItem(0))
        else:
            self.context.setText("No matching changes.")

    def describe(self, item, *_):
        if not item:
            return
        r = self.report.rows[item.data(0, Qt.ItemDataRole.UserRole)]
        self.context.setText(
            f"{r.name}  ·  {r.before or '—'} → {r.after or '—'}\n{r.detail}\n{r.path}"
        )

    def write(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export all revision changes", "Revision changes.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            export(self.report, path)
            self.status.setText("Wrote " + Path(path).name)
        except FileExistsError:
            self.status.setText("Choose a new file name. Existing reports are preserved.")
        except ERRORS as exc:
            self.status.setText(str(exc))


class RevisionTask(Task):
    def __init__(self, window):
        super().__init__(window, "project_revisions", apply=False)
        remembered = getattr(window, "revision_folder", None)
        self.folder = (
            remembered[1]
            if remembered and remembered[0] == self.d.owner
            else storage.default_folder(self.d)
        )
        self.entries = {}
        self.report = None
        self.path_label = label("")
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.form.addRow(self.path_label)
        self.form.addRow(row(button("Choose folder…", self.choose), button("Refresh", self.reload)))
        self.list = QListWidget()
        self.list.setObjectName("revision_entries")
        self.list.setMinimumHeight(120)
        self.list.setMaximumHeight(175)
        self.list.currentRowChanged.connect(self.select)
        self.form.addRow(self.list)
        self.details = label("")
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.form.addRow(self.details)
        self.issues = label("")
        self.issues.setStyleSheet("color:#a15a0b")
        self.form.addRow(self.issues)
        self.field(
            "mode",
            "Browse",
            [
                ("Browse", "Browse and compare"),
                ("Restore", "Restore project"),
                ("Reuse", "Insert as subassembly"),
            ],
            text="Action",
        )
        self.other = combo([], "")
        self.check = button("Compare", self.compare)
        self.compare_row = row(self.other, self.check)
        self.form.addRow(self.compare_row)
        self.field("confirm", False, text="Restore from another project location")
        self.field("name", "", text="New use").setPlaceholderText("Use revision title")
        for key in "xyz":
            self.field(key, "0 mm", text=key.upper() + " offset")
        self.title = QLineEdit()
        self.title.setPlaceholderText("New revision title")
        self.title.setMaxLength(80)
        self.notes = QPlainTextEdit()
        self.notes.setMaximumHeight(82)
        self.notes.setPlaceholderText("What changed in this revision?")
        self.branch = QCheckBox("Continue from selected revision")
        self.capture = button("Create snapshot", self.snapshot, True)
        self.instructions = label(
            "Snapshots include unsaved edits to the entire project. The working file stays unchanged."
        )
        self.writing = (self.instructions, self.title, self.notes, self.branch, self.capture)
        for widget in self.writing:
            self.form.addRow(widget)
        self.reload()

    def current(self):
        row = self.list.currentItem()
        return self.entries.get(row.data(Qt.ItemDataRole.UserRole)) if row else None

    def choose(self):
        path = QFileDialog.getExistingDirectory(
            self, "Choose a dedicated local revision folder", str(self.folder or "")
        )
        if path:
            self.use_folder(path)

    def use_folder(self, folder):
        try:
            history = storage.catalog(folder)
        except ERRORS as exc:
            self.invalid(exc)
            return
        self.folder = Path(folder).absolute()
        self.window.revision_folder = (self.d.owner, self.folder)
        self.populate(history)

    def reload(self):
        current = self.current()
        try:
            history = storage.catalog(self.folder) if self.folder else storage.Catalog((), ())
        except ERRORS as exc:
            history = storage.Catalog((), (str(exc),))
        self.populate(history, current.id if current else "")

    def populate(self, history, chosen=""):
        self.entries = {r.id: r for r in history.entries}
        self.path_label.setText(
            str(self.folder) if self.folder else "Choose a folder for this unsaved project."
        )
        self.issues.setText("\n".join(history.issues[:3]))
        self.form.setRowVisible(self.issues, bool(history.issues))
        position = 0
        with QSignalBlocker(self.list):
            self.list.clear()
            for i, r in enumerate(history.entries):
                stamp = datetime.fromisoformat(r.created).astimezone().strftime("%Y-%m-%d %H:%M")
                item = QListWidgetItem(f"{r.title}   ·   {stamp}")
                item.setData(Qt.ItemDataRole.UserRole, r.id)
                self.list.addItem(item)
                if r.id == chosen:
                    position = i
            if self.entries:
                self.list.setCurrentRow(position)
        self.select()

    def select(self, *_):
        r = self.current()
        with QSignalBlocker(self.fields["mode"]), QSignalBlocker(self.fields["confirm"]):
            self.set_value("mode", "Browse")
            self.set_value("confirm", False)
        self.other.clear()
        self.other.addItem("Working project", "")
        if r:
            for entry in self.entries.values():
                if entry != r:
                    self.other.addItem(entry.title, entry.id)
        self.branch.setChecked(bool(r and r.project == storage.project_key(self.d)))
        self.refresh()

    def guard(self):
        if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
            raise ValueError("The project changed. Reopen Project Revisions.")

    def snapshot(self):
        if not self.folder:
            self.choose()
            if not self.folder:
                return
        try:
            self.guard()
            parent = self.current() if self.branch.isChecked() else None
            entry = storage.snapshot(
                self.d, self.folder, self.title.text(), self.notes.toPlainText(), parent=parent
            )
            self.title.clear()
            self.notes.clear()
            self.populate(storage.catalog(self.folder), entry.id)
            self.feedback.setText("Saved " + entry.title + " · working file unchanged")
        except ERRORS as exc:
            self.invalid(exc)

    def compare(self):
        selected = self.current()
        if not selected:
            return
        try:
            self.guard()
            with ExitStack() as stack:
                before = stack.enter_context(closing(storage.document(selected)))
                other = self.entries.get(self.other.currentData())
                current = stack.enter_context(closing(storage.document(other))) if other else self.d
                report = compare(
                    before, current, selected.title, other.title if other else "Working project"
                )
            if self.report:
                self.report.close()
                self.report.deleteLater()
            self.report = Changes(self, report)
            self.report.show()
            self.feedback.setText(report.summary())
            self.feedback.setStyleSheet("")
        except ERRORS as exc:
            self.invalid(exc)

    def refresh(self):
        if self.building:
            return
        r = self.current()
        mode = self.value("mode")
        browse = mode == "Browse"
        self.fields["mode"].setEnabled(bool(r))
        self.form.setRowVisible(self.compare_row, bool(r) and browse)
        for widget in self.writing:
            self.form.setRowVisible(widget, browse and (widget is not self.branch or bool(r)))
        self.show_field(
            "confirm", bool(r and mode == "Restore" and r.project != storage.project_key(self.d))
        )
        for key in ("name", "x", "y", "z"):
            self.show_field(key, mode == "Reuse")
        self.ok.setVisible(not browse)
        self.ok.setText("Restore as edit" if mode == "Restore" else "Insert copy")
        self.cancel.setText("Close" if browse else "Cancel")
        if r:
            previous = self.entries.get(r.parent)
            parent = previous.title if previous else "Unavailable" if r.parent else "New branch"
            self.details.setText(
                f"{r.components} occurrences  ·  {r.definitions} definitions  ·  {r.units}\nParent  ·  {parent}\n{r.notes}"
            )
        else:
            self.details.setText("No snapshots in this location.")
        if not browse and r:
            return super().refresh()
        if self.change:
            self.window.display()
        self.change = None
        self.ok.setEnabled(False)
        self.feedback.setText("Select a revision or capture the working project.")
        self.feedback.setStyleSheet("")

    def prepare(self):
        selected = self.current()
        try:
            if self.value("mode") == "Restore":
                change = storage.restore(self.d, selected, other_project=self.value("confirm"))
                if self.window.display_root not in change.model.owners:
                    raise ValueError("Display the root assembly before restoring this revision")
                return change
            if self.value("mode") == "Reuse":
                return storage.reuse(
                    self.d,
                    selected,
                    name=self.value("name"),
                    offset=tuple(self.value(k) for k in "xyz"),
                )
        except OSError as exc:
            raise ValueError(str(exc)) from exc
        raise ValueError("Choose Restore project or Insert as subassembly")

    def status(self, change):
        if self.value("mode") == "Restore":
            return "Previewing the whole project. Restore replaces current inputs in one undoable edit. Save separately to update the working file."
        return f"Previewing the embedded copy · {len(change.model.occurrences)} total occurrences"

    def apply_now(self, close=False):
        if not self.change:
            return
        try:
            self.guard()
            storage.verify(self.current())
        except ERRORS as exc:
            self.invalid(exc)
            return
        super().apply_now(True)

    def dispose(self):
        if self.report:
            self.report.close()
