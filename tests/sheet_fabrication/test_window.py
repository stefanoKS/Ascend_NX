"""Integrated flange selection, seam edit and detail preview."""

from math import pi
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ui.window import Window


class SheetWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.resize(1560, 860)
        self.w.show()
        self.app.processEvents()
        self.d = self.w.doc
        self.w.command("sheet_tab")
        self.tab = self.accept()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def accept(self):
        t = self.w.editor
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        QTest.mouseClick(t.ok, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        return uid

    def test_pick_three_edges_and_change_only_one_corner(self):
        before = self.d.state()
        self.w.search("Multi-edge Flange")
        self.app.processEvents()
        t = self.w.editor
        self.assertEqual(t.value("target"), self.tab)
        side = t.fields["sides"].controls["Left"]
        QTest.mouseClick(side, Qt.MouseButton.LeftButton, pos=QPoint(7, 10))
        self.assertIn("3 bends", t.feedback.text())
        self.assertTrue(t.set_value("notch", "Circular"))
        self.assertTrue(t.fields["size"].isVisible())
        self.assertEqual(self.d.state(), before)
        walls = self.accept()
        self.assertEqual(len(self.d.active.sheets[walls].corner_stats), 2)
        s = self.d.active.shapes[walls]
        faces = enumerate(s.Faces, 1)
        left = next(i for i, f in faces if abs(f.CenterOfMass.x + 3.5) < 1e-7)
        back = next(i for i, f in enumerate(s.Faces, 1) if abs(f.CenterOfMass.y - 43.5) < 1e-7)
        self.w.search("Closed Corner")
        t = self.w.editor
        self.w.select(f"{walls}:Face{left}")
        self.w.select(f"{walls}:Face{back}")
        self.assertEqual(t.value("corner"), "Back / Left")
        t.set_value("treatment", "Overlap first")
        t.set_value("seam", "0.8 mm")
        self.assertIn("Wall gap 0.8 mm", t.summary.text())
        self.assertIn("Wall gap 0.5 mm", t.summary.text())
        changed = self.accept()
        committed = self.d.state()
        self.w.select(changed)
        self.w.command("edit")
        edit = self.w.editor
        self.assertEqual(edit.uid, changed)
        edit.set_value("seam", -1)
        self.assertFalse(edit.ok.isEnabled())
        self.w.cancel()
        self.assertEqual(committed, self.d.state())
        self.w.command("undo")
        self.w.command("undo")
        self.assertEqual(before, self.d.state())

    def test_seam_rip_and_slot_array_preview_in_flat_pattern(self):
        self.w.command("sheet_multi_flange")
        walls = self.accept()
        self.w.select(walls)
        self.w.command("sheet_rip")
        t = self.w.editor
        t.set_value("rip_mode", "Seam")
        t.set_value("end", "Finish")
        t.set_value("gap", 1.25)
        self.assertIn("Wall gap 1.25", t.summary.text())
        gap = self.accept()
        self.w.select(gap)
        self.w.command("sheet_unbend")
        flat = self.accept()
        self.w.select(flat)
        self.w.command("sheet_cutout")
        t = self.w.editor
        before = self.d.state()
        t.set_value("panel", "Right 1")
        t.set_value("kind", "Slot")
        t.set_value("height", 10)
        t.set_value("width", 4)
        t.set_value("rotation", 15)
        t.set_value("rows", 2)
        self.assertFalse(t.fields["pitch_y"].isHidden())
        self.assertTrue(t.fields["pitch_x"].isHidden())
        t.set_value("pitch_y", 3)
        self.assertFalse(t.ok.isEnabled())
        t.set_value("pitch_y", 14)
        self.assertEqual(before, self.d.state())
        slots = self.accept()
        self.w.select(slots)
        self.w.command("sheet_rebend")
        folded = self.accept()
        delta = self.d.active.shapes[gap].Volume - self.d.active.shapes[folded].Volume
        self.assertAlmostEqual(delta, 2 * 1.5 * (24 + 4 * pi), places=5)
