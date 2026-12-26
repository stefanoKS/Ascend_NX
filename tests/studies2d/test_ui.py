"""Offscreen 2D overlays, saved study management and viewport input."""

import unittest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from ui.window import Window


class StudyUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.resize(1440, 900)
        self.w.show()
        self.d = self.w.doc
        self.base = self.d.create("block", "Plate", length=60, width=20, height=2)
        self.w.sync()
        self.w.view.orient(ABS)
        self.app.processEvents()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def start(self, kind="plane_stress"):
        self.w.select(self.base)
        self.w.command(kind)
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        return self.w.editor

    def test_static_overlay_refine_invalid_cancel(self):
        w = self.w
        previous = w.view.overlay
        before = self.d.state(), self.d.depth
        p = self.start()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIs(w.view.overlay, p.overlay)
        p.set_value("fixture", "Guided")
        p.set_value("fx", 100)
        p.set_value("fy", 0)
        self.assertAlmostEqual(p.result.loaded_u[0], 100 * 60 / (70000 * 2 * 20), 9)
        p.field_choice.setCurrentIndex(p.field_choice.findData("von Mises"))
        self.assertEqual(p.field_data()[1], "MPa")
        self.assertAlmostEqual(p.field_data()[0].max(), 2.5, 8)
        mouse = w.view.project(p.prepared.position(11, 6)).toPoint()
        QTest.mouseMove(w.view, mouse)
        self.app.processEvents()
        self.assertEqual(p.overlay.probe, 4 + 24 * 2)
        p.deformed.setChecked(True)
        self.assertFalse(w.view.grab().isNull())
        self.click(p.refine_button)
        self.assertTrue(p.refinement)
        self.assertIn("48 × 16", p.notes.text())
        p.set_value("poisson", 0.5)
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(p.mesh)
        self.click(p.cancel)
        self.assertIs(w.view.overlay, previous)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_save_rename_reuse_static_for_layout_and_remove(self):
        d = self.d
        p = self.start()
        p.set_value("name", "Down")
        p.set_value("fy", -20)
        p.set_value("load_start", 0.25)
        p.set_value("load_end", 0.75)
        self.click(p.apply)
        self.click(p.ok)
        p = self.start()
        self.assertEqual(p.saved.currentData(), "Down")
        p.set_value("name", "Short load")
        self.click(p.ok)
        p = self.start("material_layout")
        self.assertEqual(p.saved.currentData(), "Short load")
        self.assertAlmostEqual(p.prepared.case.start, 0.25)
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(p.original)
        self.click(p.solve_button)
        self.assertLess(p.result.compliance, p.layout_result.history[0])
        self.click(p.ok)
        self.assertEqual(len(d.design["root"]["studies2d"]), 2)
        p = self.start()
        p.set_value("remove", True)
        self.click(p.ok)
        self.assertEqual([r["mode"] for r in d.design["root"]["studies2d"]], ["material_layout"])
        d.undo()
        self.assertEqual(len(d.design["root"]["studies2d"]), 2)

    def test_protect_cell_snapshot_undo_and_cutoff_failure(self):
        d, w = self.d, self.w
        before = d.state(), d.depth
        p = self.start("material_layout")
        self.click(p.protect)
        mouse = w.view.project(p.prepared.position(11, 6)).toPoint()
        QTest.mouseClick(w.view, Qt.LeftButton, pos=mouse)
        self.app.processEvents()
        self.assertEqual(p.pins, {(4, 2)})
        p.set_value("rows", 12)
        self.assertIn("Clear added", p.feedback.text())
        p.set_value("rows", 8)
        self.click(p.solve_button)
        self.assertAlmostEqual(p.layout_result.densities[52], 1)
        self.click(p.clear_pins)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.solve_button)
        p.set_value("threshold", 0.55)
        p.set_value("snapshot", True)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Disconnected", p.feedback.text())
        p.set_value("threshold", 0.35)
        self.assertAlmostEqual(p.layout_result.densities.mean(), 0.5)
        self.assertIn("binary compliance", p.notes.text())
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.ok)
        self.assertEqual(len(d.active.outputs), 2)
        self.assertIn(self.base, d.active.outputs)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
