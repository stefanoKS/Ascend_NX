"""Paired scene rendering, reversible review and real Qt input events."""

from dataclasses import replace
import unittest
import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component
from core import display
from core.frames import ABS, Frame
from core.model import Document
from ui.commands.review.display_tasks import snapshot
from ui.window import Window


def pixels(img):
    return (
        np.frombuffer(img.constBits(), dtype=np.uint8).reshape(img.height(), img.width(), 4).copy()
    )


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        d = self.d = Document()
        a = d.commit(add_component(d, "Left", new_name="Blocks"))
        d.make_work_part(a)
        stock = d.create("block", "Form", length=30, width=20, height=16)
        owner = d.target
        d.make_work_part("")
        b = d.commit(add_component(d, "Right", owner, frame=Frame((42, 0, 10))))
        self.left, self.right = (k + "@" + stock for k in (a, b))
        self.w = Window(d)
        self.w.resize(1440, 900)
        self.w.show()
        self.w.view.orient(ABS)
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def session(self):
        self.w.command("immersive_review")
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        return p, p.canvas

    def click(self, b):
        self.assertTrue(b.isEnabled())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def test_stereo_pixels_picks_and_review_only_visibility(self):
        w, d = self.w, self.d
        before = d.state(), d.depth, d.active.poses.copy(), snapshot(w), set(w.scene_ids)
        p, c = self.session()
        p.spins["separation"].setValue(20)
        left, right = pixels(c.image(-1)), pixels(c.image(1))
        self.assertGreater(np.count_nonzero(left != right), 100)
        p.set_value("swap", True)
        np.testing.assert_array_equal(pixels(c.image(-1)), right)
        p.set_value("swap", False)
        # A real click on the right half projects through the right eye.
        pt = c.eye(1).project((57, 10, 26)) + QPointF(c.eye_size()[0], 0)
        QTest.mouseClick(c, Qt.LeftButton, pos=pt.toPoint())
        self.app.processEvents()
        self.assertEqual(c.selected, self.right)
        self.click(p.hide_button)
        self.assertEqual([i.uid for i in c.scene.items], [self.left])
        self.assertEqual(set(w.scene_ids), before[-1])
        self.click(p.all_button)
        self.assertEqual(len(c.scene.items), 2)
        p.set_value("selected", self.left)
        self.click(p.only_button)
        self.assertEqual({i.uid for i in c.scene.items}, {self.left})
        self.click(p.all_button)
        p.set_value("section", "X")
        self.assertEqual(c.hit(c.eye(-1).project((15, 10, 16))), self.left)
        self.assertFalse(c.hit(c.eye(-1).project((57, 10, 26))))
        p.set_value("flip", True)
        self.assertFalse(c.hit(c.eye(-1).project((15, 10, 16))))
        p.set_value("mode", "Red / cyan")
        self.assertFalse(c.grab().isNull())
        self.click(p.cancel)
        self.assertEqual(
            (d.state(), d.depth, d.active.poses.copy(), snapshot(w), set(w.scene_ids)), before
        )

    def test_drag_zoom_turntable_bookmarks_and_prior_view(self):
        w, d = self.w, self.d
        d.commit(display.named_view(d, "Square", snapshot(w)))
        w.sync()
        before = d.depth, d.state(), snapshot(w)
        p, c = self.session()
        start = c.rig.camera
        QTest.mousePress(c, Qt.LeftButton, pos=QPoint(170, 200))
        QTest.mouseMove(c, QPoint(220, 230))
        QTest.mouseRelease(c, Qt.LeftButton, pos=QPoint(220, 230))
        self.assertNotEqual(c.rig.camera, start)
        QTest.keyClick(c, Qt.Key_Up, Qt.ShiftModifier)
        self.assertNotEqual(c.rig.pan, (0, 0))
        old = c.rig.scale
        event = QWheelEvent(
            QPointF(200, 210),
            QPointF(200, 210),
            QPoint(),
            QPoint(0, 120),
            Qt.NoButton,
            Qt.NoModifier,
            Qt.ScrollUpdate,
            False,
        )
        self.app.sendEvent(c, event)
        self.assertGreater(c.rig.scale, old)
        p.set_value("section", "Screen")
        p.spins["offset"].setValue(5)
        p.set_value("name", "Detail")
        saved = replace(c.rig)
        self.click(p.store)
        p.set_value("spin", True)
        self.assertTrue(c.timer.isActive())
        QTest.qWait(110)
        self.app.processEvents()
        self.assertNotEqual(c.rig.camera, saved.camera)
        self.click(p.recall)
        self.assertFalse(c.timer.isActive())
        self.assertEqual(c.rig, saved)
        p.camera_list.setCurrentIndex(p.camera_list.findData("named:Square"))
        self.assertEqual(c.rig.camera, ABS)
        self.click(p.cancel)
        p, c = self.session()
        self.assertEqual(p.bookmarks.currentData(), "Detail")
        self.click(p.recall)
        self.assertEqual(c.rig.camera, saved.camera)
        self.assertEqual(c.section, "Screen")
        self.click(p.delete)
        self.assertFalse(p.recall.isEnabled())
        self.click(p.cancel)
        self.assertEqual((d.depth, d.state(), snapshot(w)), before)

    def test_zero_baseline_mode_switch_and_resize(self):
        p, c = self.session()
        p.spins["separation"].setValue(0)
        np.testing.assert_array_equal(pixels(c.image(-1)), pixels(c.image(1)))
        before = replace(c.rig)
        p.set_value("mode", "Single eye")
        p.set_value("mode", "Side by side")
        self.assertAlmostEqual(c.rig.scale, before.scale)
        self.w.resize(1170, 802)
        self.app.processEvents()
        self.assertEqual(c.size(), self.w.view.size())
        self.assertFalse(c.grab().isNull())
