from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from core.model import Document
from lightweight import reader, writer
from tests.mate_options.test_values import Panel
from .test_binary import fixture


class GLB(Panel):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name, "Review.glb")
        self.d = Document()
        self.addCleanup(self.d.close)
        self.a, self.b, self.c, self.g = fixture(self.d)
        self.show(self.d)

    def test_export_selected_branch_cancel_and_save_checked_copy(self):
        old = self.d.state(), self.d.depth
        p = self.panel("export_glb", self.a, scope=self.a)
        self.click(p.review)
        self.assertIn("2 placements", p.feedback.text())
        with patch("ui.commands.applications.lightweight_tasks.QFileDialog.getSaveFileName", return_value=("", "")):
            self.click(p.ok)
        self.assertFalse(self.path.exists())
        p.set_value("deflection", "-1 mm")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("deflection", "0.1 mm")
        with patch(
            "ui.commands.applications.lightweight_tasks.QFileDialog.getSaveFileName", return_value=(str(self.path), "")
        ):
            self.click(p.ok)
        report = reader.read(self.path).report
        self.assertEqual((report.nodes, report.uses, report.meshes), (3, 2, 1))
        self.assertEqual((self.d.state(), self.d.depth), old)

    def test_preview_import_cancel_and_commit_undo(self):
        d = self.d
        old = d.state(), d.depth
        writer.export(d, self.path, self.a)
        p = self.panel("import_glb")
        self.assertFalse(p.ok.isEnabled())
        with patch(
            "ui.commands.applications.lightweight_tasks.QFileDialog.getOpenFileName", return_value=(str(self.path), "")
        ):
            self.click(p.browse)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.change.model.occurrences), 9)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), old)
        p = self.panel("import_glb")
        p.load(self.path)
        p.set_value("x", "4 cm")
        created = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.active.poses[created].o, (40, 0, 0))
        self.assertEqual(len(d.model.occurrences), 9)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth), old)
