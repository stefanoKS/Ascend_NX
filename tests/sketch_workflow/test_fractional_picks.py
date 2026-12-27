"""A stationary fractional pointer must accept the sketch contact it previews."""
from math import dist, hypot, sqrt

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session
from tests.sketch_workflow.placement import enter_sketch
from verification.actions import reopened, undo_redo


class FractionalPicks(WindowCase):
    press = test_sketch_session.SketchSession.press

    def setUp(self):
        super().setUp()
        w, v = self.w, self.w.view
        screen = w.screen().availableGeometry()
        w.resize(min(1380, screen.width() - 20), min(770, screen.height() - 60))
        w.windowHandle().setPosition(screen.topLeft() + QPoint(8, 8))
        w.activateWindow()
        self.pump()
        self.before = self.d.state(), self.d.depth
        self.open("sketch")
        self.task = enter_sketch(self, "circle")
        v.focus, v.scale = self.task.frame().o, 7
        v.pan = QPointF(v.width() % 2 / 2, v.height() % 2 / 2)
        v.update()
        self.pump()
        self.center = v.project(v.focus)
        self.press(v, self.center.toPoint())
        self.press(v, self.center.toPoint() + QPoint(70, 0))
        w.command("line")
        self.pump()
        self.press(v, self.center.toPoint() + QPoint(140, 0))
        self.assertEqual(self.task.clicks, [(20, 0)])

    def place(self, dx, dy, *, tangent=False):
        v, task = self.w.view, self.task
        pos = self.center + QPointF(dx, dy)
        global_pos = v.mapToGlobal(pos)
        window_pos = self.w.mapFromGlobal(global_pos)

        def send(kind, button, buttons):
            # A QTest widget move and press can use different rounding. Let Qt
            # route the same subpixel window position for all three events.
            self.assertIs(self.app.widgetAt(global_pos.toPoint()), v)
            event = QMouseEvent(kind, window_pos, window_pos, global_pos, button, buttons, Qt.NoModifier)
            self.app.sendEvent(self.w.windowHandle(), event)
            self.pump()

        send(QEvent.MouseMove, Qt.NoButton, Qt.NoButton)
        self.assertLess((task.overlay.pointer - pos).manhattanLength(), 1e-7)
        preview, hint = task.overlay.cursor
        self.assertEqual(hint, "Tangent 1" if tangent else "On 1")
        radius = hypot(dx, dy)
        self.assertLess(dist(preview, (10 * dx / radius, -10 * dy / radius)), 1e-7)
        send(QEvent.MouseButtonPress, Qt.LeftButton, Qt.LeftButton)
        send(QEvent.MouseButtonRelease, Qt.LeftButton, Qt.NoButton)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        kinds = [r["type"] for r in task.relations]
        self.assertIn("point_on_curve", kinds)
        self.assertEqual("tangent" in kinds, tangent)
        line = task.solved[1]
        self.assertLess(dist(preview, (line["x2"], line["y2"])), 1e-7)
        return preview

    def test_near_inner_pick_does_not_turn_into_a_tangent(self):
        # R70 px. Rounding (34.6, 59.6) to (35, 60) changes 1.085 px
        # inside into 0.538 px inside, crossing the 0.75 px rim tolerance.
        preview = self.place(34.6, 59.6)
        uid = self.task.change.uid
        self.press(self.task.mode_bar.finish)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        with reopened(self.d) as other:
            args = other.design[other.target]["features"][-1]["args"]
            self.assertNotIn("tangent", [r["type"] for r in args["relations"]])
            line = other.active.sketches[uid]["elements"][1]
            self.assertLess(dist(preview, (line["x2"], line["y2"])), 1e-7)
        undo_redo(self.d, self.before[0])

    def test_exact_rim_still_offers_a_tangent(self):
        self.place(35, 7 * sqrt(75), tangent=True)
        self.press(self.task.mode_bar.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_clear_inner_contact_keeps_its_preview_position(self):
        self.place(33.4, 57.9)
        self.press(self.task.mode_bar.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
