"""U5 view operations using real picks on a small native model."""
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component
from core.frames import ABS,Frame
from ui.window import Window


class ViewShortcuts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        w = self.w = Window()
        self.v,self.d = w.view,w.doc
        w.resize(1410,890)
        w.show()
        w.activateWindow()
        self.pump()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def fixtures(self):
        ids = [self.d.create("block","Body "+str(x),x=x,length=10,width=10,height=4) for x in (0,35,70)]
        self.w.sync()
        self.w.set_filter("body")
        self.v.orient(ABS)
        self.pump()
        return ids

    def popup(self,pos=None):
        QTest.mouseClick(self.v,Qt.RightButton,pos=pos or QPoint(32,self.v.height()-40))
        self.pump()
        self.assertTrue(self.w.popup.isVisible())
        return {a.text():a for a in self.w.popup.actions()}

    def click(self,menu,title):
        actions = {a.text():a for a in menu.actions()}
        self.assertIn(title,actions)
        self.assertTrue(actions[title].isEnabled())
        QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(actions[title]).center())
        self.pump()

    def test_fit_selection_menu_previous_view_and_control_double_click(self):
        first,middle,last = self.fixtures()
        w,v,d = self.w,self.v,self.d
        full = v.focus,v.scale
        before = d.state(),d.depth,v.camera
        w.select(first)
        menu = w.view_toolbar.buttons["fit"].menu()
        menu.popup(v.mapToGlobal(QPoint(30,40)))
        self.pump()
        self.click(menu,"Fit View to Selection")
        self.assertGreater(v.scale,full[1]*4)
        self.assertAlmostEqual(v.focus[0],5)
        self.assertEqual(set(w.scene_ids),{first,middle,last})
        w.command("prior_view")
        self.assertEqual((v.focus,v.scale),full)
        w.search("Fit View to Selection")
        self.assertGreater(v.scale,full[1]*4)
        QTest.mouseClick(v,Qt.RightButton,Qt.ControlModifier,v.project((5,5,4)).toPoint())
        self.pump()
        self.click(w.popup,"Fit All")
        self.assertEqual((v.focus,v.scale),full)
        w.search("Fit Selection")
        self.assertGreater(v.scale,full[1]*4)
        pos = v.project((5,5,4)).toPoint()
        QTest.mouseDClick(v,Qt.LeftButton,Qt.ControlModifier,pos)
        self.pump()
        self.assertIsNone(w.editor)
        self.assertEqual((v.focus,v.scale),full)
        w.select("")
        self.popup()
        self.click(w.popup,"Fit All")
        w.command("fit_selection")
        self.assertIn("visible",w.prompt.text())
        self.assertEqual((v.focus,v.scale),full)
        self.assertEqual(before,(d.state(),d.depth,v.camera))

    def test_repeated_occurrences_fit_reference_and_hide_only_selected_paths(self):
        w,v,d = self.w,self.v,self.d
        first = d.commit(add_component(d,"Body",frame=Frame((40,0,0))))
        d.make_work_part(first)
        stock = d.create("block","Plate",length=10,width=8,height=4)
        d.make_work_part("")
        shared = d.model.owners[first]
        second = d.commit(add_component(d,"Body",shared,frame=Frame((80,0,0))))
        third = d.commit(add_component(d,"Body",shared,frame=Frame((120,0,0))))
        w.sync()
        v.orient(ABS)
        self.pump()
        before = d.state(),d.depth,d.work
        w.select(second+"@"+stock+":Face1")
        w.command("fit_selection")
        self.assertTrue(80-1e-5<=v.focus[0]<=90+1e-5)
        w.set_filter("component")
        w.gestures.picks.apply((first,second),append=False)
        w.command("fit_selection")
        self.assertAlmostEqual(v.focus[0],65)
        self.popup(v.project((45,4,4)).toPoint())
        self.click(w.popup,"Hide Selected")
        self.assertEqual(set(w.scene_ids),{third+"@"+stock})
        self.assertEqual(v.hidden,{first,second})
        w.search("Show Selected")
        self.assertEqual(len(w.scene_ids),3)
        self.assertFalse(v.hidden)
        self.assertEqual(before,(d.state(),d.depth,d.work))

    def test_one_pick_hide_repeats_respects_filter_and_exits_on_right_click(self):
        first,middle,last = self.fixtures()
        w,v,d = self.w,self.v,self.d
        before = d.state(),d.depth,v.camera,v.focus,v.scale
        menu = w.view_toolbar.show_hide
        menu.popup(v.mapToGlobal(QPoint(30,40)))
        self.pump()
        self.click(menu,"Immediate Hide")
        self.assertEqual(w.navigation.tool,"hide")
        w.set_filter("curve")
        QTest.mouseClick(v,Qt.LeftButton,pos=v.project((5,5,4)).toPoint())
        self.assertIn(first,w.scene_ids)
        w.set_filter("body")
        for x in (5,40):
            QTest.mouseClick(v,Qt.LeftButton,pos=v.project((x,5,4)).toPoint())
            self.pump()
        self.assertEqual(set(w.scene_ids),{last})
        QTest.mouseClick(v,Qt.RightButton,pos=v.rect().center())
        self.assertFalse(w.navigation.tool)
        self.assertIsNone(QApplication.activePopupWidget())
        w.search("Show All")
        self.assertEqual(set(w.scene_ids),{first,middle,last})
        w.search("Immediate Hide")
        QTest.keyClick(v,Qt.Key_Escape)
        self.assertFalse(w.navigation.tool)
        self.assertEqual(before,(d.state(),d.depth,v.camera,v.focus,v.scale))

    def test_one_pick_hide_accepts_navigator_rows_then_releases_normal_clicks(self):
        first,middle,last = self.fixtures()
        w,v,d = self.w,self.v,self.d
        before = d.state(),d.depth
        tree = w.tree
        tree.scrollToItem(w.items[middle])
        self.pump()
        pos = tree.visualItemRect(w.items[middle]).center()
        pos.setX(tree.columnWidth(0)//2)
        self.assertIs(tree.itemAt(pos),w.items[middle])
        w.search("Immediate Hide")
        QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=pos)
        self.pump()
        self.assertEqual(set(w.scene_ids),{first,last})
        self.assertEqual(w.navigation.tool,"hide")
        QTest.keyClick(tree,Qt.Key_Escape)
        self.assertFalse(w.navigation.tool)
        w.search("Show All")
        QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=pos)
        self.pump()
        self.assertEqual(v.selected,middle)
        self.assertEqual(set(w.scene_ids),{first,middle,last})
        self.assertEqual(before,(d.state(),d.depth))

    def test_context_apply_stays_in_command_and_invalid_input_is_disabled(self):
        w,d = self.w,self.d
        w.command("sphere")
        editor = w.editor
        editor.set_value("diameter","12")
        self.pump()
        state = d.state()
        self.popup()
        self.click(w.popup,"Apply")
        self.assertIs(w.editor,editor)
        self.assertEqual(d.depth,1)
        self.assertEqual(len(d.active.shapes),1)
        editor.set_value("diameter","-4")
        self.pump()
        actions = self.popup()
        self.assertFalse(actions["Apply"].isEnabled())
        self.click(w.popup,"Cancel")
        self.assertEqual(d.depth,1)
        w.command("undo")
        self.assertEqual(d.state(),state)

    def test_back_rearms_previous_csys_reference_without_dropping_values(self):
        w,d = self.w,self.d
        x = d.add("point","Along X",xyz=(10,0,0))
        w.sync()
        before = d.state(),d.depth
        w.command("csys")
        panel = w.editor
        panel.mode.setCurrentIndex(panel.mode.findData("three"))
        self.pump()
        panel.arm("x")
        w.select(x)
        panel.arm("xy")
        self.pump()
        self.popup()
        self.click(w.popup,"Back")
        self.assertEqual(panel.active,"x")
        self.assertEqual(panel.fields["x"].currentData(),x)
        w.command("one_pick_hide")
        self.assertFalse(w.navigation.tool)
        self.assertIs(w.editor,panel)
        w.cancel()
        self.assertEqual(before,(d.state(),d.depth))
