"""Sketch the active part in the same viewport and transaction as its caller."""

from copy import deepcopy

from PySide6.QtCore import QPoint, QPointF, QSignalBlocker, QTimer
from PySide6.QtWidgets import QCheckBox, QPlainTextEdit, QLineEdit

from core.design import feature, index
from core.feature_inputs import sketch_plane
from core.units import Quantities
from sketching.declarations import dimension, normalize
from sketching.geometry import ELEMENTS
from .parameters.dimension_inputs import attach
from .sketch_tools.callouts import SketchDimensions
from .sketch_tools.menus import METHODS, MethodPalette, dark, method_icon, symbol
from .sketch_tools.mode import SketchMode
from .sketch_tools.spline import requested_joins
from .sketch_tools.navigator import Navigator
from .editor import button, combo, label, row
from sketching.geometry import resolved
from .sketch_tools.geometry import from_picks, geometry, tangent_arc
from .sketch_tools.overlay import Overlay
from .sketch_tools.rules import Rules, infer, title
from .sketch_tools.grips import Grips, pick
from .sketch_tools.modify import Modify
from .sketch_tools.references import References
from .sketch_entry import LiveInput, Rapid
from .sketch_tools.line_chain import LineChain
from .sketch_tools.quick import Quick
from .sketch_tools import placement
from .task import Task


PROMPTS = {
    "line": ("Start point", "End point"),
    "rectangle": ("First corner", "Opposite corner"),
    "center": ("Center", "Corner"),
    "oriented": ("First corner", "Next corner", "Point on opposite side"),
    "circle": ("Center", "Point on the circle"),
    "circle_three": ("First point", "Second point", "Third point on the circle"),
    "arc": ("Center", "Start point", "End direction"),
    "ends": ("Start point", "End point", "Point on the arc or radius"),
    "three": ("Start point", "Through point", "End point"),
    "radius": ("Start point", "End point", "Radius and side of the chord"),
    "tangent": ("Arc endpoint",),
    "slot": ("First cap center", "Second cap center", "Point on slot side"),
    "polygon": ("Center", "Vertex"),
    "sketch_point": ("Position",),
    "sketch_ellipse": ("Center", "Major axis endpoint", "Point at minor radius"),
    "sketch_conic": ("Start point", "Intersection of tangent lines", "End point"),
}
DIMENSIONS = {
    "width": "W",
    "height": "H",
    "diameter": "Ø",
    "radius": "R",
    "x2": "End X",
    "y2": "End Y",
    "major": "Major",
    "minor": "Minor",
}


class SketchTask(Task):
    def __init__(self, window, uid=None, plane=None, caller=None, *, direct=False):
        super().__init__(window, "sketch", uid, apply=caller is None)
        self.caller = caller
        self.preview_q = self.d.result.quantities
        history = self.d.design[self.d.target]["features"]
        record = index(history)[uid] if uid else getattr(caller, "nested", None)
        args = record["args"] if record else {}
        self.elements = deepcopy(args.get("elements", []))
        # Earlier files named point supports by their element positions. Retain
        # those names through deletion and never recycle one on a later edit.
        self.next_anchor = args.get("next_anchor", 1)
        for i, e in enumerate(self.elements, 1):
            if e["type"] == "sketch_point":
                anchor = e.setdefault("anchor", i)
                if str(anchor).isdecimal():
                    self.next_anchor = max(self.next_anchor, int(anchor) + 1)
        self.solved = deepcopy(self.elements)
        self.relations = deepcopy(args.get("relations", []))
        self.dimensions = deepcopy(args.get("dimensions", []))
        self.dim_fields = []
        self.grips = None
        self.current = None
        self.dims = None
        self.live = self.rapid = None
        self.show_axes = True
        self.show_grid = True
        self.snap_grid = False
        self.mode_bar = self.return_camera = None
        self.points_pending = False
        self.overlay = Overlay(self)
        self.pick_role = ""
        self.previous_filter = None
        self.clicks = []
        self.drawing = False
        self.ok.setText("Finish Sketch")
        self.setup = None
        self.name = self.field(
            "name",
            record["name"] if record else f"Sketch {1 + sum(r['op'] == 'sketch' for r in history)}",
        )
        planes = window.frame_options("plane", exclude=uid)
        placing = not record and not direct
        if placing:
            planes = [("", "Select plane or face"), *planes]
        chosen = args.get("plane", plane or ("" if placing else "ABS.XY"))
        if ":Face" in chosen:
            chosen = window.face_support(chosen)
        if chosen not in dict(planes):
            planes = [(chosen, "Missing support · reselect"), *planes]
        self.field("plane", chosen, planes)
        horizontal = args.get("horizontal", "")
        axes = [("", "Plane X"), *window.frame_options("axis", exclude=uid)]
        if horizontal not in dict(axes):
            axes.append((horizontal, "Missing axis · reselect"))
        self.field("horizontal", horizontal, axes)
        origin = args.get("origin", "")
        points = [("", "Plane origin"), *window.frame_options("point", exclude=uid)]
        if origin not in dict(points):
            points.append((origin, "Missing point · reselect"))
        self.field("origin", origin, points).setToolTip("Project this point onto the support plane")
        self.flip_normal = self.field(
            "flip_normal", args.get("flip_normal", False), text="Reverse normal"
        )
        self.form.takeRow(self.flip_normal)
        self.plane_pick = button("Plane", lambda: self.arm("plane"))
        self.face_pick = button("Face", lambda: self.arm("face"))
        self.axis_pick = button("Axis", lambda: self.arm("horizontal"))
        self.origin_pick = button("Origin", lambda: self.arm("origin"))
        self.origin_pick.setCheckable(True)
        self.plane_pick.setCheckable(True)
        self.face_pick.setCheckable(True)
        self.axis_pick.setCheckable(True)
        self.look = button("Look at plane", self.orient)
        self.form.addRow(row(self.plane_pick, self.face_pick, self.axis_pick, self.origin_pick))
        self.form.addRow(row(self.flip_normal, self.look))
        placement.install(self, args)
        if uid:
            self.plane_pick.setText("Reattach")
            self.plane_pick.setToolTip(
                "Change the support while keeping local dimensions and orientation controls"
            )
        self.add = combo([("", "Add geometry…"), *((k, title(k)) for k in ELEMENTS)])
        self.add.currentIndexChanged.connect(lambda: self.tool(self.add.currentData()))
        self.selection = combo([])
        self.selection.currentIndexChanged.connect(self.select)
        self.remove = button("Delete", self.delete_element)
        self.form.addRow(row(self.selection, self.remove))
        self.redraw = button("Pick again", self.redraw_element)
        self.form.addRow(row(self.add, self.redraw))
        self.method = combo([])
        self.icon_palette = MethodPalette(self.window, self.method)
        self.method.currentIndexChanged.connect(self.method_changed)
        self.form.addRow("Placement", self.method)
        self.snap = QCheckBox("Snap")
        self.snap.setChecked(True)
        self.snap.setToolTip(
            "Snap to points, curves and directions. Pick just outside a circle for a tangent.\n"
            "Hold Shift to draw horizontally or vertically. Hold Alt for free placement."
        )
        self.use_values = button("Use values", self.accept_fields)
        self.back = button("Back", self.back_point)
        self.infer = QCheckBox("Infer")
        self.infer.setChecked(True)
        self.infer.setToolTip(
            "Keep unambiguous snaps as relations. Turn off to review each suggestion before keeping it."
        )
        self.form.addRow(row(self.snap, self.infer, self.back, self.use_values))
        self.chain = LineChain(self)
        self.quick = Quick(self)
        self.suggestions = combo([])
        self.suggestions.currentIndexChanged.connect(lambda _: window.view.update())
        self.suggestions.setMinimumWidth(42)
        self.keep_suggestion = button("Keep", lambda: self.suggestion(True))
        self.skip_suggestion = button("Ignore", lambda: self.suggestion(False))
        self.suggestion_row = row(self.suggestions, self.keep_suggestion, self.skip_suggestion)
        self.form.addRow(self.suggestion_row)
        self.form.setRowVisible(self.suggestion_row, False)
        self.open_path = button("End open", lambda: self.end_path(False))
        self.close_path = button("Close loop", lambda: self.end_path(True))
        self.path_row = row(self.open_path, self.close_path)
        self.form.addRow(self.path_row)
        self.help = label("")
        self.form.addRow(self.help)
        self.dimension_button = button("Rapid Dimension  D", lambda: self.tool("rapid_dimension"))
        self.axes_button = button("Axes", lambda: self.tool("sketch_axes"))
        self.axes_button.setCheckable(True)
        self.axes_button.setChecked(True)
        self.grid_button = button("Grid", lambda: self.tool("sketch_grid"))
        self.grid_button.setToolTip("Show the sketch grid. Right-click in the view to enable grid snapping.")
        self.grid_button.setCheckable(True)
        self.grid_button.setChecked(True)
        self.form.addRow(row(self.dimension_button, self.axes_button, self.grid_button))
        self.navigator = Navigator(self)
        self.references = References(self)
        self.validate_profile = button("Validate profile", self.check_profile)
        self.find_relations = button("Find relations", self.find_matches)
        self.find_relations.setToolTip(
            "Review unambiguous relations at the current position of the selected geometry."
        )
        self.form.addRow(row(self.validate_profile, self.find_relations))
        self.findings = combo([])
        self.findings.currentIndexChanged.connect(self.mark_issue)
        self.form.addRow(self.findings)
        self.form.setRowVisible(self.findings, False)
        self.rules = Rules(self)
        self.rules.new.clicked.connect(lambda: self.rules.window().activateWindow())
        self.modify = Modify(self)
        all_fields = {k: v for values in ELEMENTS.values() for k, v in values.items()}
        self.geometry_fields = tuple(all_fields)
        for key, value in all_fields.items():
            widget = self.field(
                key,
                value,
                text={
                    "start": "Start °",
                    "end": "End °",
                    "rotation": "Rotation °",
                    "major": "Major radius",
                    "minor": "Minor radius",
                }.get(key),
            )
            attach(widget, dimension(key), self.quantities)
        self.field("construction", False, text="Construction only")
        self._load(0 if self.elements else None, "rectangle")
        if placing:
            from .sketch_tools.setup import CreateSketch
            self.setup = CreateSketch(self)

    def start(self):
        if self.setup or self.window.view.perspective:
            self.remember_camera()
            self.window.view.set_perspective(False)
        if self.setup:
            return self.setup.start()
        self.start_editing()
        if self.caller and self.elements:
            self.enter_sketch()

    def start_editing(self):
        self.window.show_sketch_tab()
        self.window.view.overlay = self.overlay
        self.rapid = Rapid(self)
        self.live = LiveInput(self)
        self.live.reset()
        self.grips = Grips(self)
        self.attach_dimensions()
        self.mode_bar = SketchMode(self)
        super().start()
        self.focus_canvas()

    def remember_camera(self):
        view = self.window.view
        if self.return_camera is None:
            self.return_camera = (
                view.camera, view.focus, QPointF(view.pan), view.scale, view.perspective,
                getattr(view, "_fitted", None), getattr(view, "_fit_extents", None),
            )

    def enter_sketch(self):
        """Direct activation edits in the view. Explicit Edit still offers the setup panel."""
        self.remember_camera()
        view = self.window.view
        self.window.command_host.hide()
        view.set_perspective(False)
        if self.overlay.paths:
            from core.frames import Frame, ZERO

            frame = self.frame()
            view.camera = Frame(ZERO, frame.x, frame.y, frame.z)
            # Include defining points, translated origins and a margin for
            # dimensions. A remote component must not shrink the sketch.
            coordinates = [
                p for _, points, stroke, _ in self.overlay.paths for path in (points, stroke)
                for p in path
            ]
            bounds = []
            for values in zip(*coordinates):
                lo, hi = min(values), max(values)
                pad = (hi - lo) / 6
                bounds.append((lo - pad, hi + pad))
            if bounds:
                view.fit(positions=[
                    frame.point((x, y, 0)) for x in bounds[0] for y in bounds[1]
                ])
        else:
            placement.orient_to_support(self)
        self.focus_canvas()
        self.prompt()

    def show_parameters(self):
        host = self.window.command_host
        if host.isHidden() or host.is_collapsed():
            host.recover()

    def begin_constraint(self, kind=None):
        if self.clicks or self.points_pending or self.live.locked():
            self.window.prompt.setText("Finish the current picks or discard them before constraining.")
            return
        if self.quick.mode:
            self.quick.end()
        if self.chain.profile:
            self.chain.stop()
        self.rapid.end()
        if self.drawing and self.elements:
            self._load(len(self.elements) - 1)
        self.arm("")
        self.show_parameters()
        self.rules.begin(kind)
        QTimer.singleShot(0, self, lambda: self.scroll.ensureWidgetVisible(self.rules))
        self.focus_canvas()

    def focus_canvas(self):
        view = self.window.view
        view.window().activateWindow()
        view.setFocus()

    def report(self, message):
        self.feedback.setText(str(message))
        self.window.prompt.setText(str(message))

    def advance_selection(self):
        if self.setup:
            return False
        if self.quick.mode:
            self.quick.advance()
            return True
        if self.rules.target is not None:
            self.window.prompt.setText("Pick a constraint reference or press Esc to stop selecting.")
            return True
        if self.drawing and not self.live.isHidden() and self.live.locked():
            self.live.accept()
            return True
        if self.chain.first is not None:
            if not self.chain.profile and self.chain.enabled.isChecked():
                self.chain.enabled.setChecked(False)
                return True
            self.chain.stop()
            return True
        if self.drawing and self.open_path.isEnabled() and self.element_type in (
            "polyline", "spline", "pole_spline"
        ):
            self.end_path(False)
            return True
        return False

    def attach_dimensions(self):
        if self.dims:
            self.dims.close()
        for field in self.dim_fields:
            field.deleteLater()
        self.dim_fields = []
        self.dims = SketchDimensions(self)
        for key, text in DIMENSIONS.items():
            self.dims.attach(key, text, self.fields[key])
        for i, r in enumerate(self.dimensions, 1):
            if r.get("suppressed"):
                continue
            field = QLineEdit(str(r.get("value", "")), self)
            field.hide()
            self.dim_fields.append(field)
            reference = bool(r.get("reference"))
            if not reference:
                field.setProperty("dimensionKind", dimension(r["type"]))
            desc = {
                "distance_x": "ΔX",
                "distance_y": "ΔY",
                "angle": "°",
                "sweep": "Sweep °",
                "normal_distance": "Normal",
                "diameter": "Ø",
                "radius": "R",
            }.get(r["type"], title(r["type"]))
            self.dims.attach(
                f"D{i}", f"D{i} · {desc}" + (" (ref)" if reference else ""), field, reference
            )
            if not reference:
                field.textChanged.connect(lambda text, record=r: self.edit_dimension(record, text))
        self.dims.locate({})

    def edit_dimension(self, r, text):
        r["value"] = text
        if self.rules.record() is r:
            self.rules.value.setText(text)
        self.applied = False
        self.refresh()

    def dispose(self):
        for bar in (self.live, self.rapid, self.mode_bar):
            if bar:
                bar.dispose()
        if self.grips:
            self.grips.close()
            self.grips = None
        if self.previous_filter is not None:
            self.window.set_filter(self.previous_filter)
        if self.dims:
            self.dims.close()
            self.dims = None
        if self.window.view.overlay in (self.overlay, self.setup):
            self.window.view.overlay = None
        if self.return_camera:
            view = self.window.view
            (view.camera, view.focus, view.pan, view.scale, view.perspective,
             view._fitted, view._fit_extents) = self.return_camera
            view.changed.emit()
        self.window.view.update()

    def frame(self):
        try:
            return sketch_plane(self.placement(), self.d.active.frames, self.preview_q)
        except KeyError as exc:
            raise ValueError(
                "Select a valid sketch support, origin and horizontal direction"
            ) from exc

    def placement(self):
        args = placement.values(self)
        return self.setup.arguments(args) if self.setup else args

    def orient(self):
        try:
            self.window.view.orient(self.frame())
        except ValueError as exc:
            self.invalid(exc)

    def arm(self, role):
        if role and self.quick.mode:
            self.quick.end()
        if role and self.rapid:
            self.rapid.end()
        self.pick_role = "" if self.pick_role == role else role
        if self.pick_role:
            if self.previous_filter is None:
                self.previous_filter = self.window.filter.currentData()
            self.window.set_filter(
                {"horizontal": "axis", "origin": "point", "source": "all"}.get(
                    self.pick_role, self.pick_role
                )
            )
        elif self.previous_filter is not None:
            self.window.set_filter(self.previous_filter)
            self.previous_filter = None
        self.plane_pick.setChecked(self.pick_role == "plane")
        self.face_pick.setChecked(self.pick_role == "face")
        self.axis_pick.setChecked(self.pick_role == "horizontal")
        self.origin_pick.setChecked(self.pick_role == "origin")
        self.references.edge.setChecked(self.pick_role == "edge")
        self.references.pick.setChecked(self.pick_role == "source")
        if hasattr(self, "input_rows"):
            self.input_rows.update()
        self.overlay.cursor = None
        if self.live:
            self.live.visible_stage()
        self.prompt()

    def graphics_candidates(self, ids, pos):
        return self.setup.candidates(ids, pos) if self.setup else ids

    def take(self, uid):
        if self.pick_role == "source":
            source = self.references.source
            index = source.findData(uid.partition(":")[0])
            if index > 0:
                source.setCurrentIndex(index)
                self.arm("")
            else:
                self.feedback.setText("Select an earlier curve, sheet or solid in the work part")
            return
        if self.pick_role == "edge":
            self.references.add("project", uid)
            return
        role = self.pick_role or (
            self.active if self.active in ("origin", "horizontal") else "plane"
        )
        if role == "face":
            role = "plane"
        try:
            ref = self.window.face_support(uid) if ":Face" in uid else uid
            if not self.set_value(role, ref):
                if role == "plane" and self.setup and self.setup.method.currentData() == "infer":
                    raise ValueError("Select a work-part CSYS, plane or planar face")
                raise ValueError(
                    "Select a work-part plane or planar face"
                    if role == "plane"
                    else "Select a work-part point"
                    if role == "origin"
                    else "Select a work-part axis"
                )
            if self.setup:
                if role == "plane":
                    point = getattr(self.window.selection, "active_point", None)
                    self.setup.corner = self.setup.corner_at(uid, point)
            else:
                self.arm("")
            self.refresh()
        except ValueError as exc:
            if self.setup:
                self.report(exc)
            else:
                self.invalid(exc)

    def method_changed(self, *_):
        if not self.building:
            self.clicks.clear()
            self.overlay.cursor = None
            self.live.reset()
            self.prompt()
            self.refresh()

    def switch_arc_order(self):
        """The circular markers reinterpret the second pick without losing either point."""
        key = self.method.currentData()
        if key not in ("ends", "three") or len(self.clicks) != 2 or self.live.locked():
            return
        if key == "ends" and self.live.history and self.live.history[-1]:
            self.window.prompt.setText("The second point is dimensioned. Use Back to change it.")
            return
        with QSignalBlocker(self.method):
            self.method.setCurrentIndex(self.method.findData("three" if key == "ends" else "ends"))
        self.live.stage()
        self.prompt()

    def tool(self, key):
        if not key or self.building:
            return
        if self.setup and not self.setup.accept():
            return
        if key == "sketch_constraints":
            control = self.mode_bar.constraints
            control.menu().popup(control.mapToGlobal(QPoint(0, 0)))
            return
        if key == "sketch_grid":
            self.show_grid = not self.show_grid
            self.grid_button.setChecked(self.show_grid)
            self.mode_bar.grid.setChecked(self.show_grid)
            self.window.view.update()
            return
        if key not in ("sketch_axes", "sketch_navigator"):
            if self.quick.mode:
                self.quick.end()
            if self.chain.profile:
                self.chain.stop()
        if key in ("quick_trim", "quick_extend"):
            self.show_parameters()
            self.quick.begin(key)
            return
        if key == "sketch_profile":
            self.chain.begin_profile()
            return
        if key == "rapid_dimension":
            self.focus_canvas()
            return self.rapid.end() if self.rapid.active else self.rapid.begin()
        if key == "sketch_axes":
            self.show_axes = not self.show_axes
            self.axes_button.setChecked(self.show_axes)
            self.window.view.update()
            return
        if key == "sketch_navigator":
            hidden = self.window.command_host.isHidden()
            self.show_parameters()
            if hidden and self.navigator.toggle.isChecked():
                self.navigator.browse()
            else:
                self.navigator.toggle.click()
            return
        if key not in ELEMENTS:
            raise ValueError("Choose a sketch tool")
        self._load(None, key)
        self.focus_canvas()

    def select(self, i):
        if not self.building and 0 <= i < len(self.elements):
            if self.quick.mode:
                self.quick.end()
            self.chain.profile = False
            self._load(i)

    def _rows(self):
        self.modify.sync()
        self.references.sync()
        self.selection.blockSignals(True)
        self.selection.clear()
        for i, el in enumerate(self.elements):
            suffix = " · construction" if el.get("construction") else ""
            if "link" in el:
                suffix += " · linked"
            self.selection.addItem(f"{i + 1}   {title(el['type'])}{suffix}")
        if self.current is None:
            self.selection.addItem("New " + title(self.element_type))
        self.selection.setCurrentIndex(len(self.elements) if self.current is None else self.current)
        self.selection.blockSignals(False)
        self.remove.setEnabled(self.current is not None or bool(self.elements))
        self.remove.setText("Discard" if self.current is None else "Delete")

    def _load(self, i, kind=None):
        if self.dims:
            self.dims.events.restore()
        if self.rapid:
            self.rapid.end()
        busy = self.building
        self.building = True
        self.current = i
        self.points_pending = False
        self._drivers = {}
        self.chain.first = None
        self.suggestions.clear()
        self.form.setRowVisible(self.suggestion_row, False)
        self.drawing = i is None
        self.clicks.clear()
        self.overlay.cursor = None
        entry = self.elements[i] if i is not None else {"type": kind}
        self.element_type = entry["type"]
        template = ELEMENTS.get(self.element_type, {})
        driven = "link" in entry or self.element_type in ("trace", "pattern", "corner")
        self.redraw.setEnabled(not driven)
        self.add.setCurrentIndex(0)
        self.method.clear()
        self.method.setProperty("methodKind", self.element_type)
        for key, text in METHODS.get(self.element_type, []):
            diagram = method_icon(symbol(self.element_type, key), dark(self.window))
            self.method.addItem(diagram, text, key)
        for k in self.fields:
            if k in ("name", "construction", *placement.FIELDS):
                continue
            self.show_field(k, k in template)
            if k in template:
                self.fields[k].setEnabled(not driven)
                default = 0 if i is not None and k in ("x", "y") else template[k]
                if i is None and k == "points" and self.element_type in ("spline", "pole_spline"):
                    default = []
                value = entry.get(k, default)
                self.initial[k] = value
                self.set_value(k, value)
        self.set_value("construction", entry.get("construction", False))
        self._rows()
        self.rules.sync()
        self.arm("")
        if self.live:
            self.live.reset()
        if self.dims:
            self.dims.locate({})
        self.building = busy
        if not busy:
            self.refresh()

    def delete_element(self):
        if self.quick.mode:
            self.quick.end()
        if self.current is not None:
            try:
                self.rules.remove_element(self.current)
            except ValueError as exc:
                self.report(exc)
                return
            self.elements.pop(self.current)
            self.applied = False
        i = min(len(self.elements) - 1, self.current or 0) if self.elements else None
        self._load(i, self.element_type if self.element_type in ELEMENTS else "rectangle")

    def redraw_element(self):
        if self.quick.mode:
            self.quick.end()
        self.drawing = not self.drawing if self.current is not None else True
        self.clicks.clear()
        self.overlay.cursor = None
        self.live.reset()
        self.arm("")
        self.refresh()

    def set_value(self, key, value):
        box = self.fields[key]
        if isinstance(box, QPlainTextEdit):
            text = (
                value
                if isinstance(value, str)
                else "\n".join(", ".join(map(str, pt)) for pt in value)
            )
            box.setPlainText(text)
            return True
        return super().set_value(key, value)

    def assign_anchors(self, elements):
        for i, e in enumerate(elements):
            if e["type"] != "sketch_point" or "anchor" in e:
                continue
            if i < len(self.elements) and self.elements[i]["type"] == "sketch_point":
                e["anchor"] = self.elements[i]["anchor"]
            else:
                e["anchor"] = max(i + 1, self.next_anchor)
                self.next_anchor = e["anchor"] + 1

    def put(self, entry):
        i = self.current if self.current is not None else len(self.elements)
        updated = self.elements[:]
        updated[i : i + 1] = [entry]
        self.assign_anchors(updated)
        self.elements = updated
        self.current = i
        self.applied = False

    def suggestion(self, keep):
        record = self.suggestions.currentData()
        if not record:
            return
        self.suggestions.removeItem(self.suggestions.currentIndex())
        self.form.setRowVisible(self.suggestion_row, bool(self.suggestions.count()))
        if keep:
            if (
                not self.change
                or self.current is None
                or record not in infer(self.rules.local(), self.current)
            ):
                self.feedback.setText("The geometry changed. Pick a relation for its new position.")
                return
            if any(
                r["type"] == record["type"] and r["refs"] == record["refs"] for r in self.relations
            ):
                self.feedback.setText("This relation is already in the sketch.")
                return
            self.relations.append(record)
            self.rules.changed("R" + str(len(self.relations)))

    def find_matches(self):
        if self.current is None or not self.change:
            return
        candidates = infer(self.rules.local(), self.current)
        found = [
            r
            for r in candidates
            if not any(
                old["type"] == r["type"] and set(old["refs"]) == set(r["refs"])
                for old in self.relations
            )
        ]
        self.offer(found)
        if found:
            self.scroll.ensureWidgetVisible(self.suggestions)
            self.feedback.setText(
                "Review the highlighted suggestion. Keep adds a relation to the sketch."
            )
        else:
            self.feedback.setText("No new unambiguous relations on this element.")
        self.window.view.update()

    def offer(self, records):
        self.suggestions.clear()
        for r in records:
            option = title(r["type"]) + "  " + ", ".join(r["refs"])
            self.suggestions.addItem(option, r)
        self.form.setRowVisible(self.suggestion_row, bool(records))

    def set_element(self, type, **values):
        # A scripted element is already defined in its local frame.
        if self.setup:
            if not self.value("plane"):
                self.set_value("plane", "ABS.XY")
            if not self.setup.accept():
                raise ValueError(self.feedback.text())
        self._insert(type, values, [])

    def _insert(self, type, values, drivers, joins=()):
        if type not in ELEMENTS or values.keys() - ELEMENTS[type].keys() - {
            "construction",
            "_turns",
        }:
            raise ValueError("Check the sketch element type and fields")
        entry = {"type": type, **deepcopy(ELEMENTS[type]), **deepcopy(values)}
        adding = self.current is None
        spline_joins = requested_joins(self, entry, drivers)
        self.put(entry)
        joint_rules = [dict(type="coincident", refs=keys) for keys in joins]
        proposals = []
        if adding:
            try:
                local = self.rules.local()[: self.current]
                normalized, params = self.candidate(self.inputs())
                q = Quantities(self.d.units, params)
                local.append(dict(type=type, **resolved(normalized["elements"][self.current], q)))
                proposals = infer(local, self.current)
                from sketching.driving import compatible_inferences

                for joint in joint_rules:
                    if self.infer.isChecked() and dict(joint, inferred=True) in proposals:
                        joint["inferred"] = True
                explicit = [*joins, *(r["refs"] for r in spline_joins)]
                proposals = compatible_inferences(proposals, drivers, explicit)
                if self.infer.isChecked():
                    self.relations.extend(
                        dict(r, automatic=True) for r in self.overlay.proposed(proposals, local)
                    )
            except ValueError:
                pass
        self.relations.extend(joint_rules)
        self.relations.extend(spline_joins)
        self._load(self.current)
        if not self.infer.isChecked():
            self.offer(proposals)

    def accept_fields(self):
        if self.element_type in ("spline", "pole_spline"):
            points = self.value("points")
            minimum = 3 if self.element_type == "spline" and self.value("closed") else 2
            if len(points) < minimum or any(len(pt) != 2 for pt in points):
                self.feedback.setText(f"Enter at least {minimum} rows of X, Y coordinates.")
                return
        self.offer([])
        if self.current is not None and (
            "link" in self.elements[self.current]
            or self.element_type in ("trace", "pattern", "corner")
        ):
            self.elements[self.current]["construction"] = self.value("construction")
            self.applied = False
            self._rows()
            self.refresh()
            return
        entry = {
            "type": self.element_type,
            **{k: self.elements[self.current][k] if k in self._drivers else self.value(k)
               for k in ELEMENTS[self.element_type]},
        }
        if self.current is not None and "_turns" in self.elements[self.current]:
            entry["_turns"] = deepcopy(self.elements[self.current]["_turns"])
        if self.value("construction"):
            entry["construction"] = True
        try:
            self.relations.extend(requested_joins(self, entry))
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self.report(exc)
            return
        self.points_pending = False
        self.put(entry)
        self.drawing = False
        self.live.reset()
        self.clicks.clear()
        self.overlay.cursor = None
        self._rows()
        self.rules.sync()
        self.prompt()
        self.refresh()

    def input_changed(self, *_):
        if self.building:
            return
        if self.setup:
            return self.setup.changed(self.sender())
        if self.dims and self.dims.events.editing is self.sender() and self.sender() is not None:
            return
        if (self.sender() is self.fields["points"]
                and self.element_type in ("spline", "pole_spline")):
            self.points_pending = True
            self.use_values.show()
            self.feedback.setText("Check the coordinates, then choose Use values.")
            self.sync_actions()
            return
        for key, number in self._drivers.items():
            if self.sender() is self.fields[key]:
                self.dims.boxes[number][1].setText(self.fields[key].text())
                return
        if self.sender() in (self.fields[k] for k in ("name", *placement.FIELDS)):
            if self.sender() is not self.name:
                placement.axis(self)
                self.chain.first = None
                self.clicks.clear()
                self.overlay.cursor = None
                self.live.reset()
            super().input_changed()
        elif self.drawing and self.sender() in (self.fields["construction"], self.fields["closed"]):
            self.prompt()
        else:
            self.accept_fields()

    def prompt(self):
        if self.setup:
            return
        kind = self.element_type
        self.chain.show()
        path = kind in ("polyline", "spline", "pole_spline")
        self.form.setRowVisible(self.method, self.drawing and kind in METHODS and not self.chain.profile)
        self.form.setRowVisible(self.path_row, self.drawing and path)
        self.open_path.setEnabled(len(self.clicks) >= 2)
        self.close_path.setEnabled(kind != "pole_spline" and len(self.clicks) >= 3)
        self.redraw.setText(
            "Stop picking" if self.drawing and self.current is not None else "Pick again"
        )
        self.back.setEnabled(bool(self.clicks))
        self.use_values.setVisible(self.points_pending or self.drawing and self.chain.first is None)
        if self.mode_bar:
            self.mode_bar.update_path()
        if self.pick_role:
            msg = {
                "plane": "Pick a plane",
                "face": "Pick an outer planar face",
                "horizontal": "Pick a vertical axis"
                if self.value("vertical_reference")
                else "Pick a horizontal axis",
                "origin": "Pick a point to project onto the support plane",
                "edge": "Pick a work-part edge to project onto the sketch plane",
                "source": "Pick a work-part curve, sheet or solid in the view or navigator",
            }[self.pick_role]
        elif self.drawing:
            method = self.method.currentData()
            key = (
                method
                if method in ("three", "ends", "radius", "oriented", "tangent", "circle_three")
                or (kind == "rectangle" and method == "center")
                else kind
            )
            next_pick = f"Point {len(self.clicks) + 1}" if path else PROMPTS[key][len(self.clicks)]
            if kind == "pole_spline":
                next_pick = f"Pole {len(self.clicks) + 1}"
            msg = f"{title(kind)} · {next_pick}. Pick or type a value. Tab advances, Enter places the point."
            if self.chain.first is not None:
                msg = "Pick the next end or type a value. F6 changes inputs. Snap to the start to close. Esc ends the chain."
            elif self.live and self.live.mode.count() > 1:
                msg += " F6 changes input mode."
            if method in ("three", "ends") and len(self.clicks) == 2:
                msg += " Cross a circular marker to switch the third pick."
        elif not self.elements:
            msg = "Choose a sketch tool to draw on the selected plane."
        elif kind == "pattern":
            msg = "Edit the seed or change the pattern under Modify geometry."
        elif kind == "corner":
            msg = "Change the corner size under Modify geometry. Parent dimensions use the original intersection."
        elif self.current is not None and "link" in self.elements[self.current]:
            msg = "Linked geometry follows its source. Use Project and intersect to replace or detach it."
        elif kind == "trace":
            msg = "Independent section trace. Toggle Construction only to include or exclude it."
        else:
            msg = "Drag points or double-click geometry to dimension it. Use Add geometry to continue."
            if self.relations or self.dimensions:
                msg += (
                    " Numeric fields below are starting values. Dimensions drive the solved result."
                )
        if self.quick.mode:
            msg = self.quick.hint()
        elif self.chain.profile and self.chain.first is not None:
            next_kind = "arc" if self.element_type == "arc" else "line"
            msg = f"Profile · Pick the next {next_kind} end. Right-click or A switches line and arc. Esc ends the profile."
        self.help.setText(msg)
        if hasattr(self.window, "prompt"):
            self.window.prompt.setText(msg)
        self.window.view.update()

    def back_point(self):
        if self.chain.first is not None:
            self.chain.stop()
            return
        if self.clicks:
            self.clicks.pop()
            self.live.stage(self.live.history.pop() if self.live.history else {})
            self.overlay.cursor = None
            self.prompt()
            self.refresh()

    def end_path(self, closed):
        if len(self.clicks) >= (3 if closed else 2):
            try:
                self.complete(self.clicks, closed)
            except (ValueError, RuntimeError, ArithmeticError) as exc:
                self.report(exc)

    def complete(self, points, closed=False, joins=()):
        from sketching.driving import dimensions

        method = self.method.currentData()
        raw = from_picks(
            self.element_type,
            points,
            self.d.units,
            self.method.currentData(),
            closed,
            self.value("sides"),
        )
        if self.value("construction"):
            raw["construction"] = True
        history = list(self.live.history)
        if len(points) > len(history):
            history.append(self.live.locked())
        i = self.current if self.current is not None else len(self.elements)
        records = dimensions(raw, i, method, points, history, self.live.quantities())
        kind = raw.pop("type")
        self._insert(kind, raw, records, joins)
        if method == "oriented":
            # The corner construction is a polyline in the kernel. Keep its
            # rectangle design intent when editing either side or its angle.
            a, b, c, d = (f"{i + 1}.s{k}" for k in range(1, 5))
            self.relations = [
                r
                for r in self.relations
                if not (
                    r.get("inferred")
                    and r["refs"][0] in (b, c, d)
                    and r["type"] in ("horizontal", "vertical", "parallel", "perpendicular")
                )
            ]
            self.relations.extend(
                [
                    dict(type="parallel", refs=[a, c]),
                    dict(type="parallel", refs=[b, d]),
                    dict(type="perpendicular", refs=[a, b]),
                ]
            )
            self.offer([])
            if not records:
                self.rules.changed("R" + str(len(self.relations)))
        if records:
            for record in records:
                existing = next(
                    (
                        j
                        for j, r in enumerate(self.dimensions)
                        if r["type"] == record["type"]
                        and r["refs"] == record["refs"]
                        and not r.get("suppressed")
                    ),
                    None,
                )
                if existing is not None:
                    if "label_offset" in self.dimensions[existing]:
                        record["label_offset"] = self.dimensions[existing]["label_offset"]
                    self.dimensions[existing] = record
                else:
                    self.dimensions.append(record)
            self.rules.changed("D" + str(len(self.dimensions)))

    def continuation(self, end):
        if self.chain.profile and self.solved and self.solved[-1]["type"] == "arc":
            from math import sin, cos
            arc = self.rules.local()[-1]
            x, y = self.chain.last_point()
            sign = 1 if arc["end"] > arc["start"] else -1
            tangent = dict(x=x+sign*sin(arc["end"]), y=y-sign*cos(arc["end"]), x2=x, y2=y)
            return tangent_arc(tangent, end, self.d.units)
        if self.current is not None or not self.solved or self.solved[-1]["type"] != "line":
            raise ValueError("Add an arc directly after a line for tangent continuation")
        return tangent_arc(self.rules.local()[-1], end, self.d.units)

    def hit_element(self, pos):
        """Include isolated points, which have no segments for the stroke picker."""
        view = self.window.view
        hit = self.overlay.pick_index(view, pos)
        for i, _, stroke, _ in self.overlay.paths:
            if len(stroke) != 1:
                continue
            point = view.project(self.frame().point((*stroke[0], 0)))
            if (point - QPointF(pos)).manhattanLength() <= 6:
                if hit is not None and hit != i:
                    raise ValueError("Overlapping elements. Choose the element by number in the panel.")
                hit = i
        return hit

    @property
    def shift_places_point(self):
        """While drawing, Shift constrains the cursor to a sketch axis."""
        return (
            self.drawing and not self.pick_role and self.rules.target is None
            and not self.quick.mode and not self.rapid.active
        )

    def place_from_view(self, pos):
        if self.pick_role:
            return False
        try:
            if self.quick.mode and self.rules.target is None:
                self.quick.pick(pos)
                return True
            if self.rapid.active:
                self.rapid.pick(pos)
                return True
            if self.rules.target is not None:
                ref = pick(self, pos)
                if ref is None:
                    raise ValueError("Pick a compatible reference or choose one in the panel.")
                self.rules.choose(ref)
                return True
            if not self.drawing:
                hit = self.hit_element(pos)
                if hit is not None:
                    self.select(hit)
                    self.navigator.highlight(f"E{hit + 1}")
                return True
            point, hint = self.live.cursor(*self.overlay.point(self.window.view, pos))
            self.place_point(point, hint)
        except ValueError as exc:
            self.report(exc)
        return True

    def place_point(self, point, hint=""):
        try:
            self.overlay.remember(point, hint)
            if (self.chain.profile and self.chain.first is not None and self.clicks
                    and point == self.clicks[-1]):
                self.chain.switch_segment()
                return True
            if self.method.currentData() == "tangent":
                first = self.chain.first
                raw = self.continuation(point)
                if self.value("construction"):
                    raw["construction"] = True
                index = len(self.elements)
                joined = [f"{index + 1}.start", f"{index}.end"]
                from sketching.driving import dimensions

                records = dimensions(
                    raw, index, "tangent", [point], [self.live.locked()], self.live.quantities()
                )
                self._insert(raw.pop("type"), raw, records)
                self.offer([])
                if not any(
                    r["type"] == "coincident" and r["refs"] == joined for r in self.relations
                ):
                    self.relations.append(dict(type="coincident", refs=joined))
                self.relations.append(dict(type="tangent", refs=[str(index), str(index + 1)]))
                closed = (self.chain.profile and first is not None and index-first >= 2
                          and point == (self.rules.local()[first]["x"],self.rules.local()[first]["y"]))
                if closed:
                    self.relations.append(dict(type="coincident",
                                               refs=[f"{index+1}.end", f"{first+1}.start"]))
                self.dimensions.extend(records)
                if records:
                    self.attach_dimensions()
                self.rules.sync()
                self.refresh()
                if self.chain.profile and first is not None:
                    if closed or not self.change:
                        self.chain.profile = False
                        self.prompt()
                    else:
                        self.chain.continue_line(first)
                return True
            pts = self.overlay.clicks(point) + [point]
            if self.element_type == "arc" and len(pts) == 2 and pts[0] == pts[1]:
                raise ValueError("Choose two distinct arc points.")
            if self.method.currentData() == "circle_three" and point in self.clicks:
                raise ValueError("Choose three distinct points on the circle.")
            if self.element_type in ("polyline", "spline", "pole_spline"):
                if (
                    self.element_type != "pole_spline"
                    and len(self.clicks) >= 3
                    and point == self.clicks[0]
                ):
                    self.end_path(True)
                    return True
                if self.clicks and point == self.clicks[-1]:
                    raise ValueError("Pick a different next point or end the path")
            elif self.element_type == "sketch_point" or len(pts) == (
                3
                if self.element_type in ("slot", "arc", "sketch_ellipse", "sketch_conic")
                or self.method.currentData() in ("oriented", "circle_three")
                else 2
            ):
                self.chain.place(pts)
                return True
            self.clicks[:] = pts
            self.live.history.append(self.live.locked())
            self.live.stage()
            self.overlay.cursor = None
            self.prompt()
            self.refresh()
        except ValueError as exc:
            self.report(exc)
        return True

    def inputs(self):
        return dict(
            **self.placement(),
            **({"next_anchor": self.next_anchor} if self.next_anchor > 1 else {}),
            elements=deepcopy(self.elements),
            relations=deepcopy(self.relations),
            dimensions=deepcopy(self.dimensions),
        )

    def quantities(self):
        return self.preview_q

    def parameters(self):
        if hasattr(self.caller, "dimension_parameters"):
            return self.caller.dimension_parameters().copy()
        return self.d.meta["parameters"]

    def candidate(self, raw):
        params = self.parameters()
        return normalize(raw, params), params

    def plan_sketch(self, raw):
        args, params = self.candidate(raw)
        return self.d.plan_feature("sketch", self.value("name"), args, self.uid, parameters=params)

    def prepare(self):
        return self.plan_sketch(self.inputs())

    def mark_issue(self, *_):
        item = self.findings.currentData()
        self.overlay.issues = item["points"] if item else []
        if item:
            self.feedback.setText(
                item["message"]
                + (" · Open profiles can drive sheets." if item["kind"] == "gap" else "")
            )
        self.window.view.update()

    def check_profile(self):
        from sketching.validation import profile
        import Part

        try:
            issues = profile(self.solved, self.preview_q)
        except (Part.OCCError, ValueError, RuntimeError) as exc:
            self.feedback.setText(str(exc))
            return
        self.findings.clear()
        for item in issues:
            self.findings.addItem(item["message"], item)
        self.form.setRowVisible(self.findings, bool(issues))
        if not issues:
            self.feedback.setText("Closed profile. No gaps, overlaps or crossings found.")
        self.mark_issue()

    def sync_drivers(self):
        """Edit a directly dimensioned size at its source, preserving the solver seed."""
        if self.current is None or self.drawing:
            self._drivers = {}
            return
        entry = self.elements[self.current]
        drivers = {}
        for i, record in enumerate(self.dimensions, 1):
            key = record["type"]
            if (key in ("width", "height", "diameter", "radius") and key in entry
                    and record["refs"] == [str(self.current+1)]
                    and not record.get("suppressed") and not record.get("reference")):
                drivers[key] = f"D{i}"
        for key in drivers.keys() | self._drivers.keys():
            field = self.fields[key]
            value = self.dimensions[int(drivers[key][1:])-1]["value"] if key in drivers else entry[key]
            if field.text() != str(value):
                with QSignalBlocker(field):
                    field.setText(str(value))
        self._drivers = drivers

    def refresh(self):
        if self.building:
            return
        if self.setup:
            return self.setup.refresh()
        self.quick.reset()
        self.sync_drivers()
        self.findings.clear()
        self.form.setRowVisible(self.findings, False)
        if self.elements:
            super().refresh()
        self.solved = self.elements
        result = None
        if self.elements and self.change:
            self.preview_q = self.change.result.quantities
            result = self.change.model.parts[self.d.target].sketches[self.change.uid]
            self.solved = result["elements"]
            if self.chain.first is not None and self.clicks:
                self.clicks[0] = self.chain.last_point()
                self.live.update_cursor()
            self.rules.summary(result)
        else:
            from sketching.references import resolve

            self.preview_q = self.d.result.quantities
            try:
                clean, params = self.candidate(self.inputs())
                self.preview_q = Quantities(self.d.units, params)
                self.solved = clean["elements"]
                if any("link" in el for el in self.elements):
                    self.solved = resolve(
                        clean, self.d.active.shapes, self.frame(), self.preview_q
                    )["elements"]
            except ValueError:
                pass
        if (
            self.current is not None
            and self.current < len(self.solved)
            and "link" in self.solved[self.current]
        ):
            entry = self.solved[self.current]
            self.building = True
            try:
                for k in ELEMENTS.get(entry["type"], {}):
                    self.set_value(k, entry[k])
            finally:
                self.building = False
        self.overlay.update_geometry()
        self.find_relations.setEnabled(
            bool(self.change and self.current is not None and not self.drawing)
        )
        self.navigator.sync(
            result, self.feedback.text() if self.elements and not self.change else ""
        )
        if self.mode_bar:
            self.mode_bar.status(result)
        if self.elements:
            try:
                frame = self.frame()
                values = {}
                if (
                    self.current is not None
                    and self.element_type not in ("trace", "pattern", "corner")
                    and "link" not in self.solved[self.current]
                ):
                    el = self.solved[self.current]
                    _, _, anchors = geometry(el["type"], resolved(el, self.preview_q))
                    controlled = {
                        r["type"]
                        for r in self.relations + self.dimensions
                        if not r.get("suppressed")
                        and not r.get("reference")
                        and any(k.partition(".")[0] == str(self.current + 1) for k in r["refs"])
                    }
                    for k, (a, b) in anchors.items():
                        if controlled and not (
                            self.element_type == "rectangle"
                            and controlled <= {"width", "height"}
                            and k not in controlled
                        ):
                            continue
                        dx, dy = (-53, 0) if k in ("height", "y2") else (0, 40)
                        values[k] = (frame.point((*a, 0)), frame.point((*b, 0)), dx, dy)
                if self.change:
                    self.rules.callouts(values, frame)
                elif self.dimensions:
                    return
                self.dims.locate(values)
            except (ValueError, KeyError, IndexError):
                pass  # Keep the active callout focused during incomplete expressions.
        if not self.elements:
            try:
                self.frame()
            except ValueError as exc:
                self.invalid(exc)
                return
            self.change = None
            self.apply.setEnabled(False)
            self.ok.setEnabled(False)
            self.window.display()
            self.feedback.setStyleSheet("")
            self.feedback.setText(
                "Pick the next point or click Back."
                if self.clicks
                else "Draw the first element or enter dimensions and choose Use values."
                if self.drawing
                else "Choose a sketch tool to draw on the selected plane."
            )
            return
        if self.clicks:
            self.change = None
            self.apply.setEnabled(False)
            self.ok.setEnabled(False)
            self.feedback.setText("Complete this element or discard the unfinished picks.")
        self.sync_actions()

    def pending_pick(self):
        if self.setup:
            return True
        return bool(self.points_pending or self.clicks or self.rapid.active or (self.drawing and self.live.locked())
                    or self.chain.profile and self.chain.first is not None)

    def sync_actions(self):
        ready = not self.pending_pick() and bool(self.change or self.applied)
        self.ok.setEnabled(ready)
        self.apply.setEnabled(ready and bool(self.change) and not self.applied)

    def status(self, c):
        shape = c.model.parts[self.d.target].shapes[c.uid]
        result = c.model.parts[self.d.target].sketches[c.uid]
        state = "Closed profile" if all(w.isClosed() for w in shape.Wires) else "Open profile"
        count = len(shape.Edges)
        msg = (
            f"{state}   ·   {count} edge" + ("s" if count != 1 else "")
            if count
            else "Sketch points"
        )
        dof = result["dof"]
        msg += f"\n{dof} DOF · " + ("Free" if dof else "Fully defined")
        if result["redundant"]:
            msg += " · Redundant " + ", ".join(result["redundant"])
        return msg

    def apply_now(self, close=False):
        if self.setup:
            if close:
                self.setup.accept()
            return
        if self.pending_pick():
            return
        if self.caller is None:
            super().apply_now(close)
        elif self.change:
            if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
                self.invalid("Stale sketch. Cancel and reopen it.")
                return
            existing = getattr(self.caller, "nested", None)
            self.window.finish_sketch(
                feature(
                    "sketch",
                    self.value("name"),
                    self.inputs(),
                    existing["id"] if existing else None,
                )
            )

    def after_commit(self, uid, close):
        newly_placed = self.uid is None and self.return_camera is not None
        if self.quick.mode:
            self.quick.end()
        self.uid = uid
        if not close:
            # The new expressions now belong to the project. Keep their names
            # in the live editor so a following Apply won't redeclare them.
            args = index(self.d.design[self.d.target]["features"])[uid]["args"]
            self.elements = args["elements"]
            self.dimensions = args["dimensions"]
            placement.committed(self, args)
            self.preview_q = self.d.result.quantities
            self.attach_dimensions()
            self._load(self.current, self.element_type)
        super().after_commit(uid, close)
        if newly_placed and close:
            placement.reveal_if_outside(self.window, uid)
