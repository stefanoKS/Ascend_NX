"""Offscreen Qt interactions with projected 3D callouts and stored orientations."""

from math import dist
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.model import Document
from ui.view import VIEWS
from ui.window import Window
from ui.commands.applications.annotation_tasks import AnnotationTask


class AnnotationUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.a = self.d.create("block", "Housing", length=40, width=30, height=5)
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.resize(1420, 860)
        self.w.show()
        self.v = self.w.view
        self.v.fit()
        self.w.select(self.a)
        self.pump()

    def pump(self):
        self.app.processEvents()
        self.v.repaint()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.LeftButton)
        self.pump()

    def task(self, command, **fields):
        self.w.command(command)
        self.pump()
        task = self.w.editor
        self.assertIsInstance(task, AnnotationTask, self.w.prompt.text())
        for k, value in fields.items():
            self.assertTrue(task.set_value(k, value), k)
        self.pump()
        self.assertTrue(task.change, task.feedback.text())
        return task

    def accept(self, task):
        uid = getattr(task.change, "uid", None)
        self.click(task.ok)
        return uid

    def test_note_click_place_pick_edit_cancel_and_hide(self):
        d, v, w = self.d, self.v, self.w
        t = self.task("annotation_note", text="Clean {name}")
        self.assertEqual(t.value("target"), "@" + self.a)
        self.click(t.place_button)
        point = QPoint(v.width() // 2 + 50, v.height() // 2 - 32)
        QTest.mouseClick(v, Qt.LeftButton, pos=point)
        self.pump()
        self.assertFalse(t.armed)
        self.assertLess((v.annotation_hits[t.change.uid].center() - point).manhattanLength(), 2)
        uid = self.accept(t)
        self.assertIn(uid, w.items)
        self.assertIn(uid, v.annotation_hits)
        self.assertEqual(d.model.annotations[uid]["text"], "Clean Housing")
        w.select("")
        QTest.mouseClick(v, Qt.LeftButton, pos=v.annotation_hits[uid].center().toPoint())
        self.pump()
        self.assertEqual(v.selected, uid)
        before = d.state(), d.depth
        edit = self.task("edit", text="Revision 2")
        self.assertEqual(edit.uid, uid)
        self.click(edit.cancel)
        self.assertEqual((d.state(), d.depth), before)
        w.select(uid)
        self.accept(self.task("manage_annotations", action="Hide"))
        self.assertNotIn(uid, v.annotation_hits)
        self.accept(self.task("manage_annotations", entry=uid, action="Show"))
        self.assertIn(uid, v.annotation_hits)
        w.select(uid)
        self.accept(self.task("edit", text="Final check"))
        self.assertEqual(d.model.annotations[uid]["text"], "Final check")

    def test_face_dimension_tolerance_control_and_stale_repair(self):
        d, w, v = self.d, self.w, self.v
        i = next(
            i for i, f in enumerate(d.active.shapes[self.a].Faces, 1) if f.normalAt(0, 0).z > 0.999
        )
        w.select(self.a + f":Face{i}")
        a = self.accept(self.task("inspection_datum", label="A"))
        self.assertEqual(d.model.annotations[a]["face"], "Top")
        b = self.accept(
            self.task("feature_control", face="Right", control="Parallelism", primary=a)
        )
        self.assertIn(b, v.annotation_hits)
        t = self.task(
            "annotation_dimension", measure="Length X", fit="F7", upper=".02", lower="-.01"
        )
        t.set_value("lower", "1.4")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("lower", "0")
        dim = self.accept(t)
        w.select(dim)
        linked = self.accept(self.task("linked_annotation", text="Nominal {source}"))
        self.assertIn("40.000 mm", d.model.annotations[linked]["text"])
        finish = self.accept(self.task("surface_finish", face="Top", plane="Face"))
        self.assertIn(finish, v.annotation_hits)
        self.accept(self.task("annotation_rules", style="Compact", precision=2))
        self.assertIn("40.00 mm", d.model.annotations[linked]["text"])
        self.accept(self.task("manage_annotations", entry=a, action="Delete"))
        self.assertNotIn(b, v.annotation_hits)
        self.assertIn("Detached", w.items[b].text(0))
        t = self.task("check_annotations", entry=b)
        self.assertIn("detached", t.summary.text())
        self.accept(t)
        self.assertEqual(w.editor.uid, b)
        w.editor.set_value("primary", "")
        w.editor.set_value("control", "Flatness")
        self.accept(w.editor)
        self.assertIn(b, v.annotation_hits)

    def test_orientation_filter_flip_restore_cancel_and_lost_named_view(self):
        w, d, v = self.w, self.d, self.v
        v.orient(VIEWS["Top"])
        self.accept(self.task("annotation_views", action="Save", name="Top review"))
        uid = self.accept(self.task("annotation_note", plane="XY", dx=70, dy=30, view="Top review"))
        p = v.annotation_hits[uid].center()
        w.select(uid)
        self.accept(self.task("edit", flip=True))
        q = v.annotation_hits[uid].center()
        self.assertAlmostEqual(p.x() - q.x(), 140, delta=2)
        self.assertAlmostEqual(q.y() - p.y(), 60, delta=2)
        v.orient(VIEWS["Front"])
        self.pump()
        self.assertNotIn(uid, v.annotation_hits)
        t = self.task("annotation_views", action="Restore", entry="Top review")
        self.assertIn(uid, v.annotation_hits)
        self.click(t.cancel)
        self.assertAlmostEqual(dist(v.camera.z, VIEWS["Front"].z), 0)
        self.assertNotIn(uid, v.annotation_hits)
        self.accept(self.task("annotation_views", action="Restore", entry="Top review"))
        self.assertIn(uid, v.annotation_hits)
        self.accept(self.task("annotation_views", action="Delete", entry="Top review"))
        self.assertTrue(d.model.annotations[uid]["issues"])
        self.assertNotIn(uid, v.annotation_hits)
