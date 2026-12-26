"""Ordered section witnesses. Keep the original first X/Y dimension bindings."""

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QLineEdit

from core.dimension_inputs import declare
from core.units import Quantities
from modeling.extents.limits_cells import MAX_CELLS, locate
from modeling.extents.region_guard import validate
from ui.editor import button, combo, label, row


class Cells:
    def __init__(self, p):
        self.p = p
        self.extra = [list(pair) for pair in p.extent["region_points"]]
        self.guards = list(p.extent.get("region_guards", [])) or [None] * (1+len(self.extra))
        self.recorded = [self.first(), *[pair.copy() for pair in self.extra]]
        self.active = 0
        self.list = combo([])
        self.list.setAccessibleName("Active section region")
        self.list.setToolTip("Choose a region to edit its coordinates or replace it with a new pick.")
        self.toggle = button("Add or remove cell", self.pick)
        self.remove = button("Remove cell", self.drop)
        from ui.selection.selection_art import decorate_rule_button

        decorate_rule_button(self.toggle, "region_toggle", p.window.tabs.dark, family="section")
        decorate_rule_button(self.remove, "region_remove", p.window.tabs.dark, family="section")
        self.remove.setToolTip("Remove the active cell. Replace the last one or change Section region.")
        self.actions = row(self.toggle, self.remove)
        self.x, self.y = QLineEdit(), QLineEdit()
        for name, box in zip("XY", (self.x, self.y)):
            box.setAccessibleName("Selected region " + name)
            box.setMinimumWidth(38)
            box.setToolTip(f"Region {name} in section coordinates. Enter a length or expression name.")
            box.textChanged.connect(self.edit)
        self.xy = row(label("X"), self.x, label("Y"), self.y)
        for widget in (self.actions, self.list, self.xy):
            p.form.addRow(widget)
        self.list.currentIndexChanged.connect(self.choose)
        self.reload(0)

    def first(self):
        return [self.p.value("region_x"), self.p.value("region_y")]

    def reload(self, index):
        self.active = index
        with QSignalBlocker(self.list):
            self.list.clear()
            for i in range(len(self.extra) + 1):
                self.list.addItem("", i)
            self.list.setCurrentIndex(index)
        if index:
            for box, n in zip((self.x, self.y), self.extra[index-1]):
                with QSignalBlocker(box):
                    box.setText(str(n))
        self.sync()

    def sync(self):
        p = self.p
        enabled = p.value("region") == "Inside point"
        p.form.setRowVisible(self.actions, enabled)
        p.form.setRowVisible(self.list, enabled and bool(self.extra))
        p.form.setRowVisible(self.xy, enabled and bool(self.active))
        self.remove.setEnabled(bool(self.extra) and not p.region_picker.running)
        self.list.setEnabled(not p.region_picker.running)
        self.xy.setEnabled(not p.region_picker.running)
        if not enabled:
            return
        for i, (x, y) in enumerate([self.first(), *self.extra]):
            self.list.setItemText(i, f"Region {i+1} of {self.list.count()}   ({x}, {y})")
        if not p.region_picker.running:
            p.pick_region.setToolTip(f"Pick a new interior point for region {self.active+1}.")

    def choose(self, index):
        if index >= 0:
            self.reload(index)
            self.p.input_changed()

    def edit(self):
        if self.active:
            self.extra[self.active-1] = [self.x.text().strip(), self.y.text().strip()]
            self.p.input_changed()

    def pick(self):
        from .extent_options import add_region

        add_region(self.p)

    def drop(self):
        if self.extra:
            self.replace(None, remove=self.active)
            self.p.input_changed()

    def current_guards(self):
        # A deliberate edit in X or Y means "use these coordinates". Leave
        # other picks associative, even if the user edits them out of order.
        return [guard if pair == recorded else None
                for pair, recorded, guard in zip([self.first(), *self.extra],
                                                 self.recorded, self.guards, strict=True)]

    def replace(self, pair, *, remove=None, add=False, fresh=False, guard=None):
        """Update all fields in one batch. The caller requests one preview."""
        p = self.p
        rows = [self.first(), *self.extra]
        guards = self.current_guards()
        index = self.active
        if remove is not None:
            if len(rows) == 1:
                raise ValueError("Keep one cell. Pick its replacement or change Section region.")
            rows.pop(remove)
            guards.pop(remove)
            index = min(remove, len(rows)-1)
        elif fresh:
            rows, index = [pair], 0
            guards = [guard]
        elif add:
            if len(rows) >= MAX_CELLS:
                raise ValueError(f"Choose at most {MAX_CELLS} cells")
            index = len(rows)
            rows.append(pair)
            guards.append(guard)
        else:
            rows[index] = pair
            guards[index] = guard
        for key, value in zip(("region_x", "region_y"), rows[0]):
            with QSignalBlocker(p.fields[key]):
                p.set_value(key, value)
        self.extra = rows[1:]
        self.guards = guards
        self.recorded = [self.first(), *[row.copy() for row in self.extra]]
        self.reload(index)

    def arguments(self, args):
        self.sync()
        if self.p.value("region") == "Inside point":
            if self.extra:
                args["region_points"] = [pair.copy() for pair in self.extra]
            guards = self.current_guards()
            if any(guards):
                args["region_guards"] = guards

    def resolved(self, profile, plane):
        """Keep good cells visible when an individual witness needs correcting."""
        p = self.p
        if p.value("region") != "Inside point":
            return {}
        values = p.linked_values.parameters()
        first = self.first()
        try:
            args, params, _ = declare(values, p.kind, dict(zip(("region_x", "region_y"), first)))
            first = [args["region_x"], args["region_y"]]
            q = (p.change.result.quantities if p.change else
                 Quantities(p.d.units, params if params is not None else values))
        except ValueError:
            q = p.d.result.quantities
        result = {}
        guards = self.current_guards()
        for i, pair in enumerate([first, *self.extra]):
            try:
                cell = locate(profile, plane, pair, q)
                validate(profile, plane, cell, guards[i])
                result[i] = cell
            except (ValueError, ArithmeticError):
                continue
        return result
