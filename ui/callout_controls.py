"""Interaction confined to preview dimensions and the fields they mirror."""

from decimal import Decimal, InvalidOperation
import re

from PySide6.QtCore import Qt, QEvent, QPointF
from PySide6.QtWidgets import QLabel, QLineEdit, QToolTip

from core.units import value_text


NUMBER = re.compile(
    r"\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?)\s*(mm|cm|m|in|deg|rad|°)?\s*\Z"
)
ACCEPT = (Qt.Key.Key_Return, Qt.Key.Key_Enter)
CYCLE = (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)
LOCAL = (*ACCEPT, *CYCLE, Qt.Key.Key_Escape, Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_F2)


def step(text, sign, mods):
    name, sep, formula = text.rpartition("=")
    raw = NUMBER.fullmatch(formula)
    if not raw:
        return None
    delta = Decimal(sign)
    if mods & Qt.KeyboardModifier.ShiftModifier:
        delta *= 10
    if mods & Qt.KeyboardModifier.ControlModifier:
        delta /= 10
    try:
        n = Decimal(raw[1])
        if not n.is_finite() or abs(n) > Decimal("1e15"):
            return None
        value = n + delta
    except (InvalidOperation, ArithmeticError):
        return None
    prefix = (name.strip() + " = " if name.strip() else "= ") if sep else ""
    return prefix + format(value, ".12g") + (" " + raw[2] if raw[2] else "")


class DimensionEdit(QLineEdit):
    def setFocus(self,*args):
        # Focus requests can arrive from a floating task or a linked-value editor.
        # Qt stores focus in an inactive parent without delivering keyboard input.
        if self.isVisible() and not self.window().isActiveWindow():
            self.window().activateWindow()
        super().setFocus(*args)

    def __init__(self, owner, key, text):
        super().__init__(text)
        self.owner = owner
        self.key = key
        self.before = text
        self.clicked = False

    def focusInEvent(self, event):
        self.before = self.text()
        self.clicked = event.reason() == Qt.FocusReason.MouseFocusReason
        super().focusInEvent(event)

    def mousePressEvent(self, event):
        select = self.clicked and event.button() == Qt.MouseButton.LeftButton
        self.clicked = False
        super().mousePressEvent(event)
        if select:
            self.selectAll()

    def event(self, event):
        if (
            event.type() not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress)
            or event.key() not in LOCAL
        ):
            return super().event(event)
        if self.isReadOnly():
            return super().event(event)
        event.accept()
        if event.type() == QEvent.Type.ShortcutOverride:
            return True
        key = event.key()
        if key in CYCLE:
            self.owner.cycle(
                self.key,
                -1
                if key == Qt.Key.Key_Backtab
                or event.modifiers() & Qt.KeyboardModifier.ShiftModifier
                else 1,
            )
        elif key == Qt.Key.Key_Escape:
            self.setText(self.before)
            self.owner.view.setFocus()
        elif key in ACCEPT:
            if self.owner.valid():
                self.before = self.text()
                self.owner.view.setFocus()
            else:
                self.selectAll()
        elif key == Qt.Key.Key_F2:
            self.owner.open_value(self.key)
        else:
            updated = step(self.text(), 1 if key == Qt.Key.Key_Up else -1, event.modifiers())
            if updated is None:
                QToolTip.showText(
                    self.mapToGlobal(self.rect().bottomLeft()),
                    "Use F2 for a linked value, or edit the formula.",
                    self,
                )
            else:
                self.setText(updated)
                self.selectAll()
        return True


class Caption(QLabel):
    def __init__(self, owner, key, title):
        super().__init__(title)
        self.owner = owner
        self.key = key
        self.drag = None
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip("Drag to move this label · double-click to reset")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag = (event.globalPosition(), QPointF(self.parentWidget().geometry().center()))
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag is not None:
            start, center = self.drag
            shift = event.globalPosition() - start
            if shift.manhattanLength() >= 2:
                self.owner.place(self.key, center + shift)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.drag is not None and event.button() == Qt.MouseButton.LeftButton:
            self.mouseMoveEvent(event)
            self.drag = None
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag = None
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            self.owner.place(self.key, None)
            event.accept()


class Result(QLabel):
    """Resolved value in project units. A direct link can edit the shared definition."""

    def __init__(self, owner, key):
        super().__init__()
        self.owner = owner
        self.key = key
        self.name = ""
        self.setObjectName("dimensionResult")
        self.hide()

    def update_value(self, q, edit):
        text = edit.text().strip()
        kind = edit.property("dimensionKind")
        self.name = ""
        if not kind or not text or not q:
            self.hide()
            return
        raw = NUMBER.fullmatch(text.partition("=")[2] if "=" in text else text)
        base = {"length": q.units, "angle": "deg", "scalar": None}[kind]
        if raw and raw[2] in (None, base):
            self.hide()
            return
        try:
            name, sep, formula = text.partition("=")
            expr = formula.strip() if sep else text
            val = q.read(expr, kind)
            formatted = value_text((val, None if kind == "scalar" else kind), q.units)
            self.setText("= " + formatted)
        except (ArithmeticError, ValueError):
            self.hide()
            return
        if self.owner.can_edit(text, kind):
            self.name = text
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if self.name else Qt.CursorShape.ArrowCursor
        )
        self.setStyleSheet(
            "color:#107271;text-decoration:underline" if self.name else "color:#52687a"
        )
        self.setToolTip(
            "Edit " + text + " for all uses · F2" if self.name else "Evaluated in project units"
        )
        self.show()

    def mousePressEvent(self, event):
        if self.name and event.button() == Qt.MouseButton.LeftButton:
            self.owner.open_value(self.key)
            event.accept()
        else:
            super().mousePressEvent(event)
