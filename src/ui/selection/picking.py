"""Top Border controls and a disambiguation list for the current viewport."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox, QCompleter, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QToolButton,
)
from ui.editor import combo
from ui.style import icon
from .selection_art import decorate_filters
from .quick_candidates import Detail, describe, populate_filters, relative_age
from .quick_gestures import DelayedPick, pick_context, title_bar
from .quick_preferences import DELAYS, QuickPickPreferences


class SelectionControls:
    def __init__(self, w):
        self.window = w
        self.preferences = QuickPickPreferences()
        self.list_position = self.preferences.position
        self.list_settings = self.preferences.flags
        self.list_searches=[]
        self.delay=w.view.quick_delay=DelayedPick(self)
        self.delay.enabled = self.list_settings["delay"]
        self.delay.delay = self.preferences.delay_ms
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
        decorate_filters(self.scope,w.tabs.dark,scope=True)
        decorate_filters(self.priority,w.tabs.dark)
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
        fields = getattr(w.editor, "input_rows", None)
        if fields and not fields.allows(uid):
            return False
        eligible = getattr(w.editor, "accepts_pick", None)
        if eligible is not None and not eligible(uid):
            return False
        from .curve_filters import curve_seed
        specific = curve_seed(w, uid)
        if not (w.filters.allows(uid) if specific is None else specific):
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
        ranked = getattr(w.editor,"graphics_candidates",None)
        if ranked is not None:
            candidates = ranked(candidates,pos)
        elif w.editor is not None:
            from .curve_filters import active_rule, candidates as curve_candidates
            rule = active_rule(w)
            if rule:
                candidates = curve_candidates(w, candidates, pos, w.view.pick_filter, rule)
        preferred = self.priority.currentData()
        if preferred in ("edge", "face") and w.view.pick_filter == "all" and ranked is None:
            details = w.view.scene.hits(w.view, pos, preferred)
            candidates = list(dict.fromkeys(details + candidates))
        if (getattr(w.editor, "accepts_pick", None) is not None
                or getattr(getattr(w.editor, "input_rows", None), "armed", "")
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
        # A trimming rule may need the position on an exact edge, even when
        # QuickPick resolved an overlap. Never reuse it for a navigator pick.
        self.active_point = point
        try:
            w.select(uid)
        finally:
            self.active_point = None
        if uid and not remove and point is not None:
            w.active_selection.offer(uid,point)

    def list_at(self,point):
        """Offer the precise hits under a right-click, including subobjects in All."""
        w = self.window
        view = w.view
        hits = view.candidates(point)
        if view.pick_filter in ("all","face"):
            hits += view.scene.hits(view,point,"face")
        if view.pick_filter in ("all","edge"):
            hits += view.scene.hits(view,point,"edge")
        return tuple(uid for uid in dict.fromkeys(hits) if self.accepts(uid))

    def at_cursor(self,menu,point):
        w=self.window
        choices=self.list_at(point)
        if not choices:
            return
        epoch = pick_context(w)
        def choose():
            if epoch != pick_context(w):
                w.prompt.setText("The selection has changed. Pick again.")
                return
            self.cursor_point = point
            self.quick_pick(choices)
        menu.addAction(icon("selection_sets",w.tabs.dark),"Select from List",choose)

    def constrain_position(self, point, size):
        """Keep pinned and dragged positions inside the visible part of the view."""
        view = self.window.view
        screen = QGuiApplication.screenAt(view.mapToGlobal(point)) or view.screen()
        work = screen.availableGeometry().adjusted(2, 2, -2, -2)
        work.moveTopLeft(view.mapFromGlobal(work.topLeft()))
        area = view.rect().intersected(work)
        if area.isEmpty():
            area = view.rect()
        return QPoint(max(area.x(), min(point.x(), area.right()+1-size.width())),
                      max(area.y(), min(point.y(), area.bottom()+1-size.height())))

    def quick_pick(self, hits, remove=False, *, consume=None, collections=()):
        w = self.window
        self.delay.stop()
        old = getattr(w, "popup", None)
        if isinstance(old, QuickPick):
            old.close()
            old.deleteLater()
        popup = w.popup = QuickPick(self, hits, remove, consume=consume, collections=collections)
        # The default location is stable even if the geometry is crowded.
        view = w.view
        local=self.list_position
        if local is None:
            local=QPoint(max(0, view.width()-popup.sizeHint().width()-8), 8)
        at=view.mapToGlobal(self.constrain_position(local,popup.sizeHint()))
        popup.popup(at)


class QuickPick(QMenu):
    """A temporary candidate list. Keyboard navigation and hover do not select."""
    def __init__(self, controls, hits, remove=False, *, consume=None, collections=()):
        w = controls.window
        super().__init__(w)
        self.setObjectName("quickPick")
        self.setAccessibleName("QuickPick")
        self.setMinimumWidth(274)
        self.setStyleSheet("QMenu::item {padding:5px 18px 5px 28px;} QMenu::item:selected {background:#cdeaf6;}")
        self.controls=controls
        self.view = w.view
        self.hover_uid = ""
        title_bar(self,controls,len(hits)+len(collections))
        self.addSection("Candidates")
        self.no_matches = QLabel("No matching objects", self)
        self.no_matches.setAlignment(Qt.AlignCenter)
        self.no_matches.hide()
        self.candidates = []
        self.details = {}
        self.collection_highlights = {}
        self.context = pick_context(w)
        self.used = False
        point = getattr(controls, "cursor_point", None)
        controls.cursor_point = None
        panel = self.panel = w.editor
        regions = getattr(panel,"region_list",None)
        partition = regions.cells if regions else None
        def accept(uid, action=None):
            self.hover_candidate()
            if regions and (partition is not regions.cells or
                    (uid.partition(":")[0] in regions.ids and uid.partition(":")[0] not in w.scene_ids)):
                w.prompt.setText("Body regions have changed. Pick again.")
                return
            if not self.current():
                w.prompt.setText("Selection has changed. Pick again.")
                return
            if controls.accepts(uid):
                self.used = True
                if action is not None:
                    action()
                elif consume is not None:
                    consume(uid)
                else:
                    controls.cursor_point = point
                    controls.choose(uid, remove)
        from ui.shell.language import japanese
        labels = japanese if w.appearance.language == "ja" else str
        rows = {uid: describe(w, uid, controls.category(uid)) for uid in hits}
        age = relative_age(w, rows) if not collections else {}
        for uid, detail in rows.items():
            name = w.title_for(uid)
            if uid in age:
                name += "  ·  " + labels(age[uid])
            if detail.family in ("face", "edge") and detail.title:
                name += "  ·  " + detail.title
            action = self.addAction(detail.icon(w.tabs.dark), name.replace("&", "&&"))
            action.setProperty("userLabel",True)
            action.setData(uid)
            action.setToolTip(name)
            action.triggered.connect(lambda checked=False, k=uid, a=action: a.isVisible() and accept(k))
            self.candidates.append((action, detail.family))
            self.details[action] = detail
        for uid, caption, picture, select, highlight in collections:
            action = self.addAction(picture, caption)
            action.setData(uid)
            action.triggered.connect(lambda checked=False, k=uid, a=action, callback=select:
                                     a.isVisible() and accept(k, callback))
            category = controls.category(uid)
            self.candidates.append((action, category))
            self.details[action] = Detail(category)
            self.collection_highlights[action] = highlight
        self.hovered.connect(self.hover_candidate)
        self.aboutToHide.connect(self.hover_candidate)
        box = QFrame()
        row = QHBoxLayout(box)
        row.setContentsMargins(4, 3, 4, 3)
        self.filter = QComboBox()
        self.filter.setAccessibleName(labels("QuickPick category"))
        populate_filters(self.filter, self.details.values(), w.tabs.dark)
        self.setMinimumWidth(max(self.minimumWidth(), self.filter.sizeHint().width()+104))
        row.addWidget(self.filter)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search")
        self.search.setAccessibleName(labels("Search QuickPick"))
        self.search.setClearButtonEnabled(True)
        self.search.setCompleter(QCompleter(controls.list_searches,self.search))
        self.search.completer().setCaseSensitivity(Qt.CaseInsensitive)
        self.aboutToHide.connect(self.remember)
        row.addWidget(self.search, 1)
        self.footer = box
        box.setParent(self)
        self.search.setVisible(controls.list_settings["search"])
        self.filter.setVisible(controls.list_settings["filter"])
        self.footer.setVisible(controls.list_settings["search"] or controls.list_settings["filter"])
        self.place_controls()
        self.search.textChanged.connect(self.narrow)
        self.filter.currentIndexChanged.connect(self.narrow)
        self.search.returnPressed.connect(self.choose_unique)
        if not controls.list_settings["highlight"]:
            self.view.set_hover("")

    def place_controls(self):
        # Keep the draggable title and filters out of the candidate menu's
        # action order, including when every candidate is filtered away.
        title = self.title_frame.sizeHint().height()
        filters = 0 if self.footer.isHidden() else self.footer.sizeHint().height()
        note = 0 if self.no_matches.isHidden() else self.no_matches.sizeHint().height()+8
        self.setContentsMargins(0, title + filters + note, 0, 0)
        self.setMinimumHeight(title + filters + note + 3)
        self.title_frame.setGeometry(1, 1, self.width()-2, title)
        self.footer.setGeometry(1, 1+title, self.width()-2, filters)
        self.no_matches.setGeometry(1, 1+title+filters, self.width()-2, note)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "footer"):
            self.place_controls()

    def current(self):
        w = self.controls.window
        return not self.used and w.popup is self and self.context == pick_context(w)

    def hover_candidate(self, action=None):
        self.hover_uid = action.data() if action and self.current() and action.data() else ""
        self.update_preview()
        if self.hover_uid and self.collection_highlights and self.controls.list_settings["highlight"]:
            highlight = self.collection_highlights.get(action)
            if highlight:
                highlight()

    def update_preview(self):
        flags = self.controls.list_settings
        self.view.set_hover(self.hover_uid if flags["highlight"] else "")
        target = self.hover_uid.partition(":")[0] if flags["see_thru"] else ""
        if target or hasattr(self.view, "see_thru"):
            from ui.viewport.see_thru import settings
            state = settings(self.view)
            if state.quick_pick_uid != target:
                state.quick_pick_uid = target
                self.view.update()

    def remember(self):
        term=self.search.text().strip()
        if term:
            self.controls.list_searches=[term]+[t for t in self.controls.list_searches if t!=term][:19]

    def save_preferences(self):
        try:
            self.controls.preferences.save(self.controls.list_position)
        except OSError as exc:
            self.controls.window.prompt.setText("QuickPick options apply to this session only. "+str(exc))

    def set_delay(self, ms):
        if ms not in DELAYS:
            return
        self.controls.delay.stop()
        self.controls.delay.delay = self.controls.preferences.delay_ms = ms
        self.save_preferences()

    def setting(self,key,enabled):
        self.controls.list_settings[key]=enabled
        if key in ("highlight","see_thru"):
            self.update_preview()
        elif key=="pin":
            if enabled:
                local = self.view.mapFromGlobal(self.pos())
                self.controls.list_position = self.controls.constrain_position(local,self.size())
            self.title_drag.set_pinned(enabled)
        elif key=="delay":
            self.controls.delay.enabled=enabled
            self.controls.delay.stop()
        elif key=="search":
            self.search.setVisible(enabled)
            if not enabled:
                self.search.clear()
        elif key=="filter":
            self.filter.setVisible(enabled)
            if not enabled:
                self.filter.setCurrentIndex(0)
        flags = self.controls.list_settings
        self.footer.setVisible(flags["search"] or flags["filter"])
        self.place_controls()
        self.adjustSize()
        self.save_preferences()

    def narrow(self):
        needle = self.search.text().strip().casefold()
        which = self.filter.currentData()
        self.hover_candidate()
        for action, kind in self.candidates:
            detail = self.details[action]
            # Qt doubles ampersands for menu accelerators. Search the name
            # the operator actually sees and keep exact hit ids untouched.
            name = action.text().replace("&&", "&")
            match = needle in (name + " " + action.data()).casefold()
            action.setVisible(match and (not which or which in (kind, kind+"/"+detail.key)))
        available = sum(a.isVisible() for a,_ in self.candidates)
        self.title_drag.show_count(available)
        self.no_matches.setVisible(not available)
        self.place_controls()
        self.adjustSize()

    def choose_unique(self):
        visible = [a for a, _ in self.candidates if a.isVisible()]
        if len(visible)==1:
            self.close()
            visible[0].trigger()
