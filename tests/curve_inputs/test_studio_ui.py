"""Work-part Studio Spline through the task panel, real picks and mouse drags."""

import unittest
from math import dist, pi, sqrt

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from verification.actions import roundtrip, undo_redo
from . import test_panels


class StudioUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_panels.Panels.setUp
    tearDown = test_panels.Panels.tearDown
    click = test_panels.Panels.click
    task = test_panels.Panels.task
    commit = test_panels.Panels.commit
    edit = test_panels.Panels.edit
    tap = test_panels.Panels.tap

    def drag(self, start, end):
        view = self.w.view
        a, b = (view.project(pt).toPoint() for pt in (start, end))
        QTest.mousePress(view, Qt.LeftButton, pos=a)
        QTest.mouseMove(view, pos=b)
        QTest.mouseRelease(view, Qt.LeftButton, pos=b)
        self.app.processEvents()

    def test_digitize_drag_invalid_and_cancel(self):
        before = self.d.state()
        p = self.task("studio_spline", level=4, net=True, comb=True)
        view = self.w.view
        view.scale = 5
        self.click(p.spline_tools["clear"])
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.grips.samples)
        self.assertTrue(p.add_points.isChecked())
        pts = [(-25, -5, 4), (0, 10, 4), (25, -5, 4)]
        for pt in pts:
            QTest.mouseClick(view, Qt.LeftButton, pos=view.project(pt).toPoint())
            self.app.processEvents()
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.grips.xyz), 3)
        for a, b in zip(pts, p.grips.xyz):
            self.assertLess(dist(a, b), 0.2)
        self.assertGreater(len(p.grips.poles), 2)
        self.assertGreater(len(p.grips.samples), 35)
        self.click(p.add_points)
        self.drag(pts[1], (5, 18, 4))
        self.assertLess(dist(p.grips.xyz[1], (5, 18, 4)), 0.2)
        self.assertEqual(p.fields["points"].currentRow(), 1)
        p.set_value("movement", "X")
        self.drag((5, 18, 4), (12, 8, 4))
        self.assertLess(dist(p.grips.xyz[1], (12, 18, 4)), 0.2)
        p.set_value("movement", "Z")
        self.drag((12, 18, 4), (5, 0, 4))
        self.assertLess(dist(p.grips.xyz[1], (12, 18, 4)), 0.2)
        self.assertEqual(before, self.d.state())
        self.click(p.cancel)
        self.assertIsNone(p.grips)
        self.assertEqual(before, self.d.state())

    def test_weights_reorder_add_remove_edit(self):
        before = self.d.state()
        p = self.task(
            "studio_spline",
            method="By poles",
            degree=2,
            points=[[10, 0, 0], [10, 10, 0], [0, 10, 0]],
            single_segment=True,
        )
        t = p.fields["points"]
        t.setCurrentCell(1, 3)
        t.item(1, 3).setText("0")
        self.assertFalse(p.ok.isEnabled())
        t.item(1, 3).setText(str(sqrt(0.5)))
        self.click(p.spline_tools["up"])
        self.assertEqual(t.currentRow(), 0)
        self.assertAlmostEqual(float(p.proposed["weights"][0]), sqrt(0.5))
        self.click(p.spline_tools["down"])
        self.click(p.spline_tools["insert"])
        self.assertEqual(t.rowCount(), 4)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.spline_tools["delete"])
        self.assertTrue(p.change, p.feedback.text())
        uid = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 5 * pi, places=5)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(p.value("method"), "By poles")
        self.assertAlmostEqual(float(p.fields["points"].item(1, 3).text()), sqrt(0.5))
        p.set_value("closed", True)
        self.assertNotIn("single_segment", p.proposed)
        self.commit(p)
        self.assertTrue(self.d.active.shapes[uid].Edges[0].isClosed())
        roundtrip(self.d)

    def test_receding_axis_in_perspective_and_local_plane(self):
        frame = self.d.add("csys", "Inclined", offset=(5, 2, 3), angles=(0, 45, 0))
        self.w.sync()
        p = self.task(
            "studio_spline", frame=frame, movement="X", points=[[-45, 0, 0], [0, 10, 0], [55, 0, 0]]
        )
        view = self.w.view
        view.set_perspective(True)
        view.scale = 6
        base = self.d.ref(frame)
        self.drag(base.point((0, 10, 0)), base.point((30, 10, 0)))
        self.assertLess(dist(p.grips.xyz[1], base.point((30, 10, 0))), 0.6)
        p.set_value("draw_plane", "YZ")
        p.set_value("level", "6 mm")
        self.click(p.add_points)
        point = base.point((6, -15, 7))
        QTest.mouseClick(view, Qt.LeftButton, pos=view.project(point).toPoint())
        self.app.processEvents()
        self.assertEqual(len(p.grips.xyz), 4)
        self.assertLess(dist(p.grips.xyz[-1], point), 0.3)
        self.assertAlmostEqual(float(p.value("points")[-1][0]), 6)
        self.click(p.cancel)

    def test_linked_point_and_formula_survive_drag_and_reorder(self):
        self.d.parameter("Reach", "length", "24 mm")
        u = self.d.add("point", "Control", xyz=(20, 15, 2))
        self.w.sync()
        p = self.task(
            "studio_spline", points=[[0, 0, 0], [10, 4, 0], ["Reach", 0, 0], [30, -10, 0]]
        )
        p.fields["points"].setCurrentCell(1, 0)
        self.w.select(u)
        if not p.fields["points"].refs[1]:
            self.click(p.link_row)
        self.assertEqual(p.proposed["point_rows"], [2])
        self.assertEqual(p.grips.xyz[1], (20, 15, 2))
        self.assertFalse(p.fields["points"].item(1, 0).flags() & Qt.ItemFlag.ItemIsEditable)
        self.w.view.scale = 5
        self.drag((20, 15, 2), (28, 22, 2))
        self.assertEqual(p.grips.xyz[1], (20, 15, 2))
        self.drag((24, 0, 0), (26, 0, 0))
        self.assertEqual(p.value("points")[2][0], "Reach")
        p.fields["points"].setCurrentCell(1, 0)
        self.click(p.spline_tools["down"])
        self.assertEqual(p.proposed["point_rows"], [3])
        uid = self.commit(p)
        self.d.edit(u, xyz=(25, 21, 8))
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(p.grips.xyz[2], (25, 21, 8))
        p.fields["points"].setCurrentCell(2, 0)
        self.click(p.spline_tools["unlink"])
        self.assertNotIn("point_refs", p.proposed)
        self.assertEqual(p.grips.xyz[2], (25, 21, 8))
        self.click(p.cancel)
        roundtrip(self.d)

    def test_end_matching_with_scale_and_comb(self):
        a = self.commit(self.task("curve_arc", radius=5, start=-90, end=0))
        b = self.commit(self.task("curve_arc", radius=3, x=4, y=10, start=0, end=90))
        before = self.d.state()
        p = self.task(
            "studio_spline",
            points=[[0, 0, 0], [4, 3, 0], [8, 7, 0], [0, 0, 0]],
            start_condition="Curvature",
            end_condition="Curvature",
            degree=5,
            comb=True,
        )
        for k, uid in (("source", a), ("second", b)):
            self.click(p.curve_buttons[k])
            self.w.select(uid)
            self.assertEqual(p.value(k), uid)
        self.assertTrue(p.change, p.feedback.text())
        self.assertLess(dist(p.grips.xyz[0], (5, 0, 0)), 1e-6)
        self.assertLess(dist(p.grips.xyz[-1], (7, 10, 0)), 1e-6)
        self.assertEqual(p.fields["points"].locked, {0, 3})
        self.assertGreater(len(p.grips.samples), 35)
        p.dimensions.boxes["influence"][1].setText("Boost = 1.5")
        self.assertTrue(p.change, p.feedback.text())
        uid = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Edges[0].curvatureAt(0), 1 / 5)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(p.value("influence"), "Boost")
        self.assertEqual(p.value("second"), b)
        p.set_value("start_condition", "Direction")
        p.set_value("axis", "ABS.Z")
        self.assertNotIn("source", p.proposed)
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        roundtrip(self.d)

    def test_edge_pick_and_reedit(self):
        from ui.view import ISO

        uid = self.d.create("block", "Anchor", length=50, width=15, height=10)
        self.w.sync()
        self.w.view.orient(ISO)
        self.w.view.scale = 5
        p = self.task(
            "studio_spline",
            points=[[0, 0, 0], [45, -20, 5], [68, -20, 10]],
            start_condition="Tangent",
        )
        self.click(p.curve_buttons["source"])
        self.tap((27, 0, 10))
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["source"], uid)
        key = p.proposed["source_key"]
        self.assertTrue(key)
        u = self.commit(p)
        edge = self.d.active.shapes[u].Edges[0]
        self.assertAlmostEqual(abs(edge.tangentAt(0).x), 1)
        self.assertAlmostEqual(edge.valueAt(0).z, 10)
        p = self.edit(u)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["source_key"], key)
        self.assertLessEqual(p.scroll.widget().width(), p.scroll.viewport().width())
        self.click(p.cancel)
        roundtrip(self.d)
