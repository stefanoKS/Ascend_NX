"""Curve creation, analytical limit checks and editable command round trips."""
from math import pi,sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
from PySide6.QtWidgets import QApplication

from core.model import Document
from curve_tools.kernel import build
from ui.window import Window


class Extensions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.d=Document()
        self.addCleanup(self.d.close)

    def reload(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp,"Design.FCStd")
            self.d.save(path)
            restored=Document.open(path)
            self.addCleanup(restored.close)
            self.assertEqual(restored.state(),self.d.state())
            return restored

    def reject(self,fn,*args,**kw):
        before=self.d.state(),self.d.depth
        with self.assertRaises(ValueError):
            fn(*args,**kw)
        self.assertEqual(before,(self.d.state(),self.d.depth))

    def test_developed_fillet_on_a_cylinder(self):
        d=self.d
        cyl=d.create("cylinder","Barrel",diameter=20,height=30)
        support=dict(target=cyl,face="Unique Cylinder")
        a=d.create("curve_on_surface","Circumferential",**support,u_start=10,u_end=40,v_start=50,v_end=50)
        b=d.create("curve_on_surface","Axial",**support,u_start=40,u_end=40,v_start=50,v_end=85)
        handle=d.create("surface_fillet_curve","Corner",**support,source=a,second=b,radius=3)
        s=d.active.shapes[handle]
        self.assertAlmostEqual(s.Length,6*pi+10.5-6+1.5*pi,places=5)
        self.assertEqual(len(s.Edges),3)
        self.assertNotIn(a,d.active.outputs)
        self.assertIn(cyl,d.active.outputs)
        for p in s.discretize(Number=65):
            self.assertAlmostEqual(p.x*p.x+p.y*p.y,100,delta=1e-4)
        for left,right in zip(s.OrderedEdges,s.OrderedEdges[1:]):
            self.assertGreater(left.tangentAt(left.LastParameter).dot(right.tangentAt(right.FirstParameter)),.999999)
        self.reject(d.revise,handle,radius=15)
        d.revise(handle,trim_curve=False)
        self.assertAlmostEqual(d.active.shapes[handle].Length,1.5*pi,places=5)
        self.assertIn(a,d.active.outputs)
        d.undo()
        restored=self.reload()
        restored.revise(cyl,diameter=30)
        self.assertAlmostEqual(restored.active.shapes[handle].Length,9*pi+10.5-6+1.5*pi,places=5)

    def test_virtual_axis_centerline_and_sharp_corner(self):
        d=self.d
        body=d.create("block","Stock",length=20,width=20,height=5)
        rounded=d.create("fillet","Outside radius",target=body,edges=[[0,0,2.5]],radius=2)
        curve=d.create("virtual_curve","Blend spine",target=rounded,face="Unique Cylinder",virtual_type="Blend centerline")
        sharp=d.create("virtual_curve","Corner",target=rounded,face="Unique Cylinder",virtual_type="Virtual intersection")
        self.assertLess((d.active.shapes[curve].CenterOfMass-Vector(2,2,2.5)).Length,1e-6)
        d.revise(rounded,radius=4)
        self.assertLess((d.active.shapes[curve].CenterOfMass-Vector(4,4,2.5)).Length,1e-6)
        self.assertLess((d.active.shapes[sharp].CenterOfMass-Vector(0,0,2.5)).Length,1e-6)
        self.reject(d.revise,curve,face="Top")
        d.undo()
        self.assertAlmostEqual(self.reload().active.shapes[curve].CenterOfMass.x,2)

    def test_isocline_levels_and_freeform_grid(self):
        d=self.d
        c=d.create("cylinder","Cylinder",diameter=20,height=25)
        k=d.create("isocline_curve","Draft levels",target=c,face="Unique Cylinder",axis="ABS.X",range_angles=True,angle=-30,end_angle=30,interval=30)
        result=d.active.shapes[k]
        self.assertAlmostEqual(result.Length,150)
        self.assertEqual(sorted(round(e.CenterOfMass.x) for e in result.Edges),[-5,-5,0,0,5,5])
        self.reject(d.revise,k,axis="ABS.Z")
        self.reject(d.revise,k,interval=0)
        d.revise(k,range_angles=False)
        d.undo()
        self.assertEqual(len(self.reload().active.shapes[k].Edges),6)
        def contour(body):
            return build("isocline_curve",dict(target="test",axis="ABS.Z",angle=30),d.result.quantities,d.active.frames,{"test":body})
        ball=contour(Part.makeSphere(10))
        self.assertAlmostEqual(ball.Length,10*sqrt(3)*pi,places=5)
        torus=contour(Part.makeTorus(10,2))
        self.assertEqual(len(torus.Edges),2)
        self.assertAlmostEqual(torus.Length,40*pi,places=4)
        for p in torus.Edges[0].discretize(Number=61):
            self.assertAlmostEqual(p.z,1,places=4)

    def test_revolved_outline_analytic_and_sectioned(self):
        d=self.d
        cyl=d.create("cylinder","Drum",diameter=18,height=30)
        k=d.create("revolve_outline","Axial envelope",target=cyl)
        s=d.active.shapes[k]
        self.assertEqual(len(s.Edges),1)
        self.assertAlmostEqual(s.CenterOfMass.x,9)
        self.assertAlmostEqual(s.Length,30)
        d.revise(k,reverse=True)
        self.assertAlmostEqual(d.active.shapes[k].CenterOfMass.x,-9)
        self.reject(d.revise,k,plane="ABS.XY")
        d.undo()
        b=d.create("block","Blank",length=10,width=20,height=30)
        outer=d.create("revolve_outline","Envelope",target=b,intervals=8)
        self.assertAlmostEqual(d.active.shapes[outer].CenterOfMass.x,sqrt(500))
        restored=self.reload()
        restored.revise(b,length=20)
        self.assertAlmostEqual(restored.active.shapes[outer].CenterOfMass.x,sqrt(800))

    def test_template_and_simplification(self):
        d=self.d
        a=d.create("curve_line","Chord",x=1,x2=21,z2=0)
        b=d.create("studio_spline","Crown",points=[[i,.05*i*(10-i),0] for i in range(11)])
        k=d.create("shape_template","Fitted",source=a,second=b,max_deviation=3)
        s=d.active.shapes[k]
        self.assertAlmostEqual(s.discretize(Number=51)[25].y,2.5,places=4)
        self.reject(d.revise,k,max_deviation=.01)
        d.revise(k,twist=90)
        self.assertAlmostEqual(d.active.shapes[k].discretize(Number=51)[25].z,2.5,places=4)
        d.undo()
        optimized=d.create("optimize_curve","Reduced",source=b)
        self.assertLess(d.active.shapes[optimized].Edges[0].Curve.NbPoles,d.active.shapes[b].Edges[0].Curve.NbPoles)
        self.reject(d.revise,optimized,pole_limit=3)
        self.assertAlmostEqual(self.reload().active.shapes[optimized].Length,d.active.shapes[b].Length,delta=.01)

    def test_ribbon_fillet_and_range_control(self):
        w=Window()
        try:
            d=w.doc
            face=d.create("block","Support",length=20,width=20,height=5)
            a=d.create("curve_line","First",x=2,y=2,z=5,x2=10,y2=2,z2=5)
            b=d.create("curve_line","Second",x=10,y=2,z=5,x2=10,y2=10,z2=5)
            w.sync()
            w.command("surface_fillet_curve")
            e=w.editor
            for key,value in dict(target=face,face="Top",source=a,second=b,radius=2).items():
                self.assertTrue(e.set_value(key,value))
            self.assertTrue(e.ok.isEnabled(),e.feedback.text())
            uid=e.change.uid
            e.ok.click()
            self.assertAlmostEqual(d.active.shapes[uid].Length,12+pi,places=5)
            c=d.create("cylinder","Another",diameter=16,height=10)
            w.sync()
            before=d.state()
            w.command("isocline_curve")
            e=w.editor
            e.set_value("target",c)
            e.set_value("face","Unique Cylinder")
            self.assertFalse(e.form.isRowVisible(e.fields["interval"]))
            e.set_value("range_angles",True)
            self.assertTrue(e.form.isRowVisible(e.fields["interval"]))
            self.assertTrue(e.ok.isEnabled(),e.feedback.text())
            self.assertIn("4 levels",e.feedback.text())
            e.cancel.click()
            self.assertEqual(before,d.state())
        finally:
            w.cancel()
            w.doc.saved=w.doc.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()
