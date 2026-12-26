"""Repair a replaced seed, a reference plate or a repeated assembly in place."""

from unittest import TestCase

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from assembly.configuration import arrangement
from core.frames import Frame
from core.model import Document
from tests.component_arrays.test_reference import fixture, array, record
from .test_removal import pair
from .test_transfer import external


def substitute(d, label="Key"):
    other = d.commit(actions.add_component(d, "Replacement", frame=Frame((0, 80, 0))))
    d.make_work_part(other)
    key = d.create("block", label, length=9, width=6, height=17)
    d.make_work_part("")
    return other, key


class Replace(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_replacement_of_pattern_seed_retargets_member_mates(self):
        d = self.d
        a, b = pair(d)
        owner = d.model.owners[a]
        old = d.design[owner]["features"][0]["id"]
        last = d.commit(actions.pattern(d, a, "ABS.X", 4, 20, exclude=[3]))
        follower = d.commit(actions.add_component(d, "Slide"))
        mid = d.commit(
            actions.constrain(
                d, "Align", follower, last, "ABS.XY", old + ".Top", name="Control height"
            )
        )
        self.assertEqual(d.model.world[follower].o, (0, 0, 15))
        other, new = substitute(d)
        replacement = d.model.owners[other]
        d.commit(actions.replace(d, a, replacement))
        self.assertEqual(d.design["root"]["mates"][0]["remote"], new + ".Top")
        self.assertEqual(d.model.world[follower].o, (0, 0, 20))
        self.assertEqual(d.model.owners[b], owner)
        self.assertEqual(d.model.owners[last], replacement)
        self.assertEqual(d.design["root"]["patterns"][0]["retired"][0]["definition"], replacement)
        d.undo()
        with self.assertRaisesRegex(ValueError, "compatible"):
            actions.replace(d, a, replacement, {(mid, "remote"): "ABS.X"})
        d.commit(actions.replace(d, a, replacement, matching=True))
        self.assertEqual(len(d.model.uses(replacement)), 5)
        self.assertEqual(len(d.model.uses(owner)), 0)
        self.assertIn(owner, d.design)

    def test_pattern_carrier_replacement_requires_matching_reference_feature(self):
        d = self.d
        plate, feature, seed = fixture(d)
        last = array(d, plate, feature, seed)
        new = d.commit(actions.add_component(d, "Plate B", frame=Frame((0, 100, 0))))
        d.make_work_part(new)
        stock = d.create("block", "Stock", x=-20, y=-15, length=120, width=60, height=11)
        cut = d.create(
            "hole",
            "Fixing positions",
            target=stock,
            diameter=7,
            centers=[[20 * i, 0] for i in range(4)],
        )
        d.make_work_part("")
        replacement = d.model.owners[new]
        before = d.state()
        with self.assertRaisesRegex(ValueError, "Match"):
            actions.replace(d, plate, replacement)
        self.assertEqual(before, d.state())
        pattern = record(d, last)["id"]
        d.commit(actions.replace(d, plate, replacement, {(pattern, "station"): cut + ".Axis"}))
        self.assertEqual(d.model.world[last].o, (60, 0, 11))
        self.assertEqual(record(d, last)["options"]["feature"], cut)


class RestructureUI(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def show(self):
        from ui.window import Window

        self.w = Window(self.d)
        self.addCleanup(self.cleanup)
        self.w.show()
        self.app.processEvents()

    def cleanup(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, command, path, **fields):
        self.w.select_occurrence(path)
        self.w.command(command)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for k, v in fields.items():
            self.assertTrue(p.set_value(k, v), k)
        return p

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_change_parent_remap_preview_cancel_and_saved_arrangement(self):
        d = self.d
        _, b, dest, peer, mid = external(d)
        d.commit(arrangement(d, "Built"))
        self.show()
        old = d.state(), d.depth
        p = self.panel("reparent", b, destination=dest)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Built", p.effects.text())
        p.set_value("arrangements", True)
        self.assertIn("Retain pin", p.feedback.text())
        self.assertTrue(p.set_value("peer_" + mid, peer))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn(dest + "/" + b, p.change.model.world)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), old)
        p = self.panel("reparent", b, destination=dest, arrangements=True)
        p.set_value("peer_" + mid, peer)
        self.click(p.ok)
        self.assertIn(dest + "/" + b, d.model.world)
        self.assertNotIn(b, d.model.world)
        self.w.command("undo")
        self.assertEqual(d.state(), old[0])

    def test_replace_nested_shared_set_requires_consent_and_repair(self):
        d = self.d
        a, b = pair(d)
        old = d.design[d.model.owners[a]]["features"][0]["id"]
        support = d.commit(actions.add_component(d, "Stop"))
        m = d.commit(actions.constrain(d, "Align", support, a, "ABS.XY", old + ".Top", name="Seat"))
        group = d.commit(actions.regroup(d, [a, b, support], "Carriage"))
        other = d.commit(
            actions.add_component(d, "Second", d.model.owners[group], frame=Frame((0, 50, 0)))
        )
        swap, key = substitute(d, "Larger key")
        replacement = d.model.owners[swap]
        self.show()
        before = d.state(), d.depth
        p = self.panel("replace_component", group + "/" + a, definition=replacement, matching=True)
        self.assertEqual(p.value("moving"), a)
        self.assertIn("4 placements", p.replacement_note.text())
        self.assertFalse(p.ok.isEnabled())
        p.set_value("shared", True)
        self.assertIn("Seat", p.feedback.text())
        self.assertTrue(p.set_value(m + "_remote", key + ".Top"))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.change.model.world[other + "/" + support].o, (0, 50, 20))
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.panel(
            "replace_component", group + "/" + a, definition=replacement, matching=True, shared=True
        )
        p.set_value(m + "_remote", key + ".Top")
        self.click(p.ok)
        self.assertEqual(len(d.model.uses(replacement)), 5)
        self.assertEqual(d.work, "")
