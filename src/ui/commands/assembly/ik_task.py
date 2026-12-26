"""Position a driven hinge chain by its tool centre in Work Part coordinates."""

from math import atan2, degrees, hypot, isfinite, radians

from PySide6.QtCore import QSignalBlocker, QTimer, Qt
from PySide6.QtWidgets import QCheckBox, QGridLayout, QLabel, QLineEdit, QSizePolicy, QWidget

from assembly.kinematics import tool_ik
from core.frames import ABS, Frame, add
from core.units import Quantities
from ui.editor import button, label, row
from ui.parameters.placement import PlacementControls
from ui.commands.applications.structure_tasks import _distinct
from ui.task import Task
from ui.viewport.triad import ORIGIN, Triad


_XYZ = ("x", "y", "z")
_RPY = ("roll", "pitch", "yaw")
_TCP = ("tcp_x", "tcp_y", "tcp_z")


def _angles(frame):
    """Invert Frame.offset's fixed X, Y, Z rotations, choosing zero yaw at a pole."""
    horizontal = hypot(frame.x[0], frame.x[1])
    pitch = atan2(-frame.x[2], horizontal)
    if horizontal < 1e-10:
        roll, yaw = atan2(-frame.z[1], frame.y[1]), 0.0
    else:
        roll = atan2(frame.y[2], frame.z[2])
        yaw = atan2(frame.x[1], frame.x[0])
    return tuple(map(degrees, (roll, pitch, yaw)))


def _format(value):
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


class _Translation:
    """Adapt the existing view triad to an absolute XYZ target in mm."""

    units = "mm"
    entry = None
    snap_target = PlacementControls.snap_target

    def __init__(self, editor):
        self.editor = editor
        self.snap = QCheckBox("Snap to point")
        self.snap.setToolTip("Snap the centre grip to visible points. Hold Ctrl to bypass.")
        self.triad = Triad(self, rotations=False)

    def bind(self, xyz):
        self.triad.bind(Frame(xyz), self.editor.value("tip"))
        view = self.editor.window.view
        view.triad = self.triad
        view.update()

    def begin(self, key):
        self.key = key

    def set_values(self, values):
        delta = values if self.key == ORIGIN else [
            values[0] if k == self.key else 0 for k in "XYZ"
        ]
        point = add(self.triad.initial.o, delta)
        self.editor._write(_XYZ, point)
        self.bind(point)
        self.editor._schedule()

    def readout(self):
        return ", ".join(f"{v:.3f}" for v in self.triad.frame.o) + " mm"

    def focus_value(self, clicked):
        if clicked:
            field = "x" if self.key == ORIGIN else self.key.lower()
            edit = self.editor.fields[field]
            if not self.editor.isVisible():
                self.editor.window.command_host.recover()
            self.editor.scroll.ensureWidgetVisible(edit)
            edit.window().activateWindow()
            edit.setFocus()
            edit.selectAll()
        else:
            self.editor.refresh()


class InverseKinematics(Task):
    """One disposable solver plan per preview, committed by Task on Apply or OK."""

    def __init__(self, window, uid=""):
        super().__init__(window, "inverse_kinematics", title="Inverse Kinematics")
        self.setFixedWidth(384)
        self.solution = self.chain = self._cache = None
        self._chain_key = None
        self._exact = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(180)
        self._timer.timeout.connect(self.refresh)
        # Coordinates on this panel always use mm, even in an inch document.
        self._numbers = Quantities("mm", {})
        part = self.d.design[self.d.target]
        self._names = {m["id"]: m["name"] for m in part["mates"]}
        hinges = [m for m in part["mates"] if m["kind"] == "Hinge" and
                  not m.get("suppressed") and m.get("motion", {}).get("kind") == "Driver"]
        tips = {m["moving"] for m in hinges} - {m["reference"] for m in hinges}
        candidates = []
        self._reason = "Select a Work Part with a chain of driven hinge constraints."
        for c in part["components"]:
            cid = c["id"]
            if cid in tips and cid in self.d.active.poses:
                try:
                    chain = tool_ik.inspect_chain(self.d, cid)
                except (ValueError, RuntimeError) as exc:
                    self._reason = str(exc)
                else:
                    candidates.append((cid, c["name"], chain))
        candidates.sort(key=lambda item: -len(item[2].joints))
        choices = list(_distinct([(cid, name) for cid, name, _ in candidates]))
        selected = uid or window.selected_id()
        if selected not in dict(choices):
            selected = choices[0][0] if choices else ""
        self.field("tip", selected, choices or [("", "No eligible link")], text="Tool link")
        mode = self.field("position_only", False, text="Position only")
        mode.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        mode.setToolTip("Allow the solver to change orientation while reaching the target.")
        self._coordinates(_XYZ, "Target in Work Part · mm", ("X", "Y", "Z"))
        self.orientation = self._coordinates(_RPY, "Fixed XYZ · degrees", ("Roll", "Pitch", "Yaw"))
        self._coordinates(_TCP, "TCP offset in tool link · mm", ("X", "Y", "Z"))
        self.grip = _Translation(self)
        self.revert = button("Use current pose", self.use_current)
        self.revert.setToolTip("Read the committed pose with the entered local tool offset.")
        self.form.addRow(row(self.revert, self.grip.snap))
        self.joints = QWidget()
        self.joints.setAccessibleName("Joint angles and limits in degrees")
        self.grid = QGridLayout(self.joints)
        self.grid.setContentsMargins(2, 3, 2, 3)
        self.grid.setVerticalSpacing(2)
        self.grid.setHorizontalSpacing(10)
        self.grid.setColumnStretch(0, 1)
        for col, text in enumerate(("Joint", "Angle °", "Limits °")):
            caption = self._caption(text)
            if col:
                caption.setAlignment(Qt.AlignRight)
            self.grid.addWidget(caption, 0, col)
        self.form.addRow(self.joints)
        self._cells = []
        self.actual = label("")
        self.actual.setAccessibleName("Solved tool centre in Work Part")
        self.form.addRow(self.actual)
        self.scroll.setAccessibleName("Inverse kinematics inputs and solution")
        if selected:
            self.chain = next(chain for cid, _, chain in candidates if cid == selected)
            self._chain_key = self.epoch, selected, ABS
            self._show_angles(self.chain.angles)
            self.actual.setText("Current tool centre")
        else:
            self.scroll.setEnabled(False)

    @staticmethod
    def _caption(text):
        heading = QLabel(text)
        heading.setStyleSheet("font-weight:600; color:#066882;")
        return heading

    def _coordinates(self, keys, title, captions):
        group = QWidget()
        grid = QGridLayout(group)
        grid.setContentsMargins(0, 1, 0, 2)
        grid.setHorizontalSpacing(3)
        grid.setVerticalSpacing(1)
        grid.addWidget(self._caption(title), 0, 0, 1, 6)
        for col, (key, caption) in enumerate(zip(keys, captions)):
            edit = QLineEdit("0")
            edit.setObjectName("field_" + key)
            edit.setAccessibleName(title + " " + caption)
            edit.setAlignment(Qt.AlignRight)
            edit.setMinimumWidth(50)
            edit.setToolTip("Enter degrees or an angle with units" if keys == _RPY
                            else "Enter millimetres or a length with units")
            edit.textChanged.connect(self._schedule)
            edit.returnPressed.connect(self.refresh)
            self.fields[key] = self.rows[key] = edit
            self.initial[key] = 0
            name = QLabel(caption)
            name.setBuddy(edit)
            grid.addWidget(name, 1, 2 * col)
            grid.addWidget(edit, 1, 2 * col + 1)
            grid.setColumnStretch(2 * col + 1, 1)
        self.form.addRow(group)
        return group

    def _read(self, keys):
        values = []
        for key in keys:
            # A compact displayed value must not round untouched axes on a later edit.
            if key in self._exact and self.fields[key].text() == _format(self._exact[key]):
                values.append(radians(self._exact[key]) if keys == _RPY else self._exact[key])
                continue
            try:
                values.append(self._numbers.read(self.value(key), "angle" if keys == _RPY else "length"))
            except ValueError as exc:
                raise ValueError(f"{self.fields[key].accessibleName()} — {exc}") from exc
        return tuple(values)

    def _write(self, keys, values):
        for key, value in zip(keys, values):
            edit = self.fields[key]
            self._exact[key] = value
            with QSignalBlocker(edit):
                edit.setText(_format(value))

    def start(self):
        self.building = False
        self.use_current()

    def set_value(self, key, value):
        changed = super().set_value(key, value)
        if changed and self._timer.isActive():
            self.refresh()
        return changed

    def input_changed(self, *_):
        if not self.building:
            if self.value("tip") != getattr(self, "_tip", None):
                self.use_current()
            else:
                self.refresh()

    def take(self, uid):
        path = uid.partition("@")[0]
        parent, _, cid = path.rpartition("/")
        if not cid or parent != self.d.work or not self.set_value("tip", cid):
            self.window.prompt.setText("Choose a terminal driven link of this Work Part.")

    def set_target(self, frame, position_only=None):
        """Set a Work Part target and evaluate once, without intermediate solves."""
        self._timer.stop()
        if position_only is not None:
            with QSignalBlocker(self.fields["position_only"]):
                self.set_value("position_only", position_only)
        self._write(_XYZ, frame.o)
        self._write(_RPY, _angles(frame))
        self.refresh()

    def _inspect(self):
        if not self.value("tip"):
            raise ValueError(self._reason)
        if self.d is not self.window.doc or self.epoch != (self.d.owner, self.d.revision, self.d.work):
            raise ValueError("The Work Part changed. Reopen Inverse Kinematics.")
        self.tool = Frame(self._read(_TCP))
        key = self.epoch, self.value("tip"), self.tool
        if key != self._chain_key:
            self.chain = tool_ik.inspect_chain(self.d, self.value("tip"), tool=self.tool)
            self._chain_key = key
        return self.chain

    def use_current(self):
        self._tip = self.value("tip")
        self._timer.stop()
        try:
            self.set_target(self._inspect().current)
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self.invalid(exc)

    def _schedule(self, *_):
        if self.building:
            return
        self.applied = False
        self.change = self.solution = None
        self.ok.setEnabled(False)
        self.apply.setEnabled(False)
        self.joints.setEnabled(False)
        self.actual.clear()
        self.feedback.setText("Updating target…")
        self.feedback.setStyleSheet("")
        self._timer.start()

    def advance_selection(self):
        if self._timer.isActive():
            self.refresh()
        return False

    def refresh(self):
        self._timer.stop()
        if self.building:
            return
        self.applied = False
        self.orientation.setEnabled(not self.value("position_only"))
        super().refresh()

    def prepare(self):
        chain = self._inspect()
        xyz = self._read(_XYZ)
        free = self.value("position_only")
        target = (Frame(xyz, chain.current.x, chain.current.y, chain.current.z)
                  if free else ABS.offset(xyz, self._read(_RPY)))
        key = (self.epoch, self.value("tip"), self.tool, target, free)
        if self._cache is None or key != self._cache[0]:
            solved = tool_ik.solve_tip(self.d, self.value("tip"), target,
                                       tool=self.tool, position_only=free)
            if not (0 <= solved.error_mm <= 0.01 and (free or 0 <= solved.error_deg <= 0.001)):
                raise ValueError("Target outside tolerance. Adjust the target or tool offset.")
            self._cache = key, solved
        self.solution = self._cache[1]
        return self.solution.plan

    def _show_angles(self, angles):
        while len(self._cells) < len(angles):
            cells = [QLabel() for _ in range(3)]
            self._cells.append(cells)
            for col, cell in enumerate(cells):
                cell.setTextFormat(Qt.PlainText)
                if col:
                    cell.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.grid.addWidget(cell, len(self._cells), col)
        for i, cells in enumerate(self._cells):
            for cell in cells:
                cell.setVisible(i < len(angles))
            if i < len(angles):
                joint = self.chain.joints[i]
                cells[0].setText(self._names.get(joint, joint))
                cells[1].setText(f"{angles[i]:.4f}")
                bounds = self.chain.bounds[i]
                cells[2].setText(" … ".join(f"{v:g}" if v is not None and isfinite(v) else "—"
                                           for v in bounds))

    def preview(self, change):
        super().preview(change)
        s = self.solution
        self.grip.bind(s.actual.o)
        self.joints.setEnabled(True)
        self._show_angles(s.angles)
        self.actual.setText("Solved XYZ · mm   " + "   ".join(f"{v:.4f}" for v in s.actual.o))
        self.window.prompt.setText("Drag the tool centre or enter a target in Work Part coordinates.")

    def status(self, change):
        s = self.solution
        error = f"Error   {s.error_mm:.6f} mm"
        if not self.value("position_only"):
            error += f"   {s.error_deg:.6f}°"
        count = "evaluation" if s.iterations == 1 else "evaluations"
        return error + f"   ·   {s.iterations} {count}" + ("\nSingular configuration" if s.singular else "")

    def invalid(self, exc):
        self.solution = None
        self._show_angles(())
        self.actual.clear()
        super().invalid(exc)
        self.window.prompt.setText(str(exc))

    def after_commit(self, uid, close):
        self._cache = None
        path = f"{self.d.work}/{uid}" if self.d.work else uid
        super().after_commit(path, close)
        if not close:
            self.grip.bind(self.solution.actual.o)

    def dispose(self):
        self._timer.stop()
        if self.window.view.triad is self.grip.triad:
            self.window.view.triad = None
        self._cache = self.solution = None
