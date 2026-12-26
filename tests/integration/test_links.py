"""Publish, place, update, detach and reopen a small multi-part product."""
import math
import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from assembly import actions, links
from assembly.components import insert
from core.model import Document
from core.frames import ABS,Frame
from core.library_graph import model_check
from core.organize import remove
from ui.window import Window


class Associativity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def project(self):
        d=Document()
        self.addCleanup(d.close)
        return d

    def window(self,d):
        self.w=w=Window(d)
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

    def panel(self,k,**args):
        self.w.command(k)
        e=self.w.editor
        self.assertIsNotNone(e,self.w.prompt.text())
        for key,value in args.items():
            self.assertTrue(e.set_value(key,value),key+" = "+str(value))
        self.app.processEvents()
        return e

    def accept(self,e):
        self.assertTrue(e.ok.isEnabled(),e.feedback.text())
        uid=e.change.uid
        e.ok.click()
        self.app.processEvents()
        self.assertIsNone(self.w.editor,self.w.prompt.text())
        return uid

    def test_transformed_body_and_resolve_after_move_through_chain(self):
        d=self.project()
        parent=d.commit(actions.add_component(d,"Unit",frame=ABS.offset((5,4,3),(0,0,.5))))
        d.make_work_part(parent)
        a=d.commit(actions.add_component(d,"Block",frame=Frame((6,7,8))))
        origin=parent+"/"+a
        d.make_work_part(origin)
        first=d.create("block","Master",length=40,width=20,height=7)
        d.make_work_part("")
        b=d.commit(actions.add_component(d,"B",frame=ABS.offset((-10,0,0),(.2,.4,.6))))
        c=d.commit(actions.add_component(d,"C",frame=Frame((7,12,14))))
        d.make_work_part(b)
        second=d.commit(links.link(d,"Follower",origin,first))
        d.make_work_part(c)
        third=d.commit(links.link(d,"Last",b,second))
        def verify():
            expected=d.model.world[origin].point((20,10,height/2))
            self.assertLess(math.dist(expected,d.model.world[c].point(tuple(d.active.shapes[third].CenterOfMass))),1e-7)
        height=7
        verify()
        d.make_work_part("")
        d.commit(actions.move(d,parent,ABS.offset((-27,6,10),(.4,0,-.7))))
        d.make_work_part(origin)
        height=15
        d.revise(first,height=height)
        d.make_work_part(c)
        verify()
        self.assertAlmostEqual(d.active.shapes[third].Volume,12000)
        d.make_work_part(origin)
        before=d.state()
        with self.assertRaisesRegex(ValueError,"Circular"):
            links.link(d,"Invalid",c,third)
        self.assertEqual(before,d.state())
        with self.assertRaises(ValueError):
            remove(d,first)
        self.assertEqual(before,d.state())

    def test_root_to_leaf_placement_recomputed_after_mate_solve(self):
        d=self.project()
        d.parameter("Height","length","25 mm")
        body=d.create("block","Plate",height=5)
        rider=d.commit(actions.add_component(d,"Rider"))
        d.commit(actions.constrain(d,"Distance",rider,"","ABS.XY","ABS.XY",distance="Height"))
        d.make_work_part(rider)
        linked=d.commit(links.link(d,"Top", "",body,subname="Face6"))
        self.assertEqual(len(d.active.shapes[linked].Faces),1)
        self.assertAlmostEqual(d.active.shapes[linked].BoundBox.ZMax,-20)
        d.parameter("Height","length","33 mm")
        self.assertAlmostEqual(d.active.shapes[linked].BoundBox.ZMax,-28)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[linked].BoundBox.ZMax,-20)

    def test_publication_link_datum_expression_relink_and_pick(self):
        d=self.project()
        d.parameter("Web","length",4)
        a=d.add("plane","Upper",mode="offset",plane="ABS.XY",distance="Web")
        body=d.create("block","Top",height="Web",width=12,length=10)
        spare=d.create("block","Spare",y=32,height=6,width=20,length=10)
        child=d.commit(actions.add_component(d,"Die",frame=Frame((0,0,10))))
        w=self.window(d)
        plane=self.accept(self.panel("product_interface",item=a,name="Start"))
        web=self.accept(self.panel("product_interface",item="=Web",name="Wall thickness"))
        w.switch_work(child)
        datum=self.accept(self.panel("interface_linker",path="",item=plane,name="Top of plate"))
        self.accept(self.panel("interface_linker",path="",item=web,name="StockThickness"))
        self.assertIn(datum,dict(w.frame_options("plane")))
        block=d.create("block","Follower",plane=datum,length=18,width=6,height="StockThickness")
        d.parameter("Web","length","7 mm")
        self.assertAlmostEqual(d.active.shapes[block].BoundBox.ZMin,-3)
        self.assertAlmostEqual(d.active.shapes[block].Volume,756)
        w.sync()
        e=self.panel("geometry_link")
        w.select("@"+body)
        self.assertEqual(e.value("item"),body)
        linked=self.accept(e)
        self.assertAlmostEqual(d.active.shapes[linked].Volume,840)
        w.select(linked)
        e=self.panel("edit",item=spare)
        self.assertFalse(e.ok.isEnabled())
        self.assertTrue(e.set_value("verified",True))
        self.accept(e)
        self.assertAlmostEqual(d.active.shapes[linked].Volume,1200)
        w.command("undo")
        self.assertAlmostEqual(d.active.shapes[linked].Volume,840)
        e=self.panel("associations")
        self.assertEqual(e.list.count(),3)
        e.sync()
        self.assertIn("recomputed",e.feedback.text())
        w.cancel()
        self.assertEqual(model_check(d),[])
        w.switch_work("")
        with self.assertRaisesRegex(ValueError,"Relink"):
            links.publish(d,"",None,uid=plane,remove=True)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td,"interfaces.FCStd")
            d.save(path)
            opened=Document.open(path)
            try:
                opened.make_work_part(child)
                self.assertAlmostEqual(opened.active.shapes[block].Volume,756)
                self.assertAlmostEqual(opened.ref(datum).o[2],-3)
            finally:
                opened.close()
            proposal=insert.stage(path)
            host=self.project()
            part=host.commit(insert.insert(host,proposal,"Embedded",Frame((45,12,34))))
            nested=next(p for p in host.model.world if p.startswith(part+"/"))
            host.make_work_part(nested)
            self.assertEqual(len(host.active.shapes),2)
            self.assertEqual(model_check(host),[])
