"""On-canvas position and size entry during a multi-pick sketch operation."""

from PySide6.QtCore import QEvent, Qt, QSignalBlocker
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QToolButton, QComboBox, QVBoxLayout

from core.units import UNITS, Quantities
from sketching import driving, declarations
from ui.parameters.dimension_inputs import show


def bind_edit(field, quantity_source, after=None):
    """Share the expressions menu across reused length and angle editors."""
    field.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def insert(pos):
        before = field.text()
        show(field, pos, field.property("dimensionKind"), quantity_source)
        if after and field.text() != before:
            after()

    field.customContextMenuRequested.connect(insert)


def set_kind(field, key):
    kind = declarations.dimension(key)
    field.setProperty("dimensionKind", kind)
    example = "Tilt = 30 deg" if kind == "angle" else "Width = 25 mm"
    field.setToolTip("Type a value, formula or " + example + ". Right-click to insert a name.")


ENTER = (Qt.Key.Key_Enter, Qt.Key.Key_Return)
ESC = Qt.Key.Key_Escape
TAB = (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)


class CanvasBar(QFrame):
    def __init__(self, t):
        self.task = t
        self.view = t.window.view
        super().__init__(self.view)
        self.setObjectName("SketchBar")
        self.setStyleSheet("""
          #SketchBar {background:#f5fafc;border:1px solid #6b9bb4;border-radius:6px}
          #SketchBar QWidget {font-size:13px}
          #SketchBar QLabel {color:#234960;font-weight:600}
          #SketchBar QLineEdit {background:white;border:1px solid #9db8c8;border-radius:3px;
                                min-height:22px;padding:1px 4px}
          #SketchBar QLineEdit:focus {border-color:#087b77}
          #SketchBar QToolButton {border:none;color:#305673;border-radius:3px;padding:4px}
          #SketchBar QToolButton:checked {background:#0d7478;color:white}
        """)
        self.stack = QVBoxLayout(self)
        self.stack.setContentsMargins(7, 4, 7, 4)
        self.stack.setSpacing(2)
        self.lines = []
        self.row = self._line()
        self.rows = None
        self.view.installEventFilter(self)
        self.hide()

    def _line(self):
        row = QHBoxLayout()
        row.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        row.setSpacing(5)
        self.stack.addLayout(row)
        self.lines.append(row)
        return row

    def rearrange(self):
        """Keep each field and its lock together on narrow or high-DPI displays."""
        limit = max(250, self.view.width() - 30)
        rows = [[]]
        width = 0
        for group in self.groups():
            widgets = [w for w in group if not w.isHidden()]
            if not widgets:
                continue
            sizes = [
                max(w.minimumWidth(), min(w.maximumWidth(), w.sizeHint().width())) + 5
                for w in widgets
            ]
            if width and sum(sizes) + width > limit:
                rows.append([])
                width = 0
            for widget, size in zip(widgets, sizes):
                if width and size + width > limit:
                    rows.append([])
                    width = 0
                rows[-1].append(widget)
                width += size
        if self.rows == rows:
            return
        self.rows = rows
        for line in self.lines:
            while line.count():
                line.takeAt(0)
        while len(self.lines) < len(rows):
            self._line()
        for line, items in zip(self.lines, rows):
            for w in items:
                line.addWidget(w)

    def position(self):
        self.rearrange()
        self.stack.activate()
        self.resize(self.stack.sizeHint())
        self.move(max(4, (self.view.width() - self.width()) // 2), 34)
        self.raise_()

    def dispose(self):
        self.view.removeEventFilter(self)
        self.hide()
        self.deleteLater()

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() == QEvent.Type.Resize and not self.isHidden():
            self.position()
        return False


class LiveInput(CanvasBar):
    def __init__(self, t):
        super().__init__(t)
        from .menus import MethodPalette
        from .spline import order_box

        self.placement_method = QComboBox()
        self.placement_method.setToolTip("Choose how to construct the curve. Changing method resets picks.")
        self.placement_method.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.placement_method.currentIndexChanged.connect(
            lambda: t.method.setCurrentIndex(t.method.findData(self.placement_method.currentData()))
        )
        self.row.addWidget(self.placement_method)
        self.orders = [order_box(name) for name in ("Start", "End")]
        self.icon_palettes = [MethodPalette(t.window, box) for box in (self.placement_method, *self.orders)]
        for box in self.orders:
            self.row.addWidget(box)
        self.history = []
        self.raw = None
        self.keys = ()
        self.controls = []
        self.invalid_message = ""
        self.cache_key = None
        self.mode = QComboBox()
        self.mode.setAccessibleName("Sketch input mode")
        self.mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.mode.setToolTip(
            "Switch input mode with F6. Only the displayed locks drive this point."
        )
        self.mode.setMinimumContentsLength(8)
        self.mode.currentIndexChanged.connect(self.switch_mode)
        self.row.addWidget(self.mode)
        self.input_mode = None
        self.preferences = {}
        self.staged = {}
        for i in range(2):
            button = QToolButton()
            button.setCheckable(True)
            button.setToolTip("Lock this value at the cursor or release it")
            button.toggled.connect(lambda locked, index=i: self.lock(index, locked))
            field = QLineEdit()
            field.setFixedWidth(135)
            bind_edit(
                field,
                lambda index=i: self.quantities(index),
                lambda index=i: self.type_value(index),
            )
            field.setToolTip("Type a value or expression. Tab advances, Enter places, Esc unlocks.")
            field.installEventFilter(self)
            field.textEdited.connect(lambda text, index=i: self.type_value(index))
            self.row.addWidget(button)
            self.row.addWidget(field)
            self.controls.append((button, field))
        self.repeat = QToolButton()
        self.repeat.setText("Repeat")
        self.repeat.setCheckable(True)
        self.repeat.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.repeat.setToolTip(
            "Reuse the locked sizes on the next line in this chain. Names stay linked."
        )
        self.row.addWidget(self.repeat)
        self.place = QToolButton()
        self.place.setText("Place")
        self.place.setToolTip("Press Enter to place this point")
        self.place.clicked.connect(self.accept)
        self.row.addWidget(self.place)
        t.snap.toggled.connect(self.refresh_pick)
        t.infer.toggled.connect(self.refresh_pick)

    def groups(self):
        return ((self.placement_method, self.mode), self.orders, *self.controls, (self.repeat, self.place))

    @property
    def edits(self):
        return {k: field for k, (_, field) in zip(self.keys, self.controls)}

    def caption(self, key):
        return driving.LABELS[key] + ("" if key in driving.ANGLES else " " + self.task.d.units)

    def locked(self):
        return {
            k: field.text()
            for k, (button, field) in zip(self.keys, self.controls)
            if button.isChecked()
        }

    def reset(self):
        self.history = []
        self.task.overlay.accepted.clear()
        for box in self.orders:
            box.setCurrentIndex(0)
        self.stage()

    def switch_mode(self, *_):
        choice = self.mode.currentData()
        if not choice or choice == self.input_mode:
            return
        locked = self.locked()
        self.staged[self.input_mode] = locked
        self.preferences[self.task.element_type] = choice
        raw = self.raw
        restore = dict(self.staged.get(choice, {}))
        # Switching the size convention of an arc does not change its start angle.
        if "start" in self.keys:
            restore.pop("start", None)
            if "start" in locked:
                restore["start"] = locked["start"]
        if self.task.method.currentData() == "radius" and "radius" in locked:
            restore["radius"] = locked["radius"]
        self.stage(restore, switching=True)
        self.raw = raw
        self.view.setFocus()
        self.task.sync_actions()
        if raw or self.locked():
            self.update_cursor()
        else:
            self.task.prompt()

    def stage(self, restore=None, *, switching=False):
        t = self.task
        del t.overlay.accepted[len(t.clicks):]
        if not switching:
            t.overlay.pending = t.overlay.pointer = None
        self.raw = None
        self.invalid_message = ""
        if not switching:
            self.staged = {}
        kind = t.element_type
        method = t.method.currentData()
        choices = driving.input_modes(kind, method, t.clicks) if t.drawing else ()
        with QSignalBlocker(self.mode):
            self.mode.clear()
            preferred = self.preferences.get(kind)
            for key, name in choices:
                self.mode.addItem(name, key)
                if (
                    restore
                    and not switching
                    and not set(restore).issubset(
                        driving.controls(kind, method, t.clicks, preferred)
                    )
                    and set(restore).issubset(driving.controls(kind, method, t.clicks, key))
                ):
                    preferred = key
            if choices:
                self.mode.setCurrentIndex(max(0, self.mode.findData(preferred)))
        self.mode.setVisible(bool(choices))
        self.input_mode = self.mode.currentData()
        if self.input_mode:
            self.preferences[kind] = self.input_mode
        self.keys = driving.controls(kind, method, t.clicks, self.input_mode) if t.drawing else ()
        for i, (button, field) in enumerate(self.controls):
            active = i < len(self.keys)
            button.setVisible(active)
            field.setVisible(active)
            with QSignalBlocker(button):
                button.setChecked(False)
            field.clear()
            field.setStyleSheet("")
            if active:
                k = self.keys[i]
                set_kind(field, k)
                button.setText(self.caption(k))
                field.setObjectName("sketch_input_" + k)
                field.setAccessibleName(driving.LABELS[k] + " sketch input")
                field.setPlaceholderText("Type to lock")
                if restore and k in restore:
                    field.setText(restore[k])
                    with QSignalBlocker(button):
                        button.setChecked(True)
                    button.setText("● " + self.caption(k))
        self.visible_stage()

    def visible_stage(self):
        t = self.task
        if t.dims:
            t.dims.position()
        from .menus import METHODS, SHORT_METHODS, dark, method_icon, symbol

        kind = t.element_type
        placement = t.drawing and kind in METHODS and not t.chain.profile
        self.placement_method.setVisible(placement)
        if placement:
            with QSignalBlocker(self.placement_method):
                if self.placement_method.property("methodKind") != kind:
                    self.placement_method.setProperty("methodKind", kind)
                    self.placement_method.setAccessibleName(kind.capitalize() + " placement method")
                    self.placement_method.clear()
                    for (key, _), name in zip(METHODS[kind], SHORT_METHODS[kind]):
                        diagram = method_icon(symbol(kind, key), dark(t.window))
                        self.placement_method.addItem(diagram, name, key)
                self.placement_method.setCurrentIndex(self.placement_method.findData(t.method.currentData()))
        spline = t.drawing and t.current is None and t.element_type in ("spline", "pole_spline")
        if spline:
            from sketching.geometry import refs

            supported = any("end" in roles for roles in refs(t.elements).values())
        for box in self.orders:
            box.setVisible(spline)
            if spline:
                box.setEnabled(supported)
        self.repeat.setVisible(
            t.element_type == "line"
            and t.current is None
            and t.chain.enabled.isChecked()
            and self.input_mode in ("polar", "delta")
        )
        show = bool(
            self.keys
            and t.drawing
            and not t.pick_role
            and t.rules.target is None
            and not t.rapid.active
        )
        self.setVisible(show)
        if show:
            self.position()

    def type_value(self, index):
        button, field = self.controls[index]
        if not button.isChecked():
            button.setChecked(True)
        else:
            self.update_cursor()

    def lock(self, index, locked):
        if index >= len(self.keys):
            return
        button, edit = self.controls[index]
        button.setText(("● " if locked else "") + self.caption(self.keys[index]))
        self.position()
        if not locked:
            edit.clear()
        self.task.sync_actions()
        self.update_cursor()

    def candidate(self):
        """Re-read declarations once per typed change, never once per mouse pixel."""
        t = self.task
        stages = [*self.history, self.locked()]
        key = (t.preview_q, tuple(tuple(item.items()) for item in stages))
        if key == self.cache_key:
            return self.cached
        if not any(stages):
            return {}, t.preview_q
        _, params = t.candidate(t.inputs())
        clean, params = declarations.locked(stages, params)
        q = Quantities(t.d.units, params)
        self.cached = clean[-1], q
        self.cache_key = key
        return self.cached

    def quantities(self, index=None):
        try:
            return self.candidate()[1]
        except ValueError:
            # While typing, the menu can still insert a previously staged name.
            try:
                _, params = self.task.candidate(self.task.inputs())
                current = self.locked()
                if index is not None and index < len(self.keys):
                    current.pop(self.keys[index], None)
                else:
                    current = {}
                _, params = declarations.locked([*self.history, current], params)
                return Quantities(self.task.d.units, params)
            except ValueError:
                return self.task.preview_q

    def cursor(self, point, hint):
        t = self.task
        self.raw = (point, hint)
        values = driving.values(
            t.element_type, t.method.currentData(), t.overlay.clicks(point), point, self.input_mode
        )
        for key, (button, field) in zip(self.keys, self.controls):
            if not button.isChecked():
                scale = UNITS["deg" if key in driving.ANGLES else t.d.units][0]
                field.setText(f"{values[key] / scale:.10g}")
                if field.hasFocus():
                    field.selectAll()
        locked = self.locked()
        self.invalid_message = ""
        try:
            if t.method.currentData() == "circle_three" and any(
                "=" in value and value.partition("=")[0].strip() for value in locked.values()
            ):
                raise ValueError("These points guide placement. Name the center or diameter instead.")
            if (
                t.element_type == "arc"
                and (t.method.currentData(), len(t.clicks)) in (("three", 1), ("ends", 2))
                and "radius" not in self.keys
                and any(
                    "=" in value and value.partition("=")[0].strip() for value in locked.values()
                )
            ):
                raise ValueError(
                    "The through point only guides placement. Name an endpoint or radius instead."
                )
            normalized, q = self.candidate()
            adjusted = driving.constrain(
                t.element_type,
                t.method.currentData(),
                t.clicks,
                point,
                normalized,
                q,
                self.input_mode,
            )
        except ValueError as exc:
            self.invalid_message = str(exc)
            raise
        finally:
            for key, edit in self.edits.items():
                edit.setStyleSheet(
                    "color:#a73119" if self.invalid_message and key in locked else ""
                )
        return adjusted, ("Locked" if adjusted != point else hint)

    def readout(self, point):
        """Show evaluated sizes near the actual pick, even when the bar contains formulas."""
        t = self.task
        measured = driving.values(
            t.element_type, t.method.currentData(), t.overlay.clicks(point), point, self.input_mode
        )
        locked = self.locked()
        labels = []
        for key, value in measured.items():
            angle = key in driving.ANGLES
            unit = "deg" if angle else t.d.units
            value /= UNITS[unit][0]
            name = driving.LABELS[key].removesuffix(" °")
            if t.window.tabs.language == "ja":
                from ui.shell.language import japanese

                name = japanese(name)
            suffix = "°" if angle else " " + unit
            labels.append(("● " if key in locked else "") + f"{name} {value:.5g}{suffix}")
        return "   ".join(labels)

    def refresh_pick(self, *_, modifiers=None):
        """Re-evaluate the last view position without moving or accepting the point."""
        t = self.task
        if not t.drawing or self.isHidden() or self.raw is None or t.overlay.pointer is None:
            return
        try:
            self.raw = t.overlay.point(self.view, t.overlay.pointer, modifiers)
        except (KeyError, IndexError, ValueError) as exc:
            self.raw = t.overlay.cursor = None
            t.report(exc)
            self.view.update()
            return
        self.update_cursor()

    def update_cursor(self):
        if not self.raw and not self.keys:
            return
        t = self.task
        try:
            t.overlay.cursor = self.cursor(*(self.raw or self.seed()))
            t.prompt()
        except ValueError as exc:
            t.overlay.cursor = None
            t.window.prompt.setText(str(exc))
        self.view.update()

    def seed(self):
        picks = self.task.clicks
        if not picks:
            return (0.0, 0.0), ""
        if self.task.method.currentData() in ("radius", "ends") and len(picks) == 2:
            (x0, y0), (x1, y1) = picks
            return ((x0 + x1 + y0 - y1) / 2, (y0 + y1 + x1 - x0) / 2), ""
        a = picks[-1]
        return (a[0] + 1, a[1]), ""

    def accept(self):
        if self.isHidden():
            return
        if self.raw is None and len(self.locked()) != len(self.keys):
            self.task.report(
                "Move the cursor to choose a position or enter all the values."
            )
            return
        try:
            point, hint = self.cursor(*(self.raw or self.seed()))
            self.view.setFocus()
            self.task.place_point(point, hint)
        except ValueError as exc:
            self.task.report(exc)

    def eventFilter(self, obj, event):
        t = self.task
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.LeftButton
            and obj is not self.view
            and not obj.hasFocus()
        ):
            obj.setFocus()
            obj.selectAll()
            return True
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            if event.key() in (Qt.Key_Shift, Qt.Key_Alt) and not event.isAutoRepeat():
                flag = Qt.ShiftModifier if event.key() == Qt.Key_Shift else Qt.AltModifier
                mods = event.modifiers()
                held = event.type() == QEvent.Type.KeyPress
                self.refresh_pick(modifiers=mods | flag if held else mods & ~flag)
        if event.type() not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            return super().eventFilter(obj, event)
        key = event.key()
        if event.modifiers() & (
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
        ):
            return False
        if not self.isHidden() and key == Qt.Key.Key_F6 and self.mode.count() > 1:
            if event.type() == QEvent.Type.ShortcutOverride:
                event.accept()
            else:
                direction = -1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
                self.mode.setCurrentIndex(
                    (self.mode.currentIndex() + direction) % self.mode.count()
                )
            return True
        if obj is self.view:
            if event.type() == QEvent.Type.ShortcutOverride:
                if not self.isHidden() and (
                    key in ENTER or key == ESC and (t.clicks or self.locked())
                ):
                    event.accept()
                    return True
                return False
            if key == Qt.Key.Key_D and not t.clicks:
                t.tool("rapid_dimension")
                return True
            if key in (Qt.Key.Key_L, Qt.Key.Key_R, Qt.Key.Key_C, Qt.Key.Key_Z) and not t.clicks:
                t.tool(
                    {
                        Qt.Key.Key_L: "line",
                        Qt.Key.Key_R: "rectangle",
                        Qt.Key.Key_C: "circle",
                        Qt.Key.Key_Z: "polyline",
                    }[key]
                )
                return True
            if self.isHidden():
                return False
            if key == ESC:
                if self.locked():
                    self.stage()
                    t.overlay.cursor = None
                    t.sync_actions()
                    t.prompt()
                elif t.clicks:
                    t.back_point()
                else:
                    return False
                return True
            text = event.text()
            if key in TAB or text and (text[0] in "0123456789.-+=" or text[0].isalpha()):
                field = self.controls[len(self.keys) - 1 if key == Qt.Key.Key_Backtab else 0][1]
                if not field.hasFocus():
                    field.setFocus()
                    field.selectAll()
                if key not in TAB and text != "=":
                    field.insert(text)
                return True
            if key in ENTER:
                self.accept()
                return True
            return False
        if event.type() == QEvent.Type.ShortcutOverride:
            if key in (*ENTER, ESC, *TAB):
                event.accept()
                return True
            return False
        if key in ENTER:
            self.accept()
            return True
        if key == ESC:
            self.view.setFocus()
            for button, edit in self.controls:
                if obj is edit:
                    button.setChecked(False)
            return True
        if key in TAB:
            visible = list(self.edits.values())
            if obj in visible:
                index = visible.index(obj) + (-1 if key == Qt.Key.Key_Backtab else 1)
                field = visible[index % len(visible)]
                field.setFocus()
                field.selectAll()
            return True
        return False
