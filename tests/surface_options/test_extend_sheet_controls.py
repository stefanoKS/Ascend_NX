"""Extend Sheet keeps the driving field and the actual boundary picks usable."""

from PySide6.QtCore import QMimeData, QPoint, QPointF, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QStyle, QStyleOptionComboBox

from core.frames import basis
from core.organize import rename
from tests.command_windows.test_host import WindowCase
from ui.parameters.callout_controls import Caption
from . import test_extend_sheet_picks as sheets


class ExtendSheetControls(WindowCase):
    part = sheets.SheetBoundaries.part
    state = sheets.SheetBoundaries.state
    area = sheets.SheetBoundaries.area
    choose = sheets.SheetBoundaries.choose

    def pick(self, x, y):
        view = self.w.view
        at = view.project((x, y, 0)).toPoint()
        # Sending a click straight to the view can bypass an overlapping editor.
        receiver = view.childAt(at) or view
        here = receiver.mapFrom(view, at)
        QTest.mousePress(receiver, Qt.LeftButton, Qt.NoModifier, here)
        QTest.mouseRelease(receiver, Qt.LeftButton, Qt.NoModifier, here)
        self.pump()
        self.assertIs(receiver, view, (x, y, receiver.objectName()))

    def test_distance_edit_and_rearm_leave_both_sides_pickable(self):
        self.part()
        p = self.open("extend_sheet")
        self.host.resize(330, 560)
        self.pump()
        self.area(p, 500)
        self.assertTrue(p.dimensions.boxes["distance"][1].isVisible())
        self.pick(0, 7.4)
        self.area(p, 250)
        self.assertEqual(p.value("edges"), [["0", "5", "0"]])
        valid = p.change
        self.pick(10, 5)  # The internal seam cannot replace the first side.
        self.assertIs(p.change, valid)
        self.assertEqual(self.w.view.selection_marks, ((self.owner, "seed", (), (1,)),))
        self.click(p.edge_step.clear)
        self.assertFalse(p.ok.isEnabled())
        self.pick(20, 7.4)
        self.area(p, 250)
        self.assertEqual(p.value("edges"), [["20", "5", "0"]])
        self.click(self.w.intent.result)
        edit = p.dimensions.boxes["distance"][1]
        self.assertTrue(edit.isVisible())
        self.click(edit)
        edit.selectAll()
        QTest.keyClicks(edit, "6")
        QTest.keyClick(edit, Qt.Key_Return)
        self.pump()
        self.area(p, 260)
        self.click(self.w.intent.result)
        self.pick(0, 7.4)
        self.area(p, 320)
        self.assertEqual(self.state(), self.before)
        self.click(p.cancel)
        self.assertIsNone(self.w.view.dimensions)
        self.assertEqual(self.state(), self.before)
        self.w.select(self.owner)
        p = self.open("extend_sheet")
        self.pick(0, 7.4)
        self.area(p, 250)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_manual_drag_reset_and_zoomed_rim(self):
        self.part()
        p = self.open("extend_sheet")
        view = self.w.view
        box, edit, _ = p.dimensions.boxes["distance"]
        caption = box.findChild(Caption)
        before = box.geometry().center()
        start = caption.rect().center()
        shift = QPoint(80, 70)
        QTest.mousePress(caption, Qt.LeftButton, pos=start)
        QTest.mouseRelease(caption, Qt.LeftButton, pos=start + shift)
        self.pump()
        self.assertLessEqual((box.geometry().center() - before - shift).manhattanLength(), 3)
        QTest.mouseDClick(caption, Qt.LeftButton, pos=start)
        self.pump()
        self.assertNotIn("distance", p.dimensions.manual)
        # The sheet now fills the viewport. There is no space above or below
        # its projected bounds for both arrows and the editor.
        view.scale = view.height() * .09
        view.pan = QPointF(10 * view.scale + 54 - view.width() / 2, 0)
        view.changed.emit()
        self.pump()
        self.assertTrue(edit.isVisible())
        self.assertTrue(view.rect().contains(box.geometry()))
        self.pick(0, 5.7)
        self.area(p, 250)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_diagonal_boundary_does_not_pin_distance_under_selection_bar(self):
        self.part()
        p = self.open("extend_sheet")
        self.w.resize(920, 850)
        self.pump()
        view = self.w.view
        view.orient(basis((0, 0, 0), (1, 1, 0), (-1, 1, 0)))
        view.scale *= 2.5
        view.changed.emit()
        self.pump()
        box = p.dimensions.boxes["distance"][0]
        self.assertFalse(box.geometry().intersects(self.w.intent.geometry()))
        self.pick(0, 6.1)
        self.area(p, 250)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_rule_icons_and_text_fit_in_both_panel_sizes(self):
        self.part()
        p = self.open("extend_sheet")
        default = self.host.size()
        for lang, theme in (("en", "light"), ("ja", "dark"), ("ja", "light"), ("en", "dark")):
            self.w.appearance.apply(lang, theme)
            for size in (default, QSize(330, 560)):
                with self.subTest(lang=lang, theme=theme, size=size.width()):
                    self.host.resize(size)
                    self.pump()
                    self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
                    box = p.edge_rule
                    opt = QStyleOptionComboBox()
                    box.initStyleOption(opt)
                    room = box.style().subControlRect(
                        QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, box
                    )
                    for i in range(box.count()):
                        label = box.itemText(i)
                        self.assertFalse(box.itemIcon(i).isNull(), label)
                        need = box.fontMetrics().horizontalAdvance(label) + 4 + box.iconSize().width()
                        self.assertGreaterEqual(room.width(), need, label)
                    for key in ("end_plane", "extension_output"):
                        control = p.fields[key]
                        control.initStyleOption(opt)
                        room = control.style().subControlRect(
                            QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, control
                        )
                        text = control.currentText()
                        self.assertGreaterEqual(room.width(), control.fontMetrics().horizontalAdvance(text), text)
        self.choose(p.edge_rule, "Outer edges of faces")
        self.assertEqual(self.w.intent.rule.currentData(), "Outer edges of faces")
        self.pick(5, 5)
        self.area(p, 350)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_translated_boundary_count_and_result_keep_names_and_references(self):
        self.part()
        self.d.commit(rename(self.d, self.owner, "Joined"))
        self.w.sync()
        self.w.select(self.owner)
        before = self.state()
        p = self.open("extend_sheet")
        p.name.setText("Strip only")
        self.host.resize(330, 560)
        self.pump()
        out = p.fields["extension_output"]
        target = p.fields["target"]
        initial = p.change

        def switch(lang, theme):
            self.w.appearance.apply(lang, theme)
            self.pump()
            self.assertEqual(p.name.text(), "Strip only")
            self.assertEqual(target.currentText(), "Joined")
            self.assertEqual(target.currentData(), self.owner)
            self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)

        for lang, theme in (("ja", "dark"), ("en", "dark"), ("ja", "light")):
            switch(lang, theme)
            ja = lang == "ja"
            self.assertIs(p.change, initial)
            self.assertEqual(out.currentData(), "Joined")
            self.assertEqual(out.currentText(), "結合" if ja else "Joined")
            self.assertEqual(p.fields["keep_inputs"].text(), "入力ボディを保持" if ja else "Keep input bodies")
            self.assertEqual(self.w.intent.total.text(), "自由エッジ 全6個" if ja else "All 6 free edges")
            self.assertIn("自由エッジ 14個" if ja else "14 free edges", p.feedback.text())
        self.click(self.w.intent.result)
        self.assertIn("入力を選択", self.w.prompt.text())
        self.click(self.w.intent.result)
        self.assertEqual(self.w.intent.total.text(), "自由エッジ 全6個")
        self.pick(20, 5)
        self.area(p, 250)
        self.assertEqual(self.w.intent.total.text(), "エッジ 1 個")
        self.pick(10, 5)
        self.assertIn("自由エッジ", self.w.prompt.text())
        self.choose(p.fields["end_plane"], "ABS.YZ")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Strip only · ", p.feedback.text())
        self.assertIn("終了平面", p.feedback.text())
        p.fields["limit_offset"].setText("26 mm")
        self.pump()
        self.choose(out, "Strip only")
        self.area(p, 60)
        self.assertEqual(out.currentText(), "延長部のみ")
        switch("en", "light")
        self.assertEqual(out.currentText(), "Strip only")
        self.assertEqual(p.proposed["extension_output"], "Strip only")
        self.assertIn("1 face · 4 free edges", p.feedback.text())
        self.assertEqual(self.w.intent.total.text(), "1 edge")
        self.click(p.cancel)
        self.assertEqual(self.state(), before)

    def test_details_accept_multiline_input_and_tab_leaves_the_list(self):
        self.part()
        p = self.open("extend_sheet")
        self.click(p.edge_step.details)
        box = p.fields["edges"]
        self.host.activateWindow()
        box.setFocus()
        self.pump()
        self.assertTrue(box.hasFocus())
        data = QMimeData()
        data.setText("0, 5, 0")
        box.insertFromMimeData(data)
        QTest.keyClick(box, Qt.Key_Return)
        QTest.keyClicks(box, "20, 5, 0")
        self.pump()
        self.area(p, 300)
        QTest.keyClick(box, Qt.Key_Tab)
        self.pump()
        next_field = self.host.focusWidget()
        self.assertIsNotNone(next_field)
        self.assertIsNot(next_field, box)
        QTest.keyClick(next_field, Qt.Key_Backtab)
        self.pump()
        self.assertTrue(box.hasFocus())
        self.assertEqual(box.toPlainText(), "0, 5, 0\n20, 5, 0")
        self.area(p, 300)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)
