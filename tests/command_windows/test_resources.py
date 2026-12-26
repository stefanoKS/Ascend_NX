"""UI checks based on the Discover NX selection, feedback and command workflows."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QFileDialog
from core.frames import ABS
from ui.selection.picking import QuickPick
from ui.task import _Section
from ui.window import Window


class Resources(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = w = Window()
        self.d = d = w.doc
        self.b = d.create("block","Stock",length=35,width=25,height=12)
        self.c = d.create("curve_line","Edge",x=40,y=5,z=0,x2=50,y2=5,z2=0)
        w.resize(1430,880)
        w.sync()
        self.v = w.view
        self.h = w.command_host
        self.r = w.resources
        w.show()
        self.v.orient(ABS)
        self.v.fit()
        self.pump()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d = self.w.doc
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def test_dialog_options_keep_inputs_and_restore_hidden_groups(self):
        w = self.w
        w.command("extrude")
        p = w.editor
        p.set_value("end","Wall = 15 mm")
        before = self.d.state(),self.d.depth
        self.h.options()
        menu = self.h.bar.options.menu()
        choices = {a.text():a for a in menu.actions()}
        groups = p.findChildren(_Section)
        self.assertGreaterEqual(len(groups),3)
        choices["Collapse All Groups"].trigger()
        choices["Show Collapsed Groups"].trigger()
        self.pump()
        self.assertTrue(all(g.isHidden() for g in groups))
        section = next(a for a in choices["Groups"].menu().actions() if a.text()=="Limits")
        section.trigger()
        self.pump()
        self.assertTrue(p.fields["end"].isVisible())
        self.assertEqual(p.value("end"),"Wall = 15 mm")
        choices["Expand All Groups"].trigger()
        self.assertTrue(all(not g.isHidden() for g in groups))
        w.cancel()
        self.assertEqual((self.d.state(),self.d.depth),before)

    def test_help_from_view_and_floating_command_preserves_command(self):
        w = self.w
        for key,name in (("law_extension","Law Extension"),("extrude","Extrude"),
                         ("swept","Swept"),("plane","Plane")):
            w.command(key)
            p = w.editor
            self.pump()
            for obj in (self.v,self.h.bar.help):
                obj.window().activateWindow()
                obj.setFocus()
                self.pump()
                QTest.keyClick(obj,Qt.Key_F1)
                self.pump()
                self.assertIs(self.r.guide,self.r.stack.currentWidget())
                self.assertIn(name,self.r.guide.page.toPlainText())
                self.assertIs(w.editor,p)
                self.r.show_page("part")
            w.cancel()

    def test_context_select_from_list_uses_original_face_filter_and_stale_guard(self):
        w = self.w
        w.set_filter("face")
        pos = self.v.project((12,9,12)).toPoint()
        QTest.mouseClick(self.v,Qt.RightButton,pos=pos)
        self.pump()
        menu = w.popup
        actions = {a.text():a for a in menu.actions()}
        self.assertIn("Orient View",actions)
        self.assertIn("Display Style",actions)
        select = actions["Select from List"]
        self.assertFalse(w.view.selected)
        QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(select).center())
        self.pump()
        self.assertIsInstance(w.popup,QuickPick)
        self.assertGreaterEqual(len(w.popup.candidates),2)
        self.assertTrue(all(cat=="face" for a,cat in w.popup.candidates))
        act = w.popup.candidates[0][0]
        self.d.revise(self.b,height=13)
        act.trigger()
        self.assertIn("changed",w.prompt.text())
        self.assertFalse(w.view.selected)
        w.popup.close()

    def test_types_and_flyout_do_not_resize_or_edit_view(self):
        w,r = self.w,self.r
        w.search("show and hide")
        self.pump()
        tab = r.visibility
        self.assertEqual(tab.counts["solids"].text(),"1/1")
        initial = self.d.state(),self.d.depth,self.v.camera
        tab.buttons["solids",False].click()
        self.assertEqual(tab.counts["solids"].text(),"0/1")
        self.assertIn(self.c,w.scene_ids)
        tab.buttons["solids",True].click()
        self.assertIn(self.b,w.scene_ids)
        tab.buttons["curves",False].click()
        self.assertNotIn(self.c,w.scene_ids)
        tab.buttons["datums",False].click()
        self.assertFalse(self.v.flags["planes"])
        tab.buttons["all",True].click()
        self.assertIn(self.c,w.scene_ids)
        r.pin.setChecked(False)
        self.pump()
        width = self.v.width()
        r.buttons["part"].click()
        self.pump()
        self.assertTrue(r.stack.isVisible())
        self.assertEqual(width,self.v.width())
        QTest.mouseClick(self.v,Qt.LeftButton,pos=QPoint(width-3,10))
        self.pump()
        self.assertFalse(r.stack.isVisible())
        r.pin.setChecked(True)
        self.pump()
        self.assertLess(self.v.width(),width)
        self.assertEqual((self.d.state(),self.d.depth,self.v.camera),initial)

    def test_native_history_success_only_missing_path_and_active_edit(self):
        w = self.w
        r = self.r
        with TemporaryDirectory() as root:
            path = Path(root)/"Sample.FCStd"
            previous = r.history.path
            self.addCleanup(setattr,r.history,"path",previous)
            r.history.path = Path(root)/"recent.json"
            r.history.entries = []
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(path),"")):
                self.assertTrue(w.file_command("saveas"))
            self.assertEqual(r.history.entries,[str(path)])
            w.file_command("save")
            self.assertEqual(len(r.history.entries),1)
            w.command("block")
            r.show_page("history")
            p = w.editor
            r.history.open(r.history.list.item(0))
            self.assertIs(w.editor,p)
            w.cancel()
            r.history.open(r.history.list.item(0))
            self.assertIsNot(w.doc,self.d)
            self.assertEqual(w.doc.path,path)
            self.assertIn(self.b,w.doc.active.shapes)
            path.unlink()
            r.history.open(r.history.list.item(0))
            self.assertIn("unavailable",r.history.hint.text())
            r.history.clear.click()
            self.assertEqual(r.history.entries,[])

    def test_mirror_route_and_step_advance(self):
        w = self.w
        w.select(self.b)
        w.search("extract face")
        w.editor.set_value("extract","mirror/Bodies")
        self.pump()
        p = w.editor
        self.assertEqual((p.kind,p.value("method"),p.value("target")),("mirror","Bodies",self.b))
        p.active = "target"
        w.confirm()
        self.assertIs(w.editor,p)
        self.assertEqual(p.active,"plane")
        w.cancel()
        w.select(self.c)
        w.search("mirror geometry")
        self.assertEqual(w.editor.value("method"),"Geometry")
