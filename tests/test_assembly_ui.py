"""W3/W4 checks through the Qt panels and the native assembly graph."""

import math
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component
from core.frames import Frame
from core.guide import guide
from core.model import Document
from core.organize import modify
from ui.window import Window


class AssemblyUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def open_window(self, doc):
        self.d = doc
        self.w = Window(doc)
        self.addCleanup(self.cleanup_window)
        self.w.show()
        self.app.processEvents()

    def cleanup_window(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text() if self.w.editor else "")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def panel(self, command, selected="", **values):
        self.w.select(selected)
        self.w.command(command)
        self.app.processEvents()
        e = self.w.editor
        self.assertIsNotNone(e, self.w.prompt.text())
        for key, value in values.items():
            self.assertTrue(e.set_value(key, value), key)
        return e

    def test_w3_seat_lock_and_w4_mirror_to_opposite_bore(self):
        d = guide(False)
        # Keep the authored plate and the source pin. Create the mates in the panel.
        graph = d.design
        plate, pin, _ = [c["id"] for c in graph[d.target]["components"]]
        graph[d.target]["components"].pop()
        graph[d.target]["mates"] = []
        d.commit(d.plan_design(graph))
        self.open_window(d)
        features = {f["name"]: f["id"] for f in graph[d.model.owners[plate]]["features"]}
        top = next(key for key, n in d.nodes.items() if n["name"] == "Plate top")
        e = self.panel("move_component", pin, x=7, y=6, z=8)
        self.click(e.ok)
        self.assertEqual(d.active.poses[pin].o, (-28, 6, 18))
        e = self.panel("constraint", pin)
        import Part

        fid = features["Right bore"]
        shape = d.model.parts[d.model.owners[plate]].shapes[fid]
        # The final plate contains both cylinders. Its left bore belongs to
        # a different feature than the final visible body.
        face = next(
            i
            for i, f in enumerate(shape.Faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and f.Surface.Center.x < 0
        )
        self.w.select(f"{plate}@{fid}:Face{face}")
        self.assertEqual(e.value("reference"), plate)
        self.assertEqual(e.value("remote"), features["Left bore"] + ".Axis")
        self.click(e.ok)
        axis = d.design[d.target]["mates"][-1]["id"]
        self.assertEqual(d.active.freedom[pin], 2)
        self.assertEqual(d.active.poses[pin].o, (-35, 0, 18))
        e = self.panel("constraint", pin, kind="Touch", reference=plate, remote=top)
        self.click(e.ok)
        self.assertEqual(d.active.freedom[pin], 1)
        self.assertEqual(d.active.poses[pin].o, (-35, 0, 10))
        e = self.panel("edit", axis, lock=True)
        self.click(e.ok)
        self.assertEqual(d.active.freedom[pin], 0)
        self.click(self.panel("edit", axis, lock=False).ok)
        self.assertEqual(d.active.freedom[pin], 1)
        e = self.panel("mirror_component", pin, name="Pin-R", remap=True)
        self.assertFalse(e.ok.isEnabled())
        e.set_value("map_" + axis, features["Right bore"] + ".Axis")
        other = e.change.uid
        self.assertNotIn(other, d.active.poses)
        self.assertEqual(e.change.model.world[other].o, (35, 0, 10))
        self.click(e.ok)
        self.assertEqual(d.model.owners[other], d.model.owners[pin])
        self.assertEqual(d.active.freedom[other], 1)
        self.w.switch_work(plate)
        d.parameter("HalfSpacing", "length", 40)
        self.assertEqual(d.model.world[pin].o, (-40, 0, 10))
        self.assertEqual(d.model.world[other].o, (40, 0, 10))
        self.w.command("undo")
        self.assertEqual(d.model.world[other].o, (35, 0, 10))

    def test_w3_blocked_move_suppression_cancel_and_conflict(self):
        d = guide(False)
        self.open_window(d)
        plate, pin, right = list(d.active.poses)
        depth = d.depth
        e = self.panel("move_component", pin, x=4)
        self.assertFalse(e.ok.isEnabled())
        self.assertIn("Left axis", e.feedback.text())
        self.click(e.cancel)
        self.assertEqual(d.depth, depth)
        seat = next(m for m in d.design[d.target]["mates"] if m["name"] == "Shoulder contact")
        d.commit(modify(d, seat["id"], suppressed=True))
        self.w.sync()
        e = self.panel("move_component", pin, z=3)
        self.assertEqual(e.change.model.world[pin].o, (-35, 0, 13))
        self.click(e.cancel)
        self.assertEqual(d.model.world[pin].o, (-35, 0, 10))
        self.click(self.panel("move_component", pin, z=3).ok)
        self.assertEqual(d.model.world[pin].o, (-35, 0, 13))
        d.commit(modify(d, seat["id"], suppressed=False))
        self.w.sync()
        self.assertEqual(d.active.poses[pin].o, (-35, 0, 10))
        e = self.panel(
            "constraint", pin, kind="Distance", reference=plate, remote=seat["remote"], distance=3
        )
        self.assertFalse(e.ok.isEnabled())
        self.assertIn("conflict", e.feedback.text().lower())
        self.click(e.cancel)
        self.click(self.panel("make_unique", right, name="Own pin").ok)
        self.assertNotEqual(d.model.owners[pin], d.model.owners[right])
        self.w.command("undo")
        self.assertEqual(d.model.owners[pin], d.model.owners[right])

    def test_make_work_part_nested_absolute_move_and_copy(self):
        d = Document()
        self.open_window(d)
        self.click(
            self.panel("add_component", name="Parent", new_name="Sub", rz=90, new_work=True).ok
        )
        parent = d.work
        self.assertTrue(parent)
        self.click(self.panel("add_component", name="Child", new_name="Insert", x=3).ok)
        child = next(iter(d.active.poses))
        path = parent + "/" + child
        e = self.panel("move_component", path, space="Absolute", x=2)
        self.assertLess(math.dist(e.change.model.world[path].o, (2, 3, 0)), 1e-6)
        self.click(e.ok)
        e = self.panel("move_component", path, space="Local", x=2, copy=True)
        copy_path = parent + "/" + e.change.uid
        self.click(e.ok)
        self.assertEqual(d.model.owners[path], d.model.owners[copy_path])
        self.assertLess(math.dist(d.model.world[copy_path].o, (2, 5, 0)), 1e-6)
        self.w.command("undo")
        self.assertNotIn(copy_path, d.model.world)

    def test_triad_drag_pattern_replace_and_regroup(self):
        d = Document()
        one = d.commit(add_component(d, "First", new_name="First part"))
        two = d.commit(add_component(d, "Second", new_name="Second part", frame=Frame((0, 10, 0))))
        self.open_window(d)
        w = self.w
        e = self.panel("move_component", one)
        view = w.view
        triad = view.triad
        self.assertIsNotNone(triad)
        start = triad.grips["X"]
        end = start + triad.directions["X"] * (5 * view.scale)
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=start.toPoint())
        QTest.mouseMove(view, end.toPoint())
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=end.toPoint())
        self.assertAlmostEqual(e.change.model.world[one].o[0], 5, delta=0.3)
        self.assertEqual(d.model.world[one].o, (0, 0, 0))
        self.click(e.cancel)
        self.assertIsNone(view.triad)
        self.click(self.panel("component_pattern", one, count=4, spacing=5, exclude="3").ok)
        self.assertEqual([f.o[0] for f in d.active.poses.values()], [0, 0, 5, 15])
        self.click(self.panel("replace_component", two, definition=d.model.owners[one]).ok)
        self.assertEqual(d.model.owners[one], d.model.owners[two])
        e = self.panel("subassembly", one, name="Pair", rz=90)
        e.members[one].setChecked(True)
        e.members[two].setChecked(True)
        group = e.change.uid
        self.click(e.ok)
        self.assertLess(math.dist(d.model.world[group + "/" + two].o, (0, 10, 0)), 1e-6)
        w.command("undo")
        self.assertIn(two, d.active.poses)

    def test_move_apply_starts_at_accepted_pose(self):
        d = Document()
        cid = d.commit(add_component(d, "Moving"))
        self.open_window(d)
        e = self.panel("move_component", cid, x=6)
        self.click(e.apply)
        self.assertEqual(d.active.poses[cid].o, (6, 0, 0))
        e.set_value("y", 2)
        self.assertEqual(e.change.model.world[cid].o, (6, 2, 0))
        e.placement.automatic.setChecked(False)
        self.assertIsNone(self.w.view.triad)
        self.click(e.cancel)
        self.assertEqual(d.active.poses[cid].o, (6, 0, 0))
