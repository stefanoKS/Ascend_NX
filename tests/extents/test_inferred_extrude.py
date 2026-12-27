"""U21 · Infer at creation, retain the selected section and explicit body kind thereafter."""
import json
import math
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.design import index
from core.frames import ABS
from tests.curve_inputs import test_panels
from verification.actions import roundtrip


class InferredExtrude(unittest.TestCase):
    setUpClass = classmethod(test_panels.Panels.setUpClass.__func__)
    setUp = test_panels.Panels.setUp
    tearDown = test_panels.Panels.tearDown
    task = test_panels.Panels.task
    click = test_panels.Panels.click
    commit = test_panels.Panels.commit
    edit = test_panels.Panels.edit

    def fixture(self):
        d = self.d
        plane = d.add("plane", "Raised", mode="offset", plane="ABS.XY", distance=5)
        line = d.create("sketch", "Open line", plane=plane, elements=[
            dict(type="line", x=-10, y=-20, x2=10, y2=-20)])
        loop = d.create("sketch", "Circle", plane=plane, elements=[
            dict(type="circle", x=0, y=0, diameter=20)])
        self.w.sync()
        self.w.view.orient(ABS)
        self.app.processEvents()
        return line, loop

    def shape(self, p):
        self.assertTrue(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def inputs(self, p):
        return index(json.loads(p.change.design)[self.d.target]["features"])[p.change.uid]["args"]

    def test_open_preselection_sheet_explicit_override_undo_reopen(self):
        line, loop = self.fixture()
        d, w = self.d, self.w
        w.select(line)
        initial, depth = d.state(), d.depth
        p = self.task("extrude", end=5)
        self.assertAlmostEqual(self.shape(p).Area, 100)
        self.assertFalse(self.shape(p).Solids)
        self.assertEqual(self.inputs(p)["output"], "Sheet")
        self.assertEqual(self.inputs(p)["section"], line)
        self.assertEqual(p.value("output"), "Inferred")
        self.assertEqual(w.intent.rule.currentData(), "Infer")
        self.assertTrue(p.set_value("output", "Solid"))
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(p.change)
        self.assertEqual((d.state(), d.depth), (initial, depth))
        p.set_value("output", "Sheet")
        p.set_value("section", loop)
        self.assertAlmostEqual(self.shape(p).Area, 100 * math.pi)
        self.assertFalse(self.shape(p).Solids)
        p.set_value("output", "Inferred")
        self.assertAlmostEqual(self.shape(p).Volume, 500 * math.pi)
        self.assertEqual(self.inputs(p)["output"], "Solid")
        p.set_value("section", line)
        self.assertAlmostEqual(self.shape(p).Area, 100)
        uid = self.commit(p)
        self.assertEqual(d.depth, depth+1)
        self.assertEqual(index(d.design[d.target]["features"])[uid]["args"]["output"], "Sheet")
        roundtrip(d)
        p = self.edit(uid)
        self.assertEqual(p.value("output"), "Sheet")
        self.assertEqual(p.value("section"), line)
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Area, 100)
        d.undo()
        self.assertEqual((d.state(), d.depth), (initial, depth))

    def test_open_chain_and_spatial_spline_no_closing_edge(self):
        d, w = self.d, self.w
        path = d.create("sketch", "Two spans", plane="ABS.XY", elements=[
            dict(type="polyline", closed=False, points=[[0, 0], [12, 0], [12, 8]])])
        spline = d.create("studio_spline", "Spatial", points=[
            [1, 1, 2], [5, 7, 1], [11, 5, 2], [14, 4, 4]])
        w.sync()
        for uid in (path, spline):
            w.select(uid)
            state = d.state(), d.depth
            p = self.task("extrude", end=5)
            shape = self.shape(p)
            self.assertEqual(self.inputs(p)["output"], "Sheet")
            self.assertFalse(shape.Solids)
            self.assertEqual(len(shape.Faces), len(d.active.shapes[uid].Edges))
            if uid == path:
                self.assertAlmostEqual(shape.Area, 100)
            p.set_value("end", 0)
            self.assertFalse(p.ok.isEnabled())
            self.click(p.cancel)
            self.assertEqual((d.state(), d.depth), state)

    def test_new_extrude_waits_for_a_real_section_then_uses_the_clicked_curve(self):
        line, loop = self.fixture()
        d, w = self.d, self.w
        v = w.view
        state = d.state(), d.depth
        p = self.task("extrude", end=5)
        self.assertEqual(p.value("section"), "")
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(w.intent.rule.currentData(), "Infer")
        self.assertFalse(p.change)
        for xyz, expected, body in (((0, -20, 5), line, "Sheet"), ((10, 0, 5), loop, "Solid")):
            pos = v.project(xyz).toPoint()
            self.assertTrue(v.rect().contains(pos))
            QTest.mouseMove(v, pos)
            self.app.processEvents()
            self.assertIn(expected, v.candidates(pos))
            QTest.mousePress(v, Qt.LeftButton, pos=pos)
            QTest.mouseRelease(v, Qt.LeftButton, pos=pos)
            self.app.processEvents()
            self.shape(p)
            self.assertEqual(self.inputs(p)["section"], expected)
            self.assertEqual(self.inputs(p)["output"], body)
            self.assertEqual((d.state(), d.depth), state)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), state)

    def test_vertical_line_and_planar_path_get_a_visible_transverse_vector(self):
        d,w = self.d,self.w
        vertical = d.create("curve_line", "Vertical", x=0, y=0, z=0, x2=0, y2=0, z2=20)
        yz = d.create("studio_spline", "Side plane", points=[[0,0,0],[0,5,3],[0,7,8]])
        w.sync()
        for uid in (vertical, yz):
            w.select(uid)
            p = self.task("extrude",end=5)
            shape = self.shape(p)
            self.assertAlmostEqual(shape.Area, d.active.shapes[uid].Length*5, places=5)
            self.assertEqual(self.inputs(p)["output"], "Sheet")
            self.assertEqual(self.inputs(p)["direction"], "ABS.X")
            self.assertIn("Automatic direction", p.extent_note.text())
            p.set_value("direction", "ABS.Y")
            if uid == vertical:
                self.assertEqual(self.inputs(p)["direction"], "ABS.Y")
                self.assertAlmostEqual(self.shape(p).Area, 100)
            p.set_value("direction", "ABS.Z")
            if uid == vertical:
                self.assertFalse(p.ok.isEnabled())
            self.click(p.cancel)

    def test_preselected_planar_face_opens_the_same_inferred_placement(self):
        w,d = self.w,self.d
        block = d.create("block","Plate",length=40,width=20,height=8)
        w.sync()
        i = next(i for i, face in enumerate(d.active.shapes[block].Faces, 1)
                 if face.normalAt(0,0).z > .999)
        w.select(f"{block}:Face{i}")
        before = d.state(),d.depth
        w.command("extrude")
        self.app.processEvents()
        self.assertEqual(w.editor.kind, "sketch")
        self.assertEqual(w.editor.value("plane"), block+".Top")
        self.assertEqual(w.caller.kind, "extrude")
        self.click(w.editor.cancel)
        self.assertEqual(w.editor.kind, "extrude")
        self.assertFalse(w.editor.change)
        self.click(w.editor.cancel)
        self.assertEqual((d.state(),d.depth),before)

    def test_inferred_planar_face_starts_sketch_and_manual_boundary_stays_explicit(self):
        w,d,v = self.w,self.d,self.w.view
        block = d.create("block","Plate", length=60, width=24, height=8)
        w.sync()
        v.orient(ABS)
        self.app.processEvents()
        before = d.state(), d.depth
        p = self.task("extrude",end=5)
        pos = v.project((23,13,8))
        hits = v.candidates(pos)
        self.assertEqual(len(hits),1,hits)
        self.assertEqual(w.face_support(hits[0]),block+".Top")
        QTest.mouseClick(v, Qt.LeftButton, pos=pos.toPoint())
        self.app.processEvents()
        self.assertIs(w.caller,p)
        self.assertEqual(w.editor.kind,"sketch")
        self.assertEqual(w.editor.value("plane"),block+".Top")
        self.click(w.editor.cancel)
        self.assertIs(w.editor,p)
        self.assertEqual(p.value("section"),"")
        self.assertEqual(str(p.value("end")),"5")
        self.assertEqual((d.state(), d.depth), before)
        p.collector.choose_rule("section_face")
        w.select(hits[0])
        self.app.processEvents()
        self.assertIs(w.editor,p)
        self.assertEqual(self.inputs(p)["section"],block+".Top")
        self.assertAlmostEqual(self.shape(p).Volume,60*24*5)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
