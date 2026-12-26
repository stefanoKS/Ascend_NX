"""Offscreen views, interactive assembly handles and joint choice controls."""

import math
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from ui.window import Window
from .test_motion import pair, rig, shown


class MotionUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.a, self.b = pair(self.d)
        self.cs, self.joints = rig(self.d)
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.show()
        self.w.view.fit()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, kind, uid="", **values):
        self.w.select(uid)
        self.w.command(kind)
        self.app.processEvents()
        t = self.w.editor
        self.assertIsNotNone(t, self.w.prompt.text())
        for key, val in values.items():
            self.assertTrue(t.set_value(key, val), key)
        return t

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def test_real_drag_add_step_play_reverse_restore_and_undo(self):
        d, w = self.d, self.w
        before = dict(d.model.world)
        t = self.panel("exploded_view", self.a, name="Service")
        view = w.view
        triad = view.triad
        self.assertIsNotNone(triad)
        start = triad.grips["X"]
        end = start + triad.directions["X"] * (5 * view.scale)
        QTest.mousePress(view, Qt.LeftButton, pos=start.toPoint())
        QTest.mouseMove(view, end.toPoint())
        QTest.mouseRelease(view, Qt.LeftButton, pos=end.toPoint())
        self.assertAlmostEqual(shown(t.change.model)[self.a].o[0], 15, delta=0.25)
        self.assertEqual(shown(d.model)[self.a].o[0], 10)
        self.click(t.apply)
        t = w.editor
        self.assertEqual(t.value("previous"), "Service")
        w.select(self.b)
        t.set_value("offset", [0, 20, 0])
        self.click(t.ok)
        self.assertEqual(d.model.world, before)
        self.assertEqual(shown(d.model)[self.b].o, (40, 20, 0))
        t = self.panel("assembly_sequence")
        self.click(t.back)
        self.assertEqual(shown(t.change.model)[self.b].o, (40, 0, 0))
        self.click(t.forward)
        self.click(t.run)
        self.assertTrue(t.timer.isActive())
        self.assertEqual(t.value("step"), 0)
        t.advance()
        self.assertEqual(t.value("step"), 1)
        t.advance()
        self.assertFalse(t.timer.isActive())
        self.assertEqual(t.value("step"), 2)
        t.set_value("name", "")
        self.click(t.ok)
        self.assertEqual(shown(d.model)[self.a].o, (10, 0, 0))
        w.command("undo")
        self.assertEqual(shown(d.model)[self.b].o, (40, 20, 0))

    def test_cancel_restores_presentation_and_placement_variant(self):
        w, d = self.w, self.d
        d.parameter("Station", "length", "2 in")
        w.sync()
        before = d.state(), d.depth
        task = self.panel("exploded_view", self.a, offset=[0, 23, 0])
        self.assertEqual(shown(task.change.model)[self.a].o, (10, 23, 0))
        self.click(task.cancel)
        self.assertIsNone(w.view.triad)
        self.assertEqual((d.state(), d.depth), before)
        task = self.panel("placement_rule", self.a, offset=["Station", 5, 0], angles=[0, 0, 90])
        self.click(task.ok)
        self.assertAlmostEqual(d.active.poses[self.a].o[0], 50.8)
        self.assertAlmostEqual(d.active.poses[self.a].x[1], 1)
        self.click(self.panel("placement_rule", self.a, remove=True).ok)
        self.assertEqual(d.active.freedom[self.a], 6)

    def test_pick_gear_source_drive_rack_and_cable_with_limit(self):
        d, w = self.d, self.w
        a, b, c, f = self.cs
        j, k, rack, m = self.joints
        self.click(self.panel("joint_driver", a, value="90 deg").ok)
        t = self.panel("gear_coupler", b)
        w.select(a)
        self.assertEqual(t.value("source"), j)
        t.set_value("ratio", "1/2")
        self.click(t.ok)
        self.click(self.panel("rack_pinion", rack, source=k, radius="2 cm").ok)
        self.click(self.panel("cable_coupler", f, source=rack, ratio=2, maximum=32).ok)
        self.assertAlmostEqual(d.active.poses[f].o[2], 10 * math.pi)
        state = d.state(), d.depth
        t = self.panel("joint_driver", j, value=100)
        self.assertFalse(t.ok.isEnabled())
        self.assertIn("travel", t.feedback.text())
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), state)
        t = self.panel("gear_coupler", b)
        self.assertEqual(t.value("ratio"), "1/2")
        t.set_value("reverse", False)
        self.click(t.ok)
        self.assertAlmostEqual(d.active.motion_values[m], -10 * math.pi)

    def test_replace_step_and_delete_view(self):
        d = self.d
        self.click(self.panel("exploded_view", self.a, name="Work", offset=[5, 0, 0]).ok)
        t = self.panel("exploded_view", action="Replace")
        self.assertEqual(t.value("moving"), self.a)
        t.set_value("offset", [0, 7, 0])
        self.click(t.ok)
        self.assertEqual(shown(d.model)[self.a].o, (10, 7, 0))
        self.click(self.panel("exploded_view", action="Delete view").ok)
        self.assertEqual(shown(d.model)[self.a].o, (10, 0, 0))
