"""Real display tasks, captured camera state and visible-only STEP transfer."""

from pathlib import Path
from tempfile import TemporaryDirectory
from math import pi
import unittest

from PySide6.QtCore import Qt, QPointF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from exchange.scope import visible_items
from exchange.step import read_step
from ui.window import Window
from ui.commands.assembly.representation_tasks import InspectionView
from .test_representations import fixture


class RepresentationUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.a, self.b, self.base, self.hole = fixture(self.d)
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.show()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        for view in self.w.findChildren(InspectionView):
            view.close()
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

    def test_select_by_pick_cancel_then_save_and_show_original(self):
        d, w = self.d, self.w
        before = d.state(), d.depth
        t = self.panel("simplify_assembly", name="No small parts")
        w.select(self.a + "@" + self.hole)
        self.assertEqual(t.selected(), [self.a])
        self.assertEqual(len(w.scene_ids), 1)
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), before)
        self.assertEqual(len(w.scene_ids), 2)
        self.click(self.panel("component_outline", self.a, name="Hull").ok)
        self.assertIn("Display only", w.detail_level.text())
        self.assertFalse(w.scene_ids[self.a + "@" + self.hole]["shape"].Faces)
        self.click(self.panel("manage_representations", action="Full").ok)
        self.assertTrue(w.scene_ids[self.a + "@" + self.hole]["shape"].Solids)

    def test_visible_transfer_uses_exact_source_behind_unpickable_wrap(self):
        d, w = self.d, self.w
        t = self.panel("wrapped_envelope", self.a, name="Shipment", clearance="2 mm")
        self.click(t.ok)
        item = w.scene_ids[self.a + "@" + self.hole]
        self.assertFalse(item["pickable"])
        self.assertTrue(item["approximate"])
        self.assertIn("Approximate", w.detail_level.text())
        self.assertGreater(item["shape"].Volume, 4000)
        self.assertEqual(visible_items(w), {(self.a, self.hole), (self.b, self.hole)})
        w.view.hidden.add(self.b)
        w.refresh_scene()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "visible.step"
            report = d.export_step(path, visible_only=True, visible=visible_items(w))
            self.assertIn("full source", str(report["warnings"]))
            root, products, _ = read_step(path)
            use = products[root]["children"]
            self.assertEqual(len(use), 1)
            self.assertAlmostEqual(
                products[use[0]["definition"]]["bodies"][0]["shape"].Volume, 4000 - 40 * pi
            )

    def test_neighbor_pick_context_preview_camera_cancel_and_restore(self):
        w = self.w
        w.view.focus = (2, 3, 4)
        w.view.pan = QPointF(11, 13)
        w.view.scale = 5
        self.click(self.panel("work_context", self.a, name="Close", action="Save").ok)
        self.assertEqual(len(w.scene_ids), 1)
        self.click(self.panel("work_context", action="All").ok)
        w.view.pan = QPointF(45, 11)
        w.view.scale = 8
        task = self.panel("work_context", action="Restore")
        self.assertEqual(w.view.pan, QPointF(11, 13))
        self.click(task.cancel)
        self.assertEqual(w.view.pan, QPointF(45, 11))
        self.assertEqual(w.view.scale, 8)
        self.click(self.panel("work_context", action="Restore").ok)
        self.assertEqual(w.view.pan, QPointF(11, 13))
        t = self.panel("work_context", action="Add", distance=0)
        self.click(t.add_nearby)
        self.assertEqual(set(t.selected()), {self.a, self.b})
        self.click(t.ok)
        self.assertEqual(len(w.scene_ids), 2)

    def test_second_camera_tracks_shared_edits_without_switching_the_main_document(self):
        d, w = self.d, self.w
        self.click(self.panel("inspect_context", self.a).ok)
        other = w.findChild(InspectionView)
        self.assertIsNotNone(other)
        self.assertTrue(other.isVisible())
        self.assertEqual(len(other.view.scene.items), 1)
        w.switch_work(self.b)
        d.revise(self.base, height=14)
        w.sync()
        other.refresh()
        self.assertAlmostEqual(other.view.scene.items[0].mesh.bounds[:, 2].max(), 14)
        self.assertEqual(d.work, self.b)
        other.close()
