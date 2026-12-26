"""M143–145 model-attached geometry, dimensions, ribbon integrity and threaded features."""
import math
import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
import FreeCAD  # noqa: F401
import Part
from core.model import Document
from core.geometry_datums import edge_token
from core.library_graph import model_check
from ui.window import Window,TABS,NAMES


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=w=Window()
        self.d=w.doc
        self.addCleanup(self.close)
        w.show()
        self.app.processEvents()

    def close(self):
        self.w.cancel()
        self.d.saved=self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self,op,**args):
        self.w.command(op)
        e=self.w.editor
        self.assertIsNotNone(e,self.w.prompt.text())
        for k,v in args.items():
            self.assertTrue(e.set_value(k,v),k)
        self.app.processEvents()
        return e

    def accept(self,e):
        self.assertTrue(e.ok.isEnabled(),e.feedback.text())
        uid=e.change.uid
        e.ok.click()
        self.app.processEvents()
        self.assertIsNone(self.w.editor)
        return uid

    def assertVec(self,a,b):
        self.assertLess(math.dist(a,b),1e-6)

    def test_ribbon_catalog_and_active_state(self):
        from ui.catalog import PART_COMMANDS
        from ui.part import DEFAULTS
        self.assertSetEqual(set(PART_COMMANDS),set(DEFAULTS))
        for tab,groups in TABS.items():
            keys=" ".join(groups).split()
            self.assertFalse(set(keys)-NAMES.keys())
            self.assertEqual(len(keys),len(set(keys)),tab)
        e=self.task("block",width=30)
        uid=e.change.uid
        for i in range(self.w.tabs.count()):
            self.w.tabs.setCurrentIndex(i)
            self.app.processEvents()
            self.assertIs(self.w.editor,e)
            self.assertEqual(e.change.uid,uid)
            self.assertEqual(float(e.value("width")),30)
            self.assertEqual(self.d.depth,0)
        e.cancel.click()

    def test_plane_to_sketch_to_solid_editable_edge_angle(self):
        d,w=self.d,self.w
        b=self.accept(self.task("block",length=40,width=20,height=5))
        s=d.active.shapes[b]
        top=next(i for i,f in enumerate(s.Faces,1) if f.normalAt(0,0).z>.9)
        sub=b+":Face"+str(top)
        w.select(sub)
        datum=self.accept(self.task("plane",offset=2))
        self.assertEqual(w.view.nodes[datum]["kind"],"plane")
        self.assertVec(d.ref(datum).o,(20,10,7))
        profile=d.create("sketch","Section",plane=datum,elements=[dict(type="circle",x=0,y=0,diameter=6)])
        stock=d.create("extrude","Solid",section=profile,end=10)
        d.revise(b,height=9)
        self.assertAlmostEqual(d.active.shapes[stock].BoundBox.ZMax,21)
        w.sync()
        edge=next(i for i,e in enumerate(d.active.shapes[b].Edges,1) if e.Length>35 and e.CenterOfMass.z>8)
        ref=edge_token(d.active.shapes[b],"Edge"+str(edge))
        angled=self.accept(self.task("geometry_plane",method="At angle along edge",source=b,edge=ref,angle=45))
        self.assertAlmostEqual(abs(d.ref(angled).z[2]),math.sqrt(.5))
        d.revise(b,height=12)
        self.assertAlmostEqual(d.ref(angled).o[2],12)
        self.assertAlmostEqual(d.ref(datum).o[2],14)
        d.undo()
        self.assertAlmostEqual(d.ref(angled).o[2],9)
        w.sync()
        w.select(datum)
        panel=self.task("edit",offset=6)
        self.assertAlmostEqual(panel.change.model.parts["root"].frames[datum].o[2],15)
        panel.cancel.click()
        self.assertAlmostEqual(d.ref(datum).o[2],11)
        self.assertEqual(model_check(d),[])

    def test_tangent_plane_center_axis_normal_csys_and_native(self):
        w,d=self.w,self.d
        shaft=self.accept(self.task("cylinder",diameter=12,height=30))
        s=d.active.shapes[shaft]
        wall=next("Face"+str(i) for i,f in enumerate(s.Faces,1) if isinstance(f.Surface,Part.Cylinder))
        w.select(shaft+":"+wall)
        axis=self.accept(self.task("axis"))
        self.assertVec(d.ref(axis).o,(0,0,15))
        self.assertIn(axis,dict(w.frame_options("axis")))
        w.select(shaft+":"+wall)
        tangent=self.accept(self.task("plane",u=.25,v=.5))
        self.assertVec(d.ref(tangent).o,(0,6,15))
        d.revise(shaft,diameter=18,height=20)
        self.assertVec(d.ref(tangent).o,(0,9,10))
        self.assertVec(d.ref(axis).o,(0,0,10))
        w.sync()
        w.select(shaft+":"+wall)
        dynamic=self.task("csys",method="Tangent to face",u=.25,v=.5)
        self.assertIsNotNone(w.view.triad)
        base=self.accept(dynamic)
        self.assertIn(base+".XY",dict(w.frame_options("plane")))
        self.assertIn(base+".Z",dict(w.frame_options("axis")))
        self.assertIn(base+".O",dict(w.frame_options("point")))
        d.align(base)
        self.assertVec(d.wcs.o,d.ref(tangent).o)
        circle=self.accept(self.task("curve_circle",plane=base+".XY",radius=4))
        point=self.accept(self.task("geometry_point",method="Arc center",source=circle))
        self.assertVec(d.ref(point).o,d.ref(base).o)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td,"geometry.FCStd")
            d.save(path)
            loaded=Document.open(path)
            try:
                self.assertEqual(loaded.active.geometry_datums,d.active.geometry_datums)
                loaded.revise(shaft,height=40)
                self.assertVec(loaded.ref(point).o,(0,9,20))
            finally:
                loaded.close()

    def test_intersections_and_curve_parameters_reject_lost_edge(self):
        d,w=self.d,self.w
        line=d.create("curve_line","Guide",x=-30,x2=10,z2=0)
        cross=d.create("curve_line","Crossing",x=2,x2=2,y=-5,y2=30,z2=0)
        w.sync()
        center=self.accept(self.task("geometry_point",source=line,method="Intersection",second=cross))
        self.assertVec(d.ref(center).o,(2,0,0))
        at=self.accept(self.task("geometry_point",source=line,method="Along curve",station=5,last=True))
        self.assertVec(d.ref(at).o,(5,0,0))
        f=self.accept(self.task("geometry_plane",method="Normal to curve",source=line,fraction=.25))
        self.assertVec(d.ref(f).o,(-20,0,0))
        self.assertVec(d.ref(f).z,(1,0,0))
        axis=self.accept(self.task("geometry_axis",method="Intersection of planes",plane=f,end_plane="ABS.XY"))
        self.assertVec(d.ref(axis).o,(-20,0,0))
        self.assertAlmostEqual(abs(d.ref(axis).z[1]),1)
        state=d.state()
        with self.assertRaisesRegex(ValueError,"intersection"):
            d.revise(cross,x=35,x2=35)
        with self.assertRaisesRegex(ValueError,"within"):
            d.revise(at,station=100)
        self.assertEqual(d.state(),state)

    def test_direct_callout_live_update_invalid_undo_and_thread_symbols(self):
        w,d=self.w,self.d
        b=self.accept(self.task("block",length=40,width=30,height=10))
        w.select(b)
        e=self.task("linear_dimension")
        edit=e.dimensions.boxes["distance"][1]
        edit.selectAll()
        QTest.keyClicks(edit,"0.5 in")
        self.assertAlmostEqual(e.change.model.parts["root"].shapes[e.change.uid].Volume,40*30*12.7)
        e.show_dims.click()
        self.assertTrue(edit.parent().isHidden())
        e.show_dims.click()
        self.assertFalse(edit.parent().isHidden())
        current=self.accept(e)
        w.select(current)
        thread=self.accept(self.task("threaded_hole",representation="Symbolic",diameter=8,length=7))
        self.assertIn(thread,d.active.decorations)
        self.assertIn(thread+":Symbol",w.scene_ids)
        self.assertFalse(w.scene_ids[thread+":Symbol"]["pickable"])
        from core.inspect_design import bodies
        self.assertEqual(len(list(bodies(d))),1)
        w.select(thread)
        e=self.task("edit",pitch=0)
        self.assertFalse(e.ok.isEnabled())
        e.cancel.click()
        w.command("undo")
        self.assertNotIn(thread,d.active.decorations)
        self.assertIn(current,d.active.outputs)
