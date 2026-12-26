"""Route commands in the shared view, including placement edits and cut layouts."""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from core.frames import ABS, Frame
from core.model import Document
from routing import report
from ui.commands.applications.routing_tasks import RouteTask
from ui.window import Window


class RoutePanels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.w = Window(self.d)
        self.addCleanup(self.cleanup)
        self.w.show()
        self.app.processEvents()

    def cleanup(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self, kind):
        self.w.command(kind)
        self.app.processEvents()
        self.assertIsInstance(self.w.editor, RouteTask, self.w.prompt.text())
        return self.w.editor

    def commit(self, task):
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        uid = task.change.uid
        QTest.mouseClick(task.ok, Qt.LeftButton)
        self.app.processEvents()
        self.assertIsNone(self.w.editor, self.w.prompt.text())
        return uid

    def test_bend_override_pick_and_stock_change_commit_edit_cancel_undo(self):
        d, w = self.d, self.w
        before = d.state()
        task = self.task("tube_route")
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        self.assertEqual(len(task.markers.points), 4)
        task.table.item(0, 4).setText("18 mm")
        task.set_value("minimum", 19)
        self.assertFalse(task.ok.isEnabled())
        self.assertIn("below", task.feedback.text())
        task.set_value("minimum", 10)
        task.set_value("stock", "16 × 2 mm")
        self.assertFalse(task.fields["wall"].isEnabled())
        self.assertEqual(task.run.diameter, 16)
        self.assertEqual(task.run.tightest, 18)
        uid = self.commit(task)
        self.assertIsNone(w.view.overlay)
        initial = d.active.shapes[uid].Volume
        w.select(uid)
        task = self.task("edit")
        self.assertEqual(task.uid, uid)
        self.assertEqual(task.table.item(0, 4).text(), "18 mm")
        task._rows([])
        w.view.orient(ABS)
        task.arm("plane")
        QTest.mouseClick(w.view, Qt.LeftButton, pos=w.view.project((60, 0, 0)).toPoint())
        self.assertEqual(task.table.rowCount(), 1)
        task.cancel.click()
        self.assertAlmostEqual(d.active.shapes[uid].Volume, initial)
        w.select(uid)
        task = self.task("edit")
        task._rows([])
        self.commit(task)
        self.assertNotAlmostEqual(d.active.shapes[uid].Volume, initial)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[uid].Volume, initial)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_assembly_port_pick_follows_motion_and_releases_removed_reference(self):
        d, w = self.d, self.w
        start = d.commit(actions.add_component(d, "Pump", fixed=True))
        end = d.commit(actions.add_component(d, "Valve", frame=Frame((80, 0, 0))))
        w.sync()
        before = d.state(), d.depth
        task = self.task("tube_route")
        task._rows([])
        task.arm("start_ref")
        w.select_occurrence(start)
        task.arm("end_ref")
        w.select_occurrence(end)
        self.assertEqual(task.value("end_ref"), end + "@ABS")
        self.assertEqual(task.run.length, 80)
        self.assertEqual((d.state(), d.depth), before)
        uid = self.commit(task)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertEqual(len(d.active.parents[uid]), 2)
        d.commit(actions.move(d, end, Frame((120, 0, 0))))
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.XMax, 120)
        w.sync()
        w.select(uid)
        task = self.task("edit")
        self.assertEqual(task.value("end_ref"), end + "@ABS")
        task.set_value("end_ref", "")
        task.set_value("end", [100, 0, 0])
        self.commit(task)
        self.assertEqual(len(d.design[d.target]["features"]), 2)
        self.assertEqual(len(d.active.parents[uid]), 1)
        d.commit(actions.move(d, end, Frame((200, 0, 0))))
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.XMax, 100)
        d.undo()
        d.undo()
        self.assertEqual(len(d.active.parents[uid]), 2)

    def test_bundle_geometry_report_and_cut_layout_leave_design_unchanged(self):
        d, w = self.d, self.w
        task = self.task("harness_route")
        task.set_value("name", "=Bundle")
        task.set_value("start_fitting", "Boot")
        task.set_value("reserve", "5 mm")
        uid = self.commit(task)
        self.assertEqual(len(d.active.shapes[uid].Solids), 5)
        before = d.state(), d.depth, w.view.camera, w.view.scale
        task = self.task("route_report")
        self.assertEqual(len(task.runs), 1)
        self.assertEqual(task.table.rowCount(), 10)
        task.set_value("layout", True)
        self.app.processEvents()
        self.assertEqual(len(task.cut_view.scene.items), 4)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Schedule.csv")
            with patch(
                "ui.commands.applications.routing_tasks.QFileDialog.getSaveFileName", return_value=(str(path), "CSV")
            ):
                task.export.click()
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]["Run"], "'=Bundle")
            self.assertEqual(len(rows), 10)
            self.assertEqual(len([r for r in rows if r["Item"] == "Bend"]), 2)
            self.assertAlmostEqual(
                float(rows[0]["Length (mm)"]), next(report.collect(d)).route.cuts[0]
            )
        task.cancel.click()
        self.assertEqual((d.state(), d.depth, w.view.camera, w.view.scale), before)
