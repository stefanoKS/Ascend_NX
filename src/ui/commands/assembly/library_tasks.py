"""Named metadata, selection and dependency tools in the shared work-part panel."""

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from core import library
from core.design import index
from core.library_graph import DependencyGraph, model_check
from ui.editor import label
from ui.task import Task


class LibraryTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, apply=False)
        self.part = self.d.design[self.d.target]
        self.components = index(self.part["components"])
        self.choices = library.selectable(self.d)
        self.loaded = None
        selected = uid or window.selected_id()
        self.results = QListWidget()
        self.results.setMinimumHeight(145)
        self.results.setWordWrap(True)
        self.results.itemClicked.connect(self.follow)
        if kind == "attributes":
            self.objects = library.objects(self.part, self.d.target)
            opts = [(self.d.target, "Part · " + self.part["name"])]
            for key, r in self.objects.items():
                if key != self.d.target:
                    opts.append(
                        (
                            key,
                            ("Occurrence" if key in self.components else "Feature")
                            + " · "
                            + r["name"],
                        )
                    )
            self.field("target", selected, opts)
            self.field("action", "Set", ["Set", "Delete"])
            self.field("title", "", text="Attribute")
            self.field("type", "Text", library.ATTRIBUTE_TYPES)
            self.field("value", "")
            self.field("query", "", text="Find").setPlaceholderText("Name, key or value")
            self.form.addRow(
                label("Search all parts. Select an entry in the work part to edit it.")
            )
            self.form.addRow(self.results)
        elif kind == "materials":
            self.catalog = library.catalog(self.part)
            solids = [
                (f["id"], f["name"])
                for f in self.part["features"]
                if f["id"] in self.d.active.shapes and self.d.active.shapes[f["id"]].Solids
            ]
            self.field("action", "Assign", ["Assign", "Clear", "Save", "Delete"])
            self.field("target", selected, solids or [("", "Select a solid")])
            assigned = index(self.part["features"]).get(self.value("target"), {}).get("material")
            self.field("material", assigned, list(self.catalog))
            self.field("name", "", text="Grade")
            self.field("density", "")
            self.field("unit", "g/cm³", list(library.DENSITY_UNITS))
            self.form.addRow(
                label(
                    "Example densities are starting values. Save a local grade with a measured density. Clear restores the default density."
                )
            )
        elif kind == "selection_sets":
            names = [g["name"] for g in self.part.get("selection_sets", [])]
            self.field(
                "action", "Recall" if names else "Save", ["Save", "Recall", "Update", "Delete"]
            )
            self.field("selection", names[0] if names else "", names or [("", "None saved")])
            self.field("name", "")
            self.members = {}
            self.initial_ids = set(window.selected_ids())
            if selected in self.choices:
                self.initial_ids.add(selected)
            for key, item in self.choices.items():
                row = QListWidgetItem(
                    ("Occurrence · " if key in self.components else "") + item["name"], self.results
                )
                row.setData(Qt.UserRole, key)
                self.members[key] = row
            self.results.itemChanged.connect(self.input_changed)
            self.form.addRow(
                label("Pick members in the navigator or view. Uncheck items here to remove them.")
            )
            self.form.addRow(self.results)
        else:
            self.cancel.setText("Close")
            self.ok.hide()
            if kind == "dependencies":
                self.graph = DependencyGraph(self.d)
                self.field("target", selected or self.d.target, list(self.graph.labels.items()))
                self.field("direction", "Upstream", ["Upstream", "Downstream"])
                self.field("recursive", True, text="Include indirect references")
                self.form.addRow(label("Pick an item below to trace from it."))
            elif kind == "model_check":
                self.field("geometry", True, text="Check geometry and solid closure")
                self.field("names", True, text="Check names within each part")
                self.field("references", True, text="Check references and metadata")
            self.form.addRow(self.results)

    def take(self, uid):
        path = uid.partition("@")[0].partition(":")[0]
        if self.d.work and path.startswith(self.d.work + "/"):
            path = path[len(self.d.work) + 1 :]
        key = path.split("/")[0]
        if self.kind == "selection_sets":
            if key in self.members and self.value("action") in ("Save", "Update"):
                self.members[key].setCheckState(Qt.Checked)
        elif "target" in self.fields:
            self.set_value("target", key)

    def follow(self, row):
        key = row.data(Qt.UserRole)
        if self.kind == "attributes":
            hit = key
            if hit["owner"] != self.d.target:
                self.feedback.setText("Make " + hit["part"] + " the work part to edit this entry.")
                return
            self.building = True
            try:
                self.set_value("target", hit["id"])
                for k in ("title", "type", "value"):
                    self.set_value(k, hit[k])
            finally:
                self.building = False
            self.refresh()
        elif self.kind == "dependencies":
            self.set_value("target", key)
        elif self.kind == "model_check":
            self.window.select(self._path(key))

    def _path(self, key):
        if key in self.components:
            return "/".join(filter(None, (self.d.work, key)))
        return key if key != self.d.target else self.d.work

    def _row(self, title, value):
        item = QListWidgetItem(title, self.results)
        item.setData(Qt.UserRole, value)
        item.setToolTip(title)

    def _members(self, action):
        name = self.value("selection")
        self.show_field("selection", action != "Save")
        self.show_field("name", action == "Save")
        self.results.setEnabled(action in ("Save", "Update"))
        key = (action, name)
        if self.loaded != key:
            selection = (
                self.initial_ids if action == "Save" else set(library.recall(self.d, name)[0])
            )
            with QSignalBlocker(self.results):
                for uid, row in self.members.items():
                    row.setCheckState(Qt.Checked if uid in selection else Qt.Unchecked)
            self.loaded = key
        return [uid for uid, row in self.members.items() if row.checkState() == Qt.Checked]

    def _material(self, action):
        target = self.value("target")
        self.show_field("target", action in ("Assign", "Clear"))
        self.show_field("material", action != "Clear")
        for k in ("name", "unit", "density"):
            self.show_field(k, action == "Save")
        if action == "Clear":
            return library.assign_material(self.d, target, "")
        name = self.value("material")
        if action == "Assign":
            return library.assign_material(self.d, target, name)
        if action == "Delete":
            return library.material(self.d, name, remove=True)
        if self.loaded != name:
            self.building = True
            try:
                self.set_value("name", "" if name in library.EXAMPLES else name)
                self.set_value("unit", "g/cm³")
                self.set_value("density", self.catalog[name])
                self.loaded = name
            finally:
                self.building = False
        return library.material(
            self.d, self.value("name"), self.value("density"), self.value("unit")
        )

    def prepare(self):
        action = self.value("action")
        if self.kind == "attributes":
            self.results.clear()
            for hit in library.search_attributes(self.d, self.value("query")):
                self._row(
                    f"{hit['part']} / {hit['name']}\n{hit['title']} ({hit['type']}) = {hit['value']}",
                    hit,
                )
            for key in ("type", "value"):
                self.show_field(key, action != "Delete")
            if not self.value("title"):
                raise ValueError("Select a search result or enter an attribute title")
            return library.attribute(
                self.d,
                self.value("target"),
                self.value("title"),
                self.value("type"),
                self.value("value"),
                remove=action == "Delete",
            )
        if self.kind == "materials":
            return self._material(action)
        members = self._members(action)
        name = self.value("name" if action == "Save" else "selection")
        return library.selection_set(self.d, name, members, action=action)

    def status(self, change):
        if self.kind == "materials" and self.value("action") in ("Assign", "Clear"):
            density = (
                self.catalog[self.value("material")] if self.value("action") == "Assign" else 7.85
            )
            shape = self.d.active.shapes[change.uid]
            mass = sum(s.Volume for s in shape.Solids) * density / 1000
            return f"{density:g} g/cm³ · {mass:.6g} g per body occurrence"
        return super().status(change)

    def _read_only(self):
        if self.kind == "selection_sets":
            self._members("Recall")
            active, stale = library.recall(self.d, self.value("selection"))
            self.ok.setEnabled(bool(active))
            text = f"{len(active)} available"
            if stale:
                text += f" · {len(stale)} stale references. Use Update to repair."
            return text
        self.results.clear()
        if self.kind == "dependencies":
            records = self.graph.trace(
                self.value("target"), self.value("direction"), self.value("recursive")
            )
            for r in records:
                self._row(f"{r['depth']} · {r['role']}\n{r['name']}", r["id"])
            return f"{len(records)} related objects"
        issues = model_check(self.d, **self.inputs())
        for issue in issues:
            self._row(f"{issue['category']} · {issue['name']}\n{issue['message']}", issue["id"])
        return f"{len(issues)} findings" if issues else "No issues found in the selected checks"

    def refresh(self):
        if self.building:
            return
        if (
            self.kind in ("dependencies", "model_check")
            or self.kind == "selection_sets"
            and self.value("action") == "Recall"
        ):
            self.change = None
            try:
                text = self._read_only()
                self.feedback.setStyleSheet("")
                self.feedback.setText(text)
            except ValueError as exc:
                self.invalid(exc)
        else:
            super().refresh()

    def apply_now(self, close=False):
        if self.kind != "selection_sets" or self.value("action") != "Recall":
            return super().apply_now(close)
        w = self.window
        ids, stale = library.recall(self.d, self.value("selection"))
        w.cancel()
        with QSignalBlocker(w.tree), QSignalBlocker(w.assembly):
            w.tree.clearSelection()
            w.assembly.clearSelection()
            for uid in ids:
                item = (
                    w.occ_items.get(self._path(uid)) if uid in self.components else w.items.get(uid)
                )
                if item is not None:
                    item.setSelected(True)
        w.view.selected = self._path(ids[0]) if ids else ""
        w.refresh_scene()
        w.inspect()
        w.prompt.setText(f"Recalled {len(ids)} objects · {len(stale)} stale references")

    def after_commit(self, uid, close):
        super().after_commit(self._path(uid), close)
