"""Temporary full-screen presentation. Layout changes are never written to a role."""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QSizePolicy, QToolButton


class FullView(QObject):
    def __init__(self, owner, root, top, tabline, stripe, status):
        super().__init__(owner)
        self.w = owner
        self.chrome = top, tabline, owner.ribbon, stripe, owner.resources, owner.resources.stack, status
        self.expanded = False
        self.handle = bar = QToolButton(owner)
        bar.setObjectName("fullScreenBar")
        bar.setAccessibleName("Reveal ribbon and navigation")
        bar.setToolTip("Reveal controls   ·   Alt+Enter to leave Full Screen")
        bar.setText("━  ━  ━")
        bar.setStyleSheet(
            "QToolButton#fullScreenBar {color:#d2f2fc; background:#005f75;"
            "padding:0; border:none; font:8px 'Segoe UI Symbol'}"
            "QToolButton#fullScreenBar:hover {background:#00869a;}"
        )
        bar.setFixedHeight(8)
        bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        bar.setFocusPolicy(Qt.NoFocus)
        root.insertWidget(0, bar)
        bar.hide()
        bar.clicked.connect(lambda: self.reveal(True))
        bar.installEventFilter(self)
        owner.view.installEventFilter(self)

    def eventFilter(self, obj, event):
        if self.w.full_screen and event.type() == QEvent.Enter:
            if obj is self.handle and not self.expanded:
                self.reveal(True)
            elif obj is self.w.view and self.expanded and not self.w.finder.hasFocus():
                self.reveal(False)
        if (self.w.full_screen and obj is self.w.view and self.expanded
                and event.type() == QEvent.MouseMove and not event.buttons()
                and not self.w.finder.hasFocus()):
            self.reveal(False)
        return False

    def reveal(self, visible):
        if not self.w.full_screen:
            return
        self.expanded = visible
        for control, enabled in zip(self.chrome, self.was_shown):
            if control is self.w.ribbon:
                enabled = not self.w.ribbon_options.layout["minimized"]
            control.setVisible(visible and enabled)
        self.handle.setToolTip(
            ("Return to the view to hide controls" if visible else "Reveal controls")
            + "   ·   Alt+Enter to leave Full Screen"
        )

    def toggle(self):
        w = self.w
        if not w.full_screen:
            self.was_shown = [not control.isHidden() for control in self.chrome]
            self.state = w.windowState()
            self.geometry = w.geometry()
            w.full_screen = True
            self.handle.show()
            self.reveal(False)
            w.setWindowState(self.state | Qt.WindowFullScreen)
        else:
            self.reveal(True)
            self.handle.hide()
            self.expanded = False
            w.full_screen = False
            w.setWindowState(self.state)
            if not self.state & (Qt.WindowFullScreen | Qt.WindowMaximized):
                w.setGeometry(self.geometry)
        w.view_toolbar.sync()
        w.full_button.setChecked(w.full_screen)
        w.view.setFocus()
