"""Editable local thicknesses or draft angles, one row per picked wall."""

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import QWidget, QLineEdit, QVBoxLayout, QLabel
import Part

from core.dimension_inputs import reference
from core.geometry_datums import edge_by_token, edge_token
from core.history import support_planes
from detailing.wall_fields import MAX_OVERRIDES
from direct.seeds import key as face_key, _same, _encode

from ui.parameters.dimension_inputs import attach
from ui.editor import combo, row, button, ChoiceBox


def supports(body, draft):
    """Evaluate support keys once per face instead of resolving every menu entry."""
    if body is None:
        return [], []
    principal = [(face, name) for name, _, face in support_planes(body)]
    candidates = [(i, face, face_key(face)) for i, face in enumerate(body.Faces, 1)]
    one = sum(isinstance(f.Surface, Part.Cylinder) for _, f, _ in candidates) == 1
    all_faces = []
    caps = []
    for i, face, signature in candidates:
        if not signature[0]:
            continue
        plane = signature[0] == "Plane"
        name = next((name for f, name in principal if f.isSame(face)), None)
        if not name:
            if any(i != j and _same(signature, s) for j, _, s in candidates):
                continue
            name = "Unique Cylinder" if one and not plane else _encode(signature)
        title = name if " " not in name else signature[0]
        option = name, f"{title} · Face{i}"
        all_faces.append(option)
        if plane:
            caps.append(option)
    return (all_faces.copy() if draft else caps), all_faces


class EdgeList(ChoiceBox):
    """The menu uses temporary edge numbers. Only the chosen edge is resolved."""

    def __init__(self, body, seed):
        super().__init__()
        self.setSizeAdjustPolicy(self.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.replace_body(body)
        self.set_value(seed)

    def replace_body(self, body):
        self.body = body
        self.cache = {}
        self.clear()
        self.addItem("Choose edge", "")
        if body is None:
            return
        for i, edge in enumerate(body.Edges, 1):
            if isinstance(edge.Curve, (Part.Line, Part.Circle)):
                self.addItem(f"{type(edge.Curve).__name__} · Edge{i}", f"Edge{i}")

    def set_value(self, seed):
        if not seed:
            self.setCurrentIndex(0)
            return True
        if self.body is None:
            return False
        selected = edge_by_token(self.body, seed)
        for i, edge in enumerate(self.body.Edges, 1):
            if edge.isSame(selected):
                sub = f"Edge{i}"
                j = self.findData(sub)
                if j >= 0:
                    self.cache[sub] = seed
                    self.setCurrentIndex(j)
                    return True
        return False

    def value(self):
        sub = self.currentData()
        if not sub:
            return ""
        if sub not in self.cache:
            self.cache[sub] = edge_token(self.body, sub)
        return self.cache[sub]


class Walls(QWidget):
    changed = Signal()

    def __init__(self, options, rows, draft, source, add, planes=()):
        super().__init__()
        self.draft = draft
        self.source = source
        self.planes = planes
        self.stationary = {}
        self.show_stationary = False
        self.rows = []
        self.columns = ("angle", "opposite_angle") if draft else ("thickness",)
        self.both = False
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.outer.setSpacing(4)
        self.menu = combo([])
        self.group = combo([("", "New set")])
        self.group.setAccessibleName("Add next wall to set")
        self.groups = {}
        self.outer.addWidget(row(QLabel("Add to"), self.group))
        add_button = button("+", lambda: add(self.menu.currentData()))
        add_button.setFixedWidth(35)
        self.outer.addWidget(row(self.menu, add_button))
        self.replace_options(options, rows)

    def replace_options(self, options, rows=()):
        self.options = dict(options)
        self.menu.clear()
        for key, title in options:
            self.menu.addItem(title, key)
        self.set_value(rows)

    def show_both(self, both):
        if self.draft:
            self.both = both
            for _, boxes, _ in self.rows:
                boxes["opposite_angle"].setVisible(both)

    def show_planes(self, enabled):
        self.show_stationary = enabled
        for box in self.stationary.values():
            box.setVisible(enabled)

    def _set_choices(self):
        current = self.group.currentData()
        self.group.clear()
        self.group.addItem("New set", "")
        groups = list(dict.fromkeys(self.groups.values()))
        for i, root in enumerate(groups, 1):
            faces = [self.options.get(key, key).split(" · ")[0] for key in self.groups
                     if self.groups[key] == root]
            self.group.addItem(f"Set {i}  ·  " + ", ".join(faces), root)
        self.group.setCurrentIndex(max(self.group.findData(current), 0))
        for face, fields, strip in self.rows:
            index = groups.index(self.groups[face]) + 1
            strip.findChild(QLabel).setText(f"{index}  {self.options.get(face, face)}")

    def _linked(self, face, column, text):
        if face not in self.groups or self.signalsBlocked():
            return
        # Keep field-to-callout signals live. Only suppress recursive set updates.
        with QSignalBlocker(self):
            for key, fields, _ in self.rows:
                if key != face and self.groups[key] == self.groups[face]:
                    fields[column].setText(text)
        self.changed.emit()

    def _add(self, record):
        face = record["face"]
        self.groups[face] = record.get("set_owner", face)
        title = QLabel(self.options.get(face, "Missing"))
        title.setToolTip(self.options.get(face, "Reselect this wall"))
        title.setMinimumWidth(42)
        boxes = {}
        for key in self.columns:
            field = QLineEdit(str(record.get(key, record.get("angle", ""))))
            field.setMinimumWidth(42)
            field.setAccessibleName(key.replace("_", " ") + " on " + title.text())
            attach(field, "angle" if self.draft else "length", self.source)
            field.textChanged.connect(lambda text, k=key: self._linked(face, k, text))
            # Do not show an unparented edit as a transient top-level window.
            if key == "opposite_angle" and not self.both:
                field.hide()
            boxes[key] = field
        remove = button("×", lambda: self.remove(face))
        remove.setToolTip("Use default for this face")
        remove.setFixedWidth(29)
        strip = row(title, *boxes.values(), remove)
        if self.draft:
            plane = combo([("", "Use main stationary plane"), *self.planes],
                          record.get("stationary_plane", ""))
            plane.setAccessibleName("Stationary plane on " + title.text())
            plane.currentIndexChanged.connect(lambda *_: self.changed.emit())
            self.stationary[face] = plane
            wrapper = QWidget()
            stack = QVBoxLayout(wrapper)
            stack.setContentsMargins(0, 0, 0, 0)
            stack.setSpacing(1)
            stack.addWidget(strip)
            stack.addWidget(plane)
            plane.setVisible(self.show_stationary)
            strip = wrapper
        self.rows.append((face, boxes, strip))
        self.outer.addWidget(strip)

    def remove(self, key):
        for i, (face, _, strip) in enumerate(self.rows):
            if face == key:
                del self.rows[i]
                self.groups.pop(face)
                self.stationary.pop(face, None)
                rest = [k for k, root in self.groups.items() if root == face]
                for k in rest:
                    self.groups[k] = rest[0]
                self._set_choices()
                strip.hide()
                strip.deleteLater()
                self.changed.emit()
                return

    def add(self, record):
        key = record["face"]
        if key not in self.options:
            raise ValueError("Choose a planar or cylindrical wall")
        if len(self.rows) >= MAX_OVERRIDES:
            raise ValueError(f"Choose up to {MAX_OVERRIDES} local walls")
        if any(f == key for f, _, _ in self.rows):
            raise ValueError("This wall already has a local value")
        owner = self.group.currentData()
        if owner:
            fields = next(fields for face, fields, _ in self.rows if face == owner)
            record = dict(record, set_owner=owner, **{k: f.text() for k, f in fields.items()})
        self._add(record)
        self._set_choices()
        self.changed.emit()
        edit = self.rows[-1][1][self.columns[0]]
        edit.setFocus()
        edit.selectAll()

    def value(self):
        return [
            dict(
                face=key,
                **({"stationary_plane": self.stationary[key].currentData()}
                   if self.show_stationary and self.stationary[key].currentData() else {}),
                **({"set_owner": self.groups[key]}
                   if list(self.groups.values()).count(self.groups[key]) > 1 else {}),
                **{
                    name: field.text()
                    for name, field in fields.items()
                    if name != "opposite_angle" or self.both
                },
            )
            for key, fields, _ in self.rows
        ]

    def set_value(self, records):
        if len(records) > MAX_OVERRIDES or len({r["face"] for r in records}) != len(records):
            return False
        for _, _, strip in self.rows:
            strip.hide()
            strip.deleteLater()
        self.rows = []
        self.groups = {}
        self.stationary.clear()
        for record in records:
            self._add(record)
        self._set_choices()
        self.changed.emit()
        return True

    def applied(self):
        for _, fields, _ in self.rows:
            for key, field in fields.items():
                if key != "opposite_angle" or self.both:
                    field.setText(reference(field.text()))
