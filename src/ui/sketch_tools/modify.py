"""Independent edits, associative corners and patterns in the open sketch task."""

from PySide6.QtCore import QTimer, QSignalBlocker
from PySide6.QtWidgets import QCheckBox, QFormLayout, QLineEdit, QWidget

from sketching.modify import modify
from sketching.declarations import dimension
from ui.parameters.dimension_inputs import attach
from ui.editor import button, combo, label

COMMANDS = {
    "move": ("Move", ("dx", "dy")),
    "copy": ("Copy", ("dx", "dy")),
    "rotate": ("Rotate about origin", ("angle",)),
    "mirror": ("Mirror copy", ("mirror",)),
    "linear": ("Linear copies", ("dx", "dy", "count")),
    "circular": ("Circular copies", ("angle", "count")),
    "offset": ("Offset copy", ("offset",)),
    "fillet": ("Fillet corner", ("boundary", "size")),
    "chamfer": ("Chamfer corner", ("boundary", "size")),
    "trim": ("Trim line", ("boundary", "start")),
    "extend": ("Extend line", ("boundary", "start")),
    "split": ("Split line", ("fraction",)),
}
REPLACE = {"move", "rotate", "trim", "extend", "split"}


class Modify(QWidget):
    def __init__(self, t):
        super().__init__()
        self.task = t
        self.show_tools = button("Modify geometry", self.toggle)
        self.show_tools.setCheckable(True)
        t.form.addRow(self.show_tools)
        t.form.addRow(self)
        self.form = f = QFormLayout(self)
        f.setContentsMargins(0, 0, 0, 4)
        f.setHorizontalSpacing(5)
        f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.command = combo([(k, n) for k, (n, _) in COMMANDS.items()])
        f.addRow(self.command)
        self.associative = QCheckBox("Link copies to the seed")
        self.associative.setChecked(True)
        self.associative.toggled.connect(self.sync)
        f.addRow(self.associative)
        self.loaded = None
        self.fields = {}
        for key, title, default in (
            ("dx", "Step X", "10"),
            ("dy", "Step Y", "0"),
            ("count", "Copies", "2"),
            ("angle", "Angle °", "45"),
            ("offset", "Offset", "2"),
            ("fraction", "Fraction", "0.5"),
            ("size", "Radius", "2"),
        ):
            self.fields[key] = QLineEdit(default)
            if key in ("dx", "dy", "angle", "count", "size"):
                attach(self.fields[key], dimension(key), t.quantities)
            f.addRow(title, self.fields[key])
        self.fields["mirror"] = combo([("Y", "Sketch Y"), ("X", "Sketch X")])
        f.addRow("Axis", self.fields["mirror"])
        self.fields["boundary"] = combo([])
        f.addRow("Boundary", self.fields["boundary"])
        self.fields["start"] = combo([(False, "End"), (True, "Start")])
        f.addRow("Change", self.fields["start"])
        self.hint = label("")
        f.addRow(self.hint)
        self.apply = button("Edit selected element", self.edit)
        f.addRow(self.apply)
        self.command.currentIndexChanged.connect(self.sync)
        self.toggle()

    def toggle(self):
        self.task.form.setRowVisible(self, self.show_tools.isChecked())
        self.sync()
        if self.show_tools.isChecked():
            QTimer.singleShot(0, self, lambda: self.task.scroll.ensureWidgetVisible(self))

    def sync(self, *_):
        t = self.task
        seed = t.elements[t.current] if t.current is not None else {}
        editing = seed.get("type") in ("pattern", "corner")
        if editing and self.loaded is not seed:
            with QSignalBlocker(self.command):
                self.command.setCurrentIndex(self.command.findData(seed["mode"]))
            for key, value in seed["options"].items():
                field = self.fields[key]
                if isinstance(field, QLineEdit):
                    field.setText(str(value))
                elif key != "boundary":
                    field.setCurrentIndex(field.findData(value))
        self.loaded = seed if editing else None
        self.command.setEnabled(not editing)
        op = self.command.currentData()
        can_link = op in ("linear", "circular", "mirror")
        self.form.setRowVisible(self.associative, can_link and not editing)
        for key, field in self.fields.items():
            self.form.setRowVisible(field, key in COMMANDS[op][1])
        self.form.labelForField(self.fields["size"]).setText(
            "Radius" if op == "fillet" else "Distance"
        )
        box = self.fields["boundary"]
        old = box.currentData()
        if seed.get("type") == "corner":
            old = seed["options"]["boundary"] - 1
        box.clear()
        for i, e in enumerate(self.task.elements):
            if (
                i != self.task.current
                and e["type"] == "line"
                and (not editing or i + 1 != seed["seed"])
            ):
                box.addItem(f"Line {i + 1}", i)
        if old is not None and box.findData(old) >= 0:
            box.setCurrentIndex(box.findData(old))
        self.apply.setEnabled(t.current is not None and seed.get("type") != "trace")
        self.apply.setText("Update pattern" if editing else "Edit selected element")
        text = (
            "Changes the selected element."
            if op in REPLACE
            else "Creates independent geometry from the current shape."
        )
        if op == "offset":
            text += " Positive offset moves a profile outward or a line to its left."
        if op == "split":
            text += " Enter the fraction from its start."
        if op in ("fillet", "chamfer"):
            self.apply.setText("Update corner" if editing else "Create corner")
            text = "Choose a second line sharing an endpoint. Dimensions remain attached to the virtual corner."
        elif editing:
            text = (
                f"Copies follow element {seed['seed']}. Change the settings to update all of them."
            )
        elif can_link and self.associative.isChecked():
            text = "Copies follow edits to this element. Select the pattern to edit its settings."
        self.hint.setText(text)

    def edit(self):
        t = self.task
        i = t.current
        if i is None:
            return
        op = self.command.currentData()
        options = {}
        element = t.elements[i]
        editing = element["type"] in ("pattern", "corner")
        try:
            if op in REPLACE:
                if "link" in element:
                    raise ValueError("Detach the linked geometry or edit the source feature.")

                def affected(record):
                    if record.get("reference"):
                        return False
                    refs = [k for k in record["refs"] if k.partition(".")[0] == str(i + 1)]
                    if op in ("trim", "extend", "split"):
                        retained = (
                            "end"
                            if op != "split" and self.fields["start"].currentData()
                            else "start"
                        )
                        refs = [k for k in refs if k.partition(".")[2] != retained]
                        if record["type"] in (
                            "horizontal",
                            "vertical",
                            "parallel",
                            "perpendicular",
                            "collinear",
                            "angle",
                        ):
                            return False
                    return bool(refs)

                if any(affected(r) for r in t.relations + t.dimensions):
                    raise ValueError(
                        "Release the selected element’s relations and dimensions or use a copy."
                    )

                def named(v):
                    if isinstance(v, list):
                        return any(named(x) for x in v)
                    if isinstance(v, str):
                        return any(k in v for k in t.preview_q.values)
                    return False

                if any(named(v) for k, v in t.elements[i].items() if k != "type"):
                    raise ValueError("Use a copy to preserve the selected element’s expressions.")
            for key in COMMANDS[op][1]:
                field = self.fields[key]
                value = field.text() if isinstance(field, QLineEdit) else field.currentData()
                if key == "boundary":
                    if value is None:
                        raise ValueError("Add a second line to use as the boundary")
                    value = value + 1 if op in ("fillet", "chamfer") else t.solved[value]
                options[key] = value
            candidate = t.inputs()
            if editing:
                candidate["elements"][i]["options"] = options
            elif op in ("fillet", "chamfer"):
                candidate["elements"].append(
                    dict(type="corner", seed=i + 1, mode=op, options=options)
                )
            elif op in ("mirror", "linear", "circular") and self.associative.isChecked():
                candidate["elements"].append(
                    dict(
                        type="pattern",
                        seed=i + 1,
                        mode=op,
                        options=options,
                        construction=element.get("construction", False),
                    )
                )
            else:
                if any(
                    isinstance(v, str) and "=" in v and v.partition("=")[0].strip()
                    for v in options.values()
                ):
                    raise ValueError(
                        "Use a linked pattern or corner for a new driving name. Independent edits accept existing expressions."
                    )
                from core.dimension_inputs import reference

                options = {k: reference(v) for k, v in options.items()}
                result = modify(t.solved[i], t.preview_q, op, **options)
                if op in REPLACE:
                    candidate["elements"][i] = result.pop(0)
                candidate["elements"].extend(result)
            t.assign_anchors(candidate["elements"])
            if t.next_anchor > 1:
                candidate["next_anchor"] = t.next_anchor
            # Preflight the same history regeneration as Finish Sketch. A failed
            # trim, collapsed offset or broken downstream feature keeps the draft.
            t.plan_sketch(candidate)
            t.elements = candidate["elements"]
            t.applied = False
            t._load(i if op in REPLACE or editing else len(t.elements) - 1)
        except (ValueError, RuntimeError) as exc:
            t.feedback.setText(str(exc))
