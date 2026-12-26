"""Exercise the actual history rail, tree, saved sketch visibility and hit testing."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest

from assembly.actions import add_component
from core.display import layer
from core.design import feature
from core.frames import ABS, Frame
from core.model import Document
from core.organize import reorder
from tests.command_windows.test_host import WindowCase
from tests.integration import test_navigator_interaction as navigator


class HistoryPointer(WindowCase):
    # Reuse the real offscreen context menu and header gestures from U5.
    cell = navigator.NavigatorInteraction.cell
    header = navigator.NavigatorInteraction.header
    action = navigator.NavigatorInteraction.action

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        settings = patch("ui.shell.navigator_options.profile_path",return_value=self.root/"nav.json")
        settings.start()
        self.addCleanup(settings.stop)
        super().setUp()
        self.w.resize(1450,900)
        self.w.activateWindow()
        self.pump()

    def reopen(self):
        path = self.root / "Plate.FCStd"
        self.d.save(path)
        self.w.replace(Document.open(path))
        self.d = self.w.doc
        self.pump()

    def plate(self):
        sketch = self.d.create("sketch","Outline",plane="ABS.XY",
                               elements=[dict(type="rectangle",x=0,y=0,width=40,height=25)])
        body = self.d.create("extrude","Plate",section=sketch,end=9,plane="ABS.XY")
        self.w.sync()
        self.w.view.orient(ABS)
        self.w.view.fit()
        self.pump()
        return sketch,body

    def stations(self):
        ids = [self.d.create("block",f"Pad {i}",x=i*10,length=8,width=5,height=4)
               for i in range(5)]
        self.w.sync()
        self.pump()
        return ids

    def ctrl(self, uid, column):
        tree = self.w.tree
        item = self.w.items[uid]
        tree.scrollToItem(item)
        tree.scrollTo(tree.indexFromItem(item,column))
        self.pump()
        rect = tree.visualRect(tree.indexFromItem(item,column))
        self.assertIs(tree.itemAt(rect.center()),item)
        QTest.mouseClick(tree.viewport(),Qt.LeftButton,Qt.ControlModifier,rect.center())
        self.pump()

    def test_click_rail_absolute_ctrl_click_and_reopen(self):
        ids = self.stations()
        w = self.w
        rail = w.part_nav.timeline.slider
        start = self.d.depth
        QTest.mouseClick(rail,Qt.LeftButton,pos=rail.rect().center())
        self.pump()
        self.assertEqual(w.part_nav.current,ids[2])
        self.assertEqual(rail.value(),3)
        self.assertEqual(self.d.depth,start+1)
        self.assertEqual(set(w.scene_ids),set(ids[:3]))
        end = QPoint(rail.width()-2,rail.height()//2)
        QTest.mouseClick(rail,Qt.LeftButton,Qt.ControlModifier,end)
        self.pump()
        self.assertEqual(w.part_nav.current,ids[4])
        self.assertEqual(w.part_nav.timeline.counter.text(),"5/5")
        w.command("undo")
        self.assertEqual(w.part_nav.current,ids[2])
        w.command("redo")
        self.assertEqual(w.part_nav.current,ids[4])
        self.ctrl(ids[1],2)
        self.assertEqual(w.part_nav.current,ids[1])
        self.assertEqual(w.part_nav.timeline.counter.text(),"2/5")
        self.reopen()
        self.assertEqual(w.part_nav.current,ids[1])
        self.assertEqual(set(w.scene_ids),set(ids[:2]))
        self.header(w.tree,"Time Stamp")
        self.ctrl(ids[3],4)
        self.assertEqual(w.part_nav.current,ids[3])
        self.assertEqual(w.items[ids[3]].text(4),"4")

    def test_track_drag_previews_once_and_reorder_updates_current_timestamp(self):
        ids = self.stations()
        w,d = self.w,self.d
        rail = w.part_nav.timeline.slider
        before = d.state(),d.depth
        QTest.mousePress(rail,Qt.LeftButton,pos=QPoint(3,rail.height()//2))
        self.assertEqual(w.part_nav.timeline.counter.text(),"1/5")
        QTest.mouseMove(rail,rail.rect().center())
        self.assertEqual(w.part_nav.timeline.counter.text(),"3/5")
        self.assertEqual(before,(d.state(),d.depth))
        QTest.mouseRelease(rail,Qt.LeftButton,pos=rail.rect().center())
        self.pump()
        self.assertEqual(d.depth,before[1]+1)
        self.assertEqual(w.part_nav.current,ids[2])
        QTest.mouseClick(w.part_nav.timeline.end,Qt.LeftButton)
        self.pump()
        self.assertEqual(d.state(),before[0])
        w.commit_change(reorder(d,ids[1],1))
        self.assertEqual(w.items[ids[1]].text(4),"3")
        self.assertEqual(w.items[ids[2]].text(4),"2")
        self.ctrl(ids[1],2)
        self.assertEqual(w.part_nav.timeline.counter.text(),"3/5")
        w.command("undo")
        w.command("undo")
        self.assertEqual(w.items[ids[1]].text(4),"2")
        self.assertEqual(w.part_nav.current,ids[-1])

    def test_escape_cancels_drag_before_release_then_arrow_keys_still_work(self):
        ids = self.stations()
        nav = self.w.part_nav
        rail = nav.timeline.slider
        before = self.d.state(),self.d.depth
        at = QPoint(3,rail.height()//2)
        QTest.mousePress(rail,Qt.LeftButton,pos=at)
        self.assertEqual(nav.timeline.counter.text(),"1/5")
        QTest.keyClick(rail,Qt.Key_Escape)
        self.pump()
        self.assertFalse(rail.isSliderDown())
        self.assertEqual(nav.timeline.counter.text(),"5/5")
        QTest.mouseRelease(rail,Qt.LeftButton,pos=at)
        self.pump()
        self.assertEqual((self.d.state(),self.d.depth),before)
        QTest.keyClick(rail,Qt.Key_Left)
        self.pump()
        self.assertEqual(nav.current,ids[-2])
        self.assertEqual(self.d.depth,before[1]+1)

    def test_history_press_cannot_outlive_the_command_that_blocked_it(self):
        ids = self.stations()
        nav,w = self.w.part_nav,self.w
        rail = nav.timeline.slider
        before = self.d.state(),self.d.depth
        tree = w.tree
        rect = tree.visualRect(tree.indexFromItem(w.items[ids[0]],2))
        self.assertIs(tree.itemAt(rect.center()),w.items[ids[0]])
        for control,at in ((rail,QPoint(3,rail.height()//2)),
                           (nav.timeline.first,nav.timeline.first.rect().center()),
                           (tree.viewport(),rect.center())):
            with self.subTest(control=control.accessibleName()):
                self.open("through_curves")
                QTest.mousePress(control,Qt.LeftButton,pos=at)
                self.pump()
                self.assertEqual(nav.timeline.counter.text(),"5/5")
                QTest.keyClick(control,Qt.Key_Escape)
                self.pump()
                self.assertIsNone(w.editor)
                QTest.mouseRelease(control,Qt.LeftButton,pos=at)
                self.pump()
                self.assertEqual(nav.current,ids[-1])
                self.assertEqual((self.d.state(),self.d.depth),before)

    def test_revision_changed_during_scrub_rejects_stale_mouse_release(self):
        ids = self.stations()
        nav,w = self.w.part_nav,self.w
        rail = nav.timeline.slider
        at = QPoint(3,rail.height()//2)
        QTest.mousePress(rail,Qt.LeftButton,pos=at)
        self.d.revise(ids[0],height=9)
        changed = self.d.state(),self.d.depth
        QTest.mouseRelease(rail,Qt.LeftButton,pos=at)
        self.pump()
        self.assertEqual((self.d.state(),self.d.depth),changed)
        self.assertEqual(nav.timeline.counter.text(),"5/5")
        self.assertEqual(nav.current,ids[-1])
        w.sync()
        QTest.mouseClick(rail,Qt.LeftButton,pos=at)
        self.pump()
        self.assertEqual(nav.current,ids[0])

    def test_held_ctrl_timestamp_cannot_jump_when_a_curve_pick_is_cancelled(self):
        ids = self.stations()
        w = self.w
        tree = w.tree
        self.header(tree, "Time Stamp")
        w.set_filter("solid")
        before = self.d.state(), self.d.depth
        panel = self.open("through_curves")
        self.click(panel.input_rows.rows["sections"].pick)
        self.assertNotEqual(w.filter.currentData(), "solid")
        index = tree.indexFromItem(w.items[ids[0]], 4)
        tree.scrollTo(index)
        self.pump()
        at = tree.visualRect(index).center()
        self.assertIs(tree.itemAt(at), w.items[ids[0]])
        QTest.mousePress(tree.viewport(), Qt.LeftButton, Qt.ControlModifier, at)
        self.pump()
        QTest.keyClick(tree.viewport(), Qt.Key_Escape)
        self.pump()
        QTest.mouseRelease(tree.viewport(), Qt.LeftButton, pos=at)
        self.pump()
        self.assertIsNone(w.editor)
        self.assertEqual(w.filter.currentData(), "solid")
        self.assertEqual(w.part_nav.timeline.counter.text(), "5/5")
        self.assertEqual((self.d.state(), self.d.depth), before)
        self.ctrl(ids[0], 4)
        self.assertEqual(w.part_nav.timeline.counter.text(), "1/5")

    def test_control_name_keeps_extended_selection_and_active_edit_owns_history(self):
        ids = self.stations()
        w = self.w
        before = self.d.state(),self.d.depth
        self.cell(w.tree,w.items[ids[0]],0)
        self.ctrl(ids[2],0)
        self.assertEqual({i.data(0,Qt.UserRole) for i in w.tree.selectedItems()},{ids[0],ids[2]})
        self.assertEqual(w.part_nav.current,ids[-1])
        editor = self.open("block")
        rail = w.part_nav.timeline.slider
        self.ctrl(ids[0],2)
        QTest.mouseClick(rail,Qt.LeftButton,Qt.ControlModifier,rail.rect().center())
        self.pump()
        self.assertEqual(w.part_nav.current,ids[-1])
        self.assertEqual(rail.value(),5)
        self.assertIs(w.editor,editor)
        w.cancel()
        self.assertEqual(before,(self.d.state(),self.d.depth))

    def test_eye_shows_exact_consumed_sketch_undo_redo_reopen_and_hide(self):
        sketch,body = self.plate()
        w = self.w
        before = self.d.state(),self.d.depth
        self.assertNotIn(sketch,w.scene_ids)
        self.assertTrue(w.items[sketch].icon(1).isNull())
        self.cell(w.tree,w.items[sketch],1)
        self.assertIn(sketch,w.scene_ids)
        self.assertIn(body,w.scene_ids)
        self.assertFalse(w.items[sketch].icon(1).isNull())
        self.assertTrue(w.scene_ids[sketch]["shape"].isEqual(self.d.active.shapes[sketch]))
        self.assertEqual(set(self.d.active.outputs),{body})
        self.assertEqual(self.d.depth,before[1]+1)
        w.command("undo")
        self.assertNotIn(sketch,w.scene_ids)
        self.assertEqual(before,(self.d.state(),self.d.depth))
        w.command("redo")
        self.assertIn(sketch,w.scene_ids)
        self.d.revise(body,end=14)
        w.sync()
        self.assertIn(sketch,w.scene_ids)
        self.reopen()
        self.assertIn(sketch,w.scene_ids)
        self.cell(w.tree,w.items[sketch],0,right=True)
        self.action("Hide")
        self.assertNotIn(sketch,w.scene_ids)
        self.reopen()
        self.assertEqual(set(w.scene_ids),{body})
        self.cell(w.tree,w.items[sketch],0,right=True)
        self.action("Show")
        self.assertIn(sketch,w.scene_ids)

    def test_parent_shortcut_coincident_section_is_drawn_pickable_and_editable(self):
        sketch,body = self.plate()
        w,v = self.w,self.w.view
        w.select("")
        # The top edge of the result has the same projection as the
        # section, but sits 9 mm nearer to the viewer.
        point = v.project((20,0,0)).toPoint()
        def sample():
            image = v.grab().toImage()
            ratio = image.devicePixelRatio()
            return [image.pixelColor(round(point.x()*ratio),round((point.y()+dy)*ratio)).rgb()
                    for dy in range(-2,3)]
        baseline = sample()
        self.cell(w.tree,w.items[body],0,right=True)
        self.action("Show Sketch")
        self.assertIn(sketch,w.scene_ids)
        w.select("")
        v.set_hover("")
        self.pump()
        self.assertNotEqual(sample(),baseline,"The sketch was hidden behind the coincident solid")
        hits = v.candidates(QPointF(point))
        self.assertEqual(hits[0],sketch)
        self.assertIn(body,hits)
        self.assertTrue(any(key.startswith(body+":Edge") for key in w.selection.list_at(QPointF(point))))
        w.set_filter("curve")
        QTest.mouseMove(v,point)
        self.pump()
        self.assertEqual(v.hover,sketch)
        QTest.mouseClick(v,Qt.LeftButton,pos=point)
        self.pump()
        self.assertEqual(v.selected,sketch)
        w.set_filter("all")
        before = self.d.state(),self.d.depth
        QTest.mouseDClick(v,Qt.LeftButton,pos=point)
        self.pump()
        self.assertIsNotNone(w.editor)
        self.assertEqual(w.editor.uid,sketch)
        self.assertTrue(w.editor.mode_bar.isVisible())
        w.cancel()
        self.pump()
        self.assertEqual(before,(self.d.state(),self.d.depth))
        self.assertIn(sketch,w.scene_ids)
        self.assertIn(body,w.scene_ids)

    def test_nested_sketch_behind_cover_regenerates_and_obeys_section_cut(self):
        d,w,v = self.d,self.w,self.w.view
        source = feature("sketch","Nested outline",dict(plane="ABS.XY",
                         elements=[dict(type="rectangle",x=2,y=1,width=11,height=8)]))
        sketch = source["id"]
        body = d.commit(d.plan_feature("extrude","Extrusion",dict(section=sketch,end=8),nested=source))
        cover = d.create("block","Cover",x=-4,y=-4,z=14,length=25,width=20,height=4)
        w.sync()
        v.orient(ABS)
        v.fit()
        w.select("")
        self.pump()
        point = v.project((8,1,0))
        def pixel():
            image = v.grab().toImage()
            return image.pixelColor((point*image.devicePixelRatio()).toPoint()).rgb()
        baseline = pixel()
        self.cell(w.tree,w.items[sketch],1)
        w.select("")
        self.pump()
        self.assertNotEqual(pixel(),baseline)
        self.assertEqual(v.candidates(point)[0],sketch)
        self.assertEqual(v.scene.hits(v,point,"solid")[0],cover)
        v.set_clip(ABS,offset=10,flip=True)
        self.pump()
        self.assertNotIn(sketch,v.candidates(point))
        self.assertEqual(pixel(),baseline)
        v.set_clip()
        d.revise(sketch,elements=[dict(type="rectangle",x=2,y=1,width=16,height=8)])
        w.sync()
        self.assertAlmostEqual(w.scene_ids[sketch]["shape"].BoundBox.XLength,16)
        self.assertAlmostEqual(d.active.shapes[body].Volume,16*8*8)
        w.command("undo")
        self.assertAlmostEqual(w.scene_ids[sketch]["shape"].BoundBox.XLength,11)
        self.assertEqual(set(d.active.outputs),{body,cover})

    def test_multiple_direct_sketch_parents_show_in_one_undo_step(self):
        d,w = self.d,self.w
        other = d.add("plane","Upper",mode="offset",plane="ABS.XY",distance=15)
        ids = [d.create("sketch",f"Station {i}",plane=plane,
                        elements=[dict(type="circle",x=0,y=0,diameter=10+4*i)])
               for i,plane in enumerate(("ABS.XY",other))]
        loft = d.create("through_curves","Loft",sections=ids,ruled=True,output="Solid")
        w.sync()
        before = d.state(),d.depth
        self.assertEqual(set(w.scene_ids),{loft})
        self.cell(w.tree,w.items[loft],0,right=True)
        self.action("Show Sketches")
        self.assertEqual(set(w.scene_ids),{loft,*ids})
        self.assertEqual(set(d.active.outputs),{loft})
        self.assertEqual(d.depth,before[1]+1)
        w.command("undo")
        self.assertEqual((d.state(),d.depth),before)
        self.assertEqual(set(w.scene_ids),{loft})

    def test_revolve_reuses_sketch_visibility_and_obeys_layers(self):
        d,w = self.d,self.w
        sketch = d.create("sketch","Profile",plane="ABS.ZX",
                          elements=[dict(type="rectangle",x=0,y=3,width=16,height=7)])
        d.commit(layer(d,8,target=sketch))
        body = d.create("revolve","Sleeve",section=sketch,axis="ABS.Z")
        w.sync()
        self.assertEqual(set(w.scene_ids),{body})
        w.view.hidden_layers.add(8)
        before = d.state(),d.depth
        self.cell(w.tree,w.items[sketch],1)
        self.assertIn("layer",w.prompt.text().lower())
        self.assertEqual((d.state(),d.depth),before)
        self.assertNotIn(sketch,w.scene_ids)
        w.view.hidden_layers.clear()
        self.cell(w.tree,w.items[sketch],1)
        self.assertEqual(set(w.scene_ids),{body,sketch})
        self.assertEqual(w.scene_ids[sketch]["layers"],[8])
        w.view.hidden_layers.add(8)
        w.visibility("refresh")
        self.assertNotIn(sketch,w.scene_ids)
        self.assertTrue(w.items[sketch].icon(1).isNull())
        w.view.hidden_layers.clear()
        w.visibility("refresh")
        self.assertIn(sketch,w.scene_ids)
        self.assertFalse(w.items[sketch].icon(1).isNull())
        self.assertEqual({entry["id"] for entry in d.model.scene()},{body})
        products = d.model.products(d.design,include_curves=True)
        self.assertEqual([i["name"] for i in products[d.target]["bodies"]],["Sleeve"])

    def test_shared_work_part_and_rollback_never_duplicate_sketch(self):
        d,w = self.d,self.w
        first = d.commit(add_component(d,"Shoe"))
        second = d.commit(add_component(d,"Shoe",d.model.owners[first],frame=Frame((58,0,0))))
        d.make_work_part(first)
        sketch,body = self.plate()
        shown = {sketch,body,second+"@"+sketch,second+"@"+body}
        self.cell(w.tree,w.items[sketch],1)
        self.assertEqual(set(w.scene_ids),shown)
        self.assertEqual(w.scene_ids[second+"@"+sketch]["frame"].o,(58,0,0))
        self.ctrl(sketch,2)
        self.assertEqual(set(w.scene_ids),{sketch,second+"@"+sketch})
        self.assertEqual(set(d.active.outputs),{sketch})
        self.ctrl(body,2)
        self.assertEqual(set(w.scene_ids),shown)
        d.make_work_part("")
        w.sync()
        self.assertEqual(set(w.scene_ids),{p+"@"+key for p in (first,second) for key in (body,sketch)})
        w.hovered(second+"@"+sketch)
        self.assertIn("Outline",w.hint.text())
        self.assertEqual(w.filters.op_for(w.scene_ids[second+"@"+sketch]),"sketch")
        self.reopen()
        self.assertIn(second+"@"+sketch,w.scene_ids)
        self.d.make_work_part(second)
        w.sync()
        self.cell(w.tree,w.items[sketch],1)
        self.assertEqual(set(w.scene_ids),{body,first+"@"+body})
        w.command("undo")
        self.assertIn(sketch,w.scene_ids)

    def test_standalone_eye_active_edit_and_invalid_display_switch(self):
        d,w = self.d,self.w
        sketch = d.create("sketch","Free profile",plane="ABS.XY",
                          elements=[dict(type="circle",x=0,y=0,diameter=10)])
        w.sync()
        self.assertIn(sketch,w.scene_ids)
        self.cell(w.tree,w.items[sketch],1)
        self.assertNotIn(sketch,w.scene_ids)
        w.command("undo")
        self.assertIn(sketch,w.scene_ids)
        self.assertNotIn("show_consumed",w.records[sketch])
        before = d.state(),d.depth
        editor = self.open("block")
        self.cell(w.tree,w.items[sketch],1)
        self.assertIs(w.editor,editor)
        w.cancel()
        self.assertEqual((d.state(),d.depth),before)
        bad = d.design
        bad[d.target]["features"][0]["show_consumed"] = "yes"
        with self.assertRaisesRegex(ValueError,"sketch visibility"):
            d.plan_design(bad)
        self.assertEqual((d.state(),d.depth),before)
