"""Direct-manipulation regression tests for Dynamic CSYS and WCS."""

import math
import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS, ZERO
from core.model import Document
from ui.view import VIEWS
from ui.window import Window

LEFT = Qt.MouseButton.LeftButton


class DynamicCSYS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.v = self.w.view
        self.w.show()
        self.pump()

    def pump(self):
        self.app.processEvents()
        self.v.grab()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def start(self, kind="csys"):
        self.w.sync()
        self.w.command(kind)
        self.e = self.w.editor
        self.panel = self.e.placement
        self.pump()
        self.assertTrue(self.panel.automatic.isChecked())
        self.assertEqual(set(self.v.triad.grips), {"origin", "X", "Y", "Z", "rX", "rY", "rZ"})

    def press(self, key):
        pos = self.v.triad.grips[key].toPoint()
        self.assertEqual(self.v.triad.hit(QPointF(pos)), key)
        QTest.mousePress(self.v, LEFT, pos=pos)
        return pos

    def drag(self, key, delta):
        p = self.press(key)
        QTest.mouseMove(self.v, p + delta)
        QTest.mouseRelease(self.v, LEFT, pos=p + delta)
        self.pump()
        self.assertTrue(self.e.ok.isEnabled(), self.e.feedback.text())

    def number(self, key, *values):
        pos = self.press(key)
        QTest.mouseRelease(self.v, LEFT, pos=pos)
        self.pump()
        for edit, value in zip(self.panel.edits, values):
            edit.setText(value)
        self.pump()

    def preview(self):
        return self.v.result.frames[self.e.change.uid]

    def near(self, a, b, eps=1e-8):
        self.assertLess(math.dist(a, b), eps)

    def test_all_seven_targets_remain_separate_in_standard_views(self):
        self.start()
        for camera in VIEWS.values():
            self.v.orient(camera)
            self.pump()
            for key, pt in self.v.triad.grips.items():
                self.assertEqual(self.v.triad.hit(pt), key)
                self.assertTrue(self.v.rect().contains(pt.toPoint()))
        self.panel.automatic.click()
        self.pump()
        self.assertIsNone(self.v.triad)
        self.assertIsNotNone(self.v.handle)
        self.panel.automatic.click()
        self.pump()
        self.assertEqual(len(self.v.triad.grips), 7)
        self.w.cancel()
        self.assertIsNone(self.v.triad)

    def test_linear_drags_constrain_to_each_local_axis(self):
        self.start()
        self.v.scale = 6
        self.pump()
        for index, key in enumerate("XYZ"):
            unit = list(ZERO)
            unit[index] = 1
            delta = self.v.project(tuple(10 * x for x in unit)) - self.v.project(ZERO)
            self.drag(key, delta.toPoint())
            out = self.preview().o
            self.assertAlmostEqual(out[index], 10, delta=0.2)
            self.near(out, [out[index] * x for x in unit])
            self.panel.reset.click()
            self.pump()
            self.assertEqual(self.preview(), ABS)
        self.assertEqual(self.d.depth, 0)

    def test_rotation_drag_quarter_turn_all_axes(self):
        self.start()
        for key, cam, component, expected in [
            ("rX", "Right", "y", (0, 0, 1)),
            ("rY", "Front", "x", (0, 0, -1)),
            ("rZ", "Top", "x", (0, 1, 0)),
        ]:
            self.v.orient(VIEWS[cam])
            self.pump()
            radial = self.v.triad.grips[key] - self.v.triad.center
            sign = -1 if key == "rY" else 1
            delta = QPointF(sign * radial.y(), -sign * radial.x()) - radial
            self.drag(key, delta.toPoint())
            self.near(getattr(self.preview(), component), expected, 0.018)
            self.near(self.preview().o, ZERO)
            self.panel.reset.click()
            self.pump()

    def test_center_free_drag_and_exact_point_snap(self):
        target = self.d.add("point", "Station", xyz=(14, 8, 37))
        self.start()
        self.v.orient(ABS)
        self.v.scale = 6
        self.pump()
        self.drag("origin", QPoint(18, -30))
        self.near(self.preview().o, (3, 5, 0))
        self.drag("origin", QPoint(65, -18))
        self.near(self.preview().o, self.d.ref(target).o)
        self.panel.back.click()
        self.near(self.preview().o, (3, 5, 0))
        self.panel.snap.setChecked(False)
        self.pump()
        self.drag("origin", QPoint(66, -18))
        self.near(self.preview().o, (14, 8, 0))
        self.e.cancel.click()
        self.assertEqual(list(self.d.nodes), [target])

    def test_numeric_local_placement_tab_continuity_reopen_and_undo(self):
        self.start()
        self.number("origin", "1 in", "3", "2")
        self.number("rZ", "90 deg")
        self.number("X", "7")
        f = self.preview()
        self.near(f.o, (25.4, 10, 2))
        self.near(f.x, (0, 1, 0))
        for i in (1, 2, 3, 4):
            self.w.tabs.setCurrentIndex(i)
            self.pump()
            self.assertEqual(self.preview(), f)
            self.assertEqual(len(self.v.triad.grips), 7)
        self.assertFalse(self.d.nodes)
        self.e.ok.click()
        uid = self.v.selected
        self.assertEqual(self.d.depth, 1)
        self.d.undo()
        self.assertFalse(self.d.nodes)
        self.d.redo()
        self.assertEqual(self.d.ref(uid), f)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dynamic.FCStd"
            self.d.save(path)
            d = Document.open(path)
            try:
                self.assertEqual(d.ref(uid), f)
                self.near(d.ref(uid + ".X").z, (0, 1, 0))
            finally:
                d.close()

    def test_existing_parent_driven_frame_and_apply_cancel(self):
        d = self.d
        parent = d.add("csys", "Parent", offset=(20, 0, 0), angles=(0, 0, 90))
        child = d.add("csys", "Child", parent=parent, offset=(0, 0, 1))
        pt = d.add("point", "Point", parent=child, xyz=(1, 0, 0))
        self.w.sync()
        self.w.select(child)
        self.start("edit")
        self.number("X", "6")
        self.near(self.v.result.frames[pt].o, (20, 7, 1))
        self.near(d.ref(pt).o, (20, 1, 1))
        depth = d.depth
        self.e.apply.click()
        self.pump()
        self.assertEqual(d.depth, depth + 1)
        self.number("rX", "30")
        self.e.cancel.click()
        self.near(d.ref(child).z, (0, 0, 1))
        d.edit(parent, offset=(100, 1, 0))
        self.near(d.ref(pt).o, (100, 8, 1))

    def test_wcs_precision_and_invalid_input(self):
        d = self.d
        p = d.add("point", "Fixed", xyz=(12, 5, 9))
        state, depth = d.state(), d.depth
        self.start("wcs")
        self.number("rZ", "2 mm")
        self.assertFalse(self.e.ok.isEnabled())
        self.assertEqual(self.d.wcs, ABS)
        self.panel.edits[0].setText("-90 deg")
        self.pump()
        self.number("Y", "1 in")
        self.near(self.v.wcs.o, (25.4, 0, 0))
        self.assertEqual(d.wcs, ABS)
        self.e.ok.click()
        self.near(d.wcs.o, (25.4, 0, 0))
        self.near(d.wcs.x, (0, -1, 0))
        self.assertEqual(d.ref(p).o, (12, 5, 9))
        self.assertEqual((d.state(), d.depth), (state, depth))
