"""Normal command routing, real face picks, edit and transaction boundaries."""

from math import dist, pi
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import index
from core.dimension_set import DimensionSet
from core.frames import ABS, along
from ui.window import Window
from verification.actions import roundtrip, undo_redo
from .test_kernel import plates


class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.resize(1500, 940)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def stock(self):
        return self.d.create("block", "Stock", length=60, width=40, height=16)

    def start(self, selected, cmd="hole", **values):
        self.w.sync()
        self.w.select(selected)
        self.w.command(cmd)
        self.app.processEvents()
        p = self.w.editor
        self.assertTrue(p, self.w.prompt.text())
        self.fill(p, **values)
        return p

    def fill(self, p, **values):
        for k, v in values.items():
            self.assertTrue(p.set_value(k, v), k)
        self.app.processEvents()

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def commit(self, p):
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def hit(self, xyz):
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project(xyz).toPoint())
        self.app.processEvents()
        menu = getattr(self.w, "popup", None)
        if menu and menu.isVisible():
            first = next(a for a in menu.actions() if not a.isSeparator())
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
            self.app.processEvents()

    def field(self, p, key, text):
        self.assertIn(key, p.dimensions.segments, p.feedback.text())
        field = p.dimensions.boxes[key][1]
        self.assertTrue(field.isVisible(), key)
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, text)
        self.app.processEvents()
        self.assertTrue(p.change, p.feedback.text())
        QTest.keyClick(field, Qt.Key_Return)
        self.app.processEvents()
        self.assertIs(self.w.editor, p)

    def args(self, uid):
        return index(self.d.design[self.d.target]["features"])[uid]["args"]

    def test_stepped_chamfers_live_fields_and_multi_edit(self):
        d = self.d
        b = self.stock()
        before = d.state()
        p = self.start(
            b,
            style="Stepped",
            diameter=6,
            rim_chamfers=True,
            start_chamfer=0.5,
            neck_chamfer=0.5,
            end_chamfer=0.5,
        )
        self.field(p, "step_diameter", "StepD = 12 mm")
        self.field(p, "step_depth", "Land = 3 mm")
        self.assertEqual(d.state(), before)
        u = self.commit(p)
        self.assertEqual(self.args(u)["step_depth"], "Land")
        undo_redo(d, before)
        staged = DimensionSet(d, [u])
        self.assertIn((u, "head_depth"), staged.entries)
        self.assertIn((u, "step_diameter"), staged.entries)
        self.assertNotIn((u, "angle"), staged.entries)
        saved = d.state()
        p = self.start(u, "edit", step_diameter=18)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("between", p.feedback.text())
        p.set_value("step_diameter", "OtherD = 13 mm")
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        self.assertEqual(d.state(), saved)
        self.assertNotIn("OtherD", d.meta["parameters"])
        roundtrip(d)

    def test_side_reference_offset_pick_and_relocate_consumed_input(self):
        d = self.d
        b = self.stock()
        p = self.start(b, diameter=6, x=-12, y=10)
        v = self.w.view
        v.orient(ABS)
        self.click(p.pick_planes["x_plane"])
        self.hit((30, 20, 16))
        self.assertEqual(p.value("x_plane"), "")
        self.assertIn("perpendicular", self.w.prompt.text())
        v.orient(along((0, 0, 0), (1, 0, 0)))
        self.hit((60, 20, 8))
        self.assertEqual(p.value("x_plane"), b + ".Right", self.w.prompt.text())
        v.orient(along((0, 0, 0), (0, -1, 0)))
        self.click(p.pick_planes["y_plane"])
        self.hit((20, 0, 8))
        self.assertEqual(p.value("y_plane"), b + ".Front", self.w.prompt.text())
        self.field(p, "x", "Margin = -15 mm")
        u = self.commit(p)
        self.assertEqual(d.active.anchors[u + ".Axis"].o, (45, 10, 16))
        p = self.start(u, "edit")
        v.orient(ABS)
        self.click(p.center_button)
        self.hit((22, 28, 16))
        self.assertTrue(p.change, p.feedback.text())
        self.assertFalse(p.value("x_plane") or p.value("y_plane"))
        self.assertEqual(self.commit(p), u)
        self.assertLess(dist(d.active.anchors[u + ".Axis"].o, (22, 28, 16)), 0.15)

    def test_drill_taper_hidden_fields_and_plane_stations(self):
        d = self.d
        b = self.stock()
        start = d.add("plane", "Level", mode="offset", distance=17, plane="ABS.XY")
        seat = d.add("plane", "Seat", mode="offset", distance=13, plane="ABS.XY")
        p = self.start(
            b,
            drill_size="1/4 in",
            style="Tapered",
            through=False,
            depth=10,
            advanced_hole=True,
            start_mode="Selected plane",
            start_plane=start,
        )
        self.assertNotIn("diameter", p.arguments())
        self.assertNotIn("head_depth", p.arguments())
        self.assertNotIn("diameter", p.dimensions.segments)
        self.field(p, "taper", "Slope = 4 deg")
        u = self.commit(p)
        self.assertEqual(self.args(u)["taper"], "Slope")
        p = self.start(
            u,
            "edit",
            style="Counterbore",
            head_limit="Offset from plane",
            head_plane=seat,
            head_offset=1,
            head_diameter=12,
        )
        self.assertEqual(p.value("drill_size"), "1/4 in")
        self.assertNotIn("taper", p.arguments())
        self.assertNotIn("head_depth", p.arguments())
        self.assertEqual(self.commit(p), u)
        self.assertAlmostEqual(38400 - d.active.shapes[u].Volume, pi * (4 * 6**2 + 5 * 3.175**2), 5)
        roundtrip(d)

    def test_picked_stack_and_duplicate_selection_live_change(self):
        d = self.d
        top, mid, base = plates(d)
        before = d.state()
        p = self.start(top, series="Series", entry_diameter=10, middle_diameter=8, diameter=6)
        self.assertFalse(p.ok.isEnabled())
        self.w.view.orient(along((0, 0, 0), (0, -1, 0)))
        self.click(p.stack_button)
        self.hit((24, 0, 17))
        self.assertEqual(p.value("targets"), [mid], self.w.prompt.text())
        self.hit((25, 0, 17))
        self.assertEqual(p.value("targets"), [mid])
        self.hit((24, 0, 6))
        self.assertEqual(p.value("targets"), [mid, base], self.w.prompt.text())
        self.click(p.stack_button)
        self.assertIn("3 solids", p.feedback.text())
        self.assertEqual(len(p.change.model.parts[d.target].shapes[p.change.uid].Solids), 3)
        self.field(p, "middle_diameter", "GuideD = 8 mm")
        self.assertEqual(before, d.state())
        u = self.commit(p)
        self.assertAlmostEqual(
            d.active.shapes[u].Volume, 62400 - pi * (25 * 8 + 16 * 6 + 9 * 12), 5
        )
        undo_redo(d, before)
        p = self.start(u, "edit")
        self.assertEqual(p.value("targets"), [mid, base])
        self.assertEqual(p.value("middle_diameter"), "GuideD")
        self.fill(p, targets=[base, mid])
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Order", p.feedback.text())
        self.click(p.cancel)
        roundtrip(d)

    def test_thread_controls_depth_and_full_wall_switch(self):
        d = self.d
        b = self.stock()
        before = d.state()
        p = self.start(
            b,
            "threaded_hole",
            representation="Symbolic",
            through=False,
            thread_span="Turns",
            pitch=1,
            starts=2,
            turns=3,
            depth_from_thread=True,
            pitch_multiplier=2,
        )
        self.assertNotIn("depth", p.arguments())
        self.assertNotIn("length", p.arguments())
        self.field(p, "turns", "Revs = 2")
        u = self.commit(p)
        self.assertEqual(len(d.active.decorations[u].Edges), 2)
        self.assertAlmostEqual(38400 - d.active.shapes[u].Volume, 6 * pi * 16, 5)
        undo_redo(d, before)
        p = self.start(u, "edit", thread_span="Full wall", depth=10)
        self.assertNotIn("turns", p.arguments())
        self.assertNotIn("pitch_multiplier", p.arguments())
        self.assertNotIn("depth_from_thread", p.arguments())
        self.commit(p)
        self.assertAlmostEqual(38400 - d.active.shapes[u].Volume, 10 * pi * 16, 5)
        roundtrip(d)
