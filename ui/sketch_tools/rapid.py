"""Dimension the picked geometry and place its label without leaving the view."""

from PySide6.QtCore import QEvent, QPointF, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QLineEdit, QToolButton, QLabel

from core.units import UNITS
from sketching.constraints import DIMENSIONS, accepts
from sketching.geometry import anchors, item, measure, point, refs, segment
from ui.editor import combo
from .grips import candidates
from .live import CanvasBar, ENTER, ESC, bind_edit, set_kind
from .rules import title

ROUND = ("diameter", "radius")


def equivalent(text, kind):
    """Write the requested diameter or radius while keeping expression units."""
    return f"({text}) " + ("* 2" if kind == "diameter" else "/ 2")


class Rapid(CanvasBar):
    def __init__(self, t):
        super().__init__(t)
        self.active = False
        self.mode = combo([("auto", "Automatic"), *((k, title(k)) for k in DIMENSIONS)])
        self.mode.setFixedWidth(137)
        self.mode.setToolTip("F6 cycles the dimension types available for the selected geometry.")
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.detected = QLabel()
        self.options = combo([])
        self.options.setFixedWidth(102)
        self.options.activated.connect(self.choose_option)
        self.value = QLineEdit()
        self.trial = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(125)
        self.timer.timeout.connect(self.preview_value)
        self.value.textEdited.connect(lambda _: self.timer.start())
        self.value.setFixedWidth(150)
        bind_edit(self.value, t.quantities)
        self.value.setAccessibleName("Rapid dimension value")
        self.value.setPlaceholderText("Expression")
        self.reference = QCheckBox("Reference")
        self.reference.toggled.connect(self.enabled)
        self.release = QCheckBox()
        self.release.setToolTip(
            "Suppress just this inferred alignment when accepting the angle. Resume it in Relations."
        )
        self.release.toggled.connect(self.preview_value)
        self.apply = QToolButton()
        self.apply.setText("Place")
        self.apply.setToolTip("Press Enter to accept or click in the view to place the label")
        self.apply.clicked.connect(self.accept)
        self.clear = QToolButton()
        self.clear.setText("Reset")
        self.clear.clicked.connect(self.reset)
        self.done = QToolButton()
        self.done.setText("Done")
        self.done.clicked.connect(self.end)
        for control in (
            self.mode,
            self.options,
            self.detected,
            self.value,
            self.release,
            self.reference,
            self.apply,
            self.clear,
            self.done,
        ):
            self.row.addWidget(control)
            control.installEventFilter(self)

    def groups(self):
        return (
            (self.mode, self.options),
            (self.detected, self.value),
            (self.release, self.reference),
            (self.apply, self.clear, self.done),
        )

    def begin(self):
        t = self.task
        if t.clicks:
            t.feedback.setText("Place the current point or use Back before dimensioning.")
            return
        if t.drawing and t.elements:
            t._load(len(t.elements) - 1)
        t.arm("")
        t.rules.arm(None)
        self.active = True
        self.previous_message = t.feedback.text()
        t.apply.setEnabled(False)
        t.ok.setEnabled(False)
        t.live.visible_stage()
        self.show()
        self.reset()

    def reset(self):
        self.restore()
        self.selected = []
        self.options.hide()
        self.kind = None
        self.keys = []
        self.record = None
        self.pending = {}
        self.binding = None
        self.alignment = None
        self.release.hide()
        self.cursor = None
        self.value.clear()
        self.detected.setText("Pick geometry" if self.task.elements else "Draw geometry first")
        self.task.window.prompt.setText(
            "Pick a curve, a side or two points. Select a second line for an angle."
        )
        self.enabled()
        self.position()
        self.view.setFocus()
        self.view.update()

    def end(self):
        if self.active:
            self.restore()
            self.active = False
            self.hide()
            self.view.setFocus()
            self.task.live.visible_stage()
            self.task.sync_actions()
            self.task.prompt()

    def enabled(self):
        if self.active and self.reference.isChecked():
            self.restore()
        self.value.setEnabled(bool(self.kind) and not self.reference.isChecked())
        self.release.setVisible(self.alignment is not None and not self.reference.isChecked())
        self.apply.setEnabled(bool(self.kind))
        if self.active:
            self.position()

    def mode_changed(self):
        if self.active:
            if self.kind:
                self.pending[self.kind, tuple(self.keys)] = self.value.text()
            try:
                self.propose()
            except ValueError:
                self.reset()

    def alternatives(self):
        if self.kind in ROUND:
            return ROUND
        if self.kind in ("distance", "distance_x", "distance_y"):
            return ("distance", "distance_x", "distance_y")
        if self.kind in ("length", "angle") and len(self.keys) == 1:
            return ("length", "angle")
        return ()

    def align(self, kind, keys):
        self.alignment = None
        with QSignalBlocker(self.release):
            self.release.setChecked(False)
        if kind == "angle":
            matches = [
                i
                for i, r in enumerate(self.task.relations)
                if r.get("inferred")
                and not r.get("suppressed")
                and r["type"] in ("horizontal", "vertical", "parallel", "perpendicular")
                and r["refs"][0] == keys[-1]
            ]
            if len(matches) == 1:
                self.alignment = matches[0]
                self.release.setText("Release R" + str(self.alignment + 1))

    def suppress_alignment(self, relations):
        if (
            self.alignment is not None
            and self.release.isChecked()
            and not self.reference.isChecked()
        ):
            relations[self.alignment]["suppressed"] = True

    def direct(self, pos):
        """Double-click offers a driver, retaining the existing radius convention."""
        hits = candidates(
            self.task,
            pos,
            lambda key, types: any(r in types for r in ("point", "segment", "round")),
        )
        if not hits:
            return False
        self.mode.setCurrentIndex(self.mode.findData("auto"))
        self.reference.setChecked(False)
        self.begin()
        self.pick(pos)
        return True

    def _allows(self, key, roles):
        if key in self.selected:
            return False
        mode = self.mode.currentData()
        if mode == "auto":
            if not self.selected:
                return any(r in roles for r in ("point", "round", "segment"))
            if len(self.selected) > 1:
                return False
            first = refs(self.task.elements)[self.selected[0]]
            return ("point" in first or "segment" in first) and (
                "point" in roles or "segment" in roles
            )
        spec = DIMENSIONS[mode]
        return len(self.selected) < len(spec) and accepts(roles, spec[len(self.selected)])

    def pick(self, pos):
        hits = candidates(self.task, pos, self._allows)
        if not hits:
            if self.kind:
                self.accept(pos=pos)
            else:
                self.task.feedback.setText("Pick compatible geometry for the selected dimension.")
            return
        hits.sort(key=lambda h: (h[1], h[0]))
        gap, priority, first = hits[0]
        tied = [k for distance, rank, k in hits if rank == priority and distance - gap < 0.5]
        if len(tied) > 1:
            self.options.clear()
            self.options.addItem("Select…", "")
            for key in tied:
                self.options.addItem(key, key)
            self.options.show()
            self.position()
            self.task.feedback.setText(
                "Several references overlap. Choose the intended one by name."
            )
            return
        self.choose(first)

    def choose_option(self, *_):
        if self.options.currentData():
            self.choose(self.options.currentData())

    def choose(self, key):
        self.options.hide()
        self.selected.append(key)
        try:
            self.propose()
        except (ValueError, IndexError, KeyError) as exc:
            self.selected.pop()
            self.task.feedback.setText(str(exc))
        self.view.update()

    def proposal(self, local):
        keys = self.selected[:]
        if not keys:
            return None, []
        mode = self.mode.currentData()
        roles = refs(local)
        if mode != "auto":
            spec = DIMENSIONS[mode]
            if len(keys) > len(spec) or any(
                not accepts(roles[k], role) for k, role in zip(keys, spec)
            ):
                raise ValueError("Select geometry for this dimension type")
            return (mode if len(keys) >= len(spec) - int(mode == "angle") else None), keys
        key = keys[0]
        if len(keys) == 2:
            if all("point" in roles[k] for k in keys):
                return "distance", keys
            if all("segment" in roles[k] for k in keys):
                return "angle", keys
            if not any("segment" in roles[k] for k in keys):
                raise ValueError("Select points or line segments")
            return "normal_distance", sorted(keys, key=lambda k: "point" not in roles[k])
        if "point" in roles[key]:
            return None, keys
        k = item(local, key)["type"]
        if k == "rectangle":
            return ("width" if key.endswith((".s1", ".s3")) else "height"), [key.partition(".")[0]]
        if "segment" in roles[key]:
            return "length", keys
        for r in self.task.dimensions:
            if (
                r["type"] in ("radius", "diameter")
                and r["refs"] == keys
                and not r.get("reference")
                and not r.get("suppressed")
            ):
                return r["type"], keys
        return ("diameter" if k == "circle" else "radius"), keys

    def propose(self):
        self.restore()
        local = self.task.rules.local()
        kind, keys = self.proposal(local)
        self.binding = None
        self.align(kind, keys)
        if not kind:
            self.kind = None
            self.detected.setText("Next pick" if keys else "Pick geometry")
            self.value.clear()
            self.enabled()
            self.position()
            return
        number = (
            measure(local, kind, keys) / UNITS["deg" if kind == "angle" else self.task.d.units][0]
        )
        self.record = None
        text = f"{number:.12g}"
        for i, r in enumerate(self.task.dimensions):
            if r["type"] == kind and r["refs"] == keys and not r.get("suppressed"):
                self.record = i
                text = str(r.get("value", text))
                with QSignalBlocker(self.reference):
                    self.reference.setChecked(bool(r.get("reference")))
                break
        if self.record is None and kind in ROUND and not self.reference.isChecked():
            for i, r in enumerate(self.task.dimensions):
                if (
                    r["type"] not in ROUND
                    or r["refs"] != keys
                    or r.get("reference")
                    or r.get("suppressed")
                ):
                    continue
                self.record = i
                raw = str(r["value"])
                name, sep, expr = raw.partition("=")
                if sep and name.strip():
                    # A declaration still staged in the sketch can have other
                    # consumers. Keep the original variable's physical meaning.
                    text = equivalent(expr.strip(), kind)
                    self.binding = (r["type"], name.strip(), raw, text)
                else:
                    text = equivalent(raw.lstrip("=").strip(), kind)
                break
        text = self.pending.get((kind, tuple(keys)), text)
        self.kind, self.keys = kind, keys
        set_kind(self.value, kind)
        self.value.setText(text)
        self.detected.setText(
            (f"D{self.record + 1} " if self.record is not None else "")
            + {
                "angle": "Angle",
                "distance_x": "ΔX",
                "distance_y": "ΔY",
                "normal_distance": "Normal",
            }.get(kind, title(kind))
            + (" °" if kind == "angle" else " " + self.task.d.units)
        )
        help_text = (
            "Type a value or expression. Enter accepts, or click in empty space to place the label."
        )
        if self.alignment is not None:
            relation = self.task.relations[self.alignment]
            help_text = f"Release R{self.alignment + 1} to replace inferred {title(relation['type']).lower()} with this angle."
        elif self.binding:
            help_text = f"Editing through {title(kind).lower()} keeps {self.binding[1]} as the {self.binding[0]}."
        elif self.alternatives():
            help_text += " F6 changes dimension type."
        self.task.window.prompt.setText(help_text)
        self.enabled()
        self.position()
        if self.value.isEnabled():
            self.value.setFocus()
            self.value.selectAll()

    def dispose(self):
        self.timer.stop()
        self.trial = None
        super().dispose()

    def restore(self):
        self.timer.stop()
        if self.trial is not None:
            self.task.window.display(self.task.change)
            self.trial = None
        self.value.setStyleSheet("")
        if self.active:
            self.task.feedback.setText(self.previous_message)

    def preview_value(self):
        if not self.active or not self.kind or self.reference.isChecked():
            return
        t = self.task
        try:
            _, _, change = self.candidate()
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self.restore()
            self.value.setStyleSheet("color:#a73119")
            t.feedback.setText(str(exc))
            return
        self.value.setStyleSheet("")
        self.trial = change
        t.window.display(change)
        t.feedback.setText("Dimension preview · Enter to keep, Esc to discard.")

    def candidate(self, pos=None):
        t = self.task
        record = dict(type=self.kind, refs=list(self.keys))
        if self.reference.isChecked():
            record["reference"] = True
        else:
            record["value"] = self.value.text().strip()
            if self.binding:
                original, name, raw, displayed = self.binding
                text = record["value"]
                if text == displayed:
                    record.update(type=original, value=raw)
                elif "=" not in text or text.startswith("="):
                    record.update(
                        type=original,
                        value=f"{name} = " + equivalent(text.removeprefix("="), original),
                    )
        args = t.inputs()
        self.suppress_alignment(args["relations"])
        before = args["dimensions"]
        i = self.record if self.record is not None else len(before)
        if pos is not None:
            midpoint = (
                sum(
                    (
                        self.view.project(t.frame().point((*p, 0)))
                        for p in anchors(t.rules.local(), self.kind, self.keys)
                    ),
                    QPointF(),
                )
                / 2
            )
            delta = QPointF(pos) - midpoint
            record["label_offset"] = [delta.x(), delta.y()]
        elif i < len(before) and "label_offset" in before[i]:
            record["label_offset"] = before[i]["label_offset"]
        before[i : i + 1] = [record]
        return i, record, t.plan_sketch(args)

    def accept(self, *_, pos=None):
        if not self.kind:
            return
        t = self.task
        self.timer.stop()
        try:
            i, record, _ = self.candidate(pos)
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self.restore()
            t.feedback.setText(str(exc))
            self.value.setFocus()
            self.value.selectAll()
            return
        t.dimensions[i : i + 1] = [record]
        self.suppress_alignment(t.relations)
        self.trial = None
        self.end()
        t.rules.changed(f"D{i + 1}")

    def paint(self, view):
        if not self.active or not self.selected:
            return
        t = self.task
        try:
            local = t.rules.local()
            roles = refs(local)
            frame = t.frame()

            def screen(p):
                return view.project(frame.point((*p, 0)))

            view.p.setPen(QPen(QColor("#d27719"), 2.6))
            view.p.setBrush(Qt.BrushStyle.NoBrush)
            for key in self.selected:
                if "point" in roles[key]:
                    view.p.drawEllipse(screen(point(local, key)), 6, 6)
                elif "segment" in roles[key]:
                    view.p.drawLine(*(screen(p) for p in segment(local, key)))
                else:
                    for index, _, line, _ in t.overlay.paths:
                        if str(index + 1) == key:
                            view.p.drawPolyline(QPolygonF([screen(p) for p in line]))
            if self.kind and self.cursor is not None:
                a, b = [screen(p) for p in anchors(local, self.kind, self.keys)]
                view.p.setPen(QPen(QColor("#0e787d"), 1.1, Qt.PenStyle.DashLine))
                line = b - a
                norm = QPointF(-line.y(), line.x())
                size = QPointF.dotProduct(norm, norm)
                if size > 1e-6 and self.kind != "angle":
                    shift = norm * (QPointF.dotProduct(norm, self.cursor - a) / size)
                    view.p.drawLine(a, a + shift)
                    view.p.drawLine(a + shift, b + shift)
                    view.p.drawLine(b, b + shift)
                else:
                    view.p.drawLine(a, self.cursor)
                    view.p.drawLine(b, self.cursor)
                view.tag(self.cursor + QPointF(9, -10), self.value.text(), "#0b6e72")
        except (KeyError, ValueError, IndexError):
            return

    def eventFilter(self, obj, event):
        if not self.active or event.type() not in (
            QEvent.Type.ShortcutOverride,
            QEvent.Type.KeyPress,
        ):
            return super().eventFilter(obj, event)
        if (
            event.key() == Qt.Key.Key_F6
            and self.alternatives()
            and not event.modifiers()
            & (Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ControlModifier)
        ):
            if event.type() == QEvent.Type.ShortcutOverride:
                event.accept()
            else:
                options = self.alternatives()
                direction = -1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
                key = options[(options.index(self.kind) + direction) % len(options)]
                self.mode.setCurrentIndex(self.mode.findData(key))
            return True
        if event.key() not in (*ENTER, ESC):
            return False
        if event.type() == QEvent.Type.ShortcutOverride:
            event.accept()
        elif event.key() == ESC:
            self.end()
        else:
            self.accept()
        return True
