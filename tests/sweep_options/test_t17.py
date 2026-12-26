"""T17 integrated replay in the original offscreen Work Part, including active tab changes."""

import unittest
from math import cos, pi, sin, sqrt, dist

import numpy as np
from FreeCAD import Vector
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.cad_values import center_of_mass, point
from tests.accept_curves.actions import distance
from verification.actions import roundtrip, undo_redo
from . import test_sweep_ui


class T17(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    tearDown = test_sweep_ui.SweepUI.tearDown
    click = test_sweep_ui.SweepUI.click
    task = test_sweep_ui.SweepUI.task
    ok = test_sweep_ui.SweepUI.ok
    button = test_sweep_ui.SweepUI.button

    def setUp(self):
        test_sweep_ui.SweepUI.setUp(self)
        self.frame = self.d.add("csys", "Guide CSYS")
        self.xy = self.frame + ".XY"

    def feature(self, op, **args):
        return self.d.create(op, op + " " + str(self.d.depth), **args)

    def line(self, a, b):
        return self.feature(
            "curve_line", frame=self.frame, x=a[0], y=a[1], z=a[2], x2=b[0], y2=b[1], z2=b[2]
        )

    def ready(self, selection=""):
        self.w.sync()
        self.w.select(selection)
        self.app.processEvents()

    def tab_sequence(self, p):
        w = self.w
        v = w.view

        def state():
            return (
                self.d.state(),
                self.d.depth,
                self.d.target,
                w.editor,
                p.active,
                p.inputs(),
                v.selected,
                v.camera,
                v.scale,
                v.focus,
                v.pan.x(),
                v.pan.y(),
                w.filter.currentData(),
            )

        before = state()
        change = p.change
        original = w.tabs.currentIndex()
        for label in ("Curve", "Surface", "Assembly", "Modeling"):
            i = next(i for i in range(w.tabs.count()) if w.tabs.tabText(i) == label)
            QTest.mouseClick(w.tabs, Qt.LeftButton, pos=w.tabs.tabRect(i).center())
            self.app.processEvents()
            self.assertEqual(w.tabs.currentIndex(), i)
            self.assertEqual(state(), before, label)
            self.assertIs(p.change, change, label)
        w.tabs.setCurrentIndex(original)
        self.app.processEvents()

    def preview(self, p):
        self.assertTrue(p.change, p.feedback.text())
        shape = p.change.model.parts[self.d.target].shapes[p.change.uid]
        self.assertTrue(shape.isValid())
        return shape

    def collect(self, p, key, uid):
        self.click(self.button(p, "Pick " + key))
        self.assertEqual(p.active, key)
        self.tab_sequence(p)
        self.w.select(uid)
        self.app.processEvents()
        self.assertEqual(p.value(key), uid)

    def single(self, kind, guide, section, prior, **fields):
        self.ready((section or guide) if prior else "")
        p = self.task(kind, **fields)
        if prior:
            self.assertEqual(p.value("section" if section else "guide"), section or guide)
        elif section:
            p.set_value("section", "")
            self.collect(p, "section", section)
        p.set_value("guide", "")
        self.collect(p, "guide", guide)
        self.tab_sequence(p)
        return p

    def test_pre_and_post_selected_rectangle_and_open_strip(self):
        rail = self.line((0, 0, 0), (0, 0, 80))
        outline = self.feature(
            "sketch",
            plane=self.xy,
            elements=[dict(type="rectangle", x=-5, y=-2, width=10, height=4)],
        )
        segment = self.line((-5, 0, 0), (5, 0, 0))
        for section, output in ((outline, "Solid"), (segment, "Sheet")):
            for prior in (True, False):
                before = self.d.state()
                p = self.single("sweep", rail, section, prior, output=output)
                s = self.preview(p)
                self.assertEqual(bool(s.Solids), output == "Solid")
                if s.Solids:
                    self.assertAlmostEqual(s.Volume, 3200)
                else:
                    self.assertAlmostEqual(s.Area, 800)
                    p.set_value("output", "Solid")
                    self.assertFalse(p.ok.isEnabled())
                    p.set_value("output", "Sheet")
                self.assertEqual(before, self.d.state())
                if prior:
                    self.click(p.cancel)
                    self.assertEqual(before, self.d.state())
                else:
                    self.ok(p)
                    undo_redo(self.d, before)
        roundtrip(self.d)

    def test_tubes_straight_and_bend(self):
        rail = self.line((0, 0, 0), (0, 0, 80))
        lead = self.line((30, -20, 0), (30, 0, 0))
        bend = self.feature("curve_arc", plane=self.xy, radius=30, start=0, end=90)
        path = self.feature("composite", sections=[lead, bend])
        for g, length in ((rail, 80), (path, 20 + 15 * pi)):
            for prior in (True, False):
                p = self.single("tube", g, None, prior, diameter=12, bore=8)
                s = self.preview(p)
                self.assertAlmostEqual(s.Volume, 20 * pi * length, delta=0.0001)
                if g == path:
                    for r, inside in ((30, False), (35, True), (37, False)):
                        self.assertEqual(
                            s.isInside(Vector(r / sqrt(2), r / sqrt(2), 0), 1e-7, True), inside
                        )
                    p.set_value("diameter", 62)
                    self.assertFalse(p.ok.isEnabled())
                    self.assertIn("segment 2", p.feedback.text())
                    p.set_value("diameter", 12)
                if prior:
                    self.click(p.cancel)
                else:
                    self.ok(p)
        roundtrip(self.d)

    def test_no_quarter_turn_twist_in_transport_or_frenet(self):
        rail = self.feature("curve_arc", plane=self.xy, radius=30, start=0, end=90)
        corners = [[0, 30], [0, 39], [2, 39], [2, 33], [4, 33], [4, 30]]
        outline = self.feature(
            "sketch",
            plane=self.frame + ".ZX",
            elements=[dict(type="polyline", points=corners, closed=True)],
        )
        for prior, mode in ((True, "Transport"), (False, "Frenet")):
            p = self.single("sweep", rail, outline, prior, orientation=mode)
            for flag in (False, True):
                p.set_value("reverse", flag)
                s = self.preview(p)
                self.assertAlmostEqual(s.Volume, 405 * pi, delta=1e-5)
                for z, r in corners:
                    for xyz in ((r, 0, z), (0, r, z)):
                        self.assertLess(min(dist(point(v), xyz) for v in s.Vertexes), 1e-6)
                for r, z, inside in ((37, 1, True), (37, 3, False), (31, 3, True)):
                    self.assertEqual(
                        s.isInside(Vector(r / sqrt(2), r / sqrt(2), z), 1e-7, True), inside
                    )
            if prior:
                self.click(p.cancel)
            else:
                self.ok(p)
        roundtrip(self.d)

    def double(self, op, rows, cols, prior):
        self.ready(rows[0] if prior else "")
        p = self.task(op)
        self.assertEqual(p.value("sections"), rows[: int(prior)])
        self.assertFalse(p.value("guides"))
        for key, keys in (("sections", rows), ("guides", cols)):
            self.click(self.button(p, "Pick " + key))
            self.assertEqual(p.active, key)
            self.tab_sequence(p)
            for uid in keys[int(prior and key == "sections") :]:
                self.w.select(uid)
            self.assertEqual(p.value(key), keys)
        self.tab_sequence(p)
        return p

    def test_two_guides_crossing_failure_and_repair(self):
        base = self.line((0, 0, 0), (20, 0, 0))
        corners = [
            self.d.add("point", name, parent=self.frame, xyz=xyz)
            for name, xyz in (("Left", (0, 20, 0)), ("Apex", (10, 20, 10)), ("Right", (20, 20, 0)))
        ]
        arch = self.feature(
            "curve_arc",
            plane=self.xy,
            method="Three points",
            start_ref=corners[0],
            origin=corners[1],
            end_ref=corners[2],
        )
        left = self.line((0, 0, 0), (0, 20, 0))
        right = self.line((20, 0, 0), (20, 20, 0))
        short = self.line((20, 0, 0), (20, 19, 0))
        for prior in (True, False):
            p = self.double("swept", [base, arch], [left, right], prior)
            s = self.preview(p)
            for i in range(13):
                a = i * pi / 12
                self.assertLess(distance(s, (10 + 10 * cos(a), 20, 10 * sin(a))), 1e-6)
                self.assertLess(distance(s, (20 * i / 12, 0, 0)), 1e-6)
            p.set_value("guides", [left, short])
            self.assertFalse(p.ok.isEnabled())
            self.assertIn("Section 2 and guide 2", p.feedback.text())
            p.set_value("guides", [left, right])
            self.assertTrue(p.change, p.feedback.text())
            if prior:
                self.click(p.cancel)
            else:
                self.ok(p)
        roundtrip(self.d)

    def test_mesh_both_collectors_and_crossing_order(self):
        grid = [[[15 * i, 20 * j, 4 * ((i + j) % 3)] for i in range(3)] for j in range(3)]
        rows = [self.feature("studio_spline", frame=self.frame, points=r) for r in grid]
        cols = [self.feature("studio_spline", frame=self.frame, points=list(c)) for c in zip(*grid)]
        for prior in (True, False):
            p = self.double("curve_mesh", rows, cols, prior)
            s = self.preview(p)
            self.assertEqual(len(s.Faces), 4)
            for ref in rows + cols:
                for xyz in self.d.active.shapes[ref].discretize(Number=11):
                    self.assertLess(distance(s, tuple(xyz)), 1e-6)
            p.set_value("guides", cols[::-1])
            self.assertFalse(p.ok.isEnabled())
            self.assertIn("out of order", p.feedback.text())
            p.set_value("guides", cols)
            if prior:
                self.click(p.cancel)
            else:
                self.ok(p)
        roundtrip(self.d)

    def test_project_bridge_sew_move_and_reopen(self):
        left = self.line((-20, 0, 5), (-10, 0, 5))
        right = self.line((10, 0, 5), (20, 0, 5))
        self.ready(left)
        p = self.task("bridge", second=right, continuity="G1")
        self.assertEqual(p.value("source"), left)
        self.tab_sequence(p)
        bridge = self.ok(p)
        self.w.select(bridge)
        p = self.task("project_curve", plane=self.xy)
        self.assertEqual(p.value("source"), bridge)
        self.tab_sequence(p)
        trace = self.ok(p)
        walls = []
        for uid in (left, bridge, right):
            self.w.select(uid)
            p = self.task(
                "extrude", plane=self.xy, direction=self.frame + ".Z", end=8, output="Sheet"
            )
            self.assertEqual(p.value("section"), uid)
            self.tab_sequence(p)
            walls.append(self.ok(p))
        self.w.select(walls[0])
        p = self.task("sew", output="Sheet")
        self.click(self.button(p, "Pick tools"))
        self.tab_sequence(p)
        for uid in walls[1:]:
            self.w.select(uid)
        self.assertEqual(p.value("tools"), walls)
        joined = self.ok(p)
        a = self.feature("curve_arc", plane=self.xy, radius=5, start=-90, end=0)
        b = self.feature("curve_arc", plane=self.xy, radius=3, x=4, y=10, start=0, end=90)
        self.ready()
        p = self.task("bridge", continuity="G2")
        for key, uid in (("source", a), ("second", b)):
            self.click(p.curve_buttons[key])
            self.tab_sequence(p)
            self.w.select(uid)
        matched = self.ok(p)
        before = self.d.state()
        self.d.edit(self.frame, offset=(42, -6, 10), angles=(0, 0, 90))

        def verify(d):
            s = d.active.shapes
            self.assertEqual(d.active.parents[joined], walls)
            self.assertAlmostEqual(s[joined].Area, 320)
            self.assertLess(dist(center_of_mass(s[joined]), (42, -6, 19)), 1e-6)
            self.assertLess(dist(center_of_mass(s[trace]), (42, -6, 10)), 1e-6)
            e = s[bridge].Edges[0]
            for t, y in zip(e.ParameterRange, (-16, 4)):
                self.assertLess(dist(e.valueAt(t), (42, y, 15)), 1e-6)
                self.assertLess(dist(e.tangentAt(t), (0, 1, 0)), 1e-6)
            e = s[matched].Edges[0]
            for t, c, r in zip(e.ParameterRange, ((42, -6, 10), (32, -2, 10)), (5, 3)):
                self.assertLess(dist(e.centerOfCurvatureAt(t), c), 1e-6)
                self.assertAlmostEqual(e.curvatureAt(t), 1 / r)

        verify(self.d)
        undo_redo(self.d, before)
        roundtrip(self.d, verify)

    def test_broken_chain_and_self_intersection_repair_or_cancel(self):
        a = self.line((0, 0, 0), (10, 10, 0))
        b = self.line((10, 10, 0), (0, 10, 0))
        c = self.line((0, 10, 0), (-5, 15, 0))
        cross = self.line((0, 10, 0), (10, 0, 0))
        self.ready(a)
        p = self.task("composite")
        self.assertEqual(p.value("sections"), [a])
        self.click(self.button(p, "Pick sections"))
        self.tab_sequence(p)
        self.w.select(b)
        self.w.select(c)
        uid = self.ok(p)
        before = self.d.state()
        length = self.d.active.shapes[uid].Length
        for repair in (False, True):
            self.w.select(uid)
            p = self.task("edit")
            p.set_value("sections", [a, c])
            self.assertFalse(p.ok.isEnabled())
            self.assertIn("Segment 2", p.feedback.text())
            p.set_value("sections", [a, b, cross])
            self.assertFalse(p.ok.isEnabled())
            self.assertRegex(p.feedback.text(), r"Segment 3.*segment 1")
            self.tab_sequence(p)
            self.assertEqual(self.d.state(), before)
            self.assertAlmostEqual(self.d.active.shapes[uid].Length, length)
            if repair:
                p.set_value("sections", [a, b])
                self.ok(p)
                self.assertAlmostEqual(self.d.active.shapes[uid].Length, 10 + 10 * sqrt(2))
                undo_redo(self.d, before)
            else:
                self.click(p.cancel)
                self.assertEqual(self.d.state(), before)
        roundtrip(self.d)

    def test_variational_three_measured_rings(self):
        g = self.line((0, 0, 0), (0, 0, 30))
        for prior in (True, False):
            p = self.single(
                "variational_sweep", g, None, prior, diameter=8, mid_diameter=12, end_diameter=6
            )
            self.assertAlmostEqual(self.preview(p).Volume, 820 * pi, places=5)
            p.set_value("output", "Sheet")
            s = self.preview(p)
            for z, r in ((0, 4), (15, 6), (30, 3)):
                for i in range(8):
                    self.assertLess(
                        distance(s, (r * cos(i * pi / 4), r * sin(i * pi / 4), z)), 1e-5
                    )
            if prior:
                self.click(p.cancel)
            else:
                self.ok(p)
        roundtrip(self.d)

    def test_styled_sweep_reflections_and_boundary_flow(self):
        pts = [[3 * i, 3 * j, 0.25 * (i * i + j * j)] for i in range(4) for j in range(4)]
        patch = self.feature("through_points", points=pts, columns=4, poles=True)
        rail = self.line((18, 0, 5), (18, 9, 6))
        self.ready(patch)
        p = self.task("styled_sweep", guide=rail, continuity="G2", edges=[["U max"]])
        self.assertEqual(p.value("target"), patch)
        self.tab_sequence(p)
        strip = self.ok(p)
        shape = self.d.active.shapes[strip]
        parent = self.d.active.shapes[patch]
        for i in range(11):
            t = i / 10
            self.assertLess(dist(shape.valueAt(t, 0), parent.valueAt(1, t)), 1e-6)
            self.assertAlmostEqual(shape.normalAt(t, 0).dot(parent.normalAt(1, t)), 1)
        self.w.select(strip)
        self.w.command("fit")
        before = self.d.state()
        p = self.task("reflection_lines", bands=8, rotation="10 deg")

        def pixels():
            self.assertIsNotNone(p.result, p.feedback.text())
            self.assertEqual(p.result.reflection[0], strip)
            self.w.view.repaint()
            self.app.processEvents()
            image = p.overlay.reflections(self.w.view, p.result.reflection)
            self.assertIsNotNone(image)
            rgba = np.frombuffer(image.bits(), dtype=np.uint8).reshape((-1, 4)).copy()
            self.assertGreater(np.count_nonzero(rgba[:, 3]), 100)
            return rgba

        initial = pixels()
        p.set_value("rotation", "45 deg")
        self.assertGreater(np.count_nonzero(initial != pixels()), 100)
        self.click(p.cancel)
        self.assertEqual(before, self.d.state())
        roundtrip(self.d)

    def test_translated_block_envelope(self):
        block = self.feature("block", plane=self.xy, length=20, width=15, height=10)
        rail = self.line((4, 6, 8), (6, 9, 12))
        self.ready(block)
        p = self.task("swept_volume", guide=rail)
        self.assertEqual(p.value("target"), block)
        self.tab_sequence(p)
        before = self.d.state()
        uid = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 3000 + 150 * 2 + 200 * 3 + 300 * 4)
        undo_redo(self.d, before)
        roundtrip(self.d)
