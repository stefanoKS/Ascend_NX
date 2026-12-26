"""Drive edge picks, loop selection, reusable formulas and edits with actual Qt controls."""

from math import pi
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from core.design import index
from core.frames import ABS
from ui.window import Window


class EdgeUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.block = self.d.create("block", "Stock", length=30, width=20, height=10)
        self.w.sync()
        self.w.resize(1440, 900)
        self.w.show()
        self.w.view.orient(ABS)
        self.app.processEvents()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def point(self, xyz):
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project(xyz).toPoint())
        self.app.processEvents()
        menu = getattr(self.w, "popup", None)
        if menu and menu.isVisible():
            first = next(a for a in menu.actions() if not a.isSeparator())
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
            self.app.processEvents()

    def task(self, cmd, key):
        self.w.select(key)
        self.w.command(cmd)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        return p

    def commit(self, p):
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def test_in_view_edge_pick_variable_law_and_named_stops(self):
        d = self.d
        before = d.state(), d.depth
        p = self.task("fillet", self.block)
        self.click(next(b for b in p.findChildren(QPushButton) if b.text() == "Pick edges"))
        self.point((15, 0, 10))
        self.assertEqual(len(p.value("edges")), 1)
        p.set_value("radius", 1)
        p.set_value("blend_type", "Variable")
        p.set_value("end_radius", "Rend = 3 mm")
        p.set_value("interpolation", "Linear")
        p.set_value("stop_short", True)
        p.set_value("start_stop", "2 mm")
        p.set_value("end_stop", "3 mm")
        self.assertTrue(p.change, p.feedback.text())
        self.assertTrue(
            {"end_radius", "start_stop", "end_stop"} <= self.w.view.dimensions.segments.keys()
        )
        self.w.view.dimensions.boxes["start_stop"][1].setText("4 mm")
        self.assertEqual(p.value("start_stop"), "4 mm")
        self.assertEqual((d.state(), d.depth), before)
        uid = self.commit(p)
        expected = 6000 - 23 * (1 - pi / 4) * 13 / 3
        self.assertAlmostEqual(d.active.shapes[uid].Volume, expected, 6)
        edit = self.task("edit", uid)
        self.assertEqual(edit.value("end_radius"), "Rend")
        self.assertTrue(edit.value("stop_short"))
        edit.set_value("end_stop", "27 mm")
        self.assertFalse(edit.ok.isEnabled())
        edit.set_value("end_stop", 4)
        self.assertTrue(edit.change, edit.feedback.text())
        self.click(edit.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, expected, 6)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth), before)

    def test_perimeter_chamfer_and_edit_after_parent_change(self):
        p = self.task("chamfer", self.block)
        self.click(p.pick_loop)
        self.point((14, 11, 10))
        self.assertEqual(len(p.value("edges")), 4)
        p.set_value("chamfer_type", "Two distances")
        p.set_value("distance", 2)
        p.set_value("distance2", 3)
        self.assertIn("distance2", self.w.view.dimensions.segments)
        uid = self.commit(p)
        records = index(self.d.design[self.d.target]["features"])
        self.assertEqual(len(records[uid]["args"]["edge_refs"]), 4)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 5716)
        self.d.revise(self.block, height=14)
        self.w.sync()
        edit = self.task("edit", uid)
        edit.set_value("chamfer_type", "Distance and angle")
        edit.set_value("angle", "45 deg")
        self.assertFalse(edit.form.isRowVisible(edit.fields["distance2"]))
        self.assertIn("angle", self.w.view.dimensions.segments)
        self.assertEqual(self.commit(edit), uid)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 8400 - (200 - 4 * 8 / 3))

    def test_preselected_edge_rule_and_shared_face_blend(self):
        stock = self.d.active.shapes[self.block]
        i = next(i for i, e in enumerate(stock.Edges, 1) if abs(e.Length - 10) < 1e-7)
        p = self.task("fillet", f"{self.block}:Edge{i}")
        self.assertEqual(len(p.value("edges")), 1)
        p.edge_rule.setCurrentIndex(p.edge_rule.findData("Connected"))
        p.set_value("radius", 0.7)
        uid = self.commit(p)
        edit = self.task("edit", uid)
        self.assertEqual(edit.edge_rule.currentData(), "Connected")
        self.click(edit.cancel)
        self.w.command("undo")
        f = self.task("face_blend", self.block)
        f.set_value("face", ["Top", "Right"])
        f.set_value("radius", 1)
        f.set_value("blend_type", "Variable")
        f.set_value("end_radius", 3)
        f.set_value("radius_points", [[50, 2]])
        self.assertTrue(f.change, f.feedback.text())
        uid = self.commit(f)
        self.assertAlmostEqual(
            self.d.active.shapes[uid].Volume, 6000 - 10 * (1 - pi / 4) * (2 + 6 + 26 / 35), 6
        )
