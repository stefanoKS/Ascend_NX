"""Measured Law Extension results, associative references and the actual command window."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector as V
import Part
from PySide6.QtWidgets import QApplication

from core.model import Document
from core.units import Quantities
from modeling.kernel import build
from ui.window import Window


class ExtensionOptions(unittest.TestCase):
    def setUp(self):
        self.shapes = dict(a=Part.makePlane(20,10), body=Part.makeBox(20,10,6),
                           line=Part.makeLine(V(),V(20,0,0)), circle=Part.makeCircle(12),
                           top=Part.makeLine(V(0,10,0),V(20,10,0)),
                           above=Part.makeLine(V(0,10,2),V(20,10,2)),
                           graph=Part.makeLine(V(0,2,0),V(20,6,0)))
        self.q = Quantities("mm",{"Reach":("length","4 mm")})

    def make(self,**options):
        args = {"reference":"Vector","target":"line",**options}
        s = build("law_extension",args,self.q,{},self.shapes)
        self.assertTrue(s.isValid())
        s.check(True)
        return s

    def test_function_and_baseline_laws_for_length_and_angle(self):
        self.assertAlmostEqual(self.make(length_law="By Equation",length_variable="u",
                                         length_equation="Reach + 3 mm * u").Area,110)
        s = self.make(length_law="By Law Curve",length_curve="graph",length_baseline="line",
                      length_reverse=True)
        self.assertAlmostEqual(s.Area,80)
        self.assertLess(s.distToShape(Part.Vertex(V(0,0,6)))[0],1e-5)
        tilted = self.make(angle_law="By Law Curve",angle_curve="graph",angle_baseline="line")
        self.assertGreater(tilted.Area,110)
        for kwargs in (dict(length_variable="Reach",length_equation="Reach"),
                       dict(length_equation="2 deg"),dict(length_equation="t - 0.5")):
            with self.assertRaises(ValueError):
                self.make(length_law="By Equation",**kwargs)

    def test_side_reverse_correction_and_spines(self):
        s = self.make(side="Symmetric")
        self.assertAlmostEqual(s.Area,220)
        self.assertAlmostEqual(s.optimalBoundingBox(False).ZMin,-8,places=5)
        b = self.make(side="Asymmetric",opposite_law="Cubic",opposite=1,opposite_end=3,
                      reverse=True,spine_method="Curve",path="top")
        self.assertAlmostEqual(b.Area,150)
        self.assertAlmostEqual(b.optimalBoundingBox(False).ZMin,-8,places=5)
        c = self.make(spine_method="Vector",axis="ABS.X",correction="90 deg")
        self.assertAlmostEqual(c.optimalBoundingBox(False).YMin,-8,places=5)
        with self.assertRaisesRegex(ValueError,"parallel"):
            self.make(direction="ABS.X")
        with self.assertRaisesRegex(ValueError,"Spine"):
            self.make(spine_method="Vector",axis="ABS.Z")

    def test_face_projection_orientation_and_sewing(self):
        args = dict(reference="Faces",target="above",tools=["a"])
        with self.assertRaisesRegex(ValueError,"projection"):
            self.make(**args)
        projected = self.make(**args,project=True)
        self.assertAlmostEqual(projected.optimalBoundingBox(False).ZMax,0,places=5)
        with self.assertRaisesRegex(ValueError,"Ambiguous"):
            self.make(reference="Faces",target="top",tools=["body"])
        s = self.make(reference="Faces",target="top",tools=["body"],support_keys=["Bottom"],
                      reverse_normal=True,angle=90)
        self.assertAlmostEqual(s.optimalBoundingBox(False).ZMax,8,places=5)
        sewn = self.make(reference="Faces",target="a",edges=[["V max"]],join_source=True)
        self.assertAlmostEqual(sewn.Area,310)
        self.assertEqual(len(sewn.Shells),1)

    def test_separate_sharp_blend_and_shared_vertex(self):
        for m,area,count in (("None",90,2),("Sharp",99,2),("Blend",97.5,3)):
            with self.subTest(method=m):
                s = self.make(reference="Faces",target="a",edges=[["U max"],["V max"]],
                              miter=m,length_law="Constant")
                self.assertAlmostEqual(s.Area,area)
                self.assertEqual(len(s.Faces),count)

    def test_periodic_lock_and_multi_transition(self):
        c = self.make(target="circle",lock_ends=True)
        self.assertAlmostEqual(c.Area,2*math.pi*12*3,places=4)
        for option in ("Free","Blend","Linear","Constant","Minimum/Maximum"):
            with self.subTest(option):
                nodes = [[0,2,option],[30,2 if option=="Constant" else 5,"Linear"],[100,8]]
                s = self.make(length_law="Multi-transition",length_stations=nodes)
                self.assertAlmostEqual(s.optimalBoundingBox(False).ZMax,8,places=5)
                if option=="Linear":
                    self.assertAlmostEqual(s.Area,112)
        for invalid in ([[0,3,"Constant"],[100,5]],[[2,3],[100,5]],[[0,3],[90,6],[80,7],[100,8]]):
            with self.assertRaises(ValueError):
                self.make(length_law="Multi-transition",length_stations=invalid)

    def test_fits_and_limits(self):
        for mode,degree,spans in (("Degree and Segments",4,4),("Degree and Tolerance",4,1),
                                  ("Keep Parameterization",1,1),("Auto Fit",3,1)):
            with self.subTest(mode):
                surf = self.make(fit_method=mode).Faces[0].Surface
                self.assertEqual(surf.UDegree,degree)
                self.assertEqual(surf.NbUKnots,spans+1)
        with self.assertRaisesRegex(ValueError,"tolerance"):
            self.make(length_law="Cubic",fit_method="Degree and Tolerance",
                      degree=1,max_segments=1,tolerance=.0001)
        with self.assertRaisesRegex(ValueError,"maximum degree"):
            self.make(min_degree=5,max_degree=3)

    def test_graph_drives_recompute_and_native_reopen(self):
        d = Document()
        try:
            a = d.create("curve_line","Base",x2=20,y2=0,z2=0)
            g = d.create("curve_line","Graph",y=2,x2=20,y2=6,z2=0)
            k = d.create("law_extension","Lip",target=a,reference="Vector",length_law="By Law Curve",
                         length_curve=g,length_baseline=a)
            self.assertIn(g,d.active.parents[k])
            self.assertAlmostEqual(d.active.shapes[k].Area,80)
            d.revise(g,y2=8)
            self.assertAlmostEqual(d.active.shapes[k].Area,100)
            d.undo()
            self.assertAlmostEqual(d.active.shapes[k].Area,80)
            d.redo()
            with TemporaryDirectory() as td:
                path = Path(td)/"lip.FCStd"
                d.save(path)
                again = Document.open(path)
                try:
                    self.assertAlmostEqual(again.active.shapes[k].Area,100)
                finally:
                    again.close()
        finally:
            d.close()


class LawWindow(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = Window()
        self.w.resize(1380,850)
        self.w.show()
        self.d = self.w.doc
        self.line = self.d.create("curve_line","Base",x2=20,y2=0,z2=0)
        self.w.sync()
        self.w.select(self.line)
        self.w.search("law extension")
        self.app.processEvents()
        self.p = self.w.editor

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def test_direct_entries_preview_invalid_cancel_and_recovery(self):
        p = self.p
        before = self.d.state()
        self.assertEqual(p.value("reference"),"Vector")
        p.set_value("side","Asymmetric")
        p.set_value("opposite","Gap = 4 mm")
        p.set_value("angle_law","By Equation")
        p.set_value("angle_equation","-12 deg * t")
        p.set_value("length_law","Multi-transition")
        nodes = p.fields["length_stations"]
        nodes.new.click()
        self.assertEqual(len(nodes.value()),3)
        nodes.grid.item(1,1).setText("-2")
        self.assertFalse(p.ok.isEnabled())
        nodes.grid.item(1,1).setText("5")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertEqual(before,self.d.state())
        nodes.drop.click()
        self.assertEqual(len(nodes.value()),2)
        p.cancel.click()
        self.assertEqual(before,self.d.state())

    def test_pick_named_support_and_undo(self):
        self.w.cancel()
        body = self.d.create("block","Support",length=20,width=12,height=6)
        self.w.sync()
        self.w.select(self.line)
        self.w.command("law_extension")
        p = self.w.editor
        p.set_value("reference","Faces")
        p.law_face_button.click()
        from core.geometry_datums import choices
        items = choices(self.d.active.shapes[body])
        idx = next(i for i, (token,_) in enumerate(items,1) if token=="Bottom")
        p.take(body+f":Face{idx}")
        self.assertEqual(p.arguments()["support_keys"],["Bottom"])
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        k = p.change.uid
        p.ok.click()
        self.assertAlmostEqual(self.d.active.shapes[k].Area,110)
        self.assertIn(body,self.d.active.outputs)
        self.d.undo()
        self.assertNotIn(k,self.d.active.shapes)
