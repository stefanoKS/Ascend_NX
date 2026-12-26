"""G4 regressions for wrong-target edits and lost point inputs in the Qt workspace."""

import unittest

from PySide6.QtCore import Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ui.window import Window


class DatumInteraction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.show()
        self.tree = self.w.tree
        self.d = self.w.doc
        self.first = self.d.add("point", "First", xyz=(3, 5, 7))
        self.second = self.d.add("point", "Second", xyz=(10, 0, 0))
        self.w.sync()
        self.app.processEvents()
        self.pick(self.first)

    def tearDown(self):
        if hasattr(self.w, "popup"):
            self.w.popup.close()
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, widget, pos=None):
        self.assertTrue(widget.isEnabled())
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=pos or widget.rect().center())
        self.app.processEvents()

    def pick(self, uid):
        item = self.w.items[uid]
        self.tree.scrollToItem(item)
        self.app.processEvents()
        self.click(self.tree.viewport(), self.tree.visualItemRect(item).center())

    def find_mirror(self):
        finder = self.w.finder
        self.click(finder)
        QTest.keyClicks(finder, "mirror point")
        QTest.keyClick(finder, Qt.Key.Key_Return)
        self.app.processEvents()

    def test_keyboard_and_context_menu_target_the_indicated_datum(self):
        w = self.w
        with self.subTest(action="Down then Edit"):
            QTest.keyClick(self.tree, Qt.Key.Key_Down)
            self.app.processEvents()
            self.assertIs(self.tree.currentItem(), w.items[self.second])
            modeling = next(i for i in range(w.tabs.count()) if w.tabs.tabText(i) == "Modeling")
            self.click(w.tabs, w.tabs.tabRect(modeling).center())
            self.click(w.ribbon_buttons["edit"])
            self.assertEqual(w.editor.name.text(), "Second")
            self.assertEqual(w.view.selected, self.second)

        w.cancel()
        self.pick(self.first)
        with self.subTest(action="Right click Second then Edit"):
            viewport = self.tree.viewport()
            pos = self.tree.visualItemRect(w.items[self.second]).center()
            QTest.mouseClick(viewport, Qt.MouseButton.RightButton, pos=pos)
            self.app.processEvents()
            # Offscreen Qt lacks the window manager's native context-menu event.
            if not hasattr(w, "popup") or not w.popup.isVisible():
                event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, viewport.mapToGlobal(pos))
                self.app.sendEvent(viewport, event)
                self.app.processEvents()
            edit = next(a for a in w.popup.actions() if a.text() == "Edit")
            self.click(w.popup, w.popup.actionGeometry(edit).center())
            self.assertEqual(w.editor.name.text(), "Second")
            self.assertEqual(w.view.selected, self.second)

    def test_finder_alias_preserves_a_running_point_command(self):
        self.click(self.w.ribbon_buttons["point"])
        editor = self.w.editor
        field = editor.fields["xyz"][0]
        field.selectAll()
        QTest.keyClicks(field, "23")
        preview = editor.change
        self.find_mirror()
        self.assertIs(self.w.editor, editor)
        self.assertEqual(editor.mode.currentData(), "xyz")
        self.assertEqual(field.text(), "23")
        self.assertEqual(self.w.view.result.frames[preview.uid].o, (23, 0, 0))
        self.assertEqual(self.d.depth, 2)

    def test_mirror_uses_picked_plane_after_point_preselection(self):
        self.find_mirror()
        editor = self.w.editor
        self.assertEqual(editor.fields["source"].currentData(), self.first)
        self.pick("ABS.YZ")
        self.assertEqual(editor.fields["plane"].currentData(), "ABS.YZ")
        self.click(editor.ok)
        self.assertEqual(self.d.ref(self.w.view.selected).o, (-3, 5, 7))
        self.assertEqual(self.d.depth, 3)

    def test_fit_ignores_datums_disabled_by_display_controls(self):
        w = self.w
        remote = self.d.add("point", "Remote", parent="ABS", xyz=(100000, 0, 0))
        axis = self.d.add("axis", "Far axis", mode="direction", first=remote, direction=(1, 0, 0))
        plane = self.d.add("plane", "Far plane", mode="offset", plane="ABS.XY", distance=100000)
        w.sync()
        self.pick(remote)
        w.visibility("toggle")
        w.toggle("axes")
        w.toggle("planes")
        self.click(w.ribbon_buttons["fit"])
        drawn = {uid for _, uid, _ in w.view.hits}
        self.assertTrue({self.first, self.second} <= drawn)
        self.assertFalse({remote, axis, plane} & drawn)
        scale, focus = w.view.scale, w.view.focus

        # Hiding the same objects individually leaves the displayed scene identical.
        for uid in (axis, plane):
            self.pick(uid)
            w.visibility("toggle")
        self.click(w.ribbon_buttons["fit"])
        self.assertEqual(drawn, {uid for _, uid, _ in w.view.hits})
        self.assertAlmostEqual(scale, w.view.scale)
        self.assertEqual(focus, w.view.focus)
