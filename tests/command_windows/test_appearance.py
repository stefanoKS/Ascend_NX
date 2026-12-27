"""Appearance, keyboard discovery and dialog preferences are outside the model."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QLabel

from ui.window import Window, NAMES
from ui.shell.dialog_layouts import snap_position
from ui.shell.language import japanese
from ui.shell.new_part import NewPart, NOTES
from .test_host import WindowCase


class Appearance(WindowCase):
    def setUp(self):
        self.profile = TemporaryDirectory()
        self.addCleanup(self.profile.cleanup)
        home = patch.dict(os.environ,FREECAD_USER_HOME=self.profile.name)
        home.start()
        self.addCleanup(home.stop)
        super().setUp()
        self.a=self.w.appearance

    def another(self):
        other=Window()
        other.show()
        self.pump()
        def close():
            other.cancel()
            other.doc.saved=other.doc.state()
            other.close()
            other.deleteLater()
            self.pump()
        self.addCleanup(close)
        return other

    def test_dimensions_checkbox_remains_clickable_across_widths_and_languages(self):
        self.w.resize(1420, 890)
        self.pump()
        p = self.open("block")
        for lang, theme, width in (("en", "light", 376), ("ja", "dark", 525),
                                   ("ja", "light", 344), ("en", "dark", 525)):
            with self.subTest(language=lang, theme=theme, width=width):
                self.a.apply(lang, theme)
                self.host.resize(width, 400)
                p.scroll.ensureWidgetVisible(p.show_dims)
                self.pump()
                self.assertTrue(p.show_dims.isChecked())
                self.click(p.show_dims)
                self.assertFalse(p.show_dims.isChecked())
                self.click(p.show_dims)
                self.assertTrue(p.show_dims.isChecked())
        self.click(p.cancel)

    def test_through_curve_visibility_flag_can_be_clicked_after_resizing(self):
        for key in ("through_curves", "curve_mesh"):
            with self.subTest(tool=key):
                p = self.open(key)
                self.host.resize(512, 420)
                if key == "through_curves":
                    flag = p.fields["apply_all"]
                    self.a.apply("ja", "dark")
                    p.scroll.ensureWidgetVisible(flag)
                    self.pump()
                    self.assertGreaterEqual(flag.width(), flag.sizeHint().width())
                    self.a.apply("en", "light")
                flag = p.fields["keep_inputs"]
                p.scroll.ensureWidgetVisible(flag)
                self.pump()
                self.assertTrue(flag.isVisibleTo(p))
                before = flag.isChecked()
                self.click(flag)
                self.assertEqual(flag.isChecked(), not before)
                self.click(flag)
                self.assertEqual(flag.isChecked(), before)
                self.click(p.cancel)

    def test_preserve_preview_camera_route_and_name_when_switching_and_browsing(self):
        w=self.w
        # Fit must be limited by height even on a small offscreen test screen.
        w.resize(1420,890)
        self.pump()
        w.view.fit()
        size=w.view.size()
        p=self.open("plane")
        self.assertEqual(p.mode.currentText(),"Inferred")
        p.mode.setCurrentIndex(p.mode.findData("principal"))
        self.pump()
        p.name.setText("Home")
        before=p.change
        current = p.mode.currentData()
        state = self.d.state(),self.d.depth,w.view.camera,w.view.focus,w.view.scale,w.view.selected
        self.click(self.a.language_button)
        self.assertEqual(w.view.size(),size)
        self.assertEqual(w.tabs.tabText(0),"ホーム")
        self.assertEqual(self.a.language_button.text(),"English")
        self.assertEqual(self.a.language,"ja")
        self.assertNotEqual(p.mode.currentText(),"Principal plane")
        self.click(self.a.theme_button)
        self.assertEqual(self.a.theme,"dark")
        for i in range(w.tabs.count()):
            if w.tabs.key(i) in ("Assembly","Modeling","Surface","Curve","Home"):
                w.tabs.setCurrentIndex(i)
                self.pump()
                self.assertIs(p,w.editor)
                self.assertIs(p.change,before)
                self.assertEqual(p.mode.currentData(),current)
                self.assertEqual(p.name.text(),"Home")
                self.assertEqual(state,(self.d.state(),self.d.depth,w.view.camera,w.view.focus,w.view.scale,w.view.selected))
        self.click(self.a.language_button)
        self.click(self.a.theme_button)
        self.assertEqual(p.mode.currentText(),"Principal plane")
        self.assertEqual(w.view.size(),size)
        self.assertEqual(w.view.scale,state[4])
        self.assertEqual((self.a.language,self.a.theme),("en","light"))
        self.click(p.cancel)
        self.assertEqual(self.d.state(),state[0])

    def test_new_dialog_palette_template_and_japanese_input(self):
        for theme in ("dark","light"):
            self.a.apply("ja",theme)
            dialog=NewPart(self.w)
            dialog.show()
            self.pump()
            self.assertEqual(dialog.templates.item(0).text(),japanese("Model"))
            title = dialog.findChild(QLabel,"heading")
            difference=title.palette().color(QPalette.WindowText).lightness()-dialog.palette().color(QPalette.Window).lightness()
            self.assertGreater(difference if theme=="dark" else -difference,100)
            dialog.templates.setCurrentRow(1)
            dialog.title.setText("治具 No. 1")
            self.pump()
            self.assertEqual(dialog.note.text(),japanese(NOTES["Assembly"]))
            self.a.apply("en",theme)
            self.pump()
            self.assertEqual(dialog.note.text(),NOTES["Assembly"])
            self.assertEqual(dialog.templates.item(1).text(),"Assembly")
            self.assertEqual(dialog.title.text(),"治具 No. 1")
            doc=dialog.create()
            self.assertEqual(doc.design[doc.target]["name"],"治具 No. 1")
            dialog.reject()
            dialog.deleteLater()
            self.pump()

    def test_profile_restores_both_switches_and_ignores_damaged_settings(self):
        self.click(self.a.language_button)
        self.click(self.a.theme_button)
        self.assertEqual(json.loads(self.a.path.read_text("utf8")),
                         dict(version=1,language="ja",theme="dark"))
        other=self.another()
        self.assertEqual((other.appearance.language,other.appearance.theme),("ja","dark"))
        self.a.path.write_text('{"version":1,"language":"unknown","theme":"bad"}',encoding="utf-8")
        plain=self.another()
        self.assertEqual((plain.appearance.language,plain.appearance.theme),("en","light"))
        self.assertEqual(plain.tabs.tabText(0),"Home")
        self.assertEqual(self.w.tabs.tabText(0),"ホーム")
        self.a.path.write_text("(",encoding="utf-8")
        self.assertEqual(self.another().appearance.theme,"light")

    def test_finder_routes_in_both_languages_and_valid_command_names(self):
        self.assertFalse({k:name for k,name in NAMES.items() if japanese(name)==name})
        self.a.apply("ja","dark")
        for key in ("plane","composite","assembly_align"):
            self.w.search(japanese(NAMES[key]))
            self.pump()
            self.assertIsNotNone(self.w.editor,self.w.prompt.text())
            self.assertEqual(self.w.editor.kind, "constraint" if key=="assembly_align" else key)
            self.w.cancel()
        self.w.search("Datum Plane")
        self.pump()
        self.assertEqual(self.w.editor.kind,"plane")
        self.assertFalse(self.w.editor.mode.itemIcon(0).isNull())

    def test_dialog_snap_ctrl_free_position_and_saved_favorite_only_restores_layout(self):
        p=self.open("assembly_align")
        h=self.host
        a=h._anchor()
        free=a+QPoint(5,9)
        self.assertEqual(snap_position(h,free),a)
        self.assertEqual(snap_position(h,free,Qt.ControlModifier),free)
        x=self.w.view.mapToGlobal(QPoint(self.w.view.width(),0)).x()-h.width()-6
        self.assertEqual(snap_position(h,QPoint(x-7,a.y()+70)),QPoint(x,a.y()+70))
        bottom=self.w.view.mapToGlobal(QPoint(0,self.w.view.height())).y()-h.height()
        self.assertEqual(snap_position(h,QPoint(a.x()+56,bottom-6)).y(),bottom-6)
        h.options()
        next(i for i in h.bar.options.menu().actions() if i.text()=="More").trigger()
        self.pump()
        self.assertTrue(p.advanced.isVisible())
        p.name.setText("Only this command")
        p.delay.setChecked(True)
        self.assertTrue(h.layouts.save("Test Layout"))
        saved=json.loads(h.layouts.file().read_text("utf8"))
        self.assertNotIn("Only this command",str(saved))
        self.w.cancel()
        p=self.open("assembly_align")
        self.assertFalse(p.advanced.isVisible())
        self.assertTrue(h.layouts.load("Test Layout"))
        self.assertTrue(p.advanced.isVisible())
        self.assertFalse(p.delay.isChecked())
        self.assertEqual(p.name.text(),"Align")
        self.assertTrue(h.layouts.remove("Test Layout"))
        self.assertFalse(h.layouts.load("Test Layout"))
        h.layouts.file().write_text("[",encoding="utf8")
        self.assertEqual(h.layouts.read(),{})
