"""Keep a picked station's position and settings during a replacement."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QToolButton

from ui.selection.selection_art import decorate_button, decorate_station


class StationEdit:
    def __init__(self, panel):
        self.p = panel
        self.replacing = None
        self.buttons = {}
        self.prompts = {}
        self.last = None
        for key in panel.collector.fields:
            if key not in ("sections", "guides") or key not in panel.fields:
                continue
            box = panel.fields[key]
            hint = self.prompts[key] = QLabel()
            hint.setObjectName("stationTarget_" + key)
            hint.setStyleSheet("background:#ffdf72;color:#152d3b;padding:4px 6px;")
            hint.setWordWrap(True)
            hint.hide()
            box.layout().insertWidget(0, hint)
            actions = box.actions.layout()
            actions.setSpacing(2)
            new, replace = QToolButton(), QToolButton()
            for name, control in (("add_new", new), ("replace", replace)):
                control.setObjectName(name + "_" + key)
                control.setIconSize(QSize(16, 16))
                control.setFixedSize(25, 25)
                control.setAutoRaise(True)
                actions.insertWidget(actions.count()-1, control)
            self.buttons[key] = new, replace
            new.clicked.connect(lambda checked=False, k=key: self.add(k))
            replace.clicked.connect(lambda checked=False, k=key: self.request(k))
            box.list.currentRowChanged.connect(self.update)
            box.menu.currentIndexChanged.connect(self.update)
            box.changed.connect(self.update)
        self.update()

    def label(self, key):
        if self.p.kind == "curve_mesh":
            return "Add New Primary Curve" if key == "sections" else "Add New Cross Curve"
        return "Add New Section" if key == "sections" else "Add New Guide"

    def update(self, *_):
        p = self.p
        active = self.replacing[0] if self.replacing else ""
        for key, (new, replace) in self.buttons.items():
            box = p.fields[key]
            selected = box.list.currentRow()
            count = box.list.count()
            enabled = not self.replacing
            editing = active == key
            hint = self.prompts[key]
            if editing:
                _, old, rows = self.replacing
                target = p.window.tabs.caption("Pick a replacement for row")
                hint.setText(f"{target} {rows.index(old)+1}")
            hint.setVisible(editing)
            box.menu.parentWidget().setVisible(not editing)
            box.list.setEnabled(enabled)
            order = getattr(p, key[:-1] + "_order", None)
            if order:
                order.control.setEnabled(enabled and selected >= 0)
            row = getattr(p, "swept_rows", {}).get(key)
            if row is not None:
                row.clear.setDisabled(not enabled or not count)
                row.details.setDisabled(editing)
                row.select.setEnabled(enabled or editing)
            pick = getattr(p, "edge_collectors", {}).get(key[:-1])
            if pick is not None:
                pick.setEnabled(enabled or editing)
            for control, title, art in (
                    (new, self.label(key), "station_new"),
                    (replace, "Cancel Replacement" if editing else "Replace Selected",
                     "cancel" if editing else "edit")):
                control.setAccessibleName(title)
                control.setToolTip(p.window.tabs.caption(title))
                if control.property("artKey") != art:
                    decorate = decorate_station if control is new else decorate_button
                    decorate(control, art, p.window.tabs.dark)
            new.setEnabled(bool(enabled and not (p.kind == "swept" and key == "guides" and count >= 3)))
            replace.setEnabled(bool(editing or enabled and selected >= 0))
            box.menu.setEnabled(enabled)
            box.add_button.setEnabled(enabled and box.menu.currentData() in box.options
                                      and box.menu.currentData() not in box.value())
            for button, available in zip(box.order_buttons,
                                         (selected > 0, 0 <= selected < count-1, selected >= 0)):
                button.setEnabled(enabled and available)

    def ready(self):
        p = self.p
        if (p.window.editor is not p or p.applied
                or p.epoch != (p.d.owner, p.d.revision, p.d.work)):
            p.window.prompt.setText("The selection has changed. Pick again.")
            return False
        if p.collector.pending_chain:
            p.window.prompt.setText("Finish the current station or cancel its selection.")
            return False
        return True

    def add(self, key):
        if self.ready():
            self.p.collector.arm_list(key)
            self.p.window.prompt.setText(self.p.window.tabs.caption(self.label(key)))

    def request(self, key):
        p = self.p
        if self.replacing:
            if self.replacing[0] == key:
                self.cancel()
            return
        if not self.ready():
            return
        box = p.fields[key]
        item = box.list.currentItem()
        if not item:
            return
        self.replacing = key, item.data(Qt.UserRole), tuple(box.value())
        self.original_valid = bool(p.change)
        p.collector.arm_list(key)
        self.update()
        p.ok.setEnabled(False)
        p.apply.setEnabled(False)
        p.window.prompt.setText(self.prompts[key].text())

    def cancel(self):
        p = self.p
        key, old, _ = self.replacing
        self.replacing = None
        p.collector.reset_pending()
        p.active = key
        p.collector.show_result = True
        p.input_changed()
        if old in p.value(key):
            p.fields[key].list.setCurrentRow(p.value(key).index(old))
        p.window.prompt.setText("Original station retained.")

    def _settings(self, key):
        p = self.p
        family = key[:-1]
        order = getattr(p, family+"_order")
        mappings = [order.seams]
        if key == "sections" and hasattr(p, "align_rows"):
            mappings.append(p.align_rows.values)
        if family in getattr(p, "swept_origins", {}):
            mappings.append(p.swept_origins[family].selected)
        return order, mappings

    def replace(self, key, original, pairs):
        from .sweep_tasks import _network_key

        p = self.p
        field, old, rows = self.replacing
        if key != field or len(pairs) != 1 or tuple(p.value(key)) != rows:
            raise ValueError("Choose one replacement for the original station.")
        i = rows.index(old)
        wanted = list(original)
        wanted[i] = pairs[0]
        if wanted == original:
            raise ValueError("That station is already selected.")
        p.collector._validate_rows(wanted)
        box = p.fields[key]
        handles = set(p.network_edges)
        options = set(box.options)
        new = _network_key(p, key[:-1], *pairs[0])
        values = list(rows)
        values[i] = new
        # Identity, not visual index, carries user-defined direction and seam.
        order, mappings = self._settings(key)
        flips = order.flips.copy()
        saved = [mapping.copy() for mapping in mappings]
        order.flips.discard(new)
        if old in order.flips:
            order.flips.remove(old)
            order.flips.add(new)
        for mapping in mappings:
            mapping.pop(new, None)
            if old in mapping:
                mapping[new] = mapping.pop(old)
        previous = self.replacing
        had_preview = self.original_valid or bool(p.change)
        self.replacing = None
        p.collector.reset_pending()
        p.collector.show_result = True
        p.set_value(key, values)
        if had_preview and not p.change:
            error = p.feedback.text()
            order.flips = flips
            for mapping, backup in zip(mappings, saved):
                mapping.clear()
                mapping.update(backup)
            self.replacing = previous
            p.collector.show_result = False
            if new not in options:
                box.options.pop(new, None)
                pos = box.menu.findData(new)
                if pos >= 0:
                    box.menu.removeItem(pos)
            if new not in handles:
                p.network_edges.pop(new, None)
            p.set_value(key, list(rows))
            p.fields[key].list.setCurrentRow(i)
            raise ValueError(error)
        p.fields[key].list.setCurrentRow(i)
        self.last = None
        self.update()
        p.window.prompt.setText(f"Row {i+1} replaced.")

    def advance(self):
        """A first middle click finishes the set. A repeat advances or accepts."""
        p = self.p
        if p.collector.pending_chain:
            p.window.prompt.setText("Finish the current station or cancel its selection.")
            return True
        key = p.active
        if key not in self.buttons or not p.value(key):
            return False
        stamp = key, tuple(p.value(key))
        if self.last != stamp:
            self.last = stamp
            if p.kind == "swept":
                p.swept_stamp = stamp
            if not (p.kind == "swept" and key == "guides" and len(stamp[1]) >= 3):
                self.add(key)
                return True
        if key == "sections" and "guides" in self.buttons:
            self.add("guides")
            return True
        return False
