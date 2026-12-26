"""Offscreen Qt workflows using the real feature panels and viewport input."""

import unittest

from FreeCAD import Vector
import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from core.cad_values import bounds
from core.design import packed_shape
from core.frames import ABS, along
from ui.window import Window


class SurfaceUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.resize(1440, 900)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def button(self, p, name):
        return next(b for b in p.findChildren(QPushButton) if b.text() == name)

    def hit(self, pos):
        view = self.w.view
        QTest.mouseClick(view, Qt.LeftButton, pos=view.project(pos).toPoint())
        self.app.processEvents()
        popup = getattr(self.w, "popup", None)
        if popup and popup.isVisible():
            action = next(a for a in popup.actions() if not a.isSeparator())
            QTest.mouseClick(popup, Qt.LeftButton, pos=popup.actionGeometry(action).center())
            self.app.processEvents()

    def add(self, shape):
        return self.d.create("imported", "Sheet " + str(self.d.depth), brep=packed_shape(shape))

    def task(self, op, selection, **fields):
        self.w.sync()
        self.w.view.orient(ABS)
        self.w.select(selection)
        self.w.command(op)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for k, value in fields.items():
            self.assertTrue(p.set_value(k, value), k)
        return p

    def ok(self, p):
        self.assertIsNotNone(p.change, p.feedback.text())
        result = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return result

    def test_combine_regions_actual_picks_edit_and_cancel(self):
        a = self.add(Part.makePlane(10, 10))
        b = self.add(Part.makePlane(10, 10, Vector(5, 10, -5), Vector(1, 0, 0)))
        before = self.d.state(), self.d.depth
        p = self.task("combine_sheets", a)
        self.click(self.button(p, "Pick tools"))
        self.w.select(b)
        self.assertEqual(p.value("tools"), [a, b])
        self.click(p.pick_regions)
        self.hit((2, 5, 0))
        self.assertEqual(len(p.value("regions")), 1, self.w.prompt.text())
        self.assertFalse(p.ok.isEnabled())
        self.w.view.orient(along((0, 0, 0), (1, 0, 0)))
        self.app.processEvents()
        self.click(p.pick_regions)
        self.hit((5, 5, 3))
        self.assertEqual(len(p.value("regions")), 2, self.w.prompt.text())
        self.assertIn("6 free edges", p.feedback.text())
        self.assertEqual((self.d.state(), self.d.depth), before)
        result = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[result].Area, 100)
        e = self.task("edit", result)
        self.assertEqual(len(e.value("regions")), 2)
        self.click(self.button(e, "Clear"))
        self.assertFalse(e.ok.isEnabled())
        self.click(e.pick_regions)
        self.hit((7, 5, 0))
        self.assertEqual(len(e.value("regions")), 1)
        self.click(e.cancel)
        self.assertEqual(set(self.d.active.outputs), {result})
        self.w.command("undo")
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_trim_more_cutters_pick_and_native_edit(self):
        a = self.add(Part.makePlane(10, 10))
        b = self.d.create("curve_line", "Left", x=3, x2=3, y2=10, z2=0)
        c = self.d.create("curve_line", "Right", x=7, x2=7, y2=10, z2=0)
        p = self.task("trim_sheet", a, tool=b)
        self.click(self.button(p, "Pick more cutters"))
        self.w.select(c)
        self.assertEqual(p.value("tools"), [c])
        self.click(p.pick_regions)
        self.hit((5, 5, 0))
        self.assertEqual(len(p.value("regions")), 1)
        p.set_value("action", "Discard")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("separate", True)
        p.set_value("retain_tool", True)
        result = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[result].Area, 60)
        self.assertEqual(set(self.d.active.outputs), {b, c, result})
        e = self.task("edit", result)
        self.assertEqual(e.value("tools"), [c])
        self.assertEqual(e.value("action"), "Discard")
        e.set_value("action", "Keep")
        self.ok(e)
        self.assertAlmostEqual(self.d.active.shapes[result].Area, 40)

    def test_midwall_methods_named_percent_and_offset(self):
        b = self.d.create("block", "Wall", length=30, width=20, height=8)
        p = self.task("mid_surface", b, method="Automatic", ratio="Bias = 25")
        uid = self.ok(p)
        self.assertAlmostEqual(bounds(self.d.active.shapes[uid]).ZMin, 6)
        e = self.task("edit", uid)
        self.assertEqual(e.value("ratio"), "Bias")
        self.assertEqual(e.value("method"), "Automatic")
        e.set_value("ratio", 100)
        self.assertFalse(e.ok.isEnabled())
        e.set_value("ratio", 50)
        e.set_value("method", "From face")
        e.set_value("thickness", "Gauge = 4 mm")
        e.set_value("reverse", True)
        self.ok(e)
        self.assertAlmostEqual(bounds(self.d.active.shapes[uid]).ZMin, 10)

    def test_signed_trim_click_edge_and_extension_inline(self):
        a = self.add(Part.makePlane(10, 10))
        p = self.task("trim_extend", a, mode="By distance", distance=-2)
        self.click(self.button(p, "Pick edges"))
        self.hit((10, 5, 0))
        self.assertEqual(p.value("edges"), [["U max"]])
        self.assertIn("distance", self.w.view.dimensions.segments)
        self.w.view.dimensions.boxes["distance"][1].setText("Shift = -3 mm")
        result = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[result].Area, 70)
        edit = self.task("edit", result)
        self.assertEqual(edit.value("distance"), "Shift")
        self.click(edit.cancel)
        e = self.task(
            "extend_sheet", result, edges=[["U max"]], extension_output="Strip only", distance=2
        )
        self.assertTrue(e.change, e.feedback.text())
        self.assertIn("distance", self.w.view.dimensions.segments)
        self.w.view.dimensions.boxes["distance"][1].setText("4")
        strip = self.ok(e)
        self.assertAlmostEqual(self.d.active.shapes[strip].Area, 40)
        self.assertIn(result, self.d.active.outputs)
        p = self.task(
            "extend_surface", a, edges=[["U max"]], extension_output="Strip only", distance=2
        )
        strip = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[strip].Area, 20)

    def test_match_sew_and_tolerance_feedback(self):
        a = self.add(Part.makePlane(10, 10))
        b = self.add(Part.makePlane(10, 10, Vector(12, 0, 0)))
        p = self.task("match_edge", a, tool=b, edges=[["U max"], ["U min"]], limit_movement=True)
        p.set_value("max_extension", 1)
        self.assertFalse(p.ok.isEnabled())
        p.set_value("max_extension", 3)
        p.set_value("continuity", "G2")
        p.set_value("combine", True)
        self.assertIn("tangent error", p.feedback.text())
        matched = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[matched].Area, 220)
        c = self.add(Part.makePlane(10, 10, Vector(22.005, 0, 0)))
        p = self.task(
            "sew",
            matched,
            tools=[matched, c],
            output="Automatic",
            repair_gaps=True,
            tolerance="0.001 mm",
        )
        self.assertFalse(p.ok.isEnabled())
        p.set_value("tolerance", "Gap = 0.01 mm")
        self.assertTrue(p.change, p.feedback.text())
        result = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[result].Area, 320.05, 5)
        e = self.task("edit", result)
        self.assertEqual(e.value("output"), "Automatic")
        self.assertEqual(e.value("tolerance"), "Gap")
        self.assertTrue(e.value("repair_gaps"))
