"""Exercise all seven command routes and their preview transactions."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from modules.commands import instances
from ui.window import Window


class ModulePanels(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.blank = self.d.create("cylinder", "Blank", diameter=12, height=16)
        self.bore = self.d.create(
            "hole",
            "Bore",
            plane=self.blank + ".Top",
            x=0,
            y=0,
            target=self.blank,
            diameter=5,
            through=True,
        )
        self.w = Window(self.d)
        self.addCleanup(self.close)
        self.w.show()
        self.app.processEvents()

    def close(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, kind, selected=""):
        self.w.select(selected)
        self.w.command(kind)
        self.app.processEvents()
        task = self.w.editor
        self.assertIsNotNone(task, self.w.prompt.text())
        self.assertEqual(task.kind, kind)
        return task

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def test_publish_insert_rebind_rename_and_reset(self):
        d = self.d
        task = self.panel("publish_module", self.bore)
        task.set_value("first", self.blank)
        task.set_value("last", self.bore)
        task.set_value("name", "Spool")
        slot = task.slots.index((self.bore, "diameter"))
        task.grid.item(slot, 0).setCheckState(Qt.Checked)
        task.grid.item(slot, 1).setText("ID")
        task.results.item(1, 1).setText("Liner")
        self.click(task.ok)
        old = d.state()
        task = self.panel("insert_module")
        self.assertFalse(task.apply.isEnabled())
        self.assertTrue(task.set_value("ref_0", "ABS.YZ"))
        task.set_value("input_0", "6 mm")
        self.click(task.apply)
        self.assertNotEqual(d.state(), old)
        task.set_value("input_0", "15 mm")
        self.assertFalse(task.ok.isEnabled())
        self.click(task.cancel)
        (entry,) = dict(instances(d))
        self.assertAlmostEqual(d.active.shapes[entry].BoundBox.XLength, 16)
        initial = d.active.shapes[entry].Volume
        self.assertEqual(d.design[d.target]["interfaces"][0]["name"], "Spool 1 · Liner")
        task = self.panel("module_inputs", entry)
        self.assertEqual(task.value("input_0"), "6 mm")
        task.set_value("input_0", "8 mm")
        self.click(task.ok)
        self.assertLess(d.active.shapes[entry].Volume, initial)
        task = self.panel("module_outputs", entry)
        task.set_value("name", "Named result")
        self.click(task.ok)
        self.assertEqual(d.design[d.target]["interfaces"][0]["name"], "Named result")
        task = self.panel("update_modules", entry)
        task.set_value("action", "Reset overrides")
        self.click(task.ok)
        self.assertGreater(d.active.shapes[entry].Volume, initial)
        d.undo()
        self.assertLess(d.active.shapes[entry].Volume, initial)

    def test_portable_template_save_load_and_cancel(self):
        d = self.d
        old = d.state()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "blank.json"
            task = self.panel("feature_template", self.blank)
            slot = task.slots.index((self.blank, "height"))
            task.grid.item(slot, 0).setCheckState(Qt.Checked)
            with patch("ui.commands.applications.module_tasks.QFileDialog.getSaveFileName", return_value=(str(path), "")):
                task.save_file()
            self.assertTrue(path.exists())
            self.click(task.cancel)
            self.assertEqual(d.state(), old)
            task = self.panel("feature_template", self.bore)
            with patch("ui.commands.applications.module_tasks.QFileDialog.getOpenFileName", return_value=(str(path), "")):
                task.load_file()
            task.set_value("ref_0", "ABS.ZX")
            task.set_value("input_0", "60 mm")
            self.assertFalse(task.ok.isEnabled())
            task.set_value("input_0", "18 mm")
            self.click(task.ok)
            fid = d.design[d.target]["features"][-1]["id"]
            self.assertAlmostEqual(d.active.shapes[fid].BoundBox.YLength, 18)
            d.undo()
            self.assertEqual(d.state(), old)

    def test_procedural_preview_and_single_transaction(self):
        d = self.d
        old = d.state()
        task = self.panel("algorithmic_modeling")
        task.set_value("name", "Rail")
        task.set_value("count", 3)
        task.set_value("diameter", "31 mm")
        self.assertFalse(task.ok.isEnabled())
        task.set_value("diameter", "7 mm")
        self.assertEqual(d.state(), old)
        self.click(task.ok)
        self.assertEqual(len(d.meta["parameters"]), 5)
        self.assertEqual(len(d.design[d.target]["features"]), 6)
        d.undo()
        self.assertEqual(d.state(), old)
