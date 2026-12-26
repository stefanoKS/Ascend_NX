"""Create and deliberately detach linked sketch inputs from the current work part."""

from copy import deepcopy

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QFormLayout, QWidget

from sketching.references import reference
from ui.editor import button, combo, label, row


class References(QWidget):
    def __init__(self, t):
        super().__init__()
        self.task = t
        self.toggle = button("Project and intersect", self.show_tools)
        self.toggle.setCheckable(True)
        t.form.addRow(self.toggle)
        t.form.addRow(self)
        layout = QFormLayout(self)
        layout.setContentsMargins(0, 0, 0, 2)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        options = [("", "Choose a work-part feature")]
        for r in t.d.design[t.d.target]["features"]:
            if r["id"] == t.uid:
                break
            if r["id"] in t.d.active.shapes:
                options.append((r["id"], r["name"]))
        self.source = combo(options, t.window.view.selected.partition(":")[0])
        self.source.setMinimumWidth(45)
        self.pick = button("Pick source", lambda: t.arm("source"))
        self.pick.setCheckable(True)
        layout.addRow(row(self.source, self.pick))
        self.linked = QCheckBox("Associative")
        self.linked.setChecked(True)
        self.construction = QCheckBox("Reference only")
        self.construction.setChecked(True)
        self.construction.setToolTip("Exclude this curve from the finished section")
        layout.addRow(row(self.linked, self.construction))
        self.project = button("Project", lambda: self.add("project"))
        self.edge = button("Pick edge", lambda: t.arm("edge"))
        self.edge.setCheckable(True)
        self.intersect = button("Intersect", lambda: self.add("intersect"))
        layout.addRow(row(self.project, self.edge, self.intersect))
        self.replace = QCheckBox("Replace selected reference")
        layout.addRow(self.replace)
        self.info = label("")
        layout.addRow(self.info)
        self.detach = button("Detach from source", self.freeze)
        layout.addRow(self.detach)
        t.form.setRowVisible(self, False)

    def show_tools(self):
        self.task.form.setRowVisible(self, self.toggle.isChecked())
        if self.toggle.isChecked():
            QTimer.singleShot(0, self, lambda: self.task.scroll.ensureWidgetVisible(self))
        elif self.task.pick_role in ("edge", "source"):
            self.task.arm("")

    def sync(self):
        t = self.task
        item = t.elements[t.current] if t.current is not None else {}
        link = item.get("link")
        self.replace.setVisible(bool(link))
        self.replace.setChecked(False)
        self.detach.setVisible(bool(link))
        if link:
            i = self.source.findData(link["source"])
            name = self.source.itemText(i) if i >= 0 else "Missing source"
            self.info.setText(f"{link['mode'].capitalize()}   ·   {name}")
        else:
            self.info.setText(
                "Project a curve or pick an edge. Intersect a solid or sheet. Clear Reference only to add an output curve."
            )

    def add(self, mode, pick=None):
        t = self.task
        try:
            if t.clicks:
                raise ValueError(
                    "Complete the current element or discard its unfinished picks first"
                )
            if pick:
                fid, _, edge = pick.partition(":")
                index = self.source.findData(fid)
                if index < 1 or not edge.startswith("Edge"):
                    raise ValueError("Pick an edge on an earlier feature in the work part")
                self.source.setCurrentIndex(index)
            else:
                fid, edge = self.source.currentData(), ""
            if not fid or fid not in t.d.active.shapes or fid == t.uid:
                raise ValueError("Choose an earlier feature in the work part")
            entry = reference(
                fid,
                mode,
                t.d.active.shapes[fid],
                t.frame(),
                t.preview_q,
                edge=edge,
                linked=self.linked.isChecked(),
                construction=self.construction.isChecked(),
            )
            if self.replace.isChecked():
                prior = t.elements[t.current]
                if prior["type"] != entry["type"]:
                    raise ValueError("Choose a replacement of the same geometry type")
                t.elements[t.current] = entry
                index = t.current
            else:
                index = len(t.elements)
                t.elements.append(entry)
            t.applied = False
            t._load(index)
        except (ValueError, RuntimeError) as exc:
            t.feedback.setText(str(exc))

    def freeze(self):
        t = self.task
        if t.current is None or "link" not in t.elements[t.current]:
            return
        if t.current >= len(t.solved):
            return
        raw = deepcopy(t.solved[t.current])
        raw.pop("link", None)
        t.elements[t.current] = raw
        t.applied = False
        t._load(t.current)
