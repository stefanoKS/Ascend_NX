"""Search the current sketch, highlight dependencies and locate issues."""

import re
from PySide6.QtCore import QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QLineEdit,
    QMenu,
    QTabBar,
    QWidget,
    QHeaderView,
)

from ui.editor import button, row
from ui.style import icon
from .rules import title


class Navigator(QWidget):
    def __init__(self, t):
        super().__init__()
        self.task = t
        self.selected = ""
        self.marked = set()
        self.failed = set()
        self.mobile = set()
        self.entries = {}
        self.toggle = button("Sketch Navigator", self.browse)
        self.toggle.setCheckable(True)
        t.form.addRow(self.toggle)
        t.form.addRow(self)
        t.form.setRowVisible(self, False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 4)
        self.tabs = QTabBar()
        self.tabs.setAccessibleName("Sketch Navigator view")
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setExpanding(False)
        for name, groups in (
            ("All", ()), ("Curves", ("Geometry",)), ("Relations", ("Relations", "Dimensions")),
            ("Refs", ("References",)), ("Issues", ("Issues",)),
        ):
            index = self.tabs.addTab(name)
            self.tabs.setTabData(index, groups)
            self.tabs.setTabToolTip(index, "External references" if name == "Refs" else name)
        self.tabs.currentChanged.connect(self.filter)
        layout.addWidget(self.tabs)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find geometry, dimensions or issues")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        layout.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Name", "Status or value"])
        self.tree.setIndentation(12)
        self.tree.setFixedHeight(215)
        self.tree.setMinimumWidth(80)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.tree.setColumnWidth(0, 152)
        self.tree.setAlternatingRowColors(True)
        self.tree.currentItemChanged.connect(self.select)
        self.tree.itemActivated.connect(self.open)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context)
        layout.addWidget(self.tree)
        self.edit = button("Edit", self.open)
        self.suppress = button("Suppress", self.toggle_record)
        self.remove = button("Delete", self.remove_record)
        layout.addWidget(row(self.edit, self.suppress, self.remove))
        self.update_buttons()

    def browse(self):
        t = self.task
        show = self.toggle.isChecked()
        t.form.setRowVisible(self, show)
        if show:
            t.rapid.end()
            QTimer.singleShot(0, self, lambda: t.scroll.ensureWidgetVisible(self))
        else:
            self.highlight("")

    def filter(self, *_):
        text = self.search.text().lower().strip()
        groups = self.tabs.tabData(self.tabs.currentIndex())
        for i in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(i)
            any_shown = False
            for j in range(parent.childCount()):
                child = parent.child(j)
                visible = (not groups or parent.data(0, Qt.UserRole + 1) in groups) and text in (
                    parent.text(0) + " " + child.toolTip(0)
                ).lower()
                child.setHidden(not visible)
                any_shown |= visible
            parent.setHidden(not any_shown)
            if (text or groups) and any_shown:
                parent.setExpanded(True)

    def context(self, pos):
        item = self.tree.itemAt(pos)
        key = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        if not key:
            return
        self.tree.setCurrentItem(item)
        menu = QMenu(self.tree)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.addAction(icon("edit"), "Edit Parameters", self.open)
        if self.record(key):
            menu.addAction(icon("suppress"), self.suppress.text(), self.toggle_record)
            menu.addAction(icon("delete"), "Delete", self.remove_record)
        menu.popup(self.tree.viewport().mapToGlobal(pos))

    def sync(self, status=None, error=""):
        t = self.task
        status = status or {}
        with QSignalBlocker(self.tree):
            expanded = {
                self.tree.topLevelItem(i).text(0): self.tree.topLevelItem(i).isExpanded()
                for i in range(self.tree.topLevelItemCount())
            }
            self.tree.clear()
            self.entries = {}
            groups = {}
            self.failed = set()

            def add(group, key, caption, state, description="", warning=False):
                if group not in groups:
                    groups[group] = QTreeWidgetItem(self.tree, [group])
                    groups[group].setData(0, Qt.UserRole + 1, group)
                    groups[group].setExpanded(expanded.get(group, True))
                entry = QTreeWidgetItem(groups[group], [caption, state])
                entry.setData(0, Qt.ItemDataRole.UserRole, key)
                details = "  ·  ".join(x for x in (caption, state, description) if x)
                for n in (0, 1):
                    entry.setToolTip(n, details)
                    if warning:
                        entry.setForeground(n, QColor("#aa3c1d"))
                self.entries.setdefault(key, entry)

            issues = set(re.findall(r"\b[DR]\d+\b", error))
            if error and not issues:
                add("Issues", "", "Sketch", error, warning=True)
            self.mobile = set(status.get("movable", []))
            for i, e in enumerate(t.elements, 1):
                key = f"E{i}"
                label = f"{i}   {title(e['type'])}"
                if "link" in e:
                    state = "Linked"
                    link = e["link"]
                    j = t.references.source.findData(link["source"])
                    source = t.references.source.itemText(j) if j != -1 else "Unavailable"
                    add("References", key, label, source, title(link["mode"]))
                elif e["type"] in ("corner", "pattern", "trace"):
                    state = "Derived"
                elif status:
                    state = "Movable" if i in self.mobile else "Defined"
                else:
                    state = "Check"
                add("Geometry", key, label, state, "Construction" if e.get("construction") else "")
            for prefix, records in t.rules.records():
                for i, r in enumerate(records, 1):
                    key = f"{prefix}{i}"
                    name = f"{key}  {title(r['type'])}"
                    names = ", ".join(r["refs"])
                    if r.get("suppressed"):
                        state = "Suppressed"
                    elif prefix == "R":
                        state = "Inferred" if r.get("inferred") else "Active"
                    else:
                        m = status.get("measurements", {}).get(key)
                        actual = (f"{m:.7g}" if m is not None else "…") + (
                            "°" if r["type"] in ("angle", "sweep") else " " + t.d.units
                        )
                        state = "Ref  " + actual if r.get("reference") else str(r.get("value", ""))
                        names += "  ·  " + actual
                    add("Dimensions" if prefix == "D" else "Relations", key, name, state, names)
                    if key in issues or key in status.get("redundant", ()):
                        self.failed.update(self.affected(key))
                        reason = (
                            "Redundant"
                            if key not in issues
                            else "Conflict"
                            if "Conflicting" in error
                            else "Check input"
                        )
                        add("Issues", key, name, reason, error or names, True)
            if "Issues" in groups:
                self.tree.insertTopLevelItem(
                    0, self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(groups["Issues"]))
                )
                groups["Issues"].setExpanded(True)
            self.filter()
            self.highlight(self.selected if self.selected in self.entries else "")

    def select(self, item, *_):
        key = item.data(0, Qt.ItemDataRole.UserRole) if item else ""
        self.highlight(key or "", scroll=False)

    def record(self, key):
        if not key or key[0] not in ("D", "R"):
            return
        records = dict(self.task.rules.records())[key[0]]
        if 0 < int(key[1:]) <= len(records):
            return records[int(key[1:]) - 1]

    def affected(self, key):
        if key.startswith("E"):
            return {int(key[1:]) - 1}
        r = self.record(key)
        return (
            {int(ref.partition(".")[0]) - 1 for ref in r["refs"] if ref != "origin"} if r else set()
        )

    def highlight(self, key, scroll=True):
        self.selected = key
        self.marked = self.affected(key)
        if self.task.dims:
            self.task.dims.highlight(key)
        if scroll and key in self.entries:
            with QSignalBlocker(self.tree):
                self.tree.setCurrentItem(self.entries[key])
                self.tree.scrollToItem(self.entries[key])
        self.update_buttons()
        self.task.window.view.update()

    def update_buttons(self):
        r = self.record(self.selected)
        self.edit.setEnabled(bool(self.selected))
        self.suppress.setEnabled(bool(r))
        self.remove.setEnabled(bool(r))
        self.suppress.setText("Resume" if r and r.get("suppressed") else "Suppress")

    def load(self):
        rules = self.task.rules
        rules.rows.setCurrentIndex(rules.rows.findData(self.selected))
        return rules

    def toggle_record(self):
        if self.record(self.selected):
            self.load().toggle_suppressed()

    def remove_record(self):
        if self.record(self.selected):
            rules = self.load()
            self.selected = ""
            rules.delete()

    def open(self, *_):
        t = self.task
        key = self.selected
        if not key:
            return
        if key.startswith("E"):
            if t.clicks:
                t.feedback.setText("Finish or discard the current picks before selecting geometry.")
                return
            t.select(int(key[1:]) - 1)
            t.scroll.ensureWidgetVisible(t.selection)
            return
        rules = self.load()
        entry = t.dims.boxes.get(key)
        if entry and not entry[1].isReadOnly() and key in t.dims.segments:
            # The navigator may have just re-opened in a floating command.
            # Keyboard input belongs to the dimension in the graphics window.
            entry[1].window().activateWindow()
            entry[1].setFocus()
            entry[1].selectAll()
        else:
            if not rules.show_rules.isChecked():
                rules.show_rules.click()
            t.scroll.ensureWidgetVisible(rules)
