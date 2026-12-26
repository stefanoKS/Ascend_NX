"""Run real view operations from the bar with an editable document."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import display
from core.model import Document
from ui.rendering.software import Renderer as Software
from ui.window import Window


class GraphicsBar(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        stored = patch("ui.shell.ribbon_options.profile_path", return_value=self.path/"roles.json")
        stored.start()
        self.addCleanup(stored.stop)
        self.w = w = Window()
        self.v = w.view
        self.bar = w.view_toolbar
        self.addCleanup(self.finish)
        self.block = w.doc.create("block", "Prism", length=30, width=20, height=10)
        w.sync()
        w.resize(1392, 840)
        w.show()
        self.flush()
        w.command("fit")

    def flush(self):
        for _ in range(3):
            self.app.processEvents()

    def finish(self):
        w = self.w
        while w.editor:
            w.cancel()
        if w.full_screen:
            w.full_view.toggle()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        self.flush()

    def click(self, key):
        button = self.bar.buttons[key]
        if button.isVisible():
            QTest.mouseClick(button, Qt.LeftButton)
        else:
            self.bar._overflow[key].trigger()
        self.flush()
        return self.w.editor

    def test_full_screen_restores_minimized_ribbon_hidden_navigator_and_edit(self):
        w = self.w
        w.command("minimize_ribbon")
        w.resources.toggle()
        w.command("block")
        p = w.editor
        p.set_value("length","41 mm")
        self.flush()
        state = w.geometry(), w.doc.depth, p.change, self.v.camera
        self.v.setFocus()
        QTest.keyClick(self.v, Qt.Key_Return, Qt.AltModifier)
        self.flush()
        self.assertTrue(w.full_screen and w.isFullScreen())
        self.assertFalse(w.tabs.isVisible() or w.resources.isVisible())
        self.assertTrue(w.command_host.isVisible() and self.bar.isVisible())
        self.assertTrue(self.bar.buttons["full_screen"].isChecked())
        w.command("search")
        self.assertTrue(w.tabs.isVisible() and w.finder.isVisible())
        self.assertFalse(w.ribbon.isVisible() or w.resources.stack.isVisible())
        self.click("full_screen")
        self.assertEqual((w.geometry(),w.doc.depth,p.change,self.v.camera), state)
        self.assertFalse(w.full_screen or w.isFullScreen())
        self.assertFalse(w.ribbon.isVisible() or w.resources.stack.isVisible())
        self.assertEqual(w.editor.value("length"), "41 mm")
        self.assertIs(p,w.editor)

    def drag(self, start, end):
        v = self.v
        QTest.mousePress(v,Qt.LeftButton,Qt.NoModifier,start)
        QTest.mouseMove(v,end)
        QTest.mouseRelease(v,Qt.LeftButton,Qt.NoModifier,end)
        self.flush()

    def test_four_drags_previous_view_and_escape_during_preview(self):
        w, v = self.w, self.v
        w.select(self.block)
        w.command("block")
        p = w.editor
        p.set_value("width","22 mm")
        self.flush()
        edit = p.change, v.selected, w.doc.depth
        for key, index in (("rotate_view",2),("pan_view",4),("zoom_view",5),("window_zoom",5)):
            with self.subTest(key=key):
                initial = w.navigation.snapshot()
                self.click(key)
                self.assertTrue(self.bar.buttons[key].isChecked())
                center = v.rect().center()
                self.drag(center-QPoint(40,36), center+QPoint(88,42))
                self.assertNotEqual(initial[index], w.navigation.snapshot()[index])
                if key != "window_zoom":
                    QTest.keyClick(v, Qt.Key_Escape)
                self.assertFalse(w.navigation.tool)
                self.assertIs(p, w.editor)
                self.assertEqual(edit,(p.change,v.selected,w.doc.depth))
                self.click("prior_view")
                self.assertEqual(w.navigation.snapshot(),initial)
        self.click("window_zoom")
        self.drag(center, center+QPoint(2,2))
        self.assertEqual(w.navigation.snapshot(),initial)
        w.command("cancel")
        self.assertIs(w.editor,p)
        self.click("materials")
        self.assertIs(w.editor,p)

    def test_projection_clipping_standard_view_and_overflow(self):
        w, v = self.w, self.v
        self.click("perspective")
        self.assertTrue(v.perspective and self.bar.buttons["perspective"].isChecked())
        self.click("orthographic")
        self.assertFalse(v.perspective)
        start = v.camera
        menu = self.bar.buttons["standard"].menu()
        menu.aboutToShow.emit()
        next(a for a in menu.actions() if a.text()=="Top").trigger()
        self.assertNotEqual(start,v.camera)
        self.click("prior_view")
        self.assertEqual(start,v.camera)
        p = self.click("clip_section")
        self.assertIsNotNone(v.clip)
        p.ok.click()
        self.assertTrue(self.bar.buttons["clip_section"].isChecked())
        w.resize(816,610)
        self.flush()
        self.assertTrue(self.bar.more.isVisible())
        self.assertLess(self.bar.more.geometry().right(),self.bar.width())
        self.click("clip_off")
        self.assertIsNone(v.clip)
        self.assertFalse(self.bar.buttons["clip_section"].isChecked())
        self.assertEqual(self.click("capture_scene").kind,"capture_scene")

    def test_finder_owns_typing_even_from_floating_dimension_then_f3_review(self):
        w = self.w
        w.command("block")
        p = w.editor
        p.set_value("length", "41 mm")
        before = w.doc.depth
        for docked in (False, True):
            w.command_host.set_docked(docked)
            self.flush()
            field = p.fields["length"]
            for key in (Qt.Key_K, Qt.Key_Space):
                field.window().activateWindow()
                self.flush()
                QTest.mouseClick(field,Qt.LeftButton)
                field.setFocus()
                field.selectAll()
                self.flush()
                self.assertIs(self.app.focusWidget(), field)
                QTest.keyClick(field,key,Qt.ControlModifier)
                self.flush()
                self.assertIs(self.app.focusWidget(),w.finder)
                QTest.keyClicks(self.app.focusWidget(),"Fit")
                self.assertEqual(field.text(),"41 mm")
                QTest.keyClick(w.finder, Qt.Key_Return)
                self.flush()
                self.assertIs(w.editor,p)
                self.assertIs(self.app.focusWidget(),self.v)
                self.assertEqual(w.doc.depth,before)
            w.activateWindow()
            self.v.setFocus()
            self.flush()
            QTest.keyClick(self.v,Qt.Key_F3)
            self.assertTrue(w.command_host.is_collapsed())
            QTest.keyClick(self.v,Qt.Key_Return)
            self.assertFalse(w.command_host.is_collapsed())
            self.assertIs(w.editor,p)
            self.assertEqual(w.doc.depth,before)

    def test_exit_dialog_releases_pan_and_zoom_before_next_pick(self):
        w = self.w
        for key,control in (("pan_view","cancel"),("window_zoom","ok")):
            w.command("block")
            self.flush()
            p = self.click(key)
            self.assertTrue(w.navigation.tool)
            getattr(p,control).click()
            self.flush()
            self.assertIsNone(w.editor)
            self.assertFalse(w.navigation.tool or self.bar.buttons[key].isChecked())

    def test_previous_after_projection_keeps_the_pan(self):
        w,v = self.w,self.v
        self.click("pan_view")
        self.drag(QPoint(136,96),QPoint(221,123))
        before = w.navigation.snapshot()
        self.click("perspective")
        self.assertTrue(v.perspective)
        self.click("prior_view")
        self.assertEqual(w.navigation.snapshot(),before)
        self.click("prior_view")
        self.assertTrue(v.perspective)

    def test_studio_in_both_renderers_and_lighting_rollback(self):
        w,v = self.w,self.v
        start = w.doc.state()
        def shot():
            self.flush()
            return v.grab().toImage()
        for choice in (None, Software()):
            if choice:
                v.scene._renderer = choice
            self.bar.style_actions["Shaded"].trigger()
            before = shot()
            w.search("Render Studio")
            studio = shot()
            self.assertNotEqual(before,studio)
            self.assertTrue(self.bar.buttons["studio"].isChecked())
            old = v.lighting
            p = self.click("lighting")
            p.set_value("finish","Brass")
            self.assertEqual(v.lighting.finish,"Brass")
            self.assertNotEqual(studio,shot())
            p.set_value("key","-1")
            self.assertFalse(p.ok.isEnabled())
            w.cancel()
            self.assertEqual(old,v.lighting)
            self.assertEqual(studio,shot())
        self.assertEqual(w.doc.state(),start)

    def test_material_appearance_named_view_image_and_reopen(self):
        w,v = self.w,self.v
        w.select(self.block)
        self.click("studio")
        p = self.click("materials")
        p.set_value("material","Aluminum")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        p.ok.click()
        self.assertEqual(w.records[self.block]["material"],"Aluminum")
        w.select(self.block)
        p = self.click("appearance")
        p.set_value("color","#CC6633")
        p.set_value("transparency","45")
        p.ok.click()
        self.assertAlmostEqual(w.scene_ids[self.block]["opacity"],.55)
        p = self.click("named_views")
        p.set_value("name","Product")
        p.ok.click()
        p = self.click("capture_scene")
        target = self.path/"image.png"
        for name, value in (("path",str(target)),("width","864"),("height","560")):
            p.set_value(name,value)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        p.ok.click()
        image = QImage(str(target))
        self.assertEqual((image.width(),image.height()),(864,560))
        self.assertNotEqual(image.pixelColor(12,12),image.pixelColor(431,280))
        project = self.path/"bar.FCStd"
        w.doc.save(project)
        loaded = Document.open(project)
        try:
            self.assertEqual(display.saved_view(loaded,"Product")["style"],"Studio")
            self.assertEqual(loaded.active.outputs[self.block]["material"],"Aluminum")
            self.assertAlmostEqual(loaded.active.shapes[self.block].Volume,6000)
        finally:
            loaded.close()
