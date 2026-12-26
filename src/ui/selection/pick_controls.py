"""Command-local pick controls. Every menu reads the same live filter and rule models."""
from functools import lru_cache

from PySide6.QtCore import Qt, QPoint, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMenu, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from ui.style import icon

SYMBOLS = {
    "complete": '<path d="M3 13l6 6L21 4" stroke="#328445" stroke-width="3" fill="none"/>',
    "required": '<path d="M4 12h16M12 4v16M6 6l12 12m0-12L6 18" stroke="#b44413" stroke-width="2"/>',
    "target": '<circle cx="12" cy="12" r="7.1" fill="none" stroke="#334953" stroke-width="1.5"/>'
              '<path d="M12 1v7m0 8v7M1 12h7m8 0h7" stroke="#334953" stroke-width="1.5"/>'
              '<circle cx="12" cy="12" r="2.4" fill="#ffa425" stroke="#964e04" stroke-width="1"/>',
    "options": ''.join(f'<circle cx="{x}" cy="12" r="1.85" fill="{color}"/>'
                       for x, color in ((5,"#334953"), (12,"#b96608"), (19,"#334953"))),
    "reverse": '<path d="M4 8h16l-4-5M20 16H4l4 5" stroke="#334953" stroke-width="2" fill="none"/>'
               '<path d="M16 3l4 5-6 1M8 21l-4-5 6-1" stroke="#075975" fill="#5dd2ec"/>',
}
FILTER_ICONS = {
    "body":"block", "solid":"block", "sheet":"sheet_faces", "feature":"edit",
    "component":"add_component", "face":"geometry_plane", "edge":"extract_edge",
    "curve":"composite", "csys":"csys", "point":"point", "axis":"axis",
    "plane":"plane", "direction":"geometry_axis", "annotation":"annotation_note",
}


@lru_cache(maxsize=6)
def symbol(name, dropdown=False):
    drawing = SYMBOLS[name]
    if dropdown:
        drawing += '<path d="M27 10h8l-4 5z" fill="#334953"/>'
    width = 37 if dropdown else 24
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 24">{drawing}</svg>'
    renderer = QSvgRenderer(svg.encode("utf-8"))
    result = QIcon()
    for scale in (1, 2, 3, 4):
        pix = QPixmap(width*scale, 24*scale)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        renderer.render(painter)
        painter.end()
        result.addPixmap(pix)
    return result


def control(name, title, parent, callback=None, *, dropdown=False):
    button = QToolButton(parent)
    button.setObjectName("selection_" + name)
    button.setAccessibleName(title)
    button.setToolTip(title)
    button.setAutoRaise(False)
    button.setIcon(symbol(name, dropdown))
    button.setIconSize(QSize(29 if dropdown else 18, 18))
    button.setFixedSize(37 if dropdown else 23, 23)
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.TabFocus)
    button.setStyleSheet("""
        QToolButton {background:#fcfdfe; border:1px solid #b5c2c8; border-radius:0; padding:0;}
        QToolButton[armed="true"] {background:#ffda59; border-color:#c29b26;}
        QToolButton:hover, QToolButton:focus {background:#cce8f5; border-color:#177491;}
        QToolButton::menu-indicator {image:none;}
    """)
    if callback is not None:
        button.clicked.connect(callback)
    return button


def recolor(button, on):
    if button.property("armed") != on:
        button.setProperty("armed", on)
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()


def current(panel):
    return panel is not None and getattr(getattr(panel, "window", None), "editor", None) is panel


def _items(box):
    return [(box.itemData(i), box.itemText(i)) for i in range(box.count())]


def _select(box, data):
    index = box.findData(data)
    if index >= 0 and box.currentIndex() != index:
        box.setCurrentIndex(index)


def _options(panel, key):
    w = panel.window
    picker = getattr(panel, "selection_types", None)
    if callable(picker):
        kinds = picker(key)
    elif key in getattr(panel, "picks", {}):
        request = panel.picks[key][0]
        kinds = {"direction":("axis","direction","plane"), "origin":("point","csys")}.get(request,(request,))
    elif panel.kind == "constraint":
        kinds = ("face", "edge", "axis", "plane", "point", "csys", "component")
    elif key in ("moving","reference","other","existing","destination_part"):
        kinds = ("component","face","edge")
    elif key in ("plane","mirror"):
        kinds = ("plane","face")
    elif key in ("edge","edges","edge2","sections"):
        kinds = ("edge","curve","face","feature")
    elif key in ("face","boundary_faces","face2"):
        kinds = ("face",)
    elif key in ("section","region_pick","region_toggle","section_face"):
        kinds = ("curve","edge","feature","face")
    else:
        kinds = None
    return [(k,t) for k,t in _items(w.filter) if k in ("all","mixed") or not kinds or k in kinds]


def _set_filter(panel, kind, sub=""):
    if not current(panel) or kind == "mixed":
        return
    w = panel.window
    w.filters.restore({kind: {sub} if sub else set()} if kind != "all" else {})


def _rules(panel, key):
    bar = panel.window.intent
    if bar.target is not None and bar.target.panel is panel and bar.target.field == key:
        return bar.rule
    return None


def _apply_rule(panel, key, value):
    if current(panel) and (box := _rules(panel, key)) is not None:
        _select(box, value)


def _filter_icon(kind):
    return icon(FILTER_ICONS[kind]) if kind in FILTER_ICONS else symbol("target")


def _choice(menu, text, key, checked, apply, artwork=None):
    action = menu.addAction(text)
    action.setData(key)
    if artwork:
        action.setIcon(artwork)
    action.setCheckable(True)
    action.setChecked(checked)
    action.triggered.connect(lambda *_: apply(key))
    return action


def fill_menu(menu, panel, key, source):
    menu.clear()
    if not current(panel):
        return
    w = panel.window
    box = _rules(panel,key)
    if box is not None and box.count() > 1:
        menu.addSection("Selection Intent")
        for data, label in _items(box):
            _choice(menu, label, data, data == box.currentData(),
                    lambda k: _apply_rule(panel,key,k), box.itemIcon(box.findData(data)))
    menu.addSection("Type Filter")
    for kind, title in _options(panel,key):
        if kind == "mixed":
            continue
        choices = w.filters.options(kind)
        active = w.filter.currentData() == kind
        if choices:
            child = menu.addMenu(_filter_icon(kind), title)
            child.menuAction().setData(kind)
            _choice(child, "All " + title.lower(), "", active and not w.filters.rules.get(kind),
                    lambda _, k=kind: _set_filter(panel,k))
            for sub,label in choices:
                _choice(child, label, sub, active and sub in w.filters.rules.get(kind,set()),
                        lambda v, k=kind: _set_filter(panel,k,v))
        else:
            _choice(menu, title, kind, active, lambda k: _set_filter(panel,k), _filter_icon(kind))
    menu.addSeparator()
    menu.addAction("Selection Options…", lambda: show_options(source))
    menu.addAction("Selection Filters…", lambda: w.resources.show_page("selection"))


def _copy(box):
    copy = QComboBox()
    for i,(data,text) in enumerate(_items(box)):
        copy.addItem(box.itemIcon(i), text, data)
    copy.setCurrentIndex(box.currentIndex())
    return copy


class Options(QDialog):
    """Edit a staged selection. Closing this dialog never confirms the parent feature."""
    def __init__(self, source):
        super().__init__(source, Qt.Dialog | Qt.WindowCloseButtonHint)
        self.setObjectName("selectionOptions")
        self.setWindowTitle("Selection Options")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowModality(Qt.WindowModal)
        self.setMinimumWidth(334)
        self.panel, self.key, self.source = source.panel, source.key, source
        w = self.panel.window
        self.epoch = w.doc.owner, w.doc.revision, w.doc.work
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 9)
        layout.setSpacing(6)
        label = QLabel(source.pick.accessibleName() if hasattr(source,"pick") else source.title)
        label.setStyleSheet("color:#075a74; font-weight:600;")
        layout.addWidget(label)
        form = QFormLayout()
        form.setVerticalSpacing(5)
        layout.addLayout(form)
        source_rule = _rules(self.panel, self.key)
        self.rule = None
        self.modifiers = {}
        self.edited = {}
        self.target = w.intent.target if source_rule is not None else None
        if source_rule is not None and source_rule.count() > 1:
            self.rule = _copy(source_rule)
            self.rule.setAccessibleName("Selection Intent")
            form.addRow("Selection Intent", self.rule)
            self.rule.currentIndexChanged.connect(self.rule_changed)
        self.option_form = QFormLayout()
        self.option_form.setContentsMargins(0,0,0,0)
        self.option_form.setVerticalSpacing(4)
        form.addRow(self.option_form)
        self.rule_changed()
        self.type = QComboBox()
        self.type.setAccessibleName("Type Filter")
        for k,title in _options(self.panel, self.key):
            self.type.addItem(_filter_icon(k), title, k)
        idx = self.type.findData(w.filter.currentData())
        if idx < 0:
            self.type.insertItem(0, "Keep current filter", "mixed")
        self.type.setCurrentIndex(max(0, idx))
        self.subtype = QComboBox()
        self.subtype.setAccessibleName("Subtype")
        form.addRow("Type Filter", self.type)
        form.addRow("Subtype", self.subtype)
        self.type.currentIndexChanged.connect(self.refresh_types)
        self.refresh_types()
        self.original = self.type.currentData(), self.subtype.currentData()
        self.scope, self.priority = _copy(w.selection.scope), _copy(w.selection.priority)
        form.addRow("Selection Scope", self.scope)
        form.addRow("Priority", self.priority)
        self.box = getattr(source, "box", None)
        self.candidates = None
        if self.box is not None:
            self.search = QLineEdit()
            self.search.setPlaceholderText("Find a reference")
            self.search.setClearButtonEnabled(True)
            self.candidates = QListWidget()
            self.candidates.setAccessibleName("Compatible references")
            self.candidates.setMaximumHeight(165)
            for i, (data, title) in enumerate(_items(self.box)):
                if data is None:
                    continue
                item = QListWidgetItem(self.box.itemIcon(i), title)
                item.setData(Qt.UserRole, data)
                item.setToolTip(str(data))
                self.candidates.addItem(item)
                if i == self.box.currentIndex() and getattr(source, "complete", True):
                    self.candidates.setCurrentItem(item)
            self.initial_item = self.candidates.currentItem()
            self.search.textChanged.connect(self.filter_text)
            self.candidates.itemDoubleClicked.connect(lambda *_: self.accept())
            layout.addWidget(self.search)
            layout.addWidget(self.candidates)
        else:
            notice = QLabel(w.intent.rule.toolTip())
            notice.setWordWrap(True)
            layout.addWidget(notice)
        actions = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.problem = QLabel()
        self.problem.setWordWrap(True)
        self.problem.setStyleSheet("color:#873917; background:#ffecd5; padding:3px;")
        self.problem.hide()
        layout.addWidget(self.problem)
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        self.filters_button = actions.addButton("More Filters…", QDialogButtonBox.ActionRole)
        self.filters_button.clicked.connect(self.more)
        layout.addWidget(actions)
        self.actions = actions

    def rule_changed(self):
        while self.option_form.rowCount():
            self.option_form.removeRow(0)
        self.modifiers.clear()
        read = getattr(self.target, "selection_options", None)
        if read is None:
            return
        rule = self.rule.currentData() if self.rule is not None else None
        for key, label, default in read(rule):
            value = self.edited.get(key,default)
            if isinstance(default,bool):
                entry = QCheckBox(label)
                entry.setChecked(value)
                entry.toggled.connect(lambda v,k=key: self.edited.update({k:v}))
                self.option_form.addRow(entry)
            else:
                entry = QDoubleSpinBox()
                entry.setDecimals(9)
                entry.setRange(0.0,90.0)
                entry.setSingleStep(0.5)
                entry.setValue(value)
                entry.setKeyboardTracking(False)
                entry.valueChanged.connect(lambda v,k=key: self.edited.update({k:v}))
                self.option_form.addRow(label,entry)
            entry.setAccessibleName(label)
            self.modifiers[key] = entry

    def refresh_types(self):
        filters = self.panel.window.filters
        kind = self.type.currentData()
        self.subtype.clear()
        self.subtype.addItem("All", "")
        for value, label in filters.options(kind):
            self.subtype.addItem(label, value)
        self.subtype.setEnabled(self.subtype.count() > 1)
        selected = filters.rules.get(kind, set())
        if len(selected) == 1:
            _select(self.subtype, next(iter(selected)))
        elif selected:
            self.subtype.addItem("Keep multiple types", None)
            self.subtype.setCurrentIndex(self.subtype.count()-1)

    def filter_text(self, text):
        text = text.casefold().strip()
        for i in range(self.candidates.count()):
            item = self.candidates.item(i)
            item.setHidden(text not in (item.text()+" "+str(item.data(Qt.UserRole))).casefold())

    def more(self):
        self.reject()
        if current(self.panel):
            self.panel.window.resources.show_page("selection")

    def accept(self):
        panel, key = self.panel, self.key
        if not current(panel) or self.epoch != (panel.d.owner, panel.d.revision, panel.d.work):
            self.reject()
            return
        choice = -1
        if self.candidates is not None:
            item = self.candidates.currentItem()
            if item is not None and not item.isHidden() and item is not self.initial_item:
                choice = self.box.findData(item.data(Qt.UserRole))
                if choice < 0:
                    self.reject()
                    return
        w = panel.window
        if self.target is not None and w.intent.target is not self.target:
            self.reject()
            return
        if self.rule is not None:
            previous_rule = w.intent.rule.currentData()
            _apply_rule(panel, key, self.rule.currentData())
        if self.modifiers and self.edited:
            changes = {k:self.edited[k] for k in self.modifiers if k in self.edited}
            if changes:
                try:
                    self.target.set_selection_options(changes)
                except ValueError as exc:
                    if self.rule is not None:
                        _apply_rule(panel,key,previous_rule)
                    self.problem.setText(str(exc))
                    self.problem.show()
                    return
        values = self.type.currentData(), self.subtype.currentData()
        if values != self.original:
            _set_filter(panel, *values)
        for box, replacement in ((w.selection.scope, self.scope), (w.selection.priority, self.priority)):
            new = replacement.currentData()
            old = box.currentData()
            if new != old:
                if not hasattr(panel,"pick_overrides"):
                    panel.pick_overrides = {}
                original, temporary = panel.pick_overrides.get(box, (old, old))
                panel.pick_overrides[box] = (original if temporary == old else old, new)
                _select(box, new)
        if choice >= 0:
            self.box.setCurrentIndex(choice)
            self.box.activated.emit(choice)
        super().accept()


def show_options(source):
    if not current(source.panel):
        return
    source.arm_row()
    if not current(source.panel):
        return
    if hasattr(source.panel, "load_references"):
        source.panel.load_references(source.key)
    box = Options(source)
    source.options_dialog = box
    box.open()
    where = source.more.mapToGlobal(QPoint(source.more.width()+4, 0))
    screen = source.more.screen().availableGeometry()
    if where.x()+box.width() > screen.right():
        where.setX(max(screen.left(), source.mapToGlobal(QPoint()).x() - box.width() - 5))
    where.setY(max(screen.top()+24, min(where.y(), screen.bottom()-box.height()-12)))
    box.move(where)


def add_controls(source, layout):
    source.more = control("options", "Selection Options…", source, lambda: show_options(source))
    source.target = control("target", "Select in graphics window", source, source.arm_row)
    layout.addWidget(source.more)
    layout.addWidget(source.target)
    source.target.setContextMenuPolicy(Qt.CustomContextMenu)
    source.target.customContextMenuRequested.connect(lambda _: target_menu(source))


def target_menu(source):
    source.arm_row()
    popup = QMenu(source)
    popup.setAttribute(Qt.WA_DeleteOnClose)
    fill_menu(popup, source.panel, source.key, source)
    popup.popup(source.target.mapToGlobal(QPoint(0, source.target.height())))


class TypeSelector(QWidget):
    """A small pick-type dropdown over the view, independent of the section toolbar."""
    def __init__(self, w):
        super().__init__(w.view)
        self.w = w
        self.source = None
        self.setObjectName("selectionType")
        self.setAccessibleName("Selection Type")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.button = control("target", "Selection Type", self, dropdown=True)
        self.button.setPopupMode(QToolButton.InstantPopup)
        self.menu = QMenu(self.button)
        self.menu.aboutToShow.connect(self.populate)
        self.button.setMenu(self.menu)
        layout.addWidget(self.button)
        self.setFixedSize(self.button.size())
        self.hide()

    def bind(self, source):
        if not current(source.panel) or source.isHidden():
            return
        self.source = source
        self.show()
        self.place()

    def place(self):
        if self.isHidden():
            return
        view = self.parentWidget()
        bar = self.w.intent
        point = QPoint(max(4, (view.width()-self.width())//2), 6)
        if not bar.isHidden():
            if bar.x() > self.width()+7:
                point.setX(bar.x()-self.width()-3)
            elif bar.geometry().right()+self.width()+5 < view.width():
                point.setX(bar.geometry().right()+3)
            else:
                point.setY(bar.geometry().bottom()+4)
        elif self.w.command_host.isVisible() and self.w.command_host.isFloating():
            host_end = view.mapFromGlobal(self.w.command_host.frameGeometry().topRight()).x()+8
            if host_end < view.width()-self.width():
                point.setX(max(point.x(),host_end))
        self.move(point)
        self.raise_()

    def populate(self):
        source = self.source
        self.menu.clear()
        if source and current(source.panel):
            fill_menu(self.menu,source.panel,source.key,source)

    def detach(self, source=None):
        if source is None or self.source is source:
            self.source = None
            self.hide()
