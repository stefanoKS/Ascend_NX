"""Exercise File/Assembly/Tools dispatch and previews without changing the original file."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from unittest import TestCase

from core.model import Document
from revisions import storage
from ui.window import Window
from .test_revisions import fixture


class RevisionsUI(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        d = self.d = Document()
        self.addCleanup(d.close)
        self.a, self.b, self.hole = fixture(d)
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / "History"
        self.w = Window(d)
        self.addCleanup(self.cleanup)
        self.w.show()
        self.app.processEvents()

    def cleanup(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def open(self):
        self.w.command("project_revisions")
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        return self.w.editor

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_capture_compare_restore_cancel_then_undo(self):
        d = self.d
        old = d.state(), d.depth
        p = self.open()
        with patch("ui.commands.applications.revision_tasks.QFileDialog.getExistingDirectory", return_value=""):
            self.click(p.capture)
        self.assertFalse(self.folder.exists())
        p.use_folder(self.folder)
        p.title.setText("Baseline")
        p.notes.setPlainText("Shared plate pair")
        self.click(p.capture)
        self.assertEqual((d.state(), d.depth), old)
        self.assertEqual(p.current().title, "Baseline")
        self.click(p.cancel)
        d.parameter("Depth", "length", "8 mm")
        self.w.sync()
        changed = d.state(), d.depth
        p = self.open()
        self.assertEqual(p.folder, self.folder)
        self.click(p.check)
        report = p.report
        self.assertTrue(report.isVisible())
        report.kind.setCurrentIndex(report.kind.findData("Geometry"))
        self.assertEqual(report.table.topLevelItemCount(), 2)
        report.query.setText("Plate")
        self.assertEqual(report.table.topLevelItemCount(), 2)
        report.query.setText("Missing")
        self.assertEqual(report.table.topLevelItemCount(), 0)
        report.close()
        p.set_value("mode", "Restore")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual((d.state(), d.depth), changed)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), changed)
        p = self.open()
        p.set_value("mode", "Restore")
        self.click(p.ok)
        self.assertEqual(d.state(), old[0])
        self.assertEqual(d.depth, changed[1] + 1)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth), changed)

    def test_select_compare_two_revisions_and_reuse(self):
        d = self.d
        a = storage.snapshot(d, self.folder, "A")
        d.parameter("Depth", "length", "7 mm")
        b = storage.snapshot(d, self.folder, "B", parent=a)
        d.parameter("Depth", "length", "9 mm")
        self.w.sync()
        p = self.open()
        p.use_folder(self.folder)
        self.assertEqual(p.current(), b)
        self.assertIn("Parent  ·  A", p.details.text())
        self.assertEqual(p.other.itemData(1), a.id)
        p.other.setCurrentIndex(1)
        self.click(p.check)
        report = p.report.report
        self.assertEqual((report.left, report.right), ("B", "A"))
        p.report.close()
        p.set_value("mode", "Reuse")
        p.set_value("x", "140 mm")
        self.assertTrue(p.change, p.feedback.text())
        copy = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.active.poses[copy].o, (140, 0, 0))
        self.assertEqual(len(d.model.occurrences), 5)
        self.w.command("undo")
        self.assertEqual(len(d.model.occurrences), 2)

    def test_changed_snapshot_between_preview_and_accept_is_rejected(self):
        d = self.d
        initial = storage.snapshot(d, self.folder, "Initial")
        d.parameter("Depth", "length", "5 mm")
        self.w.sync()
        before = d.state(), d.depth
        p = self.open()
        p.use_folder(self.folder)
        p.set_value("mode", "Restore")
        self.assertTrue(p.change, p.feedback.text())
        data = bytearray(initial.path.read_bytes())
        data[-20] ^= 1
        initial.path.write_bytes(data)
        self.click(p.ok)
        self.assertEqual((d.state(), d.depth), before)
        self.assertFalse(p.change)
        self.assertIn("changed", p.feedback.text())
