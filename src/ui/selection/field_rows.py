"""Compact pick labels for existing model references.

The owning command still supplies its acceptable data IDs. A picked ID must
match a current choice in the requested row. Never search a different field.
"""
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton,
)

from core.features import reference_type
from core.topology import kind_of
from .intent_bar import SelectRow
from .pick_controls import add_controls, recolor, symbol
from .selections import ObjectList


# These rows can be empty in a new part. Their declared type remains useful
# while a model has no candidates. Numeric modes are never inferred from text.
CURVES = {"section", "sections", "guide", "guides", "profile", "path", "source",
          "second", "chain_guide", "chain_section"}
BODIES = {"tool", "target", "tools", "targets", "base", "companions"}
FACES = {"face", "face2"}
SPECIAL = {"section_keys", "guide_keys", "edges", "more_edges", "supports", "faces"}


def _data(box):
    if isinstance(box, ObjectList):
        return box.options
    return tuple(box.itemData(i) for i in range(box.count()))


def _types(panel, key, box):
    """Use model membership and the command's IDs, never translated captions."""
    if key in SPECIAL or not isinstance(box, (QComboBox, ObjectList)):
        return ()
    if key in FACES:
        from ui.part import DUAL_FACE, FACE_OPS
        supported = panel.kind in (DUAL_FACE if key == "face2" else FACE_OPS)
        return ("face",) if supported else ()
    model = panel.d.active
    result = set()
    other = False
    for uid in _data(box):
        if not uid:
            continue
        if not isinstance(uid, str):
            return ()
        shape = model.shapes.get(uid)
        if shape is not None:
            if shape.Solids:
                result.add("solid")
            elif shape.Faces:
                result.add("sheet")
            elif shape.Edges:
                result.add("curve")
            else:
                result.add("point")
        elif uid in model.frames:
            kind = reference_type(panel.d.reference_nodes, uid) or kind_of(uid)
            result.add(kind)
            if kind == "plane" and uid.partition(".")[0] in model.shapes:
                result.add("face")
        else:
            other = True
    if not result and not other:
        if key in CURVES:
            result.add("curve")
        elif key in BODIES:
            result.update(("solid", "sheet"))
    if not result:
        return ()
    if result & {"solid", "sheet"}:
        result.update(("body", "feature"))
    if "curve" in result:
        result.add("feature")
    return tuple(sorted(result))


class FieldRow(QFrame):
    """Occupies the existing form label cell, retaining the value and tab order."""
    def __init__(self, controls, key, title, kinds):
        super().__init__()
        self.controls = controls
        self.panel = panel = controls.panel
        self.key = key
        self.kinds = kinds
        self.setObjectName("reference_" + key)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        value = panel.fields[key]
        self.ordered_box = value if isinstance(value, ObjectList) else None
        self.box = None if self.ordered_box else value
        self.pick = QToolButton()
        self.pick.setObjectName("pick_" + key)
        self.pick.setFocusPolicy(Qt.TabFocus)
        self.pick.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.pick.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.pick.setIconSize(QSize(14, 14))
        self.pick.setCheckable(True)
        self.pick.setMinimumHeight(23)
        self.pick.setStyleSheet("""
            QToolButton {background:#edf2f5; color:#19384c; border:0; padding:1px 3px;}
            QToolButton:checked {background:#ffda59; color:#172630;}
            QToolButton:hover, QToolButton:focus {border:1px solid #077497;}
        """)
        self.pick.clicked.connect(self.arm_row)
        self.pick.setMaximumWidth(210 if self.ordered_box is not None else 135)
        if self.ordered_box is not None:
            self.pick.setMinimumWidth(178)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        layout.addWidget(self.pick, 1)
        add_controls(self, layout)
        self.setText(title)
        if self.box is not None:
            self.box.currentIndexChanged.connect(self.sync)
            for idx in range(self.box.count()):
                ref = self.box.itemData(idx)
                if isinstance(ref, str) and ref.startswith("ABS."):
                    self.box.setItemData(idx, self.box.itemText(idx), Qt.ToolTipRole)
                    self.box.setItemText(idx, ref.replace(".", " · ", 1))
        else:
            self.ordered_box.changed.connect(self.sync)

    def setText(self, title):
        self.title = title
        self.pick.setAccessibleName("Select " + title)
        self.more.setAccessibleName("Selection Options · " + title)
        self.target.setAccessibleName("Select " + title + " in graphics window")
        self.sync()

    def text(self):
        return self.title

    def arm_row(self):
        self.controls.arm(self.key)

    @property
    def complete(self):
        return bool(self.panel.value(self.key))

    def sync(self):
        if self.ordered_box is not None:
            count = len(self.ordered_box.value())
        else:
            count = int(bool(self.box.currentData()))
        self.setEnabled(self.panel.fields[self.key].isEnabled())
        if count:
            self.pick.setIcon(symbol("complete"))
        elif self.panel.change is None:
            self.pick.setIcon(symbol("required"))
        else:
            # A valid preview can deliberately use an automatic direction,
            # the origin or an optional support. No missing-input warning.
            from PySide6.QtGui import QIcon
            self.pick.setIcon(QIcon())
        self.indicated = (bool(count), self.panel.change is not None)
        suffix = f" ({count})" if self.ordered_box is not None else ""
        metrics = self.pick.fontMetrics()
        title = metrics.elidedText(self.title, Qt.ElideRight,
                                   self.pick.maximumWidth() - 30 - metrics.horizontalAdvance(suffix))
        self.pick.setText(title + suffix)
        self.pick.setToolTip(self.pick.accessibleName() + " · " + str(count) + " selected")

    def active(self, on):
        self.pick.setChecked(on)
        recolor(self.target, on)
        pointer = self.panel.window.intent.pointer
        pointer.bind(self) if on else pointer.detach(self)

    def hideEvent(self, event):
        self.panel.window.intent.pointer.detach(self)
        super().hideEvent(event)


class FieldRows:
    """One explicit input at a time, with no effect on unarmed commands."""
    def __init__(self, panel):
        self.panel = panel
        self.w = panel.window
        self.rows = {}
        self.armed = ""
        self.special = set()
        collector = getattr(panel, "collector", None)
        if getattr(collector, "family", None) == "path_input":
            self.special.update(collector.fields)
        existing = {row.key: row for row in panel.findChildren(SelectRow)}
        if collector:
            for key in self.special:
                if key in existing:
                    collector.rows.setdefault(key, existing[key])
        for key, box in panel.fields.items():
            if key in existing or key in getattr(panel, "extent_rows", {}):
                continue
            kinds = self.kinds(key, box)
            if not kinds:
                continue
            form = panel.form._sections.get(box, panel.form)
            old = form.labelForField(box)
            if not isinstance(old, QLabel):
                continue
            step = FieldRow(self, key, old.text(), kinds)
            if isinstance(box, ObjectList):
                form.setRowWrapPolicy(QFormLayout.WrapLongRows)
                box.setMinimumWidth(171)
            item = form.replaceWidget(old, step, Qt.FindDirectChildrenOnly)
            if item is None:
                step.deleteLater()
                continue
            old.hide()
            old.deleteLater()
            del item
            self.rows[key] = step
            if key in self.special:
                collector.rows[key] = step

    def kinds(self, key, box):
        return _types(self.panel, key, box)

    def current(self):
        p = self.panel
        if self.w.editor is not p or p.applied or self.armed != p.active:
            return None
        step = self.rows.get(self.armed)
        if step is None or not step.isEnabled() or not step.isVisibleTo(p):
            return None
        return step

    def update(self):
        p = self.panel
        if self.special and self.w.intent.target is p.collector:
            field = p.collector.field
            if field in self.rows and field in self.special and p.active == field:
                self.armed = "" if p.collector.show_result else field
        row = self.current()
        for step in self.rows.values():
            if (step.isEnabled() != p.fields[step.key].isEnabled()
                    or step.indicated[1] != (p.change is not None)):
                step.sync()
            if step.pick.isChecked() != (step is row):
                step.active(step is row)
        if self.armed and not row:
            self.armed = ""
        if refresh := getattr(p, "point_row_changed", None):
            refresh()

    def arm(self, key):
        p, w = self.panel, self.w
        if w.editor is not p or p.applied or p.epoch != (p.d.owner, p.d.revision, p.d.work):
            w.prompt.setText("Selection source changed. Reopen the command.")
            return
        self.armed = p.active = key
        step = self.rows[key]
        if key in self.special:
            p.collector.arm_list(key)
            p.collector.update()
        else:
            w.intent.detach(p)
            w.display()
            w.view.handle = None
            if key == "face2":
                p.arm_reference()
            elif key == "face":
                p.arm_face()
            else:
                kinds = set(step.kinds) - {"body", "feature"}
                temporary = {kind: set() for kind in kinds}
                if points := getattr(p, "point_row_changed", None):
                    points(temporary=temporary)
                w.filters.restore(temporary)
                w.prompt.setText(step.pick.accessibleName() + " in the graphics window or navigator")
        self.update()
        step.active(True)

    def resolve(self, row, uid):
        """A planar support is a named frame. A face of a body is never its axis."""
        p = self.panel
        owner, _, sub = uid.partition(":")
        if "@" in owner or not owner:
            return ""
        if row.key in FACES:
            if owner in p.eligible and sub.startswith("Face") and sub[4:].isdigit():
                shape = p.d.active.shapes.get(owner)
                if shape is not None and 0 < int(sub[4:]) <= len(shape.Faces):
                    return uid
            return ""
        values = row.ordered_box.options if row.ordered_box is not None else None

        def matches(ref):
            return ref in values if values is not None else row.box.findData(ref) >= 0

        if sub.startswith("Face") and "plane" in row.kinds:
            try:
                frame = self.w.face_support(uid)
                if matches(frame):
                    return frame
            except (KeyError, ValueError, IndexError, RuntimeError):
                return ""
        if not sub and matches(owner):
            return owner
        return ""

    def allows(self, uid):
        row = self.current()
        if not row or row.key in self.special:
            return True
        return bool(self.resolve(row, uid))

    def take(self, uid):
        row = self.current()
        if not row or row.key in self.special:
            return False
        p = self.panel
        if p.epoch != (p.d.owner, p.d.revision, p.d.work):
            self.w.prompt.setText("Selection source changed. Reopen the command.")
            return True
        value = self.resolve(row, uid)
        if not value:
            self.w.prompt.setText("Choose a compatible reference for " + row.title)
            return True
        if row.key in FACES:
            return False
        if row.ordered_box is not None:
            if not row.ordered_box.add(value):
                self.w.prompt.setText("Already selected")
            return True
        if row.key == "plane":
            p.support = value
        self.armed = ""
        p.set_value(row.key, value)
        self.update()
        if not getattr(p, "point_row_changed", None):
            p.window.filters.restore(getattr(p, "starting_types", None))
        return True


class NativeRows(FieldRows):
    """Expose the original, command-specific pick state on the reference label."""
    FIELDS = {
        "sketch": {"plane":"plane", "origin":"origin", "horizontal":"horizontal"},
        "pcb_layout": {"plane":"plane"},
        "mold_split": {"plane":"plane", "target":"target", "origin":"origin"},
        "strip_layout": {"plane":"plane", "target":"target"},
        "shell": {"target":"target", "face":"face"},
        "draft": {"target":"target", "face":"face", "edge_seed":"station",
                  "more_edges":"more_edges", "plane":"fixed", "direction":"direction",
                  "origin":"origin", "end_plane":"end_plane"},
    }

    def kinds(self, key, box):
        if key not in self.FIELDS[self.panel.kind]:
            return ()
        if key in ("face", "more_edges") and isinstance(box, ObjectList):
            return ("face",) if key == "face" else ("edge",)
        return super().kinds(key, box)

    def arm(self, key):
        p = self.panel
        if self.w.editor is not p or p.applied or p.epoch != (p.d.owner, p.d.revision, p.d.work):
            self.w.prompt.setText("Selection source changed. Reopen the command.")
            return
        role = self.FIELDS[p.kind][key]
        if getattr(p, "pick_role", getattr(p, "picking", "")) != role:
            p.arm(role)
        self.armed = p.active = key
        step = self.rows[key]
        if key in ("plane", "end_plane", "direction", "origin"):
            self.w.filters.restore({kind: set() for kind in step.kinds})
        self.update()
        step.active(True)

    def current(self):
        p = self.panel
        role = self.FIELDS[p.kind].get(self.armed)
        if not role or role != getattr(p, "pick_role", getattr(p, "picking", "")):
            return None
        return super().current()

    def allows(self, uid):
        step = self.current()
        if step and step.key in ("face", "more_edges"):
            owner, _, detail = uid.partition(":")
            return (owner == self.panel.owner or (step.key == "face" and self.panel.auto_target)) and (
                detail.startswith("Face" if step.key == "face" else "Edge"))
        return super().allows(uid)
