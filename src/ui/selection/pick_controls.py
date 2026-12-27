"""Command-local pick controls. Every menu reads the same live filter and rule models."""
from functools import lru_cache

from PySide6.QtCore import Qt, QPoint, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMenu, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from .selection_art import decorate_filters, decorate_rules, filter_icon, option_icon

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


@lru_cache(maxsize=6)
def symbol(name, dropdown=False, *, dark=False):
    drawing = SYMBOLS[name]
    if dropdown:
        drawing += '<path d="M27 10h8l-4 5z" fill="#334953"/>'
    if dark:
        drawing = drawing.replace("#334953", "#e5f3fa").replace("#b96608", "#ffbd65")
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
    if panel is None or getattr(getattr(panel, "window", None), "editor", None) is not panel:
        return False
    if getattr(panel, "applied", False):
        return False
    doc = panel.window.doc
    actual = doc.owner, doc.revision, doc.work
    return getattr(panel, "epoch", actual) == actual


def _items(box):
    return [(box.itemData(i), box.itemText(i)) for i in range(box.count())]


def _select(box, data):
    index = box.findData(data)
    if index >= 0 and box.currentIndex() != index:
        box.setCurrentIndex(index)


def _options(panel, key, rule=None):
    from .curve_filters import kinds_for
    w = panel.window
    target = w.intent.target
    if target is not None and target.panel is panel:
        specific = kinds_for(target, key, rule or w.intent.rule.currentData())
        if specific:
            return [(k,t) for k,t in _items(w.filter) if k == "all" or k in specific]
    picker = getattr(panel, "selection_types", None)
    row = getattr(getattr(panel, "input_rows", None), "rows", {}).get(key)
    supplied = getattr(getattr(panel, "collector", None), "selection_types", None)
    if panel.kind == "studio_spline" and key == "points":
        kinds = ("point", "curve", "edge")
    elif callable(picker):
        kinds = picker(key)
    elif supplied and (declared := supplied(key)):
        kinds = declared
    elif row and key not in panel.input_rows.special:
        kinds = row.kinds
    elif key in getattr(panel, "picks", {}):
        request = panel.picks[key][0]
        kinds = {"direction":("axis","direction","plane"), "origin":("point","csys")}.get(request,(request,))
    elif panel.kind == "constraint":
        kinds = ("face", "edge", "axis", "plane", "point", "csys", "component")
    elif key in ("moving","reference","other","existing","destination_part"):
        kinds = ("component","face","edge")
    elif key in ("plane","mirror"):
        kinds = ("plane","face")
    elif key in ("section", "guide", "sections", "guides", "source", "second") and (
            getattr(getattr(panel, "collector", None), "family", None) == "path_input"):
        kinds = ("curve", "feature", "edge")
    elif key == "sections" and panel.kind in ("extrude","revolve"):
        kinds = ("curve", "feature")
    elif key in ("edge","edges","edge2","sections"):
        kinds = ("edge","curve","face","feature")
    elif key in ("face","boundary_faces","face2"):
        kinds = ("face",)
    elif key in ("section","section_keys","region_pick","region_toggle","section_face"):
        kinds = ("curve","edge","feature","face")
    elif key in ("point_refs", "position", "origin", "first_point", "last_point"):
        kinds = ("point",)
    elif key in ("direction", "axis", "axis2"):
        kinds = ("axis", "direction", "plane", "face")
    elif key in ("target", "targets", "tools", "tool"):
        kinds = ("solid", "sheet", "body", "feature")
    elif key in ("start_ref", "end_plane"):
        kinds = ("face", "plane", "body", "solid", "sheet")
    else:
        kinds = None
    return [(k,t) for k,t in _items(w.filter) if k in ("all","mixed") or not kinds or k in kinds]


def _set_filter(panel, kind, sub=""):
    if not current(panel) or kind == "mixed":
        return
    w = panel.window
    w.filters.restore({kind: {sub} if sub else set()} if kind != "all" else {})


def _seed_filter(panel, key, rule):
    """Stage the seed required by the next pick without changing live filters."""
    from .curve_filters import FACE_RULES, INDIVIDUAL, kinds_for
    bar = panel.window.intent
    target = bar.target
    if not target or bar.rule.currentData() == rule:
        return panel.window.filter.currentData()
    if target.family == "surface":
        if key == "wall" and rule != "Faces":
            return "face"
        # Law Extension accepts an entire curve or a sheet edge. Its rule
        # expands a picked edge without forcing a change of seed type.
        if key == "chain":
            return kinds_for(target, key, rule)[0]
        return panel.window.filter.currentData()
    if key == "edges" and rule in ("Loop", "Chain"):
        shape = target.shape
        return "face" if shape is not None and shape.Faces else "edge"
    if rule in FACE_RULES:
        return "face"
    if rule in INDIVIDUAL or (rule == "Feature" and key == "edges"):
        return "edge"
    if rule in ("Infer", "Feature", "Group", "section", "region_pick", "region_toggle"):
        return "all"
    return panel.window.filter.currentData()


def _rules(panel, key):
    bar = panel.window.intent
    if bar.target is not None and bar.target.panel is panel and bar.target.field == key:
        return bar.rule
    return None


def _apply_rule(panel, key, value):
    if current(panel) and (box := _rules(panel, key)) is not None:
        _select(box, value)


def _choice(menu, text, key, checked, apply, artwork=None):
    action = menu.addAction(text)
    action.setData(key)
    if artwork:
        action.setIcon(artwork)
    action.setCheckable(True)
    action.setChecked(checked)
    action.triggered.connect(lambda *_: apply(key))
    return action


def _context(panel):
    bar = panel.window.intent
    return (bar.target, getattr(bar.target, "field", None), bar.pointer.source,
            getattr(panel, "active", None), bar.rule.currentData(), getattr(panel, "epoch", None),
            getattr(bar.target, "pick_generation", None))


def fill_menu(menu, panel, key, source):
    menu.clear()
    if not current(panel):
        return
    w = panel.window
    dark = w.tabs.dark
    opened = _context(panel)

    def act(callback, *args):
        # A menu event may be queued until another row owns the same panel.
        if current(panel) and _context(panel) == opened:
            callback(*args)

    box = _rules(panel,key)
    if box is not None and box.count() > 1:
        menu.addSection("Selection Intent")
        for data, label in _items(box):
            _choice(menu, label, data, data == box.currentData(),
                    lambda k: act(_apply_rule,panel,key,k), box.itemIcon(box.findData(data)))
    menu.addSection("Type Filter")
    for kind, title in _options(panel,key):
        if kind == "mixed":
            continue
        choices = w.filters.options(kind)
        active = w.filter.currentData() == kind
        if choices:
            child = menu.addMenu(filter_icon(kind,dark), title)
            child.menuAction().setData(kind)
            _choice(child, "All " + title.lower(), "", active and not w.filters.rules.get(kind),
                    lambda _, k=kind: act(_set_filter,panel,k), filter_icon(kind,dark))
            for sub,label in choices:
                _choice(child, label, sub, active and sub in w.filters.rules.get(kind,set()),
                        lambda v, k=kind: act(_set_filter,panel,k,v), filter_icon(kind,dark,subtype=sub))
        else:
            _choice(menu, title, kind, active, lambda k: act(_set_filter,panel,k), filter_icon(kind,dark))
    menu.addSeparator()
    menu.addAction(option_icon("selection_options",dark), "Selection Options…", lambda: act(show_options,source))
    menu.addAction(option_icon("filters",dark), "Selection Filters…", lambda: act(w.resources.show_page,"selection"))


def _copy(box):
    copy = QComboBox()
    for i,(data,text) in enumerate(_items(box)):
        copy.addItem(box.itemIcon(i), text, data)
    copy.setCurrentIndex(box.currentIndex())
    return copy


class _Degrees(QDoubleSpinBox):
    def textFromValue(self, value):
        loc = self.locale()
        return loc.toString(value, "f", self.decimals()).rstrip("0").rstrip(loc.decimalPoint())


class _Search(QLineEdit):
    """Keyboard navigation must never accept a hidden reference."""
    def __init__(self, options):
        super().__init__()
        self.options = options

    def keyPressEvent(self, event):
        dialog = self.options
        if event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Return, Qt.Key_Enter):
            available = dialog.visible_matches()
            if not available:
                dialog.notice("No matching references")
                return
            if event.key() in (Qt.Key_Up, Qt.Key_Down):
                dialog.candidates.setFocus()
                dialog.candidates.setCurrentItem(available[-1 if event.key() == Qt.Key_Up else 0])
            elif len(available) != 1:
                dialog.notice("Choose one of the matching references")
            elif dialog.ordered is not None:
                item = available[0]
                item.setCheckState(Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked)
                self.selectAll()
            else:
                dialog.candidates.setCurrentItem(available[0])
                dialog.accept()
            return
        super().keyPressEvent(event)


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
        self.setWindowIcon(option_icon("selection_options",w.tabs.dark))
        self.epoch = w.doc.owner, w.doc.revision, w.doc.work
        self.input_context = _context(self.panel)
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
            decorate_rules(self.rule,w.tabs.dark,family=self.target.family)
            self.rule.setAccessibleName("Selection Intent")
            form.addRow("Selection Intent", self.rule)
            self.rule.currentIndexChanged.connect(self.rule_changed)
        self.option_form = QFormLayout()
        self.option_form.setContentsMargins(0,0,0,0)
        self.option_form.setHorizontalSpacing(10)
        self.option_form.setVerticalSpacing(4)
        form.addRow(self.option_form)
        self.rule_changed()
        self.type = QComboBox()
        self.type.setAccessibleName("Type Filter")
        for k,title in _options(self.panel, self.key):
            self.type.addItem(title, k)
        idx = self.type.findData(w.filter.currentData())
        if idx < 0:
            self.type.insertItem(0, "Keep current filter", "mixed")
        decorate_filters(self.type,w.tabs.dark)
        self.type.setCurrentIndex(max(0, idx))
        self.subtype = QComboBox()
        self.subtype.setAccessibleName("Subtype")
        form.addRow("Type Filter", self.type)
        form.addRow("Subtype", self.subtype)
        self.type.currentIndexChanged.connect(self.refresh_types)
        self.refresh_types()
        self.original = self.type.currentData(), self.subtype.currentData()
        self.scope, self.priority = _copy(w.selection.scope), _copy(w.selection.priority)
        decorate_filters(self.scope,w.tabs.dark,scope=True)
        decorate_filters(self.priority,w.tabs.dark)
        form.addRow("Selection Scope", self.scope)
        form.addRow("Priority", self.priority)
        self.box = getattr(source, "box", None)
        self.ordered = getattr(source, "ordered_box", None)
        # Ordered sweep stations use the same underlying value list as
        # Through Curves even when a full-width SelectRow carries the button.
        if (getattr(self.target, "family", None) == "path_input"
                and getattr(self.target, "ordered", False)
                and self.key in ("sections", "guides")):
            self.ordered = self.panel.fields[self.key]
        if self.box is None and self.ordered is None:
            value = getattr(self.panel, "fields", {}).get(self.key)
            if (isinstance(value, QComboBox) and self.key in (
                    "section", "direction", "axis", "plane", "origin", "position", "target",
                    "end_plane", "start_ref", "end_ref", "profile", "guide", "source", "second")):
                self.box = value
        if self.ordered is not None:
            self.box = self.ordered.menu
            self.initial_order = self.ordered.value()
            self.order = self.initial_order.copy()
        self.candidates = None
        if self.box is not None:
            self.search = _Search(self)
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
                if self.ordered is not None:
                    item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Checked if data in self.order else Qt.Unchecked)
                elif i == self.box.currentIndex() and getattr(source, "complete", True):
                    self.candidates.setCurrentItem(item)
            self.initial_item = self.candidates.currentItem()
            self.search.textChanged.connect(self.filter_text)
            if self.ordered is not None:
                self.candidates.itemChanged.connect(self.checked)
                self.candidates.setToolTip("Check references in the required order. Uncheck to remove.")
                self.number_rows()
            else:
                self.candidates.itemDoubleClicked.connect(lambda *_: self.accept())
            layout.addWidget(self.search)
            layout.addWidget(self.candidates)
        else:
            notice = QLabel(w.intent.rule.toolTip() if self.target else "Pick compatible geometry in the view.")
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
        self.filters_button.setIcon(option_icon("filters",w.tabs.dark))
        self.filters_button.clicked.connect(self.more)
        layout.addWidget(actions)
        self.actions = actions
        self.named_mode()

    def named_mode(self):
        """Offer name selection only when the rule accepts whole objects."""
        if self.box is None or not self.rule or not self.target:
            return
        rule = self.rule.currentData()
        if self.target.family == "path_input":
            on = rule == "Feature"
        elif self.target.family == "section":
            on = rule == "section"
        else:
            return
        self.search.setVisible(on)
        self.candidates.setVisible(on)

    def checked(self, item):
        data = item.data(Qt.UserRole)
        if item.checkState() == Qt.Checked:
            if data not in self.order:
                self.order.append(data)
        elif data in self.order:
            self.order.remove(data)
        self.number_rows()

    def number_rows(self):
        from PySide6.QtCore import QSignalBlocker
        positions = {key: n for n, key in enumerate(self.order, 1)}
        with QSignalBlocker(self.candidates):
            for i in range(self.candidates.count()):
                item = self.candidates.item(i)
                key = item.data(Qt.UserRole)
                prefix = f"{positions[key]}. " if key in positions else ""
                item.setText(prefix + self.ordered.options[key])

    def rule_changed(self):
        if hasattr(self, "type"):
            if hasattr(self, "box"):
                self.named_mode()
            from PySide6.QtCore import QSignalBlocker
            selected = _seed_filter(self.panel, self.key, self.rule.currentData())
            data = _options(self.panel, self.key, self.rule.currentData())
            with QSignalBlocker(self.type):
                self.type.clear()
                for key, title in data:
                    self.type.addItem(title, key)
                index = self.type.findData(selected)
                if index < 0:
                    index = max(0, self.type.findData("all"))
                self.type.setCurrentIndex(index)
                decorate_filters(self.type, self.panel.window.tabs.dark)
            self.refresh_types()
            # The command sets its own seed filter (a chain may need a
            # supporting face first). Only override it after an explicit edit.
            self.original = self.type.currentData(), self.subtype.currentData()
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
                entry.setIcon(option_icon(key,self.panel.window.tabs.dark))
                entry.setChecked(value)
                entry.toggled.connect(lambda v,k=key: self.edited.update({k:v}))
                self.option_form.addRow(entry)
            else:
                entry = _Degrees()
                entry.setDecimals(9)
                entry.setRange(0.0,90.0)
                entry.setSingleStep(0.5)
                entry.setValue(value)
                entry.setKeyboardTracking(False)
                entry.valueChanged.connect(lambda v,k=key: self.edited.update({k:v}))
                self.option_form.addRow(label,entry)
            entry.setAccessibleName(label)
            self.modifiers[key] = entry
        for left, right in (("chain_between", "stop_at_intersection"),
                            ("within_feature", "boundary_only")):
            if left not in self.modifiers or right not in self.modifiers:
                continue
            a, b = self.modifiers[left], self.modifiers[right]
            a.toggled.connect(lambda on, other=b: on and other.setChecked(False))
            b.toggled.connect(lambda on, other=a: on and other.setChecked(False))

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
        decorate_filters(self.subtype,self.panel.window.tabs.dark,subtype_of=kind)
        # A changed filter populates the subtype list after the dialog was shown.
        self.panel.window.appearance.translate_combo(self.subtype)

    def filter_text(self, text):
        text = text.casefold().strip()
        self.problem.hide()
        for i in range(self.candidates.count()):
            item = self.candidates.item(i)
            item.setHidden(text not in (item.text()+" "+str(item.data(Qt.UserRole))).casefold())
        matches = self.visible_matches()
        if text and len(matches) == 1:
            self.candidates.setCurrentItem(matches[0])
        elif text:
            self.candidates.setCurrentRow(-1)
        elif self.initial_item is not None:
            self.candidates.setCurrentItem(self.initial_item)

    def visible_matches(self):
        return [item for i in range(self.candidates.count())
                if not (item := self.candidates.item(i)).isHidden()]

    def notice(self, message):
        self.problem.setText(message)
        self.problem.show()

    def more(self):
        self.reject()
        if current(self.panel) and self.input_context == _context(self.panel):
            self.panel.window.resources.show_page("selection")

    def accept(self):
        panel, key = self.panel, self.key
        if (not current(panel) or self.epoch != (panel.d.owner, panel.d.revision, panel.d.work)
                or self.input_context != _context(panel)):
            self.reject()
            return
        choice = -1
        named = self.candidates is not None and not self.candidates.isHidden()
        if self.ordered is not None and named:
            if (self.ordered.value() != self.initial_order
                    or any(uid not in self.ordered.options for uid in self.order)):
                self.reject()
                return
            if (self.initial_order != self.order and self.rule
                    and getattr(self.target, "family", None) == "path_input"
                    and self.rule.currentData() != "Feature"):
                self.problem.setText("Use Feature Curves for named paths. Pick individual edges in the view.")
                self.problem.show()
                return
        elif named:
            item = self.candidates.currentItem()
            if self.search.text().strip() and (item is None or item.isHidden()):
                self.notice("Choose one of the matching references" if self.visible_matches()
                            else "No matching references")
                return
            if item is not None and not item.isHidden() and item is not self.initial_item:
                choice = self.box.findData(item.data(Qt.UserRole))
                if choice < 0:
                    self.reject()
                    return
        w = panel.window
        if self.target is not None and w.intent.target is not self.target:
            self.reject()
            return
        if self.target is not None and self.target.field != key:
            self.reject()
            return
        if (named and self.ordered is not None and self.order != self.initial_order
                and getattr(self.target, "family", None) == "path_input"):
            try:
                self.target.validate_order(self.order)
            except (ValueError, RuntimeError, KeyError) as exc:
                self.notice(str(exc))
                return
        if named and hasattr(self.ordered, "validate_order"):
            # Some ordered sets combine whole sheets with individual faces.
            # Check the staged result before applying any rule or filter.
            rule = self.rule.currentData() if self.rule is not None else None
            if (self.order != self.initial_order or self.edited
                    or self.rule is not None and rule != w.intent.rule.currentData()):
                angle = self.edited.get("tangent_angle") if "tangent_angle" in self.modifiers else None
                try:
                    self.ordered.validate_order(self.order, rule, angle)
                except (ValueError, RuntimeError, KeyError) as exc:
                    self.notice(str(exc))
                    return
        if self.rule is not None:
            previous_rule = w.intent.rule.currentData()
            _apply_rule(panel, key, self.rule.currentData())
            if (self.target.family == "direct"
                    and self.target.direct_rule != self.rule.currentData()):
                self.notice(w.prompt.text())
                return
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
        if named and self.ordered is not None and self.order != self.initial_order:
            try:
                if self.target and self.target.family == "path_input":
                    if self.order:
                        self.target.pick_group(self.order, append=False, remove=False)
                    else:
                        self.target.clear(key)
                elif not self.ordered.set_value(self.order):
                    raise ValueError("Choose compatible references")
            except (ValueError, RuntimeError, KeyError) as exc:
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


def show_options(source, *, arm=True):
    if not current(source.panel):
        return
    if arm and source.panel.window.intent.pointer.source is not source:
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
    if not current(source.panel):
        return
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
        appearing = self.isHidden()
        self.show()
        if appearing and not self.w.intent.isHidden():
            self.w.intent.place()
        else:
            self.place()

    def place(self):
        if self.isHidden():
            return
        view = self.parentWidget()
        bar = self.w.intent
        area = bar.available_strip()
        x = min((view.width()-self.width())//2, area.right()+1-self.width())
        point = QPoint(max(area.left(), x), area.top())
        if not bar.isHidden():
            if bar.y() >= area.top()+self.height()+3:
                point.setX(bar.x())
            elif bar.x()-area.left() >= self.width()+3:
                point.setX(bar.x()-self.width()-3)
            elif bar.geometry().right()+self.width()+3 <= area.right():
                point.setX(bar.geometry().right()+3)
            else:
                point.setY(bar.geometry().bottom()+4)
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
