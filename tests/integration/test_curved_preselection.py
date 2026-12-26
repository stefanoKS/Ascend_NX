"""The selected face belongs to the command's first collector."""
from math import pi
import unittest

from PySide6.QtWidgets import QApplication
from tests.patterns import test_pattern_ui


class CurvedPreselection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_pattern_ui.PatternUI.setUp
    tearDown = test_pattern_ui.PatternUI.tearDown
    click = test_pattern_ui.PatternUI.click
    task = test_pattern_ui.PatternUI.task
    commit = test_pattern_ui.PatternUI.commit

    def test_hole_on_preselected_curved_face(self):
        shaft = self.d.create("cylinder", "Shaft", diameter=40, height=30)
        self.d.create("block", "Different body", x=70)
        before = self.d.state()
        for action in ("hole", "threaded_hole"):
            with self.subTest(action=action):
                p = self.task(action, shaft + ":Face1", through=False, depth=10)
                self.assertEqual(p.value("target"), shaft)
                self.assertEqual(p.value("placement"), "Face point")
                self.assertTrue(p.hole_face)
                self.assertTrue(p.change, p.feedback.text())
                self.assertAlmostEqual(p.hole_axis.o[2], 15)
                self.assertAlmostEqual(sum(n*n for n in p.hole_axis.o[:2]), 400)
                self.w.cancel()
                self.assertEqual(self.d.state(), before)

    def test_mirror_uses_curved_face_as_source(self):
        shaft = self.d.create("cylinder", "Shaft", x=50, diameter=40, height=30)
        before = self.d.state()
        p = self.task("mirror/Geometry", shaft + ":Face1")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.value("plane"), "ABS.YZ")
        uid = self.commit(p)
        result = self.d.active.shapes[uid]
        self.assertAlmostEqual(result.Area, 40*pi*30, 5)
        self.assertAlmostEqual(result.BoundBox.XMax, -30, 5)
        self.d.undo()
        self.assertEqual(self.d.state(), before)

    def test_through_tools_use_curved_contact_and_independent_sketch_plane(self):
        from modeling.loft.through_contact import reference
        c = self.d.create("cylinder", "Journal", diameter=20, height=20)
        rows = [self.d.create("curve_line", f"Rail {y}", x=10, y=y, z=0,
                              x2=10, y2=y, z2=20) for y in (0, 10)]
        cols = [self.d.create("curve_line", f"Cross {z}", x=10, y=0, z=z,
                              x2=10, y2=10, z2=z) for z in (0, 20)]
        before = self.d.state()
        for op in ("through_curves", "curve_mesh"):
            with self.subTest(op=op):
                p = self.task(op, c+":Face1")
                self.assertEqual(p.value("start_plane"), reference(c,self.d.active.shapes[c],"Face1"))
                self.assertEqual(p.value("start_continuity"),"G1")
                self.assertEqual(p.support,"ABS.XY")
                p.set_value("sections",rows)
                if op=="curve_mesh":
                    p.set_value("guides",cols)
                self.assertTrue(p.change,p.feedback.text())
                self.w.cancel()
                self.assertEqual(self.d.state(),before)
