"""Mixed body-edge paths, exact joins, gap limits and panel recovery."""

import unittest
from math import pi, dist, sqrt

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from ui.view import ISO
from core.cad_values import point
from core.geometry_datums import edge_token
from tests.accept_curves.actions import NativeCase, distance
from verification.actions import roundtrip, undo_redo
from . import test_panels


class Composite(NativeCase):
    def reject(self, u, **fields):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(u, **fields)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_join_rational_and_global_reverse(self):
        a = self.line((-10, 0, 0), (0, 0, 0))
        b = self.new("curve_arc", radius=5, start=-90, end=0, y=5)
        u = self.new("composite", sections=[a, b], join_option="Single spline")
        for k, name in ((3, "Cubic"), (5, "Quintic")):
            self.change(u, join_option=name, reverse=True)
            s = self.shape(u)
            self.assertEqual(s.ShapeType, "Edge")
            self.assertEqual(s.Curve.Degree, k)
            self.assertAlmostEqual(s.Length, 10 + 2.5 * pi)
            self.assertLess(dist(point(s.firstVertex(True)), (5, 5, 0)), 1e-6)
            self.assertLess(distance(s, (5 / sqrt(2), 5 - 5 / sqrt(2), 0)), 1e-6)
        self.reject(u, join_option="Bad")
        self.reject(u, sections=[a, a])
        self.reject(u, close_path=True)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_ordered_reversal_and_explicit_gap(self):
        a = self.line((0, 0, 0), (10, 0, 0))
        b = self.line((20, 0, 0), (10.05, 0, 0))
        u = self.new(
            "composite", sections=[a, b], bridge_gaps=True, tolerance=0.1, auto_orient=True
        )
        self.assertEqual(len(self.shape(u).Edges), 3)
        self.assertAlmostEqual(self.shape(u).Length, 20)
        self.reject(u, tolerance=0.04)
        self.reject(u, bridge_gaps=False)
        self.reject(u, auto_orient=False)
        self.reject(u, reversed_rows=[2])
        self.change(u, auto_orient=False, reversed_rows=[2])
        self.reject(u, reversed_rows=[3])
        self.reject(u, reversed_rows=[1, 1])
        self.assertAlmostEqual(self.shape(u).Length, 20)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_mixed_same_body_stable_edges(self):
        b = self.new("block", length=30, width=20, height=10)
        keys = [edge_token(self.shape(b), key) for key in ("Edge10", "Edge2")]
        line = self.line((0, 20, 10), (-8, 20, 10))
        u = self.new("composite", sections=[b, b, line], section_keys=keys + [""], auto_orient=True)
        self.assertAlmostEqual(self.shape(u).Length, 58)
        self.assertIn(b, self.d.active.outputs)
        self.reject(u, section_keys=keys)
        self.reject(u, section_keys=[keys[0], keys[0], ""])
        self.change(b, length=45)
        self.assertAlmostEqual(self.shape(u).Length, 73)
        undo_redo(self.d, self.before)
        roundtrip(self.d)


class CompositeUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_panels.Panels.setUp
    tearDown = test_panels.Panels.tearDown
    task = test_panels.Panels.task
    click = test_panels.Panels.click
    tap = test_panels.Panels.tap
    commit = test_panels.Panels.commit
    edit = test_panels.Panels.edit

    def test_body_pick_and_curve_flip(self):
        b = self.d.create("block", "Stock", length=30, width=20, height=10)
        line = self.d.create("curve_line", "Tail", x=-8, y=20, z=10, x2=0, y2=20, z2=10)
        self.w.sync()
        self.w.select("")
        self.w.view.orient(ISO)
        self.w.view.scale = 6
        before = self.d.state()
        p = self.task("composite")
        self.click(p.pick_edge)
        self.tap((15, 0, 10))
        self.w.select(b + ":Edge2")
        self.w.select(line)
        self.assertEqual(p.proposed["sections"], [b, b, line])
        self.assertFalse(p.ok.isEnabled())
        indicator = QPoint(7, p.reverse_row.rect().center().y())
        QTest.mouseClick(p.reverse_row, Qt.LeftButton, pos=indicator)
        self.app.processEvents()
        self.assertTrue(p.reverse_row.isChecked())
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["reversed_rows"], [3])
        self.assertEqual(len(p.path_markers.points), 4)
        u = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[u].Length, 58)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(u)
        self.assertTrue(p.reverse_row.isChecked())
        box = p.fields["sections"]
        box.move_item(-1)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.proposed["reversed_rows"], [2])
        box.move_item(1)
        self.assertTrue(p.change, p.feedback.text())
        p.set_value("join_option", "Cubic")
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        roundtrip(self.d)
