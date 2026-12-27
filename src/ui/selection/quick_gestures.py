"""Delayed target indication and a movable, session-scoped QuickPick list."""
from PySide6.QtCore import Qt, QPointF, QTimer
from PySide6.QtGui import QCursor, QPainter, QPixmap, QColor, QPen, QActionGroup
from PySide6.QtWidgets import QHBoxLayout, QFrame, QLabel, QMenu, QToolButton


def projection_context(v):
    """An unchanged screen coordinate must still describe the same ray."""
    return (v.camera, v.focus, v.width(), v.height(), v.scale, v.pan.x(),
            v.pan.y(), v.perspective, v.eye_distance)


def pick_context(w):
    """A deferred hit belongs to the row and rule that collected it."""
    panel = w.editor
    bar = w.intent
    target = bar.target
    return (w.doc.owner, w.doc.revision, w.doc.work, panel,
            getattr(panel, "active", None), getattr(panel, "applied", False),
            w.view.pick_filter, target, getattr(target, "field", None),
            getattr(target, "pick_generation", None),
            bar.rule.currentData() if target else None, bar.pointer.source,
            projection_context(w.view), w.view.clip, w.selection.scope.currentData())


def list_cursor():
    pix=QPixmap(28,27)
    pix.fill(Qt.transparent)
    with QPainter(pix) as p:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#102e43"),1.6))
        p.setBrush(QColor("#fcfffe"))
        p.drawEllipse(2,2,12,12)
        p.drawLine(0,8,16,8)
        p.drawLine(8,0,8,16)
        p.drawRoundedRect(10,12,16,13,1.5,1.5)
        for y in (15,18,21):
            p.drawLine(13,y,14,y)
            p.drawLine(17,y,23,y)
    return QCursor(pix,8,8)


class DelayedPick:
    def __init__(self, selection):
        self.selection=selection
        self.w=selection.window
        self.view=self.w.view
        self.cursor=list_cursor()
        self.timer=QTimer(self.view)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.ready)
        self.anchor=self.pending=self.armed=None
        self.enabled=True
        self.delay=550

    def epoch(self):
        return pick_context(self.w)

    def available(self, *, drag=False):
        w=self.w
        capturing = drag and callable(getattr(w.editor,"drag_pair",None))
        active = getattr(getattr(w.editor, "collector", None), "quick_delay", False)
        return ((self.enabled or capturing) and (w.editor is None or active or getattr(w.editor,"allow_quick_delay",False))
                and hasattr(w,"navigation") and not w.navigation.tool and w.navigation.middle is None
                and not w.navigation.wheel.isVisible() and w.gestures.mode=="select_pointer")

    def stop(self):
        self.timer.stop()
        self.anchor=self.armed=self.pending=None
        if self.view.cursor().shape()==Qt.BitmapCursor:
            self.view.unsetCursor()

    def hover(self, pos, hits):
        if self.pending is not None:
            return
        if not hits or not self.available():
            self.stop()
            return
        if self.anchor is None or (self.anchor[0]-pos).manhattanLength()>3 or self.anchor[1]!=self.epoch():
            self.stop()
            self.anchor=QPointF(pos),self.epoch()
            self.timer.start(self.delay)
        elif self.armed:
            self.view.setCursor(self.cursor)

    def ready(self):
        if self.anchor and self.anchor[1]==self.epoch() and self.available():
            self.armed=self.anchor
            self.view.setCursor(self.cursor)

    def press(self,event,hits):
        shift = event.modifiers() == Qt.ShiftModifier
        remove = getattr(self.w.intent.target, "quick_remove", None) if shift else None
        if (not self.available(drag=True) or not hits
                or (event.modifiers()!=Qt.NoModifier and not remove)):
            self.stop()
            return False
        pos=QPointF(event.position())
        epoch=self.epoch()
        if not self.armed or self.armed[1]!=epoch or (self.armed[0]-pos).manhattanLength()>4:
            self.stop()
            if shift:
                return False  # A normal Shift-click still removes exactly one member.
            self.anchor=pos,epoch
            if self.enabled:
                self.timer.start(self.delay)
        self.pending=pos,epoch,hits,event.globalPosition().toPoint(),remove
        return True

    def release(self,event):
        if not self.pending:
            return
        pos,epoch,hits,screen,remove=self.pending
        delayed=bool(self.armed)
        self.stop()
        if self.epoch()!=epoch or not self.available(drag=True):
            return
        if (pos-event.position()).manhattanLength()>7:
            pair=getattr(self.w.editor,"drag_pair",None)
            if pair and event.modifiers()==Qt.NoModifier:
                pair(hits, self.view.candidates(event.position()))
            return
        if delayed:
            choices=self.selection.list_at(pos)
            if choices:
                self.selection.cursor_point=pos.toPoint()
                if remove:
                    remove(choices)
                else:
                    self.selection.quick_pick(choices)
        else:
            self.view.picked.emit(hits, screen, pos)


class Title(QLabel):
    def __init__(self, popup, controls, count):
        super().__init__("QuickPick   ·   "+str(count))
        self.total=count
        self.popup=popup
        self.controls=controls
        self.drag_offset=None
        self.set_pinned(controls.list_settings["pin"])
        self.setStyleSheet("background:#00647c;color:white;font-weight:600;padding:2px 5px;")

    def show_count(self, visible):
        count = str(self.total) if visible == self.total else f"{visible} / {self.total}"
        self.setText("QuickPick   ·   "+count)

    def set_pinned(self, pinned):
        self.drag_offset=None
        self.setCursor(Qt.ArrowCursor if pinned else Qt.SizeAllCursor)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton and not self.controls.list_settings["pin"]:
            self.drag_offset=event.globalPosition().toPoint()-self.popup.pos()

    def mouseMoveEvent(self,event):
        if self.drag_offset is not None and event.buttons() & Qt.LeftButton:
            p=event.globalPosition().toPoint()-self.drag_offset
            view=self.controls.window.view
            at=self.controls.constrain_position(view.mapFromGlobal(p),self.popup.size())
            self.controls.list_position=at
            self.popup.move(view.mapToGlobal(at))

    def mouseReleaseEvent(self,event):
        self.drag_offset=None


def title_bar(popup,controls,count):
    from .pick_controls import symbol
    from .quick_preferences import DELAYS
    frame=popup.title_frame=QFrame(popup)
    layout=QHBoxLayout(frame)
    layout.setContentsMargins(2,2,2,2)
    layout.setSpacing(0)
    popup.title_drag=Title(popup,controls,count)
    layout.addWidget(popup.title_drag,1)
    button=QToolButton()
    button.setAccessibleName("QuickPick Options")
    button.setToolTip("QuickPick Options")
    button.setIcon(symbol("options", dark=controls.window.tabs.dark))
    button.setFixedSize(23,23)
    button.setStyleSheet("QToolButton {background:white;padding:0;} QToolButton::menu-indicator {image:none;}")
    button.setPopupMode(QToolButton.InstantPopup)
    options=popup.options=QMenu(button)
    button.setMenu(options)
    layout.addWidget(button)
    for key,caption in (("search","Show Search"),("filter","Show Filter"),("highlight","Highlight Object"),
                        ("pin","Pin Position"),("see_thru","See-Thru on Hover"),("delay","QuickPick on Delay")):
        a=options.addAction(caption)
        a.setData(key)
        a.setCheckable(True)
        a.setChecked(controls.list_settings[key])
        a.toggled.connect(lambda enabled,k=key:popup.setting(k,enabled))
    delay=options.addMenu("Selection Delay")
    group=QActionGroup(delay)
    group.setExclusive(True)
    for ms in DELAYS:
        a=delay.addAction(f"{ms} ms")
        group.addAction(a)
        a.setCheckable(True)
        a.setChecked(controls.delay.delay==ms)
        a.triggered.connect(lambda _=False,n=ms:popup.set_delay(n))
