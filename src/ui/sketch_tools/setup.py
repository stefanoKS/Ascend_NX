"""Create Sketch is a support pick. Drawing starts only when that support is accepted."""

from PySide6.QtCore import QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QIcon, QPen, QPolygonF

from core.cad_values import point
from core.feature_inputs import sketch_plane
from core.frames import dot, sub
from core.units import Quantities
from .geometry import intersect
from ui.editor import combo
from ui.selection.inference import prefer_model_csys
from . import placement


class CreateSketch:
    """Temporarily expose only the support group in the existing command host."""

    def __init__(self, task):
        self.task = t = task
        self.w = t.window
        self.filters = self.w.filters.snapshot()
        self.frame = self.corner = self.pointer = None
        self.corners = {}
        t.drawing = False
        t.heading.setText("Create Sketch")
        t.ok.setText("OK")
        t.apply.hide()
        t.window_key = "create_sketch"
        t.setFixedWidth(368)

        form = t.form
        self.pick_buttons = t.plane_pick.parentWidget()
        first_tool = t.selection.parentWidget()
        form.setRowVisible(self.pick_buttons, False)
        form.setRowVisible(t.pose_button, False)
        # Use the very same reference controls, options menu and validation as
        # Reattach. The three choices below never enter the model as labels.
        def option(before, name, choices):
            control = combo(choices)
            control.setAccessibleName(name)
            control.setMinimumWidth(60)
            form.insertRow(form.getWidgetPosition(t.fields[before])[0], name, control)
            return control

        self.method = option("plane", "Plane Method", [("infer", "Inferred"), ("new", "New Plane")])
        self.direction = option("horizontal", "Reference", [
            ("horizontal", "Horizontal"), ("vertical", "Vertical"),
        ])
        self.origin = option("origin", "Origin Method", [
            ("infer", "Inferred"), ("point", "Specify Point"), ("work", "Use Work Part Origin"),
        ])
        self.point_ref = t.value("origin")
        # A whole CSYS is a shortcut to its XY plane, including the frame's
        # axes and origin. Only that existing plane reference is persistent.
        plane = t.fields["plane"]
        self.systems = {uid: title for uid, title in self.w.frame_options("csys")
                        if plane.findData(uid + ".XY") >= 0}
        # Keep the principal direction readable in the compact value cell.
        for i in range(plane.count()):
            uid, _, suffix = plane.itemData(i).partition(".")
            if uid in self.systems and uid != "ABS" and suffix in ("XY", "YZ", "ZX"):
                plane.setItemData(i, plane.itemText(i), Qt.ToolTipRole)
                plane.setItemText(i, f"{self.systems[uid]} · {suffix}")
        self.system_choices(True)
        selected = self.w.view.selected
        if not t.caller and not t.value("plane") and selected in self.systems:
            t.set_value("plane", selected + ".XY")
        form.labelForField(t.fields["plane"]).setText("Specify CSYS")
        form.setRowVisible(t.fields["origin"], False)
        self.geometry = []
        for i in range(form.getWidgetPosition(first_tool)[0], form.rowCount()):
            if form.isRowVisible(i):
                self.geometry.append(form.itemAt(i, form.ItemRole.FieldRole).widget())
                form.setRowVisible(i, False)
        form.split_sections([(self.method, "Sketch CSYS", True)], tail=first_tool)
        self.direction.currentIndexChanged.connect(
            lambda: t.fields["vertical_reference"].setChecked(self.direction.currentData() == "vertical")
        )
        self.method.currentIndexChanged.connect(self.change_method)
        self.origin.currentIndexChanged.connect(self.change_origin)

    def start(self):
        t = self.task
        t.building = False
        self.w.view.overlay = self
        # The host replaces text labels with native pick rows on presentation.
        t.show_field("origin", False)
        t.input_rows.arm("plane")
        t.refresh()
        t.focus_canvas()

    def system_choices(self, inferred):
        """Offer whole systems only while placing an Inferred sketch."""
        t = self.task
        plane = t.fields["plane"]
        with QSignalBlocker(plane):
            blank = plane.findData("")
            if blank >= 0:
                plane.setItemText(blank, "CSYS, plane or face" if inferred else "Select plane or face")
            for uid, title in self.systems.items():
                index = plane.findData(uid)
                if inferred and index < 0:
                    plane.addItem(title, uid)
                elif not inferred and index >= 0:
                    plane.removeItem(index)
        if hasattr(t, "input_rows"):
            row = t.input_rows.rows["plane"]
            row.kinds = t.input_rows.kinds("plane", plane)
            row.setText("Specify CSYS" if inferred else "Plane")
            if t.pick_role == "plane":
                t.input_rows.arm("plane")

    def change_method(self):
        t = self.task
        self.system_choices(self.method.currentData() == "infer")
        t.pose_button.setChecked(self.method.currentData() == "new")
        placement.show(t)
        t.show_field("vertical_reference", False)
        t.refresh()

    def change_origin(self):
        t = self.task
        self.corner = None
        method = self.origin.currentData()
        point = method == "point"
        t.show_field("origin", point)
        # ABS.O is definition-local, even when editing a transformed occurrence.
        # The native sketch projects this point onto its current support.
        with QSignalBlocker(t.fields["origin"]):
            t.set_value("origin", {"point": self.point_ref, "work": "ABS.O"}.get(method, ""))
        t.input_rows.rows["origin"].sync()
        t.input_rows.arm("origin" if point else "plane")
        t.refresh()

    def changed(self, source):
        t = self.task
        if source is t.fields["plane"]:
            self.corner = None
            uid = t.value("plane")
            if uid in self.systems:
                with QSignalBlocker(source):
                    t.set_value("plane", uid + ".XY")
        if source is t.fields["origin"]:
            self.point_ref = t.value("origin")
            if self.point_ref:
                self.origin.setCurrentIndex(self.origin.findData("point"))
        if source is t.fields["vertical_reference"]:
            self.direction.setCurrentIndex(int(t.value("vertical_reference")))
        if source in (t.fields[k] for k in placement.SIZES) and not t.pose_button.isChecked():
            self.method.setCurrentIndex(self.method.findData("new"))
        placement.axis(t)
        t.refresh()

    def refresh(self):
        """Resolve the exact frame now, before any sketch geometry exists."""
        t = self.task
        t.apply.setEnabled(False)
        t.ok.setEnabled(False)
        self.frame = None
        if t.pick_role:
            t.active = t.pick_role
        t.input_rows.update()
        if not t.value("horizontal"):
            t.input_rows.rows["horizontal"].pick.setIcon(QIcon())
        self.w.view.update()
        t.feedback.setStyleSheet("")
        if not t.value("plane"):
            t.report("Select a CSYS, plane or planar face, then choose OK."
                     if self.method.currentData() == "infer" else "Select a plane or planar face, then choose OK.")
            return
        if self.origin.currentData() == "point" and not t.value("origin"):
            t.report("Select a point for the sketch origin.")
            return
        try:
            if (t.d.owner, t.d.revision, t.d.work) != t.epoch:
                raise ValueError("Stale sketch. Cancel and reopen it.")
            # A caller may refer to dimensions that this sketch will declare.
            # Resolve its other expressions only for a typed relative placement.
            t.preview_q = t.d.result.quantities
            if self.method.currentData() == "new" and any(k in t.placement() for k in placement.SIZES):
                _, params = t.candidate(t.inputs())
                t.preview_q = Quantities(t.d.units, params)
            self.frame = t.frame()
        except (ValueError, KeyError, ArithmeticError) as exc:
            t.invalid(exc)
            return
        t.ok.setEnabled(True)
        if self.corner is not None and self.method.currentData() == "infer":
            args = t.placement()
            t.feedback.setText(f"Corner captured as fixed offsets.\nX {args['plane_dx']}   Y {args['plane_dy']}")
            self.w.prompt.setText("Choose OK to start sketching.")
        else:
            t.report("Choose OK to start sketching.")

    def accept(self):
        t = self.task
        self.refresh()
        if self.frame is None:
            return False
        # No native operation or model change here. Keep one undo for Finish
        # or for the outer feature, including its pending section.
        accepted = t.placement()
        t.building = True
        t.setup = None
        t.arm("")
        t.active = t.input_rows.armed = ""
        t.input_rows.update()
        self.w.filters.restore(self.filters)
        self.w.view.set_hover("")
        self.w.command_host.hide()
        t.heading.setText("Sketch parameters")
        t.ok.setText("Finish Sketch")
        t.ok.setEnabled(False)
        t.apply.setVisible(t.caller is None)
        plane = t.fields["plane"]
        with QSignalBlocker(plane):
            blank = plane.findData("")
            if blank >= 0:
                plane.removeItem(blank)
        self.system_choices(False)
        for control in (self.method, self.direction, self.origin):
            t.form.setRowVisible(control, False)
        t.form.setRowVisible(self.pick_buttons, True)
        t.form.setRowVisible(t.pose_button, True)
        t.show_field("origin", True)
        if not t.pose_button.isChecked():
            for key in placement.SIZES:
                t.set_value(key, accepted.get(key, 0))
            t.pose_button.setChecked(bool(self.corner or t.value("vertical_reference") or t.value("reverse_reference")))
        placement.show(t)
        for field in self.geometry:
            t.form.setRowVisible(field, True)
        t.selection.clear()
        t.selection.setPlaceholderText("Choose a sketch tool")
        t.redraw.setEnabled(False)
        for key in t.geometry_fields:
            t.show_field(key, False)
        t.start_editing()
        t.enter_sketch()
        return True

    def candidates(self, ids, pos):
        """Do not infer the back of a body through its front surface."""
        view = self.w.view
        if self.task.pick_role != "plane":
            return ids
        if self.method.currentData() == "infer":
            ids = prefer_model_csys(self.w, ids, whole=True)
            # The origin marker selects the entire system. Its own plane
            # patches meet there. Keep any unrelated overlapping objects.
            centers = self.systems.keys() & set(ids)
            if centers:
                ids = [uid for uid in ids if uid in centers or uid.partition(".")[0] not in centers]
        if view.pick_filter not in ("mixed", "face", "all"):
            return ids
        if view.pick_filter == "mixed" and "face" not in view.mixed_types:
            return ids
        front = view.scene.hits(view, pos, "face", front_only=True)
        if not front:
            return ids
        # Keep ties and visible datum overlaps for QuickPick. The triangulation
        # supplies only occlusion, never a saved frame or a point coordinate.
        other = [key for key in ids if ":Face" not in key and key not in self.task.d.active.shapes]
        if other:
            limit = view.scene.rotation_center(view, QPointF(pos))
            if limit is not None:
                other = [key for key in other if self._visible_plane(key, pos, limit)]
        return [*front, *other]

    def _visible_plane(self, key, pos, limit):
        view = self.w.view
        frame = self.task.d.active.frames.get(key)
        if frame is None:
            return False
        try:
            local = intersect(view, frame, QPointF(pos))
        except ValueError:
            return True  # Edge-on. Require a choice instead of discarding it.
        return dot(sub(frame.point((*local, 0)), limit), view.camera.z) >= -1e-7

    def corner_at(self, uid, pos):
        """A vertex snap is deliberately local. A plain face pick keeps the plane origin."""
        if (pos is None or self.task.pick_role != "plane" or ":Face" not in uid
                or self.method.currentData() != "infer" or self.origin.currentData() != "infer"):
            return None
        if uid not in self.corners:
            owner, _, subname = uid.partition(":")
            shape = self.task.d.active.shapes.get(owner)
            if not shape or not subname[4:].isdigit() or not 0 < int(subname[4:]) <= len(shape.Faces):
                return None
            face = shape.getElement(subname)
            self.corners[uid] = {tuple(point(v)) for wire in face.Wires if len(wire.Edges) >= 2
                                 for v in wire.OrderedVertexes}
        points = [xyz for xyz in self.corners[uid]
                  if (self.w.view.project(xyz) - QPointF(pos)).manhattanLength() <= 8]
        return points[0] if len(points) == 1 else None

    def arguments(self, args):
        if self.method.currentData() == "new":
            return args
        for key in placement.SIZES:
            args.pop(key, None)
        if self.corner is not None:
            # Store explicit, inspectable local offsets. A transient vertex
            # index must never become a persistent associative reference.
            base = sketch_plane(args, self.task.d.active.frames)
            x, y, _ = base.local_point(self.corner)
            args.update(plane_dx=f"{x:.15g} mm", plane_dy=f"{y:.15g} mm")
        return args

    def move(self, view, pos):
        self.pointer = QPointF(pos)
        if self.corners or ":Face" in view.hover:
            view.update()

    def clear_hover(self):
        self.pointer = None

    def paint(self, view):
        painter = view.p
        cue = self.corner_at(view.hover, self.pointer)
        if cue is not None:
            pos = view.project(cue)
            painter.save()
            painter.setPen(QPen(QColor("#ce5100"), 2))
            painter.setBrush(QColor("#ffffff"))
            painter.drawEllipse(pos, 5, 5)
            view.tag(pos + QPointF(10, 10), "Corner", "#a43800")
            painter.restore()
        frame = self.frame
        if frame is None:
            return
        painter.save()
        origin = view.project(frame.o)
        if self.method.currentData() == "new":
            half = 65 / view.scale
            corners = [frame.point((i * half, j * half, 0))
                       for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            painter.setPen(QPen(QColor("#077b8f"), 1.5, Qt.DashLine))
            painter.setBrush(QColor(4, 139, 144, 32))
            painter.drawPolygon(QPolygonF([view.project(p) for p in corners]))
        for i, (name, color) in enumerate((("X", "#c44635"), ("Y", "#008054"), ("Z", "#d37010"))):
            pt = tuple(56 / view.scale if k == i else 0 for k in range(3))
            end = view.project(frame.point(pt))
            if (end - origin).manhattanLength() > 5:
                view.arrow(origin, end, color, 2.4)
                view.tag(end + QPointF(2, -8), name, color)
        painter.setPen(QPen(QColor("#d37010"), 2))
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(origin, 4, 4)
        painter.restore()
