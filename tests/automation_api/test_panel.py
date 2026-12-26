from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from ui.window import Window


class AutomationPanels(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window(Document())
        self.addCleanup(self.close)
        self.w.show()
        self.app.processEvents()

    def close(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, key):
        self.w.command(key)
        self.app.processEvents()
        task = self.w.editor
        self.assertIsNotNone(task, self.w.prompt.text())
        self.assertEqual(task.kind, key)
        return task

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text() if self.w.editor else "")
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def test_start_finish_replay_accept_and_cancel(self):
        w = self.w
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "features.json"
            w.command("record_commands")
            self.app.processEvents()
            self.assertTrue(w.record_marker.isVisible())
            w.doc.parameter("Size", "length", 20)
            e = self.panel("block")
            e.set_value("width", "Size")
            self.click(e.ok)
            task = self.panel("stop_recording")
            with patch(
                "ui.commands.applications.automation_tasks.QFileDialog.getSaveFileName", return_value=(str(path), "")
            ):
                self.click(task.save_button)
            self.assertIsNone(w.recording)
            self.assertTrue(path.exists())
            w.replace(Document())
            host = w.doc
            initial = host.state()
            task = self.panel("replay_commands")
            task.load_file(path)
            self.assertTrue(task.set_value("parameter_0", "40 mm"))
            self.assertTrue(task.set_value("reference_0", "ABS.YZ"))
            self.assertEqual(host.state(), initial)
            self.click(task.cancel)
            self.assertEqual(host.state(), initial)
            task = self.panel("replay_commands")
            task.load_file(path)
            task.set_value("parameter_0", "25 mm")
            task.set_value("reference_0", "ABS.YZ")
            self.click(task.ok)
            (fid,) = host.active.outputs
            self.assertAlmostEqual(host.active.shapes[fid].BoundBox.ZLength, 25)
            host.undo()
            self.assertEqual(host.state(), initial)

    def test_timeline_timer_pause_resume_cancel_never_mutates(self):
        d = self.w.doc
        blank = d.create("block", "Plate", width=20, length=30, height=7)
        bore = d.create(
            "hole", "Bore", x=10, y=10, diameter=5, target=blank, plane=blank + ".Top", through=True
        )
        pin = d.create("cylinder", "Pin", x=40, diameter=4, height=9)
        self.w.sync()
        before = d.state(), d.depth, d.revision
        task = self.panel("replay_history")
        self.assertFalse(self.w.scene_ids)
        task.interval.setValue(10000)
        self.click(task.play)
        task.advance()
        self.assertEqual(set(self.w.scene_ids), {blank})
        self.click(task.play)
        self.assertFalse(task.timer.isActive())
        task.advance()
        self.assertEqual(set(self.w.scene_ids), {blank})
        self.click(task.play)
        task.advance()
        self.assertEqual(set(self.w.scene_ids), {bore})
        task.advance()
        self.assertEqual(set(self.w.scene_ids), {bore, pin})
        self.assertFalse(task.timer.isActive())
        task.step(-2)
        self.click(task.cancel)
        self.assertEqual(set(self.w.scene_ids), {bore, pin})
        self.assertEqual((d.state(), d.depth, d.revision), before)

    def test_validate_folder_one_file_per_event_and_stop(self):
        d = self.w.doc
        d.create("sphere", "Ball", diameter=15)
        with TemporaryDirectory() as tmp:
            d.save(Path(tmp) / "good.FCStd")
            (Path(tmp) / "bad.stp").write_bytes(b"invalid")
            expected = d.state(), d.depth
            task = self.panel("batch_validate")
            task.folder.setText(tmp)
            task.begin()
            task.next_file()
            task.halt()
            self.assertEqual(len(task.results), 1)
            self.assertFalse(task.timer.isActive())
            task.begin()
            for _ in range(3):
                task.next_file()
            self.assertIn("1 failed", task.feedback.text())
            self.assertIn("1 passed", task.feedback.text())
            self.assertEqual((d.state(), d.depth), expected)
            self.click(task.cancel)

    def test_trusted_example_is_read_only_and_transactional(self):
        d = self.w.doc
        initial = d.state()
        task = self.panel("scripting_api")
        self.assertTrue(task.example.isReadOnly())
        task.set_value("width", "35 mm")
        self.assertEqual(initial, d.state())
        self.click(task.ok)
        (fid,) = d.active.outputs
        self.assertAlmostEqual(d.active.shapes[fid].Volume, 60 * 35 * 8)
        d.undo()
        self.assertEqual(initial, d.state())
