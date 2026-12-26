"""Constrained group motion and independent copies in the same parent."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from assembly import actions, review
from assembly.configuration import edit_pattern
from core.frames import ABS, Frame
from core.model import Document
from core.rigid import relative
from .test_values import Panel


def rig(d):
    a = d.commit(actions.add_component(d, "Carriage"))
    d.make_work_part(a)
    d.create("block", "Base", length=8, width=5, height=3)
    d.make_work_part("")
    b = d.commit(actions.add_component(d, "Slider", d.model.owners[a], frame=Frame((15, 0, 0))))
    d.commit(actions.constrain(d, "Planar", a, local="ABS.XY", remote="ABS.XY", name="Rail"))
    d.commit(actions.constrain(d, "Bond", b, a, name="Keeper"))
    return a, b


class Group(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_drag_dependent_with_partners_and_project_external_constraint(self):
        d = self.d
        a, b = rig(d)
        before = d.state()
        with self.assertRaisesRegex(ValueError, "blocked"):
            review.move(d, b, Frame((15, 0, 9)), rigid=True, follow=True)
        self.assertEqual(d.state(), before)
        change, limited = review.move(d, b, Frame((35, 20, 9)), rigid=True, follow=True)
        self.assertEqual(list(limited), ["Rail"])
        self.assertEqual(d.state(), before)
        d.commit(change)
        self.assertEqual(d.model.world[b].o, (35, 20, 0))
        self.assertEqual(d.model.world[a].o, (20, 20, 0))
        self.assertEqual(relative(d.model.world[a], d.model.world[b]).o, (15, 0, 0))
        d.undo()
        self.assertEqual(d.state(), before)

    def test_copy_internal_mates_independent_group_native_and_step(self):
        d = self.d
        a, b = rig(d)
        original = [m["id"] for m in d.design["root"]["mates"]]
        goal = ABS.offset((30, 0, 8), (0, 0, pi / 2))
        change, _ = review.move(d, a, goal, rigid=True, duplicate=True, copy_mode="Internal mates")
        new = d.commit(change)
        mate = d.design["root"]["mates"][-1]
        self.assertNotIn(mate["id"], original)
        self.assertEqual(mate["reference"], new)
        other = mate["moving"]
        self.assertEqual(d.active.freedom[new], 6)
        self.assertLess(dist(d.model.world[other].o, (30, 15, 8)), 1e-6)
        self.assertEqual(d.model.world[b].o, (15, 0, 0))
        self.assertEqual(len(d.model.uses(d.model.owners[a])), 4)
        d.commit(actions.move(d, new, Frame((60, 0, 15))))
        self.assertEqual(d.model.world[other].o, (75, 0, 15))
        with TemporaryDirectory() as folder:
            native = Path(folder, "Group.FCStd")
            step = Path(folder, "Copies.step")
            d.save(native)
            reopened = Document.open(native)
            self.addCleanup(reopened.close)
            self.assertEqual(reopened.model.world[other].o, (75, 0, 15))
            reopened.export_step(step)
            exchange, _ = Document.from_step(step)
            self.addCleanup(exchange.close)
            self.assertEqual(len(exchange.model.occurrences), 4)
            self.assertEqual(len({exchange.model.owners[p] for p in exchange.model.occurrences}), 1)

    def test_free_and_bonded_copies_and_rotated_pattern(self):
        d = self.d
        a, b = rig(d)
        free = d.commit(actions.move(d, a, Frame((0, 70, 0)), duplicate=True, more=[b]))
        self.assertEqual(d.active.freedom[free], 6)
        self.assertEqual(len(d.design["root"]["mates"]), 2)
        old = d.state()
        with self.assertRaisesRegex(ValueError, "two or more"):
            actions.move(d, a, ABS, duplicate=True, copy_mode="Bond as group")
        self.assertEqual(d.state(), old)
        last = d.commit(actions.pattern(d, a, "ABS.X", 4, 20, exclude=[3]))
        goal = ABS.offset((0, 25, 10), (0, 0, pi / 2))
        new = d.commit(actions.move(d, a, goal, duplicate=True, copy_mode="Internal mates"))
        r = d.design["root"]["patterns"][-1]
        self.assertEqual(r["seed"], new)
        self.assertEqual(r["exclude"], [3])
        self.assertLess(dist(d.model.world[r["members"][-1]].o, (0, 85, 10)), 1e-6)
        d.commit(edit_pattern(d, new, exclude=[]))
        self.assertLess(dist(d.model.world[r["members"][1]].o, (0, 65, 10)), 1e-6)
        self.assertEqual(d.model.world[last].o, (60, 0, 0))


class GroupUI(Panel):
    def setUp(self):
        d = Document()
        self.addCleanup(d.close)
        self.a, self.b = rig(d)
        self.show(d)

    def test_graphical_group_drag_cancel_and_copy_control(self):
        d = self.d
        self.w.view.orient(ABS.offset((0, 0, 0), (pi / 2, 0, 0)))
        p = self.panel("move_component", self.b, rigid_partners=True, follow_mates=True)
        p.placement.snap.setChecked(False)
        self.app.processEvents()
        view = self.w.view
        start = view.triad.grips["origin"].toPoint()
        end = start + QPoint(35, -24)
        before = d.state(), d.depth
        QTest.mousePress(view, Qt.LeftButton, pos=start)
        QTest.mouseMove(view, end)
        QTest.mouseRelease(view, Qt.LeftButton, pos=end)
        self.app.processEvents()
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("Carriage", p.feedback.text())
        self.assertIn("Following Rail", p.feedback.text())
        self.assertAlmostEqual(p.change.model.world[self.b].o[0], 15 + 35 / view.scale)
        self.assertAlmostEqual(p.change.model.world[self.a].o[0], 35 / view.scale)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.panel(
            "move_component",
            self.a,
            copy=True,
            rigid_partners=True,
            copy_mode="Bond as group",
            y=20,
        )
        self.assertTrue(p.change, p.feedback.text())
        lead = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.model.world[lead].o, (0, 20, 0))
        link = d.design["root"]["mates"][-1]
        self.assertEqual(link["reference"], lead)
        self.assertEqual(d.model.world[link["moving"]].o, (15, 20, 0))
