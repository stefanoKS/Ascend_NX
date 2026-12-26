"""B0 replay of individual transferred solids, trim supports and control nets."""

from math import pi,sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector as V
import Part
from PySide6.QtWidgets import QApplication

from core.design import packed_shape
from core.model import Document
from direct.seeds import face_options,saved_choice
from ui.window import Window
from tests.direct.test_advanced import block,corner_edge
from tests.modeling.test_advanced import grid


class NativeCommands(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.d = Document()
        self.addCleanup(self.d.close)

    def source(self,shape,name="Source"):
        return self.d.create("imported",name,brep=packed_shape(shape))

    def check(self,key,quantity=None,**kwargs):
        d = self.d
        uid = d.create(key,"Feature",**kwargs)
        shape = d.active.shapes[uid]
        self.assertTrue(shape.isValid())
        if quantity is not None:
            self.assertAlmostEqual(shape.Volume if shape.Solids else shape.Area,quantity,delta=1e-4)
        with TemporaryDirectory() as folder:
            path = Path(folder)/"Case.FCStd"
            d.save(path)
            fresh = Document.open(path)
            original = fresh.state(),fresh.depth
            w = Window(fresh)
            try:
                w.resize(1450,860)
                w.show()
                w.activation(uid)
                self.app.processEvents()
                p = w.editor
                self.assertIsNotNone(p,w.prompt.text())
                self.assertEqual(p.kind,key)
                self.assertTrue(p.ok.isEnabled(),p.feedback.text())
                view = p.change.model.parts[fresh.target].shapes[uid]
                self.assertTrue(view.isValid())
                self.assertEqual(len(view.Faces),len(shape.Faces))
                self.assertEqual(len(view.Solids),len(shape.Solids))
                self.assertAlmostEqual(view.Area,shape.Area,delta=1e-4)
                if shape.Solids:
                    self.assertAlmostEqual(view.Volume,shape.Volume,delta=1e-4)
                w.cancel()
                self.assertEqual((fresh.state(),fresh.depth),original)
            finally:
                if w.editor:
                    w.cancel()
                fresh.saved = fresh.state()
                w.close()
                w.deleteLater()
                self.app.processEvents()
        d.undo()
        self.assertNotIn(uid,d.active.shapes)

    def test_edit_section(self):
        self.check("edit_cross_section",32*22*10,target=self.source(block()),
                   face=["Left","Right","Front","Back"],distance=1)

    def test_signed_offset(self):
        self.check("offset_edge",6250,target=self.source(block()),edges=[[0,0,5]],distance=sqrt(2))

    def test_optimize_faces(self):
        self.check("optimize_face",6000,target=self.source(block().toNurbs()),tolerance=".001 mm")

    def test_shell_adapts_to_inside_corner(self):
        self.check("adaptive_shell",5988,target=self.source(block()),face=["Top"],thickness=12,minimum=4)

    def test_tilted_face_roundoff(self):
        a = self.source(Part.makeBox(60,30,10,V(-30,-15,0)))
        donor = Part.makeBox(60,30,4,V(-30,-15,10))
        donor.rotate(V(),V(1,0,0),7)
        b = self.source(donor,"Tilted")
        self.check("make_coplanar",target=a,base=b,face="Top",
                   face2="Plane 0 -0.1218693434051475 0.9925461516413221 14")

    def test_ambiguous_coplanar_faces_do_not_fall_back_to_first(self):
        plate = Part.makeCompound([block(),block().translated(V(45,0,0))])
        seed = "Plane 0 0 1 10.0000000001"
        self.assertEqual(saved_choice(plate,seed,[("Top","Top")]),seed)

    def test_unsew_closed_solid(self):
        self.check("unsew",2200,target=self.source(block()))

    def test_radiate(self):
        cylinder = Part.makeCylinder(4,5)
        seed = face_options(cylinder,"radiate_face")[0][0]
        self.check("radiate_face",125*pi,target=self.source(cylinder),axis="ABS.Z",face=seed,distance=1)

    def test_resize_slot(self):
        tool = Part.makeBox(20,10,10,V(20,15,0))
        for x in (20,40):
            tool = tool.fuse(Part.makeCylinder(5,10,V(x,20,0)))
        stock = Part.makeBox(80,40,10).cut(tool).removeSplitter()
        seed = face_options(stock,"resize_slot")[0][0]
        self.check("resize_slot",(3200-240-36*pi)*10,target=self.source(stock),face=seed,width=12)

    def test_reorder_corner(self):
        body = block()
        first = body.makeFillet(1,[corner_edge(body)])
        rim = next(e for e in first.Edges if isinstance(e.Curve,Part.Line) and e.Length>12
                   and e.CenterOfMass.x<.001 and e.CenterOfMass.z>9)
        s = first.makeFillet(3,[rim])
        seeds = [k for k,_ in face_options(s,"reorder_blends")]
        pair = [e for e in body.Edges if e.CenterOfMass.z>9.9 and
                (e.CenterOfMass.x<.001 or e.CenterOfMass.y<.001)]
        stock = body.makeFillet(3,pair)
        expected = stock.makeFillet(1,[corner_edge(stock)])
        self.check("reorder_blends",expected.Volume,target=self.source(s),face=seeds,pair_first=True)

    def test_replace_round_with_bevel(self):
        body = block()
        blend = body.makeFillet(2,[corner_edge(body)])
        seed = face_options(blend,"replace_blend")[0][0]
        self.check("replace_blend",5940,target=self.source(blend),face=seed,setback=3,setback2=4)

    def test_variable_offset(self):
        body = self.d.create("block","Plate",length=20,width=15,height=10)
        self.check("variable_offset_face",3050,target=body,face="Top",isoparameter="U",
                   distance=2,mid_distance=-1,end_distance=3)

    def test_bisect_two_planes(self):
        body = self.d.create("block","Plate",length=20,width=15,height=10)
        self.check("bisector_surface",150*sqrt(2),target=body,face="Top",face2="Right")

    def test_flange(self):
        self.check("surface_flange",160,target=self.source(Part.makePlane(10,10)),
                   edges=[["U max"]],angle=30,distance=6)

    def test_section_surface(self):
        a = self.d.create("curve_line","First",x2=20,y2=0,z2=0)
        b = self.d.create("curve_line","Second",x=20,y=10,z=0,x2=0,y2=10,z2=0)
        self.check("section_surface",section=a,second=b,height=2,reverse_second=True)

    def test_regularized_control_net(self):
        a = self.d.create("through_points","Net",points=grid(),columns=4,poles=True)
        self.check("regularize_poles",target=a,strength=.85,tolerance=".03 mm")

    def test_refit(self):
        a = self.d.create("through_points","Net",points=grid(),columns=4,poles=True)
        self.check("refit_face",target=a,tolerance=".00001 mm")
