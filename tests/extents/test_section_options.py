"""Primary Extrude controls and the three-dot menu remain on the opening screen."""

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QDialogButtonBox

from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session


class SectionOptions(WindowCase):
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon
    choose = test_sketch_session.SketchSession.choose_visible

    def setUp(self):
        super().setUp()
        w = self.w
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1560, screen.width()-12), min(920, screen.height()-60))
        w.activateWindow()
        self.line = self.d.create("sketch", "Profile", plane="ABS.XY", elements=[
            dict(type="line", x=0, y=0, x2=20, y2=0)])
        w.sync()
        self.pump()
        self.before = self.d.state(), self.d.depth

    def tearDown(self):
        if self.app.activePopupWidget():
            self.app.activePopupWidget().close()
        super().tearDown()

    def assert_reachable(self, p, *controls):
        self.pump()
        view = p.scroll.viewport()
        for widget in controls:
            self.assertTrue(widget.isVisible())
            rect = QRect(widget.mapTo(view, widget.rect().topLeft()), widget.size())
            self.assertTrue(view.rect().contains(rect), (widget, rect, view.rect()))
            point = widget.mapToGlobal(widget.rect().center())
            self.assertIs(self.app.widgetAt(point), widget)

    def test_opening_layout_three_dots_and_direct_edge_controls(self):
        for language, theme in (("en", "light"), ("ja", "dark")):
            self.w.appearance.apply(language, theme)
            self.w.select("")
            p = self.ribbon("extrude")
            rows = p.extent_rows
            self.assertEqual(p.section_options.text(), "Section Options" if language == "en" else "断面オプション")
            self.assertFalse(p.section_options.isChecked())
            self.assertFalse(rows["sections"].isVisible())
            self.assertFalse(rows["section_keys"].isVisible())
            self.assert_reachable(p, rows["section"].more, p.begin_section,
                                  rows["direction"].select, p.fields["start"], p.fields["end"])
            if language == "ja":
                self.assertIn("曲線", p.feedback.text())
            self.press(rows["section"].more)
            box = rows["section"].options_dialog
            self.assertEqual(box.rule.currentData(), "Infer")
            self.choose(box.rule, "Single")
            self.choose(box.type, "curve")
            self.choose(box.subtype, "Circle")
            self.assertEqual(box.subtype.currentText(), "Circle" if language == "en" else "円")
            self.press(box.actions.button(QDialogButtonBox.Ok))
            self.assertEqual(self.w.filters.rules, {"curve": {"Circle"}})
            self.assertTrue(p.section_options.isChecked())
            self.assert_reachable(p, rows["section_keys"].more, rows["sections"].select)
            self.assertTrue(rows["section_keys"].property("collecting"))
            self.press(p.cancel)
            self.assertEqual(self.before, (self.d.state(), self.d.depth))

    def test_explicit_fold_and_saved_host_size_survive_reopening(self):
        w = self.w
        cell = w.tree.indexFromItem(w.items[self.line], 0)
        w.tree.scrollTo(cell)
        self.pump()
        self.press(w.tree.viewport(), w.tree.visualRect(cell).center())
        p = self.ribbon("extrude")
        self.assert_reachable(p, p.fields["section"], p.fields["end"])
        self.assertEqual(p.proposed["output"], "Sheet")
        self.press(p.section_options)
        self.assert_reachable(p, p.extent_rows["sections"].more, p.extent_rows["section_keys"].more)
        self.press(p.section_options)
        self.assertFalse(p.extent_rows["sections"].isVisible())
        self.assert_reachable(p, p.fields["end"])
        self.host.resize(330, 465)
        self.pump()
        size = self.host.size()
        self.press(p.cancel)
        p = self.ribbon("extrude")
        self.assertEqual(self.host.size(), size)
        self.press(p.cancel)
        self.assertEqual(self.before, (self.d.state(), self.d.depth))
