"""Axial starts, laws, spine frames, support edits and Qt re-entry."""

from math import cos, sin, pi, dist
import unittest

from PySide6.QtWidgets import QApplication
from core.cad_values import point
from core.geometry_datums import edge_token
from tests.accept_curves.actions import NativeCase
from verification.actions import roundtrip, undo_redo
from . import test_panels
from ui.view import ISO


class Helix(NativeCase):
    def reject(self, u, **updates):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(u, **updates)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_axis_limits_start_angle_and_diameter_taper(self):
        origin = self.d.add("point", "Boss", xyz=(4, 7, 20))
        u = self.new(
            "helix",
            method="Axis",
            origin=origin,
            axis="ABS.Z",
            start_offset=2,
            start_angle=90,
            size_by="Diameter",
            diameter=20,
            size_law="End size",
            end_diameter=10,
            length_by="Height",
            height=10,
            pitch=8,
        )

        def check(first, last):
            a, b = self.shape(u).OrderedVertexes[0], self.shape(u).OrderedVertexes[-1]
            self.assertLess(dist(point(a), first), 1e-6)
            self.assertLess(dist(point(b), last), 1e-6)

        check((4, 17, 22), (-1, 7, 32))
        self.change(u, reverse=True)
        check((4, -3, 18), (-1, 7, 8))
        self.change(u, left=True)
        check((4, -3, 18), (9, 7, 8))
        self.change(origin, xyz=(6, 9, 22))
        check((6, -1, 20), (11, 9, 10))
        self.reject(u, direction="ABS.Z")
        self.reject(u, height=-1)
        self.reject(u, end_diameter=0)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_linear_pitch_change_and_axis_reference(self):
        a = self.d.add(
            "axis",
            "Wind",
            mode="two",
            first="ABS.O",
            second=self.d.add("point", "Top", xyz=(0, 0, 12)),
        )
        u = self.new(
            "helix",
            axis=a,
            direction="ABS.X",
            pitch_law="Linear",
            pitch=5,
            pitch2=10,
            turns=2,
            size_law="End size",
            radius=4,
            end_radius=8,
            tolerance=0.001,
        )

        def xyz(t):
            z = 2 * (5 * t + 2.5 * t * t)
            r = 4 + 4 * z / 15
            return r * cos(4 * pi * t), r * sin(4 * pi * t), z

        for i in range(101):
            self.assertLess(dist(self.shape(u).valueAt(i / 100), xyz(i / 100)), 0.001)
        self.change(u, length_by="Height", height=15)
        self.assertLess(dist(self.shape(u).valueAt(1), (8, 0, 15)), 1e-6)
        self.reject(u, pitch2=-1)
        self.reject(u, tolerance=0)
        self.reject(u, length_by="Turns", turns=1000)
        roundtrip(self.d)

    def test_curved_spine_and_station_limits(self):
        guide = self.new("curve_arc", radius=30, start=0, end=90)
        u = self.new(
            "helix",
            method="Spine",
            guide=guide,
            radius=2,
            direction="ABS.Z",
            length_by="Turns",
            turns=2,
            tolerance=0.001,
        )
        for i in range(41):
            t = i / 40
            # Initial radius points upward, then rotates toward the outward radial.
            r = 30 + 2 * sin(4 * pi * t)
            expected = (r * cos(pi * t / 2), r * sin(pi * t / 2), 2 * cos(4 * pi * t))
            self.assertLess(dist(self.shape(u).valueAt(t), expected), 0.001)
        self.change(u, path_start=50, path_end=100, orientation="Fixed up")
        self.assertLess(dist(self.shape(u).valueAt(0), (30 / 2**0.5, 30 / 2**0.5, 2)), 1e-6)
        self.reject(u, radius=30)
        self.reject(u, path_end=40)
        self.reject(u, direction="")
        self.reject(u, pitch_law="Linear")
        self.change(guide, radius=40)
        self.assertLess(dist(self.shape(u).valueAt(1), (0, 40, 2)), 1e-6)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_picked_owner_retained_and_spine_tracks_length(self):
        stock = self.new("block", length=40, width=10, height=8)
        key = edge_token(self.shape(stock), "Edge10")
        u = self.new(
            "helix",
            method="Spine",
            guide=stock,
            guide_key=key,
            turns=2,
            length_by="Turns",
            radius=3,
            direction="ABS.Z",
        )
        self.assertIn(stock, self.d.active.outputs)
        self.assertAlmostEqual(self.shape(u).valueAt(0.5).x, 20)
        self.change(stock, length=50)
        self.assertAlmostEqual(self.shape(u).valueAt(0.5).x, 25)
        self.reject(u, guide_key="")
        undo_redo(self.d, self.before)
        roundtrip(self.d)


class HelixUI(unittest.TestCase):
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

    def test_axis_reedit_switch_to_spine_and_cancel(self):
        g = self.d.create("curve_arc", "Guide", radius=30, start=0, end=90)
        self.w.sync()
        before = self.d.state()
        p = self.task("helix", size_by="Diameter", diameter=6, length_by="Height", height=25)
        self.assertTrue(p.change, p.feedback.text())
        self.assertNotIn("turns", p.proposed)
        p.dimensions.boxes["pitch"][1].setText("Lead = 5 mm")
        p.dimensions.boxes["start_angle"][1].setText("90 deg")
        u = self.commit(p)
        self.assertLess(dist(point(self.d.active.shapes[u].OrderedVertexes[-1]), (0, 3, 25)), 1e-6)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(u)
        self.assertEqual(p.value("pitch"), "Lead")
        p.set_value("method", "Spine")
        self.w.select(g)
        self.assertEqual(p.value("guide"), g)
        self.assertNotIn("height", p.proposed)
        self.assertNotIn("axis", p.proposed)
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("Fitted", p.feedback.text())
        self.click(p.cancel)
        roundtrip(self.d)

    def test_spine_edge_and_named_end_size(self):
        b = self.d.create("block", "Stock", length=50, width=15, height=10)
        self.w.sync()
        self.w.view.orient(ISO)
        self.w.view.scale = 5
        p = self.task(
            "helix", method="Spine", size_law="End size", length_by="Turns", turns=2, radius=3
        )
        self.click(p.pick_spine)
        self.tap((27, 0, 10))
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["guide"], b)
        key = p.proposed["guide_key"]
        p.dimensions.boxes["end_radius"][1].setText("ExitR = 2 mm")
        u = self.commit(p)
        self.assertIn(b, self.d.active.outputs)
        p = self.edit(u)
        self.assertEqual(p.proposed["guide_key"], key)
        self.assertEqual(p.value("end_radius"), "ExitR")
        p.set_value("path_start", 100)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        roundtrip(self.d)
