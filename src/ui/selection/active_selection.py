"""A short-lived rule chooser next to the first viewport pick."""

from PySide6.QtCore import QEvent,QPoint,QRect,QSize,Qt
from PySide6.QtWidgets import QApplication,QFrame,QHBoxLayout,QLabel,QMenu,QToolButton
from core.selection_rules import resolve
from .collectors import PICK_ERRORS
from .selection_art import rule_icon


FAVORITES = ("Region","Tangent faces","Connected faces","Coaxial faces",
             "Parallel faces","Adjacent only","Tangent","Connected","Body edges","Feature")


class ActiveSelection(QFrame):
    def __init__(self,window):
        super().__init__(window.view)
        self.w = window
        self.setObjectName("activeSelection")
        self.setAccessibleName("Active Selection")
        self.setStyleSheet("""
            #activeSelection {border:1px solid #89a7b6;background:#fcfdfe;}
            #activeSelection QToolButton {padding:1px;border:1px solid transparent;border-radius:1px;}
            #activeSelection QToolButton:hover {border:1px solid #509fbd;background:#d4eff9;}
            #activeSelection QToolButton::menu-indicator {image:none;}
            #activeSelection QLabel {color:#134a60;font-weight:600;}
        """)
        bar = QHBoxLayout(self)
        bar.setContentsMargins(3,2,3,2)
        bar.setSpacing(2)
        self.buttons = {}
        self.owner = None
        self.seed = None
        self.choices = ()
        self.zone = QRect()
        for key in FAVORITES:
            b = QToolButton()
            b.setIcon(rule_icon(key,window.tabs.dark,family="edge"))
            b.setFixedSize(29,27)
            b.setIconSize(QSize(21,21))
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda checked=False,k=key:self.apply(k))
            b.setProperty("choice",key)
            bar.addWidget(b)
            self.buttons[key] = b
        self.count = QLabel("1")
        self.count.setAlignment(Qt.AlignCenter)
        self.count.setMinimumWidth(18)
        bar.addWidget(self.count)
        self.more = QToolButton()
        self.more.setText("▾")
        self.more.setFixedSize(21,27)
        self.more.setAccessibleName("More selection rules")
        self.more.setToolTip("More selection rules")
        self.more.setPopupMode(QToolButton.InstantPopup)
        self.menu = QMenu(self.more)
        self.more.setMenu(self.menu)
        bar.addWidget(self.more)
        self.setProperty("selectionArtwork","panel")
        self.hide()

    def refresh_artwork(self,dark):
        family = getattr(self.owner,"family","edge")
        for key,button in self.buttons.items():
            button.setIcon(rule_icon(key,dark,family=family))
        for action in self.menu.actions():
            action.setIcon(rule_icon(action.data(),dark,family=family))

    def dismiss(self):
        if self.owner is None:
            return
        self.owner = None
        self.seed = None
        self.reset_preview()
        QApplication.instance().removeEventFilter(self)
        self.hide()

    def reset_preview(self):
        v = self.w.view
        if v.intent_preview:
            v.intent_preview = ()
            v.update()
        self.count.setText("1")

    def current(self):
        c = self.owner
        if c is None or c is not self.w.intent.target or c.panel is not self.w.editor:
            return False
        if c.show_result or c.chosen!=(self.seed,) or c.panel.applied or c.field!=self.field:
            return False
        if self.identity!=(c.panel.value("target"),self.w.doc.revision,self.w.doc.work):
            return False
        return self.w.intent.rule.currentData()==self.rule

    def offer(self,uid,local):
        self.dismiss()
        c = self.w.intent.target
        body,_,sub = uid.partition(":")
        if not c or c.family=="section" or c.show_result or c.panel.applied or c.chosen!=(sub,):
            return
        if c.field not in ("face","edges") or c.panel.value("target")!=body:
            return
        rule = self.w.intent.rule
        single = "Faces" if c.field=="face" else "Single"
        if rule.currentData()!=single or rule.count() < 2:
            return
        self.identity = (body,self.w.doc.revision,self.w.doc.work)
        self.owner,self.seed,self.field,self.rule = c,sub,c.field,single
        self.choices = {rule.itemData(i):rule.itemText(i) for i in range(rule.count())
                        if rule.itemData(i)!=single}
        if c.field=="face":
            try:
                kind = type(c.shape.getElement(sub).Surface).__name__
            except PICK_ERRORS:
                self.dismiss()
                return
            favorites = ("Tangent faces","Connected faces","Region","Adjacent only",
                         "Parallel faces" if kind=="Plane" else "Coaxial faces")
            if kind!="Plane":
                for k in ("Coplanar faces","Parallel faces"):
                    self.choices.pop(k,None)
            if kind not in ("Cylinder","Cone","Toroid"):
                self.choices.pop("Coaxial faces",None)
            if kind not in ("Cylinder","Sphere"):
                self.choices.pop("Equal radius",None)
        else:
            favorites = ("Tangent","Connected","Body edges","Feature")
        self.menu.clear()
        for key,button in self.buttons.items():
            button.setVisible(key in favorites and key in self.choices)
            button.setToolTip(self.choices.get(key,""))
            button.setAccessibleName(self.choices.get(key,""))
        for key,title in self.choices.items():
            action = self.menu.addAction(title)
            action.setData(key)
            action.triggered.connect(lambda checked=False,k=key:self.apply(k))
            action.hovered.connect(lambda k=key:self.preview(k))
        self.refresh_artwork(self.w.tabs.dark)
        self.show()
        self.adjustSize()
        view = self.w.view
        x = max(2,min(local.x()-self.width()//2,view.width()-self.width()-2))
        y = local.y()-self.height()-14
        if y<2:
            y = local.y()+16
        y = max(2,min(y,view.height()-self.height()-2))
        self.move(x,y)
        self.zone = self.geometry().united(QRect(local,QSize(1,1))).adjusted(-24,-24,24,24)
        self.raise_()
        QApplication.instance().installEventFilter(self)

    def eventFilter(self,obj,event):
        kind = event.type()
        if self.owner is None or self.menu.isVisible():
            return False
        if kind==QEvent.Enter and isinstance(obj,QToolButton) and obj.parentWidget() is self:
            self.preview(obj.property("choice"))
        elif kind==QEvent.Leave and obj is self:
            self.reset_preview()
        elif kind==QEvent.MouseMove and obj is self.w.view:
            if not self.zone.contains(event.position().toPoint()):
                self.dismiss()
        elif kind in (QEvent.Wheel,QEvent.MouseButtonPress):
            if obj is not self and obj not in self.buttons.values() and obj is not self.more:
                self.dismiss()
        elif kind in (QEvent.Resize,QEvent.Hide) and obj is self.w.view:
            self.dismiss()
        return False

    def preview(self,key):
        self.reset_preview()
        if not self.current() or key not in self.choices:
            return
        c = self.owner
        if key in ("Region","Region boundary faces","Face chain","Chain","Loop","Perimeter",
                   "Outer edges of faces","Face edges"):
            return
        try:
            c.fresh()
            options = {}
            if c.family=="extract" and c.field=="face":
                options["cross_inner"] = c.panel.value("cross_inner")
                if key=="Tangent faces":
                    options["angle_rad"] = c.panel.d.result.quantities.read(
                        c.panel.value("angle_tolerance"),"angle")
            if c.field == "edges":
                result = c.edge_expansion(key, self.seed)
            else:
                result = resolve(c.shape,key,() if key=="All faces" else (self.seed,),**options)
            n = len(result.faces)+len(result.edges)
            faces = tuple(int(k[4:]) for k in result.faces if k!=self.seed)
            edges = tuple(int(k[4:]) for k in result.edges if k!=self.seed)
            self.count.setText(str(n))
            if faces or edges:
                self.w.view.intent_preview = ((self.identity[0],"candidate",faces,edges),)
                self.w.view.update()
        except PICK_ERRORS:
            self.count.setText("–")

    def apply(self,key):
        if not self.current() or key not in self.choices:
            self.dismiss()
            return
        c,seed = self.owner,self.seed
        self.dismiss()
        try:
            c.fresh()
            if c.field=="edges" and key in ("Tangent","Connected","Body edges","Feature"):
                # Resolve an expansion before replacing the existing edge list.
                # A rejected or ambiguous expansion must retain the first pick.
                result = c.edge_expansion(key, seed)
                if c.family == "extract":
                    c.edge_rows(result.edges)
                elif c.family == "explicit":
                    # These tools store the actual edge list. Validate and
                    # replace it as one batch before switching the rule.
                    c.write_edges(result.edges, replace=True)
            c.choose_rule(key)
            # Explicit extraction stores edge lists. Re-expand the same seed
            # instead of requiring a second pick when changing the rule.
            if c.family=="extract" and c.field=="edges" and not c.needs_face():
                c.take_edge(seed)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
