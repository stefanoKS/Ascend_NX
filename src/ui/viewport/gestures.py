"""Top Border selection tools and transient gestures over the same model view."""

from PySide6.QtCore import QEvent, QPoint, QPointF, QSize, QTimer, Qt
from PySide6.QtGui import (QActionGroup, QColor, QKeySequence, QPainter, QPen,
                           QShortcut)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLineEdit, QMenu,
                               QPushButton, QToolButton, QWidget, QWidgetAction)

from ui.selection.area_pick import RULES, outline, pick_area
from ui.selection.selection_sets import PickSet
from ui.style import _render_icon

MODES = {
    "select_pointer": "Individual Selection", "select_rect": "Rectangle",
    "select_lasso": "Lasso", "select_circle": "Circle", "select_polygon": "Select by Polygon",
}
COMMANDS = {
    "Rectangle Multi-Select Gesture": "select_rect",
    "Lasso Multi-Select Gesture": "select_lasso",
    "Circle Multi-Select Gesture": "select_circle",
    "Select by Polygon": "select_polygon",
    "3D Box Selection": "select_box",
    "Select All": "select_all",
    "Deselect All": "deselect_all",
    "All But Selected": "select_invert",
    "Name Selection": "select_name",
    "Selection Filters": "select_filters",
    "Reset Filters": "reset_filters",
}


def art(key):
    return _render_icon(key, False)


class SelectionMenuButton(QToolButton):
    def paintEvent(self,event):
        super().paintEvent(event)
        p = QPainter(self)
        x,y = self.width()-6,self.height()-6
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#435961"))
        p.drawPolygon([QPoint(x-3,y-1),QPoint(x+3,y-1),QPoint(x,y+2)])
        p.end()


class Boundary(QWidget):
    def __init__(self,w):
        super().__init__(w.view)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.hide()
        self.points = []
        self.cursor = None
        self.mode = "select_pointer"
        self.count = None

    def shape(self):
        return outline(self.mode,self.points + ([self.cursor] if self.cursor is not None else []))

    def paintEvent(self,_):
        paint = QPainter(self)
        try:
            paint.setRenderHint(QPainter.Antialiasing)
            shade = QColor(10,140,182,28)
            paint.setPen(QPen(QColor("#006997"),1.6,Qt.DashLine))
            paint.setBrush(shade)
            paint.drawPath(self.shape())
            if self.mode == "select_polygon":
                if len(self.points)==1 and self.cursor is not None:
                    paint.drawLine(self.points[0],self.cursor)
                paint.setBrush(QColor("white"))
                for pt in self.points:
                    paint.drawEllipse(pt,3,3)
            if self.count is not None:
                paint.setPen(QColor("#094662"))
                paint.drawText(12,self.height()-12,f"{self.count} in selection area")
        finally:
            paint.end()


class Gestures(Boundary):
    def __init__(self,w):
        super().__init__(w)
        self.w = w
        self.picks = PickSet(w)
        self.toolbar = w.selection_bar
        self.rule = "Inside/Crossing"
        self.remove = False
        self.box = None
        self.selection_bar()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.preview)
        w.view.installEventFilter(self)
        self.all_shortcut = QShortcut(QKeySequence("Ctrl+A"),w.view)
        self.all_shortcut.setContext(Qt.WidgetShortcut)
        self.all_shortcut.activated.connect(self.picks.select_all)

    def _menu(self,title):
        button = SelectionMenuButton()
        button.setObjectName("selectionTool")
        button.setAccessibleName(title)
        button.setIconSize(QSize(18,18))
        button.setPopupMode(QToolButton.InstantPopup)
        button.setToolButtonStyle(Qt.ToolButtonIconOnly)
        menu = QMenu(button)
        button.setMenu(menu)
        button.setFixedSize(33,24)
        self.toolbar.insertWidget(self.toolbar.indexOf(self.w.selection.reset),button)
        return button,menu

    def selection_bar(self):
        w = self.w
        self.mode_button,menu = self._menu("Multi-Select Gesture")
        self.modes = {}
        group = QActionGroup(menu)
        for key,title in MODES.items():
            action = menu.addAction(art(key),title)
            action.setData(key)
            action.setCheckable(True)
            action.triggered.connect(lambda checked=False,k=key: self.activate(k))
            group.addAction(action)
            self.modes[key] = action
        menu.addSeparator()
        menu.addAction(art("select_box"),"3D Box Selection…",self.start_box)
        menu.addSeparator()
        self.add = menu.addAction(art("select_add"),"Additive Selection")
        self.add.setCheckable(True)
        self.add.setChecked(True)
        self.add.toggled.connect(lambda state: setattr(self.picks,"additive",state))
        self._button_mode()
        self.rule_button,menu = self._menu("Multi-Select Rule")
        self.rules = {}
        group = QActionGroup(menu)
        for rule in RULES:
            key = "select_"+rule.split("/")[0].lower()
            action = menu.addAction(art(key),rule)
            action.setCheckable(True)
            action.triggered.connect(lambda checked=False,k=rule: self.set_rule(k))
            group.addAction(action)
            self.rules[rule] = action
        self.set_rule(self.rule)
        self.more,menu = self._menu("Selection commands")
        self.more.setIcon(art("select_all"))
        self.more.setToolTip("Select All, Invert, Name Selection and more")
        for name,slot,icon in (
            ("Select All     Ctrl+A",self.picks.select_all,"select_all"),
            ("All But Selected",self.picks.invert,"select_invert"),
            ("Deselect All",w.selection.deselect,"deselect_all"),
            ("Name Selection…",self.name_select,"select_name"),
            ("Find in Navigator",self.picks.find,"select_filters"),
            ("Restore Selection",self.picks.restore,"undo"),
        ):
            action = menu.addAction(art(icon),name)
            action.triggered.connect(lambda checked=False,fn=slot: fn())
        for button,key in ((w.filter_toggle,"select_filters"),(w.selection.clear,"deselect_all"),
                           (w.selection.reset,"reset_filters")):
            button.setIcon(art(key))
            button.setToolButtonStyle(Qt.ToolButtonIconOnly)
            button.setIconSize(QSize(18,18))
            button.setFixedSize(25,24)

    def command(self, key):
        if key in MODES:
            self.activate(key)
            return True
        if key not in COMMANDS.values():
            return False
        routes = {
            "select_box": self.start_box, "select_all":self.picks.select_all,
            "select_invert":self.picks.invert, "select_name":self.name_select,
            "select_filters":lambda: self.w.resources.show_page("selection"),
            "deselect_all":self.w.selection.deselect, "reset_filters":self.w.selection.reset_filters,
        }
        routes[key]()
        return True

    def _button_mode(self):
        self.modes[self.mode].setChecked(True)
        self.mode_button.setCheckable(True)
        self.mode_button.setChecked(self.mode!="select_pointer")
        self.mode_button.setIcon(art(self.mode))
        self.mode_button.setToolTip("Multi-Select Gesture · " + MODES[self.mode])

    def set_rule(self, rule):
        self.rule = rule
        action = self.rules[rule]
        action.setChecked(True)
        self.rule_button.setIcon(action.icon())
        self.rule_button.setToolTip("Multi-Select Rule · " + rule)

    def available(self):
        editor = self.w.editor
        if not editor:
            return True
        step = getattr(editor,"collector",None)
        return bool(step and step.field in ("edges","face","boundary_faces") and not step.show_result)

    def activate(self, key):
        self.stop()
        if key == "select_pointer":
            return
        if not self.available():
            self.w.prompt.setText("Activate an input that accepts multiple objects")
            return
        if self.w.filter.currentData()=="feature":
            self.w.prompt.setText("Select features individually or from the Part Navigator")
            return
        self.w.navigation.abort()
        self.mode = key
        self._button_mode()
        self.w.view.setFocus()
        self.w.view.set_hover("")
        self.w.view.setCursor(Qt.CrossCursor)
        self.w.prompt.setText(("Click vertices, then double-click or press Enter" if key=="select_polygon"
                               else "Drag a "+MODES[key].lower())+"   ·   Shift removes   ·   Esc ends selection")

    def start_box(self):
        self.stop()
        if not self.available():
            self.w.prompt.setText("Activate an input that accepts multiple objects")
            return
        from ui.selection.box_picker import BoxPicker
        self.w.navigation.abort()
        self.box = BoxPicker(self)
        self.box.open_box()

    def pick_box_initial(self,hits):
        box = self.box
        def assign(uid):
            if self.box is box and box.pick.isChecked():
                box.fit((uid,))
        self.w.selection.quick_pick(hits,consume=assign)

    def name_select(self):
        self.stop()
        w = self.w
        menu = w.popup = QMenu(w)
        host = QFrame()
        layout = QHBoxLayout(host)
        query = QLineEdit()
        query.setPlaceholderText("Name or wildcard, e.g. Bolt*")
        query.setAccessibleName("Name Selection")
        query.setMinimumWidth(220)
        apply = QPushButton("Select")
        apply.setEnabled(False)
        layout.addWidget(query)
        layout.addWidget(apply)
        content = QWidgetAction(menu)
        content.setDefaultWidget(host)
        menu.addAction(content)
        def update(text):
            values = self.picks.by_name(text)
            self.picks.show_candidates(values)
            apply.setText(f"Select ({len(values)})")
            apply.setEnabled(bool(values))
        def commit():
            values = self.picks.by_name(query.text())
            if values:
                menu.close()
                self.picks.apply(values)
        menu.aboutToHide.connect(lambda: self.picks.show_candidates(()))
        query.textChanged.connect(update)
        query.returnPressed.connect(commit)
        apply.clicked.connect(commit)
        menu.popup(self.more.mapToGlobal(self.more.rect().bottomLeft()))
        query.setFocus()

    def stop(self):
        active = bool(self.box or self.mode!="select_pointer" or self.points)
        if self.box:
            box,self.box = self.box,None
            box.dismiss()
        self.clear()
        if self.mode != "select_pointer":
            self.mode = "select_pointer"
            self._button_mode()
            self.w.view.unsetCursor()
        if active:
            step = getattr(self.w.editor,"collector",None)
            if step:
                step.update()
            else:
                self.w.prompt.setText("Select an object")
        return active

    def clear(self):
        self.timer.stop()
        self.hide()
        self.picks.show_candidates(())
        self.points.clear()
        self.cursor = self.count = None

    def preview(self):
        if self.points:
            result = pick_area(self.w,self.shape(),self.rule)
            self.picks.show_candidates(result)
            self.count = len(result)
            self.update()

    def finish(self):
        if not self.points:
            return
        path = self.shape()
        if not path.isEmpty():
            values = pick_area(self.w,path,self.rule)
            if values:
                self.picks.apply(values,append=self.append,remove=self.remove)
            else:
                self.w.prompt.setText("No objects match the area and current filters")
        else:
            pt = self.points[0]
            hits = self.w.view.candidates(pt)
            if len(hits)==1:
                self.w.selection.choose(hits[0],self.remove)
            elif hits:
                self.w.selection.quick_pick(hits,self.remove)
        self.clear()

    def confirm(self):
        if self.box:
            self.box.accept()
            return True
        if self.mode != "select_polygon":
            return False
        if len(self.points) >= 3:
            self.cursor = None
            self.finish()
        else:
            self.w.prompt.setText("Choose at least three points for a polygon")
        return True

    def eventFilter(self, obj, event):
        kind = event.type()
        if self.mode == "select_pointer":
            return False
        if kind == QEvent.Resize:
            self.clear()
            return False
        if self.w.navigation.tool or not self.available():
            return False
        mouse = kind in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick,QEvent.MouseButtonRelease)
        if not mouse and kind != QEvent.MouseMove:
            return False
        if mouse and event.button()!=Qt.LeftButton:
            if event.button()==Qt.RightButton and kind==QEvent.MouseButtonPress:
                self.stop()
                return True
            self.clear()
            return False
        if not mouse and event.buttons() & Qt.MiddleButton:
            return False
        pos = event.position()
        poly = self.mode=="select_polygon"
        if kind in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick):
            if not self.points:
                self.remove = bool(event.modifiers() & Qt.ShiftModifier)
                self.append = self.picks.additive or bool(event.modifiers() & Qt.ControlModifier)
                self.setGeometry(obj.rect())
                self.show()
                self.raise_()
            if not self.points or pos != self.points[-1]:
                self.points.append(pos)
            self.cursor = None
            if kind==QEvent.MouseButtonDblClick and poly:
                self.confirm()
            self.update()
        elif kind==QEvent.MouseMove:
            if self.points:
                if self.mode=="select_lasso" and (pos-self.points[-1]).manhattanLength()>=3:
                    self.points.append(pos)
                self.cursor = pos
                self.count = None
                self.timer.start(160)
                self.update()
            else:
                hits = obj.candidates(pos)
                obj.set_hover(hits[0] if hits else "")
        elif self.points and not poly:
            self.cursor = pos
            self.finish()
        return True
