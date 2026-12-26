"""Constraint callouts share panel fields, graphical handles and preview transactions."""

import json
from math import atan2, hypot, pi
import re

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QPushButton

from assembly.constraints.relations import in_parent
from assembly.constraints.constraint_review import (
    fields as fields,
    OFFSET_KINDS as OFFSET_KINDS,
    TURN_KINDS as TURN_KINDS,
)
from assembly.solver import _angle_frame, _azimuth, constraints, MateConflict
from core.design import index
from core.frames import Frame, cross, dot, mul, sub, unit
from core.rigid import compose
from core.units import value_text
from ui.parameters.dimensions import Dimensions
from ui.viewport.manipulator import Handle

NUMBER = re.compile(
    r"\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*(?:mm|cm|m|in|deg|°|rad)?\s*"
)


class Values:
    """Own in-view controls for the lifetime of a constraint task."""

    def __init__(self, panel):
        self.panel = panel
        self.view = panel.window.view
        self.dimensions = Dimensions(self.view, panel=panel)
        for key, name in (("distance", "Offset"), ("angle", "Angle")):
            self.dimensions.attach(key, name, panel.fields[key])
        panel.field("graphical", True, text="Edit values in view")
        panel.field("grip", "distance", [("distance", "Offset"), ("angle", "Angle")], text="Drag")
        self.measure = QPushButton("Use current value")
        self.measure.setToolTip(
            "Read the committed placement. Replaces the value or formula in this preview."
        )
        self.measure.clicked.connect(self.capture)
        panel.form.addRow(self.measure)
        panel.field("suppress_uid", "", [("", "Keep all active")], text="Resolve")
        panel.show_field("suppress_uid", False)
        self.signed = False
        self.drag = None
        self.invalid_group = None

    def controls(self, kind):
        p = self.panel
        self.signed = kind == "Angle" and p.value("directed")
        show = fields(dict(kind=kind, lock=p.value("lock")))
        p.show_field("distance", "distance" in show)
        p.show_field("angle", "angle" in show)
        p.show_field("directed", kind == "Angle")
        p.show_field("about", self.signed)
        p.show_field("graphical", bool(show))
        p.show_field("grip", len(show) == 2 and p.value("graphical"))
        p.show_field(
            "lock", kind not in ("Lock rotation", "Rigid", "Slide", "Bond") and not self.signed
        )
        self.measure.setVisible(kind in ("Touch", "Distance", "Align", "Planar", "Angle"))
        self.measure.setText(
            "Use current angle" if kind == "Angle" else "Use current offset and direction"
        )
        self.measure.setEnabled(bool(p.value("moving")))
        if self.invalid_group is not None and self.context() != self.invalid_group:
            self.clear_repair()

    def context(self):
        return tuple(
            self.panel.value(k)
            for k in (
                "moving",
                "reference",
                "kind",
                "local",
                "remote",
                "local2",
                "remote2",
                "about",
                "directed",
            )
        )

    def capture(self):
        """Measure in parent coordinates before any pending preview displacement."""
        p = self.panel
        try:
            a = in_parent(p.d, p.value("moving"), p.value("local"))
            b = in_parent(p.d, p.value("reference"), p.value("remote"))
            if p.value("kind") == "Angle":
                if p.value("reverse"):
                    b = b.reversed()
                if self.signed:
                    axis = in_parent(p.d, p.value("reference"), p.value("about"))
                    x, y = _azimuth(a.z, _angle_frame(b, axis))
                    angle = atan2(y, x)
                else:
                    angle = atan2(hypot(*cross(a.z, b.z)), dot(a.z, b.z))
                updates = dict(angle=value_text((angle, "angle"), p.d.units))
            else:
                reverse = dot(a.z, b.z) < 0
                offset = dot(sub(a.o, b.o), b.reversed().z if reverse else b.z)
                updates = dict(reverse=reverse, distance=value_text((offset, "length"), p.d.units))
        except (ValueError, KeyError) as exc:
            p.invalid(
                exc if isinstance(exc, ValueError) else ValueError("Choose two active references")
            )
            return
        p.building = True
        try:
            for k, v in updates.items():
                p.set_value(k, v)
        finally:
            p.building = False
        p.input_changed()

    def clear_repair(self):
        p = self.panel
        self.invalid_group = None
        with QSignalBlocker(p.fields["suppress_uid"]):
            p.set_value("suppress_uid", "")
        p.show_field("suppress_uid", False)

    def failed(self, exc):
        p = self.panel
        self.view.handle = None
        self.drag = None
        if not any(edit.hasFocus() for _, edit, _ in self.dimensions.boxes.values()):
            self.dimensions.locate({})
        if isinstance(exc, MateConflict) and not p.value("suppress_uid"):
            affected = [
                m
                for m in p.mates.values()
                if m["id"] in exc.relations
                and m["id"] != p.uid
                and m["moving"] == p.value("moving")
            ]
            self.invalid_group = self.context()
            control = p.fields["suppress_uid"]
            with QSignalBlocker(control):
                control.clear()
                control.addItem("Keep all active", "")
                for m in affected:
                    control.addItem("Suppress " + m["name"] + " · " + m["kind"], m["id"])
            p.show_field("suppress_uid", bool(affected))

    def display(self, change):
        p = self.panel
        if not p.value("suppress_uid"):
            self.clear_repair()
        self.view.handle = None
        self.drag = None
        part = json.loads(change.design)[p.d.target]
        record = index(part["mates"])[change.uid]
        show = fields(record)
        result = change.model.parts[p.d.target]
        if not p.value("graphical") or not show or record.get("suppressed") or record.get("motion"):
            self.dimensions.locate({})
            return
        (row,) = constraints(
            part,
            result,
            change.model.parts,
            change.result.quantities,
            record["moving"],
            index(part["components"]),
            [record],
        )
        kind, a, b, angle, offset, _ = row
        placed = compose(result.poses[record["moving"]], a)
        segments = {}
        handles = {}
        if "distance" in show:
            start = sub(placed.o, mul(b.z, offset))
            segments["distance"] = (start, placed.o, 95, -34)
            handles["distance"] = Handle("translate", Frame(start, b.x, b.y, b.z), offset)
        if "angle" in show:
            if kind == "Angle":
                rotation = cross(b.z, placed.z)
                normal = unit(rotation) if hypot(*rotation) > 1e-8 else b.x
                axis = Frame(placed.o, b.z, cross(normal, b.z), normal)
            elif kind == "Directed angle":
                axis = b
            else:
                axis = Frame(placed.o, b.x, b.y, b.z)
            segments["angle"] = (axis.o, axis.o, -100, 52)
            handles["angle"] = Handle("rotate", axis, angle)
        self.dimensions.locate(segments)
        primary = p.value("grip") if len(handles) > 1 else next(iter(handles))
        if NUMBER.fullmatch(str(p.value(primary))):
            self.drag = primary
            self.view.handle = handles[primary]
        self.view.update()

    def adjust(self, value):
        if not self.drag:
            return
        p = self.panel
        if self.drag == "angle" and p.value("kind") == "Angle" and not self.signed:
            value = min(pi, max(0, value))
        dimension = "length" if self.drag == "distance" else "angle"
        p.set_value(self.drag, value_text((value, dimension), p.d.units))

    def close(self):
        self.view.handle = None
        self.dimensions.close()


class ValueButton(QPushButton):
    """Click the selected relation value to edit it in the view."""

    def __init__(self, browser):
        super().__init__(browser.window.view)
        self.browser = browser
        self.setObjectName("edit_constraint_value")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            "QPushButton{background:#f6fffd;border:1px solid #1e8076;"
            "border-radius:5px;padding:4px;color:#145f58;font-weight:600;}"
        )
        self.clicked.connect(self.open_value)
        self.setToolTip("Edit the driving constraint value")
        self.hide()
        self.parent().changed.connect(self.place)

    def show_record(self, record):
        self.hide()
        if (
            not record
            or not self.browser.markers
            or record.get("motion")
            or record.get("suppressed")
        ):
            return
        options = fields(record)
        if not options:
            return
        self.key = options[0]
        label = "Offset" if self.key == "distance" else "Angle"
        self.setText(f"{label}  {record.get(self.key, 0)}")
        self.setMaximumWidth(236)
        self.adjustSize()
        self.show()
        self.place()

    def place(self):
        if self.isHidden() or not self.browser.markers:
            return
        view = self.parent()
        p = view.project(self.browser.markers[0][0].o)
        self.move(
            max(4, min(view.width() - self.width() - 4, round(p.x()) + 15)),
            max(32, min(view.height() - self.height() - 5, round(p.y()) + 34)),
        )

    def open_value(self):
        window = self.browser.window
        key = self.key
        self.browser.open_action("edit")
        values = getattr(window.editor, "values", None)
        if values and key in values.dimensions.boxes:
            edit = values.dimensions.boxes[key][1]
            edit.setFocus()
            edit.selectAll()

    def dispose(self):
        self.parent().changed.disconnect(self.place)
        self.hide()
        self.deleteLater()
