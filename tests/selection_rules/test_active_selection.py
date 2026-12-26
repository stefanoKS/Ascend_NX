"""U2 rule proposals, analytic matches and exact face cells in the live editor."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
from PySide6.QtCore import QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from core.design import index
from core.frames import ABS
from core.model import Document
from core.selection_rules import resolve
from detailing.face_regions import select_region
from tests.selection_rules.test_topology import face,subname
from ui.window import Window


class ExactRules(unittest.TestCase):
    def test_analytic_match_uses_supports_not_face_ids(self):
        ring = Part.makeCylinder(4,10).cut(Part.makeCylinder(2,10))
        copy = Part.makeCylinder(4,10,Vector(23,0,0))
        s = Part.makeCompound([ring,copy])
        c = next(f for f in s.Faces if isinstance(f.Surface,Part.Cylinder) and f.Surface.Radius==4)
        p = next(f for f in s.Faces if isinstance(f.Surface,Part.Plane))
        for rule,seed,n in (
            ("Coaxial faces",c,2),("Equal radius",c,2),("Same surface type",c,3),
            ("Parallel faces",p,4),("Coplanar faces",p,2),
        ):
            with self.subTest(rule=rule):
                result = resolve(s,rule,(subname(s,seed),))
                self.assertEqual(len(result.faces),n)
        torus = Part.makeTorus(12,1)
        coax = Part.makeCompound([ring,torus])
        self.assertEqual(len(resolve(coax,"Coaxial faces",(subname(coax,torus.Faces[0]),)).faces),3)
        for rule,seed in (("Equal radius",p),("Coaxial faces",p),("Parallel faces",c)):
            with self.assertRaises(ValueError):
                resolve(s,rule,(subname(s,seed),))

    def test_region_typed_point_outside_boundary_and_invalid_input(self):
        doc = Document()
        self.addCleanup(doc.close)
        b = doc.create("block","Stock",length=30,width=20,height=10)
        c = doc.create("curve_circle","Ring",x=12,y=9,z=10,radius=5)
        opts = dict(target=b,face=["Top"],extract="Region boundary faces",tools=[c])
        for pt in ([17,9,10],[30,10,10],[45,0,10]):
            with self.assertRaises(ValueError):
                doc.create("extract_geometry","Invalid",region_point=pt,**opts)
        uid = doc.create("extract_geometry","Outer",region_point=[20,9,10],**opts)
        self.assertAlmostEqual(doc.active.shapes[uid].Area,600-pi*25)
        saved = index(doc.design[doc.target]["features"])[uid]["args"]
        self.assertIn("boundary_sides",saved)
        before = doc.state(),doc.depth
        for options in (dict(z=11),dict(x=21)):
            with self.assertRaises(ValueError):
                doc.revise(c,**options)
            self.assertEqual((doc.state(),doc.depth),before)

    def test_region_on_curved_face(self):
        doc = Document()
        self.addCleanup(doc.close)
        from core.geometry_datums import face_token
        s = Part.makeCylinder(10,30)
        seed = next(f for f in s.Faces if isinstance(f.Surface,Part.Cylinder))
        token = face_token(s,subname(s,seed))
        args = dict(face=[token],region_point=[0,10,6],tools=["curve"])
        cell,sides = select_region(s,args,doc.result.quantities,
                                  {"curve":Part.makeCircle(10,Vector(0,0,11))})
        self.assertTrue(sides[0])
        self.assertAlmostEqual(cell.Area,220*pi)


class RuleBar(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = Window()
        self.w.resize(1480,860)
        self.d = self.w.doc
        self.b = self.d.create("block","Housing",length=30,width=20,height=10)
        self.w.sync()
        self.w.show()
        self.w.select(self.b)
        self.v = self.w.view
        self.v.orient(ABS)
        self.v.fit()
        self.m = self.w.active_selection
        self.pump()

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pick(self,xyz,modified=Qt.NoModifier):
        QTest.mouseClick(self.v,Qt.LeftButton,modified,pos=self.v.project(xyz).toPoint())
        self.pump()
        pop = getattr(self.w,"popup",None)
        if pop and pop.isVisible():
            action = next(a for a in pop.actions() if not a.isSeparator())
            QTest.mouseClick(pop,Qt.LeftButton,pos=pop.actionGeometry(action).center())
            self.pump()

    def start(self,edges=False):
        self.w.search("extract face")
        p = self.w.editor
        if edges:
            p.set_value("extract","Edges")
        self.v.fit()
        self.pump()
        self.pick((18,0 if edges else 11,10))
        self.assertTrue(self.m.isVisible())
        self.assertTrue(self.v.rect().contains(self.m.geometry()))
        self.assertEqual(len(p.collector.chosen),1)
        return p

    def test_hover_preview_select_then_cancel(self):
        original = self.d.state(),self.d.depth
        p = self.start()
        QTest.mouseMove(self.m.buttons["Connected faces"])
        self.pump()
        self.assertEqual(self.m.count.text(),"6")
        self.assertEqual(len(self.v.intent_preview[0][2]),5)
        self.assertEqual(p.value("extract"),"Faces")
        QTest.mouseClick(self.m.buttons["Connected faces"],Qt.LeftButton)
        self.pump()
        self.assertEqual(p.value("extract"),"Connected faces")
        self.assertEqual(len(p.collector.result),6)
        self.assertIn("2200",p.feedback.text())
        self.assertFalse(self.m.isVisible())
        self.assertFalse(self.v.intent_preview)
        self.w.cancel()
        self.assertEqual((self.d.state(),self.d.depth),original)

    def choose_face_option(self, key):
        row = self.w.editor.collector.rows["face"]
        QTest.mouseClick(row.more, Qt.LeftButton)
        self.pump()
        dialog = row.options_dialog
        self.assertTrue(dialog.isVisible())
        index = dialog.rule.findData(key)
        self.assertGreaterEqual(index, 0)
        dialog.rule.setCurrentIndex(index)
        QTest.mouseClick(dialog.actions.button(QDialogButtonBox.Ok), Qt.LeftButton)
        self.pump()
        return dialog

    def test_direct_analytic_rules_wait_for_a_real_seed(self):
        cylinder = self.d.create("cylinder", "Pin", diameter=8, height=14)
        self.w.sync()
        shape = self.d.active.shapes[cylinder]
        wall = subname(shape, next(f for f in shape.Faces if isinstance(f.Surface, Part.Cylinder)))
        before = self.d.state(), self.d.depth
        for kind in ("pull_face", "move_face", "offset_region"):
            for key in ("Coaxial faces", "Equal radius"):
                with self.subTest(command=kind, rule=key):
                    self.w.select(cylinder)
                    self.w.command(kind)
                    self.pump()
                    p = self.w.editor
                    self.assertTrue(p.provisional_face)
                    self.choose_face_option(key)
                    self.assertEqual(self.w.intent.rule.currentData(), key)
                    self.assertFalse(p.value("face"))
                    self.assertFalse(p.ok.isEnabled())
                    self.w.select(cylinder + ":" + wall)
                    self.pump()
                    self.assertEqual(p.collector.chosen, (wall,))
                    self.assertFalse(p.provisional_face)
                    self.w.cancel()
                    self.pump()
                    self.assertEqual((self.d.state(), self.d.depth), before)

    def test_invalid_direct_rule_keeps_explicit_faces_and_previous_rule(self):
        before = self.d.state(), self.d.depth
        self.w.command("move_face")
        self.pump()
        p = self.w.editor
        p.collector.rows["face"].select.click()
        self.w.select(self.b + ":" + face(self.d.active.shapes[self.b], "Top"))
        self.pump()
        self.assertFalse(p.provisional_face)
        self.choose_face_option("Parallel faces")
        previous = p.value("face")
        self.assertEqual(len(previous), 2)
        dialog = self.choose_face_option("Equal radius")
        self.assertTrue(dialog.isVisible())
        self.assertIn("cylindrical", dialog.problem.text())
        self.assertEqual(self.w.intent.rule.currentData(), "Parallel faces")
        self.assertEqual(p.value("face"), previous)
        dialog.rule.setCurrentIndex(dialog.rule.findData("Faces"))
        QTest.mouseClick(dialog.actions.button(QDialogButtonBox.Ok), Qt.LeftButton)
        self.pump()
        self.assertEqual(self.w.intent.rule.currentData(), "Faces")
        self.assertEqual(p.value("face"), previous)
        self.w.cancel()
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_dismiss_move_then_remove_seed(self):
        p = self.start()
        self.m.preview("Parallel faces")
        self.assertEqual(self.m.count.text(),"2")
        QTest.mouseMove(self.v,QPoint(3,4))
        self.pump()
        self.assertFalse(self.m.isVisible())
        self.assertFalse(self.v.intent_preview)
        self.assertEqual(p.value("face"),["Top"])
        self.pick((18,11,10),Qt.ShiftModifier)
        self.assertFalse(p.value("face"))

    def test_studio_edge_preview_and_apply(self):
        self.v.display_style = "Studio"
        p = self.start(True)
        self.m.preview("Body edges")
        self.assertEqual(len(self.v.intent_preview[0][3]),11)
        item = next(i for i in self.v.scene.items if i.uid==self.b)
        mask = item.active_edges(self.v)
        self.assertTrue(mask.all())
        self.m.buttons["Body edges"].click()
        self.pump()
        self.assertIn("240 mm",p.feedback.text())
        self.assertEqual(len(p.value("edges")),12)
        self.assertFalse(self.v.intent_preview)
        self.assertTrue(p.ok.isEnabled())

    def test_extract_edge_quick_rule_applies_the_preview_to_the_same_seed(self):
        original = self.d.state(), self.d.depth
        self.w.select(self.b)
        self.w.command("extract_edge")
        p = self.w.editor
        p.edge_step.select.click()
        self.v.fit()
        self.pump()
        self.pick((18, 0, 10))
        self.assertTrue(self.m.isVisible())
        self.assertEqual(len(p.value("edges")), 1)
        self.m.preview("Body edges")
        self.assertEqual(len(self.v.intent_preview[0][3]), 11)
        self.m.buttons["Body edges"].click()
        self.pump()
        self.assertEqual(len(p.value("edges")), 12)
        self.assertEqual(len(self.w.gestures.picks.current()), 12)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertFalse(self.v.intent_preview)
        self.w.intent.back.click()
        self.assertEqual(len(p.value("edges")), 1)
        self.w.cancel()
        self.assertEqual(original, (self.d.state(), self.d.depth))

    def test_one_edge_only_has_no_empty_expansion_menu(self):
        self.w.select(self.b)
        self.w.command("blend_corner")
        p = self.w.editor
        p.edge_step.select.click()
        self.v.fit()
        self.pump()
        self.pick((18, 0, 10))
        self.assertEqual(len(p.value("edges")), 1)
        self.assertEqual(self.w.intent.rule.count(), 1)
        self.assertFalse(self.m.isVisible())

    def test_region_by_mouse_persists_and_rejects_changed_side(self):
        d,b,w = self.d,self.b,self.w
        c = d.create("curve_circle","Circle",x=12,y=9,z=10,radius=5)
        w.sync()
        w.select(b)
        self.v.fit()
        w.search("region boundary faces")
        self.pump()
        p = w.editor
        w.select(b+":"+face(d.active.shapes[b],"Top"))
        self.pump()
        self.pick((17,9,10))
        self.assertEqual(p.value("tools"),[c])
        p.face_inside.click()
        self.pick((17,9,10))
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.active,"face_inside")
        self.pick((12,9,10))
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[p.change.uid].Area,25*pi)
        p.ok.click()
        self.pump()
        uid = d.design[d.target]["features"][-1]["id"]
        self.assertEqual(d.active.parents[uid],[b,c])
        self.assertAlmostEqual(d.active.shapes[b].Volume,6000)
        d.revise(c,radius=6)
        self.assertAlmostEqual(d.active.shapes[uid].Area,36*pi)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[uid].Area,25*pi)
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder)/"Ring.FCStd"
            d.save(path)
            reopened = Document.open(path)
            try:
                self.assertAlmostEqual(reopened.active.shapes[uid].Area,36*pi)
                original = reopened.state()
                with self.assertRaisesRegex(ValueError,"boundary moved"):
                    reopened.revise(c,x=20)
                self.assertEqual(reopened.state(),original)
            finally:
                reopened.close()
