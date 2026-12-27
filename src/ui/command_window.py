"""Modeless host for one live command. The workspace owns each panel's lifetime."""

from PySide6.QtCore import QEvent, QPoint, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDockWidget, QFrame, QHBoxLayout, QLabel, QMenu, QSizeGrip, QSizePolicy, QToolButton,
    QVBoxLayout, QWidget,
)
from .shell.dialog_layouts import DialogLayouts, snap_position


class CommandWindowHost(QDockWidget):
    """Present existing widgets without starting, refreshing or disposing a command."""

    def __init__(self, window, on_cancel):
        super().__init__(window)
        self.setObjectName("commandWindow")
        self.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._owner = window
        self.layouts = DialogLayouts(self)
        self._cancel = on_cancel
        self._cancelling = False
        self.panel = None
        self._sizes = {}
        self._position = None
        self._float_size = None
        self._expanded_size = None
        self._shell = QWidget()
        self._layout = QVBoxLayout(self._shell)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self.setWidget(self._shell)
        self.grip = QSizeGrip(self._shell)
        self.grip.setAccessibleName("Resize command")
        self.grip.setFixedSize(12, 12)
        self.bar = _Title(self)
        self.setTitleBarWidget(self.bar)
        self.topLevelChanged.connect(self.bar.update_dock)
        self.topLevelChanged.connect(self.grip.setVisible)
        self.hide()
        window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self)
        self.setFloating(True)

    def present(self, panel):
        if self.panel is panel:
            return
        if self.panel is not None:
            raise RuntimeError("Suspend or detach the current command before presenting another.")
        self.panel = panel
        self._heading = panel.findChild(QLabel, "heading", Qt.FindChildOption.FindDirectChildrenOnly)
        if self._heading is not None:
            self._heading.hide()
        if hasattr(panel, "group_inputs"):
            panel.group_inputs()
            if (panel.kind in ("sketch", "pcb_layout", "strip_layout", "mold_split", "shell", "draft")
                    and not hasattr(panel, "input_rows")):
                from .selection.field_rows import NativeRows
                panel.input_rows = NativeRows(panel)
        elif hasattr(panel, "scroll"):
            # The datum Editor builds its own controls and keeps rebuilding the
            # scroll contents. Only adjust its outer layout and existing footer.
            panel.layout().setContentsMargins(8, 5, 8, 8)
            panel.layout().setSpacing(5)
            panel.scroll.setAccessibleName("Command inputs")
            actions = panel.ok.parentWidget()
            if actions is not None and actions is not panel and not actions.objectName():
                actions.setObjectName("commandActions")
                actions.layout().insertStretch(0)
                for control in (panel.ok, panel.apply, panel.cancel):
                    control.setMinimumWidth(62)
        from .selection.selection_art import decorate_shortcuts
        decorate_shortcuts(panel, self._owner.tabs.dark)
        self._update_title()
        compact = bool(getattr(panel, "compact_window", False))
        self.bar.compact(compact)
        self._size_key = getattr(panel, "window_key", panel.kind)
        width = panel.minimumWidth() or panel.sizeHint().width()
        if panel.maximumWidth() == panel.minimumWidth():
            panel.setMaximumWidth((1 << 24) - 1)  # Qt's default QWidget maximum
            panel.setMinimumWidth(min(width, 280))
        self._layout.addWidget(panel)
        panel.installEventFilter(self)
        panel.show()
        self.grip.raise_()
        self.bar.reset.setVisible(callable(getattr(self._owner, "reset_command", None)))
        if self.isFloating():
            self._layout.activate()
            height = panel.sizeHint().height() + self.bar.sizeHint().height() + 2
            # A preferred opening height never overrides a user's previous resize.
            height = max(height, getattr(panel, "opening_height", 0))
            hint = QSize(max(272, width), max(186, height)) if compact else QSize(max(320, width), min(620, max(320, height)))
            self.resize(self._sizes.get(self._size_key, hint))
            self._place(self._position)
        self.show()
        # Opening a modeless task must leave the view ready for direct entry.
        # Some Qt platforms still activate a floating dock despite the flag.
        if self.isFloating() and self._owner.isVisible():
            self._owner.activateWindow()
            view = getattr(self._owner,"view",None)
            if view is not None:
                view.setFocus()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.grip.move(self._shell.width() - self.grip.width(),
                       self._shell.height() - self.grip.height())

    def _update_title(self):
        title = self._heading.text() if self._heading is not None else self.panel.kind
        if title == self.windowTitle():
            return
        self.setWindowTitle(title)
        self.setAccessibleName(title)
        self.bar.caption.setText(title)
        self.bar.caption.setToolTip(title)

    def eventFilter(self, obj, event):
        if obj is self.panel and event.type() == QEvent.Type.LayoutRequest:
            self._update_title()
        return super().eventFilter(obj, event)

    def suspend(self, panel):
        self.detach(panel)

    def resume(self, panel):
        self.present(panel)

    def detach(self, panel):
        if self.panel is not panel or panel is None:
            return
        if self.isFloating():
            self._position = self.pos()
            self._sizes[self._size_key] = self._expanded_size or self.size()
        self.hide()
        self.set_collapsed(False)
        panel.removeEventFilter(self)
        self._layout.removeWidget(panel)
        panel.hide()
        self.panel = self._heading = None

    def set_docked(self, docked):
        if self.isFloating() != docked:
            return
        self.set_collapsed(False)
        if docked:
            self._position = self.pos()
            self._float_size = self.size()
        self.setFloating(not docked)
        if not docked:
            self.resize(self._float_size or self.sizeHint())
            self._place(self._position)

    def is_collapsed(self):
        return self.panel is not None and self._expanded_size is not None

    def set_collapsed(self, collapsed):
        if self.panel is None or collapsed == (self._expanded_size is not None):
            return
        if collapsed:
            self._expanded_size = self.size()
            self._shell.hide()
            if self.isFloating():
                self.resize(self.width(), self.minimumSizeHint().height())
        else:
            size, self._expanded_size = self._expanded_size, None
            self._shell.show()
            if self.isFloating():
                self.resize(size)
                self._place(self.pos())
        self.bar.update_collapse(collapsed)

    def recover(self):
        if self.panel is None:
            return
        self.set_collapsed(False)
        if self.isFloating():
            self._place(None)
        self.show()
        self.raise_()

    def help(self):
        if self.panel is not None and hasattr(self._owner,"resources"):
            self._owner.resources.help_for(self.panel.kind)

    def options(self):
        """Read live groups after a rebuild, without changing the task inputs."""
        from .task import _Section
        menu = self.bar.options.menu()
        menu.clear()
        p = self.panel
        if p is None:
            return
        self.layouts.populate(menu)
        headers = p.findChildren(_Section)
        if headers:
            action = menu.addAction("Show Collapsed Groups")
            action.setCheckable(True)
            action.setChecked(not getattr(p,"hide_folded_groups",False))
            action.toggled.connect(self.layouts.reveal)
            for state,text in ((True,"Expand All Groups"),(False,"Collapse All Groups")):
                def toggle(checked=False,on=state):
                    for header in headers:
                        header.setChecked(on)
                menu.addAction(text,toggle)
            menu.addSeparator()
            group = menu.addMenu("Groups")
            for header in headers:
                action = group.addAction(header.text())
                action.setCheckable(True)
                action.setChecked(header.isChecked())
                action.toggled.connect(header.setChecked)
                header.toggled.connect(action.setChecked)
        if self.bar.reset.isVisible():
            reset = menu.addAction("Reset",self._owner.reset_command)
            reset.setEnabled(self.bar.reset.isEnabled())
        menu.addAction("Restore Position",self.recover)
        menu.addAction("Dock" if self.isFloating() else "Float",
                       lambda:self.set_docked(self.isFloating()))
        menu.addAction("Command Help   F1",self.help)

    def _anchor(self):
        view = getattr(self._owner, "view", self._owner)
        inset = 6
        # Keep the middle third clear for a fitted part. A fixed 96 px gap
        # still hid the near edge of a sheet on a 1400 px desktop.
        pick_radius = max(96, view.width() // 6)
        top = view.mapToGlobal(QPoint(inset, inset))
        # A narrow graphics area can be almost entirely covered by a collector.
        # Let it overlap the navigator before covering the central pick area.
        # Explicitly moved windows keep their position until Restore Position.
        if view.width() // 2 < self.width() + inset + pick_radius:
            left = self._owner.mapToGlobal(QPoint(inset, 0)).x()
            top.setX(max(left, top.x() - self.width() - 2 * inset))
        return top

    def _place(self, pos):
        bounds = self._owner.screen().availableGeometry()
        if pos is not None:
            screen = QGuiApplication.screenAt(pos)
            if screen is not None:
                bounds = screen.availableGeometry()
            else:
                pos = None
        self.resize(self.size().boundedTo(bounds.size()))
        if pos is None:
            pos = self._anchor()
        self.move(max(bounds.left(), min(pos.x(), bounds.right() + 1 - self.width())),
                  max(bounds.top(), min(pos.y(), bounds.bottom() + 1 - self.height())))

    def closeEvent(self, event):
        # A nested cancellation can immediately show the parent in this same dock.
        event.ignore()
        if self.panel is not None and not self._cancelling:
            self._cancelling = True
            try:
                self._cancel()
            finally:
                self._cancelling = False

    def keyPressEvent(self, event):
        if event.key()==Qt.Key_F1 and not event.modifiers():
            self.help()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape and self.panel is not None:
            event.accept()
            if not event.isAutoRepeat():
                self.close()
            return
        super().keyPressEvent(event)


def _symbol(name):
    """Original vector strokes avoid relying on optional symbol fonts."""
    pix = QPixmap(48, 48)
    pix.fill(Qt.GlobalColor.transparent)
    with QPainter(pix) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(3, 3)
        painter.setPen(QPen(QColor("white"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if name == "options":
            for i in (4,8,12):
                painter.drawLine(2,i,14,i)
        elif name == "settings":
            painter.drawEllipse(3,3,10,10)
            painter.drawEllipse(6,6,4,4)
            painter.translate(8,8)
            for _ in range(8):
                painter.drawLine(0,5,0,7)
                painter.rotate(45)
        elif name == "help":
            painter.drawArc(5,2,6,6,-90*16,270*16)
            painter.drawLine(8,8,8,10)
            painter.drawPoint(8,13)
        elif name == "reset":
            painter.drawArc(3, 3, 10, 10, 175 * 16, 294 * 16)
            painter.drawPolyline([QPoint(2, 4), QPoint(2, 8), QPoint(6, 8)])
        elif name == "dock":
            painter.drawRect(2, 3, 12, 10)
            painter.drawLine(10, 3, 10, 13)
        elif name == "float":
            painter.drawRect(6, 2, 8, 8)
            painter.drawPolyline([QPoint(3, 6), QPoint(2, 6), QPoint(2, 14), QPoint(10, 14), QPoint(10, 13)])
        elif name == "close":
            painter.drawLine(4, 4, 12, 12)
            painter.drawLine(4, 12, 12, 4)
        else:
            y, tip = (10, 6) if name == "collapse" else (6, 10)
            painter.drawPolyline([QPoint(3, y), QPoint(8, tip), QPoint(13, y)])
    return QIcon(pix)


class _Title(QFrame):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self._drag = None
        self.setObjectName("commandTitle")
        self.setStyleSheet("""
            #commandTitle {background:#00647c;}
            #commandTitle QLabel, #commandTitle QToolButton {
                color:white; background:transparent; font-weight:600; padding:0; border:none;
            }
            #commandTitle QToolButton:hover, #commandTitle QToolButton:focus {background:#15839a;}
            #commandTitle #commandClose:hover {background:#b5382f;}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 1, 2, 1)
        layout.setSpacing(1)
        self.caption = QLabel()
        self.caption.setTextFormat(Qt.TextFormat.PlainText)
        self.caption.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.caption, 1)
        self.options = self._button("options","Dialog Options",lambda:None)
        self.options.setStyleSheet("QToolButton::menu-indicator {image:none;}")
        self.options.setPopupMode(QToolButton.InstantPopup)
        self.options.setMenu(QMenu(self.options))
        self.options.menu().aboutToShow.connect(host.options)
        self.reset = self._button("reset", "Reset command", lambda: host._owner.reset_command())
        self.help = self._button("help","Command Help (F1)",host.help)
        self.collapse = self._button("collapse", "Collapse command", self._toggle)
        self.dock = self._button("dock", "Dock command", lambda: host.set_docked(host.isFloating()))
        self._button("close", "Cancel command", host.close).setObjectName("commandClose")

    def compact(self, active):
        self.dock.setVisible(not active)
        self.collapse.setVisible(not active)
        self.layout().insertWidget(0,self.options)
        from .style import icon
        plate = icon(self.host.panel.kind, True)
        self.options.setIcon(_symbol("settings") if plate.isNull() else plate)

    def _button(self, symbol, name, action):
        button = QToolButton()
        button.setIcon(_symbol(symbol))
        button.setIconSize(QSize(16, 16))
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.setFixedSize(24, 24)
        button.setAccessibleName(name)
        button.setToolTip(name)
        button.clicked.connect(action)
        self.layout().addWidget(button)
        return button

    def update_dock(self, floating):
        name = "Dock command" if floating else "Float command"
        self.dock.setIcon(_symbol("dock" if floating else "float"))
        self.dock.setToolTip(name)
        self.dock.setAccessibleName(name)

    def update_collapse(self, collapsed):
        name = "Expand command" if collapsed else "Collapse command"
        self.collapse.setIcon(_symbol("expand" if collapsed else "collapse"))
        self.collapse.setToolTip(name)
        self.collapse.setAccessibleName(name)

    def _toggle(self):
        self.host.set_collapsed(self.host._expanded_size is None)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = None
            self._toggle()
        else:
            event.ignore()

    def mousePressEvent(self, event):
        if self.host.isFloating() and event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.host.pos()
        else:
            event.ignore()

    def mouseMoveEvent(self, event):
        if self._drag is None:
            event.ignore()
            return
        pos = event.globalPosition().toPoint() - self._drag
        self.host.move(snap_position(self.host,pos,event.modifiers()))

    def mouseReleaseEvent(self, event):
        if self._drag is None:
            event.ignore()
            return
        self._drag = None
        self.host._place(self.host.pos())
