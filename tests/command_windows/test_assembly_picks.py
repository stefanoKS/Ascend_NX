"""Actual component/face picks with the Selection Filter left at its default."""
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from assembly.actions import add_component
from core.frames import ABS,Frame
from core.model import Document
from .test_host import WindowCase


class AssemblyPicks(WindowCase):
    def setUp(self):
        super().setUp()
        w,d = self.w,self.d
        self.a = d.commit(add_component(d,"Plate"))
        d.make_work_part(self.a)
        self.box = d.create("block","Body",length=14,width=10,height=6)
        d.make_work_part("")
        self.b = d.commit(add_component(d,"Plate",d.model.owners[self.a],frame=Frame((26,0,16))))
        self.c = d.commit(add_component(d,"Bushing",frame=Frame((55,5,0))))
        d.make_work_part(self.c)
        self.tube = d.create("cylinder","Sleeve",diameter=10,height=9)
        d.make_work_part("")
        w.resize(1450,900)
        w.sync()
        w.select("")
        w.set_filter("all")
        self.v = w.view
        self.v.orient(ABS)
        self.v.fit()
        self.pump()
        self.left = self.v.project((7,5,6))
        self.right = self.v.project((33,5,22))
        self.rim = self.v.project((60,5,9))
        self.first = self.v.scene.hits(self.v,self.left,"face")[0]
        self.second = self.v.scene.hits(self.v,self.right,"face")[0]
        self.before = d.state(),d.depth

    def pick(self,point):
        QTest.mouseClick(self.v,Qt.LeftButton,pos=point.toPoint())
        self.pump()

    def check_point_choices(self,p,allowed):
        for key,cid in (("moving",self.a),("reference",self.b)):
            step = p.steps[key]
            self.click(step.more)
            dlg = step.options_dialog
            uid = cid+"@ABS.O"
            self.assertEqual(dlg.type.findData("point")>=0,allowed)
            self.assertEqual(step.box.findData(uid)>=0,allowed)
            self.assertEqual(p.accepts_pick(uid),allowed)
            self.assertGreaterEqual(dlg.type.findData("axis"),0)
            self.assertGreaterEqual(dlg.type.findData("plane"),0)
            self.click(dlg.actions.button(QDialogButtonBox.Cancel))
            self.assertIs(self.w.editor,p)
            self.assertFalse(p.selected)

    def test_fixed_align_lock_removes_points_and_restores_starting_filter(self):
        self.w.set_filter("point")
        p = self.open("constraint/Align/Lock")
        self.assertEqual(self.w.filter.currentData(),"all")
        self.assertFalse(p.lock.isVisible())
        self.check_point_choices(p,False)
        self.click(p.steps["moving"].target)
        self.pick(self.left)
        self.pick(self.right)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.cancel)
        self.assertEqual(self.w.filter.currentData(),"point")
        self.assertIsNone(self.w.intent.pointer.source)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_align_lock_toggle_refreshes_named_and_viewport_options(self):
        p = self.open("constraint/Align")
        self.click(p.fold)
        self.check_point_choices(p,True)
        self.w.set_filter("point")
        QTest.mouseClick(p.lock,Qt.LeftButton,pos=QPoint(8,p.lock.height()//2))
        self.pump()
        self.assertTrue(p.lock.isChecked())
        self.assertEqual(self.w.filter.currentData(),"all")
        self.assertLess(p.fields["moving"].findData(self.a+"@ABS.O"),0)
        self.check_point_choices(p,False)
        QTest.mouseClick(p.lock,Qt.LeftButton,pos=QPoint(8,p.lock.height()//2))
        self.pump()
        self.assertGreaterEqual(p.fields["moving"].findData(self.a+"@ABS.O"),0)
        self.check_point_choices(p,True)
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_open_align_options_cannot_apply_an_outdated_point_filter(self):
        p = self.open("constraint/Align")
        self.click(p.fold)
        row = p.steps["moving"]
        self.click(row.more)
        dlg = row.options_dialog
        dlg.type.setCurrentIndex(dlg.type.findData("point"))
        # Simulate a lock-state update while the modal draft is still open.
        p.lock.setChecked(True)
        self.pump()
        self.assertIsNone(QApplication.activeModalWidget())
        self.assertEqual(self.w.filter.currentData(),"all")
        self.check_point_choices(p,False)
        self.click(p.cancel)
        self.assertIsNone(self.w.intent.pointer.source)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_align_restricts_current_side_and_family_then_cancel(self):
        p = self.open("constraint/Align")
        self.pick(self.left)
        self.assertEqual(p.selected["moving"][0],self.a)
        self.assertFalse(p.accepts_pick(self.first))
        self.assertTrue(p.accepts_pick(self.second))
        self.assertFalse(p.accepts_pick(self.c+"@ABS.Z"))
        self.assertTrue(p.accepts_pick(self.c+"@ABS.XY"))
        self.assertFalse(self.v.candidates(self.left))
        self.click(p.fold)
        remote = p.fields["reference"]
        self.assertLess(remote.findData(self.c+"@ABS.Z"),0)
        self.assertGreaterEqual(remote.findData(self.c+"@ABS.XY"),0)
        self.pick(self.right)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertEqual(p.selected["reference"][0],self.b)
        self.click(p.steps["moving"].pick)
        self.assertFalse(p.accepts_pick(self.second))
        self.assertTrue(p.accepts_pick(self.first))
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_ordered_two_face_touch_preselection_undo_and_native_reopen(self):
        w,d = self.w,self.d
        ordered = (self.first,self.second)
        w.gestures.picks.apply(ordered,append=False)
        self.assertEqual(w.gestures.picks.current(),ordered)
        p = self.open("constraint/Touch")
        self.assertEqual((p.value("moving"),p.value("reference")),(self.a,self.b))
        self.assertEqual((p.value("local"),p.value("remote")),(self.box+".Top",self.box+".Top"))
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertEqual((d.state(),d.depth),self.before)
        self.click(p.ok)
        self.assertEqual(d.depth,self.before[1]+1)
        w.command("undo")
        self.assertEqual((d.state(),d.depth),self.before)
        w.command("redo")
        with TemporaryDirectory() as folder:
            path = Path(folder)/"Touch.FCStd"
            d.save(path)
            restored = Document.open(path)
            try:
                relation = restored.design[restored.target]["mates"][0]
                self.assertEqual((relation["kind"],relation["moving"],relation["reference"]),
                                 ("Touch",self.a,self.b))
            finally:
                restored.close()

    def test_preselection_rejects_both_sides_of_same_occurrence(self):
        hits = self.v.scene.hits(self.v,self.left,"face")
        self.assertGreaterEqual(len(hits),2)
        self.w.gestures.picks.apply(hits[:2],append=False)
        p = self.open("constraint/Distance")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("different component",p.feedback.text())
        self.assertFalse(p.value("reference"))
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_center_picks_visible_faces_before_requesting_the_second_boundary(self):
        p = self.open("constraint/Center")
        self.pick(self.left)
        self.assertEqual(p.value("local"),self.box+".Top")
        self.assertEqual(p.active,"reference")
        self.pick(self.right)
        self.assertEqual(p.value("remote"),self.box+".Top")
        self.assertEqual(p.active,"remote2")
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.accepts_pick(self.second))
        self.assertFalse(p.accepts_pick(self.first))
        opposite = self.v.scene.hits(self.v,self.right,"face")[-1]
        self.assertTrue(p.accepts_pick(opposite))
        self.w.select(opposite)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_dynamic_motion_click_add_remove_and_commit_together(self):
        p = self.open("move_component")
        self.pick(self.left)
        self.assertEqual(p.value("moving"),self.a)
        self.click(p.collect_components)
        self.pick(self.right)
        self.assertEqual(p.value("moving"),self.a)
        self.assertTrue(p.members[self.b].isChecked())
        self.assertIn(self.b,p.path_colors)
        self.assertIn("(2)",p.collect_components.text())
        self.pick(self.right)
        self.assertFalse(p.members[self.b].isChecked())
        self.assertNotIn(self.b,p.path_colors)
        self.pick(self.right)
        self.click(p.collect_components)
        p.set_value("x",5)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertEqual((self.d.state(),self.d.depth),self.before)
        self.click(p.ok)
        self.assertEqual(self.d.active.poses[self.a].o,(5,0,0))
        self.assertEqual(self.d.active.poses[self.b].o,(31,0,16))
        self.assertEqual(self.d.active.poses[self.c].o,(55,5,0))
        self.w.command("undo")
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_radial_rim_pick_without_manually_switching_the_edge_filter(self):
        self.w.select(self.a)
        p = self.open("move_component")
        p.set_value("motion","Radial Distance")
        p.set_value("radial_step",3)
        self.click(p.steps["destination_ref"].pick)
        self.assertFalse(p.accepts_pick(self.second))
        self.pick(self.rim)
        self.assertEqual(p.value("destination_part"),self.c)
        self.assertEqual(p.value("destination_ref"),self.tube+".Axis")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_clear_component_row_discards_the_whole_pending_group(self):
        p = self.open("move_component")
        self.pick(self.left)
        self.click(p.collect_components)
        self.pick(self.right)
        self.click(p.steps["moving"].clear)
        self.assertFalse(p.value("moving"))
        self.assertFalse(any(box.isChecked() for box in p.members.values()))
        self.assertFalse(p.collect_components.isChecked())
        self.assertIn("(0)",p.collect_components.text())
        self.pick(self.left)
        p.set_value("x",4)
        self.assertEqual(p.change.model.world[self.a].o,(4,0,0))
        self.assertEqual(p.change.model.world[self.b].o,(26,0,16))
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_japanese_motion_switch_preserves_roles_and_preview(self):
        p = self.open("move_component")
        self.pick(self.left)
        self.click(p.collect_components)
        self.pick(self.right)
        p.set_value("x",4)
        preview = p.change
        a = self.w.appearance
        original = a.language,a.theme
        try:
            a.apply("ja","dark")
            self.pump()
            self.assertEqual(p.fields["motion"].currentText(),"ダイナミック")
            self.assertIn("構成部品を選択 (2)",p.collect_components.text())
            self.assertIn("残りの自由度 6",p.feedback.text())
            self.assertEqual(p.value("motion"),"Dynamic")
            self.assertEqual(p.value("moving"),self.a)
            self.assertTrue(p.members[self.b].isChecked())
            self.assertIs(p.change,preview)
            self.assertEqual(preview.model.world[self.b].o,(30,0,16))
        finally:
            a.apply(*original)
            self.pump()
        self.assertIs(p.change,preview)
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_preselected_component_set_and_csys_destination_row(self):
        w = self.w
        w.gestures.picks.apply((self.first,self.second),append=False)
        p = self.open("move_component")
        moving = p.value("moving")
        self.assertEqual({moving,*[cid for cid,box in p.members.items() if box.isChecked()]},
                         {self.a,self.b})
        self.assertIn("(2)",p.collect_components.text())
        self.click(p.cancel)
        w.select(self.a)
        p = self.open("move_component")
        p.set_value("motion","CSYS to CSYS")
        self.click(p.steps["destination_part"].pick)
        self.assertFalse(p.accepts_pick(self.first))
        self.pick(self.right)
        self.assertEqual(p.value("destination_part"),self.b)
        self.assertEqual(p.active,"destination_ref")
        self.assertEqual(p.value("destination_ref"),"ABS")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_point_to_point_uses_exact_sphere_centers_not_flat_face_centroids(self):
        d,w,v = self.d,self.w,self.v
        source = d.commit(add_component(d,"Ball"))
        d.make_work_part(source)
        sphere = d.create("sphere","Round",x=8,y=22,z=0,diameter=8)
        d.make_work_part("")
        dest = d.commit(add_component(d,"Ball",d.model.owners[source],frame=Frame((32,0,6))))
        w.sync()
        w.select(source)
        v.orient(ABS)
        v.fit()
        self.pump()
        before = d.state(),d.depth
        p = self.open("move_component")
        p.set_value("motion","Point to Point")
        self.assertEqual(p.active,"origin_ref")
        self.pick(v.project((8,22,4)))
        self.assertTrue(p.value("origin_ref").startswith(sphere+".Point Sphere"))
        self.assertEqual(p.active,"destination_ref")
        self.assertFalse(p.accepts_pick(self.second))
        self.pick(v.project((40,22,10)))
        self.assertEqual(p.value("destination_part"),dest)
        self.assertEqual(p.value("destination_ref"),p.value("origin_ref"))
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertEqual(p.change.model.world[source].o,(32,0,6))
        self.assertEqual((d.state(),d.depth),before)
        self.click(p.ok)
        self.assertEqual(d.model.world[source].o,(32,0,6))
        w.command("undo")
        self.assertEqual((d.state(),d.depth),before)

    def test_explicit_component_filter_and_bond_use_occurrences(self):
        self.w.set_filter("component")
        p = self.open("constraint/Bond")
        self.pick(self.left)
        self.assertEqual(p.value("moving"),self.a)
        self.assertEqual(p.active,"reference")
        self.pick(self.right)
        self.assertEqual(p.value("reference"),self.b)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.steps["moving"].pick)
        self.assertFalse(p.accepts_pick(self.second))
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)
