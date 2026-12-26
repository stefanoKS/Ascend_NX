"""Preview multi-object renaming in the displayed work part."""

from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
from PySide6.QtCore import Qt
from core.organize import rename_many
from ui.task import Task
from ui.editor import label


def _positive(raw, title, minimum=1, maximum=999999):
    raw = str(raw).strip()
    if raw.isascii() and raw.isdecimal() and len(raw) <= 8 and minimum <= int(raw) <= maximum:
        return int(raw)
    raise ValueError(f"{title} must be a whole number from {minimum} to {maximum}")


class RenameMany(Task):
    def __init__(self, w, ids):
        super().__init__(w, "rename", apply=False)
        self.heading.setText("Rename selection")
        p = self.d.design[self.d.target]
        all_names = {uid: r["name"] for uid, r in self.d.local_nodes.items()}
        for k in ("features", "groups", "components", "mates", "cuts"):
            all_names.update((r["id"], r["name"]) for r in p.get(k, []))
        self.records = [(uid, name) for uid, name in all_names.items() if uid in ids]
        self.invalid_ids = set(ids) - all_names.keys()
        self.others = {name.casefold() for uid, name in all_names.items() if uid not in ids}
        self.field(
            "method", "Prefix and suffix", ("Prefix and suffix", "Number", "Replace"), text="Method"
        )
        self.first = self.field("prefix", "", text="Prefix")
        self.field("original", False, text="Include current name")
        self.field("start", "1", text="First number")
        self.field("increment", "1", text="Step")
        self.field("digits", "2", text="Minimum digits")
        self.field("find", "", text="Find text")
        self.field("replacement", "", text="Replace with")
        self.field("suffix", "", text="Suffix")
        self.preview_names = QTableWidget(len(self.records), 2)
        self.preview_names.setHorizontalHeaderLabels(["Current name", "New name"])
        self.preview_names.setObjectName("renamePreview")
        self.preview_names.verticalHeader().hide()
        self.preview_names.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.preview_names.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.preview_names.setMinimumHeight(140)
        self.form.addRow(self.preview_names)
        self.form.addRow(
            label(
                "Order follows the work part history and component list. Component names apply to occurrences. The shared definition keeps its name."
            )
        )

    def start(self):
        super().start()
        self.first.setFocus()

    def prepare(self):
        method = self.value("method")
        number = method == "Number"
        replace = method == "Replace"
        for k in ("original", "start", "increment", "digits"):
            self.show_field(k, number)
        for k in ("find", "replacement"):
            self.show_field(k, replace)
        for k in ("prefix", "suffix"):
            self.show_field(k, not replace)
        if self.invalid_ids or len(self.records) < 2:
            raise ValueError("Select two or more named objects from the same work part")
        if number:
            n = _positive(self.value("start"), "First number", 0)
            step = _positive(self.value("increment"), "Step")
            digits = _positive(self.value("digits"), "Minimum digits", 1, 9)
        changes = {}
        self.updated = 0
        invalid = ""
        for i, (uid, old) in enumerate(self.records):
            if replace:
                find = self.fields["find"].text()
                new = old.replace(find, self.fields["replacement"].text()) if find else old
            else:
                middle = old if not number or self.value("original") else ""
                if number:
                    middle += str(n + i * step).zfill(digits)
                new = self.fields["prefix"].text() + middle + self.fields["suffix"].text()
            new = new.strip()
            if new != old:
                self.updated += 1
            for j, text in enumerate((old, new)):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                item.setData(Qt.UserRole, uid)
                self.preview_names.setItem(i, j, item)
            changes[uid] = new
        proposed = [v.casefold() for v in changes.values()]
        if len(set(proposed)) != len(proposed) or any(
            v.casefold() in self.others and old != v
            for (_, old), v in zip(self.records, changes.values())
        ):
            invalid = "A proposed name is already in use. Edit the prefix, suffix or number."
        if not self.updated:
            raise ValueError(
                "Enter text to replace"
                if replace and not self.value("find")
                else "No names would change"
            )
        if invalid:
            raise ValueError(invalid)
        return rename_many(self.d, changes)

    def status(self, c):
        return f"{self.updated} of {len(self.records)} names will change in one undo step"
