"""Keyboard, pointer, nested features and native design regeneration."""

from math import dist, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, Qt
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtTest import QTest

from core.frames import ABS
from core.model import Document
from ui.window import Window


LEFT = Qt.MouseButton.LeftButton
ENTER = Qt.Key.Key_Return
TAB = Qt.Key.Key_Tab
ESC = Qt.Key.Key_Escape
from tests.sketch_workflow.placement import enter_sketch


class SketchEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.resize(1560, 860)
        self.w.show()
        self.v = self.w.view
        self.d = self.w.doc
        self.pump()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def start(self, op):
        self.w.command(op)
        self.pump()
        self.v.camera = ABS
        self.v.scale = 5
        self.v.focus = ABS.o
        self.v.pan = QPointF(self.v.width() % 2 / 2, self.v.height() % 2 / 2)
        self.v.setFocus()
        return self.w.editor

    def click(self, widget):
        QTest.mouseClick(widget, LEFT)
        self.pump()

    def pick(self, x, y, move=False):
        p = self.v.project(self.w.editor.frame().point((x, y, 0))).toPoint()
        if move:
            QTest.mouseMove(self.v, p)
        else:
            QTest.mouseClick(self.v, LEFT, pos=p)
        self.pump()

    def key(self, key):
        QTest.keyClick(self.app.focusWidget(), key)
        self.pump()

    def type(self, text):
        for char in text:
            QTest.keyClicks(self.app.focusWidget(), char)
        self.pump()

    def test_typed_diameter_yields_the_upper_contact_then_returns_for_editing(self):
        w, v = self.w, self.v
        self.start("sketch")
        t = enter_sketch(self, "circle", calibrated=True)
        v.scale = 6.5
        v.setFocus()
        self.pump()
        self.pick(0, 0)
        self.pick(9, 0, True)
        self.type("20")
        self.assertFalse(t.elements)
        self.key(ENTER)
        self.assertAlmostEqual(t.solved[0]["diameter"], 20)
        upper = v.project(t.frame().point((5, sqrt(75), 0))).toPoint()
        label = t.dims.boxes["D1"][0]
        self.assertTrue(label.isVisible())
        self.assertTrue(label.geometry().contains(upper))
        before = self.d.state(), self.d.depth
        w.command("line")
        self.pump()
        self.assertIsNone(v.childAt(upper))
        self.assertTrue(t.live.isVisible())
        self.pick(20, 0)
        self.assertIsNone(v.childAt(upper))
        global_pos = v.mapToGlobal(upper)
        if self.app.screenAt(global_pos):
            self.assertIs(self.app.widgetAt(global_pos), v)
        QTest.mouseMove(v, upper)
        self.pump()
        self.assertEqual(t.overlay.cursor[1], "Tangent 1")
        QTest.mousePress(v, LEFT, pos=upper)
        QTest.mouseRelease(v, LEFT, pos=upper)
        self.pump()
        self.assertEqual(t.relations[-1]["type"], "tangent")
        self.assertGreater(t.solved[1]["y2"], 0)
        box, field, _ = t.dims.boxes["D1"]
        self.assertTrue(box.isVisible() and field.isEnabled())
        self.click(field)
        field.selectAll()
        self.type("18")
        self.assertAlmostEqual(t.solved[0]["diameter"], 20)
        self.key(ENTER)
        self.assertAlmostEqual(t.solved[0]["diameter"], 18)
        self.assertEqual((self.d.state(), self.d.depth), before)
        self.click(t.mode_bar.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_feature_first_locked_rectangle_cancel_and_rebuild(self):
        self.d.parameter("Span", "length", "120 mm")
        self.w.sync()
        before = self.d.state()
        caller = self.start("extrude")
        caller.set_value("end", "10 mm")
        self.click(caller.begin_section)
        t = enter_sketch(self, "rectangle", calibrated=True)
        self.pick(-60, -30)
        self.pick(58, 28, True)
        self.key(TAB)
        self.type("Span")
        self.key(TAB)
        self.type("64 mm")
        self.pick(37, 10, True)
        self.assertEqual(t.live.locked(), dict(width="Span", height="64 mm"))
        self.assertLess(dist(t.overlay.cursor[0], (60, 34)), 1e-8)
        self.key(ENTER)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(self.d.state(), before)
        self.click(t.ok)
        self.assertIs(self.w.editor, caller)
        self.assertEqual(caller.value("end"), "10 mm")
        self.assertEqual(caller.nested["args"]["dimensions"][0]["value"], "Span")
        self.click(caller.begin_section)
        p = self.w.editor
        p.dims.boxes["D1"][1].setText("15 mm")
        self.click(p.cancel)
        self.assertEqual(caller.nested["args"]["dimensions"][0]["value"], "Span")
        self.click(caller.ok)
        uid = self.v.selected
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 76800)
        self.d.parameter("Span", "length", "90 mm")
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 57600)
        self.d.undo()
        self.d.undo()
        self.assertEqual(self.d.state(), before)

    def test_signed_orientation_tab_entry_and_rapid_formula_update(self):
        self.d.parameter("Reach", "length", "1 in")
        self.w.sync()
        t = self.start("line")
        t.set_value("horizontal", "ABS.Y")
        self.v.camera = t.frame()
        t.infer.setChecked(True)
        self.pick(0, 0)
        self.pick(8, 7, True)
        self.type("25")
        self.key(TAB)
        self.type("-30")
        self.key(ENTER)
        self.assertEqual([r["type"] for r in t.relations], ["coincident"])
        self.assertEqual([r["type"] for r in t.dimensions], ["length", "angle"])
        self.assertEqual(t.navigator.entries["E1"].text(1), "Defined")
        self.assertAlmostEqual(t.solved[0]["y2"], -12.5)
        self.key(Qt.Key.Key_D)
        self.pick(10, -5.8)
        self.assertEqual(t.rapid.kind, "length")
        self.assertEqual(t.rapid.record, 0)
        self.type("Reach*2")
        self.key(ENTER)
        self.assertIs(self.w.editor, t)
        self.assertEqual(len(t.dimensions), 2)
        self.assertAlmostEqual(t.solved[0]["x2"], 25.4 * sqrt(3), places=6)
        self.assertAlmostEqual(t.solved[0]["y2"], -25.4, places=6)
        self.assertFalse(self.v.grab().isNull())
        self.click(t.ok)
        uid = self.v.selected
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 50.8)

    def test_navigator_moves_label_edits_and_stores_reference(self):
        self.start("sketch")
        t = enter_sketch(self, "rectangle", calibrated=True)
        self.pick(-20, -10)
        self.pick(20, 12)
        self.w.search("Rapid Dimension")
        self.pick(0, -10)
        self.assertEqual(t.rapid.kind, "width")
        self.type("48 mm")
        self.pick(0, -24)
        self.assertEqual(t.dimensions[0]["label_offset"], [0, 70])
        self.assertIn("height", t.dims.segments)
        self.w.command("rapid_dimension")
        self.click(t.rapid.reference)
        self.pick(-20, 2)
        self.click(t.rapid.apply)
        self.assertTrue(t.dims.boxes["D2"][1].isReadOnly())
        self.assertEqual(t.dims.boxes["D2"][1].text(), "22 mm")
        self.w.command("sketch_navigator")
        self.pump()
        nav = t.navigator
        self.assertTrue(nav.isVisible())
        nav.search.setText("width")
        self.assertTrue(nav.entries["D2"].isHidden())
        nav.search.clear()
        nav.tree.setCurrentItem(nav.entries["D1"])
        self.click(nav.edit)
        self.assertIs(self.app.focusWidget(), t.dims.boxes["D1"][1])
        self.key(Qt.Key.Key_Up)
        self.assertTrue(t.dims.boxes["D1"][1].text().startswith("49"))
        self.assertAlmostEqual(t.solved[0]["width"], 48)
        self.key(ESC)
        self.assertAlmostEqual(t.solved[0]["width"], 48)
        self.click(nav.edit)
        self.type("2 in")
        self.key(ENTER)
        self.assertAlmostEqual(t.solved[0]["width"], 50.8)
        caption = t.dims.boxes["D1"][0].findChild(QLabel)
        pos = caption.rect().center()
        QTest.mousePress(caption, LEFT, pos=pos)
        QTest.mouseRelease(caption, LEFT, pos=pos + QPoint(18, 12))
        self.pump()
        self.assertEqual(t.dimensions[0]["label_offset"], [18, 82])
        self.assertEqual(t.navigator.selected, "D1")
        self.click(t.ok)
        uid = self.v.selected
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Dimension.FCStd"
            self.d.save(path)
            opened = Document.open(path)
            try:
                self.assertAlmostEqual(opened.active.shapes[uid].BoundBox.XLength, 50.8)
                records = opened.design[opened.target]["features"][0]["args"]["dimensions"]
                self.assertEqual(records[0]["label_offset"], [18, 82])
                self.assertTrue(records[1]["reference"])
            finally:
                opened.close()

    def test_search_dispatch_cancel_bad_formula_and_constraint_recovery(self):
        before = self.d.state()
        self.w.search("Rapid Dimension")
        t = self.w.editor
        self.assertTrue(t.rapid.active)
        self.key(ESC)
        self.assertIs(self.w.editor, t)
        self.w.command("sketch_axes")
        self.assertFalse(t.show_axes)
        self.w.command("circle")
        self.pick(6, 4)
        self.pick(10, 4, True)
        self.type("0")
        self.key(ENTER)
        self.assertFalse(t.ok.isEnabled())
        self.assertIn("positive", t.feedback.text())
        self.key(ESC)
        self.assertFalse(t.live.locked())
        self.pick(10, 4)
        self.w.command("rapid_dimension")
        self.pick(10, 4)
        self.assertEqual(t.rapid.kind, "diameter")
        self.type("Wrong + 1 in")
        self.key(ENTER)
        self.assertEqual(t.dimensions, [])
        self.assertIn("Wrong", t.feedback.text())
        self.assertFalse(t.ok.isEnabled())
        self.type("8 mm")
        self.key(ENTER)
        t.dimensions.append(dict(type="radius", refs=["1"], value=6))
        t.rules.changed("D2")
        self.assertFalse(t.ok.isEnabled())
        self.assertEqual(t.navigator.failed, {0})
        self.assertEqual(t.navigator.tree.topLevelItem(0).text(0), "Issues")
        self.w.command("sketch_navigator")
        t.navigator.tree.setCurrentItem(t.navigator.entries["D2"])
        self.click(t.navigator.suppress)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.solved[0]["diameter"], 8)
        self.click(t.cancel)
        self.assertEqual(self.d.state(), before)

    def test_oriented_rectangle_keeps_parallel_sides_and_right_angles(self):
        t = self.start("rectangle")
        t.method.setCurrentIndex(t.method.findData("oriented"))
        self.pick(0, 0)
        self.pick(12, 10, True)
        self.type("20")
        self.key(TAB)
        self.type("30")
        self.key(ENTER)
        self.assertEqual(t.live.keys, ("height",))
        self.pick(0, 16, True)
        self.type("10")
        self.key(ENTER)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual([r["type"] for r in t.dimensions], ["length", "angle", "length"])
        t.dims.boxes["D1"][1].setText("25 mm")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        a, b, c, d = t.solved[0]["points"]
        self.assertAlmostEqual(dist(a, b), 25)
        self.assertAlmostEqual(dist(c, d), 25)
        self.assertAlmostEqual(dist(a, d), 10)
        self.assertAlmostEqual(dist(b, c), 10)
        self.assertAlmostEqual(dist(a, c), sqrt(25**2 + 10**2))
        self.assertAlmostEqual(b[1] - a[1], 12.5)

    def test_ambiguous_rapid_reference_requires_explicit_pick(self):
        t = self.start("line")
        self.pick(0, 0)
        self.pick(15, 0)
        self.w.command("rapid_dimension")
        self.pick(0, 0)
        self.assertEqual(t.rapid.selected, [])
        self.assertTrue(t.rapid.options.isVisible())
        self.assertIn("overlap", t.feedback.text())
        index = t.rapid.options.findData("1.start")
        self.assertGreater(index, 0)
        t.rapid.options.setCurrentIndex(index)
        t.rapid.options.activated.emit(index)
        self.pick(15, 0)
        self.assertEqual(t.rapid.kind, "distance")
        self.assertEqual(t.rapid.keys, ["1.start", "1.end"])
        self.type("25")
        self.key(ENTER)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.solved[0]["x2"] - t.solved[0]["x"], 25)

    def test_suggestions_ignore_midpoint_and_point_to_line_reference(self):
        t = self.start("line")
        t.infer.setChecked(False)
        self.pick(-15, 8)
        self.pick(15, 8)
        self.assertEqual(t.suggestions.currentData()["type"], "horizontal")
        self.click(t.skip_suggestion)
        self.assertFalse(t.relations)
        self.w.command("line")
        self.pick(0, 8)
        self.pick(7, 16)
        self.assertEqual(t.suggestions.currentData()["type"], "midpoint")
        self.click(t.keep_suggestion)
        self.assertTrue(t.relations[0]["inferred"])
        self.w.command("rapid_dimension")
        self.pick(7, 16)
        self.pick(10, 8)
        self.assertEqual(t.rapid.kind, "normal_distance")
        self.assertEqual(t.rapid.keys, ["2.end", "1"])
        self.click(t.rapid.reference)
        self.click(t.rapid.apply)
        self.assertEqual(t.dims.boxes["D1"][1].text(), "8 mm")
        self.assertIn("8 mm (ref)", t.rules.details.text())
