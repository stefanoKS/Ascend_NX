"""Common ribbon, support and component picks, named entries and selective import."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from core.design import index
from core.frames import ABS
from pcb import idf
from ui.commands.applications.pcb_tasks import PCBTask
from ui.view import VIEWS
from ui.window import Window


class BoardWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = w = Window()
        self.d = w.doc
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

    def task(self, key="circuit board"):
        w = self.w
        if key == "edit":
            w.command(key)
        else:
            w.search(key)
        self.app.processEvents()
        self.assertIsInstance(w.editor, PCBTask)
        w.view.orient(ABS)
        w.view.fit()
        self.app.processEvents()
        return w.editor

    def click(self, widget, point=None):
        if point is None:
            QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        else:
            QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=point.toPoint())
        self.app.processEvents()

    def key(self, key):
        self.assertIsNotNone(self.app.focusWidget())
        QTest.keyClick(self.app.focusWidget(), key)
        self.app.processEvents()

    def dimension(self, t, key, value):
        box = t.dimensions.boxes[key][1]
        self.assertTrue(box.isVisible(), key)
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, value)
        self.app.processEvents()
        self.assertEqual(box.text(), value)
        self.assertTrue(box.hasFocus())
        return box

    def test_dimension_entry_placement_tags_apply_edit_and_undo(self):
        d, w = self.d, self.w
        before = d.state(), d.depth
        t = self.task()
        self.dimension(t, "length", "Span = 90 mm")
        self.key(Qt.Key.Key_Return)
        self.assertIs(w.editor, t)
        self.assertTrue(w.view.hasFocus())
        parts = t.fields["components"]
        self.click(parts.plus)
        self.assertEqual(t.dimensions.boxes["components_x"][1].text(), "12 mm")
        self.click(parts.move)
        self.assertFalse(t.ok.isEnabled())
        self.click(w.view, w.view.project((41, 26, 1.6)))
        self.assertFalse(t.picking)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.report["layout"]["components"][0]["x"], 41, delta=0.2)
        self.dimension(t, "components_x", "SensorX = Span / 2")
        self.key(Qt.Key.Key_Return)
        self.click(parts.plus)
        self.assertEqual(parts.menu.currentIndex(), 1)
        tag = next(rect for rect, role, i in t.guides.hits if role == "components" and i == 0)
        self.click(w.view, tag.center())
        self.assertEqual(parts.menu.currentIndex(), 0)
        self.assertEqual(t.dimensions.boxes["components_x"][1].text(), "SensorX = Span / 2")
        self.assertEqual((d.state(), d.depth), before)
        uid = t.change.uid
        self.click(t.apply)
        self.assertEqual(t.uid, uid)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertEqual(d.meta["parameters"]["SensorX"], ["length", "Span / 2"])
        self.assertEqual(parts.current()["x"], "SensorX")
        self.click(t.ok)
        self.assertIsNone(w.editor)
        self.assertIsNone(w.view.overlay)
        self.assertIsNone(w.view.dimensions)
        w.select(uid)
        t = self.task("edit")
        self.dimension(t, "width", "60 mm")
        self.key(Qt.Key.Key_Return)
        self.key(Qt.Key.Key_Return)
        self.assertIsNone(w.editor)
        self.assertEqual(d.active.boards[uid]["size"], (90.0, 60.0, 1.6))
        d.undo()
        self.assertEqual(d.active.boards[uid]["size"], (90.0, 50.0, 1.6))
        d.undo()
        self.assertEqual(d.state(), before[0])

    def test_support_face_and_invalid_clearance_cancel(self):
        d, w = self.d, self.w
        support = d.create("block", "Carrier", length=60, width=30, height=4)
        w.sync()
        w.select(support)
        original = d.state(), d.depth
        old_filter = w.filter.currentData()
        t = self.task("PCB Layout")
        self.click(t.pick_plane)
        w.view.orient(VIEWS["Isometric"])
        w.view.fit()
        self.app.processEvents()
        self.click(w.view, w.view.project((14, 9, 4)))
        if getattr(w, "popup", None) and w.popup.isVisible():
            w.popup.actions()[1].trigger()
            w.popup.close()
            self.app.processEvents()
        self.assertEqual(t.value("plane"), support + ".Top")
        self.assertEqual(old_filter, w.filter.currentData())
        self.assertAlmostEqual(t.frame.o[2], 4)
        self.click(t.fields["components"].plus)
        limits = t.fields["keepouts"]
        t.tabs.setCurrentWidget(limits)
        self.click(limits.plus)
        self.assertEqual(len(t.guides.limits), 2)
        limits.fields["x"].setText("12 mm")
        limits.fields["y"].setText("12 mm")
        self.assertFalse(t.ok.isEnabled())
        self.assertIn("keep-out", t.feedback.text())
        self.assertFalse(any(item["preview"] for item in w.scene_ids.values()))
        t.set_value("strict", False)
        self.assertTrue(t.ok.isEnabled())
        self.assertTrue(t.report["issues"])
        self.click(limits.remove)
        self.assertEqual(t.report["issues"], [])
        self.click(t.pick_plane)
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), original)
        self.assertEqual(old_filter, w.filter.currentData())

    def test_invalid_drill_escape_and_launch_from_selected_sketch(self):
        d, w = self.d, self.w
        sk = d.create(
            "sketch",
            "Board path",
            plane="ABS.XY",
            elements=[dict(type="rectangle", width=40, height=30)],
        )
        w.sync()
        w.select(sk)
        t = self.task("pcb")
        self.assertEqual(t.value("mode"), "Sketch")
        self.assertEqual(t.value("section"), sk)
        self.assertNotIn("length", t.dimensions.segments)
        holes = t.fields["holes"]
        t.tabs.setCurrentWidget(holes)
        self.click(holes.plus)
        self.dimension(t, "holes_x", "0")
        self.assertFalse(t.ok.isEnabled())
        self.key(Qt.Key.Key_Escape)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(holes.current()["x"], "5 mm")
        uid = t.change.uid
        self.click(t.ok)
        self.assertEqual(d.active.parents[uid], [sk])

    def test_idf_buttons_ownership_selective_changes_named_dimensions_and_cancel(self):
        d, w = self.d, self.w
        t = self.task("idf")
        before = d.state(), d.depth
        parts = t.fields["components"]
        self.click(parts.plus)
        self.click(parts.plus)
        parts.fields["status"].setCurrentIndex(parts.fields["status"].findData("MCAD"))
        t.set_value("length", "Span = 85 mm")
        uid = t.change.uid
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "CPU.emn")
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                self.click(t.export)
            self.assertTrue(path.with_suffix(".emp").exists(), t.feedback.text())
            self.assertEqual((d.state(), d.depth), before)
            self.click(t.ok)
            w.select(uid)
            t = self.task("edit")
            self.assertFalse(t.load.isVisible())
            revised = d.state(), d.depth
            incoming = deepcopy(t.layout_snapshot())
            incoming["components"][0].update(x=60, status="ECAD")
            incoming["components"][1].update(x=40)
            incoming["thickness"] = 2.5
            idf.write(path, "Partner", incoming, replace=True)
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
                self.click(t.compare)
            rows = {
                t.review.topLevelItem(i).text(0): t.review.topLevelItem(i)
                for i in range(t.review.topLevelItemCount())
            }
            self.assertTrue(rows["U2"].isDisabled())
            self.assertFalse(rows["U1"].isDisabled())
            rows["U1"].setCheckState(0, Qt.CheckState.Checked)
            self.click(t.accept_changes)
            self.assertTrue(t.ok.isEnabled(), t.feedback.text())
            self.assertEqual(t.value("length"), "Span")
            self.assertEqual(t.report["size"], (85.0, 50.0, 1.6))
            self.assertEqual([p["x"] for p in t.layout_snapshot()["components"]], [60.0, 28.0])
            self.assertFalse(t.fields["components"].move.isEnabled())
            t.fields["components"].menu.setCurrentIndex(1)
            self.click(t.fields["components"].move)
            t.fields["components"].menu.setCurrentIndex(0)
            self.assertFalse(t.picking)
            self.assertTrue(t.ok.isEnabled())
            self.assertEqual((d.state(), d.depth), revised)
            self.click(t.ok)
            self.assertEqual(index(d.design[d.target]["features"])[uid]["args"]["length"], "Span")
            d.undo()
            self.assertEqual(d.state(), revised[0])
            w.sync()
            t = self.task("ecad")
            incoming.update(owner="ECAD")
            idf.write(path, "Second", incoming, replace=True)
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
                self.click(t.load)
            self.assertTrue(t.ok.isEnabled(), t.feedback.text())
            self.assertEqual(t.value("mode"), "Outline")
            self.assertFalse(t.fields["thickness"].isEnabled())
            self.assertTrue(t.dimensions.boxes["thickness"][1].isReadOnly())
            self.assertFalse(t.fields["components"].remove.isEnabled())
            self.assertEqual(t.report["size"], (85.0, 50.0, 2.5))
            self.click(t.cancel)
            self.assertEqual((d.state(), d.depth), revised)
