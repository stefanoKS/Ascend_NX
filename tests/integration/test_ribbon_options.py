"""Exercise the corner control independently of document history and model files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from ui.window import Window, NAMES, TABS


class RibbonLayouts(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)/"ribbon-layouts.json"
        override = patch("ui.shell.ribbon_options.profile_path", return_value=self.path)
        override.start()
        self.addCleanup(override.stop)
        self.w = self.launch()
        self.opts = self.w.ribbon_options

    def launch(self):
        window = Window()
        self.addCleanup(self.finish, window)
        window.resize(1366, 770)
        window.show()
        self.app.processEvents()
        return window

    def finish(self, w):
        if getattr(w, "popup", None):
            w.popup.close()
        while w.editor:
            w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        self.app.processEvents()

    def group(self, name):
        self.opts.populate()
        return next(a.menu() for a in self.opts.menu.actions() if a.text() == name)

    def test_menu_checkmark_persists_and_hidden_command_is_still_searchable(self):
        w, o = self.w, self.opts
        for width in (1000, 1366, 1920):
            w.resize(width, 790)
            self.app.processEvents()
            self.assertLessEqual(w.ribbon.width()-o.button.geometry().right(), 3)
            self.assertLessEqual(w.ribbon.height()-o.button.geometry().bottom(), 3)
            self.assertIs(w.ribbon.childAt(o.button.geometry().center()), o.button)
        a = next(a for a in self.group("Base").actions() if a.data()=="extrude")
        self.assertTrue(a.isChecked())
        a.trigger()
        self.assertNotIn("extrude", w.ribbon_buttons)
        self.assertTrue(self.path.is_file())
        w.search("Extrude")
        self.assertEqual(w.editor.kind, "extrude")
        # A role edits an individual placement, not every use of the command.
        other = self.launch()
        self.assertNotIn("extrude", other.ribbon_buttons)
        other.tabs.setCurrentIndex(1)
        self.assertIn("extrude", other.ribbon_buttons)
        other.ribbon_options.set_commands("Home", ["extrude"], True)
        other.tabs.setCurrentIndex(0)
        self.assertIn("extrude", other.ribbon_buttons)

    def test_group_changes_during_a_preview_preserve_values_camera_and_history(self):
        w, o = self.w, self.opts
        w.command("block")
        p = w.editor
        p.set_value("length", "38 mm")
        current = p.change
        before = w.doc.depth, w.view.camera, w.view.pan, w.view.scale, w.view.selected
        next(a for a in self.group("Construction").actions() if a.text()=="Hide group").trigger()
        self.assertFalse({"plane","csys","sketch"} & w.ribbon_buttons.keys())
        self.assertTrue(o.set_tab("Home", False))
        self.assertNotEqual(o.current_tab(), "Home")
        self.assertTrue(o.toggle())
        self.assertTrue(w.ribbon.isHidden())
        self.assertTrue(o.toggle())
        self.assertTrue(o.reset())
        self.assertTrue(w.tabs.isTabVisible(0))
        self.assertIs(w.editor, p)
        self.assertIs(p.change, current)
        self.assertEqual(p.value("length"), "38 mm")
        self.assertEqual(before, (w.doc.depth, w.view.camera, w.view.pan, w.view.scale, w.view.selected))
        w.cancel()
        self.assertEqual(w.doc.depth,0)

    def test_layout_roles_reset_and_failed_write(self):
        w, o = self.w, self.opts
        self.assertTrue(o.new_role("Tool design"))
        self.assertTrue(o.set_commands("Home", ["fillet","extract_geometry"], False))
        self.assertTrue(o.set_tab("Curve", False))
        self.assertFalse(o.new_role("Tool DESIGN"))
        self.assertFalse(o.new_role("    "))
        self.assertTrue(o.activate("Modeling"))
        self.assertTrue(w.tabs.isTabVisible(2))
        self.assertIn("fillet", w.ribbon_buttons)
        self.assertTrue(o.activate("Tool design"))
        self.assertFalse(w.tabs.isTabVisible(2))
        self.assertNotIn("fillet", w.ribbon_buttons)
        old = self.path.read_bytes()
        o.path = self.path/"not-a-directory"
        self.assertFalse(o.reset())
        self.assertEqual(old, self.path.read_bytes())
        self.assertNotIn("fillet", w.ribbon_buttons)
        o.path = self.path
        self.assertTrue(o.reset("Home"))
        self.assertIn("fillet", w.ribbon_buttons)
        self.assertFalse(w.tabs.isTabVisible(2))
        self.assertTrue(o.reset())
        self.assertTrue(w.tabs.isTabVisible(2))

    def test_bad_profile_and_last_visible_tab(self):
        self.path.write_text("{bad", encoding="utf-8")
        w = self.launch()
        self.assertIn("Could not load", w.ribbon_options.button.toolTip())
        self.assertEqual(self.path.read_text(encoding="utf-8"),"{bad")
        for tab in w.ribbon_options.general[1:]:
            self.assertTrue(w.ribbon_options.set_tab(tab, False))
        self.assertFalse(w.ribbon_options.set_tab("Home",False))
        self.assertTrue(w.tabs.isTabVisible(0))
        w.select("ABS.XY")
        w.command("sketch")
        self.assertEqual(w.ribbon_options.current_tab(),"Home")
        QTest.mouseClick(w.editor.ok, Qt.LeftButton)
        self.assertEqual(w.ribbon_options.current_tab(),"Sketch")
        self.assertTrue(w.ribbon_options.set_commands("Sketch", ["arc"], False))
        w.cancel()
        self.assertEqual(w.ribbon_options.current_tab(),"Home")

    def test_canonical_routes_and_find_icons(self):
        w = self.w
        self.assertIn(("Home", "Base", "More", "Copy"),w.paths["extract_geometry"])
        self.assertIn(("Home", "Base"),w.paths["fillet"])
        self.assertIn(("Assembly", "Position"),w.paths["move_component"])
        self.assertEqual(set(w.paths), set(" ".join(g for groups in TABS.values() for g in groups).split()))
        model = w.finder.completer().model()
        idx = model.index(list(NAMES).index("extract_geometry"), 0)
        self.assertEqual(idx.data(), NAMES["extract_geometry"])
        self.assertFalse(idx.data(Qt.DecorationRole).isNull())
        self.assertIn("Copy", idx.data(Qt.UserRole))
        w.command("block")
        p = w.editor
        QTest.mouseClick(w.finder, Qt.LeftButton)
        QTest.keyClicks(w.finder, "extrude")
        QTest.keyClick(w.finder, Qt.Key_Return)
        self.app.processEvents()
        self.assertIs(w.editor,p)
        self.assertEqual(w.doc.depth,0)
