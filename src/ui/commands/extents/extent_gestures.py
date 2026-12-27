"""Use one viewport grip for the focused scalar. Keep the ordinary End drag path."""

from math import degrees

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QMenu

from core.feature_inputs import section_plane
from core.frames import along
from core.units import UNITS
from modeling.limits import profile_source
from modeling.extents.limits_wall import offset_guide
from ui.parameters.dimension_inputs import set_number
from ui.viewport.manipulator import Handle


class Gestures(QObject):
    keys = ("start", "end", "draft_angle", "back_angle", "first_offset", "second_offset",
            "section_offset", "thickness", "start_offset", "limit_offset")

    def __init__(self, p):
        super().__init__(p)
        self.p = p
        self.key = "end"
        self.inputs = {p.fields[k]: k for k in self.keys if k in p.fields}
        for field in self.inputs:
            field.installEventFilter(self)
        p.window.view.installEventFilter(self)

    def eventFilter(self, obj, event):
        p = self.p
        if p.window.editor is not p or p.building or p.applied or p.region_picker.running:
            return False
        kind = event.type()
        if obj in self.inputs and kind in (QEvent.Type.FocusIn, QEvent.Type.MouseButtonPress):
            self.key = self.inputs[obj]
            if p.change and p.show_dims.isChecked():
                p.bind_display(p.change)
                p.window.view.update()
        if obj is not p.window.view:
            return False
        if (kind == QEvent.Type.MouseButtonPress and event.button() == Qt.RightButton
                and obj.handle and obj.handle.hit(event.position())):
            self.menu(event.globalPosition().toPoint())
            return True
        # Only intercept a focused auxiliary grip. The ordinary End grip
        # still uses the part task's adjusted signal and unit handling.
        if (kind == QEvent.Type.MouseMove and event.buttons() & Qt.LeftButton
                and getattr(obj.moving, "extent_key", None)):
            grip = obj.moving
            key = grip.extent_key
            n = grip.move(event.position()) * grip.extent_factor
            value = degrees(n) if grip.kind == "rotate" else n / UNITS[p.d.units][0]
            set_number(p, key, value)
            return True
        return False

    def menu(self, pos):
        from .extent_rows import arm

        p = self.p
        menu = QMenu(p)
        menu.setAttribute(Qt.WA_DeleteOnClose)
        menu.addAction("Reverse Direction", p.flip)
        for key in ("start", "end"):
            if p.form.isRowVisible(p.fields[key]):
                menu.addAction("Drag " + key.title(), p.fields[key].setFocus)
            mode = "limit" if key == "end" else "start_limit"
            if p.value(mode) == "Value" and p.form.isRowVisible(p.fields[key]):
                menu.addAction("Snap " + key.title() + " to Object",
                               lambda checked=False, k=key: arm(p, "snap_" + k))
        menu.addAction("Symmetric Value", p.symmetric)
        if p.proposed["output"] == "Solid":
            menu.addSeparator()
            for mode in ("New", "Unite", "Subtract", "Intersect"):
                menu.addAction(mode, lambda checked=False, m=mode: p.set_value("boolean", m))
        menu.popup(pos)

    def bind(self, args, view, axis, model, q):
        p = self.p
        key = self.key
        if not p.form.isRowVisible(p.fields[key]):
            key = self.key = "end"
        factor = 1
        if key == "end":
            if args.get("limit") != "Symmetric":
                return
            factor = 2
        angular = key in ("draft_angle", "back_angle") or (
            p.kind == "revolve" and key in ("start", "end", "start_offset", "limit_offset"))
        if key in ("first_offset", "second_offset", "section_offset", "thickness"):
            if args.get("region", "All") != "All" or args.get("closure", "As drawn") != "As drawn":
                return
            records = dict(p.entries)
            if p.nested:
                records[p.nested["id"]] = p.nested
            plane = section_plane(args, records, model.frames, q)
            guide = offset_guide(profile_source(args, model.shapes, q), plane, args=args, frames=model.frames)
            if not guide:
                return
            a, normal = guide
            axis = along(tuple(a), tuple(-normal if args.get("reverse_section") else normal))
            if key == "thickness":
                factor = 2
        value = q.read(args.get(key, 0), "angle" if angular else "length")
        grip = Handle("rotate" if angular else "translate", axis, value / factor)
        grip.extent_key = key
        grip.extent_factor = factor
        view.handle = grip
