"""T10 occurrence identity, state recovery and UI checks for the assembly work part."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from assembly.configuration import arrangement, edit_pattern, find_pattern, suppression_rule
from core.design import index
from core.frames import Frame
from core.model import Document
from core.organize import modify, remove
from ui.window import Window


class Configuration(unittest.TestCase):
    def setUp(self):
        d = self.d = Document()
        self.addCleanup(d.close)
        self.seed = d.commit(
            actions.add_component(d, "Seed", new_name="Stop", frame=Frame((10, 0, 0)))
        )

    def test_count_formula_pitch_station_identity_and_solved_seed(self):
        d = self.d
        d.parameter("Length", "length", "40 mm")
        last = d.commit(
            actions.pattern(d, self.seed, "ABS.X", "Length / 10 mm", "Length / 4", exclude=[3])
        )
        p = d.design[d.target]
        r = find_pattern(p, last)
        first, third, fourth = r["members"]
        self.assertEqual(fourth, last)
        self.assertEqual(set(d.active.poses), {self.seed, first, fourth})
        self.assertEqual(d.active.poses[last].o, (40, 0, 0))
        self.assertEqual(d.active.freedom[first], 0)
        self.assertEqual(len(d.model.uses(d.model.owners[self.seed])), 3)
        d.parameter("Length", "length", "50 mm")
        self.assertEqual(d.active.poses[last].o, (47.5, 0, 0))
        self.assertEqual(len(d.active.poses), 4)
        d.commit(edit_pattern(d, r["id"], count=3, exclude=[2], spacing=8))
        self.assertEqual(set(d.active.poses), {self.seed, third})
        d.commit(edit_pattern(d, third, count=4, exclude=[]))
        self.assertEqual(set(d.active.poses), {self.seed, first, third, last})
        d.commit(actions.move(d, self.seed, Frame((20, 30, 40))))
        self.assertEqual(d.active.poses[last].o, (44, 30, 40))
        d.commit(actions.constrain(d, "Coincident", self.seed, local="ABS", remote="ABS"))
        self.assertLess(dist(d.active.poses[last].o, (24, 0, 0)), 1e-6)
        d.undo()
        self.assertEqual(d.active.poses[last].o, (44, 30, 40))
        d.redo()
        self.assertLess(dist(d.active.poses[last].o, (24, 0, 0)), 1e-6)

    def test_circular_axis_edit_and_dependency_protection(self):
        d = self.d
        center = d.add("csys", "Hub", mode="offset", offset=(3, 0, 0))
        last = d.commit(
            actions.pattern(d, self.seed, center + ".Z", 4, pi / 2, circular=True, exclude=[3])
        )
        self.assertLess(dist(d.active.poses[last].o, (3, -7, 0)), 1e-6)
        self.assertLess(dist(d.active.poses[last].x, (0, -1, 0)), 1e-6)
        d.edit(center, offset=(6, 0, 0))
        self.assertLess(dist(d.active.poses[last].o, (6, -4, 0)), 1e-6)
        peer = d.commit(actions.add_component(d, "Follower", new_name="Peer"))
        d.commit(actions.constrain(d, "Coincident", peer, last, "ABS", "ABS", name="Locate"))
        d.commit(edit_pattern(d, last, spacing="60 deg"))
        self.assertLess(dist(d.active.poses[peer].o, (2, 0, 0)), 1e-6)
        before = d.state(), d.depth
        for fn, match in [
            (lambda: edit_pattern(d, last, exclude=[3, 4]), "Locate"),
            (lambda: remove(d, last), "exclusions"),
            (lambda: remove(d, self.seed), "seed"),
            (lambda: actions.replace(d, last, d.model.owners[peer]), "share"),
            (lambda: actions.fix(d, last), "seed"),
            (lambda: edit_pattern(d, last, spacing=2 * pi), "repeats"),
            (lambda: edit_pattern(d, last, exclude=[1]), "Exclude"),
            (lambda: edit_pattern(d, last, spacing=0), "nonzero"),
        ]:
            with self.subTest(match=match), self.assertRaisesRegex(ValueError, match):
                fn()
            self.assertEqual((d.state(), d.depth), before)

    def test_regroup_transforms_axis_and_unique_rekeys_members(self):
        d = self.d
        last = d.commit(actions.pattern(d, self.seed, "ABS.X", 4, 20, exclude=[3]))
        before = d.model.world[last]
        parent = d.commit(
            actions.regroup(
                d, [self.seed], "Station", Frame((5, 6, 7)).offset((0, 0, 0), (0, 0, pi / 2))
            )
        )
        self.assertLess(dist(d.model.world[parent + "/" + last].o, before.o), 1e-7)
        original = d.model.owners[parent]
        copy = d.commit(actions.add_component(d, "Station B", definition=original))
        d.commit(actions.make_unique(d, copy, "Unique"))
        old = d.design[original]["patterns"][0]
        new = d.design[d.model.owners[copy]]["patterns"][0]
        self.assertFalse(set(old["members"]) & set(new["members"]))
        d.make_work_part(copy)
        d.commit(edit_pattern(d, new["id"], exclude=[], spacing=10))
        self.assertIn(new["members"][1], d.active.poses)
        # Station B is inserted at ABS. Relative to the rotated original,
        # its seed is (-6,-5,-7) and the pattern advances along -Y.
        self.assertLess(dist(d.model.world[copy + "/" + new["members"][-1]].o, (-6, -35, -7)), 1e-6)
        self.assertLess(dist(d.model.world[parent + "/" + last].o, before.o), 1e-6)

    def test_arrangement_rule_native_reopen_and_step_exclusions(self):
        d = self.d
        d.make_work_part(self.seed)
        d.create("block", "Solid", length=3, width=4, height=5)
        d.make_work_part("")
        last = d.commit(actions.pattern(d, self.seed, "ABS.X", 4, 10, exclude=[3]))
        d.parameter("Size", "length", "12 mm")
        d.commit(arrangement(d, "Open"))
        d.commit(actions.move(d, self.seed, Frame((5, 8, 1))))
        d.commit(suppression_rule(d, last, "Size >= 10 mm and not (Size > 1 in)"))
        self.assertNotIn(last, d.active.poses)
        d.commit(arrangement(d, "Folded"))
        d.commit(arrangement(d, "Open", "Restore"))
        self.assertEqual(d.active.poses[last].o, (40, 0, 0))
        d.commit(arrangement(d, "Folded", "Restore"))
        self.assertNotIn(last, d.active.poses)
        with TemporaryDirectory() as folder:
            native = Path(folder) / "assembly.FCStd"
            d.save(native)
            reopened = Document.open(native)
            try:
                self.assertEqual(reopened.active.poses[self.seed].o, (5, 8, 1))
                report = reopened.export_step(Path(folder) / "active.step")
                self.assertEqual(report["solids"], 2)
                self.assertEqual(report["occurrences"], 2)
                reopened.parameter("Size", "length", "5 mm")
                self.assertEqual(reopened.active.poses[last].o, (35, 8, 1))
                reopened.commit(arrangement(reopened, "Open", "Restore"))
                self.assertEqual(reopened.active.poses[last].o, (40, 0, 0))
                reopened.commit(edit_pattern(reopened, last, exclude=[]))
                self.assertEqual(len(reopened.active.poses), 4)
            finally:
                reopened.close()

    def test_suppression_chain_manual_recovery_and_bad_rules(self):
        d = self.d
        last = d.commit(actions.pattern(d, self.seed, "ABS.X", 3, 12))
        d.commit(modify(d, last, suppressed=True))
        d.parameter("Width", "length", "30 mm")
        d.commit(suppression_rule(d, last, "Width < 5 mm"))
        self.assertIn(last, d.active.poses)
        d.commit(suppression_rule(d, self.seed, "Width > 1 in"))
        self.assertFalse(d.active.poses)
        d.parameter("Width", "length", "20 mm")
        self.assertEqual(len(d.active.poses), 3)
        d.commit(suppression_rule(d, last, ""))
        self.assertNotIn(last, d.active.poses)
        before = d.state(), d.depth
        for bad in ("Width >= 90 deg", "Value > 0", "True or Missing > 2", "Width", "min(1,2)==1"):
            with self.subTest(rule=bad), self.assertRaises(ValueError):
                suppression_rule(d, last, bad)
            self.assertEqual((d.state(), d.depth), before)

    def test_dependent_pattern_and_arrangement_guards(self):
        d = self.d
        last = d.commit(actions.pattern(d, self.seed, "ABS.X", 3, 10))
        tail = d.commit(actions.pattern(d, last, "ABS.Y", 3, 20, name="Cross row"))
        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Cross row"):
            edit_pattern(d, last, exclude=[3])
        self.assertEqual((d.state(), d.depth), before)
        d.commit(edit_pattern(d, last, spacing=20))
        self.assertEqual(d.active.poses[tail].o, (50, 40, 0))
        d.commit(modify(d, self.seed, suppressed=True))
        self.assertFalse(d.active.poses)
        d.undo()
        self.assertEqual(d.active.poses[tail].o, (50, 40, 0))
        extra = d.commit(actions.add_component(d, "Extra", new_name="Plug"))
        d.commit(arrangement(d, "Setup"))
        with self.assertRaisesRegex(ValueError, "exists"):
            arrangement(d, "SETUP")
        with self.assertRaisesRegex(ValueError, "Setup"):
            remove(d, extra)
        d.commit(modify(d, extra, suppressed=True))
        d.commit(arrangement(d, "Setup", "Update"))
        d.commit(modify(d, extra, suppressed=False))
        d.commit(arrangement(d, "Setup", "Restore"))
        self.assertNotIn(extra, d.active.poses)
        d.commit(arrangement(d, "Setup", "Delete"))
        d.commit(remove(d, extra))
        self.assertNotIn(extra, index(d.design[d.target]["components"]))


class ConfigurationUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        d = self.d = Document()
        self.seed = d.commit(
            actions.add_component(d, "Pin", new_name="Pin", frame=Frame((10, 0, 0)))
        )
        self.w = Window(d)
        self.addCleanup(self.finish)
        self.w.show()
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
        task = self.w.editor
        self.assertIsNotNone(task, self.w.prompt.text())
        for k, v in values.items():
            self.assertTrue(task.set_value(k, v), k)
        return task

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_pattern_edit_cancel_and_angular_pitch(self):
        d = self.d
        create = self.panel("component_pattern", self.seed, count=4, spacing="4 mm", exclude="3")
        self.click(create.ok)
        last = d.design[d.target]["patterns"][0]["members"][-1]
        self.assertEqual(d.active.poses[last].o, (22, 0, 0))
        before = d.depth
        edit = self.panel("edit_pattern", last, spacing="8 mm")
        self.assertEqual(edit.change.model.world[last].o, (34, 0, 0))
        self.click(edit.cancel)
        self.assertEqual(d.depth, before)
        edit = self.panel("edit_pattern", last, circular=True, axis="ABS.Z", spacing="90 deg")
        self.click(edit.ok)
        self.assertLess(dist(d.active.poses[last].o, (0, -10, 0)), 1e-7)
        self.assertEqual(len(d.active.poses), 3)

    def test_arrangement_and_suppression_panel(self):
        d = self.d
        d.parameter("Width", "length", "2 cm")
        self.w.sync()
        self.click(self.panel("arrangements", name="Deployed").ok)
        task = self.panel("suppression_rule", self.seed, expression="Width >")
        self.assertFalse(task.ok.isEnabled())
        task.set_value("expression", "Width >= 20 mm")
        self.click(task.ok)
        self.assertNotIn(self.seed, d.active.poses)
        self.click(self.panel("arrangements", action="Save", name="Stored").ok)
        self.click(self.panel("arrangements", action="Restore", arrangement="Deployed").ok)
        self.assertIn(self.seed, d.active.poses)
        self.click(self.panel("arrangements", action="Restore", arrangement="Stored").ok)
        self.assertNotIn(self.seed, d.active.poses)
        self.click(self.panel("suppression_rule", moving=self.seed, expression="").ok)
        self.assertIn(self.seed, d.active.poses)
        self.assertNotIn("suppression_rule", index(d.design[d.target]["components"])[self.seed])
