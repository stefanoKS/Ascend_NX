"""Presentation of station handles. Model references stay in the original user roles."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QListView, QStyledItemDelegate

from .selection_art import decorate_button, decorate_station, option_icon, rule_icon


class _PathLabel(QStyledItemDelegate):
    """Abbreviate only the generated Edge suffixes when space is tight."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        compact = index.data(Qt.UserRole + 1)
        if compact:
            available = self.parent().viewport().width() - option.decorationSize.width() - 16
            if option.fontMetrics.horizontalAdvance(option.text) > available:
                option.text = compact


def add_reference(panel, box, handle, owner, key):
    """Resolve once per handle against the panel's uncompressed owner table."""
    from modeling.curve.path_token import read
    from modeling.curve.station_path import members

    try:
        refs = members(panel.d.active.shapes, owner, key,
                       station_sources=getattr(panel, "station_sources", ()))
        path = []
        for ref in refs:
            uid, edge = ref.rsplit(":", 1)
            path.append((panel.entries[uid]["name"], edge))
        info = read(key)
        rule = info["row"]["rule"] if info else "Single"
    except (ValueError, KeyError, IndexError, RuntimeError):
        # A stale reference may be opened for repair. Do not invent an index.
        path, rule = [], ""
    detail = " → ".join(f"{name} · {edge}" for name, edge in path)
    compact = ""
    if len(path) > 1:
        # Keep both endpoints readable in narrow panels. Full names, edge
        # identifiers and intermediate members remain available on hover.
        first, last = path[0], path[-1]
        link = " → " if len(path) == 2 else " → … → "
        title = link.join(f"{name}:{edge}" for name, edge in (first, last))
        compact = link.join(f"{name}:E{edge.removeprefix('Edge')}" for name, edge in (first, last))
    elif path:
        title = detail
    else:
        title = panel.window.tabs.caption("Unavailable support")
    box.options[handle] = title
    box.menu.addItem(title, handle)
    detail = detail or title
    box.menu.setItemData(box.menu.count() - 1, detail, Qt.ToolTipRole)
    if not hasattr(box, "station_labels"):
        box.station_labels = {}
    box.station_labels[handle] = (rule, detail, compact)


def decorate_controls(box, dark, *, continuation=False):
    """Style ordered references. Only continuation lists delegate availability."""
    add = box.add_button
    earlier, later, remove = box.order_buttons
    decorate_station(add, "station_add", dark)
    decorate_button(earlier, "earlier", dark)
    decorate_button(later, "later", dark)
    remove.setToolTip("Remove selected row")
    for button in (add, earlier, later):
        button.setToolTip(button.accessibleName())
        button.setText("")
        button.setIconSize(QSize(16, 16))
        button.setStyleSheet("QPushButton {padding:4px 2px;}")

    if not continuation:
        # StationEdit owns availability for ordered stations during replacement.
        return

    def availability(*_):
        row = box.list.currentRow()
        candidate = box.menu.currentData()
        add.setEnabled(candidate in box.options and candidate not in box.value())
        earlier.setEnabled(row > 0)
        later.setEnabled(0 <= row < box.list.count() - 1)
        remove.setEnabled(row >= 0)

    box.list.currentRowChanged.connect(availability)
    box.menu.currentIndexChanged.connect(availability)
    box.changed.connect(availability)
    availability()


class StationArt:
    """A flip belongs to its handle, independent of current row and list order."""

    def __init__(self, panel, box):
        self.tabs = panel.window.tabs
        self.box = box
        self.flipped = set()
        self.enabled = False
        self.box.list.station_art = self
        self.box.list.setProperty("selectionArtwork", "stationList")
        self.box.list.setIconSize(QSize(16, 16))
        self.box.list.setResizeMode(QListView.Adjust)
        self.box.list.setItemDelegate(_PathLabel(self.box.list))
        decorate_controls(box, self.tabs.dark)

    def update(self, flips, enabled=None):
        if enabled is not None:
            self.enabled = enabled
        self.flipped = set(flips) if self.enabled else set()
        self.refresh(self.tabs.dark)

    def refresh(self, dark):
        labels = getattr(self.box, "station_labels", {})
        for i in range(self.box.list.count()):
            item = self.box.list.item(i)
            handle = item.data(Qt.UserRole)
            rule, tip, compact = labels.get(handle, ("Feature", item.text(), ""))
            if compact and item.data(Qt.UserRole + 1) != compact:
                item.setData(Qt.UserRole + 1, compact)
            if not rule:
                plate = option_icon("required", dark)
            elif handle in self.flipped:
                plate = option_icon("reverse", dark)
                tip = self.tabs.caption("Reversed") + " · " + tip
            else:
                plate = rule_icon(rule, dark)
            if item.icon().cacheKey() != plate.cacheKey():
                item.setIcon(plate)
            if item.toolTip() != tip:
                item.setToolTip(tip)
                item.setData(Qt.AccessibleTextRole, tip)
