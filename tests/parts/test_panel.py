"""Exercise the shared assembly route and actual Qt controls."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.components.parts_library import preset
from assembly.components.parts_placement import place
from core.model import Document
from ui.window import Window


class PanelTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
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

    def panel(self, kind):
        self.w.command(kind)
        self.app.processEvents()
        panel = self.w.editor
        self.assertIsNotNone(panel, self.w.prompt.text())
        self.assertEqual(panel.kind, kind)
        return panel

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_t007_apply_reuse_cancel_and_quantity(self):
        d = self.d
        before = d.state()
        e = self.panel("parts_library")
        self.assertEqual(e.value("family"), "hex_bolt")
        self.assertEqual(d.state(), before)
        e.set_value("quantity", 2)
        e.set_value("pitch", "1 in")
        e.set_value("rz", 90)
        e.set_value("diameter", "45 mm")
        self.assertFalse(e.apply.isEnabled())
        self.assertEqual(d.state(), before)
        e.set_value("diameter", "6 mm")
        self.click(e.apply)
        self.assertEqual(len(d.design), 2)
        first, second = tuple(d.active.poses)
        self.assertAlmostEqual(d.active.poses[second].o[1], 25.4)
        self.assertEqual(d.model.owners[first], d.model.owners[second])
        accepted = d.state()
        e.set_value("x", 50)
        self.assertIn("Reuse", e.feedback.text())
        self.click(e.cancel)
        self.assertEqual(d.state(), accepted)
        e = self.panel("parts_library")
        e.set_value("x", 60)
        self.click(e.ok)
        self.assertEqual(len(d.model.uses(d.model.owners[first])), 3)
        d.undo()
        self.assertEqual(d.state(), accepted)

    def test_a033_table_edits_repeated_definition_and_creates_unplaced_variant(self):
        d = self.d
        e = self.panel("parts_library")
        e.set_value("family", "round")
        e.set_value("quantity", 2)
        self.click(e.ok)
        initial = d.state()
        e = self.panel("part_family")
        self.assertEqual(e.value("family"), "round")
        self.assertEqual(e.grid.rowCount(), 1)
        e.grid.item(0, 2).setText("105 mm")
        self.assertEqual(len(e.uses.toPlainText().splitlines()), 2)
        self.assertEqual(len(e.path_colors), 2)
        e.set_value("sample", 0)
        e.add_row()
        e.grid.item(1, 0).setText("Short bar")
        e.grid.item(1, 1).setText("12 deg")
        self.assertFalse(e.ok.isEnabled())
        self.assertEqual(d.state(), initial)
        e.grid.item(1, 1).setText("8 mm")
        self.click(e.apply)
        self.assertTrue(e.fields["family"].isEnabled())
        self.assertEqual(e.grid.rowCount(), 2)
        self.click(e.ok)
        short = next(k for k, p in d.design.items() if p["name"] == "Short bar")
        self.assertEqual(d.model.uses(short), [])
        e = self.panel("parts_library")
        self.assertTrue(e.set_value("definition", short))
        self.assertFalse(e.fields["family"].isVisible())
        e.set_value("x", 30)
        self.click(e.ok)
        self.assertEqual(len(d.model.uses(short)), 1)
        d.undo()
        d.undo()
        self.assertEqual(d.state(), initial)

    def test_a028_a029_place_on_a_face_and_replace_the_proxy(self):
        d = self.d
        e = self.panel("parts_library")
        e.set_value("family", "rectangular")
        self.click(e.ok)
        (stock,) = tuple(d.active.poses)
        pid = d.model.owners[stock]
        (feature,) = d.model.parts[pid].outputs
        shape = d.model.parts[pid].shapes[feature]
        top = next(i for i, f in enumerate(shape.Faces, 1) if f.normalAt(0, 0).z > 0.99)
        e = self.panel("shape_component")
        self.assertTrue(e.set_value("family", "round_proxy"))
        self.w.select(f"{stock}@{feature}:Face{top}")
        e.set_value("z", "3 mm")
        self.click(e.ok)
        proxy = next(k for k in d.active.poses if k != stock)
        self.assertEqual(d.active.poses[proxy].o, (40, 20, 13))
        prior = d.state()
        e = self.panel("placeholder_component")
        e.set_value("definition", pid)
        self.click(e.ok)
        self.assertEqual(d.model.owners[proxy], pid)
        self.assertEqual(d.active.poses[proxy].o, (40, 20, 13))
        d.undo()
        self.assertEqual(d.state(), prior)

    def test_a001_native_file_staging_apply_and_reuse(self):
        d = self.d
        source = Document()
        self.addCleanup(source.close)
        source.commit(place(source, kind="washer", forms=preset("washer"), quantity=2))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Rings.FCStd"
            source.save(path)
            before = d.state()
            e = self.panel("insert_product")
            self.assertFalse(e.ok.isEnabled())
            with patch("ui.commands.assembly.parts_tasks.QFileDialog.getOpenFileName", return_value=(str(path), "")):
                e.browse()
            e.set_value("quantity", 2)
            e.set_value("pitch", 100)
            self.assertEqual(d.state(), before)
            self.click(e.apply)
            pid = e.value("definition")
            self.assertEqual(len(d.model.uses(pid)), 2)
            e.set_value("y", 40)
            self.click(e.ok)
            self.assertEqual(len(d.model.uses(pid)), 4)
            self.assertEqual(len(d.design), 3)
