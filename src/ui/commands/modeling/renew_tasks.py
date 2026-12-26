"""Renew one native feature, verify dependents, optionally place the history cursor."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from core.renew import available, renew
from ui.catalog import NAMES, caption
from ui.editor import label
from ui.task import Task


class RenewTask(Task):
    def __init__(self, window, uid=None):
        super().__init__(window, "renew_feature")
        self.sort = self.field(
            "sort", "History", ("History", "Feature type", "Name"), text="Sort by"
        )
        self.candidates = QListWidget()
        self.candidates.setObjectName("renewableFeatures")
        self.candidates.setMinimumHeight(154)
        self.form.addRow(self.candidates)
        self.message = label("")
        self.form.addRow(self.message)
        self.current = self.field("current", False, text="Make renewed feature current")
        self.form.addRow(
            label(
                "Making a feature current temporarily rolls back later features. Use Roll Forward to resume them. Cancel discards changes since the last Apply."
            )
        )
        self.previous = ""
        self.load(uid)
        self.candidates.currentRowChanged.connect(self.input_changed)

    def selected(self):
        item = self.candidates.currentItem()
        return item.data(Qt.UserRole) if item else None

    def load(self, preferred):
        rows = available(self.d)
        self.previous = self.sort.currentData()
        if self.previous == "Feature type":
            rows.sort(key=lambda r: (NAMES[r["op"]].casefold(), r["order"]))
        elif self.previous == "Name":
            rows.sort(key=lambda r: r["name"].casefold())
        self.items = {r["id"]: r for r in rows}
        with QSignalBlocker(self.candidates):
            self.candidates.clear()
            active = 0
            for i, r in enumerate(rows):
                item = QListWidgetItem(f"{r['order']}    {r['name']}   ·   {NAMES[r['op']]}")
                item.setToolTip(r["description"])
                item.setData(Qt.UserRole, r["id"])
                self.candidates.addItem(item)
                if r["id"] == preferred:
                    active = i
            self.candidates.setCurrentRow(active if rows else -1)

    def take(self, uid):
        key = uid.partition(":")[0]
        for i in range(self.candidates.count()):
            if self.candidates.item(i).data(Qt.UserRole) == key:
                self.candidates.setCurrentRow(i)
                return

    def prepare(self):
        if self.sort.currentData() != self.previous:
            self.load(self.selected())
        uid = self.selected()
        if not uid:
            self.message.setText(
                "Only active native features using earlier input formats are listed."
            )
            raise ValueError("No features need renewal in this work part.")
        entry = self.items[uid]
        self.message.setText(
            entry["description"]
            + "\n\nUpdated fields   "
            + ", ".join(caption(k) for k in entry["fields"])
        )
        change, self.checked = renew(self.d, uid, self.current.isChecked())
        return change

    def status(self, c):
        return f"{self.checked} regenerated results checked. Shape measures, sampled boundaries and placements agree."

    def after_commit(self, uid, close):
        super().after_commit(uid, close)
        if not close:
            self.load(None)
            if self.items:
                self.applied = False
                self.refresh()
            else:
                self.message.setText("")
                self.feedback.setText(
                    "No remaining eligible features. Roll Forward to resume any rolled-back features."
                )
                self.ok.setEnabled(True)
                self.apply.setEnabled(False)
