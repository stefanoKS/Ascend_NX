"""Define a spring or set a size on one immediate assembly component."""

from PySide6.QtWidgets import QComboBox

from assembly.components import deform_parts as parts
from assembly.components.parts_placement import locate
from ui.editor import label
from ui.task import Task


def _choose(box: QComboBox, options, current):
    old = box.blockSignals(True)
    box.clear()
    for key, text in options:
        box.addItem(text, key)
    box.setCurrentIndex(max(0, box.findData(current)))
    box.blockSignals(old)


class DeformTask(Task):
    def __init__(self, window, kind):
        super().__init__(window, kind, apply=False)
        self.graph = self.d.design
        self.components = {
            c["id"]: c
            for c in self.graph[self.d.target]["components"]
            if c["id"] in self.d.active.poses
        }
        choices = [
            (cid, c["name"])
            for cid, c in self.components.items()
            if list(parts.options(self.graph[c["definition"]]))
        ]
        springs = [(pid, p["name"]) for pid, p in self.graph.items() if p.get("spring")]
        selected = window.selected_id()
        owner = self.components.get(selected, {}).get("definition", "")
        initial = "Set installed size" if selected in dict(choices) else "Create spring"
        self.last = None
        self.path_colors = {}
        self.field(
            "action",
            initial,
            ["Create spring", "Add spring", "Set installed size", "Reset size", "Edit nominal"],
        )
        self.field("component", selected, choices or [("", "No eligible parts")])
        self.field("definition", owner, springs or [("", "Create a spring first")], text="Spring")
        self.field("control", "", [], text="Dimension")
        self.field("installed", "", text="Installed")
        self.field("name", "Spring", text="Name")
        self.note = label("")
        self.form.addRow(self.note)
        for key, title in (
            ("length", "Free length"),
            ("diameter", "Mean diameter"),
            ("wire", "Wire diameter"),
            ("turns", "Turns"),
            ("left", "Left hand"),
        ):
            self.field(key, parts.SPRING[key], text=title)
        self.field("first", "30 mm", text="Installed A").setPlaceholderText("Use free length")
        self.field("pair", True, text="Place a second instance")
        self.field("second", "40 mm", text="Installed B").setPlaceholderText("Use free length")
        self.field("pitch", "32 mm", text="Spacing")
        self.field("axis", "X", ["X", "Y", "Z"], text="Row along")
        self.field(
            "anchor",
            "ABS",
            window.frame_options("csys") + window.frame_options("plane"),
            text="Base",
        )
        for k in "xyz":
            self.field(k, 0, text="Offset " + k.upper())
        self.field("fixed", False, text="Fix in this position")
        self.original = label("")
        self.form.addRow(self.original)

    def _controls(self):
        action = self.value("action")
        pid = self.value("definition")
        cid = self.value("component")
        create = action == "Create spring"
        adding = create or action == "Add spring"
        editing = action == "Edit nominal"
        sizing = action == "Set installed size"
        self.show_field("component", not adding and not editing)
        self.show_field("definition", editing or action == "Add spring")
        self.show_field("name", adding)
        for key in parts.SPRING:
            self.show_field(key, create or editing)
        for key in ("first", "pair", "anchor", "x", "y", "z", "fixed"):
            self.show_field(key, adding)
        for key in ("second", "axis", "pitch"):
            self.show_field(key, adding and self.value("pair"))
        for key in ("control", "installed"):
            self.show_field(key, sizing)
        self.original.clear()
        if adding or editing:
            self.note.setText(
                "Open round-wire helix. Length is the axial extent including both wire ends. "
                "Nominal values are saved in mm. Installed sizes can follow expressions."
            )
            if not create and not pid:
                raise ValueError("Create a nominal spring first")
            if self.last != (action, pid):
                forms = parts.SPRING if create else self.graph[pid]["spring"]["forms"]
                for key, value in forms.items():
                    self.set_value(key, value)
                self.set_value("name", "Spring" if create else self.graph[pid]["name"])
                self.last = (action, pid)
            if not create:
                paths = self.d.model.uses(pid)
                self.original.setText(
                    self.graph[pid]["name"]
                    + " · "
                    + str(len(paths))
                    + " occurrences\n"
                    + "\n".join(self.d.model.label(p) for p in paths[:6])
                )
            return
        self.note.setText(
            "Change one occurrence without changing the nominal part. A repeated parent "
            "shows this installation at every use of that parent."
        )
        if not cid:
            raise ValueError("Choose a spring or a component with an editable length")
        c = self.components[cid]
        p = self.graph[c["definition"]]
        spec = c.get("deformation", {})
        self.controls = {f + "." + k: (f, k, title) for f, k, title in parts.options(p)}
        if not self.last or self.last[:2] != (action, cid):
            current = spec.get("feature", "") + "." + spec.get("field", "")
            _choose(
                self.fields["control"], [(key, r[2]) for key, r in self.controls.items()], current
            )
        key = self.value("control")
        fid, field, _ = self.controls[key]
        if p.get("spring"):
            nominal = p["spring"]["forms"]["length"]
        else:
            nominal = next(r for r in p["features"] if r["id"] == fid)["args"][field]
        self.original.setText(p["name"] + " · nominal " + str(nominal))
        if self.last != (action, cid, key):
            self.last = (action, cid, key)
            matches = spec.get("feature") == fid and spec.get("field") == field
            self.set_value("installed", spec["value"] if matches else nominal)

    def take(self, uid):
        if self.active == "anchor":
            if ":Face" in uid:
                try:
                    uid = self.window.face_support(uid)
                except ValueError as exc:
                    self.invalid(exc)
                    return
            self.set_value("anchor", uid)
            return
        path = uid.partition("@")[0]
        cid = path.rsplit("/", 1)[-1]
        if cid not in self.components:
            return
        if self.value("action") in ("Edit nominal", "Add spring"):
            self.set_value("definition", self.components[cid]["definition"])
        else:
            self.set_value("component", cid)

    def prepare(self):
        self.path_colors = {}
        self.building = True
        try:
            self._controls()
        finally:
            self.building = False
        v = self.inputs()
        action = v["action"]
        forms = {k: v[k] for k in parts.SPRING}
        if action == "Edit nominal":
            change = parts.edit_nominal(self.d, v["definition"], forms)
            paths = change.model.uses(v["definition"])
        elif action in ("Set installed size", "Reset size"):
            fid, key, _ = self.controls[v["control"]]
            value = v["installed"] if action == "Set installed size" else None
            change = parts.install(self.d, v["component"], value, feature=fid, field=key)
            paths = [p for p in change.model.world if p.rsplit("/", 1)[-1] == change.uid]
        else:
            frame = locate(self.d, v["anchor"], [v[k] for k in "xyz"])
            lengths = [v["first"], v["second"]] if v["pair"] else [v["first"]]
            change = parts.spring(
                self.d,
                v["name"],
                forms,
                lengths=lengths,
                frame=frame,
                definition=v["definition"] if action == "Add spring" else "",
                pitch=v["pitch"],
                axis=v["axis"],
                fixed=v["fixed"],
            )
            paths = [p for p in change.model.world if p not in self.d.model.world]
        self.path_colors = {p: (0.15, 0.72, 0.68) for p in paths}
        self.summary = f"{len(paths)} displayed occurrences affected"
        return change

    def status(self, change):
        return self.summary
