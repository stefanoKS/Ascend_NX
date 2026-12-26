"""A098 preserves assembly history, surviving placements and exact definitions."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from assembly.configuration import arrangement, edit_pattern
from assembly.motion import explode
from assembly.components.structure import removal_impact, remove_occurrences
from core.frames import Frame
from core.model import Document
from core.organize import remove
from ui.window import Window


def pair(d):
    a = d.commit(actions.add_component(d, "Pin", frame=Frame((2, 6, 3))))
    d.make_work_part(a)
    d.create("block", "Key", length=6, width=4, height=12)
    d.make_work_part("")
    b = d.commit(actions.add_component(d, "Spare", d.model.owners[a], frame=Frame((17, 6, 3))))
    return a, b


class Removal(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_shared_occurrence_with_arrangements_explosions_and_mate(self):
        d = self.d
        a, b = pair(d)
        pid = d.model.owners[a]
        m = d.commit(actions.constrain(d, "Bond", b, a, name="Retainer"))
        d.commit(arrangement(d, "As fitted"))
        d.commit(explode(d, "Service", a, (0, 10, 0)))
        d.commit(explode(d, "Service", b, (5, 0, 0)))
        old = d.state(), d.depth
        self.assertEqual(len(removal_impact(d, [a]).views), 1)
        with self.assertRaisesRegex(ValueError, "Retainer"):
            remove(d, a)
        with self.assertRaisesRegex(ValueError, "As fitted"):
            remove_occurrences(d, [a], release=[m])
        with self.assertRaisesRegex(ValueError, "Service"):
            remove_occurrences(d, [a], release=[m], update_arrangements=True)
        transaction = remove_occurrences(
            d, [a], release=[m], update_arrangements=True, update_views=True
        )
        self.assertEqual((d.state(), d.depth), old)
        d.commit(transaction)
        self.assertEqual(d.model.uses(pid), [b])
        self.assertEqual(d.model.world[b].o, (17, 6, 3))
        self.assertEqual(d.active.freedom[b], 6)
        src = d.design[d.target]
        self.assertEqual([r["component"] for r in src["explosions"][0]["steps"]], [b])
        self.assertEqual(src["explosion"]["step"], 1)
        self.assertEqual(src["arrangements"][0]["mates"], [])
        d.undo()
        self.assertEqual(d.state(), old[0])
        d.redo()
        d.commit(arrangement(d, "As fitted", "Restore"))
        with TemporaryDirectory() as folder:
            native = Path(folder, "keys.FCStd")
            step = Path(folder, "keys.step")
            d.save(native)
            other = Document.open(native)
            self.addCleanup(other.close)
            self.assertEqual(other.model.uses(pid), [b])
            self.assertEqual(other.export_step(step)["solids"], 1)
            exchange, _ = Document.from_step(step)
            self.addCleanup(exchange.close)
            remaining = next(k for k in exchange.model.world if k)
            self.assertEqual(exchange.model.world[remaining].o, (17, 6, 3))
            self.assertAlmostEqual(
                next(iter(exchange.model.at(remaining).shapes.values())).Volume, 288
            )

    def test_pattern_keep_copies_exclude_or_remove_all(self):
        d = self.d
        a, b = pair(d)
        pid = d.model.owners[a]
        last = d.commit(actions.pattern(d, a, "ABS.Y", 4, 12, layout="Linear", exclude=[2]))
        d.commit(remove_occurrences(d, [last], mode="Exclude"))
        self.assertNotIn(last, d.model.world)
        d.commit(edit_pattern(d, a, exclude=[2]))
        self.assertEqual(d.model.world[last].o, (2, 42, 3))
        d.commit(remove_occurrences(d, [a], mode="Keep copies"))
        self.assertEqual(len(d.model.uses(pid)), 3)
        self.assertEqual(d.active.freedom[last], 6)
        self.assertNotIn("pattern", d.model.occurrences[last])
        d.undo()
        d.commit(remove_occurrences(d, [a], mode="Remove pattern"))
        self.assertEqual(d.model.uses(pid), [b])
        d.commit(remove(d, b))
        self.assertIn(pid, d.design)
        d.commit(actions.add_component(d, "Reused", definition=pid))
        self.assertEqual(len(d.model.uses(pid)), 1)

    def test_nested_shared_parent_needs_consent_and_suppression_preserves_records(self):
        d = self.d
        a, b = pair(d)
        m = d.commit(actions.constrain(d, "Bond", b, a, name="Fitted pair"))
        parent = d.commit(actions.regroup(d, [a, b], "Pair"))
        second = d.commit(actions.add_component(d, "Pair 2", d.model.owners[parent]))
        with self.assertRaisesRegex(ValueError, "shared"):
            remove_occurrences(d, [a], parent=parent, release=[m])
        d.commit(
            remove_occurrences(d, [a], parent=parent, mode="Suppress", release=[m], shared=True)
        )
        self.assertNotIn(parent + "/" + a, d.model.world)
        self.assertNotIn(second + "/" + a, d.model.world)
        self.assertIn(second + "/" + b, d.model.world)
        self.assertTrue(d.design[d.model.owners[parent]]["mates"][0]["suppressed"])
        d.undo()
        d.commit(remove_occurrences(d, [a], parent=second, release=[m], shared=True))
        self.assertEqual(len(d.design[d.model.owners[parent]]["components"]), 1)


class RemovalUI(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        d = self.d = Document()
        self.a, self.b = pair(d)
        self.mid = d.commit(actions.constrain(d, "Bond", self.b, self.a, name="Retainer"))
        self.parent = d.commit(actions.regroup(d, [self.a, self.b], "Sub"))
        self.w = Window(d)
        self.addCleanup(self.cleanup)
        self.w.show()
        self.app.processEvents()

    def cleanup(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def open(self, command):
        self.w.select_occurrence(self.parent + "/" + self.a)
        self.w.command(command)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        self.assertEqual(p.kind, "remove_component")
        self.assertEqual(p.value("parent"), self.parent)
        self.assertTrue(p.value(self.a))
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Retainer", p.feedback.text())
        p.set_value(self.mid, True)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        return p

    def test_delete_and_assembly_remove_pick_exact_nested_occurrence(self):
        d = self.d
        before = d.state(), d.depth
        p = self.open("remove")
        self.assertNotIn(self.parent + "/" + self.a, p.change.model.world)
        self.assertIn(self.parent, p.change.model.world)
        QTest.mouseClick(p.cancel, Qt.MouseButton.LeftButton)
        self.assertEqual((d.state(), d.depth), before)
        p = self.open("remove_component")
        QTest.mouseClick(p.ok, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertEqual(set(d.model.world), {"", self.parent, self.parent + "/" + self.b})
        self.w.command("undo")
        self.assertEqual(d.state(), before[0])
