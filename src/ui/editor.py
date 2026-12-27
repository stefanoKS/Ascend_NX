"""Nonmodal, selection-aware task panel. A tab change never owns this panel."""

from PySide6.QtCore import QEvent, QPointF, QSignalBlocker, Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.features import work_frame
from core.dimension_inputs import datum,datum_kind,reference
from .parameters.dimension_inputs import attach as attach_dimension
from .parameters import datum_methods
from .parameters.plane_inference import PlaneInputs
from core.frames import Frame, add, along, children, mul
from core.options import CHOICES, DISPLAY, FIELDS, MODES, TITLES, WCS_MODES, fields, key
from core.units import UNITS

from .viewport.grid import GridOptions
from .selection.inference import suggestions
from .viewport.manipulator import Handle
from .parameters.placement import PlacementControls
from .parameters.reference_steps import ReferenceStep


def row(*widgets):
    w = QWidget()
    layout = QHBoxLayout(w)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(5)
    for item in widgets:
        layout.addWidget(item)
    return w


def button(text, callback, primary=False):
    b = QPushButton(text)
    b.clicked.connect(lambda: callback())
    if primary:
        b.setObjectName("primary")
    return b


class ChoiceBox(QComboBox):
    def wheelEvent(self, event):
        event.ignore()


def combo(items, current=None):
    box = ChoiceBox()
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    for value, title in items:
        box.addItem(title, value)
    i = box.findData(current)
    if i >= 0:
        box.setCurrentIndex(i)
    box.setMaxVisibleItems(18)
    return box


def vector_text(value):
    return "   ".join(f"{0 if abs(x) < 5e-10 else x:.6g}" for x in value)


def entries(value):
    result = []
    for axis, n in zip("XYZ", value):
        item = QLineEdit(str(n))
        item.setPlaceholderText(axis)
        item.setToolTip(f"{axis} · number, unit or expression")
        item.setMinimumWidth(40)
        result.append(item)
    return result


def coordinate_row(widgets):
    return row(*(row(QLabel(axis), widget) for axis, widget in zip("XYZ", widgets)))


def value_of(widget):
    if isinstance(widget, QComboBox):
        return widget.currentData()
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    if isinstance(widget, QLineEdit):
        return widget.text().strip()
    if isinstance(widget, list):
        return [v.text().strip() for v in widget]
    ref, xyz = widget
    return ref.currentData() or value_of(xyz)


def label(text, style="small"):
    w = QLabel(text)
    w.setObjectName(style)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(True)
    return w


class Editor(QFrame):
    def __init__(self, window, kind, uid=None):
        super().__init__()
        self.setObjectName("editor")
        # The host uses this as the initial width, then enables user resizing.
        # Plane needs room for the Absolute CSYS value beside the picker and
        # scrollbar. The other datums also have longer offset and vector rows.
        self.setFixedWidth({"plane": 356, "axis": 380, "point": 380,
                            "csys": 380, "wcs": 380}.get(kind, 338))
        self.window, self.d = window, window.doc
        self.kind, self.uid = kind, uid
        self.active = ""
        self.view_frame = window.view.camera
        self.grid_panel = None
        self.motion_rows = []
        self.symmetric = None
        self.change = None
        self.applied = False
        self.fields = {}
        self.picks = {}
        self.building = True
        self.initial = self.d.nodes.get(uid, {})
        title = {
            **TITLES,
            "wcs": "Work coordinates",
            "measure": "Measure planes",
            "convert": "Convert coordinates",
        }[kind]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(10)
        layout.addWidget(label(("Edit " if uid else "") + title, "heading"))
        work = self.d.model.label(self.d.work) if self.d.work else self.window.part_name()
        self.target = label(f"{work}   /   {self.d.units}    ·    °")
        self.target.setAccessibleName("Work Part and affected occurrences")
        uses = self.d.model.uses(self.d.target)
        if len(uses) > 1 and kind in MODES:
            names = [self.d.model.label(path) for path in uses]
            self.target.setText(self.target.text() + "\nShared by " + ", ".join(names[:6]))
            self.target.setToolTip("\n".join(names))
            self.target.setStyleSheet("background:#fff1cf; color:#734300; padding:4px;")
        layout.addWidget(self.target)
        self.name = None
        self.mode = None
        if kind in MODES:
            self.name = QLineEdit(self.initial.get("name", self.next_name()))
            layout.addWidget(self.name)
            self.mode = combo(datum_methods.frame_modes(kind, bool(uid)), self.initial.get("mode"))
        elif kind == "wcs":
            self.mode = combo([(m, t[0]) for m, t in WCS_MODES.items()])
        elif kind == "convert":
            self.mode = combo([("point", "Point"), ("vector", "Vector")])
        self.infer = None
        self.plane_inputs = None
        self.cursor_pick = None
        if kind == "plane" and not uid:
            datum_methods.setup(self, self.mode)
            self.mode.setToolTip("Plane Type")
            layout.addWidget(self.mode)
            self.plane_inputs = PlaneInputs(self)
            self.window.set_filter("all")
        elif kind in MODES or kind == "wcs":
            datum_methods.setup(self,self.mode)
            self.infer = QPushButton("Infer")
            self.infer.setCheckable(True)
            self.infer.setFixedWidth(58)
            self.infer.setToolTip("Suggest methods from selected references")
            layout.addWidget(row(self.mode, self.infer))
            self.infer_label = label("")
            self.infer_methods = ChoiceBox()
            self.infer_methods.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.use_inferred = button("Use picks", self.use_picks, True)
            self.infer_box = QWidget()
            info = QVBoxLayout(self.infer_box)
            info.setContentsMargins(0, 0, 0, 0)
            info.addWidget(label("Selected references", "heading"))
            info.addWidget(self.infer_label)
            info.addWidget(self.infer_methods)
            info.addWidget(row(self.use_inferred, button("Clear", self.start_over)))
            info.addStretch()
            layout.addWidget(self.infer_box, 1)
            self.infer_box.hide()
            self.infer.toggled.connect(self.infer_toggled)
        elif self.mode:
            layout.addWidget(self.mode)
        self.placement = None
        if kind in ("csys", "wcs"):
            self.placement = PlacementControls(self)
            layout.addWidget(self.placement)
        if self.mode:
            self.mode.currentIndexChanged.connect(self.rebuild)
        if self.name:
            self.name.textChanged.connect(self.refresh)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(self.scroll, 1)
        self.feedback = label("", "feedback")
        layout.addWidget(self.feedback)
        self.apply = button("Apply", self.apply_now)
        self.ok = button("OK", lambda: self.apply_now(True), True)
        self.cancel = button("Cancel", self.window.cancel)
        if kind in ("measure", "convert"):
            self.cancel.setText("Close")
            layout.addWidget(self.cancel)
        else:
            layout.addWidget(row(self.ok, self.apply, self.cancel))
        self.rebuild()

    def infer_toggled(self, enabled):
        self.inferred = []
        if self.placement:
            self.placement.setVisible(not enabled)
        self.infer_box.setVisible(enabled)
        self.scroll.setVisible(not enabled)
        self.mode.setEnabled(not enabled)
        if enabled:
            self.window.display()
            self.change = None
            self.ok.setEnabled(False)
            self.apply.setEnabled(False)
            self.window.prompt.setText("Pick up to three references")
            self.infer_pick(self.window.view.selected)
        else:
            self.arm("")
            self.refresh()

    def infer_pick(self, uid):
        if datum_methods.on_curve(self,uid):
            return
        if (
            uid
            and uid.split(".")[0] != self.uid
            and uid not in self.inferred
            and len(self.inferred) < 3
        ):
            self.inferred.append(uid)
        labels = [self.window.title_for(r) for r in self.inferred]
        self.infer_label.setText(
            "\n".join(labels) or "Pick a point, axis, plane or frame in the navigator or view."
        )
        self.infer_methods.clear()
        for remaining, mode, title, binding in suggestions(self.kind, self.d.nodes, self.inferred):
            suffix = f"   +{remaining} reference(s)" if remaining else ""
            self.infer_methods.addItem(title + suffix, (mode, binding))
        datum_methods.decorate(self.infer_methods,self.kind,getattr(self.window.tabs,"dark",False))
        self.use_inferred.setEnabled(self.infer_methods.count() > 0)
        self.feedback.setText(
            "Check the method and choose Use picks."
            if self.infer_methods.count()
            else "Choose compatible references. Use Clear to start again."
        )

    def start_over(self):
        self.inferred = []
        self.infer_pick("")

    def use_picks(self):
        mode, binding = self.infer_methods.currentData()
        self.infer.setChecked(False)
        self.mode.setCurrentIndex(self.mode.findData(mode))
        for field, uid in binding.items():
            box = self.picks[field][1]
            box.setCurrentIndex(box.findData(uid))
        self.arm(next((f for f in self.picks if f not in binding), ""))

    def quantities(self):
        return getattr(self.change,"result",self.d.result).quantities

    @staticmethod
    def set_number(box, text):
        current=box.text()
        if "=" in current:
            name=current.partition("=")[0].strip()
            if name:
                text=name+" = "+text
        box.setText(text)

    def place_from_view(self, pos):
        if not self.cursor_pick or not self.cursor_pick.isChecked():
            return False
        v = self.window.view
        if "parent" in self.fields:
            frame = self.d.ref(value_of(self.fields["parent"]))
        elif "capture" in self.initial and self.initial["mode"] == "wcs":
            frame = Frame(*(tuple(a) for a in self.initial["capture"]))
        else:
            frame = self.d.wcs
        try:
            z = self.quantities().read(reference(self.fields["xyz"][2].text()), "length")
            origin = v.project(frame.point((0, 0, z)))
            dx = v.project(frame.point((1, 0, z))) - origin
            dy = v.project(frame.point((0, 1, z))) - origin
            det = dx.x() * dy.y() - dx.y() * dy.x()
            if abs(det) < 1e-8 * v.scale**2:
                raise ValueError("View is edge-on. Orient to the coordinate system first.")
            delta = QPointF(pos) - origin
            x = (delta.x() * dy.y() - delta.y() * dy.x()) / det
            y = (dx.x() * delta.y() - dx.y() * delta.x()) / det
            for box, t in zip(self.fields["xyz"], (x, y)):
                self.set_number(box,f"{t / UNITS[self.d.units][0]:.12g}")
            self.cursor_pick.setChecked(False)
        except ValueError as exc:
            self.feedback.setText(str(exc))
        return True

    def next_name(self):
        return datum_methods.next_name(self.d, self.kind)

    def effective_mode(self):
        if self.plane_inputs and self.plane_inputs.active:
            return self.plane_inputs.method
        return self.mode.currentData() if self.mode else None

    def rebuild(self):
        if self.mode and datum_methods.change(self,self.mode.currentData()):
            return
        self.building = True
        if self.placement and self.kind == "wcs":
            self.placement.clear()
        mode = self.effective_mode()
        inferred = self.plane_inputs and self.plane_inputs.active
        old = self.scroll.widget()
        keep = DISPLAY.get(self.kind, []) + [
            "reverse",
            "associative",
            "plane",
            "parent",
            "source",
            "axis",
            "first",
        ]
        retained = {k: value_of(w) for k, w in self.fields.items() if old and k in keep}
        motions = self.motion_values() if old else self.initial.get("motions", [])
        grid_opts = (
            self.grid_panel.value() if self.grid_panel else self.initial.get("grid_options", {})
        )
        if inferred and old:
            # Clearing a support temporarily removes its controls. Restore the
            # user's distances, display settings and motions on the next pick.
            if self.fields:
                self.plane_inputs.draft.update({k: value_of(w) for k, w in self.fields.items()})
                self.plane_inputs.position = motions, grid_opts
            else:
                motions, grid_opts = self.plane_inputs.position
            retained.update(self.plane_inputs.draft)
        self.handle_input = None
        self.handle_value = None
        self.motion_rows = []
        self.grid_panel = None
        if mode == "frozen" and self.uid and self.initial.get("mode") != "frozen":
            retained["reverse"] = False
            motions = []
        self.fields, self.picks, self.active = {}, {}, ""
        self.buttons = {}
        self.steps = {}
        block = QWidget()
        self.form = QVBoxLayout(block)
        self.form.setContentsMargins(0, 0, 6, 0)
        self.form.setSpacing(6)
        requested = []
        self.cursor_pick = None
        if inferred:
            self.plane_inputs.mount()
            # A pick from the combo or its child dialog can still be dispatching.
            if old:
                self.scroll.takeWidget().deleteLater()
            if not mode:
                self.form.addStretch()
                self.scroll.setWidget(block)
                self.arm("objects")
                self.building = False
                self.refresh()
                return
        if self.kind in MODES:
            requested = fields(self.kind, mode)
            if inferred:
                requested = [k for k in requested if k not in self.plane_inputs.binding]
            if self.kind == "plane" and mode == "offset" and not self.uid:
                requested.insert(requested.index("reverse"), "count")
            if mode not in ("snapshot", "work", "view", "frozen"):
                requested.insert(len(requested) - len(DISPLAY[self.kind]), "associative")
            tips = {
                "view": "Fixed to the view at the WCS origin.",
                "frozen": "Fixed placement. Use Position below to move or rotate this datum.",
                "plane_dir": "The origin and direction are projected onto the plane.",
                "series": "Pitch follows the first offset. Both supports must stay parallel.",
                "snapshot": "Captures the WCS. Later changes leave this placement fixed.",
                "work": "Uses the WCS at creation.",
                "wcs": "Uses the WCS at creation.",
            }
            if mode in tips:
                self.form.addWidget(label(tips[mode]))
        elif self.kind == "wcs":
            requested = WCS_MODES[mode][1].split()
            self.form.addWidget(
                label("Only the input frame changes. Existing geometry stays fixed.")
            )
        elif self.kind == "measure":
            requested = ["plane", "other"]
        elif self.kind == "convert":
            choices = self.window.options_for("csys") + [("WCS", "WCS")]
            self.control("src", "From", combo(choices, "WCS"))
            self.control("dst", "To", combo(choices, "ABS"))
            requested = ["xyz" if mode == "point" else "direction"]
        prefilled = None
        for f in requested:
            dtype, default, text = FIELDS[f]
            value = {
                "axis_plane": {"axis": "ABS.Z"},
                "direction": {"direction": (1, 0, 0)} if self.kind == "wcs" else {},
            }.get(mode, {}).get(f, default)
            if (
                self.initial.get("mode") == mode
                or f in DISPLAY.get(self.kind, [])
                or f == "reverse"
            ):
                value = self.initial.get(key(f), default)
            value = retained.get(f, value)
            if self.kind == "axis" and f == "reverse":
                text = "Reverse axis direction"
            if inferred and f == "flip_distance":
                text = "Reverse Direction"
            if f == "axis" and mode in ("angle", "rotate") and self.kind != "axis":
                text = "Rotation axis"
            if DISPLAY.get(self.kind) and f == DISPLAY[self.kind][0]:
                if inferred:
                    self.form = self.plane_inputs.section("Display", False)
                else:
                    self.form.addWidget(label("Display", "heading"))
            if dtype in MODES:
                items = self.window.options_for(dtype, self.uid)
                if not self.uid and prefilled is None and self.window.view.selected in dict(items):
                    value = self.window.view.selected
                    prefilled = f
                self.add_pick(f, dtype, combo(items, value), text)
            elif dtype in ("xyz", "angles", "coeff"):
                unit = {"xyz": self.d.units, "angles": "°", "coeff": "A, B, C"}[dtype]
                self.control(f, text + "   ·   " + unit, entries(value))
                if f == "angles":
                    self.form.addWidget(label("Fixed parent axes in the order shown."))
            elif dtype == "vector":
                xyz = entries(value if isinstance(value, (list, tuple)) else default)
                ref = combo(
                    [("", "Enter X, Y, Z")] + self.window.options_for("axis", self.uid),
                    value if isinstance(value, str) else "",
                )
                if (
                    not self.uid
                    and prefilled is None
                    and ref.findData(self.window.view.selected) > 0
                ):
                    ref.setCurrentIndex(ref.findData(self.window.view.selected))
                    prefilled = f
                self.add_pick(f, "axis", ref, text)
                group = coordinate_row(xyz)
                group.setVisible(not ref.currentData())
                ref.currentIndexChanged.connect(
                    lambda _, g=group, r=ref: g.setVisible(not r.currentData())
                )
                self.form.addWidget(group)
                self.fields[f] = (ref, xyz)
            elif dtype == "bool":
                switch = QCheckBox(text)
                switch.setChecked(value)
                self.control(f, "", switch)
                if f == "associative":
                    note = label("This fixes the result and removes placement dependencies.")
                    note.setVisible(not value)
                    self.form.addWidget(note)
                    switch.toggled.connect(lambda enabled, n=note: n.setVisible(not enabled))
            elif dtype == "choice":
                items = list(CHOICES[f].items())
                if f in ("which", "principal") and self.kind in ("axis", "plane") and not self.uid:
                    items.append(("All", "All three"))
                self.control(f, text, combo(items, value))
            else:
                suffix = {"angle": "   ·   °", "length": "   ·   " + self.d.units}.get(dtype, "")
                self.control(f, text + suffix, QLineEdit(str(value)))
                if f == "grid":
                    self.form.addWidget(label("Set spacing to 0 to hide the grid."))
        if self.kind == "point" and mode in ("xyz", "wcs"):
            self.cursor_pick = QPushButton("Pick XY in view at current Z")
            self.cursor_pick.setCheckable(True)
            self.form.addWidget(self.cursor_pick)
        if "sequence" in self.fields:
            self.fields["sequence"].currentIndexChanged.connect(self.angle_labels)
            self.angle_labels()
        if "angle_type" in self.fields:
            self.fields["angle_type"].currentIndexChanged.connect(self.angle_relation)
            self.angle_relation()
        if self.kind == "plane":
            self.symmetric = QCheckBox("Resize symmetrically")
            self.symmetric.setChecked(True)
            self.window.view.symmetric = True
            self.symmetric.toggled.connect(
                lambda enabled: setattr(self.window.view, "symmetric", enabled)
            )
            self.form.addWidget(row(self.symmetric, button("Reset size", self.reset_patch)))
            self.form.addWidget(label("Drag a corner or edge handle in the view."))
        if self.kind in ("csys", "plane"):
            self.grid_panel = GridOptions(grid_opts, csys=self.kind == "csys")
            if not old or not hasattr(self, "base_grid"):
                self.base_grid = self.grid_panel.value()
            self.form.addWidget(self.grid_panel)
        if self.kind in MODES:
            if inferred:
                self.form = self.plane_inputs.section("Position", bool(motions))
            else:
                self.form.addWidget(label("Position", "heading"))
            self.motion_form = QVBoxLayout()
            self.form.addLayout(self.motion_form)
            self.motion_buttons = row(
                button("+ Translate", lambda: self.add_motion("translate")),
                button("+ Rotate", lambda: self.add_motion("rotate")),
            )
            self.form.addWidget(self.motion_buttons)
        if inferred:
            self.form = self.plane_inputs.outer
        self.form.addStretch()
        self.scroll.setWidget(block)
        if self.plane_inputs:
            if self.window.editor is self:
                self.plane_inputs.reveal()
            else:
                # Preselection populates the controls before present_editor
                # restores the last floating size. Measure them after that.
                QTimer.singleShot(0, self, self.plane_inputs.reveal)
        # Switching methods replaces the pick buttons after the host opens.
        from .selection.selection_art import decorate_shortcuts
        decorate_shortcuts(block, self.window.tabs.dark)
        if self.kind in MODES:
            for field,control in self.fields.items():
                dtype=datum_kind(field)
                if not dtype:
                    continue
                boxes=control[1] if isinstance(control,tuple) else control
                for box in boxes if isinstance(boxes,list) else [boxes]:
                    attach_dimension(box,dtype,self.quantities)
        for w in block.findChildren(QLineEdit):
            w.installEventFilter(self)
            w.textChanged.connect(self.refresh)
        for w in block.findChildren(QComboBox):
            if not inferred or w is not self.steps["objects"].box:
                w.currentIndexChanged.connect(self.refresh)
        if inferred and mode == "offset":
            # In At Distance the direction arrow mirrors the plane normal too.
            # The independent normal control remains available in the same row set.
            normal = self.fields["reverse"]
            def mirror_normal():
                with QSignalBlocker(normal):
                    normal.toggle()
            self.fields["flip_distance"].toggled.connect(mirror_normal)
        for w in block.findChildren(QCheckBox):
            w.toggled.connect(self.refresh)
        if self.grid_panel:
            self.grid_panel.changed.connect(self.refresh)
        if self.kind in MODES:
            for entry in motions:
                self.add_motion(entry["type"], entry)
        if self.picks and (not inferred or self.plane_inputs.types):
            keys = list(self.picks)
            advance = (
                len(keys) > 1
                and prefilled == keys[0]
                and self.picks[keys[0]][0] != self.picks[keys[1]][0]
            )
            self.arm(keys[1] if advance else keys[0])
        else:
            self.arm("")
        self.building = False
        self.refresh()

    def angle_labels(self):
        seq = self.fields["sequence"].currentData()
        for box, direction in zip(self.fields["angles"], seq):
            box.parentWidget().findChild(QLabel).setText(direction)

    def angle_relation(self):
        relation = self.fields["angle_type"].currentData()
        self.fields["angle"].setEnabled(relation == "value")
        self.fields["flip_angle"].setEnabled(relation != "parallel")

    def reset_patch(self):
        for keyname in ("width", "height", "center_x", "center_y"):
            self.fields[keyname].setText(str(FIELDS[keyname][1]))

    def resize_patch(self, w, h, x, y):
        if self.kind != "plane":
            return
        self.building = True
        for k, val in zip(("width", "height", "center_x", "center_y"), (w, h, x, y)):
            # Keep untouched expressions when only one edge was dragged.
            before = self.quantities().read(reference(self.fields[k].text()), "length")
            if abs(before - val) > 1e-10:
                self.set_number(self.fields[k],f"{val / UNITS[self.d.units][0]:.12g}")
        self.building = False
        self.refresh()

    def motion_values(self):
        result = []
        for kind, box, edit, reverse, _, _ in self.motion_rows:
            param = "angle" if kind == "rotate" else "distance"
            result.append(
                {
                    "type": kind,
                    "axis": box.currentData(),
                    param: edit.text(),
                    "flip_" + param: reverse.isChecked(),
                }
            )
        return result

    def add_motion(self, kind, values=None):
        initial = values or {}
        turning = kind == "rotate"
        group = QFrame()
        layout = QVBoxLayout(group)
        layout.setContentsMargins(0, 4, 0, 6)
        param = "angle" if turning else "distance"
        field = "motion" + str(id(group))
        local = [("self." + d, "Local " + d) for d in "XYZ"]
        items = local + self.window.options_for("axis", self.uid)
        default_axis = (
            "ABS.Z"
            if self.kind == "point"
            else "self.X"
            if turning and self.kind in ("axis", "plane")
            else "self.Z"
        )
        box = combo(items, initial.get("axis", default_axis))
        edit = QLineEdit(str(initial.get(param, 0)))
        attach_dimension(edit,"angle" if turning else "length",self.quantities)
        reverse = QCheckBox("Reverse")
        reverse.setChecked(initial.get("flip_" + param, False))
        self._pick_row(layout, field, "axis", box, "Rotate about" if turning else "Translate along")
        layout.addWidget(
            row(
                edit,
                QLabel("°" if turning else self.d.units),
                reverse,
                button("Remove", lambda: self.remove_motion(field)),
            )
        )
        self.motion_rows.append((kind, box, edit, reverse, group, field))
        self.motion_form.addWidget(group)
        box.currentIndexChanged.connect(self.refresh)
        edit.installEventFilter(self)
        edit.textChanged.connect(self.refresh)
        reverse.toggled.connect(self.refresh)
        if not self.building:
            self.arm(field)
            self.handle_input = edit
            self.refresh()
            edit.setFocus()
            edit.selectAll()
            QTimer.singleShot(0, self.scroll_end)
            QTimer.singleShot(60, self.scroll_end)

    def scroll_end(self):
        if not self.building:
            self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def remove_motion(self, field):
        entry = next(e for e in self.motion_rows if e[-1] == field)
        self.motion_rows.remove(entry)
        del self.picks[field], self.buttons[field], self.steps[field]
        entry[-2].hide()
        entry[-2].deleteLater()
        self.arm("")
        self.refresh()

    def control(self, field, text, widget):
        self.fields[field] = widget
        if text:
            self.form.addWidget(label(text))
        if self.plane_inputs and isinstance(widget, QCheckBox):
            self.form.addWidget(widget, 0, Qt.AlignLeft)
        else:
            self.form.addWidget(coordinate_row(widget) if isinstance(widget, list) else widget)

    def add_pick(self, field, kind, box, text):
        self._pick_row(self.form, field, kind, box, text)
        self.fields[field] = box

    def _pick_row(self, layout, field, kind, box, text):
        self.picks[field] = kind, box
        vector = box.findData("") >= 0
        step = ReferenceStep(field, text, box, self.arm, self.clear_pick,
                             required=not vector,
                             reset_tip="Use typed direction" if vector else "Clear selection")
        box.setMinimumWidth(58)
        box.setPlaceholderText("Select " + kind)
        self.steps[field] = step
        self.buttons[field] = step.pick
        line = row(step, box)
        line.layout().setStretch(1, 1)
        layout.addWidget(line)
        box.activated.connect(lambda: self._picked(field))

    def clear_pick(self, field):
        box = self.picks[field][1]
        box.setCurrentIndex(box.findData(""))
        self.arm(field)

    def _picked(self, field):
        keys = list(self.picks)
        index = keys.index(field) + 1
        if index < len(keys):
            self.arm(keys[index])
        elif not self.advance_selection():
            self.arm("")

    def arm(self, field):
        self.active = field
        if self.plane_inputs:
            self.plane_inputs.configure()
        for key, step in self.steps.items():
            step.active(key == field)
        if field:
            self.window.prompt.setText(self.steps[field].pick.accessibleName())
        else:
            self.window.prompt.setText("Review the inputs" if self.steps else "Select a reference")

    def advance_selection(self):
        if self.ok.isEnabled() or self.applied or (self.infer and self.infer.isChecked()):
            return False
        for field, step in self.steps.items():
            if step.required and not step.complete:
                if field == self.active:
                    return False
                self.arm(field)
                self.scroll.ensureWidgetVisible(step)
                return True
        return False

    def take(self, uid):
        if self.plane_inputs and self.plane_inputs.active and self.active == "objects":
            self.plane_inputs.take(uid)
            return
        if not self.plane_inputs and datum_methods.on_curve(self,uid):
            return
        if self.infer and self.infer.isChecked():
            self.infer_pick(uid)
            return
        if not self.active:
            return
        kind, box = self.picks[self.active]
        pos = box.findData(uid)
        if pos < 0:
            self.window.prompt.setText(f"Choose a compatible {kind}")
            return
        box.setCurrentIndex(pos)
        self._picked(self.active)

    def dispose(self):
        if self.plane_inputs:
            self.plane_inputs.height.restore()
            if self.plane_inputs.active:
                self.window.view.group_picks = ()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.FocusIn and not self.building and isinstance(obj, QLineEdit):
            self.handle_input = obj
            if self.change is not None and not self.applied:
                self.bind_handle()
        return super().eventFilter(obj, event)

    def adjust(self, value):
        if self.handle_value:
            edit, scale = self.handle_value
            self.set_number(edit,f"{value / scale:.10g}")

    def bind_handle(self):
        """The active field chooses a handle. Dragging only updates the draft."""
        w = self.window
        d = self.d
        mode = self.effective_mode()
        if self.change is None or self.kind not in (*MODES, "wcs"):
            return
        q = self.quantities()
        editors = self.fields
        binding = self.plane_inputs.binding if self.plane_inputs and self.plane_inputs.active else {}
        candidates = []
        result = w.view.result
        uid = self.change.uid if self.kind != "wcs" else None
        frame = result.frames[uid] if uid else w.view.wcs
        if self.placement and self.placement.automatic.isChecked():
            w.view.handle = None
            self.placement.triad.bind(frame, uid)
            w.view.triad = self.placement.triad
            w.view.update()
            return

        def offer(kind, axis, edit, flip=False):
            dim = "angle" if kind == "rotate" else "length"
            scale = UNITS["deg" if kind == "rotate" else d.units][0]
            handle = Handle(kind, axis, q.read(reference(edit.text()), dim), flip)
            candidates.append((edit, scale, handle))

        for (kind, _, edit, reverse, _, _), axis in reversed(
            list(zip(self.motion_rows, result.motion_axes.get(uid, [])))
        ):
            offer(kind, axis, edit, reverse.isChecked())
        if mode in ("angle", "rotate", "local") and editors["angle"].isEnabled():
            if mode == "local":
                axis = children(d.wcs)[value_of(editors["principal"])]
            else:
                axis = d.ref(binding.get("axis") or value_of(editors["pivot" if self.kind == "axis" else "axis"]))
            offer("rotate", axis, editors["angle"], value_of(editors["flip_angle"]))
        if "distance" in editors:
            if self.kind == "plane":
                axis = d.ref(binding.get("plane") or value_of(editors["plane"]))
            elif mode == "on_axis":
                axis = d.ref(value_of(editors["axis"]))
            else:
                raw = value_of(editors["direction"])
                direction = (
                    d.ref(raw).z if isinstance(raw, str) else tuple(q.read(reference(c), None) for c in raw)
                )
                point = (
                    d.wcs
                    if self.kind == "wcs"
                    else d.ref(value_of(editors["source" if self.kind == "point" else "parent"]))
                )
                axis = along(point.o, direction)
            offer("translate", axis, editors["distance"], value_of(editors["flip_distance"]))
        if "offset" in editors and self.kind in ("wcs", "csys"):
            base = d.wcs if self.kind == "wcs" else d.ref(value_of(editors["parent"]))
            rotation_first = "order" in editors and value_of(editors["order"]) == "rotate"
            axes = children(frame if rotation_first else base)
            for xyz, box in zip("XYZ", editors["offset"]):
                f = axes[xyz]
                offer(
                    "translate",
                    Frame(add(frame.o, mul(f.z, -q.read(reference(box.text()), "length"))), f.x, f.y, f.z),
                    box,
                )
            sequence = value_of(editors["sequence"]) if "sequence" in editors else "XYZ"
            for xyz, box in zip(sequence, editors["angles"]):
                f = children(base)[xyz]
                offer("rotate", Frame(frame.o, f.x, f.y, f.z), box)
        if "lift" in editors and not self.motion_rows:
            sign = -1 if value_of(editors["reverse"]) else 1
            flip = value_of(editors["flip_lift"])
            normal = mul(frame.z, sign)
            start = add(
                frame.o, mul(normal, q.read(reference(editors["lift"].text()), "length") * (1 if flip else -1))
            )
            offer("translate", along(start, normal), editors["lift"], flip)
        if candidates:
            edit, scale, handle = next(
                (c for c in candidates if c[0] is self.handle_input), candidates[0]
            )
            self.handle_value = (edit, scale)
            w.view.handle = handle
            w.view.update()

    def refresh(self):
        if self.building or (self.infer and self.infer.isChecked()):
            return
        self.applied = False
        self.change = None
        w = self.window
        d = self.d
        v = {k: value_of(widget) for k, widget in self.fields.items()}
        mode = self.effective_mode()
        ok = True
        scale = UNITS[d.units][0]
        w.display()
        w.view.resize_uid = None
        if self.plane_inputs:
            if self.plane_inputs.active:
                if not mode:
                    # The first refresh runs before the host installs this editor.
                    w.view.drawing_datums = True
                    self.plane_inputs.pending()
                    return
                v.update(self.plane_inputs.binding)
        try:
            for step in self.steps.values():
                if step.required and not step.complete:
                    raise ValueError("Select " + step.text())
            if self.kind == "wcs":
                self.change = work_frame(d, mode, v, self.view_frame, self.placement.motions())
                w.view.wcs = self.change
                msg = "WCS origin   " + vector_text([t / scale for t in self.change.o])
            elif self.kind == "convert":
                frame, target = d.ref(v["src"]), d.ref(v["dst"])
                if mode == "point":
                    p = frame.point(tuple(d.result.quantities.read(c, "length") for c in v["xyz"]))
                    result = [c / scale for c in target.local_point(p)]
                else:
                    vec = v["direction"]
                    world = (
                        d.ref(vec).z
                        if isinstance(vec, str)
                        else frame.vector(tuple(d.result.quantities.read(c, None) for c in vec))
                    )
                    result = target.local_vector(world)
                msg = "Result   " + vector_text(result)
            elif self.kind == "measure":
                dist, angle = d.measure(v["plane"], v["other"])
                msg = f"Distance   {dist / scale:.7g} {d.units}\nNormal angle   {angle:.7g}°"
            else:
                if self.grid_panel and self.grid_panel.value() != self.base_grid:
                    v["grid_options"] = self.grid_panel.value()
                if mode == "view" and self.initial.get("mode") != "view":
                    v["view"] = self.view_frame
                if "angle_type" in v and v["angle_type"] != "value":
                    v["angle"] = 90 if v["angle_type"] == "perpendicular" else 0
                v["motions"] = self.motion_values()
                if self.placement:
                    v["motions"].extend(self.placement.motions())
                # Text controls must not convert unchanged numeric quantities into
                # expression strings, creating a spurious history entry on OK.
                if self.uid and mode == self.initial["mode"]:
                    for f, raw in self.initial.items():
                        if f in v and (
                            v[f] == str(raw)
                            or isinstance(raw, list)
                            and v[f] == list(map(str, raw))
                        ):
                            v[f] = raw
                v,parameters = datum(v,d.meta["parameters"])
                c = d.prepare(
                    self.kind,
                    self.name.text().strip(),
                    self.uid,
                    mode=mode,
                    parameters=parameters,
                    **{key(k): value for k, value in v.items()},
                )
                frame = c.result.frames[c.uid]
                w.view.resize_uid = c.uid if self.kind == "plane" else None
                msg = "ABS   " + vector_text(t / scale for t in frame.o) + " " + d.units
                if self.kind in ("axis", "plane", "csys"):
                    msg += (
                        "\n"
                        + ("Normal" if self.kind == "plane" else "Z")
                        + "   "
                        + vector_text(frame.z)
                    )
                w.display(c)
                self.change = c
            self.bind_handle()
        except (ValueError, ArithmeticError) as err:
            self.change = None
            w.display()
            ok = False
            msg = str(err)
        self.feedback.setStyleSheet("color: #00716d" if ok else "color: #ac390c")
        self.feedback.setProperty("sourceCaption", msg)
        self.feedback.setText(w.tabs.caption(msg))
        self.ok.setEnabled(ok)
        self.apply.setEnabled(ok)
        if self.plane_inputs:
            w.view.drawing_datums = True
        w.view.update()

    def apply_now(self, close=False):
        if self.applied:
            if close:
                self.window.cancel()
            return
        if self.change is None:
            return
        if self.kind == "wcs":
            self.d.wcs = self.change
        else:
            try:
                uid = self.d.commit(self.change)
            except (ValueError, RuntimeError) as err:
                self.feedback.setText(str(err))
                return
            if uid:
                self.window.view.selected = uid
        self.window.sync()
        if close:
            self.window.cancel()
            return
        if self.placement:
            self.placement.clear()
        if self.uid:
            self.initial = self.d.nodes[self.uid]
        if self.name and not self.uid:
            self.name.setText(self.next_name())
        if self.plane_inputs:
            self.plane_inputs.applied()
        if self.uid and self.mode:
            self.mode.blockSignals(True)
            self.mode.setCurrentIndex(self.mode.findData(self.initial["mode"]))
            self.mode.blockSignals(False)
        self.scroll.takeWidget().deleteLater()
        self.grid_panel = None
        self.rebuild()
        if self.plane_inputs and self.plane_inputs.active:
            # Apply opens a fresh collector. Selection Options must be live
            # immediately, before a keyboard edit or another viewport pick.
            return
        self.applied = True
        self.apply.setEnabled(False)
        self.ok.setEnabled(True)
        self.feedback.setText("Applied. Change an input to preview again.")
        self.window.display()
        if self.placement and self.placement.automatic.isChecked():
            self.placement.triad.bind(
                self.d.wcs if self.kind == "wcs" else self.d.ref(uid),
                None if self.kind == "wcs" else uid,
            )
            self.window.view.triad = self.placement.triad
