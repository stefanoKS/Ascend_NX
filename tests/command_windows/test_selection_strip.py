"""A graphics selection control must receive its own clicks beside a floating command."""
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from tests.command_windows.test_host import WindowCase
from tests.surface_options import test_extend_sheet_picks as sheet


class SelectionStrip(WindowCase):
    part = sheet.SheetBoundaries.part
    state = sheet.SheetBoundaries.state

    def open_sheet(self):
        self.part()
        self.window = self.open("extend_sheet")
        self.bar, self.view = self.w.intent, self.w.view
        self.initial = self.bar.rule.currentData(), self.view.selection_marks
        self.assertTrue(self.bar.pointer.isVisible())

    def check_targets(self):
        self.pump()
        b, v, h = self.bar, self.view, self.host
        self.assertEqual(self.initial, (b.rule.currentData(), v.selection_marks))
        self.assertEqual(self.before, self.state())
        self.assertTrue(self.window.ok.isEnabled())
        self.assertFalse(b.geometry().intersects(b.pointer.geometry()))
        if b.available_strip().width() >= 345:
            self.assertGreaterEqual(b.rule.width(), 140)
        for wid in (b.pointer.button, b.rule, b.options, b.back, b.reverse, b.result):
            if not wid.isVisible():
                continue
            with self.subTest(control=wid.accessibleName(), size=v.size()):
                rect = QRect(wid.mapToGlobal(QPoint()), wid.size())
                self.assertTrue(QRect(v.mapToGlobal(QPoint()), v.size()).contains(rect), rect)
                if h.isFloating():
                    self.assertFalse(rect.intersects(h.frameGeometry()), (rect, h.frameGeometry()))
                if self.app.screenAt(rect.center()) is not None:
                    hit = self.app.widgetAt(rect.center())
                    self.assertTrue(hit is wid or (hit and wid.isAncestorOf(hit)), (hit, rect))

    def test_resize_over_open_command_then_open_options(self):
        self.open_sheet()
        # Cover a manually positioned window as well as the default anchor.
        self.host.move(self.view.mapToGlobal(QPoint(6, 6)))
        for width in (1400, 1280, 1150, 1024, 920, 1400):
            self.w.resize(width, 850)
            self.check_targets()
        self.w.resize(1024, 850)
        self.pump()
        self.click(self.bar.options)
        popup = self.bar.source_row().options_dialog
        self.assertTrue(popup.isVisible())
        self.assertEqual(self.initial[0], popup.rule.currentData())
        QTest.keyClick(popup, Qt.Key_Escape)
        self.check_targets()
        self.w.cancel()
        self.pump()
        self.assertFalse(self.bar.isVisible() or self.bar.pointer.isVisible())
        self.assertEqual(self.before, self.state())

    def test_default_host_leaves_the_central_free_edge_available(self):
        self.open_sheet()
        v = self.view
        v.fit()
        self.pump()
        at = v.project((0, 5, 0)).toPoint()
        pt = v.mapToGlobal(at)
        self.assertFalse(self.host.frameGeometry().contains(pt))
        if self.app.screenAt(pt) is not None:
            self.assertIs(self.app.widgetAt(pt), v)
        QTest.mouseClick(v, Qt.LeftButton, pos=at)
        self.pump()
        shape = self.window.change.model.parts[self.d.target].shapes[self.window.change.uid]
        self.assertAlmostEqual(shape.Area, 250)
        self.click(self.window.cancel)
        self.assertEqual(self.before, self.state())

    def test_drag_and_resize_host_on_each_side_then_dock(self):
        self.open_sheet()
        for w in (1400, 1100, 970):
            self.w.resize(w, 720)
            self.pump()
            for x in (6, self.view.width()-self.host.width()-6,
                      (self.view.width()-self.host.width())//2):
                self.host.move(self.view.mapToGlobal(QPoint(x, 6)))
                self.check_targets()
        self.w.resize(1400, 850)
        self.host.resize(455, 540)
        self.check_targets()
        for dock in (True, False):
            self.host.set_docked(dock)
            self.check_targets()
        self.w.cancel()
        self.assertEqual(self.before, self.state())

    def test_right_hand_dialog_and_themes_preserve_pointer_and_targets(self):
        self.open_sheet()
        for lang, theme in (("ja", "dark"), ("en", "light")):
            self.w.appearance.apply(lang, theme)
            self.pump()
            self.host.move(self.view.mapToGlobal(QPoint(self.view.width()-self.host.width()-8,6)))
            self.check_targets()
            self.host.move(self.view.mapToGlobal(QPoint(0,90)))
            self.check_targets()
            self.w.resize(1140, 850)
            self.pump()
            self.host.move(self.view.mapToGlobal(QPoint(8, 7)))
            self.check_targets()
        self.click(self.window.cancel)
        self.assertEqual(self.before, self.state())

    def test_type_button_without_rule_bar_avoids_the_dialog(self):
        self.w.resize(1060, 820)
        self.pump()
        p = self.open("plane")
        step = p.steps[p.active]
        self.click(step.target)
        self.assertFalse(self.w.intent.isVisible())
        v, pointer = self.w.view, self.w.intent.pointer
        self.assertTrue(pointer.isVisible())
        for x in (6, v.width()-self.host.width()-6):
            self.host.move(v.mapToGlobal(QPoint(x, 6)))
            self.pump()
            self.assertTrue(v.rect().contains(pointer.geometry()))
            rect = QRect(pointer.mapToGlobal(QPoint()), pointer.size())
            self.assertFalse(self.host.frameGeometry().intersects(rect))
        self.click(p.cancel)
        self.assertFalse(pointer.isVisible())
