"""History tasks run against the work definition and preview complete model changes."""

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from core import history_edits as edits
from core.design import index
from core.library_graph import DependencyGraph
from ui.editor import label
from ui.task import Task


def history_edit_action(w, k, uid=None):
    if k == "update_model":
        count = edits.update_model(w.doc)
        w.sync()
        w.prompt.setText(f"Model up to date · {count} features regenerated")
    elif k in ("first_feature", "previous_feature", "next_feature", "last_feature", "next_boolean"):
        change = edits.timeline(w.doc, k)
        w.commit_change(change)
        records = w.doc.design[w.doc.target]["features"]
        later = [r["name"] for r in records if "before_rollback" in r]
        w.prompt.setText(
            f"Current · {w.title_for(change.uid)}    {len(later)} later features   "
            + ", ".join(later[:4])
        )
    else:
        w.install(HistoryEditTask(w, k, uid))


def _replace(box, choices):
    with QSignalBlocker(box):
        box.clear()
        for key, title in choices:
            box.addItem(title, key)


class HistoryEditTask(Task):
    def __init__(self, w, k, uid=None):
        super().__init__(w, k, apply=False)
        d = self.d
        part = d.design[d.target]
        self.records = index(part["features"])
        self.owner = uid
        self.graph = DependencyGraph(d)
        self.saved = {r["name"]: r for r in part.get("edge_groups", [])}
        self.note = label("")
        self.note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.note_key = None
        self.message = "Ready to apply"
        self.bodies = [key for key, shape in d.active.shapes.items() if shape.Faces]
        options = list(self.records)
        if k == "tolerance_browser":
            self._tolerances()
            return
        if k == "body_group":
            group = index(part["groups"]).get(uid, {})
            self.owner = uid if group.get("body_group") else None
            self.field(
                "name", group["name"] if self.owner else f"Body group {len(part['groups']) + 1}"
            )
            self._members("Choose one or more solid or sheet features.")
            self._populate(self.bodies, group.get("members", w.selected_ids()))
            return
        if k == "edge_group":
            self.field(
                "previous",
                "",
                [("", "Create new"), *((v, v) for v in self.saved)],
                text="Saved rule",
            )
            self.field("name", f"Edge group {len(self.saved) + 1}")
            options = self.bodies
        elif k == "delete_body":
            options = [f for f in self.bodies if f in d.active.outputs]
        elif k == "remove_parameters":
            options = [f for f in self.bodies if self.records[f]["op"] != "imported"]
        elif k == "independent_sketch":
            options = [f for f in d.active.shapes if self.records[f]["op"] == "sketch"]
        elif k == "replace_feature":
            options = list(d.active.shapes)
        elif k == "repair_references":
            options = [f for f in options if edits.references(self.records[f])]
        self.field(
            "target",
            uid if uid in options else "",
            [("", "Select a feature"), *self._titles(options)],
            text="Feature",
        )
        if k == "replace_feature":
            self.field(
                "replacement",
                "",
                [("", "Choose a substitute"), *self._titles(options)],
                text="Use existing",
            )
            self.form.addRow(
                label(
                    "The original feature will be removed. Its supports must also exist on the replacement."
                )
            )
        elif k == "repair_references":
            self.field("slot", "", [], text="Input")
            self.field("replacement", "", [], text="New support")
            self.field("resume", False, text="Resume repaired feature")
            self.field("suppress_parent", False, text="Suppress previous parent")
        elif k == "feature_rule":
            self.field("expression", "", text="Suppress if")
            self.form.addRow(
                label(
                    "Use a comparison such as Width > 30 mm. Clear the expression to restore manual control."
                )
            )
        elif k == "independent_sketch":
            self.field("name", "Independent sketch")
            self._members(
                "Choose the features to use this copy. Other consumers keep the original sketch. Support geometry stays linked."
            )
        elif k == "delete_body":
            self.field(
                "name",
                f"Delete Body {1 + sum(r['op'] == 'delete_body' for r in self.records.values())}",
            )
            self.form.addRow(
                label(
                    "Remove this body from the output. Suppress or delete the new history entry to restore it."
                )
            )
        elif k == "remove_parameters":
            self.form.addRow(
                label(
                    "Convert this result to exact, explicit geometry. The feature keeps its identity and stops following its inputs."
                )
            )
        elif k == "edge_group":
            self.field("rule", "All", edits.EDGE_RULES)
            self.field("remove", False, text="Delete saved group")
        self.form.addRow(self.note)

    def _titles(self, keys):
        return [(k, self.window.title_for(k)) for k in keys]

    def _members(self, guide):
        self.form.addRow(label(guide))
        self.members = QListWidget()
        self.members.setMinimumHeight(145)
        self.members.itemChanged.connect(self.input_changed)
        self.form.addRow(self.members)

    def _populate(self, keys, chosen):
        with QSignalBlocker(self.members):
            self.members.clear()
            for uid, name in self._titles(keys):
                item = QListWidgetItem(name, self.members)
                item.setData(Qt.UserRole, uid)
                item.setCheckState(Qt.Checked if uid in chosen else Qt.Unchecked)

    def _checked(self):
        return [
            self.members.item(i).data(Qt.UserRole)
            for i in range(self.members.count())
            if self.members.item(i).checkState() == Qt.Checked
        ]

    def _tolerances(self):
        self.ok.hide()
        self.cancel.setText("Close")
        self.form.addRow(label("Input tolerances and maximum OCCT shape tolerances in millimetres"))
        self.results = QListWidget()
        self.results.setMinimumHeight(240)
        for uid, r in self.records.items():
            shape = self.d.active.shapes.get(uid)
            lines = [f"{key}   {value}" for key, value in r["args"].items() if "tolerance" in key]
            if shape is not None:
                lines.append(f"BRep   {shape.getTolerance(1):.6g} mm")
            if lines:
                item = QListWidgetItem(r["name"] + "\n" + "\n".join(lines), self.results)
                item.setData(Qt.UserRole, uid)
        self.results.itemClicked.connect(lambda item: self.window.select(item.data(Qt.UserRole)))
        self.form.addRow(self.results)
        self.feedback.setText(f"{self.results.count()} records · Read only")

    def refresh(self):
        if self.kind == "tolerance_browser":
            return
        super().refresh()

    def _update(self):
        k = self.kind
        if k == "edge_group" and self.note_key != self.value("previous"):
            self.note_key = self.value("previous")
            for key, val in self.saved.get(self.note_key, {}).items():
                with QSignalBlocker(self.fields[key]):
                    self.set_value(key, val)
            with QSignalBlocker(self.fields["remove"]):
                self.set_value("remove", False)
            self.show_field("remove", bool(self.note_key))
        uid = self.value("target")
        if k != "edge_group" and self.note_key != uid:
            self.note_key = uid
            self.note.clear()
            rec = self.records.get(uid, {})
            if k in ("replace_feature", "repair_references"):
                self.active = "replacement" if uid else "target"
                with QSignalBlocker(self.fields["replacement"]):
                    self.set_value("replacement", "")
            if k == "feature_rule":
                with QSignalBlocker(self.fields["expression"]):
                    self.set_value("expression", rec.get("suppression_rule", ""))
            if k == "independent_sketch":
                self._populate(
                    [fid for fid, refs in self.d.active.parents.items() if uid in refs], []
                )
                with QSignalBlocker(self.fields["name"]):
                    self.set_value("name", rec.get("name", "Sketch") + " copy")
            if k == "repair_references":
                self.slot = None
                choices = edits.references(rec) if uid else {}
                _replace(
                    self.fields["slot"],
                    [
                        (key, key + " · " + self.window.title_for(val))
                        for key, val in choices.items()
                    ],
                )
            if uid:
                lines = []
                if k in ("remove_parameters", "repair_references"):
                    parents = [v["name"] for v in self.graph.trace(uid, recursive=False)]
                    lines.append(
                        ("Detached inputs" if k == "remove_parameters" else "Current inputs")
                        + "\n"
                        + ("\n".join(parents) or "None")
                    )
                children = [
                    v["name"]
                    for v in self.graph.trace(uid, "Downstream")
                    if v["role"] != "Local feature"
                ]
                lines.append("Used by\n" + ("\n".join(children[:15]) or "No dependent features"))
                self.note.setText("\n\n".join(lines))
        if k == "repair_references" and uid and self.slot != self.value("slot"):
            self.slot = self.value("slot")
            options = edits.alternatives(self.d, self.records[uid], self.slot)
            _replace(
                self.fields["replacement"], [("", "Choose a reference"), *self._titles(options)]
            )
        return uid

    def prepare(self):
        k = self.kind
        d = self.d
        if k == "body_group":
            return edits.body_group(d, self.value("name"), self._checked(), self.owner)
        uid = self._update()
        if k == "edge_group":
            rule = self.value("rule")
            remove = self.value("remove")
            c = edits.edge_group(
                d, self.value("name"), uid, rule, previous=self.value("previous"), remove=remove
            )
            self.message = (
                "Remove this group"
                if remove
                else f"{len(edits.edges_for(d.active, uid, rule))} matching edges"
            )
            return c
        if not uid:
            raise ValueError("Select a feature in the work part")
        if k == "feature_rule":
            import json

            c = edits.feature_rule(d, uid, self.value("expression"))
            feature = index(json.loads(c.design)[d.target]["features"])[uid]
            self.message = "Suppressed" if feature.get("suppressed") else "Active"
            return c
        if k == "remove_parameters":
            return edits.remove_parameters(d, uid)
        if k == "delete_body":
            return edits.delete_body(d, uid, self.value("name"))
        if k == "independent_sketch":
            return edits.independent_sketch(d, uid, self.value("name"), self._checked())
        if k == "repair_references":
            return edits.repair_references(
                d,
                uid,
                self.value("slot"),
                self.value("replacement"),
                resume=self.value("resume"),
                suppress_parent=self.value("suppress_parent"),
            )
        if k == "replace_feature":
            return edits.replace_feature(d, uid, self.value("replacement"))
        raise ValueError("Choose a supported history edit")

    def status(self, c):
        return self.message

    def preview(self, c):
        super().preview(c)
        if self.kind != "edge_group" or self.value("remove"):
            return
        import Part

        w = self.window
        uid = self.value("target")
        edges = edits.edges_for(self.d.active, uid, self.value("rule"))
        outline = Part.makeCompound(edges)
        entries = list(w.scene_ids.values())
        for item in w.scene_ids.values():
            if item["feature"] == uid and item.get("pickable", True):
                entries.append(
                    dict(
                        id=item["id"] + ":EdgeRule",
                        shape=outline,
                        frame=item["frame"],
                        pickable=False,
                        color=(1.0, 0.36, 0.02),
                    )
                )
        w.view.scene.set_items(entries)
        w.view.update()

    def take(self, uid):
        feature = uid.partition(":")[0]
        if "@" in feature or self.kind == "tolerance_browser":
            return
        if hasattr(self, "members"):
            for i in range(self.members.count()):
                item = self.members.item(i)
                if item.data(Qt.UserRole) == feature:
                    item.setCheckState(
                        Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
                    )
                    return
        if "target" not in self.fields:
            return
        if "replacement" in self.fields and self.value("target") and self.active != "target":
            if self.kind == "repair_references" and ":Face" in uid:
                try:
                    if self.set_value("replacement", self.window.face_support(uid)):
                        return
                except ValueError as exc:
                    self.invalid(exc)
                    return
            if not self.set_value("replacement", feature):
                self.invalid("Choose a compatible earlier reference")
            return
        self.set_value("target", feature)
