"""User-facing constrained moves, label overlays and local work contexts."""

from math import pi
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from assembly.components import representation
from assembly import review
from core.frames import ABS
from core.model import Document
from core.organize import remove
from ui.commands.review.display_tasks import snapshot
from ui.commands.review.review_tasks import ReviewTask
from ui.window import Window
from .test_review import boxes


class ReviewPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.a, self.b, self.c = boxes(self.d)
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

    def move_task(self):
        self.w.select(self.b)
        self.w.command("move_component")
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        return self.w.editor

    def test_drag_origin_projected_onto_free_plane_and_cancel(self):
        w, d = self.w, self.d
        d.commit(actions.constrain(d, "Planar", self.b, self.a, "ABS.XY", "ABS.XY", name="Rail"))
        w.sync()
        before = d.state()
        w.view.orient(ABS.offset((0, 0, 0), (pi / 2, 0, 0)))
        panel = self.move_task()
        panel.set_value("follow_mates", True)
        panel.placement.snap.setChecked(False)
        self.app.processEvents()
        view = w.view
        start = view.triad.grips["origin"].toPoint()
        end = start + QPoint(56, -28)
        QTest.mousePress(view, Qt.LeftButton, pos=start)
        QTest.mouseMove(view, end)
        QTest.mouseRelease(view, Qt.LeftButton, pos=end)
        self.app.processEvents()
        self.assertIsNotNone(panel.change, panel.feedback.text())
        self.assertIn("Following Rail", panel.feedback.text())
        moved = panel.change.model.world[self.b]
        self.assertAlmostEqual(moved.o[0], 20 + 56 / view.scale)
        self.assertAlmostEqual(moved.o[2], 0)
        self.assertEqual(d.state(), before)
        panel.cancel.click()
        self.assertEqual(d.state(), before)
        self.assertIsNone(view.triad)

    def test_contact_limit_and_report_are_opt_in(self):
        before = self.d.state()
        panel = self.move_task()
        panel.set_value("x", -15)
        self.assertTrue(panel.ok.isEnabled())
        panel.set_value("contact_rule", "Report")
        self.assertTrue(panel.ok.isEnabled())
        self.assertIn("500 mm³ overlap", panel.feedback.text())
        panel.set_value("contact_rule", "Enforce")
        self.assertFalse(panel.ok.isEnabled())
        self.assertIn("Position blocked", panel.feedback.text())
        panel.set_value("x", -10)
        self.assertTrue(panel.ok.isEnabled())
        panel.set_value("minimum", "1 mm")
        self.assertFalse(panel.ok.isEnabled())
        self.assertEqual(self.d.state(), before)
        panel.set_value("x", -9)
        self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
        panel.ok.click()
        self.assertEqual(self.d.model.world[self.b].o, (11, 0, 0))
        self.d.undo()
        self.assertEqual(self.d.state(), before)

    def test_context_scope_labels_and_study_keep_camera_and_document(self):
        w, d = self.w, self.d
        paths = [self.a, self.b]
        d.commit(representation.work_context(d, "Check", paths, snapshot(w)))
        d.commit(representation.work_context(d, action="All"))
        w.sync()
        w.view.fit()
        before, depth = d.state(), d.depth
        w.command("component_labels")
        self.app.processEvents()
        panel = w.editor
        self.assertIsInstance(panel, ReviewTask, w.prompt.text())
        self.assertEqual(set(panel.texts), {self.a, self.b, self.c})
        self.assertTrue(panel.labels.drawn)
        self.assertEqual(panel.texts[self.a], "Base")
        panel.use_context.click()
        self.assertEqual(set(panel.texts), set(paths))
        panel.set_value("display", "Part")
        self.assertEqual(set(panel.texts.values()), {"Cube"})
        panel.set_value("display", "Number")
        w.select_occurrence(self.c)
        self.assertEqual(panel.texts[self.c], "3")
        self.assertEqual(panel.focus_path(), self.c)
        panel.cancel.click()
        self.assertIsNone(w.view.overlay)
        camera = w.view.camera
        w.command("clearance_studies")
        panel = w.editor
        panel.use_context.click()
        self.assertEqual(panel.record["paths"], paths)
        panel.run.click()
        self.assertEqual(panel.table.rowCount(), 1)
        self.assertEqual(w.view.camera, camera)
        panel.cancel.click()
        self.assertEqual((d.state(), d.depth), (before, depth))
        d.commit(remove(d, self.b))
        with self.assertRaisesRegex(ValueError, "Missing"):
            review.context_paths(d.model, "Check")
