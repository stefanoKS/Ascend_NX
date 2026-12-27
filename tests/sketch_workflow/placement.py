"""Enter a confirmed sketch before exercises that start with an active drawing tool."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def enter_sketch(case, tool=None, *, parameters=False, calibrated=False):
    w = case.w
    task, view = w.editor, w.view
    pose = view.camera, view.focus, QPointF(view.pan), view.scale
    if not task.value("plane"):
        case.assertTrue(task.set_value("plane", "ABS.XY"))
    case.assertTrue(task.ok.isEnabled(), task.feedback.text())
    QTest.mouseClick(task.ok, Qt.LeftButton)
    QApplication.processEvents()
    case.assertIs(w.editor, task)
    case.assertIs(view.overlay, task.overlay)
    case.assertFalse(w.command_host.isVisible())
    if calibrated:
        # Some fixtures exercise exact screen coordinates at 5 pixels per mm.
        view.camera, view.focus, view.pan, view.scale = pose
        view.update()
    if tool:
        w.command(tool)
    if parameters:
        QTest.mouseClick(task.mode_bar.panel, Qt.LeftButton)
    QApplication.processEvents()
    return task
