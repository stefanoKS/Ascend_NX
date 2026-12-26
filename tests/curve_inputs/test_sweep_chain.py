"""Sweep Along Guide. Primary edge paths, continuations and retained body picks."""

from unittest import TestCase

from PySide6.QtWidgets import QApplication

from modeling.curve.path_token import read
from modeling.sweep.swept_guide import guide_path
from tests.extents.test_section_intent import sketch
from tests.selection_rules.test_sweep_regions import reopen
from ui.commands.surfaces.swept_tasks import dimension_guide
from verification.actions import undo_redo
from . import test_path_intent as old


def segments(*pairs):
    return [dict(type="line", x=start, y=0, x2=end, y2=0) for start, end in pairs]


class GuidePaths(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    tearDown = old.PathIntent.tearDown
    task = old.PathIntent.task
    click = old.PathIntent.click
    choose = old.PathIntent.choose
    ready = old.PathIntent.ready
    commit = old.PathIntent.commit
    edit = old.PathIntent.edit
    tap = old.PathIntent.tap
    preview = old.PathIntent.preview

    def setUp(self):
        old.PathIntent.setUp(self)
        self.g = self.d.create("sketch", "Guide", plane="ABS.ZX",
                               elements=segments((0, 12), (12, 24), (42, 56)))
        self.ready()

    def start(self):
        p = self.task("sweep", section=self.profile, guide=self.g,
                      placement="On guide", output="Solid")
        self.click(p.swept_rows["section"].select)
        self.choose(self.bar.rule, "Loop")
        self.w.select(self.low)
        self.assertEqual(len(p.swept_keys), 1, self.w.prompt.text())
        self.click(p.swept_rows["guide"].select)
        return p

    def length(self, p):
        return dimension_guide(self.d.active, p.proposed, self.d.result.quantities).Length

    def test_loop_tangent_whole_extension_law_edit_and_reopen(self):
        tail = self.d.create("curve_line", "Extension", z=24, z2=36)
        self.ready()
        before = self.d.state()
        p = self.start()
        self.choose(self.bar.rule, "Tangent")
        p.collector.set_selection_options({"tangent_angle": 0.2})
        self.w.select(self.g + ":Edge1")
        self.assertAlmostEqual(self.preview(p).Volume, 240 * 24)
        self.assertAlmostEqual(self.length(p), 24)
        self.click(p.swept_chains["guide"])
        self.w.select(tail)
        self.assertEqual(p.value("chain_guide"), [tail])
        self.assertAlmostEqual(self.preview(p).Volume, 240 * 36)
        self.assertAlmostEqual(self.length(p), 36)
        p.set_value("end_scale", "2")
        self.assertAlmostEqual(self.preview(p).Volume, 240 * 36 * 7 / 3, places=2)
        self.assertEqual(p.proposed["guides"], [tail])
        self.assertEqual(read(p.proposed["guide_keys"][0])["row"]["rule"], "Tangent")
        self.assertEqual(read(p.proposed["section_keys"][0])["row"]["rule"], "Loop")
        args = p.proposed
        uid = self.commit(p)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(p.proposed["guide_keys"], args["guide_keys"])
        self.assertEqual(p.proposed["section_keys"], args["section_keys"])
        self.assertEqual(p.value("chain_guide"), [tail])
        self.assertEqual(p.collector.rules, {"section": "Loop", "guide": "Tangent"})
        self.click(p.swept_rows["guide"].select)
        self.assertIn(("tangent_angle", "Tangent Angle (Degrees)", 0.2), p.collector.selection_options())
        self.click(self.bar.back)
        self.assertAlmostEqual(self.length(p), 24)
        self.click(p.cancel)
        fresh = reopen(self, self.d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, 240 * 36 * 7 / 3, places=2)
        fresh.revise(tail, z2=48)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, 240 * 48 * 7 / 3, places=2)

    def test_chain_between_pending_cross_owner_and_lost_end(self):
        p = self.start()
        self.choose(self.bar.rule, "Chain")
        self.w.select(self.g + ":Edge1")
        self.assertFalse(p.ok.isEnabled())
        self.w.select(self.low)
        self.assertTrue(p.collector.first)
        self.assertFalse(p.swept_guide_keys)
        self.w.select(self.g + ":Edge2")
        self.assertAlmostEqual(self.preview(p).Volume, 240 * 24)
        self.assertTrue(p.ok.isEnabled())
        uid = self.commit(p)
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(self.g, elements=segments((0, 12), (42, 56)))
        self.assertEqual(before, (self.d.state(), self.d.depth))
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 240 * 24)
        p = self.edit(uid)
        self.click(p.swept_rows["guide"].select)
        self.assertEqual(self.bar.rule.currentData(), "Chain")
        self.w.select(self.g + ":Edge1")
        self.assertFalse(p.ok.isEnabled())
        p.apply_now(True)
        self.assertIs(self.w.editor, p)
        self.click(self.bar.back)
        self.assertTrue(p.ok.isEnabled())
        self.w.selection.choose(self.g + ":Edge2", remove=True)
        self.assertFalse(p.swept_guide_keys)
        self.assertFalse(p.value("guide"))
        self.click(p.cancel)
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_replace_selected_section_and_guide_preserves_legacy_body_picker(self):
        stock = self.d.create("block", "Guide stock", length=6, width=8, height=15)
        self.ready()
        edge = next(i for i, edge in enumerate(self.d.active.shapes[stock].Edges, 1)
                    if abs(edge.Length - 15) < 1e-6)
        p = self.start()
        self.choose(self.bar.rule, "Connected")
        self.w.select(self.g + ":Edge1")
        self.assertAlmostEqual(self.preview(p).Volume, 240 * 24)
        self.click(p.pick_guide)
        self.w.select(f"{stock}:Edge{edge}")
        self.assertTrue(p.value("guide_edges"), self.w.prompt.text())
        self.assertNotIn("guide_keys", p.proposed)
        self.assertAlmostEqual(self.preview(p).Volume, 240 * 15)
        self.click(p.swept_rows["guide"].select)
        self.choose(self.bar.rule, "Single")
        self.w.select(f"{stock}:Edge{edge}")
        self.assertFalse(p.value("guide_edges"))
        self.assertTrue(p.proposed["guide_keys"])
        self.assertAlmostEqual(self.preview(p).Volume, 240 * 15)
        with self.assertRaises(ValueError):
            guide_path(dict(p.proposed, guide_edges=[[0, 0, 0]]), self.d.active.shapes, 0, 0.01)
        p.set_value("output", "Sheet")
        self.click(p.swept_rows["section"].select)
        self.choose(self.bar.rule, "Single")
        self.w.select(self.low)
        self.assertAlmostEqual(self.preview(p).Area, 20 * 15)
        self.choose(self.bar.rule, "Feature")
        self.w.select(self.profile)
        self.assertFalse(p.swept_keys)
        self.assertAlmostEqual(self.preview(p).Area, 64 * 15)
        self.click(p.cancel)

    def test_viewport_section_chain_waits_and_displays_exact_sheet(self):
        before = self.d.state(), self.d.depth
        p = self.task("sweep", section=self.profile, guide=self.g,
                      placement="On guide", output="Sheet")
        self.click(p.swept_rows["section"].select)
        self.choose(self.bar.rule, "Chain")
        self.tap((0, -6, 0))
        self.assertEqual(p.collector.first, self.low, self.w.prompt.text())
        self.w.confirm()
        self.assertEqual(p.active, "section")
        self.assertEqual(p.collector.first, self.low)
        self.tap((10, 0, 0))
        self.assertFalse(p.collector.first)
        self.assertEqual(len(p.swept_keys), 1)
        self.w.confirm()
        self.assertEqual(p.active, "guide")
        self.choose(self.bar.rule, "Tangent")
        self.w.select(self.g + ":Edge1")
        self.assertAlmostEqual(self.preview(p).Area, 32 * 24, places=4)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_stop_needs_pointer_and_replays_exact_same_sketch_cut(self):
        source = sketch(self.d, "Slit", (12, 12, 28, 12), (16, 9, 16, 15), (26, 9, 26, 15))
        guide = self.d.create("curve_line", "Guide", z2=24)
        self.ready()
        p = self.task("sweep", section=source, guide=guide, placement="On guide", output="Sheet")
        self.click(p.swept_rows["section"].select)
        self.choose(self.bar.rule, "Connected")
        p.collector.set_selection_options({"stop_at_intersection": True})
        self.w.select(source + ":Edge1")
        self.assertFalse(p.swept_keys)
        self.assertIn("position between", self.w.prompt.text())
        self.tap((20, 12, 0))
        self.assertAlmostEqual(self.preview(p).Area, 10 * 24)
        self.assertTrue(read(p.proposed["section_keys"][0])["row"]["stop_at_intersection"])
        uid = self.commit(p)
        fresh = reopen(self, self.d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 10 * 24)
