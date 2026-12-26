"""A105 and A061. Deferred shape transfer never changes the designed assembly."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from assembly import actions, links
from assembly.components import loading
from core.guide import guide
from core.model import Document
from core.frames import Frame
from core.inspect_design import bodies
from exchange.scope import products
from ui.window import Window


class LoadState(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = d = guide()
        self.addCleanup(d.close)
        self.paths = {d.model.label(p): p for p in d.model.owners}

    def test_one_occurrence_then_all_resolve_for_measure_and_export(self):
        d = self.d
        a = self.paths["Pin-L"]
        b = self.paths["Pin-R"]
        pid = d.model.owners[a]
        state = d.state()
        depth = d.depth
        expected = sum(s.Volume for _, _, s, _ in bodies(d))
        d.set_loaded([a], False)
        self.assertNotIn(a, [row["path"] for row in d.model.scene()])
        self.assertNotIsInstance(d.model.parts[pid].shapes, loading.PackedBodies)
        d.set_loaded([b], False)
        self.assertIsInstance(d.model.parts[pid].shapes, loading.PackedBodies)
        self.assertAlmostEqual(sum(s.Volume for _, _, s, _ in bodies(d)), expected, places=4)
        self.assertIsInstance(d.model.parts[pid].shapes, loading.PackedBodies)
        key, graph, notes = products(d, visible_only=True)
        self.assertNotIn(pid, graph)
        self.assertIn("unloaded", " ".join(notes).lower())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "resolved.step"
            report = d.export_step(path)
            self.assertIn("unloaded", " ".join(report["warnings"]).lower())
            reread, _ = Document.from_step(path)
            try:
                self.assertEqual(len(reread.model.occurrences), 6)
                self.assertAlmostEqual(
                    sum(s.Volume for _, _, s, _ in bodies(reread)), expected, places=3
                )
            finally:
                reread.close()
            file = path.with_suffix(".FCStd")
            d.save(file)
            reopened = Document.open(file)
            try:
                self.assertFalse(reopened.model.unloaded)
                self.assertEqual(state, reopened.state())
            finally:
                reopened.close()
        self.assertEqual(d.depth, depth)
        d.make_work_part(a)
        self.assertIsInstance(d.active.shapes, dict)
        self.assertEqual(d.model.unloaded, {b})
        with self.assertRaisesRegex(ValueError, "Work Part"):
            d.set_loaded([a], False)
        self.assertEqual(state, d.state())

    def test_branch_atomic_fail_and_preview_cancel(self):
        d = self.d
        stop = self.paths["Stops-1"]
        branch = d.model.paths(stop)
        initial = d.state()
        with patch("assembly.components.loading.packed_shape", side_effect=ValueError("Pack failure")):
            with self.assertRaises(ValueError):
                d.set_loaded([stop], False)
        self.assertFalse(d.model.unloaded)
        w = Window(d)
        try:
            w.show()
            self.app.processEvents()
            w.select_occurrence(stop)
            w.command("unload_component")
            e = w.editor
            self.assertTrue(e.ok.isEnabled(), e.feedback.text())
            self.assertFalse(d.model.unloaded)
            self.assertFalse(set(branch) & {r["path"] for r in w.scene_ids.values()})
            w.cancel()
            self.assertEqual(
                {r["path"] for r in w.scene_ids.values()} & set(branch), set(branch) - {stop}
            )
            w.select_occurrence(stop)
            w.command("unload_component")
            w.editor.ok.click()
            self.app.processEvents()
            self.assertEqual(set(branch), d.model.unloaded)
            self.assertIn("Unloaded", w.occ_items[stop].text(0))
            self.assertEqual(d.state(), initial)
            w.command("load_component")
            self.assertTrue(w.editor.ok.isEnabled(), w.editor.feedback.text())
            w.editor.ok.click()
            self.assertFalse(d.model.unloaded)
        finally:
            w.cancel()
            d.saved = d.state()
            w.close()
            w.deleteLater()

    def test_link_parent_on_demand_no_double_transform_and_undo(self):
        d = Document()
        self.addCleanup(d.close)
        d.parameter("Pitch", "length", 8)
        a = d.commit(actions.add_component(d, "Parent", frame=Frame((21, 6, 0))))
        d.make_work_part(a)
        source = d.create("block", "Master", length="Pitch", width=3, height=4)
        d.make_work_part("")
        b = d.commit(actions.add_component(d, "Receiver", frame=Frame((5, 2, 0))))
        d.make_work_part(b)
        target = d.commit(links.link(d, "Linked", a, source))
        d.set_loaded([a], False)
        d.parameter("Pitch", "length", 18)
        self.assertEqual(d.model.unloaded, {a})
        self.assertEqual(loading.linked_sources(d), [a])
        self.assertAlmostEqual(d.active.shapes[target].Volume, 18 * 3 * 4)
        self.assertAlmostEqual(d.active.shapes[target].BoundBox.XMin, 16)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[target].Volume, 8 * 3 * 4)
        self.assertEqual(d.model.unloaded, {a})
        d.set_loaded(loading.linked_sources(d))
        self.assertAlmostEqual(d.active.shapes[target].BoundBox.XMin, 16)
        self.assertEqual(d.model.unloaded, set())
