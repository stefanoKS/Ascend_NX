"""Cylindrical joint, with two vector/point pairs and independent coordinate stops."""

from math import degrees, hypot

from PySide6.QtCore import QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit

from assembly import actions
from assembly.components.deform import component_state
from assembly.constraints import cylindrical
from assembly.constraints.constraint_refs import edge_kind, picked, resolve
from assembly.motion import display_frame
from core.design import index
from core.frames import ABS, dot, sub
from core.rigid import compose, relative
from core.units import UNITS
from ui.commands.applications.structure_tasks import _distinct
from ui.parameters.reference_steps import ReferenceStep
from ui.task import Task
from .assembly_tasks import AssemblyReferences, anchor_type


class _Directions:
    """The indicated origins and vectors follow the visible (preview or saved) pose."""

    def __init__(self):
        self.frames = {}

    def move(self, view, pos):
        pass

    def paint(self, view):
        p = view.p
        p.save()
        try:
            for key, frame in self.frames.items():
                first = key == "local"
                p.setPen(QPen(QColor("#0877c4" if first else "#d26810"), 2.4))
                start = view.project(frame.o)
                tip = view.project(frame.point((0, 0, (58 if first else 39) / view.scale)))
                p.drawEllipse(start, 5 if first else 8, 5 if first else 8)
                delta = tip - start
                size = hypot(delta.x(), delta.y())
                if size > 5:
                    direction = delta / size
                    side = QPointF(-direction.y(), direction.x()) * 4
                    p.drawLine(start, tip)
                    p.drawLine(tip, tip - direction * 8 + side)
                    p.drawLine(tip, tip - direction * 8 - side)
                p.drawText(tip + QPointF(7, -7 if first else 15), "1" if first else "2")
        finally:
            p.restore()


class CylindricalTask(AssemblyReferences, Task):
    window_key = "constraint/Cylindrical"
    allow_quick_delay = True

    def __init__(self, window, uid=None):
        super().__init__(window, "constraint", uid, title="Cylindrical")
        self.graph = self.d.design
        self.parent_path, self.parent_key = self.d.work, self.d.target
        part = self.graph[self.parent_key]
        current = index(part["mates"]).get(uid, {})
        if uid and current.get("kind") != "Cylindrical":
            raise ValueError("Select a cylindrical joint to edit")
        self.cs = {c["id"]: c for c in part["components"] if c["id"] in self.d.active.poses}
        self.labels = dict(_distinct([(k, c["name"]) for k, c in self.cs.items()]))
        self.labels[""] = "Work Part"
        self.nodes = self.d.nodes
        for state in self.d.model.parts.values():
            self.nodes.update(state.geometry_datums)
        self.picked_edges = {}
        self.steps = {}
        self.selected = {}
        self.eligibility = {}
        self.directions = _Directions()
        self.previous_overlay = window.view.overlay
        groups = []
        for axis, label, owner in (
            ("local", "Axis on First Object", "moving"),
            ("remote", "Axis on Second Object", "reference"),
        ):
            for key, title in ((axis, "Specify Vector"), (axis + "2", "Specify Point")):
                box = QComboBox(self)
                box.hide()
                self.fields[key] = box
                step = ReferenceStep(key, title, box, self.arm, self.clear_pick, compact=True)
                self.steps[key] = step
                step.pick.setContextMenuPolicy(Qt.CustomContextMenu)
                step.pick.customContextMenuRequested.connect(lambda _, k=key: self.clear_pick(k))
                box.activated.connect(lambda i, k=key: self.choose(k, i))
                self.form.addRow(step)
                if key == axis:
                    groups.append((step, label, True))
                if current and current[owner] in self.labels:
                    self._set(key, current[owner], current.get(key, current[axis]))
        self.reverse = self.field("reverse", current.get("reverse", False), text="Reverse Second Vector")
        self.checks = {}
        for coordinate in cylindrical.COORDINATES:
            title = coordinate.capitalize()
            for suffix, caption in (("", title), ("_minimum", "Lower Limit"), ("_maximum", "Upper Limit")):
                key = coordinate + suffix
                check = QCheckBox(caption)
                check.setObjectName("use_" + key)
                check.setAccessibleName(title + " " + caption if suffix else "Drive " + title)
                check.setChecked(key in current)
                self.checks[key] = check
                self.fields["use_" + key] = check
                value = current.get(key, 0)
                self.initial[key] = value
                box = QLineEdit(str(value))
                box.setObjectName("field_" + key)
                box.setAccessibleName(check.accessibleName())
                box.setToolTip("Enter a value, unit or expression")
                box.setEnabled(check.isChecked())
                self.fields[key] = box
                check.toggled.connect(box.setEnabled)
                check.toggled.connect(self.input_changed)
                box.textChanged.connect(self.input_changed)
                self.form.addRow(check, box)
                if not suffix:
                    groups.append((box, title + " Value", True))
        self.delay = self.field("delay", False, text="Delay Position Update")
        self.delay.setToolTip("Keep the saved component positions visible until Apply or OK.")
        self.name = self.field("name", current.get("name", "Cylindrical"), text="Name")
        self.form.split_sections(groups, self.delay)
        self.feedback.setWordWrap(True)

    def start(self):
        self.window.view.overlay = self.directions
        self.arm("local")
        self.building = False
        if not self.uid:
            candidates = getattr(self, "starting_picks", ())
            if len(candidates) > 4:
                self.invalid("Select at most two vector and point pairs")
                return
            for uid in candidates:
                if self.accepts_pick(uid):
                    self.take(uid)
        self.refresh()

    def arm(self, key):
        self.active = key
        for field, step in self.steps.items():
            step.active(field == key)
        self.scroll.ensureWidgetVisible(self.steps[key])
        if self.window.filter.currentData() not in (*self.selection_types(key), "all", "mixed"):
            self.window.set_filter("all")
        self.window.prompt.setText(self.hint())

    def hint(self):
        if self.active.endswith("2"):
            return "Pick a rim center, point on the axis, or choose Axis Origin from Selection Options."
        return "Pick a cylindrical face, circular rim, straight edge or datum axis."

    def advance_selection(self):
        for key in self.steps:
            if key not in self.selected:
                if key == self.active:
                    return False
                self.arm(key)
                return True
        return False

    def selection_types(self, key):
        return ("point", "edge") if key.endswith("2") else ("face", "edge", "axis")

    def graphics_candidates(self, candidates, pos):
        view = self.window.view
        if view.pick_filter != "all":
            return candidates
        datum = [uid for uid in candidates if uid in view.result.frames]
        edges = view.scene.hits(view, pos, "edge", front_only=True)
        if self.active.endswith("2"):
            return list(dict.fromkeys(edges + datum))
        faces = view.scene.hits(view, pos, "face", front_only=True)
        return list(dict.fromkeys(faces + edges + datum))

    def _state(self, cid):
        return component_state(self.d.active, self.d.model.parts, self.cs[cid]) if cid else self.d.active

    def _check(self, key, cid, ref):
        axis = key.removesuffix("2")
        if not cid and axis == "local":
            raise ValueError("Select the first axis on a moving component")
        other = self.selected.get("remote" if axis == "local" else "local")
        if other and other[0] == cid:
            raise ValueError("Choose different components for the two axes")
        kind = anchor_type(self.nodes, ref)
        if key == axis:
            if kind != "axis":
                raise ValueError("Select a cylindrical face, circular rim, straight edge or datum axis")
            return
        vector = self.selected.get(axis)
        if not vector or vector[0] != cid:
            raise ValueError("Select the vector first, then a center on the same component")
        if ref != vector[1] and kind != "point" and edge_kind(ref) != "Rim axis":
            raise ValueError("Select a point on the axis or a circular rim center")
        state = self._state(cid)
        cylindrical.station(state, resolve(state, vector[1]), ref)

    def _pick(self, uid):
        cid, item, state = self._resolve_pick(uid)
        fid, sep, suffix = item.partition(":")
        ref = picked(state, fid, suffix, "Cylindrical") if sep else item
        if not sep and ref not in state.frames:
            raise ValueError(self.hint())
        if self.active.endswith("2") and sep and edge_kind(ref) != "Rim axis":
            raise ValueError("Select a circular rim center or a point on the axis")
        self._check(self.active, cid, ref)
        return cid, ref

    def accepts_pick(self, uid):
        key = self.active, uid
        if key not in self.eligibility:
            try:
                self._pick(uid)
                self.eligibility[key] = True
            except (KeyError, ValueError, RuntimeError, ArithmeticError):
                self.eligibility[key] = False
        return self.eligibility[key]

    def take(self, uid):
        try:
            self.assign(self.active, *self._pick(uid))
        except (KeyError, ValueError, RuntimeError, ArithmeticError) as exc:
            self.invalid(exc)

    def load_references(self, key):
        box = self.fields[key]
        previous = self.selected.get(key)
        with QSignalBlocker(box):
            box.clear()
            box.addItem("Clear selection", "")
            vector = self.selected.get(key.removesuffix("2"))
            for cid, label in self.labels.items():
                if key.endswith("2"):
                    if not vector or vector[0] != cid:
                        continue
                    box.addItem(label + " · Axis Origin", "@".join(vector))
                for ref, name in self.anchors(cid):
                    if key.endswith("2") and vector[1] == ref:
                        continue
                    try:
                        self._check(key, cid, ref)
                    except (KeyError, ValueError, RuntimeError, ArithmeticError):
                        continue
                    box.addItem(label + " · " + name, cid + "@" + ref)
            box.setCurrentIndex(box.findData("@".join(previous)) if previous else 0)
        self.steps[key].sync()

    def choose(self, key, index):
        data = self.fields[key].itemData(index)
        if not data:
            self.clear_pick(key)
            return
        cid, _, ref = data.partition("@")
        try:
            self._check(key, cid, ref)
            self.assign(key, cid, ref)
        except (KeyError, ValueError, RuntimeError, ArithmeticError) as exc:
            self.load_references(key)
            self.invalid(exc)

    def _set(self, key, cid, ref):
        if edge_kind(ref):
            self.picked_edges.setdefault(cid, set()).add(ref)
        self.selected[key] = (cid, ref)
        box = self.fields[key]
        tag = cid + "@" + ref
        if box.findData(tag) < 0:
            label = edge_kind(ref) or ref
            if key.endswith("2") and self.selected.get(key[:-1]) == (cid, ref):
                label = "Axis Origin"
            box.addItem(self.labels[cid] + " · " + label, tag)
        box.setCurrentIndex(box.findData(tag))
        self.steps[key].sync()

    def _remove(self, key):
        self.selected.pop(key, None)
        self.fields[key].clear()
        self.steps[key].sync()

    def clear_pick(self, key):
        self._remove(key)
        if key + "2" in self.steps:
            self._remove(key + "2")
        self.eligibility.clear()
        self.arm(key)
        self.input_changed()

    def assign(self, key, cid, ref):
        if key + "2" in self.steps and self.selected.get(key) != (cid, ref):
            self._remove(key + "2")
        self._set(key, cid, ref)
        self.eligibility.clear()
        self.advance_selection()
        self.input_changed()

    def prepare(self):
        moving, local = self.selected["local"]
        reference, remote = self.selected["remote"]
        options = {key: self.value(key) for key, check in self.checks.items() if check.isChecked()}
        for key in ("local2", "remote2"):
            if self.selected[key] != self.selected[key[:-1]]:
                options[key] = self.selected[key][1]
        return actions.constrain(
            self.d, "Cylindrical", moving, reference, local, remote,
            uid=self.uid, name=self.name.text().strip() or "Cylindrical",
            reverse=self.reverse.isChecked(), **options,
        )

    def _frames(self, model, *, displayed=False):
        frames = {}
        for key in ("local", "remote"):
            if key not in self.selected:
                continue
            cid, ref = self.selected[key]
            state = self._state(cid)
            vector = resolve(state, ref)
            center = self.selected.get(key + "2", ("", None))[1]
            frame = cylindrical.station(state, vector, center)
            if key == "remote" and self.reverse.isChecked():
                frame = frame.reversed()
            placement = model.parts[self.parent_key].poses[cid] if cid else ABS
            if displayed:
                path = "/".join(filter(None, (self.parent_path, cid)))
                position = display_frame(model, self.parent_path, path)
                placement = relative(model.world[self.parent_path], position)
            frames[key] = compose(placement, frame)
        return frames

    def refresh(self):
        if self.building:
            return
        if self.selected.keys() != self.steps.keys():
            self.change = None
            self.ok.setEnabled(False)
            self.apply.setEnabled(False)
            self.feedback.setStyleSheet("")
            self.feedback.setText(self.hint())
            self.window.display()
        else:
            super().refresh()
        visible = self.change.model if self.change and not self.delay.isChecked() else self.d.model
        try:
            self.directions.frames = self._frames(visible, displayed=True)
        except (KeyError, ValueError, RuntimeError):
            self.directions.frames = {}
        self.window.view.update()

    def preview(self, change):
        self.window.display(None if self.delay.isChecked() else change)

    def status(self, change):
        frames = self._frames(change.model)
        a, b = frames["local"], frames["remote"]
        distance = dot(sub(a.o, b.o), b.z) / UNITS[self.d.units][0]
        angle = degrees(cylindrical.clocking(a, b))
        remaining = change.model.parts[self.parent_key].freedom[self.selected["local"][0]]
        return f"{distance:.6g} {self.d.units} · {angle:.6g}° · {remaining} remaining degrees of freedom"

    def after_commit(self, uid, close):
        super().after_commit(uid, close)
        if close:
            return
        self.graph = self.d.design
        if self.uid:
            self.directions.frames = self._frames(self.d.model, displayed=True)
            return
        self.eligibility.clear()
        for key in self.steps:
            self._remove(key)
        self.applied = False
        self.arm("local")
        self.refresh()

    def dispose(self):
        if self.window.view.overlay is self.directions:
            self.window.view.overlay = self.previous_overlay
