"""Clearance task interactions in the native shared window."""

from pathlib import Path
import csv
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from assembly.kinematics import studies
from core.frames import ABS
from core.guide import guide
from core.model import Document
from ui.commands.applications.study_tasks import StudyTask
from ui.window import Window


class StudyPanelChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window(guide())
        self.addCleanup(self.cleanup)
        self.w.show()
        self.app.processEvents()

    def cleanup(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self):
        self.w.command("clearance_studies")
        self.app.processEvents()
        self.assertIsInstance(self.w.editor, StudyTask, self.w.prompt.text())
        return self.w.editor

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_preview_run_cancel_and_native_view_bookmark(self):
        w = self.w
        d = w.doc
        paths = list(studies.options(d))
        before = d.state()
        depth = d.depth
        e = self.panel()
        self.assertEqual(e.table.rowCount(), 10)
        e.table.item(0, 0).setCheckState(Qt.Checked)
        self.assertIn("1 excluded", e.summary.text())
        e.set_value("tolerance", "5 mm")
        self.click(e.run)
        self.assertTrue(e.current, e.feedback.text())
        self.assertIn("9 tested", e.summary.text())
        self.assertEqual(d.state(), before)
        e.filter.setCurrentText("Below tolerance")
        self.assertEqual(e.table.rowCount(), 2)
        e.table.setCurrentCell(0, 1)
        self.assertEqual(len(e.connector.points), 2)
        self.assertIn("4 mm gap", e.detail.text())
        self.assertEqual(
            len(
                [
                    i
                    for i in w.view.scene.items
                    if i.color in ((0.05, 0.62, 0.64), (0.97, 0.51, 0.17))
                ]
            ),
            2,
        )
        self.click(e.cancel)
        self.assertEqual(d.state(), before)
        self.assertEqual(d.depth, depth)
        self.assertIsNone(w.view.overlay)

        e = self.panel()
        e.set_value("name", "Fit check")
        self.click(e.run)
        e.filter.setCurrentText("Clearance")
        e.table.setCurrentCell(0, 1)
        self.assertEqual(e.selected_pair, (paths[1], paths[2]))
        w.view.camera = ABS
        w.view.scale = 3.5
        self.click(e.bookmark)
        self.click(e.ok)
        self.assertEqual(d.depth, depth + 1)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Reviews.FCStd")
            d.save(path)
            w.replace(Document.open(path))
            w.switch_work(paths[-1].rpartition("/")[0])
            e = self.panel()
            self.assertTrue(e.current)
            self.click(e.restore)
            self.assertEqual(e.filter.currentText(), "Clearance")
            self.assertEqual(e.selected_pair, (paths[1], paths[2]))
            self.assertAlmostEqual(w.view.scale, 3.5)
            self.assertAlmostEqual(w.view.camera.x[1], -1)
            csv = Path(folder, "Checks.csv")
            with patch(
                "ui.commands.applications.study_tasks.QFileDialog.getSaveFileName", return_value=(str(csv), "CSV")
            ):
                self.click(e.export)
            self.assertEqual(len(csv.read_text(encoding="utf-8-sig").splitlines()), 11)

    def test_navigator_pick_apply_rename_stale_switch_and_delete(self):
        w = self.w
        d = w.doc
        paths = list(studies.options(d))
        e = self.panel()
        e.choose(False)
        self.assertFalse(e.run.isEnabled())
        parent = paths[-1].rpartition("/")[0]
        w.select_occurrence(parent)
        self.assertEqual(e.record["paths"], paths[-2:])
        e.set_value("name", "Stops")
        self.click(e.run)
        self.click(e.apply)
        first = studies.records(d)[0]
        self.assertEqual(first["result"]["counts"]["tested"], 1)
        e.set_value("name", "Stops only")
        self.click(e.apply)
        self.assertEqual(studies.records(d)[0]["result"], first["result"])
        e.set_value("study", "")
        e.set_value("name", "Pins and stops")
        e.items[paths[0]].setCheckState(Qt.Unchecked)
        self.click(e.run)
        self.click(e.apply)
        second = studies.records(d)[1]
        self.assertEqual(second["result"]["counts"]["tested"], 6)
        e.set_value("study", first["id"])
        self.assertEqual(e.value("name"), "Stops only")
        self.assertEqual(e.table.rowCount(), 1)
        e.set_value("tolerance", "-1")
        self.assertFalse(e.ok.isEnabled())
        e.set_value("tolerance", "57 mm")
        self.assertIn("Stale", e.feedback.text())
        self.assertFalse(e.export.isEnabled())
        self.click(e.run)
        self.assertEqual(e.pending["counts"]["below"], 1)
        self.click(e.apply)
        e.set_value("delete", True)
        self.assertFalse(e.run.isEnabled())
        self.click(e.ok)
        self.assertEqual(studies.records(d), [second])
        w.command("undo")
        self.assertEqual(len(studies.records(d)), 2)

    def test_clear_review_flags_repaint_no_recompute_undo_and_reopen(self):
        w = self.w
        panel = self.panel()
        panel.table.item(0, 0).setCheckState(Qt.Checked)
        self.click(panel.run)
        panel.table.setCurrentCell(0, 1)
        self.assertFalse(panel.flag.isEnabled())
        self.assertFalse(panel.redraw.isEnabled())
        with self.assertRaisesRegex(ValueError, "tested"):
            studies.mark(w.doc, panel.record, panel.selected_pair)
        panel.table.setCurrentCell(1, 1)
        self.click(panel.bookmark)
        self.click(panel.flag)
        self.assertEqual(panel.flag.text(), "Unmark")
        self.assertIn("Reviewed 1/9", panel.summary.text())
        before, camera = w.doc.state(), w.view.camera
        panel.connector.points = []
        w.view.scene.set_items([])
        with patch("assembly.kinematics.studies.measure", side_effect=AssertionError("unexpected rerun")):
            self.click(panel.redraw)
            self.assertEqual(w.view.camera, camera)
            self.assertTrue(w.view.scene.items)
            self.assertEqual(len(panel.connector.points), 2)
            self.assertEqual(w.doc.state(), before)
        panel.filter.setCurrentText("Unreviewed")
        self.assertEqual(panel.table.rowCount(), 8)
        panel.filter.setCurrentText("Reviewed")
        self.assertEqual(panel.table.rowCount(), 1)
        panel.table.setCurrentCell(0, 1)
        self.click(panel.bookmark)
        self.click(panel.ok)
        saved = studies.records(w.doc)[0]
        with TemporaryDirectory() as temp:
            path = Path(temp, "Flags.FCStd")
            w.doc.save(path)
            w.replace(Document.open(path))
            self.assertEqual(studies.records(w.doc), [saved])
            out = studies.export_csv(w.doc, saved, Path(temp, "Flags.csv"))
            with out.open(encoding="utf-8-sig", newline="") as f:
                flags = [item["Reviewed"] for item in csv.DictReader(f)]
            self.assertEqual(flags, ["", "Yes", *(["No"] * 8)])
            panel = self.panel()
            self.click(panel.reset)
            self.click(panel.restore)
            self.assertEqual(list(panel.selected_pair), saved["review"]["pair"])
            self.click(panel.cancel)
            self.assertEqual(studies.records(w.doc), [saved])
            panel = self.panel()
            self.click(panel.reset)
            self.click(panel.ok)
            self.assertEqual(studies.records(w.doc), [studies.reset_flags(saved)])
            w.doc.undo()
            self.assertEqual(studies.records(w.doc), [saved])

    def test_flags_cleared_on_changed_inputs_after_run(self):
        panel = self.panel()
        self.click(panel.run)
        panel.table.setCurrentCell(2, 1)
        self.click(panel.flag)
        self.click(panel.run)
        self.assertEqual(len(panel.reviewed), 1)
        panel.set_value("tolerance", "4.5 mm")
        self.assertFalse(panel.flag.isEnabled())
        self.assertFalse(panel.redraw.isEnabled())
        with self.assertRaisesRegex(ValueError, "Run"):
            studies.mark(self.w.doc, panel.record, panel.selected_pair)
        self.click(panel.run)
        self.assertEqual(panel.reviewed, [])
        self.assertEqual(panel.pending["counts"]["below"], 2)

    def test_overlap_filter_reports_volume_and_excludes_one_pair(self):
        w = self.w
        d = w.doc
        parent, _, child = list(studies.options(d))[-1].rpartition("/")
        w.switch_work(parent)
        d.commit(actions.fix(d, child, False))
        goal = actions.displacement(d.active.poses[child], (0, 80, 0), (0, 0, 0))
        d.commit(actions.move(d, child, goal))
        w.sync()
        panel = self.panel()
        self.click(panel.run)
        panel.filter.setCurrentText("Penetration")
        self.assertEqual(panel.table.rowCount(), 1)
        self.assertEqual(panel.table.item(0, 3).text(), "2996.6 mm³")
        panel.table.item(0, 0).setCheckState(Qt.Checked)
        self.assertIn("Stale", panel.feedback.text())
        self.click(panel.run)
        self.assertEqual(panel.pending["counts"]["penetration"], 0)
        self.assertEqual(panel.pending["counts"]["excluded"], 1)
