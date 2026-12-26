"""Keep quick access user-specific, independent of design history."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import FreeCAD  # noqa: F401
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from ui.window import Window


class Favorites(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"quick-commands.json"
        p=patch("ui.shell.favorites.profile_path",return_value=self.path)
        p.start()
        self.addCleanup(p.stop)
        self.w=self.window()

    def window(self):
        w=Window()
        def close():
            w.cancel()
            w.doc.saved=w.doc.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()
        self.addCleanup(close)
        w.show()
        self.app.processEvents()
        return w

    def test_saved_order_and_shortcut_run_one_command(self):
        w=self.w
        d=w.doc
        state=d.state()
        w.favorites.assign([("block","Ctrl+Alt+B"),("extrude","")])
        self.assertEqual(d.state(),state)
        self.assertFalse(d.dirty)
        w.favorites.fill()
        self.assertEqual(w.favorites.menu.actions()[0].text(),"Block\tCtrl+Alt+B")
        w2=self.window()
        self.assertEqual(w2.favorites.rows,w.favorites.rows)
        w2.activateWindow()
        self.app.processEvents()
        QTest.keyClick(w2,Qt.Key_B,Qt.ControlModifier|Qt.AltModifier)
        self.app.processEvents()
        self.assertIsNotNone(w2.editor)
        self.assertEqual(w2.editor.kind,"block")
        w2.cancel()
        self.assertFalse(w2.doc.dirty)

    def test_block_conflicts_and_keep_existing_profile(self):
        f=self.w.favorites
        f.toggle("swept")
        contents=self.path.read_bytes()
        for rows in ([("hole","Ctrl+S")],[("block","F6"),("hole","F6")],[("extrude","7")],[("x","")],[("block","Ctrl+V")]):
            with self.assertRaises(ValueError):
                f.assign(rows)
        self.assertEqual(self.path.read_bytes(),contents)
        self.assertEqual(f.rows,[("swept","")])
        self.path.write_text("invalid",encoding="utf8")
        self.assertEqual(self.window().favorites.rows,[])

    def test_edit_cancel_order_and_persist_without_losing_preview(self):
        w=self.w
        w.command("extrude")
        preview=w.editor
        w.favorites.toggle("helix")
        w.favorites.edit("sweep")
        dlg=w.favorites.dialog
        dlg.add()
        dlg.move(-1)
        dlg.key.setKeySequence(QKeySequence("Ctrl+Alt+Q"))
        dlg.reject()
        self.assertEqual(w.favorites.rows,[("helix","")])
        self.assertIs(w.editor,preview)
        w.favorites.edit("sweep")
        dlg=w.favorites.dialog
        dlg.add()
        dlg.move(-1)
        dlg.key.setKeySequence(QKeySequence("F2"))
        dlg.save()
        self.assertIn("assigned",dlg.feedback.text())
        dlg.key.setKeySequence(QKeySequence("Ctrl+Alt+Q"))
        dlg.save()
        self.assertEqual(w.favorites.rows,[("sweep","Ctrl+Alt+Q"),("helix","")])
        self.assertIs(w.editor,preview)
        self.assertFalse(w.doc.dirty)
