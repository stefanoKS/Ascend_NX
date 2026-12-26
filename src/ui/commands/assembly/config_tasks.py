"""Assembly pattern, arrangement and suppression previews in the current work part."""

from assembly import configuration as config
from core.design import index
from . import component_array_tasks as arrays
from ui.editor import label
from ui.task import Task


class ConfigTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind)
        self.part = self.d.design[self.d.target]
        self.components = index(self.part["components"])
        current = uid or window.selected_id()
        choices = [("", "Select component")] + [
            (k, c["name"])
            for k, c in self.components.items()
            if kind != "component_pattern" or k in self.d.active.poses
        ]
        self.loaded = None
        if kind == "arrangements":
            names = [r["name"] for r in self.part.get("arrangements", [])]
            self.field(
                "action", "Restore" if names else "Save", ["Save", "Restore", "Update", "Delete"]
            )
            self.field("arrangement", names[0] if names else "", names or [("", "None saved")])
            self.field("name", "").setPlaceholderText("New arrangement name")
            from .arrangement_options import Controls

            self.capture = Controls(self)
        elif kind == "suppression_rule":
            self.field("moving", current, choices, text="Component")
            self.field("expression", "", text="Suppress if").setPlaceholderText("Width > 50 mm")
            self.form.addRow(
                label(
                    "Use comparisons with and, or and not. Clear the expression to restore manual suppression."
                )
            )
        else:
            if kind == "edit_pattern":
                patterns = self.part.get("patterns", [])
                try:
                    chosen = config.find_pattern(self.part, current)["id"]
                except ValueError:
                    chosen = patterns[0]["id"] if len(patterns) == 1 else ""
                opts = [("", "Select pattern")] + [(r["id"], r["name"]) for r in patterns]
                self.field("pattern", chosen, opts)
            self.field("moving", current, choices, text="Seed").setEnabled(
                kind == "component_pattern"
            )
            self.field("name", "").setPlaceholderText("Use seed name")
            arrays.mount(self)

    def set_value(self, k, v):
        if k == "circular" and "layout" in self.fields:
            return super().set_value("layout", "Circular" if v else "Linear")
        return super().set_value(k, v)

    def value(self, k):
        if k == "circular" and "layout" in self.fields:
            return super().value("layout") == "Circular"
        return super().value(k)

    def take(self, uid):
        if "layout" in self.fields and arrays.take(self, uid):
            return
        path = uid.partition("@")[0]
        if self.d.work:
            path = path.removeprefix(self.d.work + "/")
        cid = path.split("/")[0]
        if cid not in self.components:
            return super().take(uid)
        if self.kind == "edit_pattern":
            try:
                r = config.find_pattern(self.part, cid)
                self.set_value("pattern", r["id"])
                if cid in r["members"]:
                    slot = r["members"].index(cid)
                    number = r["order"].index(r["slots"][slot]) + 1 if r.get("layout") else slot + 2
                    self.station.setValue(number)
            except ValueError as exc:
                self.set_value("pattern", "")
                self.invalid(exc)
        elif "moving" in self.fields:
            self.set_value("moving", cid)

    def load(self, key, values):
        if self.loaded == key:
            return
        self.building = True
        try:
            for field, value in values.items():
                self.set_value(field, value)
            self.loaded = key
        finally:
            self.building = False

    def prepare(self):
        if self.kind == "arrangements":
            action = self.value("action")
            self.show_field("name", action == "Save")
            self.show_field("arrangement", action != "Save")
            name = self.value("name" if action == "Save" else "arrangement")
            self.capture.controls(action, name)
            if not name:
                raise ValueError(
                    "Name a new arrangement" if action == "Save" else "Choose an arrangement"
                )
            result = config.arrangement(
                self.d,
                name,
                action,
                policies=self.capture.scope,
                restore_values=self.value("restore_values"),
                strict=self.value("strict"),
            )
            self.capture.review(result)
            return result
        if self.kind == "suppression_rule":
            cid = self.value("moving")
            current = self.components.get(cid, {})
            self.load(cid, dict(expression=current.get("suppression_rule", "")))
            if not current:
                raise ValueError("Select a component")
            if not self.value("expression") and not current.get("suppression_rule"):
                raise ValueError("Enter a suppression comparison")
            return config.suppression_rule(self.d, cid, self.value("expression"))
        if self.kind == "edit_pattern":
            uid = self.value("pattern")
            if not uid:
                raise ValueError("Choose the pattern to edit")
            r = config.find_pattern(self.part, uid)
            arrays.read(self, r)
            return arrays.prepare(self, r)
        return arrays.prepare(self)

    def status(self, change):
        poses = change.model.parts[self.d.target].poses
        if self.kind == "suppression_rule":
            return "Component active" if self.value("moving") in poses else "Component suppressed"
        if self.kind == "arrangements":
            return (
                f"{len(poses)} active components after {self.value('action').lower()}"
                + self.capture.summary()
            )
        return arrays.summary(self, change)

    def after_commit(self, uid, close):
        if not close:
            self.part = self.d.design[self.d.target]
            self.components = index(self.part["components"])
            self.building = True
            try:
                if self.kind == "arrangements":
                    self.capture.loaded = None
                    self.capture.mates = index(self.part["mates"])
                    self.path_colors = {}
                    name = (
                        self.value("name")
                        if self.value("action") == "Save"
                        else self.value("arrangement")
                    )
                    box = self.fields["arrangement"]
                    box.clear()
                    for r in self.part.get("arrangements", []):
                        box.addItem(r["name"], r["name"])
                    if not box.count():
                        box.addItem("None saved", "")
                    self.set_value("arrangement", name)
                    self.set_value("name", "")
            finally:
                self.building = False
        super().after_commit(uid, close)
