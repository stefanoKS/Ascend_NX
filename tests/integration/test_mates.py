"""Pick in an assembly, change the parent and verify regenerated placements."""
import math
import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from core.frames import Frame,ABS
from core.model import Document
from core.guide import guide
from core import organize
from core.rigid import compose,relative
from assembly import actions
from ui.window import Window


class MateActions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def start(self,d=None):
        self.w=w=Window(d)
        self.d=w.doc
        self.addCleanup(self.end)
        w.show()
        self.app.processEvents()
        return self.d

    def end(self):
        self.w.cancel()
        self.d.saved=self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self,op,uid="",**args):
        w=self.w
        w.select(uid)
        w.command(op)
        e=w.editor
        self.assertIsNotNone(e,w.prompt.text())
        for key,v in args.items():
            self.assertTrue(e.set_value(key,v),key+" "+str(v))
        self.app.processEvents()
        return e

    def accept(self,e):
        self.assertTrue(e.ok.isEnabled(),e.feedback.text())
        uid=e.change.uid
        e.ok.click()
        self.app.processEvents()
        self.assertIsNone(self.w.editor)
        return uid

    def member(self,name,pose=ABS,**args):
        return self.d.commit(actions.add_component(self.d,name,frame=pose,**args))

    def test_center_between_pairs_tracks_width_and_rejects_invalid_pair(self):
        d=self.start()
        rail=self.member("Slot",fixed=True)
        d.make_work_part(rail)
        slot=d.create("block","Opening",length=80,width=20,height=20)
        d.make_work_part("")
        slider=self.member("Slider",Frame((14,5,2)))
        d.make_work_part(slider)
        stock=d.create("block","Slider blank",length=10,width=10,height=6)
        d.make_work_part("")
        self.w.sync()
        panel=self.panel("constraint/Center",slider,reference=rail,local=stock+".Right",
                         local2=stock+".Left",remote=slot+".Right",remote2=slot+".Left")
        mate=self.accept(panel)
        self.assertEqual(d.active.poses[slider].o,(35,5,2))
        self.assertEqual(d.active.freedom[slider],3)
        d.make_work_part(rail)
        d.revise(slot,length=100)
        d.make_work_part("")
        self.assertEqual(d.active.poses[slider].o,(45,5,2))
        self.w.sync()
        before=d.state()
        e=self.panel("edit",mate,remote2=slot+".Top")
        self.assertFalse(e.ok.isEnabled())
        self.assertIn("parallel",e.feedback.text())
        e.cancel.click()
        self.assertEqual(d.state(),before)
        d.undo()
        self.assertEqual(d.active.poses[slider].o,(35,5,2))

    def test_bond_maintains_transform_and_is_not_rebased_by_rename(self):
        d=self.start()
        a=self.member("Arm",ABS.offset((5,4,3),(.1,.1,.1)))
        b=self.member("Knob",ABS.offset((14,4,3),(.2,.3,.4)))
        before=relative(d.active.poses[a],d.active.poses[b])
        self.w.sync()
        self.accept(self.panel("constraint/Bond",b,reference=a))
        self.assertEqual(d.active.freedom[b],0)
        goal=ABS.offset((14,8,0),(.4,.3,math.pi/2))
        d.commit(actions.move(d,a,goal))
        expected=compose(goal,before)
        self.assertLess(math.dist(d.active.poses[b].o,expected.o),1e-7)
        self.assertLess(math.dist(d.active.poses[b].z,expected.z),1e-7)
        with self.assertRaisesRegex(ValueError,"Bond"):
            actions.move(d,b,ABS)
        self.w.sync()
        e=self.panel("related_constraints",a)
        self.assertEqual(len(e.refs),1)
        self.assertEqual(set(e.path_colors),{a,b})
        e.open_action("edit")
        e=self.w.editor
        e.set_value("name","Attached")
        self.accept(e)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td,"bond.FCStd")
            d.save(path)
            other=Document.open(path)
            try:
                other.commit(actions.move(other,a,ABS))
                self.assertLess(math.dist(other.active.poses[b].o,before.o),1e-7)
            finally:
                other.close()

    def test_match_points_csys_absolute_pose_and_cancel(self):
        d=self.start()
        origin=d.add("point","To",xyz=(42,3,1))
        destination=d.add("csys","Landing",offset=(8,5,-1),angles=(0,0,90))
        member=self.member("Piece",ABS.offset((1,0,1),(0,0,math.pi/2)))
        d.make_work_part(member)
        p=d.add("point","From",xyz=(2,0,0))
        c=d.add("csys","Handle",offset=(2,1,0))
        d.make_work_part("")
        self.w.sync()
        self.accept(self.panel("move_component",member,motion="Point to Point",origin_ref=p,destination_ref=origin))
        self.assertLess(math.dist(d.active.poses[member].o,(42,1,1)),1e-7)
        self.accept(self.panel("move_component",member,motion="CSYS to CSYS",origin_ref=c,destination_ref=destination))
        self.assertLess(math.dist(d.active.poses[member].o,(9,3,-1)),1e-7)
        old=d.state()
        test=self.panel("move_component",member,motion="Absolute Pose",x=33,y=98,z=-8,rx=45)
        self.assertEqual(test.change.model.world[member].o,(33,98,-8))
        test.cancel.click()
        self.assertEqual(d.state(),old)

    def test_reuse_and_autoalign_keep_the_new_reference(self):
        d=self.start(guide(False))
        keys={c["name"]:path for path,c in d.model.occurrences.items()}
        left,right,plate=(keys[k] for k in ("Pin-L","Pin-R","Plate-1"))
        mates=d.design["root"]["mates"]
        old_right=next(m for m in mates if m["moving"]==right and m["kind"]=="Coaxial")
        first=next(m for m in mates if m["moving"]==left and m["kind"]=="Coaxial")
        for m in mates:
            if m["moving"]==right:
                d.commit(organize.remove(d,m["id"]))
        d.commit(actions.move(d,right,Frame((23,2,35))))
        self.w.sync()
        e=self.panel("reuse_constraints",left,destination=right)
        self.assertTrue(e.set_value("remote"+first["id"],old_right["remote"]))
        self.accept(e)
        self.assertEqual(d.active.poses[right].o,(35,0,10))
        self.assertEqual(d.active.freedom[right],1)
        d.undo()
        self.w.sync()
        e=self.panel("constraint/Auto Align",right,reference=plate,local="ABS.Z",remote=old_right["remote"])
        self.assertIn("Coaxial",e.feedback.text())
        self.accept(e)
        self.assertEqual(d.active.poses[right].o,(35,0,35))
        self.assertEqual(d.active.freedom[right],2)

    def test_replace_matches_by_name_and_prompts_for_repair(self):
        d=self.start()
        def base(name,feature,length):
            cid=self.member(name,fixed=True)
            d.make_work_part(cid)
            top=d.create("block",feature,length=length,width=5,height=5)
            d.make_work_part("")
            return cid,top
        a,f=base("First","Foot",12)
        b,g=base("Next","Foot",22)
        c,h=base("Other","Support",37)
        rider=self.member("Rider")
        relation=d.commit(actions.constrain(d,"Align",rider,a,"ABS.YZ",f+".Right"))
        self.w.sync()
        self.accept(self.panel("replace_component",a,definition=d.model.owners[b]))
        self.assertEqual(d.active.poses[rider].o,(22,0,0))
        before=d.state()
        e=self.panel("replace_component",a,definition=d.model.owners[c])
        self.assertFalse(e.ok.isEnabled())
        self.assertEqual(d.state(),before)
        self.assertTrue(e.set_value(relation+"_remote",h+".Right"))
        self.accept(e)
        self.assertEqual(d.active.poses[rider].o,(37,0,0))
        d.undo()
        self.assertEqual(d.state(),before)
