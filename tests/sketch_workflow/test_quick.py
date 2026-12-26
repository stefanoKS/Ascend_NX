"""Pointer, focus, nested sketch, exact geometry and reversible quick tools."""

from math import pi
import os
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from core.frames import ABS
from core.model import Document
from tests.command_windows.test_host import WindowCase


class SketchTools(WindowCase):
    def start(self, key="sketch"):
        self.w.resize(1460, 860)
        self.p = self.open(key)
        self.v = self.w.view
        self.v.camera = ABS
        self.v.scale = 5
        self.v.focus = ABS.o
        self.v.pan = QPointF(self.v.width()%2/2, self.v.height()%2/2)
        return self.p

    def point(self, x, y, move=False):
        pos = self.v.project(self.p.frame().point((x,y,0))).toPoint()
        if move:
            QTest.mouseMove(self.v, pos)
        else:
            QTest.mouseClick(self.v, Qt.LeftButton, pos=pos)
        self.pump()

    def key(self, k):
        QTest.keyClick(self.app.focusWidget(), k)
        self.pump()

    def type(self, text):
        for c in text:
            QTest.keyClicks(self.app.focusWidget(), c)
        self.pump()

    def command(self, key):
        self.w.command(key)
        self.pump()
        self.assertIs(self.w.editor, self.p)

    def add(self, kind, **values):
        self.p.tool(kind)
        self.p.set_element(kind, **values)
        self.pump()

    def line(self, a, b, construction=False):
        self.add("line", x=a[0], y=a[1], x2=b[0], y2=b[1], construction=construction)

    def test_profile_keyboard_tangent_and_closed_native_undo(self):
        before = self.d.state()
        p = self.start("sketch_profile")
        self.assertTrue(p.chain.profile)
        self.point(0,0)
        self.type("20")
        self.key(Qt.Key_Tab)
        self.type("0")
        self.key(Qt.Key_Return)
        self.assertEqual(p.chain.first,0)
        self.key(Qt.Key_A)
        self.point(30,10)
        self.assertAlmostEqual(p.rules.local()[1]["radius"],10)
        self.assertTrue(any(r["type"] == "tangent" for r in p.relations))
        self.point(30,25)
        self.point(0,25)
        self.point(0,0)
        self.assertFalse(p.chain.profile)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        expected = 20+5*pi+15+30+25
        self.assertAlmostEqual(self.d.active.shapes[uid].Length,expected)
        file = Path(os.environ["FREECAD_USER_HOME"]) / (uuid4().hex + ".FCStd")
        try:
            self.d.host.saveCopy(str(file))
            opened = Document.open(file)
            try:
                wire = opened.active.shapes[uid].Wires[0]
                self.assertTrue(wire.isClosed())
                self.assertAlmostEqual(wire.Length,expected)
            finally:
                opened.close()
        finally:
            file.unlink(missing_ok=True)
        self.d.undo()
        self.assertEqual(self.d.state(),before)

    def test_profile_endpoint_toggle_invalid_arc_and_escape(self):
        p = self.start("sketch_profile")
        self.point(0,0)
        self.point(20,0)
        self.point(20,0)
        self.assertEqual(p.element_type,"arc")
        before = p.inputs()
        self.point(30,0)
        self.assertEqual(p.inputs(),before)
        self.assertFalse(p.ok.isEnabled())
        self.point(30,10)
        self.key(Qt.Key_Escape)
        self.assertIs(self.w.editor,p)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertFalse(p.chain.profile)
        self.assertFalse(p.chain.enabled.isChecked())

    def test_profile_inside_extrude_one_transaction(self):
        caller = self.start("extrude")
        caller.set_value("end", "7 mm")
        before = self.d.state()
        self.w.command("sketch_profile")
        self.pump()
        self.p = p = self.w.editor
        self.assertTrue(p.chain.profile)
        for pt in [(0,0),(20,0),(20,10),(0,10)]:
            self.point(*pt)
        self.click(p.chain.close)
        self.click(p.ok)
        self.assertIs(self.w.editor,caller)
        self.assertEqual(self.d.state(),before)
        uid = caller.change.uid
        self.click(caller.ok)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume,1400)
        self.d.undo()
        self.assertEqual(self.d.state(),before)

    def test_trim_middle_highlight_back_escape_and_cancel(self):
        before = self.d.state()
        p = self.start()
        self.line((-25,0),(25,0))
        for x in (-10,10):
            self.line((x,-10),(x,10),True)
        saved = p.inputs()
        self.command("quick_trim")
        self.point(2,0,True)
        self.assertEqual(p.quick.highlight,[(-10,0),(10,0)])
        self.assertEqual(p.inputs(),saved)
        self.point(2,0)
        self.assertEqual(len(p.elements),4)
        self.assertAlmostEqual(p.elements[0]["x2"],-10)
        self.assertAlmostEqual(p.elements[-1]["x"],10)
        self.click(p.quick.undo)
        self.assertEqual(p.inputs(),saved)
        self.point(-17,0)
        self.assertEqual(p.elements[0]["x"],-10)
        self.key(Qt.Key_Escape)
        self.assertIsNone(p.quick.mode)
        self.click(p.cancel)
        self.assertEqual(self.d.state(),before)

    def test_extend_nearest_limit_and_wrong_end(self):
        p = self.start()
        self.line((0,0),(10,0))
        self.line((25,-10),(25,10))
        self.line((17,-5),(17,5))
        saved = p.inputs()
        self.command("quick_extend")
        self.point(1,0)
        self.assertEqual(p.inputs(),saved)
        self.assertIn("No boundary",p.feedback.text())
        self.point(9,0)
        self.assertAlmostEqual(p.elements[0]["x2"],17)
        self.assertTrue(p.advance_selection())
        self.assertFalse(p.advance_selection())
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())

    def test_circle_to_arc_and_clockwise_extension(self):
        p = self.start()
        self.add("circle", x=0, y=0, diameter=20)
        self.line((0,-20),(0,20),True)
        self.command("quick_trim")
        self.point(10,0)
        self.assertEqual(p.elements[0]["type"],"arc")
        shape = p.change.model.parts[self.d.target].shapes[p.change.uid]
        self.assertAlmostEqual(shape.Length,10*pi)
        self.assertAlmostEqual(shape.BoundBox.XMax,0, places=5)
        self.click(p.cancel)
        p = self.start()
        self.add("arc", x=0,y=0,radius=10,start=90,end=0)
        self.line((-5,-10),(5,-10),True)
        self.command("quick_extend")
        self.point(10,0)
        self.assertAlmostEqual(p.elements[0]["end"],-90,places=5)

    def test_ambiguous_crossing_and_driven_line_are_preserved(self):
        self.d.parameter("Span","length","24 mm")
        self.w.sync()
        p = self.start()
        self.line((0,0),("Span",0))
        self.line((10,-10),(10,10))
        self.command("quick_trim")
        before = p.inputs()
        self.point(10,0)
        self.assertIn("Overlapping",p.feedback.text())
        self.point(18,0)
        self.assertIn("expressions",p.feedback.text())
        self.assertEqual(p.inputs(),before)

    def test_select_farther_boundary_then_extend_its_support(self):
        p = self.start()
        self.line((0,0),(10,0))
        self.line((16,-5),(16,5))
        self.line((30,5),(30,20))
        self.command("quick_extend")
        self.click(p.quick.choose)
        self.point(30,15)
        self.assertEqual(p.quick.selected,{2})
        self.assertTrue(p.advance_selection())
        self.point(8,0)
        self.assertAlmostEqual(p.elements[0]["x2"],10)
        p.quick.extend_bound.setChecked(True)
        self.point(8,0)
        self.assertAlmostEqual(p.elements[0]["x2"],30)
        self.click(p.quick.undo)
        self.click(p.quick.clear)
        self.point(8,0)
        self.assertAlmostEqual(p.elements[0]["x2"],16)

    def test_exact_point_boundary_and_open_rectangle_side(self):
        p = self.start()
        self.line((0,0),(10,0))
        self.add("sketch_point",x=20,y=0)
        self.command("quick_extend")
        self.point(8,0)
        self.assertAlmostEqual(p.elements[0]["x2"],20)
        self.click(p.cancel)
        p = self.start()
        self.add("rectangle",x=0,y=0,width=30,height=10)
        self.command("quick_trim")
        self.point(15,0)
        self.assertEqual(p.elements[0]["type"],"polyline")
        self.assertFalse(p.elements[0]["closed"])
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Length,50)
        self.click(p.quick.undo)
        self.assertEqual(p.elements[0]["type"],"rectangle")

    def test_arc_trim_preserves_clockwise_direction(self):
        p = self.start()
        self.add("arc",x=0,y=0,radius=10,start=180,end=0)
        self.line((0,-10),(0,15),True)
        self.command("quick_trim")
        self.point(-8,6)
        self.assertAlmostEqual(p.elements[0]["start"],90)
        self.assertAlmostEqual(p.elements[0]["end"],0)
