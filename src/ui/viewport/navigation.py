"""Work-part-aware orientation, cursor rotation and configurable mouse shortcuts."""

from copy import deepcopy
from math import exp
import time

from PySide6.QtCore import QEvent, QObject, QPointF, QRect, QTimer, Qt
from PySide6.QtWidgets import QMenu, QRubberBand

from core.features import reference_type
from core.frames import Frame, ZERO, along, dot, mul
from ui.shell.interaction_options import DEFAULTS, PIVOTS, Settings, path, read
from ui.shell.radial import Pivot, Wheel
from ui.view import VIEWS


def _rolls(frame):
    x, y, z = frame.x, frame.y, frame.z
    for _ in range(4):
        yield Frame(ZERO, x, y, z)
        x, y = y, mul(x, -1)


def _closest(camera, options):
    return max(options, key=lambda f: dot(camera.x, f.x) + dot(camera.y, f.y) + dot(camera.z, f.z))


def aligned(window):
    """Align a selection to the screen, minimizing unnecessary in-plane rotation."""
    import Part

    v = window.view
    selection = v.selected
    if ":Face" in selection:
        body, _, sub = selection.partition(":")
        entry = window.scene_ids.get(body)
        if not entry:
            raise ValueError("The face is not displayed. Select a visible planar face.")
        face = entry["shape"].getElement(sub)
        if not isinstance(face.Surface, Part.Plane):
            raise ValueError("Select a planar face or datum, or clear the selection to snap.")
        normal = entry["frame"].vector(tuple(face.normalAt(0, 0)))
        return _closest(v.camera, _rolls(along(ZERO, normal)))
    if selection in v.result.frames:
        ref = reference_type(v.nodes, selection)
        if ref in ("csys", "plane", "axis"):
            f = v.result.frames[selection]
            return _closest(v.camera, _rolls(f)) if ref == "axis" else f
    if selection in window.records and window.records[selection].get("op") == "sketch":
        from core.feature_inputs import sketch_plane

        return sketch_plane(
            window.records[selection]["args"],
            window.doc.active.frames,
            window.doc.result.quantities,
        )
    candidates = (
        roll
        for name, frame in VIEWS.items()
        if name not in ("Isometric", "Trimetric")
        for roll in _rolls(frame)
    )
    return _closest(v.camera, candidates)


class Navigation(QObject):
    def __init__(self, w, names):
        super().__init__(w)
        self.window = w
        self.view = w.view
        self.names = dict(names)
        self.names.update({"@" + k: k for k in VIEWS})
        self.path = path()
        try:
            self.data = read(names, self.path)
        except (OSError, ValueError, TypeError) as exc:
            self.data = deepcopy(DEFAULTS)
            w.prompt.setText("Using default pointer settings. " + str(exc))
        self.wheel = Wheel(self.view)
        self.marker = Pivot(self.view)
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.held)
        self.middle = None
        self.tool = ""
        self.left_drag = False
        self.zoom_box = QRubberBand(QRubberBand.Rectangle, self.view)
        self.previous = None
        self.last_zoom = 0
        self.dialog = None
        self.view.installEventFilter(self)

    def edit(self):
        self.abort()
        if self.dialog and self.dialog.isVisible():
            self.dialog.raise_()
            return
        if self.dialog:
            self.dialog.deleteLater()
        self.dialog = Settings(self)
        self.dialog.open()

    def snapshot(self):
        v = self.view
        return (
            self.window.doc.owner,
            self.window.doc.work,
            v.camera,
            v.focus,
            QPointF(v.pan),
            v.scale,
            v.perspective,
        )

    def remember(self):
        self.previous = self.snapshot()

    def back(self):
        last = self.previous
        if not last or last[:2] != self.snapshot()[:2]:
            self.window.prompt.setText("No previous view in this work part")
            return
        if last[-1] and self.window.editor and self.window.editor.kind != "clip_section":
            self.window.prompt.setText("Finish the edit before restoring a perspective view.")
            return
        self.remember()
        v = self.view
        v.camera, v.focus, pan, v.scale, v.perspective = last[2:]
        v.pan = QPointF(pan)
        v._distance_cache = None
        v.update()
        v.changed.emit()

    def orient(self, frame):
        self.remember()
        self.view.orient(frame)

    def command(self, key):
        w = self.window
        tools = {"rotate_view":"rotate", "pan_view":"pan", "zoom_view":"zoom", "window_zoom":"window_zoom"}
        if key in tools:
            self.set_tool("" if self.tool == tools[key] else tools[key])
            return True
        if key == "pointer_controls":
            self.edit()
        elif key == "prior_view":
            self.back()
        elif key == "snap_view":
            try:
                self.orient(aligned(w))
            except (RuntimeError, ValueError, IndexError, KeyError) as exc:
                w.prompt.setText(str(exc))
        elif key == "sketch_view":
            if w.editor and w.editor.kind == "sketch":
                self.remember()
                w.editor.orient()
            elif w.records.get(self.view.selected, {}).get("op") == "sketch":
                self.command("snap_view")
            else:
                w.prompt.setText("Select a sketch or start editing its section.")
        elif key == "reset_view":
            self.orient(VIEWS["Trimetric"])
        elif key == "fit":
            self.remember()
            self.view.fit()
        else:
            return False
        return True

    def shortcut_menu(self, pos):
        from ui.window import menu_item

        w = self.window
        menu = QMenu(w)
        w.popup = menu
        for key in ("fit", "snap_view", "prior_view", "sketch_view"):
            action = menu_item(menu, self.names[key], lambda k=key: w.command(k))
            if key == "prior_view":
                action.setEnabled(
                    self.previous is not None and self.previous[:2] == self.snapshot()[:2]
                )
        w.view_menu(menu.addMenu("Orientation"), "standard")
        w.view_menu(menu.addMenu("Display"), "visibility")
        filters = menu.addMenu("Selection filter")
        for i in range(w.filter.count()):
            action = menu_item(
                filters, w.filter.itemText(i), lambda j=i: w.filter.setCurrentIndex(j)
            )
            action.setCheckable(True)
            action.setChecked(i == w.filter.currentIndex())
        menu.addSeparator()
        menu_item(menu, self.names["pointer_controls"], self.edit)
        menu.popup(pos)

    def abort(self):
        active = self.wheel.isVisible() or self.middle is not None or bool(self.tool)
        self.left_drag = False
        self.zoom_box.hide()
        if self.tool:
            self.set_tool("")
        self.middle = None
        self.marker.hide()
        self.delay.stop()
        self.wheel.reset()
        return active

    def set_tool(self, mode):
        """An explicit drag tool consumes left drags without sending CAD picks."""
        v, w = self.view, self.window
        self.tool = mode
        self.left_drag = False
        self.middle = None
        self.delay.stop()
        self.zoom_box.hide()
        self.marker.hide()
        if mode:
            # Panel-specific event filters are installed after navigation.
            # Take precedence only while the operator is using a view tool.
            v.removeEventFilter(self)
            v.installEventFilter(self)
            v.setFocus()
            v.set_hover("")
            v.setCursor({"rotate": Qt.SizeAllCursor, "pan": Qt.OpenHandCursor,
                         "zoom": Qt.SizeVerCursor, "window_zoom": Qt.CrossCursor}[mode])
            hint = {"rotate":"Drag to rotate", "pan":"Drag to pan",
                    "zoom":"Drag up or down to zoom", "window_zoom":"Drag a rectangle to zoom"}[mode]
            w.prompt.setText(hint + "   ·   Esc to return to selection")
        else:
            v.unsetCursor()
            if getattr(w.editor,"collector",None):
                w.editor.collector.update()
            else:
                w.prompt.setText("Select a reference" if not w.editor else "Continue the active command")
        if hasattr(w,"view_toolbar"):
            w.view_toolbar.sync()

    def left(self, event, *, press=False, release=False):
        v = self.view
        if press:
            self.begin(event)
            self.left_drag = True
            if self.tool != "rotate":
                self.delay.stop()
                self.marker.hide()
                self.mode = self.tool
            if self.tool == "window_zoom":
                self.zoom_box.setGeometry(QRect(self.middle.toPoint(),self.middle.toPoint()))
                self.zoom_box.show()
            return True
        if self.middle is None:
            return True
        if self.tool == "window_zoom":
            rect = QRect(self.middle.toPoint(), event.position().toPoint()).normalized().intersected(v.rect())
            self.zoom_box.setGeometry(rect)
            if release:
                self.zoom_box.hide()
                if min(rect.width(), rect.height()) >= 5:
                    self.remember()
                    pivot = QPointF(rect.center())
                    v.pan += QPointF(v.width()/2, v.height()/2) - pivot
                    v.zoom(min(v.width()/rect.width(), v.height()/rect.height()),
                           QPointF(v.width()/2,v.height()/2))
                    self.set_tool("")
        else:
            self.motion(event)
        if release:
            self.marker.hide()
            self.delay.stop()
            self.middle = None
            self.left_drag = False
        return True

    def click(self, action):
        w = self.window
        if w.gestures.box or w.gestures.mode != "select_pointer":
            if not w.gestures.confirm():
                w.gestures.stop()
            return
        task = w.editor
        if task is None or action == "No action":
            return
        if action == "OK" and w.advance_selection():
            return
        if task.kind in (
            "remove",
            "remove_component",
            "delete_body",
            "replace_component",
            "remove_parameters",
            "suppress",
            "ungroup",
            "project_revisions",
        ):
            w.prompt.setText("Review the effect and confirm with the command button.")
            return
        control = task.ok if action == "OK" else getattr(task, "apply", None)
        if control is not None and control.isVisible() and control.isEnabled():
            control.click()
        elif action == "Apply" and task.ok.isEnabled():
            w.prompt.setText("Apply is unavailable. Choose OK to finish.")
        else:
            w.prompt.setText("Complete the highlighted input before continuing.")

    def begin(self, event):
        v = self.view
        v.setFocus()
        self.middle = self.last = QPointF(event.position())
        self.mode = (
            "pan"
            if event.modifiers() & Qt.ShiftModifier
            else "zoom"
            if event.modifiers() & Qt.ControlModifier
            else "orbit"
        )
        self.moved = False
        self.pinned = False
        self.pivot = v.focus if self.data["pivot"] == PIVOTS[3] else v.pivot()
        if self.mode == "orbit":
            if self.data["pivot"] == PIVOTS[0]:
                self.delay.start(self.data["delay"])
            elif self.data["pivot"] == PIVOTS[1]:
                self.pin()

    def pin(self):
        point = self.view.scene.rotation_center(self.view, self.middle)
        if point is not None:
            self.pivot = point
            self.marker.mark(self.middle)

    def held(self):
        if self.middle is None or self.moved:
            return
        self.pin()
        self.pinned = True

    def motion(self, event):
        p = event.position()
        v = self.view
        diff = p - self.last
        if not self.moved:
            if diff.manhattanLength() < 3:
                return
            self.remember()
            self.moved = True
            self.delay.stop()
        self.last = QPointF(p)
        if self.mode == "pan" or event.modifiers() & Qt.ShiftModifier:
            self.marker.hide()
            v.pan += diff
            v.update()
            v.changed.emit()
        elif self.mode == "zoom" or event.modifiers() & Qt.ControlModifier:
            self.marker.hide()
            delta = diff.y() * (1 if self.data["reverse"] else -1)
            v.zoom(exp(max(-6, min(6, delta * 0.012))), self.middle)
        else:
            speed = self.data["rotation"]
            v.orbit(self.pivot, diff.x() * speed, diff.y() * speed)

    def release(self, event):
        self.motion(event)
        self.delay.stop()
        self.marker.hide()
        self.middle = None
        if self.moved or self.pinned or self.mode == "pan":
            return
        self.click(self.data["control" if self.mode == "zoom" else "click"])

    def dispatch(self, key):
        if key.startswith("@"):
            self.orient(VIEWS[key[1:]])
        else:
            self.window.command(key)

    def palette_key(self, event):
        key = event.key()
        palette = self.wheel
        directions = {Qt.Key_Up: 0, Qt.Key_Right: 2, Qt.Key_Down: 4, Qt.Key_Left: 6}
        if key not in (
            *directions,
            Qt.Key_Escape,
            Qt.Key_Return,
            Qt.Key_Enter,
            Qt.Key_Tab,
            Qt.Key_Backtab,
        ):
            return False
        event.accept()
        if event.type() == QEvent.Type.KeyPress:
            if key == Qt.Key_Escape:
                self.abort()
            elif key in (Qt.Key_Return, Qt.Key_Enter):
                if palette.choice is not None:
                    selected = palette.commands[palette.choice]
                    palette.reset()
                    self.dispatch(selected)
            elif palette.isVisible():
                if key in directions:
                    palette.choice = directions[key]
                else:
                    step = -1 if key == Qt.Key_Backtab else 1
                    palette.choice = (
                        (palette.choice + step) % 8
                        if palette.choice is not None
                        else (0 if step > 0 else 7)
                    )
                palette.update()
        return True

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            if self.wheel.isVisible():
                return self.palette_key(event)
            if (self.middle is not None or self.tool) and event.key() == Qt.Key_Escape:
                event.accept()
                if kind == QEvent.Type.KeyPress:
                    self.abort()
                return True
        if kind in (QEvent.Type.Hide, QEvent.Type.WindowDeactivate):
            self.abort()
            return False
        if kind == QEvent.Type.Wheel:
            self.abort()
            now = time.monotonic()
            if (
                now - self.last_zoom > 0.35
                or not self.previous
                or self.previous[:2] != self.snapshot()[:2]
            ):
                self.remember()
            self.last_zoom = now
            steps = (
                event.angleDelta().y() / 120
                if event.angleDelta().y()
                else event.pixelDelta().y() / 35
            )
            if self.data["reverse"]:
                steps = -steps
            self.view.zoom(
                (1 + self.data["step"] / 100) ** max(-40, min(40, steps)), event.position()
            )
            return True
        press = kind == QEvent.Type.MouseButtonPress
        release = kind == QEvent.Type.MouseButtonRelease
        move = kind == QEvent.Type.MouseMove
        double = kind == QEvent.Type.MouseButtonDblClick
        if not (press or release or move or double):
            return False
        w, v = self.window, self.view
        if self.tool and not self.wheel.isVisible():
            if (press or double) and event.button() == Qt.LeftButton:
                return self.left(event, press=True)
            if self.left_drag and (move or release and event.button() == Qt.LeftButton):
                return self.left(event, release=release)
            if move and self.middle is None:
                return True
            if press and event.button() == Qt.RightButton:
                self.abort()
                return True
        if self.wheel.isVisible():
            if move:
                self.wheel.point(event.position())
            if release:
                key = self.wheel.release(event.position())
                if key:
                    self.dispatch(key)
            return True
        if move and self.middle is not None:
            if event.buttons() & Qt.MiddleButton:
                self.motion(event)
                return True
            self.abort()
        if move:
            return False
        button = event.button()
        if press or double:
            control = bool(event.modifiers() & Qt.ControlModifier)
            shift = bool(event.modifiers() & Qt.ShiftModifier)
            if (
                control
                and shift
                and self.data["radial"]
                and button in (Qt.LeftButton, Qt.MiddleButton, Qt.RightButton)
            ):
                self.abort()
                bank = (Qt.LeftButton, Qt.MiddleButton, Qt.RightButton).index(button)
                if bank == 0 and w.editor and w.editor.kind == "sketch":
                    bank = 3
                v.setFocus()
                self.wheel.present(bank, self.data["commands"][bank], self.names, event.position())
                return True
            if control and button == Qt.RightButton:
                self.shortcut_menu(event.globalPosition().toPoint())
                return True
            if button == Qt.MiddleButton:
                if event.modifiers() & Qt.AltModifier and w.editor:
                    self.abort()
                    w.cancel()
                    return True
                self.begin(event)
                return True
            if (
                double
                and button == Qt.LeftButton
                and self.data["double_fit"]
                and not w.editor
                and not v.candidates(event.position())
            ):
                self.command("fit")
                return True
        if release and button == Qt.MiddleButton:
            if self.middle is not None:
                self.release(event)
            return True
        return False
