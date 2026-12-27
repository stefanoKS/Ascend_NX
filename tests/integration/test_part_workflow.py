"""Exact feature references behind modeling, curves, direct edits and reusable parts."""
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QFileDialog

from core.model import Document
from core.frames import ABS
from core.guide import guide
from core.picks import edges
from ui.window import Window


class PartWorkflows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def window(self,d=None):
        self.w=w=Window(d)
        self.d=w.doc
        self.addCleanup(self.close)
        w.show()
        self.pump()
        return w

    def close(self):
        while self.w.editor:
            self.w.cancel()
        self.w.doc.saved=self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        self.app.processEvents()

    def task(self,op,**args):
        w=self.w
        w.command(op)
        self.pump()
        p=w.editor
        self.assertIsNotNone(p,op+" "+w.prompt.text())
        for k,v in args.items():
            self.assertTrue(p.set_value(k,v),k+" "+str(v))
        return p

    def accept(self,e):
        self.assertTrue(e.ok.isEnabled(),e.feedback.text())
        uid=e.change.uid
        e.ok.click()
        self.pump()
        self.assertIsNone(self.w.editor,self.w.prompt.text())
        return uid

    def add(self,op,**args):
        return self.accept(self.task(op,**args))

    def extrude_face(self, face, **args):
        """Infer on a planar face opens Sketch. Deliberately choose its boundary instead."""
        w = self.w
        before = self.d.state(), self.d.depth
        w.select(face)
        placement = self.task("extrude")
        self.assertEqual(placement.kind, "sketch")
        self.assertEqual(placement.value("plane"), w.face_support(face))
        QTest.mouseClick(placement.cancel, Qt.LeftButton)
        self.pump()
        self.assertEqual((self.d.state(), self.d.depth), before)
        p = w.editor
        self.assertEqual(p.kind, "extrude")
        self.assertFalse(p.change)
        p.collector.choose_rule("section_face")
        w.select(face)
        self.pump()
        self.assertEqual(p.value("section"), w.face_support(face))
        for name, value in args.items():
            self.assertTrue(p.set_value(name, value), name)
        return p

    def test_limits_faces_selection_and_dependent_regeneration(self):
        w=self.window()
        d=self.d
        top=d.add("plane","End",mode="offset",plane="ABS.XY",distance=12)
        w.sync()
        block=self.add("block",x=-20,y=-15,length=40,width=30,height=10)
        shape=d.active.shapes[block]
        self.assertEqual(len(edges(shape,"Edge1","Connected")),12)
        self.assertEqual(len(edges(shape,"Edge1","Single")),1)
        self.assertEqual(len(edges(shape,"Edge1","Tangent")),1)
        i=next(i for i,f in enumerate(shape.Faces,1) if f.normalAt(0,0).z>.999)
        e = self.extrude_face(f"{block}:Face{i}", limit="Until Selected", end_plane=top,
                              boolean="Unite", target=block)
        self.assertEqual(e.value("section"),block+".Top")
        up=self.accept(e)
        self.assertAlmostEqual(d.active.shapes[up].Volume,14400)
        d.edit(top,distance=15)
        self.assertAlmostEqual(d.active.shapes[up].Volume,18000)
        w.sync()
        sk=self.add("curve_circle",radius="2 mm")
        bored=self.add("extrude",target=up,section=sk,boolean="Subtract",limit="Through All")
        self.assertAlmostEqual(d.active.shapes[bored].Volume,18000-60*math.pi)
        w.select(sk)
        expr=self.add("extrude",end=8,limit="Symmetric")
        self.assertAlmostEqual(d.active.shapes[expr].BoundBox.ZMin,-4)
        self.assertAlmostEqual(d.active.shapes[expr].BoundBox.ZMax,4)
        for key in ("Wireframe","Shaded","Shaded with Edges"):
            w.command(key)
            self.pump()
            self.assertEqual(w.view.display_style,key)

    def test_point_driven_hole_and_view_position(self):
        w=self.window()
        d=self.d
        plate=self.add("block",x=-20,y=-20,length=40,width=40,height=10)
        a=d.add("point","Anchor",xyz=(2,3,0))
        w.sync()
        w.select(a)
        hole=self.add("hole",target=plate,position=a,diameter=4)
        self.assertEqual(d.active.anchors[hole+".Axis"].o,(2,3,10))
        d.edit(a,xyz=(8,2,0))
        self.assertEqual(d.active.anchors[hole+".Axis"].o,(8,2,10))
        w.sync()
        w.select(hole)
        e=self.task("hole",diameter=3)
        w.view.orient(ABS)
        e.center_button.click()
        self.pump()
        pt=w.view.project((-8,4,10)).toPoint()
        QTest.mouseClick(w.view,Qt.LeftButton,pos=pt)
        h2=self.accept(e)
        self.assertLess(math.dist(d.active.anchors[h2+".Axis"].o,(-8,4,10)),.2)
        self.assertAlmostEqual(d.active.shapes[h2].Volume,(1600-6.25*math.pi)*10)

    def test_point_identity_no_silent_rebind(self):
        self.window()
        d=self.d
        plate=self.add("block",x=-20,y=-20,length=40,width=40,height=10)
        points=[dict(type="sketch_point",x=k,y=4,anchor=i) for k,i in [(8,3),(-8,4)]]
        sk=d.create("sketch","Hole locations",plane="ABS.XY",elements=points)
        h=d.create("hole","Pilot",target=plate,position=sk+".Point3",diameter=5)
        self.assertEqual(d.active.anchors[h+".Axis"].o,(8,4,10))
        d.revise(sk,elements=points[::-1])
        self.assertEqual(d.active.anchors[h+".Axis"].o,(8,4,10))
        before=d.state()
        with self.assertRaises(ValueError):
            d.revise(sk,elements=[points[1]])
        self.assertEqual(d.state(),before)

    def test_staged_existing_part_reuse_and_units(self):
        self.window()
        d=self.d
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"Guide file.FCStd"
            source=guide(False)
            try:
                source.save(path)
            finally:
                source.close()
            e=self.task("add_component")
            with patch.object(QFileDialog,"getOpenFileName",return_value=(str(path),"")):
                e.browse_source()
            self.assertEqual(d.depth,0)
            self.assertEqual(len(e.change.model.world),5)
            key=e.change.uid
            e.apply.click()
            self.pump()
            e.set_value("x",150)
            right=self.accept(e)
            self.assertEqual(d.model.owners[key],d.model.owners[right])
            self.assertEqual(len(d.model.world),9)
            old=Path(temp)/"Pair.FCStd"
            d.save(old)
            other=Document.open(old)
            self.addCleanup(other.close)
            self.assertEqual(len(other.model.world),9)
            self.assertEqual(other.model.world[right].o,(150,0,0))

    def test_imported_direct_edits(self):
        d,report=Document.from_step(Path("examples/Guide.step"))
        w=self.window(d)
        path=next(p for p,k in d.model.owners.items() if d.design[k]["name"]=="Plate")
        w.switch_work(path)
        item=next(iter(d.active.outputs))
        off=self.add("move_face",target=item,face="Top",distance=2)
        w.select(off)
        panel=self.task("resize_hole",diameter=12)
        self.assertFalse(panel.ok.isEnabled())
        src=d.active.shapes[off]
        face=next(i for i,f in enumerate(src.Faces,1) if getattr(f.Surface,"Radius",None)==5 and f.CenterOfMass.x<0)
        panel.arm_face()
        w.select(off+":Face"+str(face))
        cut=self.accept(panel)
        self.assertAlmostEqual(d.active.shapes[cut].Volume,(7200-61*math.pi)*12,places=4)
        self.assertEqual(len(d.model.world),7)
        w.command("undo")
        self.assertEqual(list(d.active.outputs),[off])

    def test_curves_tube_sweep_ordered_loft(self):
        w=self.window()
        d=self.d
        path=self.add("curve_line",z2=80)
        points=self.add("point_set",guide=path,count=9)
        self.assertEqual(len(d.active.shapes[points].Vertexes),9)
        tube=self.add("tube",guide=path,diameter=12,bore=8)
        self.assertAlmostEqual(d.active.shapes[tube].Volume,1600*math.pi)
        a=self.add("curve_circle",radius=4,z=0)
        b=self.add("curve_circle",radius=4,z=10)
        loft=self.add("through_curves",sections=[a,b],output="Solid")
        self.assertAlmostEqual(d.active.shapes[loft].Volume,160*math.pi)
        section=self.add("curve_line",x=-5,x2=5,z2=0)
        sf=self.add("sweep",section=section,guide=path,output="Sheet")
        self.assertAlmostEqual(d.active.shapes[sf].Area,800)
        w.select(loft)
        e=self.task("edit")
        self.assertEqual(e.value("sections"),[a,b])
        e.set_value("sections",[a])
        self.assertFalse(e.ok.isEnabled())
        e.cancel.click()
        self.assertEqual(d.active.shapes[loft].ShapeType,"Solid")

    def test_multiple_support_picks_and_derived_curves(self):
        w=self.window()
        d=self.d
        solid=self.add("block",length=40,width=20,height=10)
        edge=self.add("extract_edge",target=solid,face=["Top","Right"])
        self.assertAlmostEqual(d.active.shapes[edge].Length,20)
        mid=self.add("curve_point",source=edge,parameter=.5)
        self.assertEqual(d.active.frames[mid+".Point1"].o,(40,10,10))
        d.revise(solid,length=60)
        self.assertEqual(d.active.frames[mid+".Point1"].o,(60,10,10))
        w.sync()
        w.select(solid)
        sheet=self.add("sheet_faces",target=solid,face=["Top"])
        self.assertAlmostEqual(d.active.shapes[sheet].Area,1200)
        self.assertIn(solid,d.active.outputs)
        self.assertIn(edge,d.active.outputs)
        cut=self.add("section_curve",target=solid,start=3,pitch=4,count=2)
        self.assertAlmostEqual(d.active.shapes[cut].Length,320)
        w.select(solid)
        offset=self.add("offset_region",face=["Top","Right"],distance=5)
        self.assertAlmostEqual(d.active.shapes[offset].Volume,65*20*15)
        panel=self.task("edit")
        self.assertEqual(panel.value("face"),["Top","Right"])
        panel.set_value("face",[])
        self.assertFalse(panel.ok.isEnabled())
        w.cancel()
        self.assertEqual(d.active.frames[offset+".Top"].o[2],15)
        self.assertNotIn(solid,d.active.outputs)

    def test_imported_two_face_mate_and_radius_change(self):
        from assembly.actions import move
        from core.frames import Frame
        from direct.seeds import face_seed
        d,_=Document.from_step(Path("examples/Guide.step"))
        w=self.window(d)
        paths={c["name"]:p for p,c in d.model.occurrences.items()}
        pin,plate=paths["Pin-L"],paths["Plate-1"]
        d.commit(move(d,pin,Frame((-21,7,14))))
        w.sync()
        def wall(path):
            part=d.model.parts[d.model.owners[path]]
            fid=next(iter(part.outputs))
            face=next(i for i,f in enumerate(part.shapes[fid].Faces,1)
                        if getattr(f.Surface,"Radius",0)==5 and (path==pin or f.CenterOfMass.x<0))
            return fid+":Face"+str(face)
        first,second=wall(pin),wall(plate)
        w.select("")
        panel=self.task("constraint",kind="Coaxial")
        w.select(pin+"@"+first)
        w.select(plate+"@"+second)
        self.assertEqual(panel.value("moving"),pin)
        self.assertEqual(panel.value("reference"),plate)
        self.assertIn(".Axis ",panel.value("local"))
        remote=panel.value("remote")
        self.assertIn(".Axis -35",remote)
        relation=self.accept(panel)
        self.assertAlmostEqual(math.dist(d.model.world[pin].o,(-35,0,14)),0)
        w.switch_work(plate)
        fid,sub=second.split(":")
        seed=face_seed(d.active.shapes[fid],sub)
        enlarged=self.add("resize_hole",target=fid,face=seed,diameter=12)
        self.assertIn(enlarged+"."+remote.partition(".")[2],d.active.anchors)
        w.switch_work("")
        w.select(relation)
        e=self.task("edit")
        self.assertTrue(e.set_value("remote",enlarged+"."+remote.partition(".")[2]))
        self.accept(e)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder,"assembly.FCStd")
            d.save(path)
            other=Document.open(path)
            try:
                self.assertEqual(other.active.freedom[pin],2)
                self.assertAlmostEqual(math.dist(other.model.world[pin].o,(-35,0,14)),0)
                self.assertIn(enlarged,other.design["root"]["mates"][0]["remote"])
            finally:
                other.close()

    def test_oblique_plane_sections_and_pole_edits(self):
        from core.history import face_reference
        w=self.window()
        d=self.d
        block=self.add("block",length=20,width=10,height=4)
        moved=self.add("move_body",target=block,rx=30)
        face=next(i for i,f in enumerate(d.active.shapes[moved].Faces,1) if f.normalAt(0,0).z>.8)
        key=face_reference(moved,d.active.shapes[moved],"Face"+str(face))
        body = self.accept(self.extrude_face(f"{moved}:Face{face}", end=6))
        self.assertIn(".Plane ",key)
        self.assertAlmostEqual(d.active.shapes[body].Volume,1200)
        grid=[[10*i,10*j,i*i+j] for i in range(3) for j in range(4)]
        surface=self.add("through_points",poles=True,columns=4,points=grid)
        moved=self.add("surface_pole",target=surface,row=2,column=2,z=8)
        swapped=self.add("change_uv",target=moved,uv_action="Swap")
        u=self.add("iso_curve",target=swapped,parameter=.25)
        self.assertGreater(d.active.shapes[u].Length,10)
        self.assertIn(swapped,d.active.outputs)
        self.assertNotIn(surface,d.active.outputs)
