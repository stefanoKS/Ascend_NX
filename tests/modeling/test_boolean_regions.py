"""Volumes, direction controls and actual clicks on partitioned Unite regions."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from core.model import Document
from core.units import Quantities
from modeling.boolean_regions import partition,resolve
from modeling.kernel import build
from ui.window import Window


class Booleans(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm",{})
        self.shapes = {"a":Part.makeBox(10,10,10), "b":Part.makeBox(10,10,10,Vector(5,0,0)),
                       "c":Part.makeBox(10,10,10,Vector(12,0,0)),
                       "s":Part.makePlane(20,20,Vector(5,15,-5),Vector(1,0,0))}
        self.args = {"target":"a","tool":"b","boolean":"Unite"}

    def make(self,**args):
        s = build("boolean",self.args|args,self.q,{},self.shapes)
        s.check(True)
        return s

    def test_many_targets_and_tools_and_group_unions(self):
        self.assertAlmostEqual(self.make(tools=["c"]).Volume,2200)
        self.assertAlmostEqual(self.make(boolean="Subtract",targets=["c"]).Volume,1200)
        self.assertAlmostEqual(self.make(boolean="Intersect",targets=["c"]).Volume,800)
        self.assertAlmostEqual(self.make(target="",tools=["c"]).Volume,1700)
        self.assertEqual(len(self.make(tool="c",separate_groups=True).Solids),2)
        for opts in (dict(tools=["b"]),dict(targets=["b"],tool="c",boolean="Subtract"),
                     dict(tools=["c"],boolean="Intersect"),dict(tool="c",separate_groups=False)):
            with self.assertRaises(ValueError):
                self.make(**opts)

    def test_sheet_subtract_reverse_intersection_and_edit_to_sew(self):
        pos = self.make(boolean="Subtract",tool="s",reverse_cut=False)
        neg = self.make(boolean="Subtract",tool="s",reverse_cut=True)
        self.assertAlmostEqual(pos.Volume,500)
        self.assertAlmostEqual(neg.Volume,500)
        self.assertAlmostEqual(pos.BoundBox.XMax,5)
        self.assertAlmostEqual(neg.BoundBox.XMin,5)
        clip = self.make(boolean="Intersect",target="s",tool="a",targets=[])
        self.assertAlmostEqual(clip.Area,100)
        self.shapes["l"] = Part.makePlane(10,10)
        self.shapes["r"] = Part.makePlane(10,10,Vector(10,0,0))
        joined = self.make(target="l",tool="r",convert_sew=True,tolerance="0.01 mm")
        self.assertEqual(len(joined.Shells),1)
        self.assertAlmostEqual(joined.Area,200)
        with self.assertRaisesRegex(ValueError,"solid"):
            self.make(boolean="Intersect",tool="s",tools=[])

    def test_region_policies_and_persistent_membership(self):
        regions = partition(self.args,self.shapes)
        self.assertEqual([r.role for r in regions],["Target","Shared","Tool"])
        refs = [r.witness() for r in regions]
        self.assertEqual(resolve(regions[::-1],refs[:1]),{2})
        keep = self.make(define_regions=True,regions=refs[:1],region_mode="Keep")
        self.assertAlmostEqual(keep.Volume,500)
        self.assertAlmostEqual(keep.BoundBox.XMax,5)
        mixed = self.make(define_regions=True,regions=refs[::2],separate_regions=True,
                          target_mode="Keep",tool_mode="Remove",shared_mode="Remove")
        self.assertAlmostEqual(mixed.Volume,1000)
        self.assertAlmostEqual(mixed.BoundBox.XMax,10)
        with self.assertRaisesRegex(ValueError,"No solid remains"):
            self.make(define_regions=True,regions=refs)
        self.shapes["b"] = Part.makeBox(10,10,10,Vector(9,0,0))
        with self.assertRaisesRegex(ValueError,"disappeared"):
            self.make(define_regions=True,regions=[refs[1]])

    def test_witness_inside_a_hollow_region(self):
        self.shapes["b"] = Part.makeCylinder(3,16,Vector(5,5,-3))
        regions = partition(self.args,self.shapes)
        block = next(r for r in regions if r.role=="Target")
        self.assertFalse(block.solid.isInside(Vector(5,5,5),1e-6,False))
        r = self.make(define_regions=True,region_mode="Keep",regions=[block.witness()])
        self.assertAlmostEqual(r.Volume,1000-90*pi)

    def test_histories_keep_controls_undo_and_reopen(self):
        d = Document()
        try:
            a,b,c = [d.create("block",name,length=10,width=10,height=10,x=x)
                     for name,x in (("Base",0),("Rest",5),("End",12))]
            k = d.create("boolean","Group",target=a,tool=b,tools=[c],boolean="Unite",
                         retain_target=True,retain_tool=True)
            self.assertEqual(set(d.active.outputs),{a,b,c,k})
            d.revise(k,retain_target=False,retain_tool=False)
            self.assertEqual(set(d.active.outputs),{k})
            d.undo()
            self.assertEqual(set(d.active.outputs),{a,b,c,k})
            d.redo()
            with TemporaryDirectory() as td:
                path = Path(td)/"group.FCStd"
                d.save(path)
                again = Document.open(path)
                try:
                    self.assertEqual(set(again.active.outputs),{k})
                    self.assertAlmostEqual(again.active.shapes[k].Volume,2200)
                finally:
                    again.close()
        finally:
            d.close()


class BooleanWindow(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = Window()
        self.w.resize(1420,880)
        self.w.show()
        self.app.processEvents()
        self.d = self.w.doc
        self.a = self.d.create("block","Base",length=10,width=10,height=10)
        self.b = self.d.create("block","Grip",length=10,width=10,height=10,x=5)
        self.w.sync()
        self.w.select(self.a)
        self.w.search("Unite")
        self.app.processEvents()
        self.p = self.w.editor

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def pick(self,shift=False):
        v = self.w.view
        v.orient(ABS)
        v.scale = min(v.width()/22,v.height()/17)
        v.focus = (7.5,5,5)
        self.app.processEvents()
        pos = v.project((7.25,5,10)).toPoint()
        QTest.mouseClick(v,Qt.LeftButton,Qt.ShiftModifier if shift else Qt.NoModifier,pos)
        self.app.processEvents()

    def test_pick_and_shift_then_cancel_restores_input(self):
        p = self.p
        before = self.d.state()
        p.set_value("define_regions",True)
        self.assertEqual(len(self.w.scene_ids),3)
        self.pick()
        self.assertEqual(len(p.arguments()["regions"]),1)
        self.assertIn("1,000",p.feedback.text())
        self.pick(True)
        self.assertEqual(p.arguments()["regions"],[])
        self.assertIn("1,500",p.feedback.text())
        p.set_value("region_mode","Keep")
        self.assertFalse(p.ok.isEnabled())
        self.pick()
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        p.cancel.click()
        self.assertEqual(before,self.d.state())
        self.assertEqual(set(self.w.scene_ids),{self.a,self.b})
        self.assertFalse(self.w.view.selected.startswith("Region "))

    def test_apply_region_selection_reject_lost_support_reopen(self):
        p = self.p
        p.set_value("define_regions",True)
        self.pick()
        p.set_value("show_regions",False)
        self.assertEqual(len(self.w.scene_ids),1)
        k = p.change.uid
        p.ok.click()
        self.assertAlmostEqual(self.d.active.shapes[k].Volume,1000)
        before = self.d.state()
        with self.assertRaisesRegex(ValueError,"disappeared"):
            self.d.revise(self.b,x=9)
        self.assertEqual(before,self.d.state())
        self.d.undo()
        self.assertNotIn(k,self.d.active.shapes)
        self.d.redo()
        with TemporaryDirectory() as td:
            path = Path(td)/"regions.FCStd"
            self.d.save(path)
            again = Document.open(path)
            try:
                self.assertAlmostEqual(again.active.shapes[k].Volume,1000)
                self.assertEqual(len(again.active.shapes[k].Solids),2)
            finally:
                again.close()
