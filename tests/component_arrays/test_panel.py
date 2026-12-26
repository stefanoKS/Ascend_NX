"""The normal Assembly tab commands create, edit and cancel component arrays."""

from unittest import TestCase

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from core.frames import Frame
from core.model import Document
from ui.window import Window
from .test_reference import fixture, record


class PatternPanel(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def show(self, d):
        self.w = Window(d)
        self.addCleanup(self.cleanup)
        self.w.show()
        self.app.processEvents()

    def cleanup(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def task(self, kind, seed, **fields):
        self.w.select(seed)
        self.w.command(kind)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for k, v in fields.items():
            self.assertTrue(p.set_value(k, v), k)
        return p

    def test_bolt_preview_pick_station_apply_and_edit_cancel(self):
        d = Document()
        self.addCleanup(d.close)
        plate, feature, bolt = fixture(d)
        self.show(d)
        before = d.state(), d.depth
        p = self.task("component_pattern", bolt, layout="Reference")
        p.set_value("reference", "")
        self.assertFalse(p.ok.isEnabled())
        p.take(plate + "@" + feature + ":Face1")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.value("origin"), "Axis")
        self.assertEqual(p.change.model.world[bolt].o, (0, 0, 8))
        self.assertTrue(p.fields["spacing"].isHidden())
        self.assertFalse(p.fields["local"].isHidden())
        p.station.setValue(2)
        self.click(p.omit)
        self.assertEqual(p.value("exclude"), "2")
        p.station.setValue(4)
        self.click(p.adjust)
        p.set_value("overrides", "4, 0, 0, 2 mm, 30 deg")
        self.assertIn("3 active of 4", p.feedback.text())
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.ok)
        r = record(d, bolt)
        last = r["members"][-1]
        self.assertEqual(d.model.world[last].o, (48, 0, 10))
        p = self.task("edit_pattern", last)
        self.assertEqual(p.value("layout"), "Reference")
        self.assertEqual(p.value("reference"), plate + "@" + feature)
        self.assertEqual(p.value("overrides")[0][-1], "30 deg")
        p.take(last)
        self.assertEqual(p.station.value(), 4)
        p.set_value("height", "4 mm")
        self.assertEqual(p.change.model.world[last].o, (48, 0, 14))
        self.click(p.cancel)
        self.assertEqual(d.model.world[last].o, (48, 0, 10))
        p = self.task("edit_pattern", last, height="1 mm")
        self.click(p.apply)
        self.assertEqual(d.model.world[last].o, (48, 0, 11))
        self.click(p.cancel)
        d.undo()
        self.assertEqual(d.model.world[last].o, (48, 0, 10))

    def test_grid_invalid_direction_restore_and_mirror(self):
        d = Document()
        self.addCleanup(d.close)
        seed = d.commit(actions.add_component(d, "Pin", frame=Frame((10, 0, 0))))
        self.show(d)
        p = self.task("component_pattern", seed, count=3, count2=2, axis2="ABS.X")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("axis2", "ABS.Y")
        p.set_value("stagger", True)
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("6 active", p.feedback.text())
        self.click(p.omit)
        self.assertEqual(p.omit.text(), "Restore")
        self.click(p.ok)
        last = record(d, seed)["members"][-1]
        self.assertEqual(d.model.world[last].o, (35, 20, 0))
        p = self.task("edit_pattern", last)
        self.assertTrue(p.value("stagger"))
        p.station.setValue(2)
        self.click(p.omit)
        self.click(p.ok)
        self.assertEqual(len(d.active.poses), 6)
        p = self.task("component_pattern", seed, layout="Mirror", plane="ABS.YZ")
        self.assertTrue(p.change, p.feedback.text())
        mirrored = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.model.world[mirrored].o, (-10, 0, 0))
