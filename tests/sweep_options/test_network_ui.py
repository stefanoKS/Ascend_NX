"""The mesh task accepts distinct edges from one body and measured near misses."""

from math import dist
import unittest

from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.design import index
from tests.curve_inputs import test_panels
from ui.view import ISO
from verification.actions import roundtrip, undo_redo
from . import test_sweep_ui, test_t17


class NetworkUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_sweep_ui.SweepUI.setUp
    tearDown = test_sweep_ui.SweepUI.tearDown
    click = test_sweep_ui.SweepUI.click
    task = test_sweep_ui.SweepUI.task
    ok = test_sweep_ui.SweepUI.ok
    tab_sequence = test_t17.T17.tab_sequence
    preview = test_t17.T17.preview
    tap = test_panels.Panels.tap

    def test_one_preselected_sketch_edge_does_not_add_its_whole_profile(self):
        d = self.d
        a = d.create(
            "sketch",
            "Frame",
            plane="ABS.XY",
            elements=[dict(type="rectangle", x=0, y=0, width=12, height=7)],
        )
        self.w.sync()
        self.w.select(a + ":Edge1")
        p = self.task("curve_mesh")
        self.assertEqual(len(p.value("sections")), 1)
        self.assertEqual(p.proposed["sections"], [a])
        self.assertTrue(p.proposed["section_keys"][0])
        self.click(p.cancel)
        self.w.select("")
        p = self.task("curve_mesh")
        self.click(p.edge_collectors["guide"])
        self.w.select(a + ":Edge2")
        self.assertEqual(p.proposed["guides"], [a])
        self.assertTrue(p.proposed["guide_keys"][0])
        self.click(p.cancel)

    def test_near_miss_recovery_and_measured_error(self):
        d = self.d
        a, b = [d.create("curve_line", "Row " + str(y), y=y, y2=y, x2=25, z2=0) for y in (0, 20)]
        c, e = [
            d.create("curve_line", "Column " + str(x), x=x, x2=x, y2=20, z=0.04, z2=0.04)
            for x in (0, 25)
        ]
        self.w.sync()
        before = d.state()
        p = self.task("curve_mesh", sections=[a, b], guides=[c, e], mesh_method="Fitted network")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("gap", p.feedback.text())
        p.set_value("intersection_tolerance", "0.05 mm")
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("0.02 / 0.02", p.feedback.text())
        self.assertIn("intersection_tolerance", p.dimensions.segments)
        self.assertIn("fit_tolerance", p.dimensions.segments)
        p.dimensions.boxes["intersection_tolerance"][1].setText("FittingGap = 0.06 mm")
        p.set_value("emphasis", "Primary")
        self.assertEqual(p.proposed["intersection_tolerance"], "FittingGap")
        self.assertAlmostEqual(self.preview(p).Faces[0].Surface.value(0.5, 0.5).z, 0)
        p.set_value("mesh_order", "Quintic")
        self.assertEqual(self.preview(p).Faces[0].Surface.UDegree, 5)
        self.tab_sequence(p)
        uid = self.ok(p)
        undo_redo(d, before)
        state = d.state()
        self.w.sync()
        self.w.select(uid)
        p = self.task("edit")
        self.assertEqual(p.value("emphasis"), "Primary")
        p.set_value("emphasis", "Cross")
        self.assertAlmostEqual(self.preview(p).Faces[0].Surface.value(0.5, 0.5).z, 0.04)
        p.set_value("mesh_method", "Through crossings")
        self.assertFalse(p.ok.isEnabled())
        self.assertNotIn("fit_tolerance", p.proposed)
        self.click(p.cancel)
        self.assertEqual(d.state(), state)
        roundtrip(d)

    def test_pick_distinct_edges_inside_one_receiver_and_reedit(self):
        d = self.d
        b = d.create("block", "Support", length=30, width=20, height=10)

        def edge(x, y):
            i = next(
                i
                for i, e in enumerate(d.active.shapes[b].Edges, 1)
                if dist(tuple(e.valueAt(sum(e.ParameterRange) / 2)), (x, y, 10)) < 1e-6
            )
            return f"{b}:Edge{i}"

        self.w.sync()
        self.w.select("")
        self.w.view.orient(ISO)
        self.w.view.scale = 6
        before = d.state()
        p = self.task("curve_mesh", mesh_method="Fitted network", auto_orient=True)
        self.click(p.edge_collectors["section"])
        self.tab_sequence(p)
        self.tap((15, 0, 10))
        self.assertEqual(len(p.value("sections")), 1)
        self.w.select(edge(15, 20))
        self.click(p.edge_collectors["guide"])
        self.tab_sequence(p)
        self.w.select(edge(0, 10))
        self.w.select(edge(30, 10))
        self.assertAlmostEqual(self.preview(p).Area, 600)
        self.assertEqual(p.proposed["sections"], [b, b])
        self.assertEqual(p.proposed["guides"], [b, b])
        self.assertEqual(set(p.change.model.parts[d.target].outputs), {b, p.change.uid})
        p.set_value("thickness", "2 mm")
        p.set_value("symmetric", True)
        p.set_value("boolean", "Unite")
        p.set_value("target", b)
        self.assertAlmostEqual(self.preview(p).Volume, 6600)
        uid = self.ok(p)
        self.assertEqual(set(d.active.outputs), {uid})
        undo_redo(d, before)
        stored = index(d.design[d.target]["features"])[uid]["args"]
        self.w.sync()
        self.w.select(uid)
        p = self.task("edit")
        self.assertEqual(p.proposed["guide_keys"], stored["guide_keys"])
        self.assertEqual(p.proposed["section_keys"], stored["section_keys"])
        p.set_value("auto_orient", False)
        controls = p.section_order
        controls.list.setCurrentRow(1)
        QTest.mouseClick(controls.flip, Qt.LeftButton, pos=QPoint(7, controls.flip.height() // 2))
        self.app.processEvents()
        self.assertEqual(p.proposed["section_reverse_rows"], [2])
        controls.collector.move_item(-1)
        self.assertEqual(p.proposed["section_reverse_rows"], [1])
        self.click(p.cancel)
        roundtrip(d)

    def test_preselected_edge_and_four_tangent_references(self):
        d = self.d
        b = d.create("block", "Pad", length=16, width=12, height=2)

        def edge(x, y):
            i = next(
                i
                for i, e in enumerate(d.active.shapes[b].Edges, 1)
                if dist(tuple(e.valueAt(sum(e.ParameterRange) / 2)), (x, y, 2)) < 1e-6
            )
            return f"{b}:Edge{i}"

        self.w.sync()
        self.w.select(edge(8, 0))
        p = self.task("curve_mesh", mesh_method="Fitted network", auto_orient=True)
        self.assertEqual(len(p.value("sections")), 1)
        self.click(p.edge_collectors["section"])
        self.w.select(edge(8, 12))
        self.click(p.edge_collectors["guide"])
        self.w.select(edge(0, 6))
        self.w.select(edge(16, 6))
        for key in p.tangent_planes:
            self.assertTrue(p.form.isRowVisible(p.fields[key]))
            self.assertTrue(p.set_value(key, b + ".Top"))
        self.assertAlmostEqual(self.preview(p).Area, 192)
        p.set_value("x_plane", b + ".Right")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("x_plane", b + ".Top")
        uid = self.ok(p)
        d.revise(b, height=5)
        self.assertAlmostEqual(d.active.shapes[uid].Faces[0].Surface.value(0.5, 0.5).z, 5)
        self.w.sync()
        self.w.select(uid)
        p = self.task("edit")
        for key in p.tangent_planes:
            self.assertEqual(p.value(key), b + ".Top")
        p.set_value("mesh_method", "Boundary patches")
        self.assertNotIn("x_plane", p.proposed)
        self.assertAlmostEqual(self.preview(p).Area, 192)
        self.click(p.cancel)
        roundtrip(d)
