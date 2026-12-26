"""Transfer dialogs inside the same work part, including failed and canceled previews."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtWidgets import QApplication

from ui.window import Window


class TransferWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.window = Window()
        self.doc = self.window.doc
        self.box = self.doc.create("block", "Stock", length=40, width=30, height=10)
        self.circle = self.doc.create("curve_circle", "Boundary", radius=5)
        self.window.sync()

    def tearDown(self):
        if self.window.editor:
            self.window.cancel()
        self.doc.saved = self.doc.state()
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def command(self, kind, **values):
        self.window.command(kind)
        task = self.window.editor
        self.assertEqual(task.kind, kind)
        for key, value in values.items():
            task.set_value(key, value)
        task.refresh()
        return task

    def test_all_formats_preview_and_undo_conversion(self):
        original = self.doc.state()
        for fmt, target in (
            ("iges", self.box),
            ("dxf", self.circle),
            ("stl", self.box),
            ("3mf", self.box),
        ):
            with self.subTest(fmt=fmt):
                path = self.folder / ("Profile." + fmt)
                task = self.command("export_" + fmt, target=target, path=str(path))
                self.assertTrue(task.ok.isEnabled(), task.feedback.text())
                self.assertFalse(path.exists())
                self.window.confirm()
                self.assertTrue(path.is_file())
                self.assertEqual(original, self.doc.state())
                task = self.command("import_" + fmt, path=str(path))
                if fmt == "stl":
                    self.assertFalse(task.ok.isEnabled())
                    task.set_value("unit", "mm")
                if fmt == "iges":
                    self.assertEqual(task.report["boundary_edges"], 24)
                    task.set_value("join", True)
                    self.assertEqual(task.report["boundary_edges"], 0)
                self.assertTrue(task.ok.isEnabled(), task.feedback.text())
                self.assertEqual(original, self.doc.state())
                self.window.confirm()
                self.assertIsNone(self.window.editor)
                if fmt in ("stl", "3mf"):
                    mesh = next(iter(self.doc.active.facets))
                    conversion = self.command("convert_mesh", target=mesh)
                    self.assertTrue(conversion.ok.isEnabled(), conversion.feedback.text())
                    self.assertAlmostEqual(conversion.report["volume_mm3"], 12000)
                    self.window.confirm()
                    self.window.command("undo")
                    self.assertIn(mesh, self.doc.active.outputs)
                self.window.command("undo")
                self.assertEqual(original, self.doc.state())

    def test_cancel_overwrite_and_invalid_source_are_lossless(self):
        original = self.doc.state()
        path = self.folder / "existing.stl"
        path.write_bytes(b"untouched")
        task = self.command("export_stl", target=self.box, path=str(path))
        self.assertFalse(task.ok.isEnabled())
        task.set_value("replace", True)
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        scratch = task.staged
        self.assertTrue(scratch.is_file())
        self.window.cancel()
        self.assertFalse(scratch.exists())
        self.assertEqual(path.read_bytes(), b"untouched")
        task = self.command("import_stl", unit="mm", path=str(path))
        self.assertFalse(task.ok.isEnabled())
        self.window.cancel()
        self.assertEqual(self.doc.state(), original)
