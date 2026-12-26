"""Part-panel section direction, seam and placement changes with rollback."""

import unittest
from math import pi

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.cad_values import bounds
from verification.actions import roundtrip, undo_redo
from . import test_sweep_ui


class AlignmentUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_sweep_ui.SweepUI.setUp
    tearDown = test_sweep_ui.SweepUI.tearDown
    click = test_sweep_ui.SweepUI.click
    task = test_sweep_ui.SweepUI.task
    ok = test_sweep_ui.SweepUI.ok
    button = test_sweep_ui.SweepUI.button

    def edit(self, u):
        self.w.select(u)
        return self.task("edit")

    def test_seam_follows_profile_and_reorder(self):
        a, b = [self.d.create("curve_circle", "Ring " + str(z), radius=10, z=z) for z in (0, 20)]
        self.w.sync()
        before = self.d.state()
        p = self.task(
            "through_curves",
            sections=[a, b],
            section_match="Arc length",
            ruled=True,
            output="Solid",
        )
        controls = p.section_order
        self.assertTrue(p.change, p.feedback.text())
        self.assertTrue(controls.start.isVisible())
        controls.list.setCurrentRow(1)
        controls.start.selectAll()
        QTest.keyClicks(controls.start, "25")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["seams"], {b: "25"})
        controls.collector.move_item(-1)
        self.assertEqual(p.proposed["sections"], [b, a])
        self.assertEqual(p.proposed["seams"], {b: "25"})
        self.assertEqual(controls.start.text(), "25")
        controls.list.setCurrentRow(1)
        self.assertEqual(controls.start.text(), "0")
        self.assertTrue(p.change, p.feedback.text())
        uid = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 2000 * pi * 2 / 3, delta=0.001)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        p.section_order.list.setCurrentRow(0)
        self.assertEqual(p.section_order.start.text(), "25")
        p.section_order.start.setText("100")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("section_match", "Automatic")
        self.assertTrue(p.change, p.feedback.text())
        self.assertNotIn("seams", p.proposed)
        self.click(p.cancel)
        roundtrip(self.d)

    def test_crossing_direction_repair_and_cancel(self):
        a = self.d.create("curve_line", "A", x2=25, z2=0)
        b = self.d.create("curve_line", "B", x=25, y=20, x2=0, y2=20, z2=0)
        c = self.d.create("curve_line", "C", y2=20, z2=0)
        d = self.d.create("curve_line", "D", x=25, y=20, x2=25, z2=0)
        self.w.sync()
        p = self.task("curve_mesh", sections=[a, b], guides=[c, d])
        self.assertFalse(p.ok.isEnabled())
        for row in (p.section_order, p.guide_order):
            row.list.setCurrentRow(1)
            # The layout may stretch the widget beyond its clickable label.
            indicator = QPoint(7, row.flip.rect().center().y())
            QTest.mouseClick(row.flip, Qt.LeftButton, pos=indicator)
            self.app.processEvents()
            self.assertTrue(row.flip.isChecked())
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["section_flips"], [b])
        self.assertEqual(p.proposed["guide_flips"], [d])
        saved = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[saved].Area, 500)
        before = self.d.state()
        p = self.edit(saved)
        p.section_order.list.setCurrentRow(1)
        self.assertTrue(p.section_order.flip.isChecked())
        p.set_value("auto_orient", True)
        self.assertNotIn("guide_flips", p.proposed)
        p.set_value("mesh_method", "Through crossings")
        self.assertTrue(p.change, p.feedback.text())
        self.assertTrue(p.mesh_hint.isVisible())
        self.assertFalse(p.guide_order.control.isVisible())
        self.click(p.cancel)
        self.assertEqual(before, self.d.state())
        roundtrip(self.d)

    def test_sweep_point_origin_and_shift(self):
        g = self.d.create("curve_line", "Rail", z2=30)
        r = self.d.create("curve_circle", "Ring", x=5, y=8, radius=2)
        anchor = self.d.add("point", "Corner", xyz=(2, 4, 10))
        self.w.sync()
        p = self.task(
            "swept", guides=[g], sections=[r], placement="On guide", anchor="Datum", output="Solid"
        )
        self.assertFalse(p.ok.isEnabled())
        self.w.select(anchor)
        self.assertEqual(p.value("position"), anchor)
        self.assertTrue(p.change, p.feedback.text())
        p.dimensions.boxes["x"][1].setText("Shift = 3 mm")
        self.assertTrue(p.change, p.feedback.text())
        uid = self.ok(p)
        box = bounds(self.d.active.shapes[uid])
        self.assertAlmostEqual(box.XMin, 4)
        self.assertAlmostEqual(box.YMin, 2)
        p = self.edit(uid)
        self.assertEqual(p.value("x"), "Shift")
        p.set_value("anchor", "At percent")
        self.assertNotIn("position", p.proposed)
        self.assertIn("parameter", p.dimensions.segments)
        p.dimensions.boxes["parameter"][1].setText("25")
        self.assertTrue(p.change, p.feedback.text())
        self.ok(p)
        self.assertAlmostEqual(bounds(self.d.active.shapes[uid]).YMin, -4)
        roundtrip(self.d)
