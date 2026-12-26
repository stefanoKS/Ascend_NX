"""Scoped progress during initial native read and display. No model state here."""
from contextlib import contextmanager
from contextvars import ContextVar
from PySide6.QtCore import Qt, QEventLoop
from PySide6.QtWidgets import QApplication, QProgressDialog

_display = ContextVar("loading_progress", default=None)


def next_body(index):
    progress = _display.get()
    if progress is not None:
        progress.setLabelText(f"Preparing display geometry   ·   Body {index}")
        QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)


@contextmanager
def opening(text, owner=None, *, enabled=True):
    if not enabled:
        yield
        return
    popup = QProgressDialog(text, "", 0, 0, owner)
    popup.setWindowTitle("Ascend NX")
    popup.setWindowFlag(Qt.WindowCloseButtonHint, False)
    popup.setWindowModality(Qt.ApplicationModal)
    popup.setCancelButton(None)
    popup.setMinimumWidth(360)
    popup.setMinimumDuration(0)
    token = _display.set(popup)
    try:
        popup.show()
        QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
        yield
    finally:
        _display.reset(token)
        popup.hide()
        popup.deleteLater()
