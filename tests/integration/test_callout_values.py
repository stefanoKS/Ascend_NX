"""F2, formula impact, direct entry, Tab, cancellation and dimensional drag behavior."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from core.model import Document
from ui.window import Window
from ui.parameters.callout_controls import Caption
from tests.assembly_review.test_review import boxes

K = Qt.Key
LEFT = Qt.MouseButton.LeftButton


class CalloutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.show()
        self.pump()

    def tearDown(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def pump(self):
        self.app.processEvents()
        self.w.view.grab()
        self.app.processEvents()

    def type(self, widget, text):
        widget.selectAll()
        QTest.keyClicks(widget, text)
        self.pump()

    def key(self, widget, key, modifier=Qt.KeyboardModifier.NoModifier):
        QTest.keyClick(widget, key, modifier)
        self.pump()

    def start(self):
        self.w.command("block")
        p = self.w.editor
        p.set_value("length", "120 mm")
        p.set_value("height", "Wall = 24 mm")
        p.set_value("width", "2 * Wall + 10 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.w.view.fit()
        self.pump()
        return p

    def edit(self, uid):
        self.w.sync()
        self.w.select(uid)
        self.w.command("edit")
        self.pump()
        return self.w.editor

    def test_cycles_restore_invalid_number_units_and_confirm_in_two_steps(self):
        p = self.start()
        boxes = p.dimensions.boxes
        e = boxes["length"][1]
        e.setFocus()
        self.pump()
        self.key(e, K.Key_Tab)
        width = boxes["width"][1]
        self.assertTrue(width.hasFocus())
        self.assertTrue(width.selectedText())
        self.assertEqual(p.dimensions.results["width"].text(), "= 58 mm")
        self.type(width, "Wall / 0")
        self.assertFalse(p.ok.isEnabled())
        self.key(width, K.Key_Return)
        self.assertIs(self.w.editor, p)
        self.assertTrue(width.hasFocus())
        self.key(width, K.Key_Escape)
        self.assertEqual(width.text(), "2 * Wall + 10 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        h = boxes["height"][1]
        h.setFocus()
        self.key(h, K.Key_Up, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(h.text(), "Wall = 34 mm")
        self.assertEqual(p.dimensions.results["width"].text(), "= 78 mm")
        self.key(h, K.Key_Down, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(h.text(), "Wall = 33.9 mm")
        self.key(h, K.Key_Return)
        self.assertIs(self.w.editor, p)
        self.assertEqual(self.d.depth, 0)
        self.key(self.w.view, K.Key_Return)
        self.assertIsNone(self.w.editor)
        self.assertEqual(self.d.depth, 1)
        self.assertEqual(self.d.meta["parameters"]["Wall"], ["length", "33.9 mm"])

    def test_drag_caption_keeps_value_and_survives_refresh_and_fit(self):
        p = self.start()
        dims = p.dimensions
        box, e, _ = dims.boxes["height"]
        caption = box.findChild(Caption)
        self.assertIsNotNone(caption)
        before = box.geometry().center()
        start = caption.rect().center()
        QTest.mousePress(caption, LEFT, pos=start)
        QTest.mouseRelease(caption, LEFT, pos=start + QPoint(50, 90))
        self.pump()
        gap = box.geometry().center() - before - QPoint(50, 90)
        self.assertLessEqual(gap.manhattanLength(), 3)
        self.assertEqual(e.text(), "Wall = 24 mm")
        self.assertAlmostEqual(
            p.change.model.parts[self.d.target].shapes[p.change.uid].Volume, 167040
        )
        p.set_value("length", "80")
        self.w.view.fit()
        self.pump()
        a, b, _, _ = dims.segments["height"]
        expected = (self.w.view.project(a) + self.w.view.project(b)) / 2 + dims.manual["height"]
        self.assertLessEqual((box.geometry().center() - expected.toPoint()).manhattanLength(), 3)
        QTest.mouseDClick(caption, LEFT, pos=start)
        self.pump()
        self.assertNotIn("height", dims.manual)
        self.w.cancel()
        self.assertFalse(self.d.active.shapes)

    def test_all_uses_preview_rollback_keep_apply_and_reopen(self):
        d = self.d
        p = self.start()
        uid = p.change.uid
        p.ok.click()
        other = d.create("block", "Other", x=150, length=20, width=20, height="Wall")
        p = self.edit(uid)
        before = d.state(), d.depth
        value = p.dimensions.results["height"]
        self.assertEqual(value.name, "Wall")
        QTest.mouseClick(value, LEFT)
        self.pump()
        editor = p.linked_values.popup
        self.assertTrue(editor.isVisible())
        self.assertIn("Other", editor.impact.text())
        self.type(editor.formula, "1 in")
        self.assertEqual(p.dimensions.results["width"].text(), "= 60.8 mm")
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[other].Volume, 10160)
        self.assertEqual(p.value("height"), "Wall")
        self.assertEqual((d.state(), d.depth), before)
        self.type(editor.formula, "Wall / 2")
        self.assertFalse(p.ok.isEnabled())
        self.key(editor.formula, K.Key_Return)
        self.assertTrue(editor.isVisible())
        self.key(editor.formula, K.Key_Escape)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertFalse(p.linked_values.pending)
        self.assertEqual((d.state(), d.depth), before)
        e = p.dimensions.boxes["height"][1]
        e.setFocus()
        self.key(e, K.Key_F2)
        self.type(editor.formula, "30 mm")
        self.key(editor.formula, K.Key_Return)
        self.assertFalse(editor.isVisible())
        self.assertTrue(p.linked_values.banner.isVisible())
        p.linked_values.clear()
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[other].Volume, 9600)
        QTest.mouseClick(value, LEFT)
        self.type(editor.formula, "25 mm")
        p.apply.click()
        self.pump()
        self.assertFalse(editor.isVisible())
        self.assertFalse(p.linked_values.pending)
        self.assertEqual(d.meta["parameters"]["Wall"], ["length", "25 mm"])
        self.assertEqual(d.depth, before[1] + 1)
        self.assertAlmostEqual(d.active.shapes[other].Volume, 10000)
        self.w.cancel()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Shared.FCStd"
            d.save(path)
            fresh = Document.open(path)
            try:
                self.assertAlmostEqual(fresh.active.shapes[uid].Volume, 180000)
                self.assertAlmostEqual(fresh.active.shapes[other].Volume, 10000)
            finally:
                fresh.close()
        d.undo()
        self.assertEqual(d.state(), before[0])

    def test_shared_component_impact_cancel_then_commit(self):
        d = self.d
        base, slider, follower = boxes(d)
        d.make_work_part(slider)
        uid = next(iter(d.active.outputs))
        d.parameter("Gauge", "length", "10 mm")
        d.revise(uid, height="Gauge")
        before = d.state(), d.depth
        for accept in (False, True):
            p = self.edit(uid)
            QTest.mouseClick(p.dimensions.results["height"], LEFT)
            self.pump()
            box = p.linked_values.popup
            for name in ("Base", "Slider", "Follower"):
                self.assertIn(name, box.impact.toolTip())
            self.type(box.formula, "1 in")
            for c in (base, slider, follower):
                self.assertAlmostEqual(p.change.model.at(c).shapes[uid].Volume, 2540)
            self.assertEqual((d.state(), d.depth), before)
            (p.ok if accept else p.cancel).click()
            self.pump()
            if not accept:
                self.assertEqual((d.state(), d.depth), before)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertEqual(d.work, slider)
        d.undo()
        self.assertEqual(d.state(), before[0])
        for c in (base, slider, follower):
            self.assertAlmostEqual(d.model.at(c).shapes[uid].Volume, 1000)

    def test_extrude_drag_keeps_name_and_units_and_protects_existing_formulas(self):
        d = self.d
        profile = d.create(
            "sketch", "Square", elements=[dict(type="rectangle", x=0, y=0, width=5, height=5)]
        )
        self.w.sync()
        self.w.select(profile)
        self.w.command("extrude")
        p = self.w.editor
        p.set_value("end", "Rise = 1 in")
        p.adjust(50.8)
        self.assertEqual(p.fields["end"].text(), "Rise = 2 in")
        uid = p.change.uid
        p.ok.click()
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 25 * 50.8)
        p = self.edit(uid)
        p.adjust(6)
        self.assertEqual(p.value("end"), "Rise")
        p.set_value("end", "Rise / 2")
        p.adjust(16)
        self.assertEqual(p.value("end"), "Rise / 2")
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[uid].Volume, 25 * 25.4)
