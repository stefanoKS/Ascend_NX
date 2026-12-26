"""Temporary, work-coordinate box with live numeric bounds and six projected grips."""
from itertools import product

from PySide6.QtCore import QEvent, QPoint, QPointF, QSignalBlocker, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout,
                               QLabel, QPushButton, QWidget)

from core.selection_box import bounds, select_box
from core.units import UNITS
from .area_pick import targets
from .selection_art import decorate_actions, decorate_button


class BoxPicker(QWidget):
    def __init__(self, gestures):
        self.g = gestures
        self.w = w = gestures.w
        self.v = w.view
        super().__init__(self.v)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.scale = UNITS[w.doc.units][0]
        self.drag = self.move_panel = None
        self.hits = ()
        self.grips = {}
        self.epoch = gestures.picks.epoch()
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.refresh)
        self.panel = QFrame(self.v)
        self.panel.setObjectName("selectionBox")
        self.panel.setStyleSheet("""
            QFrame#selectionBox {background:#f7f9fb; border:1px solid #578099;}
            #selectionBox QLabel {color:#1c3345; font-size:12px;}
            #selectionBox QLabel#boxTitle {background:#00647c; color:white; padding:4px; font-weight:600;}
            #selectionBox QPushButton {padding:4px 6px; font-size:12px;}
            #selectionBox QDoubleSpinBox {background:white; padding:2px; font-size:12px;}
        """)
        grid = QGridLayout(self.panel)
        grid.setContentsMargins(5,5,5,5)
        grid.setVerticalSpacing(3)
        grid.setHorizontalSpacing(4)
        self.title = QLabel(f"3D Box Selection    ·    Work Part    ({w.doc.units})")
        self.title.setObjectName("boxTitle")
        self.title.setCursor(Qt.SizeAllCursor)
        self.title.installEventFilter(self)
        grid.addWidget(self.title,0,0,1,3)
        self.pick = QPushButton("Select Object")
        decorate_button(self.pick, "select_pointer", w.tabs.dark)
        self.pick.setCheckable(True)
        self.pick.setToolTip("Pick an object in the view to set the box to its bounds")
        self.pick.toggled.connect(self.arming)
        fit = QPushButton("Fit All")
        decorate_button(fit, "fit", w.tabs.dark)
        fit.clicked.connect(lambda: self.fit(self.ids()))
        grid.addWidget(self.pick,1,0,1,2)
        grid.addWidget(fit,1,2)
        self.fields = {}
        for j,name in enumerate(("Minimum","Maximum")):
            grid.addWidget(QLabel(name),2,1+j)
        for i,axis in enumerate("XYZ"):
            grid.addWidget(QLabel(axis),3+i,0)
            for j,side in enumerate(("minimum","maximum")):
                field = self.fields[j,i] = QDoubleSpinBox()
                field.setAccessibleName(axis+" "+side)
                field.setDecimals(6)
                field.setRange(-1.e9,1.e9)
                field.setFixedWidth(112)
                field.setSingleStep(1. if self.scale==1 else .1)
                field.setKeyboardTracking(False)
                field.valueChanged.connect(self.refresh)
                grid.addWidget(field,3+i,1+j)
        self.rule = QComboBox()
        self.rule.setAccessibleName("Box-Select Rule")
        self.rule.addItems(("Inside/Crossing","Inside"))
        decorate_actions(self.rule, ("select_crossing","select_inside"), w.tabs.dark)
        self.rule.currentIndexChanged.connect(self.refresh)
        grid.addWidget(self.rule,6,0,1,3)
        self.invert = QCheckBox("Invert Selection")
        decorate_button(self.invert, "select_invert", w.tabs.dark)
        self.invert.toggled.connect(self.refresh)
        grid.addWidget(self.invert,7,0,1,3)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setMaximumWidth(245)
        grid.addWidget(self.note,8,0,1,3)
        self.ok = QPushButton("OK")
        self.ok.setStyleSheet("background:#00647c;color:white;")
        self.ok.clicked.connect(self.accept)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.g.stop)
        grid.addWidget(self.ok,9,0,1,2)
        grid.addWidget(cancel,9,2)
        self.panel.adjustSize()

    def ids(self):
        return tuple(t.uid for t in targets(self.w,include_features=True,geometry_only=True))

    def open_box(self):
        self.v.installEventFilter(self)
        self.v.changed.connect(self.reproject)
        self.setGeometry(self.v.rect())
        self.show()
        self.raise_()
        self.panel.show()
        self.panel.raise_()
        self.clamp(QPoint(self.width()-self.panel.width()-8,48 if self.w.intent.isVisible() else 8))
        self.v.setFocus()
        ids = self.ids()
        chosen = [uid for uid in self.g.picks.current() if uid in ids]
        self.fit(chosen or ids)

    def reproject(self):
        self.update()
        self.timeout.start(60)

    def check(self):
        if self.epoch != self.g.picks.epoch():
            raise ValueError("The Work Part changed. Reopen 3D Box Selection.")

    def error(self, text):
        self.hits = ()
        self.g.picks.show_candidates(())
        self.ok.setEnabled(False)
        self.note.setText(text)
        self.w.prompt.setText(text)
        self.panel.adjustSize()
        self.clamp(self.panel.pos())
        self.update()

    def fit(self, ids):
        try:
            self.check()
            low, high = bounds(self.w.scene_ids, ids)
        except ValueError as exc:
            self.error(str(exc))
            return
        for i,(a,b) in enumerate(zip(low, high)):
            pad = max(.1,self.scale*.01) if b-a < 1.e-5 else .000001*self.scale
            for j,number in enumerate((a-pad,b+pad)):
                field = self.fields[j,i]
                with QSignalBlocker(field):
                    field.setValue(number/self.scale)
        self.pick.setChecked(False)
        self.refresh()

    def limits(self):
        return tuple(tuple(self.fields[j,i].value()*self.scale for i in range(3))
                     for j in range(2))

    def refresh(self):
        self.timeout.stop()
        try:
            self.check()
            ids = self.ids()
            if not ids:
                raise ValueError("No visible geometry matches the filters.")
            self.hits = select_box(self.w.scene_ids, ids, *self.limits(),
                                   crossing=self.rule.currentIndex()==0,
                                   invert=self.invert.isChecked())
        except ValueError as exc:
            self.error(str(exc))
            return
        self.ok.setEnabled(bool(self.hits) and not self.pick.isChecked())
        self.note.setText(f"{len(self.g.picks.normalize(self.hits))} selected   ·   Drag a colored handle")
        self.panel.adjustSize()
        self.clamp(self.panel.pos())
        self.g.picks.show_candidates(self.hits)
        self.update()

    def arming(self, armed):
        self.ok.setEnabled(bool(self.hits) and not armed)
        self.w.prompt.setText("Pick one object to set both box corners" if armed else
                              "Drag a handle or enter the minimum and maximum coordinates")
        if armed:
            self.g.picks.show_candidates(())
        else:
            self.refresh()

    def accept(self):
        self.refresh()
        if not self.ok.isEnabled():
            return
        values = self.hits
        self.g.stop()
        self.g.picks.apply(values)

    def dismiss(self):
        self.timeout.stop()
        self.v.removeEventFilter(self)
        self.v.changed.disconnect(self.reproject)
        self.v.set_hover("")
        self.v.unsetCursor()
        self.panel.hide()
        self.panel.deleteLater()
        self.hide()
        self.deleteLater()

    def clamp(self,pos):
        panel = self.panel
        panel.move(max(0,min(pos.x(),self.width()-panel.width())),
                   max(0,min(pos.y(),self.height()-panel.height())))

    def paintEvent(self,_):
        low,high = self.limits()
        self.grips = {}
        if any(b<=a for a,b in zip(low,high)):
            return
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor("#007593"),1.5,Qt.DashLine))
            for axis in range(3):
                for pair in product(*[values for i,values in enumerate(zip(low,high)) if i!=axis]):
                    ends = [list(pair),list(pair)]
                    for point,values in zip(ends,(low,high)):
                        point.insert(axis,values[axis])
                    p.drawLine(*(self.v.project(pt) for pt in ends))
            center = [(a+b)/2 for a,b in zip(low,high)]
            for i,color in enumerate(("#ce5446","#168652","#1565b6")):
                for j,values in enumerate((low,high)):
                    at = center.copy()
                    at[i] = values[i]
                    pt = self.v.project(at)
                    at[i] += .01
                    delta = (self.v.project(at)-pt)*100
                    if QPointF.dotProduct(delta,delta) < .001:
                        continue
                    self.grips[j,i] = (pt,delta)
                    p.setBrush(QColor(color))
                    p.setPen(QPen(QColor("white"),1.5))
                    p.drawEllipse(pt,6,6)
                    p.setPen(QPen(QColor(color)))
                    p.drawText(pt+QPointF(8,-4),"XYZ"[i]+("+" if j else "−"))
        finally:
            p.end()

    def eventFilter(self,obj,event):
        kind = event.type()
        if obj is self.title:
            if kind==QEvent.MouseButtonPress and event.button()==Qt.LeftButton:
                self.move_panel = event.globalPosition().toPoint()-self.panel.pos()
            elif kind==QEvent.MouseMove and self.move_panel is not None:
                self.clamp(event.globalPosition().toPoint()-self.move_panel)
            elif kind==QEvent.MouseButtonRelease:
                self.move_panel = None
            return False
        if kind == QEvent.Resize:
            self.setGeometry(obj.rect())
            self.clamp(self.panel.pos())
            self.reproject()
        if kind not in (QEvent.MouseMove,QEvent.MouseButtonPress,QEvent.MouseButtonRelease,
                         QEvent.MouseButtonDblClick):
            return False
        pos = event.position()
        if kind == QEvent.MouseMove:
            if self.drag:
                key,pt,delta,base = self.drag
                shift = QPointF.dotProduct(pos-pt,delta)/QPointF.dotProduct(delta,delta)
                field = self.fields[key]
                with QSignalBlocker(field):
                    field.setValue(base + shift/self.scale)
                self.update()
                self.timeout.start(60)
                return True
            if event.buttons() & Qt.MiddleButton:
                return False
            hit = self.v.candidates(pos) if self.pick.isChecked() else ()
            self.v.set_hover(hit[0] if hit else "")
            self.v.setCursor(Qt.OpenHandCursor if self.nearest(pos) else Qt.CrossCursor)
            return True
        if event.button()==Qt.RightButton:
            if kind==QEvent.MouseButtonPress:
                self.g.stop()
            return True
        if event.button()!=Qt.LeftButton:
            return False
        if kind==QEvent.MouseButtonPress:
            key = self.nearest(pos)
            if self.pick.isChecked():
                hits = self.v.candidates(pos)
                if len(hits)==1:
                    self.fit(hits)
                elif hits:
                    self.g.pick_box_initial(hits)
            elif key:
                self.drag = key,pos,self.grips[key][1],self.fields[key].value()
        elif kind==QEvent.MouseButtonRelease and self.drag:
            self.drag = None
            self.refresh()
        return True

    def nearest(self, pos):
        distances = [((center-pos).manhattanLength(),k) for k,(center,_) in self.grips.items()]
        distance,key = min(distances,default=(99,None))
        return key if distance<10 else None
