"""Edit several driving dimensions together in a single modeling session."""

from itertools import zip_longest
import json
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QLineEdit, QCheckBox

from core.design import index
from core.dimension_set import DimensionSet
from core.library_graph import DependencyGraph
from core.units import value_text
from . import dimension_inputs
from .dimension_anchors import witnesses
from .dimensions import Dimensions
from ui.editor import button, label, row
from .linked_values import LinkedValues
from ui.task import Task


PAGE_SIZE = 24
CALLOUTS = 6


class MultiDimensions(Task):
    def __init__(self, w, selected):
        self.scope = DimensionSet(w.doc, selected)
        super().__init__(w, "dimension")
        self.setFixedWidth(356)
        self.linked_values = LinkedValues(self)
        self.search = QLineEdit()
        self.search.setObjectName("filterDimensions")
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Find a feature, value or expression")
        self.search.setToolTip("Search by feature, dimension, unit type or formula")
        self.search.textChanged.connect(lambda: self.populate())
        self.search.installEventFilter(self)
        self.before = button("‹", lambda: self.populate(self.page - 1))
        self.next = button("›", lambda: self.populate(self.page + 1))
        for b, title in ((self.before, "Previous page"), (self.next, "Next page")):
            b.setAccessibleName(title)
            b.setToolTip(title)
            b.setFixedWidth(33)
        self.overview = label("")
        self.reset = button("Reset edits", self.revert)
        self.show_dims = QCheckBox("Show in view")
        self.show_dims.setChecked(True)
        self.show_dims.toggled.connect(self.place_labels)
        self.impact = label("")
        self.impact.setTextFormat(Qt.TextFormat.PlainText)
        for controls in (
            row(self.search, self.before, self.next),
            self.overview,
            row(self.show_dims, self.reset),
        ):
            self.layout_main.insertWidget(self.layout_main.indexOf(self.scroll), controls)
        self.layout_main.insertWidget(self.layout_main.indexOf(self.feedback), self.impact)
        self.dimensions = Dimensions(w.view, lambda: dimension_inputs.quantities(self), panel=self)
        self.pending = {}
        self.changes = {}
        self.page = 0
        self.focused = ""
        self.bind()

    def bind(self):
        self.graph = DependencyGraph(self.d)
        self.keys = {key: f"v{i}" for i, key in enumerate(self.scope.entries)}
        self.key_of = {value: k for k, value in self.keys.items()}
        self.number = {k: i for i, k in enumerate(self.scope.names, 1)}
        self.sources = index(self.d.design[self.d.target]["features"])
        self.pending.clear()
        self.changes.clear()
        self.focused = ""
        self.populate(self.page)

    def populate(self, page=0):
        if not hasattr(self, "keys"):
            return
        self.building = True
        self.dimensions.clear()
        if self.linked_values.popup:
            self.linked_values.popup.hide()
        self.fields.clear()
        self.initial.clear()
        self.rows.clear()
        while self.form.rowCount():
            self.form.removeRow(0)
        words = self.search.text().casefold().split()
        items = self.scope.entries
        matches = []
        for k, r in items.items():
            text = f"{self.scope.names[r.owner]} {r.name} {r.kind} {self.pending.get(k, r.value)}"
            if all(word in text.casefold() for word in words):
                matches.append(k)
        self.page = max(0, min(page, (len(matches) - 1) // PAGE_SIZE))
        first = PAGE_SIZE * self.page
        self.page_keys = matches[first : first + PAGE_SIZE]
        self.before.setVisible(len(matches) > PAGE_SIZE)
        self.next.setVisible(len(matches) > PAGE_SIZE)
        self.before.setEnabled(bool(first))
        self.next.setEnabled(first + PAGE_SIZE < len(matches))
        self.sections = {}
        self.lookup = {}
        self.readouts = {}
        for k in self.page_keys:
            r = items[k]
            field = self.keys[k]
            name = self.scope.names[r.owner]
            if r.owner not in self.sections:
                self.sections[r.owner] = []
                header = label(f"{self.number[r.owner]}   {name}")
                header.setTextFormat(Qt.TextFormat.PlainText)
                header.setStyleSheet(
                    "font-weight:600; color:#006c73; background:#e6f4f4; border-radius:4px; padding:5px"
                )
                self.form.addRow(header)
            self.sections[r.owner].append(field)
            self.lookup[field] = r
            short = self.fontMetrics().elidedText(r.name, Qt.TextElideMode.ElideRight, 115)
            box = self.field(field, str(self.pending.get(k, r.value)), text=short)
            box.setAccessibleName(name + " " + r.name)
            desc = self.form.labelForField(box)
            desc.setToolTip(name + " · " + r.name)
            dimension_inputs.attach(
                box, r.kind, lambda: dimension_inputs.quantities(self), self.linked_values
            )
            self.readouts[field] = desc
        if not matches:
            self.form.addRow(label("No matches. Clear the search to see all dimensions."))
        hidden = self.scope.skipped
        overview = f"{len(self.scope.names)} features   ·   {len(matches)} dimensions"
        if len(matches) > PAGE_SIZE:
            overview = f"{first + 1}–{first + len(self.page_keys)} of {len(matches)} dimensions"
        if hidden:
            overview += f"   ·   {len(hidden)} skipped"
        self.overview.setText(overview)
        self.overview.setToolTip(
            ("No editable values here\n" + "\n".join(hidden))
            if hidden
            else "Driving values in the work part"
        )
        self.scroll.verticalScrollBar().setValue(0)
        self.active = ""
        if self.focused not in self.lookup:
            self.focused = ""
        self.building = False
        self.place_labels()
        self.read_back()

    def start(self):
        self.window.prompt.setText(
            "Select a row or a body to show its values. F2 edits a linked expression."
        )
        super().start()

    def take(self, uid):
        owner = uid.partition(":")[0]
        if owner not in self.scope.names:
            self.window.prompt.setText("Choose a feature in the current dimension selection.")
            return
        if owner not in self.sections:
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
            pos = next(i for i, k in enumerate(self.keys) if k[0] == owner)
            self.populate(pos // PAGE_SIZE)
        edit = self.fields[self.sections[owner][0]]
        self.scroll.ensureWidgetVisible(edit)
        edit.setFocus()
        edit.selectAll()

    def eventFilter(self, obj, event):
        typ = event.type()
        if (
            obj is getattr(self, "search", None)
            and typ in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress)
            and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        ):
            event.accept()
            if typ == QEvent.Type.KeyPress and self.fields:
                first = next(iter(self.fields.values()))
                first.setFocus()
                first.selectAll()
            return True
        if (
            not self.building
            and isinstance(obj, QLineEdit)
            and obj is not self.search
            and typ in (QEvent.Type.FocusIn, QEvent.Type.KeyPress, QEvent.Type.ShortcutOverride)
        ):
            field = obj.objectName().removeprefix("field_")
            if field in self.fields:
                if typ == QEvent.Type.FocusIn:
                    self.focused = field
                    self.place_labels()
                elif event.key() == Qt.Key.Key_F2:
                    r = self.lookup[field]
                    if self.linked_values.can_edit(obj.text().strip(), r.kind):
                        event.accept()
                        if typ == QEvent.Type.KeyPress:
                            self.linked_values.open(obj.text().strip())
                        return True
        return super().eventFilter(obj, event)

    def input_changed(self, *_):
        if self.building:
            return
        for field, r in self.lookup.items():
            text = self.fields[field].text().strip()
            if text == str(r.value):
                self.pending.pop(r.key, None)
            else:
                self.pending[r.key] = text
        super().input_changed()

    def prepare(self):
        focus = (
            self.lookup[self.focused].owner
            if self.focused in self.lookup
            else next(iter(self.scope.names))
        )
        candidate, self.changes = self.scope.stage(
            self.pending, self.linked_values.parameters(), focus=focus
        )
        return candidate

    def preview(self, c):
        super().preview(c)
        self.place_labels(candidate=c)
        self.read_back(c)
        self.effects()

    def read_back(self, c=None):
        c = c or self.change
        q = (c.result if c else self.d.result).quantities
        for name, r in self.lookup.items():
            self.readouts[name].setStyleSheet(
                "font-weight:600;color:#006c73" if r.key in self.pending else ""
            )
            box = self.fields[name]
            text = self.changes.get(r.key, r.value)
            try:
                shown = value_text(
                    (q.read(text, r.kind), None if r.kind == "scalar" else r.kind), q.units
                )
            except ValueError:
                shown = "Check the expression"
            box.setToolTip(
                f"{self.scope.names[r.owner]} · {r.name}\n{shown}\nRight-click to link a formula. F2 edits a shared name."
            )
        self.reset.setEnabled(bool(self.pending or self.linked_values.pending))

    def place_labels(self, *_, candidate=None):
        if self.building:
            return
        if not self.show_dims.isChecked():
            self.dimensions.locate({})
            return
        c = candidate or self.change
        part = (c.model if c else self.d.model).parts[self.d.target]
        q = (c.result if c else self.d.result).quantities
        records = index(json.loads(c.design)[self.d.target]["features"]) if c else self.sources
        order = [key for group in zip_longest(*self.sections.values()) for key in group if key]
        if self.focused in order:
            order.remove(self.focused)
            order.insert(0, self.focused)
        visible = {k: self.lookup[k] for k in order[:CALLOUTS]}
        lines = witnesses(visible, records, part, q)
        for k in lines:
            if k not in self.dimensions.boxes:
                r = self.lookup[k]
                name = f"{self.number[r.owner]} · {r.name}"
                self.dimensions.attach(k, name, self.fields[k])
                self.dimensions.boxes[k][1].setAccessibleName(
                    self.scope.names[r.owner] + " " + r.name
                )
        self.dimensions.locate(lines, quantities=q)

    def effects(self):
        origins = {k[0] for k in self.pending} | {"=" + p for p in self.linked_values.pending}
        dependents = {}
        for source in origins:
            if source in self.graph.labels:
                for r in self.graph.trace(source, "Downstream"):
                    if r["id"] not in origins:
                        dependents[r["id"]] = r["name"]
        names = list(dependents.values())
        self.impact.setVisible(bool(names))
        summary = ", ".join(names[:3])
        if len(names) > 3:
            summary += f" and {len(names) - 3} more"
        self.impact.setText(
            f"Dependents   {self.fontMetrics().elidedText(summary, Qt.TextElideMode.ElideRight, 210)}"
        )
        self.impact.setToolTip("\n".join(names))

    def status(self, c):
        n = len(self.pending) + len(self.linked_values.pending)
        return (
            f"{n} changed   ·   One undo step" if n else "Enter a value, formula or name = value."
        )

    def invalid(self, exc):
        super().invalid(exc)
        self.changes = {}
        self.impact.hide()
        self.place_labels()
        self.read_back()

    def revert(self):
        self.building = True
        self.linked_values.clear()
        self.bind()
        self.applied = False
        self.refresh()

    def after_commit(self, uid, close):
        self.linked_values.committed()
        super().after_commit(uid, close)
        if not close:
            try:
                self.scope = DimensionSet(self.d, self.scope.selection)
            except ValueError:
                self.window.cancel()
                return
            self.bind()
            self.impact.hide()

    def dispose(self):
        self.linked_values.close()
        self.dimensions.close()
