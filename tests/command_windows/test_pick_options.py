"""Shortcuts into the live filter model, per-command rule model and assembly solver."""
from pathlib import Path
from tempfile import TemporaryDirectory

import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QDialogButtonBox

from assembly.actions import add_component
from core.frames import ABS,Frame
from core.model import Document
from .test_host import WindowCase


class PickOptions(WindowCase):
    def test_constraint_menu_and_editor_have_distinct_icons_in_both_themes(self):
        from ui.parameters.relation_art import ART,artwork
        from assembly.solver import KINDS
        self.assertFalse(set(KINDS)-ART.keys())
        w=self.w
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.key(i)=="Assembly"))
        def entries(menu):
            for action in menu.actions():
                if action.menu():
                    yield from entries(action.menu())
                elif action.data():
                    yield action
        for theme in ("light","dark"):
            w.appearance.apply("en",theme)
            self.pump()
            items=list(entries(w.ribbon_buttons["constraint"].menu()))
            self.assertEqual({"constraint/"+key for key in (*KINDS,"Align/Lock")},{i.data() for i in items})
            self.assertEqual(len({i.icon().cacheKey() for i in items}),len(items))
            for key in ART:
                self.assertFalse(artwork(key,theme=="dark").pixmap(24,24).isNull())
            p=self.open("constraint")
            box=p.fields["kind"]
            self.assertFalse(any(box.itemIcon(i).isNull() for i in range(box.count())))
            self.click(p.cancel)

    def make_pair(self, round=False, spacing=7):
        d=self.d
        first = d.commit(add_component(d, "Stock", frame=Frame((0,0,0))))
        d.make_work_part(first)
        uid = (d.create("sphere", "Ball", diameter=10) if round=="sphere" else
               d.create("cylinder", "Pin", diameter=10, height=12) if round else
               d.create("block", "Plate", length=12, width=10, height=6))
        d.make_work_part("")
        second = d.commit(add_component(d,"Stop",d.model.owners[first],frame=Frame((spacing,0,20))))
        self.w.sync()
        self.w.select("")
        return first,second,uid

    def test_ordinary_left_click_front_face_and_held_list_with_deeper_faces(self):
        from ui.selection.picking import QuickPick
        a,b,body=self.make_pair(spacing=26)
        w,v=self.w,self.w.view
        v.orient(ABS)
        v.fit()
        w.set_filter("component")
        self.pump()
        p=self.open("assembly_align")
        self.assertEqual(w.filter.currentData(),"all")
        x=v.project((6,5,6)).toPoint()
        y=v.project((32,5,26)).toPoint()
        w.selection.delay.delay=125
        timer=QSignalSpy(w.selection.delay.timer.timeout)
        QTest.mousePress(v,Qt.LeftButton,pos=x)
        self.assertFalse(p.selected)
        self.assertTrue(timer.wait(2000) or timer.count())
        QTest.mouseRelease(v,Qt.LeftButton,pos=x)
        self.pump()
        popup=w.popup
        self.assertIsInstance(popup,QuickPick)
        self.assertGreaterEqual(len(popup.candidates),2)
        self.assertTrue(all(key=="face" for _,key in popup.candidates))
        self.assertFalse(p.selected)
        popup.close()
        self.pump()
        QTest.mouseClick(v,Qt.LeftButton,pos=x)
        self.assertEqual(p.selected["moving"][:2],(a,body+".Top"))
        self.assertEqual(p.active,"reference")
        QTest.mouseClick(v,Qt.LeftButton,pos=y)
        self.pump()
        self.assertEqual(p.selected["reference"][:2],(b,body+".Top"))
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.ok)
        self.assertEqual(w.filter.currentData(),"component")
        self.assertEqual(self.d.design[self.d.target]["mates"][-1]["local"],body+".Top")

    def test_named_pair_left_clicks_delay_clear_and_cancel(self):
        from PySide6.QtCore import QPoint
        a,b,body = self.make_pair(spacing=26)
        d,w,v = self.d,self.w,self.w.view
        before = d.state(),d.depth
        v.orient(ABS)
        v.fit()
        self.pump()
        for relation in ("Touch", "Distance", "Parallel", "Perpendicular", "Angle"):
            with self.subTest(relation=relation):
                w.select("")
                p=self.open("constraint/"+relation)
                self.assertEqual(w.command_host.windowTitle(),relation)
                self.assertFalse(p.pair_controls.details.isChecked())
                self.assertTrue(p.steps["moving"].target.isVisible())
                toggle=p.fields["delay_position"]
                QTest.mouseClick(toggle,Qt.LeftButton,pos=QPoint(8,toggle.height()//2))
                self.assertTrue(p.value("delay_position"))
                QTest.mouseClick(v,Qt.LeftButton,pos=v.project((6,5,6)).toPoint())
                self.pump()
                self.assertEqual((p.value("moving"),p.value("local")),(a,body+".Top"))
                if relation not in ("Parallel","Perpendicular"):
                    self.assertFalse(p.ok.isEnabled())
                    self.assertFalse(p.steps["reference"].complete)
                QTest.mouseClick(v,Qt.LeftButton,pos=v.project((32,5,26)).toPoint())
                self.pump()
                self.assertEqual((p.value("reference"),p.value("remote")),(b,body+".Top"))
                self.assertTrue(p.ok.isEnabled(),p.feedback.text())
                self.assertFalse(p.pair_controls.details.isChecked())
                self.assertIsNone(v.handle)
                self.assertEqual((d.state(),d.depth),before)
                self.click(p.steps["reference"].clear)
                self.assertFalse(p.ok.isEnabled())
                self.assertFalse(p.steps["reference"].complete)
                self.click(p.steps["reference"].more)
                options=p.steps["reference"].options_dialog
                options.candidates.setCurrentRow(0)
                options.accept()
                self.pump()
                self.assertTrue(p.steps["reference"].complete)
                self.assertEqual(p.value("reference"),"")
                self.assertTrue(p.ok.isEnabled(),p.feedback.text())
                self.click(p.pair_controls.details)
                self.assertTrue(p.fields["local"].isVisible())
                self.click(p.cancel)
                self.assertEqual((d.state(),d.depth),before)

    def test_hover_delay_search_history_filter_and_highlight_preferences(self):
        from ui.selection.picking import QuickPick
        from PySide6.QtCore import QPoint
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.w.selection.preferences.path = Path(folder.name)/"quickpick.json"
        stock=self.d.create("block","Housing",length=40,width=30,height=8)
        w,v=self.w,self.w.view
        w.sync()
        w.select("")
        v.orient(ABS)
        v.fit()
        self.pump()
        pos=v.project((12,8,8)).toPoint()
        w.selection.delay.delay=125
        timer=QSignalSpy(w.selection.delay.timer.timeout)
        QTest.mouseMove(v,pos+QPoint(8,8))
        QTest.mouseMove(v,pos)
        self.assertTrue(timer.wait(2000) or timer.count())
        self.assertTrue(w.selection.delay.armed)
        QTest.mouseClick(v,Qt.LeftButton,pos=pos)
        self.pump()
        menu=w.popup
        self.assertIsInstance(menu,QuickPick)
        settings={a.data():a for a in menu.options.actions() if a.data()}
        delays=next(a.menu() for a in menu.options.actions() if a.menu()).actions()
        delays[0].trigger()
        delays[2].trigger()
        self.assertEqual([a.isChecked() for a in delays],[False,False,True])
        self.assertEqual(w.selection.delay.delay,950)
        settings["filter"].trigger()
        self.assertTrue(menu.filter.isHidden())
        settings["highlight"].trigger()
        menu.hovered.emit(menu.candidates[0][0])
        self.assertFalse(v.hover)
        menu.search.setText("Housing")
        drag=menu.title_drag
        center=drag.rect().center()
        QTest.mousePress(drag,Qt.LeftButton,pos=center)
        QTest.mouseMove(drag,center+QPoint(-40,31))
        QTest.mouseRelease(drag,Qt.LeftButton,pos=center)
        self.assertIsNotNone(w.selection.list_position)
        menu.close()
        self.pump()
        w.selection.quick_pick([stock,stock+":Face1"])
        self.pump()
        self.assertTrue(w.popup.filter.isHidden())
        self.assertIn("Housing",w.popup.search.completer().model().stringList())
        self.assertFalse(w.view.selected)
        w.popup.close()

    def test_ribbon_split_compact_preview_reverse_save_and_undo(self):
        first, second, body = self.make_pair()
        w,d=self.w,self.d
        before=d.state(),d.depth
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.key(i)=="Assembly"))
        action=next(a for a in w.ribbon_buttons["constraint"].menu().actions() if a.data()=="constraint/Align")
        action.trigger()
        self.pump()
        p=w.editor
        self.assertEqual(self.host.windowTitle(),"Align")
        self.assertEqual(p.active,"moving")
        self.assertFalse(p.ok.isEnabled())
        self.assertLess(self.host.height(),265)
        self.assertEqual(set(p.steps),{"moving","reference"})
        self.assertTrue(w.intent.pointer.isVisible())
        self.assertTrue(p.steps["moving"].target.isVisible())
        self.assertTrue(p.steps["moving"].more.isVisible())
        self.assertFalse(p.steps["moving"].complete)
        w.select(f"{first}@{body}:Face1")
        self.assertEqual(p.active,"reference")
        self.assertTrue(p.steps["moving"].complete)
        self.assertFalse(p.steps["reference"].complete)
        self.assertFalse(p.ok.isEnabled())
        w.select(f"{first}@{body}:Face2")
        self.assertFalse(p.ok.isEnabled())
        self.assertTrue(p.feedback.isVisible())
        w.select(f"{second}@{body}:Face2")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        pose = p.change.model.parts[d.target].poses[first]
        self.click(p.reverse)
        self.assertNotEqual(pose,p.change.model.parts[d.target].poses[first])
        self.assertEqual(before,(d.state(),d.depth))
        self.click(p.ok)
        self.assertFalse(w.intent.pointer.isVisible())
        mate=d.design[d.target]["mates"][0]
        self.assertEqual((mate["kind"],mate["moving"],mate["reference"],mate["reverse"]),
                         ("Align",first,second,True))
        with TemporaryDirectory() as directory:
            file=Path(directory)/"aligned.ascend"
            d.save(file)
            restored=Document.open(file)
            self.assertEqual(d.design, restored.design)
        d.undo()
        self.assertEqual(before[0],d.state())

    def test_spherical_center_inference_and_locked_rotation_rejection(self):
        a,b,body=self.make_pair("sphere")
        p=self.open("assembly_align")
        self.assertFalse(p.reverse.isEnabled())
        p.take(f"{a}@{body}:Face1")
        p.take(f"{b}@{body}:Face1")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertFalse(p.reverse.isEnabled())
        self.assertFalse(p.lock.isEnabled())
        self.assertAlmostEqual(p.change.model.parts[self.d.target].poses[a].o[0],7)
        self.click(p.ok)
        record=self.d.design[self.d.target]["mates"][0]
        self.assertEqual(record["kind"],"Coincident")
        self.assertTrue(record["local"].endswith(".Point Sphere"))
        with TemporaryDirectory() as directory:
            filename=Path(directory)/"ball.ascend"
            self.d.save(filename)
            restored=Document.open(filename)
            self.assertEqual(restored.active.poses,self.d.active.poses)
        self.d.undo()
        self.w.sync()
        self.w.select("")
        p=self.open("constraint/Align/Lock")
        self.assertFalse(p.prefer.isVisible())
        p.take(f"{a}@{body}:Face1")
        self.assertFalse(p.selected)
        self.assertIn("lock rotation",p.feedback.text())

    def test_preselection_delayed_update_apply_and_new_pair(self):
        a,b,body=self.make_pair()
        w,d=self.w,self.d
        picks=(f"{a}@{body}:Face1",f"{b}@{body}:Face2")
        w.gestures.picks.apply(picks,append=False)
        self.assertEqual(w.gestures.picks.current(),picks)
        p=self.open("constraint/Align/Lock")
        self.assertTrue(p.lock.isChecked())
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertTrue(p.reverse.isEnabled())
        from unittest.mock import patch
        with patch.object(w,"display",wraps=w.display) as display:
            self.click(p.fold)
            p.delay.setChecked(True)
            self.assertEqual(display.call_args.args,(None,))
            pose=p.change.model.parts[d.target].poses[a]
            self.assertNotEqual(pose,d.active.poses[a])
            self.click(p.apply)
        for attr in ("o","x","y","z"):
            for actual,expected in zip(getattr(d.active.poses[a],attr),getattr(pose,attr)):
                self.assertAlmostEqual(actual,expected,places=10)
        self.assertTrue(d.design[d.target]["mates"][0]["lock"])
        self.assertFalse(p.selected)
        self.assertEqual(p.active,"moving")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertEqual(len(d.design[d.target]["mates"]),1)
        d.undo()
        self.assertFalse(d.design[d.target]["mates"])

    def test_prefer_center_axis_round_rejection_and_cancel(self):
        first, second, body = self.make_pair(True)
        d,w=self.d,self.w
        before=d.state(),d.depth
        face=next(i for i,f in enumerate(d.model.parts[d.model.owners[first]].shapes[body].Faces,1)
                  if isinstance(f.Surface,Part.Cylinder))
        p=self.open("constraint/Align")
        p.prefer.setChecked(False)
        w.select(f"{first}@{body}:Face{face}")
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.selected)
        p.prefer.setChecked(True)
        p.take(f"{first}@{body}:Face{face}")
        p.take(f"{second}@{body}:Face{face}")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertFalse(p.offset.isEnabled())
        self.assertAlmostEqual(p.change.model.parts[d.target].poses[first].o[0],7)
        self.click(p.fold)
        self.assertTrue(p.advanced.isVisible())
        p.prefer.setChecked(False)
        self.assertFalse(p.selected)
        self.assertFalse(p.apply.isEnabled())
        self.click(p.cancel)
        self.assertEqual(before,(d.state(),d.depth))

    def test_ellipsis_filter_staging_and_pick_by_name(self):
        first, second, body = self.make_pair()
        w=self.w
        p=self.open("constraint/Align")
        s=p.steps["moving"]
        self.click(s.more)
        dialog=s.options_dialog
        self.assertTrue(dialog.isVisible())
        dialog.type.setCurrentIndex(dialog.type.findData("face"))
        dialog.subtype.setCurrentIndex(dialog.subtype.findData("Cylinder"))
        dialog.priority.setCurrentIndex(dialog.priority.findData("face"))
        self.click(dialog.actions.button(QDialogButtonBox.Cancel))
        self.assertFalse(w.filters.rules)
        self.assertEqual(w.selection.priority.currentData(),"auto")
        self.assertFalse(p.selected)
        self.click(s.more)
        dialog=s.options_dialog
        QTest.keyClicks(dialog.search, "Stock")
        visible=[dialog.candidates.item(i) for i in range(dialog.candidates.count())
                 if not dialog.candidates.item(i).isHidden()]
        self.assertTrue(visible)
        self.assertTrue(all("Stock" in item.text() for item in visible))
        row=next(item for item in visible if item.data(Qt.UserRole)==first+"@ABS.XY")
        dialog.candidates.setCurrentItem(row)
        dialog.type.setCurrentIndex(dialog.type.findData("face"))
        dialog.subtype.setCurrentIndex(dialog.subtype.findData("Plane"))
        dialog.priority.setCurrentIndex(dialog.priority.findData("face"))
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(w.filters.rules,{"face":{"Plane"}})
        self.assertEqual(w.selection.priority.currentData(),"face")
        self.assertEqual(p.selected["moving"][:2], (first,"ABS.XY"))
        self.assertEqual(p.active,"reference")
        self.assertFalse(p.ok.isEnabled())
        p.take(f"{second}@{body}:Face1")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.cancel)
        self.assertFalse(w.filters.rules)
        self.assertFalse(w.intent.pointer.isVisible())
        self.assertEqual(w.selection.priority.currentData(),"auto")

    def test_command_scope_and_explicit_global_change_on_cancel(self):
        w=self.w
        p=self.open("plane")
        s=p.steps[p.active]
        self.click(s.more)
        dlg=s.options_dialog
        dlg.scope.setCurrentIndex(dlg.scope.findData("children"))
        dlg.priority.setCurrentIndex(dlg.priority.findData("face"))
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(w.selection.scope.currentData(),"children")
        w.selection.priority.setCurrentIndex(w.selection.priority.findData("edge"))
        self.click(p.cancel)
        self.assertEqual(w.selection.scope.currentData(),"all")
        self.assertEqual(w.selection.priority.currentData(),"edge")

    def test_datum_picker_and_object_specific_types(self):
        w=self.w
        p=self.open("plane")
        self.assertEqual(p.mode.currentData(), "inferred")
        p.mode.setCurrentIndex(p.mode.findData("principal"))
        self.pump()
        step=p.steps[p.active]
        self.click(step.target)
        pointer=w.intent.pointer
        pointer.populate()
        self.assertTrue(pointer.isVisible())
        item=next(a for a in pointer.menu.actions() if a.data()=="csys")
        item.trigger()
        self.assertEqual(w.filter.currentData(),"csys")
        self.click(step.more)
        dlg=step.options_dialog
        self.assertEqual(dlg.type.currentData(),"csys")
        self.assertEqual(dlg.candidates.currentItem().data(Qt.UserRole),"ABS")
        self.assertIsNone(dlg.rule)
        dlg.reject()
        self.pump()
        self.assertIs(w.editor,p)
        self.click(p.cancel)
        self.assertEqual(w.filter.currentData(),"all")

    def test_ellipsis_and_floating_menu_use_collector_rules(self):
        w=self.w
        self.d.create("block","Plate",length=12,width=10,height=6)
        w.sync()
        p=self.open("fillet")
        step = p.edge_step
        initial=w.intent.rule.currentData()
        self.click(step.more)
        dlg=step.options_dialog
        self.assertIsNotNone(dlg.rule)
        dlg.rule.setCurrentIndex(dlg.rule.findData("Connected"))
        dlg.reject()
        self.pump()
        self.assertEqual(w.intent.rule.currentData(),initial)
        self.click(step.more)
        dlg=step.options_dialog
        dlg.rule.setCurrentIndex(dlg.rule.findData("Single"))
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(w.intent.rule.currentData(),"Single")
        pointer=w.intent.pointer
        pointer.populate()
        next(a for a in pointer.menu.actions() if a.data()=="Connected").trigger()
        self.assertEqual(w.intent.rule.currentData(),"Connected")
        self.assertEqual(p.edge_rule.currentData(),"Connected")
        self.click(p.cancel)
        self.assertFalse(pointer.isVisible())
