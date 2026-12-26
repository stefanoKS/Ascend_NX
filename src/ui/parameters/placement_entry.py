"""Numeric input beside the active triad in a datum or placement preview."""

from PySide6.QtCore import QEvent, QSignalBlocker, Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QLineEdit, QToolButton

from ui.viewport.triad import COLORS, ORIGIN, grip_name


class GripEntry(QFrame):
    """The task owns the values. This widget only mirrors its active increment."""

    def __init__(self, panel):
        self.panel = panel
        self.view = panel.editor.window.view
        super().__init__(self.view)
        self.hide()
        self.setObjectName("gripEntry")
        self.setStyleSheet("""
            #gripEntry { background: #fbfeff; border: 1px solid #187e83; border-radius: 5px; }
            #gripEntry QLabel { font-size: 12px; font-weight: 600; color:#18405b; }
            #gripEntry QLineEdit { min-height: 19px; padding: 1px 4px; font-size: 13px; }
            #gripEntry QToolButton { background: #e5f4f4; color: #085d61; min-width: 23px; min-height: 23px; border-radius: 4px; }
            #gripEntry QToolButton:hover { background: #bcdfdf; }
        """)
        form = QGridLayout(self)
        form.setContentsMargins(7, 4, 5, 5)
        form.setVerticalSpacing(3)
        form.setHorizontalSpacing(4)
        self.label = QLabel()
        self.accept = QToolButton()
        self.accept.setText("✓")
        self.accept.setToolTip("Keep this move in preview · Enter")
        self.accept.clicked.connect(panel.finish_move)
        self.drop = QToolButton()
        self.drop.setText("×")
        self.drop.setToolTip("Discard this move · Esc")
        self.drop.clicked.connect(panel.step_back)
        form.addWidget(self.label, 0, 0, 1, 2)
        form.addWidget(self.accept, 0, 2)
        form.addWidget(self.drop, 0, 3)
        self.fields = []
        self.labels = []
        for i, source in enumerate(panel.edits):
            lbl = QLabel("XYZ"[i])
            box = QLineEdit()
            box.setObjectName("grip_value_" + str(i))
            box.setMinimumWidth(90)
            box.setAccessibleName("Local move " + "XYZ"[i])
            box.installEventFilter(self)
            box.textChanged.connect(source.setText)
            source.textChanged.connect(box.setText)
            form.addWidget(lbl, i + 1, 0)
            form.addWidget(box, i + 1, 1, 1, 3)
            self.labels.append(lbl)
            self.fields.append(box)
        self.setFixedWidth(216)
        self.view.changed.connect(self.position)
        self.view.installEventFilter(self)
        panel.destroyed.connect(self.deleteLater)

    def show_move(self, key, focus):
        unit = "°" if key.startswith("r") else self.panel.units
        self.label.setText(grip_name(key) + "  ·  " + unit)
        for i, (lbl, field, source) in enumerate(zip(self.labels, self.fields, self.panel.edits)):
            show = i == 0 or key == ORIGIN
            lbl.setVisible(show)
            field.setVisible(show)
            axis = "XYZ"[i] if key == ORIGIN else key[-1]
            lbl.setText(axis)
            lbl.setStyleSheet("color:" + COLORS[axis])
            field.setAccessibleName(grip_name(key) + " " + axis)
            field.setToolTip(source.toolTip())
            if source.property("dimensionKind"):
                from .dimension_inputs import attach, quantities

                attach(
                    field, source.property("dimensionKind"), lambda: quantities(self.panel.editor)
                )
            with QSignalBlocker(field):
                field.setText(source.text())
        self.resize(self.width(), self.sizeHint().height())
        self.show()
        self.raise_()
        self.position()
        if focus:
            self.fields[0].setFocus()
            self.fields[0].selectAll()

    def position(self):
        if self.isHidden() or not self.panel.current or self.panel.triad.frame is None:
            return
        # Keep the editor out of the projected arrows and rotation arcs.
        v = self.view
        c = v.project(self.panel.triad.frame.o)
        cx = max(122, min(v.width() - 122, int(c.x())))
        cy = max(122, min(v.height() - 122, int(c.y())))
        w, h = self.width(), self.height()
        candidates = [
            (cx + 135, cy - h // 2),
            (cx - 135 - w, cy - h // 2),
            (cx - w // 2, cy - 132 - h),
            (cx - w // 2, cy + 152),
        ]

        def clamp(p):
            return (max(5, min(v.width() - w - 5, p[0])), max(7, min(v.height() - h - 7, p[1])))

        def penalty(p):
            x, y = clamp(p)
            # Prefer positions requiring the least translation to fit.
            return abs(x - p[0]) + abs(y - p[1])

        self.move(*clamp(min(candidates, key=penalty)))

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() == QEvent.Type.Resize:
            self.position()
        if obj in self.fields and event.type() in (
            QEvent.Type.ShortcutOverride,
            QEvent.Type.KeyPress,
        ):
            key = event.key()
            if key in (Qt.Key.Key_Escape, Qt.Key.Key_Enter, Qt.Key.Key_Return):
                event.accept()
                if event.type() == QEvent.Type.KeyPress:
                    if key == Qt.Key.Key_Escape:
                        self.panel.step_back()
                    else:
                        self.panel.finish_move()
                return True
            if (
                event.type() == QEvent.Type.KeyPress
                and key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)
                and self.panel.current == ORIGIN
            ):
                offset = -1 if key == Qt.Key.Key_Backtab else 1
                field = self.fields[(self.fields.index(obj) + offset) % 3]
                field.setFocus()
                field.selectAll()
                return True
        return super().eventFilter(obj, event)

    def dispose(self):
        self.hide()
        self.view.removeEventFilter(self)
        self.view.changed.disconnect(self.position)
        self.deleteLater()
