"""U5 mouse gestures and native history in an isolated navigator profile."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component, constrain
from core.frames import ABS, Frame
from core.model import Document
from ui.window import Window


class NavigatorInteraction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        profiles = patch("ui.shell.navigator_options.profile_path",return_value=self.root/"commands.json")
        profiles.start()
        self.addCleanup(profiles.stop)
        self.open_window()

    def open_window(self,doc=None):
        self.w = w = Window(doc)
        self.v = w.view
        self.d = w.doc
        w.resize(1440,900)
        w.show()
        w.activateWindow()
        self.pump()

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def close_window(self):
        w = self.w
        if w.editor:
            w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        self.pump()

    def tearDown(self):
        self.close_window()

    def reopen(self):
        path = self.root/"Part.FCStd"
        self.d.save(path)
        self.close_window()
        self.open_window(Document.open(path))

    def stock(self):
        block = self.d.create("block","Plate",length=60,width=34,height=14)
        hole = self.d.create("hole","Through",target=block,x=17,y=12,diameter=8)
        self.w.sync()
        self.pump()
        return block,hole

    def joint(self, nested=False):
        d = self.d
        parent = ""
        if nested:
            parent = d.commit(add_component(d,"Sub",frame=Frame((30,0,0))))
            d.make_work_part(parent)
        base = d.commit(add_component(d,"Base",fixed=True))
        base_path = "/".join(filter(None,(parent,base)))
        d.make_work_part(base_path)
        stock = d.create("block","Body",length=10,width=10,height=5)
        d.make_work_part(parent)
        moving = d.commit(add_component(d,"Pin",d.model.owners[base_path],frame=Frame((20,0,0))))
        other = d.commit(add_component(d,"Pin",d.model.owners[base_path],frame=Frame((40,0,0))))
        mate = d.commit(constrain(d,"Bond",moving,base,name="Pin seat"))
        d.commit(constrain(d,"Bond",other,base,name="Other seat"))
        d.make_work_part("")
        self.w.sync()
        self.w.set_filter("component")
        self.v.orient(ABS)
        self.v.fit()
        self.pump()
        return base_path,"/".join(filter(None,(parent,moving))),mate,stock

    def action(self,name):
        menu = self.w.popup
        actions = {a.text():a for a in menu.actions()}
        self.assertIn(name,actions)
        item = actions[name]
        self.assertTrue(item.isEnabled(),name)
        QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(item).center())
        self.pump()

    def header(self, tree, name):
        QTest.mouseClick(tree.header().viewport(),Qt.RightButton,pos=QPoint(34,8))
        self.pump()
        self.action(name)

    def cell(self,tree,item,column,*,right=False,double=False):
        tree.scrollToItem(item)
        self.pump()
        rect = tree.visualItemRect(item)
        x = tree.header().sectionViewportPosition(column)+tree.columnWidth(column)//2
        pos = QPoint(x,rect.center().y())
        viewport = tree.viewport()
        self.assertIs(tree.itemAt(pos),item)
        if right:
            # The offscreen platform has no window manager to emit a context event.
            QTest.mouseClick(viewport,Qt.RightButton,pos=pos)
            self.pump()
            if not QApplication.activePopupWidget():
                event = QContextMenuEvent(QContextMenuEvent.Mouse,pos,viewport.mapToGlobal(pos))
                self.app.sendEvent(viewport,event)
        else:
            QTest.mouseClick(viewport,Qt.LeftButton,pos=pos)
            if double:
                QTest.mouseDClick(viewport,Qt.LeftButton,pos=pos)
        self.pump()

    def test_sidebar_drag_header_order_and_reopen_profile(self):
        block,hole = self.stock()
        w,v = self.w,self.v
        before = self.d.state(),self.d.depth,v.camera
        stack = w.resources.stack
        width,scene = stack.width(),v.width()
        handle = stack.handle
        point = handle.rect().center()
        QTest.mousePress(handle,Qt.LeftButton,pos=point)
        QTest.mouseMove(handle,point+QPoint(80,0))
        QTest.mouseRelease(handle,Qt.LeftButton,pos=point)
        self.pump()
        self.assertEqual(stack.width(),width+80)
        self.assertEqual(v.width(),scene-80)
        self.header(w.tree,"Time Stamp")
        self.assertFalse(w.tree.isColumnHidden(4))
        self.assertEqual(w.items[hole].text(4),"2")
        self.header(w.tree,"Suppress")
        self.header(w.tree,"Show Timeline")
        self.assertTrue(w.part_nav.timeline.isHidden())
        self.header(w.tree,"Time Stamp Order")
        self.assertIs(w.items[block].parent(),w.items[hole].parent())
        self.assertIn("Body",w.items[block].parent().text(0))
        self.assertEqual(before,(self.d.state(),self.d.depth,v.camera))
        self.reopen()
        w = self.w
        self.assertEqual(w.resources.stack.width(),width+80)
        self.assertFalse(w.tree.isColumnHidden(4))
        self.assertTrue(w.tree.isColumnHidden(3))
        self.assertTrue(w.part_nav.timeline.isHidden())
        self.header(w.tree,"Time Stamp Order")
        self.assertIsNone(w.items[block].parent())
        self.assertLess(w.tree.indexOfTopLevelItem(w.items[block]),w.tree.indexOfTopLevelItem(w.items[hole]))
        self.header(w.tree,"Reset Columns")
        self.assertFalse(w.tree.isColumnHidden(3))
        self.assertTrue(w.tree.isColumnHidden(4))
        self.header(w.tree,"Reset Navigator Width")
        self.assertEqual(w.resources.stack.width(),width)

    def test_suppression_cancel_rollback_resume_and_native_reopen(self):
        block,hole = self.stock()
        w,d = self.w,self.d
        before = d.state(),d.depth
        self.cell(w.tree,w.items[block],3)
        self.assertEqual(w.editor.kind,"suppress")
        self.assertEqual(w.editor.list_view.count(),1)
        w.cancel()
        self.assertEqual(before,(d.state(),d.depth))
        self.cell(w.tree,w.items[hole],3)
        self.assertTrue(w.records[hole]["suppressed"])
        self.assertEqual(w.items[hole].checkState(3),Qt.Checked)
        self.assertIn(block,w.scene_ids)
        self.assertNotIn(hole,w.scene_ids)
        suppressed = d.state()
        QTest.mouseClick(w.part_nav.timeline.previous,Qt.LeftButton)
        self.pump()
        self.assertEqual(w.part_nav.current,block)
        self.assertIn("before_rollback",w.records[hole])
        rolled = d.state(),d.depth
        self.cell(w.tree,w.items[hole],3)
        self.assertEqual(rolled,(d.state(),d.depth))
        self.assertIn("timeline",w.prompt.text())
        self.reopen()
        w = self.w
        self.assertEqual(w.part_nav.current,block)
        QTest.mouseClick(w.part_nav.timeline.end,Qt.LeftButton)
        self.pump()
        self.assertEqual(self.d.state(),suppressed)
        self.assertTrue(w.records[hole]["suppressed"])
        self.cell(w.tree,w.items[hole],0,right=True)
        self.action("Unsuppress")
        self.assertIn(hole,w.scene_ids)
        w.command("undo")
        self.assertEqual(self.d.state(),suppressed)
        w.command("redo")
        self.assertIn(hole,w.scene_ids)

    def test_filtered_component_constraints_edit_suppress_and_reopen(self):
        base,moving,mid,stock = self.joint()
        w,d,v = self.w,self.d,self.v
        nav = w.resources.constraints
        self.assertIs(w.items[mid].parent(),w.constraint_folder)
        self.assertEqual(w.constraint_folder.text(0),"Constraints")
        self.assertEqual(w.occ_items[moving].text(6),"3")
        self.assertEqual(w.occ_items[moving].text(7),"1")
        before = d.state(),d.depth,d.work
        pos = v.project((25,5,5)).toPoint()
        self.assertTrue(any(k.startswith(moving) for k in v.candidates(QPointF(pos))))
        original = v.grab().toImage()
        QTest.mouseClick(v,Qt.RightButton,pos=pos)
        self.pump()
        self.assertEqual(v.selected,"")
        self.action("Show Constraints of Component")
        self.assertTrue(nav.isVisible())
        self.assertEqual(set(nav.rows),{mid})
        self.assertEqual(len(nav.markers[mid]),2)
        self.assertNotEqual(original,v.grab().toImage())
        self.cell(nav.tree,nav.rows[mid],0)
        self.assertEqual(v.selected,mid)
        self.assertEqual({m[0] for m in v.navigator_marks},{base+"@"+stock,moving+"@"+stock})
        self.cell(nav.tree,nav.rows[mid],0,double=True)
        self.assertEqual(w.editor.uid,mid)
        w.cancel()
        self.assertEqual(before,(d.state(),d.depth,d.work))
        self.cell(nav.tree,nav.rows[mid],2)
        self.assertTrue(w.records[mid]["suppressed"])
        self.assertEqual(nav.rows[mid].text(1),"Suppressed")
        self.assertNotIn(mid,nav.markers)
        self.reopen()
        w = self.w
        nav = w.resources.constraints
        w.resources.buttons["assembly"].click()
        self.cell(w.assembly,w.occ_items[moving],0,right=True)
        self.action("Show Constraints of Component")
        self.assertEqual(nav.rows[mid].text(1),"Suppressed")
        self.cell(nav.tree,nav.rows[mid],0,right=True)
        self.action("Unsuppress")
        self.assertFalse(w.records[mid].get("suppressed"))
        self.assertEqual(nav.rows[mid].text(1),"Solved")
        w.command("undo")
        self.assertTrue(w.records[mid]["suppressed"])
        nav.all.click()
        self.assertEqual(len(nav.rows),2)

    def test_nested_constraints_require_explicit_work_target(self):
        _,path,mid,_ = self.joint(True)
        w,d = self.w,self.d
        nav = w.resources.constraints
        w.resources.buttons["assembly"].click()
        self.cell(w.assembly,w.occ_items[path],0)
        self.assertEqual(w.view.selected,path)
        before = d.state(),d.depth
        w.show_mates.click()
        self.pump()
        self.assertEqual(set(nav.rows),{mid})
        self.assertFalse(nav.local)
        self.assertEqual(d.work,"")
        self.cell(nav.tree,nav.rows[mid],0,double=True)
        self.assertIsNone(w.editor)
        nav.make_work.click()
        self.pump()
        self.assertEqual(d.work,path.partition("/")[0])
        self.assertTrue(nav.local)
        self.assertEqual(set(nav.rows),{mid})
        self.assertEqual(w.display_root,"")
        self.assertEqual(before,(d.state(),d.depth))

    def test_view_background_feature_and_stale_shortcut(self):
        _,hole = self.stock()
        w,v,d = self.w,self.v,self.d
        v.orient(ABS)
        v.fit()
        self.pump()
        old = d.state(),d.depth
        empty = QPoint(v.width()-9,20)
        pos = v.project((37,10,14)).toPoint()
        QTest.mouseClick(v,Qt.RightButton,pos=empty)
        self.pump()
        self.assertIn("Orient View",[a.text() for a in w.popup.actions()])
        self.action("Fit")
        QTest.mouseClick(v,Qt.RightButton,pos=pos)
        self.pump()
        self.assertEqual(v.selected,"")
        self.action("Show / hide")
        self.assertFalse(w.scene_ids)
        QTest.mouseClick(v,Qt.RightButton,pos=empty)
        self.pump()
        self.action("Show All")
        self.assertIn(hole,w.scene_ids)
        w.select("")
        QTest.mouseClick(v,Qt.LeftButton,pos=pos)
        self.pump()
        self.assertEqual(v.selected,hole)
        QTest.mouseClick(v,Qt.RightButton,pos=pos)
        self.pump()
        self.action("Edit")
        self.assertEqual(w.editor.uid,hole)
        w.cancel()
        self.assertEqual(old,(d.state(),d.depth))
        self.cell(w.tree,w.items[hole],0,right=True)
        d.revise(hole,diameter=7)
        after = d.state(),d.depth
        self.action("Suppress")
        self.assertEqual(after,(d.state(),d.depth))
        self.assertIn("changed",w.prompt.text())

    def test_sketch_row_double_click_enters_sketch_and_rmb_can_cancel(self):
        w,d = self.w,self.d
        uid = d.create("sketch","Loop",plane="ABS.XY",
                       elements=[dict(type="rectangle",x=0,y=0,width=20,height=10)])
        w.sync()
        before = d.state(),d.depth
        self.cell(w.tree,w.items[uid],0,double=True)
        self.assertEqual(w.editor.uid,uid)
        self.assertTrue(w.command_host.isHidden())
        self.assertTrue(w.editor.mode_bar.isVisible())
        QTest.mouseClick(w.view,Qt.RightButton,pos=QPoint(42,73))
        self.pump()
        self.assertIn("Finish Sketch",[a.text() for a in w.popup.actions()])
        self.action("Cancel Sketch")
        self.assertIsNone(w.editor)
        self.assertEqual(before,(d.state(),d.depth))

    def test_right_hold_feature_radial_release_and_escape_are_distinct(self):
        _,hole = self.stock()
        w,v = self.w,self.v
        v.orient(ABS)
        v.fit()
        w.navigation.data["delay"] = 100
        self.pump()
        pos = v.project((37,10,14)).toPoint()
        before = self.d.state(),self.d.depth
        held = QSignalSpy(w.navigation.context_delay.timeout)
        QTest.mousePress(v,Qt.RightButton,pos=pos)
        self.assertTrue(held.count() or held.wait(3000), "Object hold was canceled")
        wheel = w.navigation.wheel
        self.assertTrue(wheel.isVisible())
        self.assertEqual(wheel.commands[0],"edit")
        self.assertIsNone(QApplication.activePopupWidget())
        self.assertEqual(v.selected,"")
        QTest.mouseRelease(v,Qt.RightButton,pos=pos+QPoint(0,-75))
        self.pump()
        self.assertEqual(w.editor.uid,hole)
        self.assertFalse(wheel.isVisible())
        w.cancel()
        w.select("")
        empty = QPoint(20,v.height()-32)
        held = QSignalSpy(w.navigation.context_delay.timeout)
        QTest.mousePress(v,Qt.RightButton,pos=empty)
        self.assertTrue(held.count() or held.wait(3000), "Background hold was canceled")
        self.assertTrue(wheel.isVisible())
        self.assertEqual(wheel.bank,2)
        QTest.keyClick(v,Qt.Key_Escape)
        QTest.mouseRelease(v,Qt.RightButton,pos=empty)
        self.pump()
        self.assertFalse(wheel.isVisible())
        self.assertIsNone(QApplication.activePopupWidget())
        self.assertEqual(before,(self.d.state(),self.d.depth))

    def test_preview_and_projection_move_below_selection_controls(self):
        self.stock()
        w, v = self.w, self.v
        w.command("chamfer")
        self.pump()
        w.editor.edge_step.select.click()
        self.pump()
        bar = w.intent
        self.assertTrue(bar.isVisible())
        x = v.width()-106
        bar.move(v.width()-bar.width()-3, 7)
        self.assertGreater(v.status_baseline(x, 92, 16)-16, bar.geometry().bottom())
        self.assertEqual(v.status_baseline(16, 106, 16), 25)
        bar.move(4, 7)
        bar.pointer.place()
        self.assertGreater(v.status_baseline(16, 106, 16)-16, bar.geometry().bottom())
        self.assertEqual(v.status_baseline(x, 92, 16), 25)
        w.cancel()
        self.assertEqual(v.status_baseline(16, 106, 16), 25)

    def test_navigation_menu_distinguishes_fit_all_rotate_and_filter_types(self):
        self.stock()
        w, v = self.w, self.v
        before = self.d.state(), self.d.depth
        blank = QPoint(v.width()-9, 20)
        for theme in ("light", "dark"):
            w.appearance.apply("en", theme)
            self.pump()
            QTest.mouseClick(v, Qt.RightButton, pos=blank)
            self.pump()
            actions = {a.text(): a for a in w.popup.actions()}
            art = [actions[k].icon() for k in ("View", "Rotate", "Fit", "Fit All")]
            self.assertTrue(all(not x.isNull() for x in art))
            self.assertEqual(len({x.cacheKey() for x in art}), 4)
            w.popup.close()
            w.navigation.shortcut_menu(v.mapToGlobal(blank))
            self.pump()
            actions = {a.text(): a for a in w.popup.actions()}
            for title in ("Fit All", "Fit View to Selection", "Orientation", "Display", "Selection filter"):
                self.assertFalse(actions[title].icon().isNull(), title)
            choices = actions["Selection filter"].menu().actions()
            self.assertEqual(len(choices), w.filter.count())
            for i, item in enumerate(choices):
                self.assertFalse(item.icon().isNull(), item.text())
                self.assertEqual(item.isChecked(), i == w.filter.currentIndex())
            w.popup.close()
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_middle_drag_chord_pan_zoom_rotation_lock_and_idle_click(self):
        self.stock()
        w,v = self.w,self.v
        pos = v.rect().center()
        old = self.d.state(),self.d.depth
        camera = v.camera
        QTest.mouseClick(v,Qt.MiddleButton,pos=pos)
        self.assertEqual(camera,v.camera)

        def drag(other=None):
            QTest.mousePress(v,Qt.MiddleButton,pos=pos)
            if other:
                QTest.mousePress(v,other,pos=pos)
            end = pos+QPoint(50,-32)
            QTest.mouseMove(v,end)
            if other:
                QTest.mouseRelease(v,other,pos=end)
            QTest.mouseRelease(v,Qt.MiddleButton,pos=end)
            self.pump()

        drag()
        self.assertNotEqual(camera,v.camera)
        camera = v.camera
        pan = QPointF(v.pan)
        drag(Qt.RightButton)
        self.assertNotEqual(v.pan,pan)
        self.assertEqual(camera,v.camera)
        self.assertIsNone(QApplication.activePopupWidget())
        zoom = v.scale
        drag(Qt.LeftButton)
        self.assertGreater(v.scale,zoom)
        self.assertEqual(camera,v.camera)
        QTest.mouseClick(v,Qt.RightButton,pos=QPoint(12,38))
        self.pump()
        view = next(a.menu() for a in w.popup.actions() if a.text()=="View")
        lock = next(a for a in view.actions() if a.text()=="Lock Rotations")
        lock.trigger()
        w.popup.close()
        self.assertTrue(w.navigation.lock_rotations)
        drag()
        self.assertEqual(camera,v.camera)
        self.assertEqual(old,(self.d.state(),self.d.depth))

    def test_timeline_scrub_one_transaction_and_reject_during_live_command(self):
        block,hole = self.stock()
        w,d = self.w,self.d
        end = d.create("block","Loose",x=75,length=5,width=5,height=5)
        w.sync()
        self.pump()
        before = d.state(),d.depth
        slider = w.part_nav.timeline.slider
        start = QPoint(slider.width()-8,slider.height()//2)
        QTest.mousePress(slider,Qt.LeftButton,pos=start)
        QTest.mouseMove(slider,slider.rect().center())
        QTest.mouseMove(slider,QPoint(6,start.y()))
        self.assertEqual(before,(d.state(),d.depth))
        QTest.mouseRelease(slider,Qt.LeftButton,pos=QPoint(6,start.y()))
        self.pump()
        self.assertEqual(w.part_nav.current,block)
        self.assertEqual(d.depth,before[1]+1)
        w.command("undo")
        self.assertEqual(d.state(),before[0])
        self.assertEqual(w.part_nav.current,end)
        w.command("block")
        panel = w.editor
        QTest.mouseClick(w.part_nav.timeline.previous,Qt.LeftButton)
        self.assertEqual(w.part_nav.current,end)
        self.assertEqual(slider.value(),3)
        self.assertIs(w.editor,panel)
        self.assertEqual(d.state(),before[0])
        w.cancel()
        self.cell(w.tree,w.items[hole],0,right=True)
        self.action("Make Current Feature")
        self.assertEqual(w.part_nav.current,hole)
        self.assertNotIn(end,w.scene_ids)

    def test_assembly_header_component_visibility_work_and_ribbon_constraints(self):
        base,moving,mid,stock = self.joint()
        w,d = self.w,self.d
        before = d.state(),d.depth
        w.search("Assembly Navigator")
        self.pump()
        self.assertTrue(w.assembly.isVisible())
        self.header(w.assembly,"Count")
        self.assertFalse(w.assembly.isColumnHidden(6))
        self.cell(w.assembly,w.occ_items[moving],1)
        self.assertNotIn(moving+"@"+stock,w.scene_ids)
        self.assertIn(base+"@"+stock,w.scene_ids)
        self.cell(w.assembly,w.occ_items[moving],1)
        self.assertIn(moving+"@"+stock,w.scene_ids)
        self.cell(w.assembly,w.occ_items[moving],0)
        w.search("Show Constraints of Component")
        self.pump()
        nav = w.resources.constraints
        self.assertTrue(nav.isVisible())
        self.assertEqual(set(nav.rows),{mid})
        self.header(nav.tree,"Moving Component")
        self.assertFalse(nav.tree.isColumnHidden(4))
        w.resources.buttons["assembly"].click()
        self.cell(w.assembly,w.occ_items[moving],0,double=True)
        self.assertEqual(d.work,moving)
        self.assertEqual(w.display_root,"")
        self.assertIn(base+"@"+stock,w.scene_ids)
        self.assertEqual(before,(d.state(),d.depth))
