"""Inspect and edit persistent relations and dimensions in the active task."""

from PySide6.QtCore import QSignalBlocker, QTimer
from PySide6.QtWidgets import QCheckBox, QFormLayout, QLineEdit, QWidget

from core.units import UNITS
from sketching.constraints import DIMENSIONS, RELATIONS, accepts, fixed
from sketching.geometry import anchors, measure, refs, resolved
from sketching.inference import infer as infer
from ui.editor import button, combo, label, row
from .live import bind_edit, set_kind

TITLES = {
    "distance_x": "Signed X distance",
    "distance_y": "Signed Y distance",
    "normal_distance": "Signed normal distance",
    "angle": "Angle from X or line",
    "sweep": "Sweep angle",
    "point_on_curve": "Point on curve",
    "equal": "Equal length or radius",
    "fix": "Fix position",
    "coincident": "Coincident · G0",
    "smooth": "Smooth join · G1",
    "curvature": "Match curvature · G2",
    "curvature_rate": "Match curvature rate · G3",
    "pole_spline": "Spline by poles",
    "trace": "Section trace",
}


def automatic(record):
    """Legacy and manually kept suggestions have inferred provenance only."""
    return record.get("automatic") is True and record.get("inferred") is True


def title(kind):
    return TITLES.get(kind, kind.replace("sketch_", "").replace("_", " ").capitalize())


def describe(k):
    if k == "origin":
        return "Origin"
    part, name = k.partition(".")[::2]
    if name.startswith("p"):
        name = "Point " + name[1:]
    if name.startswith("s") and name[1:].isdigit():
        name = "Side " + name[1:]
    return (part + "  " + name.capitalize()).strip()


class Rules(QWidget):
    def __init__(self, t):
        super().__init__()
        self.task = t
        self.target = None
        self.collecting = False
        self.show_rules = button("Relations and dimensions", self.toggle)
        self.show_rules.setCheckable(True)
        t.form.addRow(self.show_rules)
        t.form.addRow(self)
        self.layout_form = f = QFormLayout(self)
        f.setContentsMargins(0, 0, 0, 4)
        f.setHorizontalSpacing(5)
        f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.rows = combo([])
        self.rows.currentIndexChanged.connect(self.load)
        self.new = button("New", lambda: self.rows.setCurrentIndex(0))
        f.addRow(row(self.rows, self.new))
        self.kind = combo(
            [(k, title(k)) for k in RELATIONS]
            + [(k, "Dimension · " + title(k)) for k in DIMENSIONS]
        )
        from .menus import MethodPalette, method_icon

        for i in range(self.kind.count()):
            self.kind.setItemIcon(i, method_icon(self.kind.itemData(i)))
        self.icon_palette = MethodPalette(t.window, self.kind)
        self.kind.currentIndexChanged.connect(self.fill)
        f.addRow(self.kind)
        self.automatic = QCheckBox("Automatic selection progression")
        self.automatic.setChecked(True)
        self.automatic.setToolTip(
            "Select the next input and create the constraint after the last pick. "
            "Clear to choose Pick for each input, then Add."
        )
        f.addRow(self.automatic)
        self.inputs = []
        self.picks = []
        self.lines = []
        for i in range(3):
            field = combo([])
            pick = button("Pick", lambda j=i: self.arm(j))
            pick.setCheckable(True)
            self.inputs.append(field)
            self.picks.append(pick)
            field.currentIndexChanged.connect(self.suggest)
            field.activated.connect(self.collect_next)
            self.lines.append(row(field, pick))
            f.addRow(chr(ord("A") + i), self.lines[-1])
        self.value = QLineEdit()
        bind_edit(self.value, t.quantities)
        self.value.returnPressed.connect(self.accept)
        self.value.setMinimumWidth(48)
        self.value.setPlaceholderText("Value or expression")
        self.reference = QCheckBox("Reference")
        self.reference.setToolTip("Measure without driving the geometry")
        self.reference.toggled.connect(self.value.setDisabled)
        self.dimension = row(self.value, self.reference)
        f.addRow(self.dimension)
        self.internal = QCheckBox("Internal tangency")
        f.addRow(self.internal)
        self.add = button("Add", self.accept)
        self.suppress = button("Suppress", self.toggle_suppressed)
        self.remove = button("Delete", self.delete)
        f.addRow(row(self.add, self.suppress, self.remove))
        self.details = label("")
        f.addRow(self.details)
        self.toggle()
        self.sync()

    def toggle(self):
        self.collecting = False
        self.task.form.setRowVisible(self, self.show_rules.isChecked())
        self.arm(None)
        if self.show_rules.isChecked():
            QTimer.singleShot(0, self, lambda: self.task.scroll.ensureWidgetVisible(self))

    def arm(self, i):
        self.target = i if i != self.target else None
        for j, b in enumerate(self.picks):
            b.setChecked(j == self.target)
        if self.task.live:
            self.task.live.visible_stage()
            self.task.overlay.clear_hover()
        self.task.window.view.update()

    def begin(self, kind):
        """Start an explicit, ordered selection from the Constraints menu."""
        if not self.show_rules.isChecked():
            self.show_rules.click()
        self.collecting = False
        self.arm(None)
        if not kind:
            self.task.window.prompt.setText("Choose a constraint or dimension to inspect or edit.")
            return
        self.rows.setCurrentIndex(0)
        self.kind.setCurrentIndex(self.kind.findData(kind))
        self.fill()
        self.collecting = True
        self.layout_form.setRowVisible(self.automatic, kind in RELATIONS)
        spec = (RELATIONS | DIMENSIONS)[kind]
        for i, role in enumerate(spec):
            if not role.endswith("?"):
                self.inputs[i].setCurrentIndex(-1)
        self.value.clear()
        self.collect_next()

    def collect_next(self, *_):
        if not self.collecting:
            return
        kind = self.kind.currentData()
        spec = (RELATIONS | DIMENSIONS)[kind]
        self.arm(None)
        automatic = kind in DIMENSIONS or self.automatic.isChecked()
        for i, role in enumerate(spec):
            if self.inputs[i].currentIndex() < 0 and not role.endswith("?"):
                msg = f"{title(kind)} · Pick {chr(65 + i)} ({role.replace('|', ' or ')})."
                if self.inputs[i].count() and (automatic or not self.keys()):
                    self.arm(i)
                elif self.inputs[i].count():
                    msg = f"{title(kind)} · Choose Pick for {chr(65 + i)} or select from its list."
                else:
                    self.collecting = False
                    msg = f"{title(kind)} needs a {role.replace('|', ' or ')}. Draw one first."
                self.task.window.prompt.setText(msg)
                self.task.feedback.setText(msg)
                return
        self.collecting = False
        if automatic and kind in RELATIONS:
            self.accept(check=True)
            return
        msg = f"{title(kind)} · Choose Add to create the constraint."
        if kind in DIMENSIONS:
            msg = "Type a dimension and press Enter, or choose Reference and Add."
            self.value.setFocus()
            self.value.selectAll()
        self.task.window.prompt.setText(msg)
        self.task.feedback.setText(msg)

    def choose(self, ref):
        field = self.inputs[self.target]
        index = field.findData(ref)
        if index < 0:
            raise ValueError("Pick a compatible reference")
        if self.collecting and ref in self.keys() and field.currentData() != ref:
            raise ValueError("Pick a different reference for the next constraint input.")
        field.setCurrentIndex(index)
        self.arm(None)
        self.collect_next()

    def local(self):
        return [dict(type=e["type"], **resolved(e, self.task.preview_q)) for e in self.task.solved]

    def records(self):
        return [("R", self.task.relations), ("D", self.task.dimensions)]

    def sync(self, selected=None):
        old = selected if selected is not None else self.rows.currentData()
        text = []
        with QSignalBlocker(self.rows):
            self.rows.clear()
            self.rows.addItem("New relation or dimension", "")
            for prefix, records in self.records():
                for i, r in enumerate(records, 1):
                    key = f"{prefix}{i}"
                    mark = "Off · " if r.get("suppressed") else ""
                    name = key + "  " + mark + title(r["type"]) + "  " + ", ".join(r["refs"])
                    self.rows.addItem(name, key)
                    text.append(name)
            self.rows.setCurrentIndex(max(0, self.rows.findData(old)))
        self.rows.setToolTip("\n".join(text))
        self.show_rules.setText(f"Relations and dimensions   ·   {len(text)}")
        self.load()

    def record(self):
        key = self.rows.currentData()
        if key:
            return dict(self.records())[key[0]][int(key[1:]) - 1]

    def load(self, *_):
        r = self.record()
        if r:
            with QSignalBlocker(self.kind):
                self.kind.setCurrentIndex(self.kind.findData(r["type"]))
        self.fill(record=r)
        self.add.setText("Update" if r else "Add")
        self.remove.setEnabled(bool(r))
        self.suppress.setEnabled(bool(r))
        self.suppress.setText("Resume" if r and r.get("suppressed") else "Suppress")

    def fill(self, *_, record=None):
        self.collecting = False
        self.arm(None)
        t = self.task
        kind = self.kind.currentData()
        spec = (RELATIONS | DIMENSIONS)[kind]
        dimension = kind in DIMENSIONS
        if dimension:
            set_kind(self.value, kind)
        self.layout_form.setRowVisible(self.dimension, dimension)
        self.layout_form.setRowVisible(self.automatic, False)
        self.layout_form.setRowVisible(self.internal, kind == "tangent")
        available = refs(t.elements)
        previous = []
        for i, field in enumerate(self.inputs):
            self.layout_form.setRowVisible(self.lines[i], i < len(spec))
            with QSignalBlocker(field):
                field.clear()
                if i >= len(spec):
                    continue
                if spec[i].endswith("?"):
                    field.addItem("From sketch X", "")
                for k, roles in available.items():
                    if accepts(roles, spec[i]) and not (kind == "fix" and k == "origin"):
                        suffix = (
                            ""
                            if k == "origin"
                            else " · " + title(t.elements[int(k.split(".")[0]) - 1]["type"])
                        )
                        field.addItem(describe(k) + suffix, k)
                if record:
                    key = record["refs"][i] if i < len(record["refs"]) else ""
                    field.setCurrentIndex(field.findData(key))
                elif not spec[i].endswith("?"):
                    opts = [j for j in range(field.count()) if field.itemData(j) not in previous]
                    if i == 0 and t.current is not None:
                        opts.sort(
                            key=lambda j: field.itemData(j).partition(".")[0] != str(t.current + 1)
                        )
                    field.setCurrentIndex(opts[0] if opts else -1)
                previous.append(field.currentData())
        self.reference.setChecked(bool(record and record.get("reference")))
        self.internal.setChecked(bool(record and record.get("internal")))
        self.suggest()
        if record and "value" in record:
            self.value.setText(str(record["value"]))

    def keys(self):
        return [f.currentData() for f in self.inputs if f.currentData()]

    def suggest(self, *_):
        kind = self.kind.currentData()
        keys = self.keys()
        if kind in DIMENSIONS and len(keys) >= len(DIMENSIONS[kind]) - int(kind == "angle"):
            try:
                m = measure(self.local(), kind, keys)
                scale = UNITS["deg" if kind in ("angle", "sweep") else self.task.d.units][0]
                self.value.setText(f"{m / scale:.12g}")
            except (ValueError, IndexError, KeyError):
                self.value.clear()

    def accept(self, *, check=False):
        t = self.task
        kind = self.kind.currentData()
        keys = self.keys()
        dim = kind in DIMENSIONS
        r = dict(type=kind, refs=keys)
        if dim:
            if self.reference.isChecked():
                r["reference"] = True
            else:
                r["value"] = self.value.text().strip()
        if kind == "tangent" and self.internal.isChecked():
            r["internal"] = True
        try:
            from sketching.constraints import validate

            validate(r, refs(t.elements), DIMENSIONS if dim else RELATIONS)
            if kind == "fix":
                r["target"] = fixed(self.local(), keys[0])
            if check or kind in ("curvature", "curvature_rate"):
                raw = t.inputs()
                selected = self.rows.currentData()
                if selected:
                    rows = raw["relations" if selected.startswith("R") else "dimensions"]
                    rows.pop(int(selected[1:]) - 1)
                raw["relations"].append(r)
                t.plan_sketch(raw)
        except (ValueError, RuntimeError, ArithmeticError, IndexError, KeyError) as exc:
            t.feedback.setText(str(exc))
            return
        selected = self.rows.currentData()
        prefix = "D" if dim else "R"
        records = dict(self.records())[prefix]
        if not selected and not dim:
            # Making an implicit snap explicit should not duplicate its equation.
            for i, old in enumerate(records, 1):
                if automatic(old) and old["type"] == kind and set(old["refs"]) == set(keys):
                    selected = f"R{i}"
                    break
        if selected and selected.startswith(prefix):
            previous = records[int(selected[1:]) - 1]
            if "label_offset" in previous:
                r["label_offset"] = previous["label_offset"]
            records[int(selected[1:]) - 1] = r
        else:
            if selected:
                self.pop()
            records.append(r)
            selected = prefix + str(len(records))
        self.changed(selected)

    def pop(self):
        key = self.rows.currentData()
        dict(self.records())[key[0]].pop(int(key[1:]) - 1)

    def delete(self):
        self.pop()
        self.changed("")

    def toggle_suppressed(self):
        record = self.record()
        record["suppressed"] = not record.get("suppressed", False)
        self.changed(self.rows.currentData())

    def changed(self, key):
        self.task.applied = False
        self.sync(key)
        self.task.prompt()
        self.task.attach_dimensions()
        self.task.refresh()

    def callouts(self, values, frame):
        local = self.local()
        for i, r in enumerate(self.task.dimensions, 1):
            if r.get("suppressed"):
                continue
            a, b = anchors(local, r["type"], r["refs"])
            dx, dy = (-76, 0) if abs(b[1] - a[1]) > abs(b[0] - a[0]) else (0, -43)
            if r["type"] in ("angle", "sweep"):
                dx, dy = 58, 40
            values[f"D{i}"] = (
                frame.point((*a, 0)),
                frame.point((*b, 0)),
                *r.get("label_offset", (dx, dy)),
            )

    def summary(self, result):
        measures = []
        for k, x in result["measurements"].items():
            r = self.task.dimensions[int(k[1:]) - 1]
            unit = "°" if r["type"] in ("angle", "sweep") else " " + self.task.d.units
            suffix = " (ref)" if r.get("reference") else ""
            if r.get("reference") and k in self.task.dims.boxes:
                self.task.dims.boxes[k][2].setText(f"{x:.7g}{unit}")
            measures.append(f"{k} {x:.6g}{unit}{suffix}")
        self.details.setText("   ·   ".join(measures))
        self.details.setVisible(bool(measures))

    def remove_element(self, index):
        key = str(index + 1)
        patterns = [e for e in self.task.elements if e["type"] in ("pattern", "corner")]
        if any(index + 1 in (p["seed"], p["options"].get("boundary")) for p in patterns):
            raise ValueError(
                "Delete linked corners, mirrors or patterns before deleting their seed."
            )

        def uses(record):
            return any(ref.partition(".")[0] == key for ref in record["refs"])

        # Check every explicit dependency before removing any implicit points
        # or tangencies. A refused delete must not change the pending sketch.
        for prefix, records in self.records():
            for r in records:
                if uses(r) and not (prefix == "R" and automatic(r)):
                    raise ValueError("Delete relations and dimensions using this element first.")
        self.task.relations[:] = [r for r in self.task.relations if not uses(r)]
        for _, records in self.records():
            for r in records:
                for i, k in enumerate(r["refs"]):
                    n, sep, name = k.partition(".")
                    if n != "origin" and int(n) > index + 1:
                        r["refs"][i] = str(int(n) - 1) + sep + name
        for p in patterns:
            if p["seed"] > index + 1:
                p["seed"] -= 1
            if p["type"] == "corner" and p["options"]["boundary"] > index + 1:
                p["options"]["boundary"] -= 1
