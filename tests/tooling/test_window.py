"""Real window picks, callouts, station editing and atomic keyboard acceptance."""

from math import pi
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import index
from ui.commands.applications.tooling_tasks import ToolingTask
from ui.view import VIEWS
from ui.window import Window


class ToolingWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = w = Window()
        self.d = d = w.doc
        self.stock = d.create("block", "Stock", length=40, width=30, height=3)
        self.product = d.create(
            "hole", "Product", target=self.stock, plane=self.stock + ".Top", x=20, y=15, diameter=10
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

    def task(self, query):
        w = self.w
        if query == "edit":
            w.command("edit")
        else:
            w.search(query)
        self.app.processEvents()
        self.assertIsInstance(w.editor, ToolingTask)
        w.view.orient(VIEWS["Isometric"])
        w.view.fit()
        self.app.processEvents()
        return w.editor

    def click(self, button):
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def pick(self, button, point):
        w = self.w
        self.click(button)
        self.assertFalse(w.editor.ok.isEnabled())
        w.view.fit()
        self.app.processEvents()
        QTest.mouseClick(w.view, Qt.MouseButton.LeftButton, pos=w.view.project(point).toPoint())
        self.app.processEvents()
        if getattr(w, "popup", None) and w.popup.isVisible():
            w.popup.actions()[1].trigger()
            w.popup.close()
            self.app.processEvents()

    def edit_box(self, key, text=None):
        edit = self.w.editor.dimensions.boxes[key][1]
        self.assertTrue(edit.isVisible(), key)
        edit.setFocus()
        edit.selectAll()
        if text is not None:
            QTest.keyClicks(edit, text)
            self.app.processEvents()
            self.assertEqual(edit.text(), text)
        self.assertTrue(edit.hasFocus())
        return edit

    def key(self, key):
        QTest.keyClick(self.app.focusWidget(), key)
        self.app.processEvents()

    def test_mold_body_and_face_pick_named_values_escape_tab_enter_undo(self):
        d, w = self.d, self.w
        saved_filter = w.filter.currentData()
        before = d.state(), d.depth
        t = self.task("mold design")
        t.set_value("target", "")
        self.pick(t.pick_target, (7, 8, 3))
        self.assertEqual(t.value("target"), self.product)
        self.pick(t.pick_plane, (7, 8, 3))
        self.assertEqual(t.value("plane"), self.product + ".Top")
        self.assertEqual(saved_filter, w.filter.currentData())
        t.set_value("pins", "Core")
        self.edit_box("shrinkage", "Rate = 2")
        self.key(Qt.Key.Key_Tab)
        self.assertTrue(t.dimensions.boxes["offset"][1].hasFocus())
        self.key(Qt.Key.Key_Backtab)
        self.assertTrue(t.dimensions.boxes["shrinkage"][1].hasFocus())
        self.edit_box("opening", "-1")
        self.key(Qt.Key.Key_Return)
        self.assertFalse(t.ok.isEnabled())
        self.assertIs(w.editor, t)
        self.assertTrue(t.dimensions.boxes["opening"][1].hasFocus())
        self.assertFalse(any(item["preview"] for item in w.scene_ids.values()))
        self.key(Qt.Key.Key_Escape)
        self.assertEqual(t.value("opening"), "8 mm")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.edit_box("opening", "Lift = 12 mm")
        self.key(Qt.Key.Key_Return)
        self.assertTrue(w.view.hasFocus())
        self.assertIs(w.editor, t)
        self.assertEqual((d.state(), d.depth), before)
        uid = t.change.uid
        self.key(Qt.Key.Key_Return)
        self.assertIsNone(w.editor)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertEqual(d.meta["parameters"]["Rate"], ["scalar", "2"])
        self.assertAlmostEqual(
            d.active.tooling[uid]["product_volume"], (1200 - 25 * pi) * 3 / 0.98**3
        )
        self.assertEqual(d.active.tooling[uid]["opening"], 12)
        self.assertIsNone(w.view.dimensions)
        d.undo()
        self.assertEqual(d.state(), before[0])
        self.assertNotIn("Lift", d.meta["parameters"])

    def test_strip_station_assignment_and_shared_pitch_edit(self):
        d, w = self.d, self.w
        t = self.task("progressive die")
        self.assertEqual(t.schedule.rowCount(), 4)
        self.assertFalse(t.fields["thickness"].isVisible())
        t.set_value("automatic_pitch", False)
        self.edit_box("pitch", "Feed = 44 mm")
        self.key(Qt.Key.Key_Return)
        t.schedule.selectRow(1)
        self.click(t.pierce_here)
        t.schedule.selectRow(2)
        self.click(t.blank_here)
        self.assertEqual(t.value("pierce"), "2")
        self.assertEqual(t.value("blank"), "3")
        self.assertFalse(t.value("blank_last"))
        self.assertEqual(
            [t.schedule.item(i, 2).text() for i in range(4)], ["Full", "Pierced", "Open", "Open"]
        )
        self.assertIn("Idle", t.schedule.item(3, 1).text())
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.apply)
        self.assertEqual(t.uid, uid)
        self.assertEqual(t.value("pitch"), "Feed")
        self.assertEqual(d.active.tooling[uid]["size"], (176, 40, 3))
        self.click(t.ok)
        self.assertIsNone(w.editor)
        w.select(uid)
        t = self.task("edit")
        before = d.state(), d.depth
        self.edit_box("pitch")
        self.key(Qt.Key.Key_F2)
        self.assertTrue(t.linked_values.popup.isVisible())
        QTest.keyClicks(t.linked_values.popup.formula, "48 mm")
        self.key(Qt.Key.Key_Return)
        self.assertEqual(t.report["size"], (192, 40, 3))
        self.assertEqual((d.state(), d.depth), before)
        self.click(t.ok)
        self.assertEqual(d.meta["parameters"]["Feed"], ["length", "48 mm"])
        self.assertEqual(index(d.design[d.target]["features"])[uid]["args"]["pitch"], "Feed")
        d.undo()
        self.assertEqual(d.state(), before[0])

    def test_invalid_preview_corrected_then_cancel_while_picking(self):
        d, w = self.d, self.w
        t = self.task("strip layout")
        t.set_value("automatic_pitch", False)
        before = d.state(), d.depth
        self.edit_box("pitch", "1 mm")
        self.assertIn("Pitch", t.feedback.text())
        self.assertFalse(t.ok.isEnabled())
        self.assertFalse(t.apply.isEnabled())
        self.key(Qt.Key.Key_Escape)
        self.edit_box("carrier", "Rail = 8 mm")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertTrue(any(item["preview"] for item in w.scene_ids.values()))
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), before)
        self.assertNotIn("Rail", d.meta["parameters"])
        t = self.task("Mold Core and Cavity")
        uid = t.change.uid
        self.click(t.ok)
        saved = d.state(), d.depth
        w.select(uid)
        t = self.task("edit")
        original = w.filter.currentData()
        self.click(t.pick_plane)
        self.assertIn(self.product, w.scene_ids)
        self.assertNotIn(uid, w.scene_ids)
        self.assertEqual(w.filter.currentData(), "face")
        self.click(t.cancel)
        self.assertEqual(w.filter.currentData(), original)
        self.assertEqual((d.state(), d.depth), saved)
        self.assertIn(uid, w.scene_ids)
        self.assertNotIn(self.product, w.scene_ids)

    def test_hidden_inputs_do_not_declare_unused_names(self):
        d, w = self.d, self.w
        t = self.task("mold design")
        t.set_value("shrinkage", "Unused = 120")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("compensation", "None")
        t.set_value("output", "Parting lines")
        t.set_value("keep_original", True)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertNotIn("shrinkage", t.proposed)
        self.assertNotIn("opening", t.proposed)
        self.assertNotIn("opening", t.dimensions.segments)
        uid = t.change.uid
        t.fields["offset"].setFocus()
        self.key(Qt.Key.Key_Return)
        self.assertIsNone(w.editor)
        self.assertEqual(set(d.active.outputs), {self.product, uid})
        self.assertEqual(len(d.active.shapes[uid].Wires), 2)
        self.assertNotIn("Unused", d.meta["parameters"])
