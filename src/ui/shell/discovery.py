"""Command discovery. Display routes are derived from the actual ribbon group model."""
from PySide6.QtCore import Qt, QSize, QStringListModel, QRect
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import QCompleter, QStyledItemDelegate, QStyle

from .ribbon import paths, sections, command_action, dark_icons, route_icon
from ui.style import icon


class CommandNames(QStringListModel):
    """Render only visible suggestions, including methods and human search aliases."""
    def __init__(self, parent, labels, lookup, names, locations):
        super().__init__(list(dict.fromkeys(labels)), parent)
        self.lookup, self.names, self.locations = lookup, names, locations

    def dark(self):
        return dark_icons(self.parent().window()) if self.parent() is not None else False

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or role not in (Qt.DecorationRole, Qt.UserRole, Qt.ToolTipRole):
            return super().data(index, role)
        title = super().data(index, Qt.DisplayRole)
        route = self.lookup.get(title.lower(), "")
        key = route.split("/")[0]
        if key == "see_thru":
            key = "visibility"
        if role == Qt.DecorationRole:
            return route_icon(route, self.dark())
        places = self.locations.get(key, ())
        path = "   ›   ".join(places[0]) if places else "File" if key in self.names else "View"
        command = self.names.get(key, title)
        if role == Qt.ToolTipRole:
            return command + "\n" + "\n".join("  ›  ".join(p) for p in places)
        return path if title.lower() == command.lower() else command + "    ·    " + path


class Match(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(360, 46)

    def paint(self, painter, option, index):
        painter.save()
        r = option.rect
        painter.setClipRect(r)
        active = bool(option.state & (QStyle.State_Selected | QStyle.State_MouseOver))
        model = index.model()
        while hasattr(model, "sourceModel"):
            model = model.sourceModel()
        dark = isinstance(model, CommandNames) and model.dark()
        bg = ("#155676" if active else "#203440") if dark else ("#d7eef7" if active else "#ffffff")
        painter.fillRect(r, QColor(bg))
        artwork = index.data(Qt.DecorationRole)
        if artwork is not None:
            artwork.paint(painter, QRect(r.x()+9, r.y()+9, 27, 27))
        font = option.font
        colors = ("#f3faff", "#c3e4fa") if dark else ("#132c38", "#415d6c")
        for line, (role, size, color) in enumerate(((Qt.DisplayRole, 13, colors[0]), (Qt.UserRole, 11, colors[1]))):
            font.setPixelSize(size)
            font.setBold(line==0)
            painter.setFont(font)
            painter.setPen(QColor(color))
            text = QFontMetrics(font).elidedText(index.data(role) or "", Qt.ElideRight, r.width()-60)
            painter.drawText(r.x()+48, r.y()+18+17*line, text)
        painter.restore()


def attach(owner, names, aliases, methods, tabs):
    from .language import japanese
    owner.paths = paths(tabs, names)
    labels = list(names.values()) + list(aliases) + list(methods)
    for title in tuple(labels):
        translated = japanese(title)
        route = owner.lookup.get(title.lower())
        if route and translated != title and translated.lower() not in owner.lookup:
            owner.lookup[translated.lower()] = route
            labels.append(translated)
    model = CommandNames(owner.finder, labels, owner.lookup, names, owner.paths)
    completer = QCompleter(model, owner.finder)
    completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    completer.setFilterMode(Qt.MatchFlag.MatchContains)
    completer.setMaxVisibleItems(8)
    popup = completer.popup()
    popup.setItemDelegate(Match(popup))
    popup.setMinimumWidth(382)
    popup.setIconSize(QSize(27, 27))
    popup.setAccessibleName("Commands and ribbon locations")
    def context(pos):
        item = popup.indexAt(pos)
        if item.isValid():
            key = owner.lookup.get(item.data().lower(), "").partition("/")[0]
            owner.ribbon_options.add_from_search(key, popup, pos)
    popup.setContextMenuPolicy(Qt.CustomContextMenu)
    popup.customContextMenuRequested.connect(context)
    owner.finder.setCompleter(completer)
    completer.activated[str].connect(owner.search)
    owner.finder.returnPressed.connect(owner.search)


def menu_contents(menu, owner, names, tabs):
    """Use the same routes even when the ribbon has been minimized."""
    menu.clear()
    dark = dark_icons(owner)
    if owner.editor:
        menu.addAction(icon("restore_dialog", dark), "Show command window", owner.command_host.recover).setShortcut("Ctrl+F3")
        menu.addAction(icon("toggle_dialog", dark), "Collapse or expand command", lambda: owner.command("toggle_dialog"))
        menu.addSeparator()
    for tab, catalog in tabs.items():
        if tab == "Sketch" and not (owner.editor and owner.editor.kind == "sketch"):
            continue
        specs = tuple(sections(tab, catalog, names))
        if not specs:
            continue
        group = menu.addMenu(icon(specs[0].commands[0], dark), tab)
        for spec in specs:
            sub = group.addMenu(icon(spec.commands[0], dark), spec.name)
            for key in spec.commands:
                command_action(sub, owner, names[key], key)
