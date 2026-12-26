"""Edit multiple named expressions over one disposable design preview."""

from copy import deepcopy

from PySide6.QtCore import QEvent, QSignalBlocker, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHeaderView,
    QLineEdit,
    QSlider,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
)

from core.library_graph import DependencyGraph
from core.units import LITERAL, UNITS, value_text

from ui.editor import button, combo, label, row
from ui.task import Task

KINDS = [("length", "Length"), ("angle", "Angle"), ("scalar", "Number")]


class FormulaDelegate(QStyledItemDelegate):
    def eventFilter(self, obj, event):
        # An in-place edit must consume Enter and Escape before the task shortcuts.
        if event.type() == QEvent.Type.ShortcutOverride and event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Escape,
        ):
            event.accept()
            return True
        return super().eventFilter(obj, event)


class Expressions(Task):
    def __init__(self, window):
        super().__init__(window, "expressions", title="Expressions")
        self.setFixedWidth(442)
        self.target.setText("Project expressions   ·   " + self.d.units + "   ·   degrees")
        self.working = self.d.meta["parameters"]
        self.saved = deepcopy(self.working)
        self.uses = DependencyGraph(self.d)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter names, formulas or values")
        self.filter.setClearButtonEnabled(True)
        self.changed_only = QCheckBox("Changed")
        self.filter.textChanged.connect(self.filter_rows)
        self.changed_only.toggled.connect(self.filter_rows)
        self.form.addRow(row(self.filter, self.changed_only))
        self.grid = QTableWidget(0, 3)
        self.grid.setItemDelegateForColumn(1, FormulaDelegate(self.grid))
        self.grid.setObjectName("expression_grid")
        self.grid.setAccessibleName("Project expressions")
        self.grid.setHorizontalHeaderLabels(["Name", "Formula", "Value"])
        self.grid.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.grid.setColumnWidth(0, 117)
        self.grid.setColumnWidth(2, 101)
        self.grid.setMinimumHeight(164)
        self.grid.verticalHeader().hide()
        self.grid.setAlternatingRowColors(True)
        self.grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.grid.itemChanged.connect(self.update_cell)
        self.grid.currentCellChanged.connect(self.current_item)
        self.form.addRow(self.grid)
        self.mode = combo([], None)
        self.mode.currentIndexChanged.connect(self.change_row)
        self.form.addRow("Edit", self.mode)
        self.field("name", "")
        self.fields["name"].setPlaceholderText("New name")
        self.field("type", "length", KINDS, text="Dimension")
        self.field("formula", "10 mm", text="Formula")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setAccessibleName("Adjust constant value")
        self.slider.setTracking(False)
        self.slider.valueChanged.connect(self.slide)
        self.slider.sliderMoved.connect(self.show_slide)
        self.slide_label = label("")
        self.form.addRow(self.slider)
        self.form.addRow(self.slide_label)
        self.stage_button = button("Add to table", self.stage_new)
        self.remove_button = button("Delete", self.remove)
        self.reset_button = button("Reset row", self.reset_row)
        self.form.addRow(row(self.stage_button, self.reset_button, self.remove_button))
        self.impact = label("")
        self.impact.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.form.addRow(self.impact)
        self.form.addRow(
            label(
                "Double-click a formula to edit it. Orange results will change on Apply. "
                "Use units or names, for example 1 in + Gap, Pitch / 2 or 10 mm * sin(Tilt)."
            )
        )
        self.updating = False
        self.new_values = ["", "length", "10 mm"]
        self.refill()
        self.load_fields()

    def refill(self, selected=None):
        self.ids = list(self.working)
        with QSignalBlocker(self.grid), QSignalBlocker(self.mode):
            self.grid.clearContents()
            self.grid.setRowCount(len(self.ids))
            self.mode.clear()
            self.mode.addItem("New parameter", None)
            for i, key in enumerate(self.ids):
                self.mode.addItem(key, key)
                kind, value = self.working[key]
                for j, text in enumerate((key, str(value), "")):
                    item = QTableWidgetItem(text)
                    if j != 1:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    item.setToolTip(f"{key}  ·  {dict(KINDS)[kind]}\n{value}")
                    self.grid.setItem(i, j, item)
            if selected in self.ids:
                self.mode.setCurrentIndex(1 + self.ids.index(selected))
                self.grid.setCurrentCell(self.ids.index(selected), 1)
            else:
                self.mode.setCurrentIndex(0)
                self.grid.setCurrentCell(-1, -1)

    def load_fields(self):
        self.updating = True
        try:
            key = self.mode.currentData()
            if key:
                kind, form = self.working[key]
                values = (key, kind, form)
                with QSignalBlocker(self.grid):
                    self.grid.setCurrentCell(self.ids.index(key), 1)
            else:
                values = self.new_values
                self.grid.clearSelection()
            for name, value in zip(("name", "type", "formula"), values):
                self.set_value(name, value)
            self.fields["name"].setReadOnly(bool(key))
            self.stage_button.setText("New row" if key else "Add to table")
            self.remove_button.setEnabled(bool(key))
            self.scale_control(reset=True)
        finally:
            self.updating = False

    def change_row(self, *_):
        if self.updating or self.building:
            return
        self.load_fields()
        self.input_changed()

    def current_item(self, r, c, old_r, old_c):
        if r >= 0 and not self.updating:
            self.mode.setCurrentIndex(r + 1)

    def update_cell(self, item):
        if self.updating or item.column() != 1:
            return
        key = self.ids[item.row()]
        self.working[key][1] = item.text()
        if self.mode.currentData() == key:
            self.set_value("formula", item.text())
        else:
            self.mode.setCurrentIndex(item.row() + 1)

    def filter_rows(self, *_):
        if not hasattr(self, "ids"):
            return
        text = self.filter.text().casefold().split()
        with QSignalBlocker(self.grid):
            for i, key in enumerate(self.ids):
                line = " ".join(self.grid.item(i, j).text() for j in range(3)).casefold()
                visible = all(word in line for word in text)
                if self.changed_only.isChecked():
                    visible &= bool(self.grid.item(i, 2).data(Qt.ItemDataRole.UserRole))
                self.grid.setRowHidden(i, not visible)

    def input_changed(self, *_):
        if self.building or self.updating:
            return
        key = self.mode.currentData()
        form = self.fields["formula"].text()
        kind = self.value("type")
        if key:
            old = self.saved.get(key)
            self.working[key] = [kind, old[1] if old and form == str(old[1]) else form]
            with QSignalBlocker(self.grid):
                self.grid.item(self.ids.index(key), 1).setText(form)
        else:
            self.new_values = [self.fields["name"].text().strip(), kind, form]
        super().input_changed()
        self.scale_control()

    def scale_control(self, reset=False):
        """The slider operates on literals only. It must never erase a formula."""
        literal = LITERAL.fullmatch(self.fields["formula"].text())
        self.slider.setEnabled(False)
        if not literal:
            self.slide_label.setText("Edit the formula to change this calculated value.")
            return
        number = float(literal.group(1))
        if abs(number) > 1.0e12:
            self.slide_label.setText("Use the numeric field for large values.")
            return
        unit = literal.group(2) or ""
        kind = self.value("type")
        if unit and UNITS["deg" if unit == "°" else unit][1] != kind:
            self.slide_label.setText("Match the expression and dimension units.")
            return
        if (
            reset
            or getattr(self, "slider_unit", None) != (kind, unit)
            or not self.low <= number <= self.high
        ):
            self.slider_unit = kind, unit
            if kind == "angle":
                half = 3.141592653589793 if unit == "rad" else 180
            else:
                half = max(1, abs(number))
            self.low, self.high = number - half, number + half
        self.slider.setEnabled(True)
        with QSignalBlocker(self.slider):
            self.slider.setValue(round(1000 * (number - self.low) / (self.high - self.low)))
        self.slide_label.setText(
            f"Adjust from {self.low:.6g} to {self.high:.6g} {unit}  ·  Release to preview"
        )

    def slide_text(self, value):
        num = self.low + (self.high - self.low) * value / 1000
        return f"{num:.10g} {self.slider_unit[1]}".strip()

    def slide(self, value):
        if self.slider.isEnabled():
            self.set_value("formula", self.slide_text(value))

    def show_slide(self, value):
        self.slide_label.setText("Release to preview  ·  " + self.slide_text(value))

    def stage_new(self):
        if self.mode.currentData():
            self.mode.setCurrentIndex(0)
            self.fields["name"].setFocus()
            return
        key, kind, value = self.new_values
        if not key or self.change is None or key in self.working:
            return
        self.working[key] = [kind, value]
        self.new_values = ["", "length", "10 mm"]
        self.refill()
        self.change_row()
        self.fields["name"].setFocus()

    def remove(self):
        key = self.mode.currentData()
        if not key:
            return
        before = self.working.pop(key)
        try:
            self.candidate()
        except (ValueError, RuntimeError) as exc:
            self.working[key] = before
            self.feedback.setText(f"Cannot remove {key} · {exc}")
            return
        self.refill()
        self.change_row()

    def reset_row(self):
        key = self.mode.currentData()
        if key in self.saved:
            self.working[key] = deepcopy(self.saved[key])
        elif key:
            self.working.pop(key)
        else:
            self.new_values = ["", "length", "10 mm"]
        self.refill(key)
        self.change_row()

    def candidate(self):
        parameters = self.working.copy()
        key, kind, expr = self.new_values
        if key:
            if key in parameters:
                raise ValueError("That name is already in use. Select the existing row")
            parameters[key] = [kind, expr]
        for removed in self.saved.keys() - parameters.keys():
            for uid in self.uses.downstream["=" + removed]:
                if not uid.startswith("="):
                    raise ValueError("Still used by " + self.uses.labels[uid])
        return self.d.plan_design(self.d.design, parameters=parameters)

    def prepare(self):
        if not self.working and not self.saved and not self.new_values[0]:
            raise ValueError("Enter a parameter name")
        return self.candidate()

    def refresh(self):
        if self.building or self.updating:
            return
        super().refresh()
        q = self.change.result.quantities if self.change else None
        with QSignalBlocker(self.grid):
            for i, key in enumerate(self.ids):
                item = self.grid.item(i, 2)
                formula = self.working[key]
                new = q.values[key] if q else None
                old = self.d.result.quantities.values.get(key)
                changed = formula != self.saved.get(key) or (q is not None and new != old)
                item.setData(Qt.ItemDataRole.UserRole, changed)
                item.setText(value_text(new, self.d.units) if q else "—")
                item.setBackground(QColor("#ffe2ae") if changed else QColor("transparent"))
                self.grid.item(i, 1).setToolTip(str(formula[1]))
        self.filter_rows()
        key = self.mode.currentData()
        self.stage_button.setEnabled(bool(key or (self.change and self.new_values[0])))
        uses = self.uses.trace("=" + key, "Downstream") if key in self.saved else []
        labels = [item["name"] for item in uses]
        self.impact.setText(
            (
                "Used by\n"
                + "\n".join(labels[:5])
                + (f"\nAnd {len(labels) - 5} more" if len(labels) > 5 else "")
            )
            if labels
            else ""
        )
        if self.change and self.change.parameters == self.draft_saved():
            self.apply.setEnabled(False)

    def draft_saved(self):
        from core.model import encoded

        return encoded(self.saved)

    def status(self, c):
        key = self.mode.currentData() or self.new_values[0]
        if key:
            return key + "   =   " + value_text(c.result.quantities.values[key], self.d.units)
        return "Preview includes all rows. Apply or OK commits the table together."

    def apply_now(self, close=False):
        if self.change and self.change.parameters == self.draft_saved():
            if close:
                self.window.cancel()
            return
        super().apply_now(close)

    def after_commit(self, uid, close):
        if not close:
            selected = self.mode.currentData() or self.new_values[0]
            self.saved = self.d.meta["parameters"]
            self.working = deepcopy(self.saved)
            self.new_values = ["", "length", "10 mm"]
            self.uses = DependencyGraph(self.d)
            self.refill(selected)
            self.load_fields()
            self.refresh()
        self.window.sync()
        if close:
            self.window.cancel()

    def take(self, uid):
        node = uid.partition(":")[0]
        if node in self.uses.labels:
            ids = [r["id"][1:] for r in self.uses.trace(node) if r["id"].startswith("=")]
            if len(ids) == 1 and ids[0] in self.ids:
                self.mode.setCurrentIndex(self.ids.index(ids[0]) + 1)
