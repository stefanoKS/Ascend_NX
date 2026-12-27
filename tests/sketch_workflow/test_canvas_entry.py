"""Exercise the active window and real keyboard focus, including nested sketches."""

import os
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest
from core.model import Document
from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow.placement import enter_sketch


class CanvasEntry(WindowCase):
    def type(self, text):
        for char in text:
            QTest.keyClicks(self.app.focusWidget(), char)
        self.pump()

    def key(self, key):
        QTest.keyClick(self.app.focusWidget(), key)
        self.pump()

    def rectangle(self, p):
        enter_sketch(self, "rectangle")
        self.assertIs(self.app.focusWidget(), self.w.view)
        self.type("0")
        self.key(Qt.Key_Return)
        self.assertFalse(p.clicks)
        self.key(Qt.Key_Tab)
        self.type("0")
        self.key(Qt.Key_Return)
        self.assertEqual(len(p.clicks), 1)
        self.type("30")
        self.key(Qt.Key_Tab)
        self.type("20")
        self.assertTrue(p.advance_selection())
        self.assertFalse(p.advance_selection())
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())

    def test_driver_edit_sketch_first_and_cancel_picks(self):
        before = self.d.state()
        p = self.open("sketch")
        self.rectangle(p)
        p.set_value("width", "Span = 45 mm")
        self.assertAlmostEqual(p.solved[0]["width"], 45)
        p.set_value("height", "-1")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("height", "Span / 2")
        self.assertAlmostEqual(p.solved[0]["height"], 22.5)
        p.tool("circle")
        self.pump()
        self.key(Qt.Key_Escape)
        self.assertIs(self.w.editor, p)
        self.assertEqual(p.current, 0)
        p.rules.arm(0)
        self.key(Qt.Key_Escape)
        self.assertIsNone(p.rules.target)
        uid = p.change.uid
        self.click(p.ok)
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.XLength, 45)
        file = Path(os.environ["FREECAD_USER_HOME"]) / (uuid4().hex + ".FCStd")
        try:
            self.d.host.saveCopy(str(file))
            opened = Document.open(file)
            try:
                opened.parameter("Span", "length", "58 mm")
                box = opened.active.shapes[uid].BoundBox
                self.assertAlmostEqual(box.XLength, 58)
                self.assertAlmostEqual(box.YLength, 29)
            finally:
                opened.close()
        finally:
            file.unlink(missing_ok=True)
        self.d.undo()
        self.assertEqual(self.d.state(), before)

    def test_nested_live_cancel_and_finish(self):
        before = self.d.state()
        caller = self.open("extrude")
        caller.set_value("end", "5 mm")
        self.click(caller.begin_section)
        p = self.w.editor
        self.rectangle(p)
        self.click(p.cancel)
        self.assertIs(self.w.editor, caller)
        self.assertIsNone(caller.nested)
        self.click(caller.begin_section)
        self.rectangle(self.w.editor)
        self.click(self.w.editor.ok)
        self.assertEqual(self.d.state(), before)
        uid = caller.change.uid
        self.click(caller.ok)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 3000)

    def test_isolated_point_selection_edit_and_cancel(self):
        before = self.d.state()
        p = self.open("sketch")
        p.set_element("sketch_point", x=15, y=5)
        p.tool("line")
        p.set_element("line", x=0, y=0, x2=0, y2=20)
        v = self.w.view
        v.scale = 5
        pos = v.project(p.frame().point((15,5,0))).toPoint()
        QTest.mouseClick(v, Qt.LeftButton, pos=pos)
        self.pump()
        self.assertEqual(p.current, 0)
        p.set_value("x", "30 mm")
        self.assertAlmostEqual(p.rules.local()[0]["x"], 30)
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def test_avoid_floating_host_on_both_sides(self):
        self.w.resize(1060, 785)
        self.open("sketch")
        p = enter_sketch(self, "rectangle", parameters=True)
        v = self.w.view
        for bar in (p.live, p.rapid):
            if bar is p.rapid:
                p.tool("rapid_dimension")
            for x in [4, v.width() - self.host.width() - 4]:
                self.host.move(v.mapToGlobal(QPoint(x, 6)))
                self.pump()
                bounds = QRect(bar.mapToGlobal(QPoint()), bar.size())
                self.assertTrue(QRect(v.mapToGlobal(QPoint()), v.size()).contains(bounds))
                self.assertFalse(bounds.intersects(self.host.frameGeometry()))
