"""Show the dependent features before suppressing or resuming their parent."""

from PySide6.QtWidgets import QListWidget, QListWidgetItem
from core.suppression import plan
from core.design import index
from ui.editor import label
from ui.task import Task


class SuppressionTask(Task):
    def __init__(self, w, record, children):
        self.turn_off = not record.get("suppressed")
        title = "Suppress features" if self.turn_off else "Resume features"
        super().__init__(w, "suppress", record["id"], title, apply=False)
        self.children = children
        self.form.addRow(
            label(("Suppress    " if self.turn_off else "Resume    ") + record["name"], "heading")
        )
        if self.turn_off:
            self.field("include", True, text="Include dependent features")
        self.form.addRow(label("Downstream features in this part"))
        self.list_view = QListWidget()
        self.list_view.setMinimumHeight(148)
        self.list_view.setAlternatingRowColors(True)
        self.form.addRow(self.list_view)
        self.form.addRow(
            label(
                "Existing suppression, expression and group settings are retained. External links and assembly constraints must still resolve."
            )
        )
        self._rows()

    def _rows(self, changed=None):
        self.list_view.clear()
        for r in self.children:
            off = bool(r.get("suppressed"))
            after = changed is not None and bool(changed[r["id"]].get("suppressed"))
            action = (
                ("Off" if off else "On")
                if changed is None
                else (
                    "Will suppress"
                    if after and not off
                    else "Will resume"
                    if off and not after
                    else "Stays off"
                    if off
                    else "Stays on"
                )
            )
            item = QListWidgetItem(action + "    ·    " + r["name"])
            item.setToolTip(item.text())
            self.list_view.addItem(item)

    def prepare(self):
        self._rows()
        return plan(
            self.d,
            self.uid,
            self.turn_off,
            include=self.value("include") if self.turn_off else True,
        )

    def status(self, c):
        import json

        records = index(json.loads(c.design)[self.d.target]["features"])
        self._rows(records)
        count = sum(
            bool(records[r["id"]].get("suppressed")) != bool(r.get("suppressed"))
            for r in self.children
        )
        return f"{count} of {len(self.children)} dependent features change"
