"""Real commands, working geometry and viewport interactions."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ui.window import Window


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.v = self.w.view

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def start(self, op, **kwargs):
        self.w.command(op)
        task = self.w.editor
        for key, value in kwargs.items():
            self.assertTrue(task.set_value(key, value))
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        return task

    def display(self):
        self.w.resize(1560, 860)
        self.w.show()
        self.app.processEvents()
        self.v.fit()
        self.app.processEvents()

    def test_edit_cage_with_handle_commit_undo_and_cancel(self):
        before = self.d.state()
        t = self.start("subdivision_shape")
        self.display()
        cage = t.report["cage"].copy()
        pixel = self.v.project(tuple(cage[6].tolist())).toPoint()
        button, flags = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        QTest.mousePress(self.v, button, flags, pixel)
        self.assertIs(self.v.placing, t)
        dest = pixel + QPoint(9, 8)
        QTest.mouseMove(self.v, dest)
        QTest.mouseRelease(self.v, button, flags, dest)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        moved = t.report["cage"]
        self.assertTrue(np.allclose(moved[:6], cage[:6]))
        self.assertFalse(np.allclose(moved[6], cage[6]))
        self.assertEqual(self.v.project(tuple(moved[6].tolist())).toPoint(), dest)
        self.assertEqual(self.d.state(), before)
        uid = t.change.uid
        self.w.confirm()
        self.assertIsNone(self.v.overlay)
        self.assertIsNone(self.v.placing)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, t.report["volume"])
        current = self.d.state()
        self.w.select(uid)
        edit = self.start("edit")
        self.assertEqual(edit.uid, uid)
        self.assertTrue(np.allclose(edit.report["cage"], moved))
        edit.set_value("iterations", 0)
        self.assertFalse(edit.ok.isEnabled())
        self.w.cancel()
        self.assertEqual(current, self.d.state())
        self.w.command("undo")
        self.assertEqual(before, self.d.state())

    def test_order_independent_scan_fit_colors_hover_and_section(self):
        t = self.start("point_cloud")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Part.csv"
            pts = [[i, j, (i * i + j * j) * 0.02] for i in range(-3, 4) for j in range(-3, 4)]
            path.write_text("x,y,z\n" + "\n".join(",".join(map(str, p)) for p in pts))
            with patch(
                "ui.commands.applications.faceted_tasks.QFileDialog.getOpenFileName", return_value=(str(path), "")
            ):
                t.load_points()
        t.set_value("slice_cloud", True)
        t.set_value("width", 0.1)
        self.assertEqual(t.report["points"], 9)
        t.set_value("slice_cloud", False)
        self.assertEqual(t.report["points"], 49)
        scan = t.change.uid
        self.w.confirm()
        before = self.d.state()
        plane = self.start("reverse_engineering", tolerance=0.5)
        self.assertEqual(plane.value("source"), scan)
        self.assertIn("normal", plane.report)
        self.w.cancel()
        fit = self.start("rapid_surface")
        self.display()
        pt = self.v.project(tuple(fit.report["samples"][6].tolist())).toPoint()
        QTest.mouseMove(self.v, pt)
        self.app.processEvents()
        self.assertEqual(fit.highlight, 6)
        self.assertFalse(self.v.grab().isNull())
        self.assertIn("RMS", fit.feedback.text())
        uid = fit.change.uid
        self.w.confirm()
        self.assertIsNone(self.v.overlay)
        self.assertIn(uid, self.d.active.shapes)
        self.w.command("undo")
        self.assertEqual(before, self.d.state())

    def test_generated_mesh_repair_and_equation_diagnostic(self):
        t = self.start("facet_equation")
        t.set_value("equation", "1/(x-x)")
        self.assertFalse(t.ok.isEnabled())
        self.assertIn("undefined", t.feedback.text())
        self.w.cancel()
        t = self.start("implicit_geometry", cells=8)
        mesh = t.change.uid
        volume = t.report["volume"]
        self.w.confirm()
        before = self.d.state()
        t = self.start("mesh_repair")
        self.assertEqual(t.value("target"), mesh)
        self.assertIn("source samples", t.feedback.text())
        self.assertAlmostEqual(t.report["volume"], volume)
        body = t.change.uid
        self.w.confirm()
        self.assertTrue(self.d.active.shapes[body].Solids)
        self.w.command("undo")
        self.assertEqual(before, self.d.state())

    def test_lattice_preview_and_consumption(self):
        envelope = self.d.create("block", "Envelope", length=20, width=20, height=20)
        self.w.sync()
        before = self.d.state()
        t = self.start("lattice", keep_original=False)
        self.assertEqual(t.value("target"), envelope)
        self.assertEqual(before, self.d.state())
        uid = t.change.uid
        self.w.confirm()
        self.assertIn(uid, self.d.active.outputs)
        self.assertNotIn(envelope, self.d.active.outputs)
        self.w.command("undo")
        self.assertEqual(before, self.d.state())
