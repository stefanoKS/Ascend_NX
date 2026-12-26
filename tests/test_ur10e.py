"""Repeatable assembly and UI checks with original, non-vendor test geometry."""
import base64
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

import Part
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QProgressDialog
from assembly import ur10e, ur10e_step
from core.design import packed_shape, unpacked_shape
from core.frames import Frame
from core.model import Document
from verification.ur10e import TARGET, exercise, tip_id, validate_pose, destinations
from ui import robot_example
from ui.window import Window


class Arm(unittest.TestCase):
    def test_six_independent_joints_three_targets_and_native_storage(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"arm.FCStd"
            doc = ur10e.example()
            try:
                results = exercise(doc)
                self.assertEqual(len(results["individual"]), 6)
                self.assertIn("reach", results["unreachable"])
                self.assertIn("limit", results["limit"])
                self.assertTrue(results["source_pose"]["singular"])
                self.assertLess(results["fixed_orientation"]["error_mm"], 1e-6)
                doc.save(path)
                state = doc.state()
            finally:
                doc.close()
            doc = Document.open(path)
            try:
                self.assertEqual(doc.state(), state)
                self.assertLess(dist(validate_pose(doc)["flange_mm"], TARGET), 1e-6)
            finally:
                doc.close()

    def test_source_zip_uses_one_file_and_no_member_paths(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            path = folder/"sample.step.zip"
            with ZipFile(path, "w") as out:
                out.writestr("../../bad.step", b"stub")
                out.writestr("extra.txt", "unneeded")
            with ur10e_step.source_step(path) as step:
                self.assertEqual(step.name, "source.step")
                self.assertEqual(step.read_bytes(), b"stub")
            self.assertFalse(step.exists())
            with ZipFile(path, "a") as out:
                out.writestr("another.step", b"stub")
            with self.assertRaisesRegex(ValueError, "single"), ur10e_step.source_step(path):
                self.fail("ambiguous assembly")
            path.write_bytes(b"invalid zip")
            with self.assertRaisesRegex(ValueError, "archive"), ur10e_step.source_step(path):
                self.fail("broken archive")

    def test_reject_other_models_and_do_not_overwrite(self):
        with self.assertRaisesRegex(ValueError, "official"):
            ur10e_step.measured_parts(1, {1: {}}, {"solids": 1})
        with self.assertRaisesRegex(ValueError, "flange"):
            ur10e_step.flange_center(Part.makeBox(1, 2, 3))
        with TemporaryDirectory() as d:
            a, b, c = destinations(Path(d)/"p.FCStd", Path(d)/"p.json")
            self.assertEqual(b.name, "p-target.FCStd")
            for path in (a, b, c):
                path.write_bytes(b"previous")
                with self.assertRaises(FileExistsError):
                    destinations(a, c)
                self.assertEqual(path.read_bytes(), b"previous")
                path.unlink()

    def test_both_exact_formats_are_readable_and_reject_truncation(self):
        ring = Part.makeCylinder(36, 15).cut(Part.makeCylinder(8, 15))
        payloads = [packed_shape(ring, binary=b) for b in (False, True)]
        self.assertNotEqual(*payloads)
        for value in payloads:
            result = unpacked_shape(value)
            self.assertTrue(result.isValid())
            self.assertAlmostEqual(result.Volume, ring.Volume, 6)
            self.assertTrue(any(isinstance(f.Surface, Part.Cylinder) for f in result.Faces))
            raw = base64.b64decode(value)
            for bad in (raw[:-2], raw + b"extra", zlib.compress(b"invalid geometry")):
                with self.assertRaises(ValueError):
                    unpacked_shape(base64.b64encode(bad).decode())


class RobotPicker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def test_cancel_and_dirty_guard_leave_old_document_open(self):
        old = self.w.doc
        with patch.object(robot_example, "choose", return_value=None):
            self.assertFalse(self.w.file_command("ur10e"))
        with patch.object(robot_example, "choose", return_value="training"), \
                patch.object(self.w, "allow_replace", return_value=False):
            self.assertFalse(self.w.file_command("ur10e"))
        self.assertIs(self.w.doc, old)

    def test_assembly_command_to_ik_to_undo(self):
        with patch.object(robot_example, "choose", return_value="training"):
            self.w.command("ur10e")
        doc = self.w.doc
        before = doc.state()
        self.w.search("Inverse Kinematics")
        self.app.processEvents()
        task = self.w.editor
        tip = tip_id(doc)
        self.assertEqual(task.value("tip"), tip)
        f = doc.active.poses[tip]
        task.set_target(Frame(TARGET, f.x, f.y, f.z))
        self.assertTrue(task.change, task.feedback.text())
        self.assertEqual(doc.state(), before)
        task.ok.click()
        self.app.processEvents()
        self.assertLess(dist(doc.active.poses[tip].o, TARGET), .001)
        doc.undo()
        self.assertEqual(doc.state(), before)

    def test_worker_error_and_cancellation(self):
        old = self.w.doc
        with TemporaryDirectory() as temp:
            path = Path(temp)/"bad.zip"
            path.write_bytes(b"invalid zip")
            with self.assertRaisesRegex(ValueError, "archive"):
                robot_example.prepare(self.w, path, Path(temp)/"a")

            def cancel():
                for dlg in self.w.findChildren(QProgressDialog):
                    if dlg.isVisible():
                        dlg.canceled.emit()

            QTimer.singleShot(0, cancel)
            result = robot_example.prepare(self.w, path, Path(temp)/"b")
            self.assertIsNone(result)
        self.assertIs(self.w.doc, old)

    def test_launcher_training_fallback_and_prepared_native(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"prepared.FCStd"
            with patch.object(robot_example, "READY_PATH", path):
                doc, training = robot_example.startup()
                self.assertTrue(training)
                try:
                    doc.save(path)
                finally:
                    doc.close()
                doc, training = robot_example.startup()
                try:
                    self.assertFalse(training)
                    self.assertEqual(doc.path, path.absolute())
                    self.assertEqual(validate_pose(doc)["angles_deg"], list(ur10e.READY))
                finally:
                    doc.close()
