"""Exercise the pivot and follower policy in the actual Move Component panel."""

from math import dist, pi

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from assembly import actions, review
from core.frames import Frame, ABS
from tests.accept_assembly.trial import Trial
from tests.mate_options.test_values import Panel
from verification.actions import match, roundtrip, undo_redo


class MoveControls(Trial, Panel):
    def test_external_grip_input_drag_and_cancel(self):
        d = self.d
        shoe = self.stock("Shoe", (12, 4, 0))
        pole = d.add("point", "Pole", xyz=(8, 4, 0))
        self.show(d)
        before = d.state(), d.depth
        view = self.w.view
        view.orient(ABS)
        view.focus = (10, 4, 0)
        view.scale = 16
        p = self.panel("move_component", shoe, pivot=pole, rz=90)
        typed = p.change.model.world[shoe]
        self.assertEqual(typed.o, (8, 8, 0))
        self.assertTrue(p.set_value("rz", 0))
        self.app.processEvents()
        view.grab()
        triad = view.triad
        self.assertEqual(triad.dial_center, view.project((8, 4, 0)))
        self.assertEqual(triad.center, view.project((12, 4, 0)))
        start = triad.grips["rZ"].toPoint()
        delta = triad.grips["rZ"] - triad.dial_center
        end = triad.dial_center + QPointF(delta.y(), -delta.x())
        QTest.mousePress(view, Qt.LeftButton, pos=start)
        QTest.mouseMove(view, end.toPoint())
        QTest.mouseRelease(view, Qt.LeftButton, pos=end.toPoint())
        self.app.processEvents()
        self.assertLess(dist(p.change.model.world[shoe].o, typed.o), 0.09)
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.panel("move_component", shoe, pivot=pole)
        view.grab()
        QTest.mouseClick(view, Qt.LeftButton, pos=view.triad.grips["rZ"].toPoint())
        self.app.processEvents()
        box = p.placement.entry
        self.assertTrue(box.isVisible())
        box.fields[0].selectAll()
        QTest.keyClicks(box.fields[0], "90 deg")
        self.app.processEvents()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertLess(dist(p.change.model.world[shoe].o, typed.o), 1e-8)
        self.click(p.ok)
        undo_redo(d, before[0])
        roundtrip(d, lambda r: match([8, 8, 0], list(r.model.world[shoe].o)))

    def test_pivot_local_axis_with_previous_translations(self):
        d = self.d
        shoe = d.commit(
            actions.add_component(
                d, "Shoe", frame=Frame((10, 1, 0)).offset((0, 0, 0), (0, 0, pi / 2))
            )
        )
        pole = d.add("point", "Pole", xyz=(5, 2, 0))
        self.show(d)
        p = self.panel("move_component", shoe, pivot=pole)
        # Translate two along the rotated local X (= parent Y), then rotate
        # around local Y (= parent -X) through Pole.
        p.placement.begin("X")
        p.placement.set_values([2])
        p.placement.begin("rY")
        p.placement.set_values([90])
        match([10, 2, -1], list(p.change.model.world[shoe].o))
        p.placement.step_back()
        match([10, 3, 0], list(p.change.model.world[shoe].o))
        self.assertTrue(p.set_value("pivot", ""))
        self.assertIsNone(self.w.view.triad.rotation_center)
        self.click(p.cancel)
        match([10, 1, 0], list(d.model.world[shoe].o))

    def test_followers_named_guarded_or_selected(self):
        d = self.d
        left, right = self.pair()
        d.commit(actions.constrain(d, "Bond", right, left, "ABS", "ABS", name="Tie"))
        self.show(d)
        before = d.state(), d.depth
        goal = Frame((7, 5, 2))
        self.reject(lambda: review.move(d, left, goal, hold_others=True), "Right")
        p = self.panel("move_component", left, x=4)
        self.assertIn("Also moving (1)", p.feedback.text())
        self.assertIn("Right", p.feedback.text())
        self.assertEqual(p.change.model.world[right].o, (27, 5, 2))
        p.set_value("hold_others", True)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Right", p.feedback.text())
        self.assertEqual((d.state(), d.depth), before)
        p.set_value("rigid_partners", True)
        self.assertIn("Rigid partners", p.feedback.text())
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.ok)
        undo_redo(d, before[0])

        def inspect(r):
            self.assertEqual(
                (r.model.world[left].o, r.model.world[right].o), ((7, 5, 2), (27, 5, 2))
            )
            self.assertEqual(len(r.design["root"]["mates"]), 1)

        inspect(d)
        roundtrip(d, inspect)
