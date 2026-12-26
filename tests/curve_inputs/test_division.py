"""Exact station cuts, point updates, rejection and the standard part panel."""

from math import pi, dist
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from ui.view import ISO
from core.cad_values import point
from core.geometry_datums import edge_token
from tests.accept_curves.actions import NativeCase
from verification.actions import roundtrip, undo_redo
from . import test_panels


class Division(NativeCase):
    def reject(self, uid, **fields):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **fields)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_spacing_direction_and_chain_corners(self):
        a = self.line((0, 0, 0), (6, 0, 0))
        b = self.line((6, 0, 0), (8, 0, 0))
        c = self.line((8, 0, 0), (8, 12, 0))
        path = self.new("composite", sections=[a, b, c])
        u = self.new("divide_curve", source=path, method="Corners")
        self.assertEqual([w.Length for w in self.shape(u).Wires], [8, 12])
        self.reject(u, one_only=True, count=2)
        self.change(u, method="Length step", spacing=7, reverse=True, separate=True)
        self.assertEqual([w.Length for w in self.shape(u).Wires], [7, 7, 6])
        self.assertLess(dist(point(self.shape(u).Wires[0].OrderedVertexes[0]), (8, 12, 0)), 1e-7)
        self.reject(u, spacing=0)
        self.reject(u, spacing=20)
        self.reject(u, method="Equal parameters")
        self.change(u, method="Arc length", distance=7)
        self.assertEqual([w.Length for w in self.shape(u).Wires], [7, 13])
        self.change(u, method="Percentages", percentages=[20, 60])
        self.assertEqual([w.Length for w in self.shape(u).Wires], [4, 8, 8])
        self.reject(u, percentages="0,20")
        self.reject(u, percentages="20,20")
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_ambiguous_projection_tangent_join_and_edge_owner(self):
        c = self.new("curve_circle", radius=10)
        u = self.new("divide_curve", source=c, method="Plane", plane="ABS.YZ")
        self.assertEqual(len(self.shape(u).Edges), 3)
        self.reject(u, method="Points", point_refs=["ABS.O"], project=True)
        owner = self.new("block", length=40, width=10, height=8)
        key = edge_token(self.shape(owner), "Edge10")
        v = self.new("divide_curve", source=owner, source_key=key, method="Arc length", distance=8)
        self.assertIn(owner, self.d.active.outputs)
        self.assertEqual([round(e.Length, 6) for e in self.shape(v).Edges], [8, 32])
        a = self.line((0, 0, 0), (10, 0, 0))
        b = self.line((10, 0, 0), (20, 0, 0))
        straight = self.new("composite", sections=[a, b], join_option="Cubic")
        self.reject(u, source=straight, method="Corners")
        roundtrip(self.d)

    def test_equal_parameter_and_knot_preserve_spline(self):
        a = self.new(
            "studio_spline",
            points=[[0, 0, 0], [1, 5, 2], [5, 7, 3], [7, 8, 4], [25, 2, 12]],
            degree=3,
        )
        u = self.new("divide_curve", source=a, method="Equal parameters", count=4)
        cuts = self.shape(u)
        self.assertAlmostEqual(cuts.Length, self.shape(a).Length, delta=1e-5)
        self.assertGreater(abs(cuts.Edges[0].Length - cuts.Edges[-1].Length), 1)
        for i, v in enumerate(cuts.OrderedVertexes):
            self.assertLess(dist(point(v), self.shape(a).valueAt(i / 4)), 1e-5)
        self.change(u, method="Equal arc length")
        for e in self.shape(u).Edges:
            self.assertAlmostEqual(e.Length, self.shape(a).Length / 4, delta=1e-5)
        self.change(u, method="Knot points")
        knots = self.shape(a).Curve.getKnots()
        self.assertEqual(len(self.shape(u).OrderedVertexes), len(knots))
        for t, v in zip(knots, self.shape(u).OrderedVertexes):
            self.assertLess(dist(point(v), self.shape(a).valueAt(t)), 1e-5)
        self.reject(u, one_only=True, count=2)
        roundtrip(self.d)

    def test_point_plane_and_object_follow_parent(self):
        a = self.line((-10, 0, 0), (10, 0, 0))
        b = self.new("curve_circle", radius=5)
        p = self.d.add("point", "Locator", xyz=(3, 1, 0))
        u = self.new("divide_curve", source=a, method="Points", point_refs=[p], project=True)
        self.assertEqual([e.Length for e in self.shape(u).Edges], [13, 7])
        self.reject(u, project=False)
        self.change(p, xyz=(8, 0, 0))
        self.assertEqual([e.Length for e in self.shape(u).Edges], [18, 2])
        self.change(u, method="Object", second=b)
        self.assertEqual([e.Length for e in self.shape(u).Edges], [5, 10, 5])
        self.change(b, radius=3)
        self.assertEqual([e.Length for e in self.shape(u).Edges], [7, 6, 7])
        self.change(u, method="Plane", plane="ABS.YZ")
        self.assertEqual([e.Length for e in self.shape(u).Edges], [10, 10])
        self.reject(u, plane="ABS.XY")
        self.change(u, source=b, method="Equal arc length", count=4)
        self.assertAlmostEqual(self.shape(u).Length, 6 * pi)
        self.assertTrue(self.shape(u).isClosed())
        undo_redo(self.d, self.before)
        roundtrip(self.d)


class DivisionUI(unittest.TestCase):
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

    def test_pick_percentages_in_view_and_reedit_to_datum(self):
        source = self.d.create("curve_line", "Line", x=-30, x2=30, z2=0)
        pt = self.d.add("point", "Datum", xyz=(5, 0, 0))
        self.w.sync()
        self.w.select(source)
        self.w.view.scale = 5
        before = self.d.state()
        p = self.task("divide_curve", method="Percentages")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.pick_cut)
        for pos in ((-15, 0, 0), (15, 0, 0)):
            view = self.w.view
            QTest.mouseClick(view, Qt.LeftButton, pos=view.project(pos).toPoint())
            self.app.processEvents()
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.path_markers.points), 4)
        u = self.commit(p)
        expected = [15, 30, 15]
        for e, length in zip(self.d.active.shapes[u].Edges, expected):
            self.assertAlmostEqual(e.Length, length, delta=0.11)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(u)
        p.set_value("method", "Points")
        self.w.select(pt)
        self.assertEqual(p.value("point_refs"), [pt])
        self.assertNotIn("percentages", p.proposed)
        self.commit(p)
        self.assertEqual([e.Length for e in self.d.active.shapes[u].Edges], [35, 25])
        roundtrip(self.d)

    def test_picked_solid_edge_and_named_spacing(self):
        owner = self.d.create("block", "Mold", length=50, width=15, height=10)
        self.w.sync()
        self.w.view.orient(ISO)
        self.w.view.scale = 5
        p = self.task("divide_curve", method="Length step")
        self.click(p.pick_edge)
        self.tap((27, 0, 10))
        self.assertTrue(p.change, p.feedback.text())
        key = p.proposed["source_key"]
        p.dimensions.boxes["spacing"][1].setText("Interval = 12 mm")
        uid = self.commit(p)
        self.assertIn(owner, self.d.active.outputs)
        self.assertEqual([e.Length for e in self.d.active.shapes[uid].Edges], [12] * 4 + [2])
        p = self.edit(uid)
        self.assertEqual(p.proposed["source_key"], key)
        self.assertEqual(p.value("spacing"), "Interval")
        p.set_value("spacing", "0")
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.path_markers.points)
        self.click(p.cancel)
        roundtrip(self.d)
