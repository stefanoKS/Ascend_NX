"""Exercise actual native drivers through the workbench and modeless IK command."""

from math import dist, radians
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QSignalSpy, QTest

from assembly.kinematics import tool_ik
from assembly import ur10e
from assembly.actions import add_component, constrain
from assembly.motion import drive
from core.frames import ABS, Frame
from core.rigid import compose
from ui.commands.assembly.ik_task import _angles
from .test_host import WindowCase


class IKTask(WindowCase):
    def joint(self, name, parent="", angle=0, limit=120):
        d = self.d
        if not parent:
            parent = d.commit(add_component(d, name + " base", fixed=True))
        link = d.commit(add_component(d, name))
        mate = d.commit(constrain(d, "Hinge", link, parent, name=name + " axis"))
        d.commit(drive(d, mate, value=angle, minimum=-limit, maximum=limit))
        return link

    def panel(self, selected=""):
        self.w.sync()
        self.w.select(selected)
        p = self.open("inverse_kinematics")
        self.assert_footer(p)
        return p

    def test_no_driven_link_explains_and_disables_commit(self):
        p = self.panel()
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.apply.isEnabled())
        self.assertIn("hinge", p.feedback.text().lower())
        self.assertIsNone(self.w.view.triad)
        self.click(p.cancel)

    def test_longest_terminal_preselection_and_singular_warning(self):
        short = self.joint("Rotary")
        first = self.joint("Shoulder")
        last = self.joint("Wrist", first)
        p = self.panel()
        self.assertEqual(p.value("tip"), last)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(len(p.chain.joints), 2)
        self.assertTrue(p.solution.singular)
        self.assertIn("singular", p.feedback.text().lower())
        self.assertIn("120", p._cells[0][2].text())
        p.take(first)
        self.assertEqual(p.value("tip"), last)
        p.take(short)
        self.assertEqual(p.value("tip"), short)
        self.assertFalse(p._cells[1][0].isVisible())
        self.click(p.cancel)
        p = self.panel(short)
        self.assertEqual(p.value("tip"), short)
        self.click(p.cancel)

    def test_tip_pose_limit_invalid_revert_apply_and_undo(self):
        d = self.d
        tip = self.joint("Table", angle=20, limit=45)
        p = self.panel()
        before = d.state(), d.depth, self.w.view.camera
        p.set_value("yaw", "27 deg")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertAlmostEqual(p.solution.angles[0], 27, places=3)
        self.assertEqual((d.state(), d.depth, self.w.view.camera), before)
        self.click(p.apply)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertAlmostEqual(tool_ik.inspect_chain(d, tip).angles[0], 27, places=3)
        accepted = d.state(), d.depth
        for key, bad in (("yaw", "75"), ("yaw", "2 mm"), ("x", "10000")):
            p.set_value(key, bad)
            self.assertFalse(p.apply.isEnabled())
            self.assertFalse(p.ok.isEnabled())
            self.assertIsNone(p.change)
            self.assertIsNone(p.solution)
            self.assertIsNone(self.w.view.triad)
            self.click(p.revert)
            self.assertAlmostEqual(float(p.value("yaw")), 27, places=3)
            self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.set_value("yaw", "32")
        self.click(p.cancel)
        self.assertIsNone(self.w.view.triad)
        self.assertEqual((d.state(), d.depth), accepted)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth, self.w.view.camera), before)

    def test_debounce_cache_and_cancel_pending_timer(self):
        self.joint("Table", angle=10)
        p = self.panel()
        before = self.d.state(), self.d.depth
        self.host.activateWindow()
        edit = p.fields["yaw"]
        edit.setFocus()
        self.pump()
        with patch.object(tool_ik, "solve_tip", wraps=tool_ik.solve_tip) as solve:
            timeout = QSignalSpy(p._timer.timeout)
            edit.selectAll()
            QTest.keyClicks(edit, "28.75")
            self.assertFalse(p.ok.isEnabled())
            self.assertIsNone(p.change)
            self.assertEqual(solve.call_count, 0)
            # A queued paint can occupy more than a fixed qWait interval on
            # a busy host. Wait for the 180 ms debounce event itself.
            self.assertEqual(p._timer.interval(), 180)
            self.assertTrue(p._timer.isActive())
            self.assertTrue(timeout.wait(2000))
            self.assertEqual(timeout.count(), 1)
            self.assertEqual(solve.call_count, 1)
            self.assertTrue(edit.hasFocus())
            self.assertAlmostEqual(p.solution.angles[0], 28.75, places=3)
            p.refresh()
            self.assertEqual(solve.call_count, 1)
            edit.selectAll()
            QTest.keyClicks(edit, "36")
            self.click(p.cancel)
            QTest.qWait(260)
            self.assertEqual(timeout.count(), 1)
            self.assertEqual(solve.call_count, 1)
        self.assertIsNone(self.w.view.triad)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_translate_offset_tcp_by_centre_grip_position_only(self):
        tip = self.joint("Table")
        p = self.panel()
        p.set_value("tcp_x", "4 cm")
        self.click(p.revert)
        self.click(p.fields["position_only"])
        self.assertFalse(p.fields["roll"].isEnabled())
        self.assertEqual(p.solution.actual.o, (40, 0, 0))
        v = self.w.view
        v.orient(ABS)
        v.scale = 1
        v.grab()
        self.assertEqual(set(v.triad.grips), {"origin", "X", "Y", "Z"})
        start = v.triad.grips["origin"].toPoint()
        end = start + QPoint(-40, -40)
        before = self.d.depth, v.camera
        QTest.mousePress(v, Qt.LeftButton, pos=start)
        QTest.mouseMove(v, end)
        QTest.mouseRelease(v, Qt.LeftButton, pos=end)
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertLess(dist(p.solution.actual.o, (0, 40, 0)), 0.01)
        self.assertEqual((self.d.depth, v.camera), before)
        self.click(p.ok)
        self.assertEqual(self.d.depth, before[0] + 1)
        self.assertLess(dist(self.d.active.poses[tip].point((40, 0, 0)), (0, 40, 0)), 0.01)

    def test_fixed_xyz_order_and_pitch_poles(self):
        for pitch in (30, -90, 90):
            f = ABS.offset((0, 0, 0), tuple(map(radians, (38, pitch, -42))))
            rebuilt = ABS.offset(f.o, tuple(map(radians, _angles(f))))
            self.assertLess(max(dist(a, b) for a, b in zip((f.x, f.y, f.z),
                                                          (rebuilt.x, rebuilt.y, rebuilt.z))), 1e-10)

    def test_ur10e_pose_and_tool_offset_match_forward_placement(self):
        # Original analytic solids only. Calculate the goal before invoking IK.
        self.d = d = ur10e.example()
        self.w.replace(d)
        tip = d.design[d.target]["components"][-1]["id"]
        target = ABS
        for local, angle in zip(ur10e.joint_frames(), (16, -75, 97, -101, -82, 24), strict=True):
            target = compose(target, local).offset((0, 0, 0), (0, 0, radians(angle)))
        tool = Frame((0, 0, 22))
        goal = compose(target, tool)
        before = d.state(), d.depth
        p = self.panel()
        self.assertEqual(p.value("tip"), tip)
        self.assertEqual(p.fields["tip"].currentText(), "Wrist 3")
        self.assertEqual(len(p.chain.joints), 6)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.host.set_docked(True)
        p.fields["tcp_z"].setText("22 mm")
        p.set_target(goal)
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertLessEqual(p.solution.error_mm, .01)
        self.assertLessEqual(p.solution.error_deg, .001)
        self.assertLess(dist(p.solution.actual.o, goal.o), .01)
        self.assertEqual((d.state(), d.depth), before)
        self.assert_footer(p)
        self.click(p.apply)
        placed = compose(d.active.poses[tip], tool)
        self.assertLess(dist(placed.o, goal.o), .01)
        self.assertLess(max(dist(placed.x, goal.x), dist(placed.z, goal.z)), radians(.001))
        self.assertEqual(d.depth, before[1] + 1)
        self.click(p.cancel)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth), before)

    def test_ur10e_drag_x_with_locked_orientation_revert_and_close(self):
        self.d = d = ur10e.example()
        self.w.replace(d)
        self.w.command("fit")
        v = self.w.view
        before = d.state(), d.depth, v.camera
        p = self.panel()
        initial = p.chain.current
        v.grab()
        start = v.triad.grips["X"].toPoint()
        end = start + (v.triad.directions["X"] * 8).toPoint()
        QTest.mousePress(v, Qt.LeftButton, pos=start)
        QTest.mouseMove(v, end)
        QTest.mouseRelease(v, Qt.LeftButton, pos=end)
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        actual = p.solution.actual
        self.assertGreater(actual.o[0], initial.o[0] + 1)
        self.assertLess(dist(actual.o[1:], initial.o[1:]), .01)
        self.assertLess(max(dist(actual.x, initial.x), dist(actual.z, initial.z)), radians(.001))
        self.assertEqual((d.state(), d.depth, v.camera), before)
        self.click(p.revert)
        self.assertLess(dist(p.solution.actual.o, initial.o), 1e-8)
        self.click(p.ok)
        self.assertIsNone(v.triad)
        self.assertEqual((d.state(), d.depth, v.camera), before)

    def test_stale_preview_never_overwrites_new_driver(self):
        self.joint("Table")
        p = self.panel()
        p.set_value("yaw", "47")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.d.commit(drive(self.d, p.chain.joints[0], value=32, minimum=-120, maximum=120))
        before = self.d.state(), self.d.depth
        self.click(p.apply)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("stale", p.feedback.text().lower())
        self.assertEqual((self.d.state(), self.d.depth), before)
