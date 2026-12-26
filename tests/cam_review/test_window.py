"""Stock playback in the normal view with actual mouse and keyboard events."""

from math import pi
from time import monotonic
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import index
from core.frames import ABS
from ui.commands.applications.stock_tasks import StockTask, COLOURS
from ui.view import VIEWS
from ui.window import Window


class StockWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = w = Window()
        self.d = d = w.doc
        self.blank = d.create("block", "Blank", length=40, width=20, height=10)
        self.part = d.create(
            "hole",
            "Drilled part",
            target=self.blank,
            plane=self.blank + ".Top",
            x=10,
            y=10,
            diameter=8,
        )
        w.resize(1560, 860)
        w.sync()
        w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self, key="stock"):
        w = self.w
        if key == "edit":
            w.command(key)
        else:
            w.select(self.part)
            w.search(key)
        self.app.processEvents()
        t = w.editor
        self.assertIsInstance(t, StockTask)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        w.view.orient(VIEWS["Isometric"])
        w.view.fit()
        self.app.processEvents()
        return t

    def click(self, widget):
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def pick(self, button, point):
        w = self.w
        self.click(button)
        self.assertFalse(w.editor.ok.isEnabled())
        w.view.orient(ABS)
        w.view.fit()
        self.app.processEvents()
        QTest.mouseClick(w.view, Qt.MouseButton.LeftButton, pos=w.view.project(point).toPoint())
        self.app.processEvents()
        if getattr(w, "popup", None) and w.popup.isVisible():
            w.popup.actions()[1].trigger()
            w.popup.close()
            self.app.processEvents()

    def type_dimension(self, t, key, text):
        box = t.dimensions.boxes[key][1]
        self.assertTrue(box.isVisible())
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, text)
        self.app.processEvents()
        self.assertEqual(box.text(), text)
        self.assertTrue(box.hasFocus())
        return box

    def test_part_pick_playback_colors_live_dimensions_and_checkpoint(self):
        d, w = self.d, self.w
        initial = d.state(), d.depth
        t = self.task("material removal")
        t.set_value("source", "")
        self.assertFalse(t.ok.isEnabled())
        self.pick(t.pick_source, (32, 13, 10))
        self.assertEqual(t.value("source"), self.part)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        box = self.type_dimension(t, "xmin", "Rim = 3 mm")
        QTest.keyClick(box, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertIs(w.editor, t)
        self.assertTrue(w.view.hasFocus())
        self.assertAlmostEqual(t.report["stock"], 45 * 24 * 14)
        self.assertEqual((d.state(), d.depth), initial)
        self.assertEqual(t.slider.value(), 4)
        self.click(t.play)
        self.assertTrue(t.timer.isActive())
        self.assertEqual(t.slider.value(), 0)
        self.assertIn(COLOURS["residual"], [item.color for item in w.view.scene.items])
        self.click(t.next)
        self.assertEqual(t.slider.value(), 1)
        self.assertFalse(t.timer.isActive())
        self.click(t.checkpoint)
        self.assertEqual(t.stop, 1)
        self.assertEqual(t.slider.maximum(), 1)
        self.assertGreater(t.report["stages"][-1]["residual"], 0)
        uid = t.change.uid
        self.click(t.apply)
        self.assertEqual(t.value("xmin"), "Rim")
        self.assertEqual(d.active.stock_plans[uid]["stop"], 1)
        self.assertEqual(d.meta["parameters"]["Rim"], ["length", "3 mm"])
        self.click(t.ok)
        self.assertIsNone(w.editor)
        self.assertNotIn(uid, w.scene_ids)
        w.select(uid)
        t = self.task("edit")
        self.assertEqual(t.stop, 1)
        self.click(t.resume)
        self.assertEqual(t.slider.maximum(), 4)
        t.timer.setInterval(20)
        self.click(t.play)
        limit = monotonic() + 3
        while t.timer.isActive() and monotonic() < limit:
            QTest.qWait(30)
        self.assertFalse(t.timer.isActive())
        self.assertEqual(t.slider.value(), 4)
        self.click(t.ok)
        self.assertEqual(d.active.stock_plans[uid]["stop"], 4)
        d.undo()
        d.undo()
        self.assertEqual((d.state(), d.depth), initial)

    def test_order_collectors_fixture_pick_and_loss_comparison(self):
        w, d = self.w, self.d
        small = d.create("cylinder", "First", x=10, y=10, z=-1, height=12, diameter=4)
        wide = d.create("cylinder", "Wide", x=10, y=10, z=-1, height=12, diameter=12)
        clamp = d.create("block", "Support", x=6, y=6, z=10.5, length=8, width=8, height=2)
        w.sync()
        t = self.task("gouge")
        t.set_value("stock", "Body")
        t.set_value("tool", self.blank)
        t.set_value("strategy", "Volumes")
        self.assertFalse(t.ok.isEnabled())
        volumes = t.fields["tools"]
        for uid in (wide, small):
            volumes.choice.setCurrentIndex(volumes.choice.findData(uid))
            self.click(volumes.add_button)
        self.assertEqual(t.value("tools"), [wide, small])
        self.click(volumes.up)
        self.assertEqual(t.value("tools"), [small, wide])
        self.assertAlmostEqual(t.report["stages"][1]["delta"], 40 * pi)
        self.assertAlmostEqual(t.report["stages"][2]["gouge"], 200 * pi)
        # The selected fixture is clear of stock but intersects the removal envelope.
        d0 = d.state(), d.depth
        original = w.filter.currentData()
        self.pick(t.fields["targets"].pick_button, (10, 10, 12.5))
        self.assertEqual(t.value("targets"), [clamp])
        self.assertEqual(original, w.filter.currentData())
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertIn("Support", t.details.text())
        self.assertIn(COLOURS["gouge"], [item.color for item in w.view.scene.items])
        t.display_mode.setCurrentIndex(t.display_mode.findData("loss"))
        self.assertIn(COLOURS["gouge"], [item.color for item in w.view.scene.items])
        t.table.selectRow(1)
        self.assertEqual(t.slider.value(), 1)
        t.display_mode.setCurrentIndex(t.display_mode.findData("removed"))
        self.assertIn(COLOURS["removed"], [item.color for item in w.view.scene.items])
        self.assertEqual((d.state(), d.depth), d0)
        uid = t.change.uid
        self.click(t.ok)
        self.assertEqual(index(d.design[d.target]["features"])[uid]["args"]["tools"], [small, wide])

    def test_full_removal_recovery_and_cancel_during_playback(self):
        w, d = self.w, self.d
        exact = d.create("cylinder", "First", x=10, y=10, height=10, diameter=8)
        all_material = d.create("block", "Whole blank", length=40, width=20, height=10)
        w.sync()
        before = d.state(), d.depth
        t = self.task("cam")
        box = self.type_dimension(t, "ymax", "-1")
        self.assertFalse(t.ok.isEnabled())
        self.assertNotIn(True, [entry["preview"] for entry in w.scene_ids.values()])
        QTest.keyClick(box, Qt.Key.Key_Escape)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        t.set_value("stock", "Body")
        t.set_value("tool", self.blank)
        t.set_value("strategy", "Volumes")
        t.set_value("tools", [exact, all_material])
        self.assertFalse(t.ok.isEnabled())
        self.assertIn("all material", t.feedback.text())
        t.stop_at.setCurrentIndex(t.stop_at.findData(1))
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(t.report["stages"][-1]["gouge"], 0)
        self.assertEqual(t.report["stages"][-1]["residual"], 0)
        self.click(t.play)
        timer = t.timer
        self.assertTrue(timer.isActive())
        self.click(t.cancel)
        self.assertIsNone(w.editor)
        self.assertTrue(not w.view.dimensions)
        self.assertEqual((d.state(), d.depth), before)
        self.assertFalse(any(item.preview for item in w.view.scene.items))
