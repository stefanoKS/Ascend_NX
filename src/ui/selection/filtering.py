"""Graphics-only filters. Classify original geometry, never the triangulated display mesh."""
from PySide6.QtCore import Qt, QSignalBlocker, QSize, QEvent
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QPushButton,
    QStackedWidget, QTabWidget, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ui.editor import combo, label
from ui.style import icon
from .selection_art import decorate_button, decorate_filters, filter_icon

SURFACES = (
    ("Plane", "Planar"), ("Cylinder", "Cylindrical"), ("Cone", "Conical"),
    ("Sphere", "Spherical"), ("Torus", "Toroidal"), ("BSplineSurface", "B-surface"),
    ("BezierSurface", "Bézier"), ("SurfaceOfRevolution", "Revolved"),
    ("SurfaceOfExtrusion", "Extruded"), ("OffsetSurface", "Offset"),
    ("Other", "Other surfaces"),
)
CURVES = (
    ("Line", "Line"), ("Arc", "Circular arc"), ("Circle", "Circle"),
    ("Ellipse", "Ellipse"), ("Parabola", "Parabola"), ("Hyperbola", "Hyperbola"),
    ("BSplineCurve", "B-spline"), ("BezierCurve", "Bézier"),
    ("OffsetCurve", "Offset curve"), ("Other", "Other curves"),
)
SOLIDS = (("single","Single solid"), ("multiple","Multiple solids")) + tuple(
    ("contains:"+key, "With " + label.lower() + (" faces" if key!="Other" else ""))
    for key,label in SURFACES
)
SUBTYPES = {
    "face": SURFACES, "sheet": SURFACES, "solid": SOLIDS,
    "body": (("solid","Solid Body"), ("sheet","Sheet Body")),
    "edge": CURVES, "curve": CURVES,
}


def type_of_surface(face):
    kind = type(face.Surface).__name__
    if kind == "Toroid":
        kind = "Torus"
    return kind if kind in dict(SURFACES) else "Other"


def type_of_curve(edge):
    kind = type(edge.Curve).__name__
    if kind in ("LineSegment", "Line"):
        return "Line"
    if kind in ("Circle", "ArcOfCircle"):
        return "Circle" if edge.isClosed() else "Arc"
    return kind if kind in dict(CURVES) else "Other"


def swatch(color):
    return QColor.fromRgbF(*color[:3]).name().upper()


def symbol(hex_color):
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor(hex_color))
    return QIcon(pixmap)


def subtypes(entry, detail, kind, op):
    if kind == "feature":
        return {op} if not detail and entry.get("feature") else set()
    shape = entry["shape"]
    if kind == "face":
        return {type_of_surface(shape.getElement(detail))} if detail.startswith("Face") else set()
    if kind == "edge":
        return {type_of_curve(shape.getElement(detail))} if detail.startswith("Edge") else set()
    if detail:
        return set()
    if kind == "curve":
        return {type_of_curve(edge) for edge in shape.Edges} if not shape.Faces else set()
    if kind == "solid":
        count = len(shape.Solids)
        if not count:
            return set()
        return {"single" if count == 1 else "multiple",
                *("contains:"+type_of_surface(f) for f in shape.Faces)}
    if kind == "sheet":
        return {type_of_surface(face) for face in shape.Faces} if not shape.Solids else set()
    if kind == "body":
        return {"solid"} if shape.Solids else {"sheet"} if shape.Faces else set()
    if kind == "component":
        return {"component"} if entry.get("path") else set()
    return {kind}


class FilterPanel(QFrame):
    """The left navigator and top controls always edit the same candidate filter."""
    def __init__(self, w, names):
        super().__init__()
        self.setObjectName("filterNavigator")
        self.setAccessibleName("Selection Filters")
        self.w, self.names = w, names
        self.setFixedWidth(272)
        self.rules = {}
        self.type_items = {}
        self.sub_items = {}
        self.feature_choices = ()
        self._cache = {}
        self._cached_revision = None
        self.colors = set()
        self.layers = set()
        self.subtype = combo([])
        self.subtype.setAccessibleName("Geometry subtype")
        self.subtype.setFixedWidth(131)
        self.subtype.hide()
        # Activated also fires for reselecting the first option in a mixed list.
        self.subtype.activated.connect(
            lambda i: self.pick_subtype() if i == 0 and self.subtype.itemText(0) == "Filtered subtypes" else None
        )
        self.subtype.currentIndexChanged.connect(self.pick_subtype)
        w.selection_bar.insertWidget(2, self.subtype)

        box = QVBoxLayout(self)
        box.setContentsMargins(5, 5, 5, 5)
        box.setSpacing(5)
        head = QHBoxLayout()
        head.addWidget(label("Selection Filters", "heading"), 1)
        close = QToolButton()
        close.setText("×")
        close.setToolTip("Return to Part Navigator")
        close.clicked.connect(lambda: w.resources.show_page("part"))
        head.addWidget(close)
        box.addLayout(head)
        self.pages = QTabWidget()
        self.pages.setStyleSheet("QTabBar::tab {padding:4px 6px; font-size:12px;}")
        box.addWidget(self.pages, 1)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(15)
        self.tree.setUniformRowHeights(True)
        self.tree.setStyleSheet("QTreeWidget::item{height:20px;padding:1px;}"
                                "QTreeWidget::item:selected {background:#cbe8f4;color:#153448;}")
        self.tree.setAccessibleName("Object types and subtypes")
        type_page = QWidget()
        layout = QVBoxLayout(type_page)
        layout.setContentsMargins(2,4,2,2)
        layout.setSpacing(3)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a type or subtype")
        self.search.setAccessibleName("Find a type or subtype")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.search_tree)
        layout.addWidget(self.search)
        layout.addWidget(self.tree)
        self.pages.addTab(type_page, "Types")
        for i in range(1, w.filter.count()):
            key = w.filter.itemData(i)
            item = self.choice(self.tree, w.filter.itemText(i))
            self.type_items[key] = item
            self.sub_items[key] = {}
            self.set_children(key, SUBTYPES.get(key, ()))
        self.tree.itemChanged.connect(self.tree_changed)
        self.layer_list = self.list_page("Layers", "Select by layer. An empty list allows all layers.")
        self.layer_list.itemChanged.connect(self.from_lists)
        self.color_list = self.list_page("Display", "Select by object color and transparency.")
        self.pages.setTabToolTip(2, "Display Attributes")
        self.opacity = combo([("", "Any transparency"), ("opaque", "Opaque"),
                              ("transparent", "Transparent")])
        self.opacity.setAccessibleName("Transparency")
        self.opacity.currentIndexChanged.connect(w.selection.changed)
        self.opacity.currentIndexChanged.connect(self.summary)
        self.pages.widget(2).layout().addWidget(self.opacity)
        self.color_list.itemChanged.connect(self.from_lists)
        scope_page = QWidget()
        scope_layout = QVBoxLayout(scope_page)
        scope_layout.addWidget(label("Limit the occurrences you can select. This does not change the Work Part."))
        self.scope = combo([(w.selection.scope.itemData(i), w.selection.scope.itemText(i))
                            for i in range(w.selection.scope.count())])
        self.scope.setAccessibleName("Selection scope in navigator")
        decorate_filters(self.scope,w.tabs.dark,scope=True)
        self.scope.currentIndexChanged.connect(w.selection.scope.setCurrentIndex)
        w.selection.scope.currentIndexChanged.connect(self.scope.setCurrentIndex)
        scope_layout.addWidget(self.scope)
        scope_layout.addWidget(label("Selection Priority"))
        priority = w.selection.priority
        self.priority = combo([(priority.itemData(i), priority.itemText(i)) for i in range(priority.count())])
        decorate_filters(self.priority,w.tabs.dark)
        self.priority.currentIndexChanged.connect(priority.setCurrentIndex)
        priority.currentIndexChanged.connect(self.priority.setCurrentIndex)
        scope_layout.addWidget(self.priority)
        scope_layout.addStretch(1)
        self.pages.addTab(scope_page, "Scope")
        self.note = label("", "small")
        box.addWidget(self.note)
        reset = QPushButton("Reset Filters")
        reset.clicked.connect(w.selection.reset_filters)
        box.addWidget(reset)
        self.setProperty("selectionArtwork","panel")
        self.refresh_artwork(w.tabs.dark)
        self.from_bar()

    def refresh_artwork(self,dark):
        with QSignalBlocker(self.tree):
            for kind,item in self.type_items.items():
                item.setIcon(0,filter_icon(kind,dark))
                for key,child in self.sub_items[kind].items():
                    child.setIcon(0,filter_icon(kind,dark,subtype=key))

    @staticmethod
    def choice(parent, name):
        item = QTreeWidgetItem(parent, [name])
        item.setCheckState(0, Qt.Unchecked)
        item.setToolTip(0, name)
        return item

    def set_children(self, kind, choices):
        parent = self.type_items[kind]
        parent.takeChildren()
        self.sub_items[kind] = {key: self.choice(parent, name) for key, name in choices}
        for key,item in self.sub_items[kind].items():
            item.setIcon(0,filter_icon(kind,self.w.tabs.dark,subtype=key))

    def list_page(self, name, text):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(3, 6, 3, 2)
        box.addWidget(label(text))
        box.addWidget(QLabel("Filter selections"))
        results = QListWidget()
        results.setAccessibleName(name + " selections")
        box.addWidget(results)
        self.pages.addTab(page, name)
        return results

    def op_for(self, entry):
        path = entry.get("path","")
        model = self.w.doc.model
        uid = entry.get("feature","")
        if path in model.owners:
            from ui.viewport.section_display import displayed_record
            record = displayed_record(model,path,uid)
            if record.get("op"):
                return record["op"]
        return self.w.records.get(uid, {}).get("op", "imported")

    def refresh(self):
        # Rebuild the menus on a committed model change, never during hover.
        entries = self.w.scene_ids.values()
        ops = {self.op_for(row) for row in entries if row.get("feature")}
        choices = tuple(sorted(((op, self.names.get(op, op)) for op in ops), key=lambda pair: pair[1]))
        if self.feature_choices != choices:
            self.feature_choices = choices
            with QSignalBlocker(self.tree):
                self.set_children("feature", choices)
            self.reflect()
        all_layers = {value for row in entries for value in row.get("layers", (1,))}
        all_colors = {swatch(row.get("filter_color", row["color"])) for row in entries if "color" in row}
        layers = self.w.doc.model.display.get("layers", {})
        with QSignalBlocker(self.layer_list), QSignalBlocker(self.color_list):
            self.layer_list.clear()
            self.color_list.clear()
            for layer in sorted(all_layers | self.layers):
                title = str(layer) + ("   " + layers[str(layer)] if str(layer) in layers else "")
                item = QListWidgetItem(title, self.layer_list)
                item.setData(Qt.UserRole, layer)
                item.setCheckState(Qt.Checked if layer in self.layers else Qt.Unchecked)
            for color in sorted(all_colors | self.colors):
                item = QListWidgetItem(symbol(color), color, self.color_list)
                item.setData(Qt.UserRole, color)
                item.setCheckState(Qt.Checked if color in self.colors else Qt.Unchecked)

    def reset(self):
        self.search.clear()
        self.rules.clear()
        self.layers.clear()
        self.colors.clear()
        self.opacity.setCurrentIndex(0)
        self.reflect()
        self.refresh()

    def snapshot(self):
        return {kind: set(types) for kind, types in self.rules.items()}

    def restore(self, rules):
        if rules is not None and self.rules != rules:
            self.rules = {kind: set(types) for kind, types in rules.items()}
            self.reflect()

    def from_lists(self):
        def selected(box):
            return {box.item(i).data(Qt.UserRole) for i in range(box.count())
                    if box.item(i).checkState() == Qt.Checked}
        self.layers = selected(self.layer_list)
        self.colors = selected(self.color_list)
        self.summary()
        self.w.selection.changed()

    def options(self, kind):
        return self.feature_choices if kind == "feature" else SUBTYPES.get(kind, ())

    def pick_subtype(self, *args):
        key = self.w.filter.currentData()
        if key not in self.type_items:
            return
        selected = self.subtype.currentData()
        self.rules = {key: {selected} if selected else set()}
        self.reflect()
        self.search_tree(self.search.text())

    def from_bar(self):
        kind = self.w.filter.currentData()
        if kind != "mixed":
            self.rules = {} if kind == "all" else {kind: set()}
            self.reflect()
            self.search_tree(self.search.text())

    def search_tree(self, text):
        query = text.strip().casefold()
        for key,parent in self.type_items.items():
            top_match = query in parent.text(0).casefold()
            any_match = False
            for child in self.sub_items[key].values():
                match = top_match or query in child.text(0).casefold()
                child.setHidden(not match)
                any_match |= match
            parent.setHidden(not (top_match or any_match))
            parent.setExpanded(bool(query and any_match or self.rules.get(key)))

    def tree_changed(self, item, column):
        parent = item.parent()
        for kind, top in self.type_items.items():
            if top is item:
                if top.checkState(0)==Qt.Checked:
                    self.rules[kind] = set()
                else:
                    self.rules.pop(kind, None)
                break
            if top is parent:
                active = {k for k, child in self.sub_items[kind].items() if child.checkState(0)==Qt.Checked}
                if not active:
                    self.rules.pop(kind, None)
                else:
                    self.rules[kind] = active if len(active) < len(self.sub_items[kind]) else set()
                break
        self.reflect()

    def summary(self):
        count = len(self.rules)
        filters = [str(count) + (" type" if count==1 else " types") if count else "All types"]
        if self.layers:
            filters.append(str(len(self.layers))+" layers")
        if self.colors:
            filters.append(str(len(self.colors))+" colors")
        if self.opacity.currentData():
            filters.append(self.opacity.currentText())
        self.note.setText("  ·  ".join(filters))

    def reflect(self):
        w = self.w
        key = "all" if not self.rules else next(iter(self.rules)) if len(self.rules)==1 else "mixed"
        with QSignalBlocker(self.tree), QSignalBlocker(w.filter), QSignalBlocker(self.subtype):
            for kind, item in self.type_items.items():
                values = self.rules.get(kind)
                state = Qt.Unchecked if values is None else Qt.PartiallyChecked if values else Qt.Checked
                item.setCheckState(0,state)
                if values:
                    item.setExpanded(True)
                for sub, child in self.sub_items[kind].items():
                    on = values is not None and (not values or sub in values)
                    child.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
            if key=="mixed" and w.filter.findData("mixed")<0:
                w.filter.addItem("Multiple Types", "mixed")
            w.filter.setCurrentIndex(w.filter.findData(key))
            if key!="mixed" and w.filter.findData("mixed")>=0:
                w.filter.removeItem(w.filter.findData("mixed"))
            self.subtype.clear()
            choices = self.options(key)
            values = self.rules.get(key, set())
            self.subtype.addItem("All subtypes","")
            for id_, name in choices:
                self.subtype.addItem(name,id_)
            if len(values)==1 and self.subtype.findData(next(iter(values)))>=0:
                self.subtype.setCurrentIndex(self.subtype.findData(next(iter(values))))
            elif values:
                self.subtype.setItemText(0,"Filtered subtypes")
            decorate_filters(w.filter,w.tabs.dark)
            decorate_filters(self.subtype,w.tabs.dark,subtype_of=key)
            self.subtype.setVisible(bool(choices))
        self.summary()
        w.view.pick_filter = key
        w.view.mixed_types = tuple(self.rules) if key=="mixed" else ()
        w.selection.fit()
        w.selection.changed()

    def allows(self, uid):
        w = self.w
        key, _, sub = uid.partition(":")
        row = w.scene_ids.get(key)
        if self.layers or self.colors or self.opacity.currentData():
            if row is None:
                return False
            if self.layers and not self.layers.intersection(row.get("layers", (1,))):
                return False
            if self.colors and swatch(row.get("filter_color", row["color"])) not in self.colors:
                return False
            if self.opacity.currentData() and (row.get("opacity",1.0) < 1) != (self.opacity.currentData()=="transparent"):
                return False
        if not self.rules:
            return True
        if row is None:
            if uid in w.doc.model.annotations:
                return "annotation" in self.rules
            if uid in w.occ_items:
                return "component" in self.rules
            from core.features import reference_type
            kind = reference_type(w.view.nodes, uid)
            return kind in self.rules or kind == "axis" and "direction" in self.rules
        revision = w.view.scene.revision
        if revision != self._cached_revision:
            self._cache.clear()
            self._cached_revision = revision
        for kind, values in self.rules.items():
            if kind in ("csys","plane","axis","direction","annotation"):
                continue
            if kind == "point":
                if not sub and not row["shape"].Edges and not row["shape"].Faces:
                    return True
                continue
            try:
                cache_key = (key, sub, kind)
                if kind == "solid" and not any(x.startswith("contains:") for x in values):
                    if sub:
                        continue
                    cache_key = (key,"","solids")
                    if cache_key not in self._cache:
                        count = len(row["shape"].Solids)
                        self._cache[cache_key] = {"single" if count==1 else "multiple"} if count else set()
                if cache_key not in self._cache:
                    self._cache[cache_key] = subtypes(row, sub, kind,
                                                     self.op_for(row) if kind=="feature" else "")
                found = self._cache[cache_key]
            except (IndexError, AttributeError, RuntimeError, ValueError):
                continue
            if found and (not values or found.intersection(values)):
                return True
        return False


class Resources(QFrame):
    """A compact resource bar. Filters overlay the navigator, never the model."""
    def __init__(self, w, nav, panel):
        super().__init__()
        self.w, self.panel, self.nav = w, panel, nav
        self.pinned = True
        self.setObjectName("resourceBar")
        self.setAccessibleName("Resource Bar")
        self.setStyleSheet("""
            #resourceBar {border:0; border-right:1px solid #b5c6cf; background:#e8edef;}
            #resourceBar QToolButton {padding:2px; border-radius:0; border-left:3px solid transparent;}
            #resourceBar QToolButton:checked {background:#ffffff; border-left:3px solid #0087a1;}
            #resourceBar QToolButton:hover {background:#d3e9f4;}
        """)
        self.buttons = {}
        from ui.shell.navigator_options import NavigatorStack
        self.stack = NavigatorStack(w)
        self.stack.add_page(nav)
        self.stack.add_page(w.assembly_page)
        self.stack.add_page(panel)
        from ui.shell.constraint_navigator import ConstraintNavigator
        self.constraints = ConstraintNavigator(w)
        self.stack.add_page(self.constraints)
        from ui.shell.resource_pages import Help,History,Visibility
        self.history = History(w)
        self.guide = Help(w)
        self.visibility = Visibility(w)
        self.stack.add_page(self.history)
        self.stack.add_page(self.guide)
        self.stack.add_page(self.visibility)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,1,1,4)
        layout.setSpacing(2)
        for key, title, glyph in (
            ("assembly","Assembly Navigator","navigator_assembly"), ("constraints","Constraint Navigator","navigator_constraints"),
            ("part","Part Navigator","navigator_part"),
            ("selection","Selection Filters","select_filters"), ("history","History","recent_history"),
            ("roles","Roles","customize"),("guide","Command Help (F1)","command_help"),
            ("visibility","Show and Hide","show_hide"),
        ):
            b = QToolButton()
            b.setFixedSize(32,34)
            b.setAccessibleName(title)
            b.setToolTip(title)
            decorate_button(b,glyph,w.tabs.dark)
            b.setIconSize(QSize(21,21))
            self.buttons[key] = b
            layout.addWidget(b)
            if key == "roles":
                menu = QMenu(b)
                menu.aboutToShow.connect(lambda: w.ribbon_options.role_choices(menu))
                b.setMenu(menu)
                b.setPopupMode(QToolButton.InstantPopup)
            else:
                b.setCheckable(True)
                b.clicked.connect(lambda checked, k=key: self.help_for() if k=="guide" else self.show_page(k))
        layout.addStretch(1)
        self.options = QToolButton()
        self.options.setAccessibleName("Resource Bar Options")
        self.options.setToolTip("Resource Bar Options")
        self.options.setPopupMode(QToolButton.InstantPopup)
        self.options.setText("⋯")
        self.options.setFixedSize(32,24)
        choices = QMenu(self.options)
        self.pin = choices.addAction(icon("navigator_pin",w.tabs.dark),"Pin Resource Bar")
        self.pin.setProperty("artKey","navigator_pin")
        self.pin.setCheckable(True)
        self.pin.setChecked(True)
        self.pin.toggled.connect(self.pin_bar)
        reset = choices.addAction(icon("navigator_width",w.tabs.dark),"Reset Navigator Width",self.stack.reset)
        reset.setProperty("artKey","navigator_width")
        for key,b in self.buttons.items():
            if key!="roles":
                choices.addAction(b.icon(),b.accessibleName(),b.click).setProperty("artKey",b.property("artKey"))
        self.options.setMenu(choices)
        layout.addWidget(self.options)
        self.collapse = QToolButton()
        self.collapse.setAccessibleName("Collapse or expand navigator")
        self.collapse.setToolTip("Collapse or expand navigator")
        self.collapse.setText("‹")
        self.collapse.clicked.connect(self.toggle)
        layout.addWidget(self.collapse)
        self.setFixedWidth(33)
        self.show_page("part")
        w.view.installEventFilter(self)

    def pin_bar(self,pinned):
        if pinned==self.pinned:
            return
        self.pinned = pinned
        with QSignalBlocker(self.pin):
            self.pin.setChecked(pinned)
        if pinned:
            self.w.body.insertWidget(self.w.body.indexOf(self)+1,self.stack)
            self.stack.show()
        else:
            self.w.body.removeWidget(self.stack)
            self.stack.hide()
        self.collapse.setText("‹" if pinned else "›")

    def flyout(self):
        if not self.pinned:
            self.stack.setGeometry(self.x()+self.width(),self.y(),self.stack.width(),self.height())
            self.stack.raise_()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"stack"):
            self.flyout()

    def eventFilter(self,obj,event):
        if not self.pinned and obj is self.w.view and not self.stack.isHidden():
            if event.type()==QEvent.MouseButtonPress:
                self.stack.hide()
                self.collapse.setText("›")
            elif event.type() in (QEvent.Move,QEvent.Resize):
                self.flyout()
        return False

    def help_for(self,key=None):
        w = self.w
        if key is None:
            key = getattr(w.editor,"kind","")
            if w.finder.hasFocus():
                index = w.finder.completer().popup().currentIndex()
                term = index.data() if index.isValid() else w.finder.text()
                key = w.lookup.get((term or "").lower(),key).partition("/")[0]
        self.guide.describe(key)
        if getattr(w,"full_screen",False):
            w.full_view.reveal(True)
        self.show_page("guide")

    def toggle(self):
        state = self.stack.isHidden()
        self.stack.setVisible(state)
        self.flyout()
        self.collapse.setText("‹" if state else "›")

    def show_page(self, key):
        for name, b in self.buttons.items():
            b.setChecked(name == key)
        self.stack.show()
        self.collapse.setText("‹")
        if key == "constraints":
            self.constraints.reload()
            self.stack.setCurrentWidget(self.constraints)
            self.constraints.tree.setFocus()
        elif key in ("guide","history","visibility"):
            widget = getattr(self,key)
            self.stack.setCurrentWidget(widget)
            if key!="guide":
                widget.refresh()
        elif key == "selection":
            self.panel.refresh()
            self.panel.search_tree(self.panel.search.text())
            self.stack.setCurrentWidget(self.panel)
            if self.panel.rules:
                self.panel.tree.scrollToItem(self.panel.type_items[next(iter(self.panel.rules))])
        else:
            self.stack.setCurrentWidget(self.w.assembly_page if key=="assembly" else self.nav)
            (self.w.assembly if key=="assembly" else self.w.tree).setFocus()
        self.flyout()
