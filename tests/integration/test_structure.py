"""Display context, handedness and assembly restructuring."""
import math
import tempfile
import unittest
from pathlib import Path
import FreeCAD as App  # noqa: F401  Register the bundled Part extension.
import Part
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
from assembly.actions import add_component,constrain,mirror,move
from assembly.components.structure import reparent
from core.frames import ABS,Frame
from core.guide import guide
from core.inspect_design import bodies,interference
from core.model import Document
from core.rigid import pose
from ui.window import Window


class Structure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def doc(self,guide_example=False):
        d=guide() if guide_example else Document()
        self.addCleanup(d.close)
        return d

    def window(self,d):
        w=Window(d)
        self._window=w
        w.show()
        self.app.processEvents()
        def close():
            w.cancel()
            d.saved=d.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()
        self.addCleanup(close)
        return w

    def fixture(self):
        d=self.doc()
        a=d.commit(add_component(d,"Unit",frame=ABS.offset((55,-20,9),(0,0,.45))))
        d.make_work_part(a)
        src=d.commit(add_component(d,"First",frame=Frame((4,5,6))))
        d.make_work_part(a+"/"+src)
        blank=d.create("block","Stock",length=17,width=9,height=6)
        hole=d.create("hole","Bore",target=blank,x=4,y=4,diameter=3,through=False,depth=4)
        d.make_work_part(a)
        k=d.model.owners[a+"/"+src]
        use=d.commit(add_component(d,"Second",k,frame=Frame((4,18,6))))
        d.commit(constrain(d,"Bond",use,src))
        d.make_work_part("")
        return d,a,src,use,hole

    def test_both_hands_reflection_world_shape_and_native_separation(self):
        d,a,src,use,hole=self.fixture()
        linked=d.commit(mirror(d,a,"ABS.YZ","Other","Linked hand"))
        independent=d.commit(mirror(d,a,"ABS.ZX","Detached","Independent hand"))
        def children(p):
            return [x for x in d.model.world if x.startswith(p+"/")]
        self.assertEqual(len(children(linked)),2)
        l1,l2=children(linked)
        f1,f2=children(independent)
        self.assertEqual(d.model.owners[l1],d.model.owners[l2])
        self.assertEqual(d.model.owners[f1],d.model.owners[f2])
        self.assertNotEqual(d.model.owners[l1],d.model.owners[f1])
        self.assertEqual(len(d.design[d.model.owners[independent]]["mates"]),1)
        def bores():
            result={}
            for sid,_,s,_ in bodies(d):
                bore=next(f for f in s.Faces if isinstance(f.Surface,Part.Cylinder))
                result[sid.partition("@")[0]]=tuple(bore.CenterOfMass)
            return result
        old=bores()
        for path,orig,k in [(l1,src,0),(l2,use,0),(f1,src,1),(f2,use,1)]:
            expected=list(old[a+"/"+orig])
            expected[k]*=-1
            self.assertLess(math.dist(old[path],expected),1e-6)
        d.make_work_part(a+"/"+src)
        d.revise(hole,x=8)
        d.make_work_part(a)
        d.commit(move(d,src,Frame((4,9,7))))
        new=bores()
        for path,orig in [(l1,src),(l2,use)]:
            x,y,z=new[a+"/"+orig]
            self.assertLess(math.dist(new[path],(-x,y,z)),1e-6)
        self.assertLess(math.dist(old[f1],new[f1]),1e-7)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td,"handed.FCStd")
            d.save(path)
            other=Document.open(path)
            try:
                self.assertEqual(other.model.world[l1],d.model.world[l1])
                self.assertEqual(len(list(bodies(other))),6)
                self.assertEqual(other.model.parts[other.model.owners[independent]].freedom[f2.split("/")[-1]],0)
            finally:
                other.close()

    def test_reparent_group_copy_undo_unresolved_and_assembly_cycles(self):
        d,a,src,use,hole=self.fixture()
        b=d.commit(add_component(d,"Box",frame=ABS.offset((-20,15,3),(.1,.2,.5))))
        d.make_work_part(a)
        before=d.state()
        first=d.model.world[a+"/"+src]
        with self.assertRaisesRegex(ValueError,"External constraints"):
            reparent(d,[src],b)
        self.assertEqual(d.state(),before)
        d.commit(reparent(d,[src,use],b))
        self.assertNotIn(a+"/"+src,d.model.world)
        for x,y in zip(pose(first),pose(d.model.world[b+"/"+src])):
            self.assertLess(math.dist(x,y),1e-7)
        self.assertEqual(d.model.parts[d.model.owners[b]].freedom[use],0)
        d.undo()
        self.assertEqual(d.state(),before)
        d.commit(reparent(d,[src,use],b,copy=True))
        self.assertIn(a+"/"+src,d.model.world)
        placed=[k for k in d.model.world if k.startswith(b+"/")]
        self.assertEqual(len(placed),2)
        self.assertEqual(d.model.owners[placed[0]],d.model.owners[a+"/"+src])
        d.make_work_part("")
        with self.assertRaisesRegex(ValueError,"contain itself"):
            reparent(d,[b],placed[0])

    def test_mate_to_new_parent_and_back(self):
        d=self.doc()
        base=d.commit(add_component(d,"Pad",frame=Frame((15,20,25))))
        pin=d.commit(add_component(d,"Bushing",frame=Frame((45,20,25))))
        d.commit(constrain(d,"Bond",pin,base))
        w=self.window(d)
        w.select(pin)
        w.command("reparent")
        panel=w.editor
        self.assertTrue(panel.set_value("destination",base))
        self.assertTrue(panel.ok.isEnabled(),panel.feedback.text())
        panel.ok.click()
        self.assertEqual(d.model.world[base+"/"+pin].o,(45,20,25))
        w.switch_work(base)
        self.assertEqual(d.design[d.target]["mates"][0]["reference"],"")
        d.commit(reparent(d,[pin],""))
        self.assertEqual(d.design["root"]["mates"][0]["reference"],base)
        self.assertEqual(d.model.world[pin].o,(45,20,25))

    def test_display_history_and_navigation_restore(self):
        d=self.doc(True)
        parent=next(k for k,c in d.model.occurrences.items() if c["name"]=="Stops-1")
        w=self.window(d)
        w.view.pan=QPointF(17,25)
        previous=w.view.focus,w.view.camera,w.view.scale,w.view.pan
        w.select(parent)
        w.command("make_displayed")
        self.assertEqual(d.work,w.display_root)
        self.assertEqual(d.work,parent)
        self.assertEqual(len(w.scene_ids),2)
        child=next(k for k in d.model.world if k.startswith(parent+"/"))
        w.switch_work(child)
        self.assertEqual(len(w.scene_ids),2)
        w.command("display_part")
        self.assertEqual(d.work,parent)
        w.command("display_back")
        self.assertEqual(d.work,"")
        self.assertEqual(len(w.scene_ids),5)
        self.assertEqual((w.view.focus,w.view.camera,w.view.scale,w.view.pan),previous)

    def test_containment_in_multisolid_is_an_overlap(self):
        d=self.doc()
        b=d.create("block","First",width=10,height=10,length=10)
        d.create("body_pattern","Two blocks",target=b,axis="ABS.X",count=2,pitch=20)
        d.create("block","Enclosed",x=3,y=3,z=3,width=2,length=2,height=2)
        rows=interference(d)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][2],"Overlap")
        self.assertAlmostEqual(rows[0][4],8)
