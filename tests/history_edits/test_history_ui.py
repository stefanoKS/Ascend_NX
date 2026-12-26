"""Offscreen work-part history flows with live preview and cancel."""

import unittest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from ui.window import Window
from .test_history_edits import plate, sketch, hole


class HistoryUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        d = self.d = Document()
        self.b = plate(d)
        self.other = plate(d, "Taller", 14)
        self.profile = sketch(d, self.b + ".Top")
        self.x = d.create("extrude", "Boss", section=self.profile, end=6)
        self.p = hole(d, self.b)
        self.w = Window(d)
        self.addCleanup(self.finish)
        self.w.show()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, kind, uid="", **settings):
        self.w.select(uid)
        self.w.command(kind)
        self.app.processEvents()
        task = self.w.editor
        self.assertIsNotNone(task, self.w.prompt.text())
        for key, value in settings.items():
            self.assertTrue(task.set_value(key, value), key)
        return task

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def test_reselect_face_preview_cancel_and_commit(self):
        w, d = self.w, self.d
        state = d.state(), d.depth
        panel = self.panel("repair_references", self.profile)
        shape = d.active.shapes[self.other]
        face = next(i for i, f in enumerate(shape.Faces, 1) if tuple(f.normalAt(0, 0))[2] > 0.99)
        w.select(f"{self.other}:Face{face}")
        self.assertEqual(panel.value("replacement"), self.other + ".Top")
        self.assertAlmostEqual(w.scene_ids[self.x]["shape"].BoundBox.ZMax, 20)
        self.assertAlmostEqual(d.active.shapes[self.x].BoundBox.ZMax, 16)
        self.click(panel.cancel)
        self.assertEqual((d.state(), d.depth), state)
        self.assertAlmostEqual(w.scene_ids[self.x]["shape"].BoundBox.ZMax, 16)
        self.click(
            self.panel("repair_references", self.profile, replacement=self.other + ".Top").ok
        )
        self.assertAlmostEqual(d.active.shapes[self.x].BoundBox.ZMax, 20)

    def test_replacement_and_suppression_diagnose_first_broken_child(self):
        d = self.d
        state = d.depth, d.state()
        panel = self.panel("feature_rule", self.b, expression="True")
        self.assertFalse(panel.ok.isEnabled())
        self.assertIn("Profile", panel.feedback.text())
        self.click(panel.cancel)
        self.assertEqual((d.depth, d.state()), state)
        panel = self.panel("replace_feature", self.b)
        self.w.select(self.other)
        self.assertIn("Profile", panel.note.text())
        self.click(panel.ok)
        self.assertEqual(d.active.parents[self.p], [self.other])
        self.assertNotIn(self.b, d.active.shapes)
        self.click(self.panel("feature_rule", self.p, expression="True").ok)
        self.assertNotIn(self.p, d.active.shapes)

    def test_freeze_delete_and_cursor(self):
        d, w = self.d, self.w
        task = self.panel("remove_parameters", self.p)
        self.assertIn("Plate", task.note.text())
        self.click(task.ok)
        self.assertFalse(d.active.parents[self.p])
        task = self.panel("delete_body", self.p)
        self.assertNotIn(self.p, w.scene_ids)
        self.assertIn(self.p, d.active.outputs)
        self.click(task.ok)
        w.command("previous_feature")
        self.assertIn(self.p, d.active.outputs)
        w.command("first_feature")
        self.assertEqual(list(d.active.outputs), [self.b])
        w.command("last_feature")
        self.assertNotIn(self.p, d.active.outputs)
        w.command("update_model")
        self.assertIn("up to date", w.prompt.text())

    def test_copy_selected_consumer_and_saved_groups(self):
        d, w = self.d, self.w
        task = self.panel("independent_sketch", self.profile, name="Separate")
        w.select(self.x)
        self.assertEqual(task._checked(), [self.x])
        self.click(task.ok)
        self.assertNotIn(self.profile, d.active.parents[self.x])
        task = self.panel("body_group", self.p, name="Manufactured")
        w.select(self.other)
        self.click(task.ok)
        self.assertEqual(set(d.design["root"]["groups"][0]["members"]), {self.other, self.p})
        task = self.panel("edge_group", self.p, rule="Circular", name="Rims")
        self.assertIn("2 matching", task.feedback.text())
        self.assertTrue(
            any(item.uid.endswith(":EdgeRule") and not item.pickable for item in w.view.scene.items)
        )
        self.click(task.ok)
        self.assertFalse(any(item.uid.endswith(":EdgeRule") for item in w.view.scene.items))
        task = self.panel("edge_group", previous="Rims")
        self.assertEqual(task.value("rule"), "Circular")
        task.set_value("remove", True)
        self.click(task.ok)
        self.assertFalse(d.design["root"]["edge_groups"])
        before = d.state(), d.depth
        task = self.panel("tolerance_browser")
        self.assertGreater(task.results.count(), 0)
        self.assertIn("mm", task.results.item(0).text())
        self.click(task.cancel)
        self.assertEqual((d.state(), d.depth), before)
