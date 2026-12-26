"""Use the production task panels, actual sketch handoff, mouse selection and inline edits."""

from math import pi
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from core.design import index
from core.frames import ABS
from ui.window import Window


class SweepUI(unittest.TestCase):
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

    def click(self, item):
        self.assertTrue(item.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(item, Qt.LeftButton)
        self.app.processEvents()

    def task(self, command, **fields):
        self.w.command(command)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for key, value in fields.items():
            self.assertTrue(p.set_value(key, value), key)
        return p

    def ok(self, p):
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def button(self, p, text):
        return next(b for b in p.findChildren(QPushButton) if b.text().lower() == text.lower())

    def test_tube_nested_guide_cancel_edit_dimensions_and_undo(self):
        d = self.d
        before = d.state(), d.depth
        p = self.task("tube", size_by="Wall", diameter=10, wall="Skin = 1 mm")
        self.click(p.begin_section)
        self.click(self.w.editor.cancel)
        self.assertIs(self.w.editor, p)
        self.assertEqual(p.value("wall"), "Skin = 1 mm")
        self.click(p.begin_section)
        self.w.editor.set_element("line", x=0, y=0, x2=50, y2=0)
        self.click(self.w.editor.ok)
        self.assertIs(self.w.editor, p)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.nested["id"], p.value("guide"))
        self.assertTrue({"wall", "diameter"} <= self.w.view.dimensions.segments.keys())
        self.w.view.dimensions.boxes["diameter"][1].setText("12 mm")
        self.assertEqual(p.value("diameter"), "12 mm")
        self.assertEqual(before, (d.state(), d.depth))
        uid = self.ok(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 550 * pi)
        self.assertEqual(d.depth, before[1] + 1)
        self.w.command("undo")
        self.assertEqual(before, (d.state(), d.depth))
        self.w.command("redo")
        self.w.select(uid)
        edit = self.task("edit")
        self.assertEqual(edit.value("wall"), "Skin")
        edit.set_value("path_end", 0)
        self.assertFalse(edit.ok.isEnabled())
        edit.set_value("path_end", 50)
        self.assertAlmostEqual(edit.change.model.parts[d.target].shapes[uid].Volume, 275 * pi)
        self.click(edit.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 550 * pi)

    def test_sweep_nested_profile_and_named_rotation(self):
        d = self.d
        g = d.create("curve_line", "Rail", z2=80)
        self.w.sync()
        self.w.select(g)
        before = d.state(), d.depth
        p = self.task("sweep", placement="On guide", twist="Clock = 90 deg")
        self.click(p.begin_section)
        self.w.editor.set_element("rectangle", x=-5, y=-2, width=10, height=4)
        self.click(self.w.editor.ok)
        self.assertEqual(p.value("guide"), g)
        self.assertEqual(p.value("twist"), "Clock = 90 deg")
        self.assertEqual((d.state(), d.depth), before)
        uid = self.ok(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 3200, delta=0.002)
        self.w.select(uid)
        e = self.task("edit")
        self.assertEqual(e.value("twist"), "Clock")
        e.set_value("twist", 0)
        e.set_value("orientation", "Fixed up")
        e.set_value("axis", "ABS.Z")
        self.assertFalse(e.ok.isEnabled())
        e.set_value("axis", "ABS.Y")
        self.ok(e)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 3200)
        self.w.select(uid)
        edit = self.task("edit")
        self.assertEqual(edit.value("orientation"), "Fixed up")
        self.assertEqual(edit.value("axis"), "ABS.Y")

    def test_swept_ordered_sections_rails_and_law_diagnostics(self):
        d = self.d
        g = d.create("curve_line", "Rail", z2=80)
        h = d.create("curve_line", "Side", x=10, x2=20, z2=80)
        r = d.create("curve_circle", "Ring", radius=5)
        self.w.sync()
        self.w.select(r)
        p = self.task("swept", placement="On guide", output="Solid")
        self.assertEqual(p.value("sections"), [r])
        self.assertEqual(p.value("guides"), [])
        self.click(self.button(p, "Pick guides"))
        self.w.select(g)
        self.w.select(h)
        self.assertEqual(p.value("guides"), [g, h])
        p.set_value("scale_by_guide", True)
        self.assertTrue(p.change, p.feedback.text())
        p.set_value("law_points", "40, 1.2, 30\n20, 1, 0")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("increasing", p.feedback.text())
        p.set_value("law_points", "")
        self.assertIn("2 guides", p.feedback.text())
        uid = self.ok(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, pi * 80 * 175 / 3, delta=0.001)
        self.w.select(uid)
        edit = self.task("edit")
        self.assertEqual(edit.value("guides"), [g, h])
        self.assertTrue(edit.value("scale_by_guide"))
        self.assertTrue(edit.change, edit.feedback.text())

    def test_ordered_nested_section_for_loft_and_swept(self):
        d = self.d
        g = d.create("curve_line", "Guide", z2=20)
        r = d.create("curve_circle", "Bottom", radius=3, z=20)
        self.w.sync()
        self.w.select(r)
        before = d.state(), d.depth
        p = self.task("through_curves", output="Solid")
        self.click(p.begin_section)
        self.w.editor.set_element("circle", x=0, y=0, diameter=4)
        self.click(self.w.editor.ok)
        self.assertEqual(p.value("sections"), [r, p.nested["id"]])
        uid = self.ok(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 20 * 19 * pi / 3)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth), before)
        self.w.select(r)
        p = self.task("swept", placement="On guide", guides=[g], output="Solid")
        self.click(p.begin_section)
        self.w.editor.set_element("circle", x=0, y=0, diameter=4)
        self.click(self.w.editor.ok)
        self.assertEqual(p.value("sections"), [r, p.nested["id"]])
        p.set_value("stations", "0, 100")
        uid = self.ok(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 20 * 19 * pi / 3)

    def test_real_edge_pick_and_variational_bore(self):
        d = self.d
        b = d.create("block", "Blank", length=30, width=20, height=10)
        self.w.sync()
        v = self.w.view
        v.orient(ABS)
        self.app.processEvents()
        p = self.task("tube", size_by="Wall", wall=1)
        self.click(p.pick_guide)
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project((15, 0, 10)).toPoint())
        self.app.processEvents()
        menu = getattr(self.w, "popup", None)
        if menu and menu.isVisible():
            first = next(a for a in menu.actions() if not a.isSeparator())
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
            self.app.processEvents()
        self.assertEqual(p.value("guide"), b, self.w.prompt.text())
        self.assertEqual(len(p.value("guide_edges")), 1)
        uid = self.ok(p)
        self.assertIn("guide_refs", index(d.design[d.target]["features"])[uid]["args"])
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 330 * pi)
        d.revise(b, length=40, height=14)
        self.w.sync()
        self.w.select(uid)
        edit = self.task("edit")
        self.assertTrue(edit.change, edit.feedback.text())
        self.click(edit.cancel)
        g = d.create("curve_line", "Axis", x=15, x2=15, y=10, y2=10, z2=14)
        self.w.sync()
        self.w.select(g)
        p = self.task(
            "variational_sweep",
            boolean="Subtract",
            target=b,
            diameter=4,
            mid_diameter=4,
            end_diameter=4,
        )
        self.assertTrue(
            {"diameter", "mid_diameter", "end_diameter"} <= v.dimensions.segments.keys()
        )
        uid = self.ok(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 40 * 20 * 14 - 56 * pi)
