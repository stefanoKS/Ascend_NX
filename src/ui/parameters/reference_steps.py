"""Compact reference controls. Picking and keyboard focus are independent."""

from PySide6.QtCore import QEvent, Qt, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QToolButton, QWidget
from ui.selection.pick_controls import add_controls, recolor, symbol


class ReferenceStep(QWidget):
    """A pick button paired with the existing reference combo and one reset action."""

    def __init__(self, key, title, box, arm, reset, *, required=True, empty_valid=False,
                 reset_tip="Clear selection", restore=False, panel=None, compact=False):
        super().__init__()
        self.key = key
        self.panel = panel or getattr(arm, "__self__", None)
        self.compact = compact
        self.box = box
        self.required = required
        self.empty_valid = empty_valid
        self._arm = arm
        self.setObjectName("reference_" + key)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.pick = QToolButton()
        self.pick.setObjectName("pick_" + key)
        self.pick.setCheckable(True)
        self.pick.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.pick.setIconSize(QSize(16,16) if compact else QSize(14,14))
        self.pick.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.pick.clicked.connect(lambda: arm(key))
        self.clear = QToolButton()
        self.clear.setObjectName("clear_" + key)
        self.clear.setText("↺" if restore else "×")
        self.clear.setFixedWidth(20)
        self.clear.setToolTip("Restore default" if restore else reset_tip)
        self.clear.clicked.connect(lambda: reset(key))
        for button in (self.pick, self.clear):
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            layout.addWidget(button)
        add_controls(self, layout)
        self.setStyleSheet("""
            QToolButton { color:#16495c; background:#eaf1f4; border:0;
                          padding:2px; border-radius:0; min-height:19px; }
            QToolButton:checked, QToolButton[armed="true"] {background:#ffda59; color:#202c35;}
            QToolButton:hover, QToolButton:focus {border:1px solid #006681; padding:1px;}
            QToolButton:disabled {color:#627781;}
        """)
        box.setStyleSheet(box.styleSheet() + """
            QComboBox[pickActive="true"] {background:#ffda59; color:#202c35; border-color:#c29b26;}
            QComboBox[pickActive="true"]:focus {border-color:#006681;}
            QComboBox QAbstractItemView {background:white; color:#202c35;}
        """)
        # Keep the distinguishing plane/axis visible in the compact value cell.
        for i in range(box.count()):
            ref = box.itemData(i)
            if isinstance(ref, str) and ref.startswith("ABS."):
                box.setItemData(i, box.itemText(i), Qt.ItemDataRole.ToolTipRole)
                box.setItemText(i, ref.replace(".", " · ", 1))
        box.installEventFilter(self)
        box.currentIndexChanged.connect(self.sync)
        self.setText(title)

    def text(self):
        return self._title

    def arm_row(self):
        self._arm(self.key)
        if self.panel:
            self.panel.window.intent.pointer.bind(self)

    def showEvent(self, event):
        super().showEvent(event)
        if self.panel and self.pick.isChecked():
            self.panel.window.intent.pointer.bind(self)

    def hideEvent(self, event):
        if self.panel:
            self.panel.window.intent.pointer.detach(self)
        super().hideEvent(event)

    def setText(self, title):
        if getattr(self, "_title", None) == title:
            return
        self._title = title
        self.pick.setAccessibleName(title if self.compact else "Select " + title)
        self.more.setAccessibleName("Selection Options · " + title)
        self.target.setAccessibleName("Select " + title + " in graphics window")
        self.clear.setAccessibleName(self.clear.toolTip() + " — " + title)
        self.box.setAccessibleName(title)
        self.sync()

    @property
    def complete(self):
        return self.box.currentIndex() >= 0 and (self.empty_valid or bool(self.box.currentData()))

    def sync(self):
        selected = self.complete
        mark = "* " if self.required and not selected else ""
        self.pick.setIcon(symbol("complete") if selected else QIcon())
        if self.compact:
            self.pick.setIcon(symbol("complete" if selected else "required"))
            self.clear.hide()
            mark = ""
        self.pick.setText(f"{mark}{self._title} ({int(selected)})")
        current = self.box.currentText() if selected else "Required" if self.required else "Optional"
        self.pick.setToolTip(self.pick.accessibleName()+f" in the view or navigator\n{current}")
        self.pick.setAccessibleDescription(current)
        self.setEnabled(self.box.isEnabled())
        self.clear.setEnabled(selected)

    def active(self, on):
        self.pick.setChecked(on)
        recolor(self.target, on)
        if self.panel:
            pointer = self.panel.window.intent.pointer
            pointer.bind(self) if on else pointer.detach(self)
        for widget, prop in ((self.box, "pickActive"), (self.clear, "armed")):
            if widget.property(prop) != on:
                widget.setProperty(prop, on)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
                widget.update()

    def eventFilter(self, obj, event):
        if obj is self.box and event.type() == QEvent.Type.MouseButtonPress:
            self._arm(self.key)
        return super().eventFilter(obj, event)
