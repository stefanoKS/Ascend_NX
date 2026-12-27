"""Exercise real tools through the workbench and the modeless command host."""

from unittest import TestCase

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QToolButton

from assembly.actions import add_component
from ui.window import Window


class ObservedWindow(Window):
    cancellations = 0

    def cancel(self):
        self.cancellations += 1
        return super().cancel()


class WindowCase(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = ObservedWindow()
        self.host = self.w.command_host
        self.d = self.w.doc
        self.w.show()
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
        self.app.processEvents()

    def open(self, command):
        self.w.command(command)
        self.pump()
        panel = self.w.editor
        self.assertIsNotNone(panel, self.w.prompt.text())
        self.assertIs(panel, self.host.panel)
        self.assertTrue(panel.isVisible())
        self.assertTrue(self.host.isVisible())
        self.assertFalse(self.host.isModal())
        self.assertTrue(self.w.view.isEnabled())
        return panel

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.prompt.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.pump()

    def assert_footer(self, panel):
        for button in (panel.ok, panel.apply, panel.cancel):
            if button.isVisible():
                self.assertTrue(self.host.rect().contains(button.mapTo(self.host, button.rect().bottomRight())))
                self.assertFalse(panel.scroll.isAncestorOf(button))
                self.assertFalse(button.visibleRegion().isEmpty())

    def section(self, panel, name):
        return next(b for b in panel.findChildren(QToolButton) if b.accessibleName() == name)


class CommandWindows(WindowCase):
    def test_small_window_leaves_the_model_center_available_for_picking(self):
        self.w.resize(810, 740)
        self.pump()
        view = self.w.view
        host = self.host
        panel = self.open("extrude")
        center = view.mapToGlobal(view.rect().center())
        self.assertLess(host.frameGeometry().right(), center.x() - 70)
        self.assertTrue(host.screen().availableGeometry().contains(host.frameGeometry()))
        chosen = host.pos() + QPoint(36, 0)
        host.move(chosen)
        self.click(panel.cancel)
        self.open("extrude")
        self.assertEqual(host.pos(), chosen)
        host.recover()
        self.pump()
        self.assertLess(host.frameGeometry().right(), center.x() - 70)

    def test_start_from_ribbon_edit_by_search_and_recover(self):
        self.assertFalse(self.host.isVisible())
        self.click(self.w.ribbon_buttons["extrude"])
        p = self.w.editor
        self.assertIs(self.host.panel, p)
        self.assertTrue(p.heading.isHidden())
        self.assertEqual(self.host.windowTitle(), p.heading.text())
        self.assertEqual(float(p.value("end")), 25)
        self.click(p.begin_section)
        self.w.editor.set_element("rectangle", x=0, y=0, width=30, height=20)
        self.click(self.w.editor.ok)
        uid = p.change.uid
        self.click(p.ok)
        self.w.select(uid)
        self.w.search("Edit")
        self.pump()
        edit = self.w.editor
        self.assertIs(self.host.panel, edit)
        self.assertEqual(edit.uid, uid)
        edit.set_value("end", "17 mm")
        preview = edit.change
        before = self.d.state(), self.d.depth, self.w.view.camera
        for i in range(self.w.tabs.count()):
            self.w.tabs.setCurrentIndex(i)
            self.pump()
        self.w.command("toggle_dialog")
        self.w.command("recover_dialog")
        self.assertIs(self.w.editor, edit)
        self.assertIs(edit.change, preview)
        self.assertEqual(edit.value("end"), "17 mm")
        self.click(edit.cancel)
        self.assertEqual((self.d.state(), self.d.depth, self.w.view.camera), before)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 30 * 20 * 25)

    def test_collapse_preserves_conditional_fields_and_preview(self):
        p = self.open("extrude")
        limits = self.section(p, "Limits")
        p.set_value("start", "3 mm")
        self.click(limits)
        self.assertFalse(p.fields["start"].isVisible())
        p.set_value("limit", "Symmetric")
        self.assertFalse(p.form.isRowVisible(p.fields["start"]))
        self.click(limits)
        self.assertFalse(p.fields["start"].isVisible())
        p.set_value("limit", "Value")
        self.assertTrue(p.fields["start"].isVisible())
        self.assertEqual(p.value("start"), "3 mm")
        self.click(limits)
        self.click(p.begin_section)
        self.click(self.w.editor.cancel)
        self.assertFalse(limits.isChecked())
        self.assertFalse(p.fields["start"].isVisible())
        self.click(limits)
        self.assertEqual(p.value("start"), "3 mm")
        self.assertEqual(p.form.labelForField(p.fields["start"]).text(), "Start")

    def test_extract_geometry_shared_context_scroll_and_focus(self):
        d = self.d
        first = d.commit(add_component(d, "Housing-L", new_name="Housing"))
        definition = d.design["root"]["components"][0]["definition"]
        d.commit(add_component(d, "Housing-R", definition))
        d.make_work_part(first)
        uid = d.create("block", "Stock", length=30, width=20, height=10)
        self.w.sync()
        self.w.select(uid)
        before = d.state(), d.depth, d.work
        self.w.search("extract region")
        self.pump()
        p = self.w.editor
        self.assertEqual(p.kind, "extract_geometry")
        self.assertIn("Housing-L", p.target.text())
        self.assertIn("Housing-R", p.target.text())
        self.host.resize(312, 354)
        p.set_value("face", ["Right"])
        p.set_value("boundary_faces", ["Top", "Bottom"])
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("1000", p.feedback.text())
        self.assertTrue(p.source_step.isVisible())
        self.assertFalse(p.source_step.details.isChecked())
        self.assertFalse(p.fields["face"].isVisible())
        self.click(p.source_step.details)
        self.assertTrue(p.fields["face"].isVisible())
        self.click(self.section(p, "Source"))
        self.assertFalse(p.source_step.isVisible())
        self.assertTrue(p.target.isVisible())
        self.assertFalse(p.fields["face"].isVisible())
        p.set_value("associative", False)
        self.assertFalse(p.fields["face"].isVisible())
        self.click(self.section(p, "Source"))
        self.assertTrue(p.source_step.isVisible())
        self.assertTrue(p.source_step.details.isChecked())
        self.assertEqual(p.value("boundary_faces"), ["Top", "Bottom"])
        self.assertTrue(p.fields["face"].isVisible())
        self.host.activateWindow()
        p.fields["name"].setFocus()
        self.pump()
        self.assertTrue(p.fields["name"].hasFocus())
        QTest.keyClicks(p.fields["name"], "ABC")
        self.pump()
        self.assertTrue(p.fields["name"].hasFocus())
        self.assertTrue(p.value("name").endswith("ABC"))
        self.assert_footer(p)
        self.host.close()
        self.assertEqual((d.state(), d.depth, d.work), before)

    def test_edge_blend_scroll_and_reopen_settings(self):
        uid = self.d.create("block", "Stock", length=30, width=20, height=10)
        self.w.sync()
        self.w.select(uid)
        p = self.open("fillet")
        self.assertTrue(p.edge_note.isVisible())
        self.assertFalse(p.fields["stop_short"].isVisible())
        self.click(self.section(p, "Stop short of corner"))
        p.set_value("stop_short", True)
        self.assertTrue(p.fields["start_stop"].isVisible())
        p.set_value("start_stop", "2 mm")
        self.click(self.section(p, "Stop short of corner"))
        self.assertFalse(p.fields["start_stop"].isVisible())
        self.click(self.section(p, "Stop short of corner"))
        self.assertEqual(p.value("start_stop"), "2 mm")
        self.host.resize(302, 320)
        self.pump()
        self.assert_footer(p)
        self.assertFalse(any(w.isVisible() for w in p.findChildren(QLabel, "heading")))

    def test_datum_dock_move_resize_collapse_recover(self):
        before = self.d.state(), self.d.depth, self.w.view.camera
        p = self.open("plane")
        p.name.setText("Pending plane")
        h = self.host
        self.assertTrue(h.isFloating())
        self.assertIn("Plane", h.windowTitle())
        self.assertTrue(self.w.view.isVisible())
        start = h.pos()
        QTest.mousePress(h.bar, Qt.LeftButton, pos=QPoint(90, 12))
        QTest.mouseMove(h.bar, QPoint(45, 12))
        QTest.mouseRelease(h.bar, Qt.LeftButton, pos=QPoint(90, 12))
        self.pump()
        self.assertNotEqual(h.pos(), start)
        h.resize(min(412, h.screen().availableGeometry().width()), 365)
        self.pump()
        self.assertGreater(p.width(), 338)
        self.assert_footer(p)
        expanded = h.size()
        self.click(h.bar.collapse)
        self.assertFalse(p.isVisible())
        self.assertLess(h.height(), expanded.height())
        self.click(h.bar.collapse)
        self.assertEqual(h.size(), expanded)
        self.click(h.bar.dock)
        self.assertFalse(h.isFloating())
        self.assert_footer(p)
        self.click(h.bar.dock)
        self.assertTrue(h.isFloating())
        h.move(-5000, -5000)
        h.hide()
        h.recover()
        self.pump()
        self.assertTrue(h.screen().availableGeometry().contains(h.frameGeometry()))
        self.assertTrue(p.isVisible())
        self.assertEqual(p.name.text(), "Pending plane")
        self.assertEqual((self.d.state(), self.d.depth, self.w.view.camera), before)

    def test_nested_close_and_escape_cancel_once(self):
        h = self.host
        before = self.d.state(), self.d.depth
        p = self.open("extrude")
        p.set_value("end", "13 mm")
        self.click(p.begin_section)
        self.assertIs(self.w.caller, p)
        self.assertFalse(p.isVisible())
        self.assertFalse(h.bar.reset.isEnabled())
        count = self.w.cancellations
        self.click(h.bar.findChild(QToolButton, "commandClose"))
        self.assertEqual(self.w.cancellations, count + 1)
        self.assertIs(self.w.editor, p)
        self.assertTrue(p.isVisible())
        self.assertEqual(p.value("end"), "13 mm")
        self.click(p.begin_section)
        self.w.editor.set_element("rectangle", x=0, y=0, width=30, height=20)
        self.click(self.w.editor.ok)
        self.assertIs(self.w.editor, p)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.value("end"), "13 mm")
        count = self.w.cancellations
        QTest.keyClick(p.fields["end"], Qt.Key_Escape)
        self.pump()
        self.assertEqual(self.w.cancellations, count + 1)
        self.assertIsNone(self.w.editor)
        self.assertFalse(h.isVisible())
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_assembly_width_scrolling_and_hidden_apply(self):
        p = self.open("seat_components")
        self.assertTrue(p.apply.isHidden())
        self.assertEqual(self.host.width(), min(423, self.host.screen().availableGeometry().width()))
        self.host.resize(330, 310)
        self.pump()
        self.assert_footer(p)
        bar = p.scroll.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        bar.setValue(bar.maximum())
        self.pump()
        self.assert_footer(p)
        self.w.command("toggle_dialog")
        self.w.command("recover_dialog")
        self.pump()
        self.assertTrue(p.isVisible())
        self.assertTrue(p.apply.isHidden())
        self.click(p.cancel)
        self.assertIsNone(self.w.editor)

    def test_docked_escape_restores_the_same_workspace(self):
        h = self.host
        p = self.open("csys")
        h.set_docked(True)
        self.pump()
        self.assertFalse(h.grip.isVisible())
        self.assert_footer(p)
        count = self.w.cancellations
        QTest.keyClick(p.name, Qt.Key_Escape)
        self.pump()
        self.assertEqual(self.w.cancellations, count + 1)
        self.assertIsNone(self.w.editor)
        self.assertFalse(h.isVisible())
        measure = self.open("measure")
        self.assertFalse(h.isFloating())
        self.assertTrue(measure.cancel.isVisible())
        self.assertEqual(measure.cancel.text(), "Close")
        self.click(measure.cancel)
        self.assertIsNone(self.w.editor)
        self.assertEqual(self.d.depth, 0)

    def test_wide_table_grip_and_remembered_dimensions(self):
        h = self.host
        p = self.open("expressions")
        self.assertTrue(h.grip.isVisible())
        self.assertTrue(p.grid.isVisible())
        self.assertEqual(h.width(), min(442, h.screen().availableGeometry().width()))
        h.resize(322, 329)
        self.pump()
        self.assert_footer(p)
        size = h.size()
        self.click(p.cancel)
        other = self.open("block")
        self.click(other.cancel)
        again = self.open("expressions")
        self.assertEqual(h.size(), size)
        self.assert_footer(again)

    def test_apply_twice_failed_preview_reset_and_undo(self):
        before = self.d.state(), self.d.depth
        p = self.open("block")
        p.set_value("length", "30 mm")
        self.click(p.apply)
        self.assertIs(p, self.w.editor)
        p.set_value("name", "Second")
        p.set_value("x", "60 mm")
        p.set_value("length", "-4 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.apply.isEnabled())
        self.assertEqual(p.value("name"), "Second")
        self.assertEqual(self.d.depth, before[1] + 1)
        p.set_value("length", "36 mm")
        self.click(p.apply)
        self.assertEqual(self.d.depth, before[1] + 2)
        p.set_value("length", "77 mm")
        self.click(self.host.bar.reset)
        self.assertNotEqual(self.w.editor.value("length"), "77 mm")
        self.host.close()
        self.pump()
        self.assertIsNone(self.w.editor)
        self.assertEqual(self.d.depth, before[1] + 2)
        self.d.undo()
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), before)
