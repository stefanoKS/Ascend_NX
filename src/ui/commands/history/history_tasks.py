"""Feature grouping, naming and appearance in the same Part Navigator."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QColorDialog, QMessageBox
from PySide6.QtGui import QColor

from core import organize
from core.design import DEFAULT_COLOR, index
from ui.editor import label, button
from ui.task import Task


class HistoryTask(Task):
    def __init__(self, w, k, uid=None, record=None):
        super().__init__(w, k, uid, apply=False)
        p = self.d.design[self.d.target]
        self.entries = index(p["features"])
        self.record = record or {}
        if k == "group":
            self.name = self.field(
                "name", self.record.get("name", "Feature Group " + str(len(p["groups"]) + 1))
            )
            self.field(
                "organization",
                "Timestamped" if self.record.get("timestamped") else "Floating",
                ("Floating", "Timestamped"),
                text="Type",
            )
            self.filter = self.field("filter", "", text="Search members")
            self.filter.setPlaceholderText("Name or type")
            self.members = QListWidget()
            self.members.setMinimumHeight(190)
            self.form.addRow(
                label(
                    "Floating keeps the calculation order. Timestamped brings members together when their inputs allow it. Select in the list or navigator."
                )
            )
            self.form.addRow(self.members)
            grouped = {uid for g in p["groups"] if g["id"] != self.uid for uid in g["members"]}
            checked = self.record.get("members", w.selected_ids())
            lookup = index(p["groups"])
            blocked = {self.uid}
            for g in p["groups"]:
                if self.uid in g["members"]:
                    blocked.add(g["id"])
            for key in [*self.d.local_nodes, *self.entries, *lookup]:
                collection = key in lookup
                role = (
                    "Group"
                    if collection
                    else self.entries[key]["op"].replace("_", " ")
                    if key in self.entries
                    else "Datum"
                )
                item = QListWidgetItem(w.names[key] + "   ·   " + role, self.members)
                item.setData(Qt.UserRole, key)
                item.setCheckState(
                    Qt.Checked if key in checked and key not in grouped else Qt.Unchecked
                )
                if key in grouped or key in blocked:
                    item.setFlags(Qt.NoItemFlags)
                    item.setToolTip("Already grouped, or the current group")
            self.members.itemChanged.connect(self.input_changed)
        elif k == "rename":
            if uid in self.d.local_nodes:
                name = self.d.local_nodes[uid]["name"]
            elif uid in ("", self.d.target):
                name = p["name"]
            else:
                name = organize.find(p, uid)[1]["name"]
            self.name = self.field("name", name)
            self.name.selectAll()
        elif k == "properties":
            self.record = organize.find(p, uid)[1]
            self.name = self.field("name", self.record["name"])
            if uid in self.entries:
                self.field("construction", bool(self.record.get("construction", False)))
                self.field("hidden", bool(self.record.get("hidden", False)))
                self.field("density", self.record.get("density", "7.85"), text="Density g/cm³")
                self.color = QColor.fromRgbF(*self.record.get("color", DEFAULT_COLOR))
                self.swatch = button("Body color…", self.choose_color)
                self.form.addRow(self.swatch)
                self.show_color()
                self.form.addRow(
                    label(
                        "Parents    "
                        + ", ".join(w.title_for(key) for key in self.d.active.parents[uid])
                    )
                )
                children = [
                    w.title_for(fid) for fid, keys in self.d.active.parents.items() if uid in keys
                ]
                if children:
                    self.form.addRow(label("Used by    " + ", ".join(children)))
            if "members" in self.record and uid in index(p["groups"]):
                self.field(
                    "hidden",
                    bool(self.record.get("hidden", False)),
                    text="Hide all feature outputs",
                )
                self.field("paint", False, text="Apply a color to all feature outputs")
                self.color = QColor.fromRgbF(*self.record.get("color", DEFAULT_COLOR))
                self.swatch = button("Group color…", self.choose_color)
                self.form.addRow(self.swatch)
                self.show_color()
            self.form.addRow(label("Persistent ID\n" + uid))
        self.name.setPlaceholderText("Name")

    def show_color(self):
        self.swatch.setStyleSheet("border-left:32px solid " + self.color.name() + ";")

    def choose_color(self):
        c = QColorDialog.getColor(self.color, self, "Body color")
        if c.isValid():
            self.color = c
            if "paint" in self.fields:
                self.set_value("paint", True)
            self.show_color()
            self.input_changed()

    def start(self):
        super().start()
        self.name.setFocus()
        self.name.selectAll()

    def take(self, uid):
        if self.kind == "group":
            for i in range(self.members.count()):
                item = self.members.item(i)
                if item.data(Qt.UserRole) == uid and item.flags() & Qt.ItemIsEnabled:
                    item.setCheckState(
                        Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
                    )
                    return

    def prepare(self):
        if self.kind == "group":
            selected = [
                self.members.item(i).data(Qt.UserRole)
                for i in range(self.members.count())
                if self.members.item(i).checkState() == Qt.Checked
            ]
            term = self.value("filter").strip().casefold()
            for i in range(self.members.count()):
                self.members.item(i).setHidden(term not in self.members.item(i).text().casefold())
            self.selection = selected
            change = organize.group(
                self.d,
                self.value("name"),
                selected,
                self.uid,
                timestamped=self.value("organization") == "Timestamped",
            )
            from json import loads

            old = list(self.entries)
            new = [r["id"] for r in loads(change.design)[self.d.target]["features"]]
            self.relocated = [self.entries[k]["name"] for a, k in zip(old, new) if a != k]
            return change
        if self.kind == "rename":
            return organize.rename(self.d, self.uid, self.value("name"))
        attrs = self.inputs()
        if attrs.pop("paint", False):
            attrs["color"] = list(self.color.getRgbF()[:3])
        if "density" in attrs:
            den = self.d.result.quantities.read(attrs["density"], None)
            if den <= 0:
                raise ValueError("Density must be positive")
            if self.record.get("material") and den != self.d.result.quantities.read(
                self.record.get("density", 7.85), None
            ):
                attrs["material"] = ""
            attrs["color"] = list(self.color.getRgbF()[:3])
        return organize.modify(self.d, self.uid, **attrs)

    def status(self, c):
        if self.kind == "group":
            notice = f"{len(self.selection)} direct members"
            if self.relocated:
                notice += f" · {len(self.relocated)} timeline positions change\n" + ", ".join(
                    self.relocated[:8]
                )
            else:
                notice += " · Timeline unchanged"
            return notice
        return super().status(c)

    def preview(self, c):
        self.window.display(c)
        if self.kind == "properties" and self.uid in self.entries:
            self.window.refresh_scene(c, highlight=False)


def history_action(w, k, uid, rec):
    d = w.doc
    if not uid and k not in ("rename", "group", "rollforward"):
        raise ValueError("Select a feature or component")
    if k == "dimension":
        if uid in d.local_nodes:
            w.command("edit")
            return
        raise ValueError("Select a sketch, datum or feature with dimensions")
    if k in ("rename", "properties", "group"):
        ids = w.selected_ids()
        if k == "rename" and len(ids) > 1 and uid in ids:
            from .rename_tasks import RenameMany

            return w.install(RenameMany(w, ids))
        if k == "group":
            if not rec and len(ids) <= 1 and uid in w.records and "members" in w.records[uid]:
                rec = w.records[uid]
            if rec.get("body_group"):
                return w.command("body_group")
            uid = rec.get("id") if rec else None
        if k == "properties" and uid in d.local_nodes:
            return w.command("edit")
        return w.install(HistoryTask(w, k, uid, rec))
    if k == "ungroup":
        change = organize.ungroup(d, uid)
    elif k == "remove":
        path = w.view.selected.partition("@")[0].partition(":")[0]
        if path in d.model.occurrences or any(
            c["id"] == uid for c in d.design[d.target]["components"]
        ):
            from ui.commands.applications.structure_tasks import RemoveTask

            return w.install(RemoveTask(w, uid))
        change = organize.remove(d, uid)
        if (
            QMessageBox.question(w, "Delete", "Delete " + w.title_for(w.view.selected) + "?")
            != QMessageBox.Yes
        ):
            return
    elif k in ("earlier", "later"):
        change = organize.reorder(d, uid, 1 if k == "later" else -1)
    elif k in ("rollback", "rollforward"):
        change = organize.rollback(d, uid if k == "rollback" else None)
    elif k in ("suppress", "construction", "show_body"):
        name = {"suppress": "suppressed", "construction": "construction", "show_body": "hidden"}[k]
        kind, target = organize.find(d.design[d.target], uid)
        if k == "suppress" and kind in ("features","groups"):
            from core.suppression import affected
            from .suppress_tasks import SuppressionTask
            children=affected(d.design[d.target],uid)
            if children and (not target.get("suppressed") or target.get("include_dependents")):
                return w.install(SuppressionTask(w,target,children))
        if k == "construction" and kind != "features":
            raise ValueError("Select a construction body or sheet")
        change = organize.modify(d, uid, **{name: not target.get(name, False)})
    else:
        raise ValueError("Choose a history operation")
    w.commit_change(change)
