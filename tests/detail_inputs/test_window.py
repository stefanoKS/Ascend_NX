"""Actual shared-window form feature controls, commands, picks and expression edits."""

from math import pi
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import index
from core.frames import ABS, along
from ui.window import Window
from verification.actions import roundtrip, undo_redo
from .test_options import inside


class FormWindow(unittest.TestCase):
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
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def block(self):
        return self.d.create("block", "Stock", x=-30, y=-20, length=60, width=40, height=15)

    def start(self, key, selected, **kw):
        w = self.w
        w.sync()
        w.select(selected)
        w.command(key)
        self.app.processEvents()
        p = w.editor
        self.assertIsNotNone(p, w.prompt.text())
        for k, v in kw.items():
            self.assertTrue(p.set_value(k, v), k)
        self.app.processEvents()
        return p

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def done(self, p):
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def args(self, uid):
        return index(self.d.design[self.d.target]["features"])[uid]["args"]

    def type_dim(self, p, key, text):
        self.assertIn(key, p.dimensions.segments, p.feedback.text())
        box = p.dimensions.boxes[key][1]
        self.assertTrue(box.isVisible())
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, text)
        self.app.processEvents()
        self.assertTrue(p.change, p.feedback.text())
        QTest.keyClick(box, Qt.Key_Return)
        self.app.processEvents()
        self.assertIs(self.w.editor, p)

    def hit(self, camera, control, point):
        v = self.w.view
        v.orient(camera)
        v.fit()
        v.repaint()
        self.app.processEvents()
        self.click(control)
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project(point).toPoint())
        self.app.processEvents()
        menu = getattr(self.w, "popup", None)
        if menu and menu.isVisible():
            first = next(a for a in menu.actions() if not a.isSeparator())
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
            self.app.processEvents()

    def test_named_slot_head_edit_cancel_reopen(self):
        d = self.d
        block = self.block()
        before = d.state()
        p = self.start("slot_cut", block, slot_type="T", length=20, width=6, depth=4, thickness=2)
        self.assertNotIn("angle", p.arguments())
        self.type_dim(p, "head_width", "HeadWidth = 12 mm")
        self.assertEqual(d.state(), before)
        self.assertNotIn("HeadWidth", d.meta["parameters"])
        uid = self.done(p)
        self.assertEqual(self.args(uid)["head_width"], "HeadWidth")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 36000 - 20 * (6 * 4 + 6 * 2), 6)
        undo_redo(d, before)
        saved = d.state()
        p = self.start("edit", uid, head_width=4)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("wider", p.feedback.text())
        p.set_value("head_width", "NewWidth = 10 mm")
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        self.assertEqual(d.state(), saved)
        self.assertNotIn("NewWidth", d.meta["parameters"])
        p = self.start("edit", uid)
        self.assertEqual(p.value("head_width"), "HeadWidth")
        self.assertEqual(p.value("slot_type"), "T")
        self.assertTrue(p.set_value("slot_type", "U"))
        self.assertTrue(p.set_value("floor_radius", "BottomR = 1 mm"))
        self.assertTrue(p.set_value("slot_limit", "Through"))
        self.assertNotIn("length", p.arguments())
        self.assertNotIn("head_width", p.arguments())
        self.assertEqual(self.done(p), uid)
        self.assertNotIn("head_width", self.args(uid))
        self.assertEqual(self.args(uid)["floor_radius"], "BottomR")
        undo_redo(d, saved)
        roundtrip(
            d,
            lambda other: self.assertAlmostEqual(
                36000 - other.active.shapes[uid].Volume, 60 * (24 - 2 * (1 - pi / 4)), 6
            ),
        )

    def test_planar_mouse_pick_and_location_change(self):
        d = self.d
        block = self.block()
        datum = d.add("point", "Center", xyz=(-4, 7, -6))
        p = self.start("pocket", block, pocket_type="Circular", diameter=8)
        self.hit(ABS, p.center_button, (12, -7, 15))
        self.assertEqual(p.value("plane"), block + ".Top", self.w.prompt.text())
        self.assertFalse(p.value("center_on_body"))
        for key, value in (("x", 12), ("y", -7)):
            self.assertAlmostEqual(float(p.value(key)), value, delta=0.15)
        self.assertNotIn("length", p.arguments())
        self.assertNotIn("direction", p.arguments())
        self.type_dim(p, "depth", "Relief = 4 mm")
        uid = self.done(p)
        self.assertFalse(inside(d.active.shapes[uid], 12, -7, 11.1))
        self.assertTrue(inside(d.active.shapes[uid], -4, 7, 11.1))
        before = d.state()
        p = self.start("edit", uid, position=datum, x=1, y=0, floor_radius=1, taper="5 deg")
        self.assertEqual(p.value("depth"), "Relief")
        self.assertEqual(uid, self.done(p))
        self.assertTrue(inside(d.active.shapes[uid], 12, -7, 11.1))
        self.assertFalse(inside(d.active.shapes[uid], -3, 7, 11.1))
        undo_redo(d, before)
        roundtrip(d)

    def test_groove_station_and_wall_picks(self):
        d = self.d
        shaft = d.create("cylinder", "Offset shaft", diameter=24, height=30, x=20)
        p = self.start("groove", shaft)
        p.set_value("axis", "ABS.Z")
        p.set_value("wall", "Internal")
        self.assertFalse(p.change)
        self.hit(along((0, 0, 0), (0, -1, 0)), p.wall_button, (20, -12, 14))
        self.assertEqual(p.value("axis"), shaft + ".Axis", self.w.prompt.text())
        self.assertEqual(p.value("wall"), "External")
        self.assertEqual(p.arguments()["wall_seed"], "Unique")
        self.hit(ABS, p.stop_button, (20, 0, 30))
        self.assertEqual(p.value("end_plane"), shaft + ".Top")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("reverse", True)
        p.set_value("groove_type", "Ball end")
        p.set_value("width", 4)
        p.set_value("depth_mode", "Root diameter")
        p.set_value("diameter", "RootD = 20 mm")
        self.assertNotIn("depth", p.arguments())
        self.type_dim(p, "start", "Margin = 5 mm")
        before = d.state()
        uid = self.done(p)
        self.assertEqual(self.args(uid)["start"], "Margin")
        self.assertTrue(inside(d.active.shapes[uid], 31, 0, 25.1))
        self.assertFalse(inside(d.active.shapes[uid], 31, 0, 23))
        undo_redo(d, before)
        roundtrip(d)

    def test_repick_after_consuming_input(self):
        d = self.d
        block = self.block()
        uid = d.create("pocket", "First", target=block, pocket_type="Circular", diameter=8)
        p = self.start("edit", uid)
        self.hit(ABS, p.center_button, (11, 5, 15))
        self.assertEqual(p.value("plane"), block + ".Top", self.w.prompt.text())
        self.assertEqual(self.done(p), uid)
        self.assertFalse(inside(d.active.shapes[uid], 11, 5, 14))
        self.assertTrue(inside(d.active.shapes[uid], 0, 0, 14))

    def test_side_picks_drive_offsets_in_view(self):
        d = self.d
        block = self.block()
        p = self.start("pocket", block, pocket_type="Circular", diameter=8, x=-10, y=8)
        self.click(p.x_button)
        p.take("ABS.XY")
        self.assertIn("perpendicular", self.w.prompt.text())
        p.take("ABS.X")
        self.assertIn("plane", self.w.prompt.text())
        self.assertEqual(p.value("x_plane"), "")
        self.click(p.x_button)
        self.hit(along((0, 0, 0), (1, 0, 0)), p.x_button, (30, 0, 8))
        self.assertEqual(p.value("x_plane"), block + ".Right", self.w.prompt.text())
        self.hit(along((0, 0, 0), (0, -1, 0)), p.y_button, (0, -20, 8))
        self.assertEqual(p.value("y_plane"), block + ".Front", self.w.prompt.text())
        self.assertNotIn("position", p.arguments())
        self.type_dim(p, "x", "Inset = -14 mm")
        a, b, *_ = p.dimensions.segments["x"]
        self.assertEqual((a, b), ((30, -12, 15), (16, -12, 15)))
        uid = self.done(p)
        self.assertTrue(inside(d.active.shapes[uid], 10, -12, 14))
        self.assertFalse(inside(d.active.shapes[uid], 16, -12, 14))
        before = d.state()
        d.revise(block, length=68)
        self.assertFalse(inside(d.active.shapes[uid], 24, -12, 14))
        self.assertTrue(inside(d.active.shapes[uid], 16, -12, 14))
        undo_redo(d, before)
        roundtrip(d)

    def test_boss_bore_depth_and_edit_legacy_profile(self):
        d = self.d
        block = self.block()
        p = self.start("boss", block, bore=3, taper=5, radius=0.5, root_radius=0.75)
        self.type_dim(p, "bore_depth", "DrillDepth = 6 mm")
        uid = self.done(p)
        self.assertFalse(inside(d.active.shapes[uid], 0, 0, 14.01))
        self.assertTrue(inside(d.active.shapes[uid], 0, 0, 13.99))
        self.assertEqual(self.args(uid)["bore_depth"], "DrillDepth")
        loop = d.create("curve_circle", "Loop", x=-12, y=4, radius=4)
        legacy = d.create("pocket", "Earlier relief", target=uid, profile=loop)
        p = self.start("edit", legacy)
        self.assertEqual(p.value("pocket_type"), "Profile")
        self.assertEqual(p.value("profile"), loop)
        self.assertNotIn("center_on_body", p.arguments())
        p.set_value("x", 2)
        self.assertEqual(self.done(p), legacy)
        self.assertFalse(inside(d.active.shapes[legacy], -6.01, 4, 14))
        self.assertTrue(inside(d.active.shapes[legacy], -5.99, 4, 14))
        roundtrip(d)
