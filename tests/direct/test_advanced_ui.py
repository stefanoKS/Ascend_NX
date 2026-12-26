"""Direct edit tasks against imported, featureless bodies."""

from math import pi
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import packed_shape
from core.model import Document
from ui.window import Window
from .test_advanced import bevel, block, notch, choices, corner_edge
from .test_reuse import simple_bores


class DirectUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()

        def put(shape, name):
            return self.d.create("imported", name, brep=packed_shape(shape))

        self.stock = put(block(), "Stock")
        self.bevel = put(bevel(), "Bevel")
        self.holes = put(simple_bores(), "Drilled")
        self.notch = put(notch(), "Notched")
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.show()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, op, target, **settings):
        self.w.select(target)
        self.w.command(op)
        self.app.processEvents()
        t = self.w.editor
        self.assertIsNotNone(t, self.w.prompt.text())
        for key, value in settings.items():
            self.assertTrue(t.set_value(key, value), key)
        return t

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def test_chamfer_candidates_to_modified_body_and_notch_to_blend(self):
        d, w = self.d, self.w
        before = d.state(), d.depth
        task = self.panel("recognize_chamfers", self.bevel)
        self.assertEqual(task.results.count(), 1)
        self.assertIn("2 × 3", task.results.item(0).text())
        self.click(task.ok)
        task = w.editor
        self.assertEqual(task.kind, "resize_chamfer")
        self.assertTrue(task.value("face"))
        task.set_value("setback", 3)
        task.set_value("setback2", 4)
        uid = task.change.uid
        self.assertAlmostEqual(task.change.model.parts["root"].shapes[uid].Volume, 5940)
        self.assertEqual((d.state(), d.depth), before)
        self.click(task.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 5940)
        w.command("undo")
        self.assertEqual(d.state(), before[0])
        task = self.panel("recognize_notch_blends", self.notch)
        self.assertEqual(task.results.count(), 2)
        task.results.setCurrentRow(1)
        self.click(task.ok)
        task = w.editor
        self.assertEqual(task.kind, "resize_blend")
        task.set_value("radius", 1)
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        self.click(task.cancel)
        self.assertEqual(d.state(), before[0])

    def test_adaptive_wall_report_and_actual_edge_pick(self):
        d, w = self.d, self.w
        before = d.state(), d.depth
        task = self.panel("adaptive_shell", self.stock, thickness=12)
        self.assertIn("Adjusted", task.feedback.text())
        self.assertIn("Y   2 × 9 mm", task.feedback.text())
        task.set_value("minimum", 11)
        self.assertFalse(task.ok.isEnabled())
        self.click(task.cancel)
        self.assertEqual((d.state(), d.depth), before)
        body = d.active.shapes[self.stock]
        edge = corner_edge(body)
        idx = next(i for i, e in enumerate(body.Edges, 1) if e.isSame(edge))
        task = self.panel("move_edge", self.stock + f":Edge{idx}", x=2, z=0)
        uid = task.change.uid
        self.click(task.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 5800)
        w.command("undo")
        self.assertEqual(d.state(), before[0])

    def test_multi_bore_selection_and_paste_reference(self):
        d = self.d
        seeds = choices(d.active.shapes[self.holes], "cut_face")
        task = self.panel("resize_pattern", self.holes, axis="ABS.Y", count=3, pitch=12, face=seeds)
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        self.assertAlmostEqual(
            task.change.model.parts["root"].shapes[task.change.uid].Volume, 60000 - 270 * pi
        )
        self.click(task.cancel)
        task = self.panel("cut_face", self.holes, face=seeds[:1])
        cut = task.change.uid
        self.click(task.ok)
        task = self.panel("paste_face", cut, base=self.holes, face2=seeds[0], x=10, y=5)
        paste = task.change.uid
        self.click(task.ok)
        self.assertAlmostEqual(d.active.shapes[paste].Volume, 60000 - 180 * pi)
        self.assertNotIn(cut, d.active.outputs)
        self.assertNotIn(self.holes, d.active.outputs)
