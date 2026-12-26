"""Top Border controls and a disambiguation list for the current viewport."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QToolButton, QWidgetAction,
)
from ui.editor import combo
from ui.style import icon


class SelectionControls:
    def __init__(self, w):
        self.window = w
        self.scope = combo([
            ("all", "Entire Assembly"),
            ("work", "Within Work Part Only"),
            ("children", "Work Part and Components"),
        ])
        self.scope.setAccessibleName("Selection Scope")
        self.scope.setToolTip("Selection Scope · Limit the candidates in the graphics window")
        self.scope.setFixedWidth(188)
        self.priority = combo([
            ("auto", "Selection Priority"),
            ("feature", "Feature Priority"),
            ("face", "Face Priority"),
            ("body", "Body Priority"),
            ("edge", "Edge Priority"),
            ("component", "Component Priority"),
        ])
        self.priority.setFixedWidth(149)
        self.priority.setAccessibleName("Selection Priority")
        self.priority.setToolTip("Prefer a kind of object in preselection and QuickPick")
        self.clear = QToolButton()
        self.clear.setText("×")
        self.clear.setAccessibleName("Deselect All")
        self.clear.setToolTip("Deselect All · Clear the active selection")
        self.clear.clicked.connect(self.deselect)
        self.reset = QToolButton()
        self.reset.setText("↺")
        self.reset.setAccessibleName("Reset Filters")
        self.reset.setToolTip("Reset type, scope and selection priority")
        self.reset.clicked.connect(self.reset_filters)
        for i, button in enumerate((self.scope, self.priority, self.reset, self.clear)):
            w.selection_bar.insertWidget(2+i, button)
        self.scope.currentIndexChanged.connect(self.changed)
        self.priority.currentIndexChanged.connect(self.changed)
        w.view.candidate_order = self.order

    def fit(self):
        w = self.window
        if not hasattr(w, "filter_toggle"):
            return
        space = w.width() - (135 if not w.filters.subtype.isHidden() else 0)
        self.priority.setVisible(space >= 1020)
        self.scope.setVisible(space >= 851)
        w.finder.setFixedWidth(239 if w.width() >= 1160 else 176)
        w.work.setToolTip(w.work.text())

    def changed(self):
        self.window.view.set_hover("")
        self.window.view.update()
        gestures = getattr(self.window,"gestures",None)
        if gestures and gestures.box:
            gestures.box.refresh()

    def reset_filters(self):
        self.window.filters.reset()
        self.window.set_filter("all")
        self.scope.setCurrentIndex(0)
        self.priority.setCurrentIndex(0)

    def deselect(self):
        w = self.window
        if w.editor and getattr(w.editor, "collector", None):
            w.editor.collector.clear()
        else:
            w.select("")

    def accepts(self, uid):
        w = self.window
        eligible = getattr(w.editor, "accepts_pick", None)
        if eligible is not None and not eligible(uid):
            return False
        if not w.filters.allows(uid):
            return False
        scope = self.scope.currentData()
        if scope == "all":
            return True
        key = uid.partition(":")[0]
        entry = w.scene_ids.get(key)
        path = entry["path"] if entry is not None else key if key in w.occ_items else w.doc.work
        if path == w.doc.work:
            return True
        return scope == "children" and (not w.doc.work or path.startswith(w.doc.work + "/"))

    def category(self, uid):
        w = self.window
        key, _, sub = uid.partition(":")
        if uid in w.doc.model.annotations:
            return "annotation"
        if sub.startswith("Face"):
            return "face"
        if sub.startswith("Edge"):
            return "edge"
        if "@" in key or key in w.occ_items:
            return "component"
        entry = w.scene_ids.get(key)
        if entry is not None:
            if w.records.get(key, {}).get("op") == "sketch" or not entry["shape"].Faces:
                return "construction"
            return "body"
        return "construction" if key not in w.records else "feature"

    def order(self, candidates, pos):
        w = self.window
        preferred = self.priority.currentData()
        if preferred in ("edge", "face") and w.view.pick_filter == "all":
            details = w.view.scene.hits(w.view, pos, preferred)
            candidates = list(dict.fromkeys(details + candidates))
        if (getattr(w.editor, "accepts_pick", None) is not None
                or self.scope.currentData() != "all" or w.filters.rules or w.filters.layers
                or w.filters.colors or w.filters.opacity.currentData()):
            candidates = [uid for uid in candidates if self.accepts(uid)]
        if preferred != "auto":
            def rank(uid):
                if preferred == "feature":
                    return uid.partition(":")[0] not in w.records
                return self.category(uid) != preferred
            candidates.sort(key=rank)
        return candidates

    def choose(self, uid, remove=False):
        w = self.window
        point = getattr(self,"cursor_point",None)
        self.cursor_point = None
        if not w.editor and uid:
            append = w.gestures.picks.additive or bool(w.view.pick_modifiers & Qt.ControlModifier)
            return w.gestures.picks.apply((uid,), append=append, remove=remove)
        if remove and uid:
            regions = getattr(w.editor,"region_list",None)
            if regions is not None and regions.toggle(uid.partition(":")[0],True):
                return
            collector = getattr(w.editor, "collector", None)
            if collector:
                collector.remove(uid)
            elif w.view.selected == uid:
                w.select("")
            return
        w.select(uid)
        if uid and not remove and point is not None:
            w.active_selection.offer(uid,point)

    def at_cursor(self,menu,point):
        """Offer the precise hits under a right-click, including subobjects in All."""
        w = self.window
        view = w.view
        hits = view.candidates(point)
        if view.pick_filter=="all":
            hits += view.scene.hits(view,point,"face")+view.scene.hits(view,point,"edge")
        choices = tuple(uid for uid in dict.fromkeys(hits) if self.accepts(uid))
        if not choices:
            return
        epoch = w.doc.owner,w.doc.work,w.doc.revision,w.editor
        def choose():
            if epoch!=(w.doc.owner,w.doc.work,w.doc.revision,w.editor):
                w.prompt.setText("The selection has changed. Pick again.")
                return
            self.cursor_point = point
            self.quick_pick(choices)
        menu.addAction(icon("selection_sets"),"Select from List",choose)

    def quick_pick(self, hits, remove=False, *, consume=None):
        w = self.window
        old = getattr(w, "popup", None)
        if isinstance(old, QuickPick):
            old.close()
            old.deleteLater()
        popup = w.popup = QuickPick(self, hits, remove, consume=consume)
        # The default location is stable even if the geometry is crowded.
        view = w.view
        at = view.mapToGlobal(QPoint(max(0, view.width()-popup.sizeHint().width()-8), 8))
        popup.popup(at)


class QuickPick(QMenu):
    """A temporary candidate list. Keyboard navigation and hover do not select."""
    def __init__(self, controls, hits, remove=False, *, consume=None):
        w = controls.window
        super().__init__(w)
        self.setObjectName("quickPick")
        self.setAccessibleName("QuickPick")
        self.setMinimumWidth(274)
        self.setStyleSheet("QMenu::item {padding:5px 18px 5px 28px;} QMenu::item:selected {background:#cdeaf6;}")
        self.addSection("QuickPick  ·  " + str(len(hits)))
        self.candidates = []
        self.context = (w.doc.owner, w.doc.revision, w.doc.work)
        panel = w.editor
        regions = getattr(panel,"region_list",None)
        partition = regions.cells if regions else None
        def accept(uid):
            if regions and (partition is not regions.cells or
                    (uid.partition(":")[0] in regions.ids and uid.partition(":")[0] not in w.scene_ids)):
                w.prompt.setText("Body regions have changed. Pick again.")
                return
            if (w.doc.owner, w.doc.revision, w.doc.work) != self.context or panel is not w.editor:
                w.prompt.setText("Selection has changed. Pick again.")
                return
            if controls.accepts(uid):
                if consume is not None:
                    consume(uid)
                else:
                    controls.choose(uid, remove)
        for uid in hits:
            category = controls.category(uid)
            key = uid.partition(":")[0].partition(".")[0]
            op = w.records.get(key, {}).get("op")
            symbol = {
                "component": "add_component", "face": "sheet_faces", "edge": "extract_edge",
                "annotation": "annotation_dimension", "body": "block",
            }.get(category, op or "csys")
            action = self.addAction(icon(symbol), w.title_for(uid).replace("&", "&&"))
            action.setData(uid)
            action.setToolTip(uid)
            action.triggered.connect(lambda checked=False, k=uid: accept(k))
            self.candidates.append((action, category))
        self.hovered.connect(lambda a: w.view.set_hover(a.data() or ""))
        self.aboutToHide.connect(lambda: w.view.set_hover(""))
        self.addSeparator()
        box = QFrame()
        row = QHBoxLayout(box)
        row.setContentsMargins(4, 3, 4, 3)
        self.filter = QComboBox()
        self.filter.setAccessibleName("QuickPick category")
        self.filter.addItem("All Objects", "")
        for key, name in (("construction","Construction"), ("feature","Features"), ("body","Bodies"),
                          ("face","Faces"), ("edge","Edges"), ("component","Components"),
                          ("annotation","Annotations")):
            if any(kind==key for _,kind in self.candidates):
                self.filter.addItem(name, key)
        row.addWidget(self.filter)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search")
        self.search.setAccessibleName("Search QuickPick")
        self.search.setClearButtonEnabled(True)
        row.addWidget(self.search, 1)
        footer = QWidgetAction(self)
        footer.setDefaultWidget(box)
        self.addAction(footer)
        self.search.textChanged.connect(self.narrow)
        self.filter.currentIndexChanged.connect(self.narrow)
        self.search.returnPressed.connect(self.choose_unique)
        self.view = w.view

    def narrow(self):
        needle = self.search.text().strip().casefold()
        which = self.filter.currentData()
        self.view.set_hover("")
        for action, kind in self.candidates:
            match = needle in (action.text() + " " + action.data()).casefold()
            action.setVisible(match and (not which or kind == which))
        self.adjustSize()

    def choose_unique(self):
        visible = [a for a, _ in self.candidates if a.isVisible()]
        if len(visible)==1:
            self.close()
            visible[0].trigger()
