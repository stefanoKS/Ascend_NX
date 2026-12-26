"""Section command integration including pointer coordinates and transactional undo."""

from math import pi

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.selection_rules import test_sweep_regions as old
from ui.commands.extents import extent_sections as ui
from .test_section_intent import sketch


class SectionInteraction(old.Panel):
    open_project = old.RegionPicks.open_project
    camera = old.RegionPicks.camera
    pick = old.RegionPicks.pick
    preview = old.RegionPicks.preview

    def test_mixed_connected_real_hover_click_edit_remove_and_reopen(self):
        d = self.open_project()
        a = sketch(d, "Bottom", (0, 0, 6, 0))
        b = sketch(d, "Sides", (6, 4, 6, 0), (6, 4, 0, 4), (0, 4, 0, 0), (9, 0, 15, 0))
        self.w.sync()
        before = d.state(), d.depth
        p = self.panel("extrude", end=3)
        self.camera()
        p.collector.choose_rule("Connected")
        self.pick((3, 0, 0), hover=True)
        self.assertEqual({key for key, *_ in self.w.view.selection_marks}, {a, b}, self.w.prompt.text())
        self.pick((3, 0, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 72)
        self.assertEqual(p.edge_hover.count, 4)
        self.assertEqual(p.proposed["sections"], [b])
        self.assertNotIn("section_keys", p.proposed)
        self.assertEqual(before, (d.state(), d.depth))
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("edit", uid)
        self.assertAlmostEqual(self.preview(p).Volume, 72)
        self.assertEqual(p.value("extent_rule"), "Connected")
        self.assertEqual(p.edge_hover.count, 4)
        ui.remove(p, b + ":Edge1")
        self.assertFalse(p.value("section_keys") or p.change)
        self.click(p.cancel)
        fresh = old.reopen(self, d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, 72)

    def test_chain_between_pending_hover_and_reverse_on_known_rectangle(self):
        d = self.open_project()
        s = d.create("sketch", "Frame", plane="ABS.XY", elements=[
            dict(type="rectangle", x=0, y=0, width=6, height=4)])
        self.w.sync()
        before = d.state(), d.depth
        p = self.panel("extrude", end=2, output="Sheet")
        self.camera()
        p.collector.choose_rule("Chain")
        self.w.select(s + ":Edge1")
        self.assertEqual(p.edge_hover.pending, s + ":Edge1")
        self.assertFalse(p.change or p.ok.isEnabled())
        p.apply_now(True)
        self.assertIs(self.w.editor, p)
        ui.remove_last(p)
        self.assertFalse(p.edge_hover.pending)
        self.w.select(s + ":Edge1")
        p.edge_hover.hover(s + ":Edge2")
        self.assertEqual(sum(len(ids) for *_, ids in self.w.view.selection_marks), 2)
        self.w.select(s + ":Edge2")
        self.assertFalse(p.edge_hover.pending)
        self.assertAlmostEqual(self.preview(p).Area, 20)
        p.collector.flip()
        self.assertAlmostEqual(self.preview(p).Area, 40)
        self.assertTrue(p.proposed["section_intents"][0]["reverse"])
        self.assertEqual(before, (d.state(), d.depth))
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("edit", uid)
        self.assertEqual(p.value("extent_rule"), "Chain")
        self.assertTrue(dict((k, v) for k, _, v in p.edge_hover.selection_options())["reverse"])
        self.assertAlmostEqual(self.preview(p).Area, 40)
        self.click(p.cancel)

    def test_intersection_uses_pointer_span_and_retains_stop_sources(self):
        d = self.open_project()
        a = sketch(d, "Rail", (0, 0, 12, 0))
        b = sketch(d, "First stop", (3, -3, 3, 3))
        c = sketch(d, "Second stop", (8, -3, 8, 3))
        self.w.sync()
        p = self.panel("extrude", end=2, output="Sheet")
        self.camera()
        p.collector.choose_rule("Connected")
        p.collector.set_selection_options({"stop_at_intersection": True})
        with self.assertRaises(ValueError):
            p.collector.set_selection_options({"chain_between": True})
        self.pick((6, 0, 0), hover=True)
        ui.select(p, a + ":Edge1")
        self.assertFalse(p.value("section_keys"))
        self.assertIn("position between", self.w.prompt.text())
        self.pick((6, 0, 0))
        self.assertEqual(p.extent_owner, a, self.w.prompt.text())
        self.assertAlmostEqual(self.preview(p).Area, 10)
        self.assertEqual(set(p.proposed["sections"]), {b, c})
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("edit", uid)
        self.assertAlmostEqual(self.preview(p).Area, 10)
        self.assertIn(("stop_at_intersection", "Stop at Intersection", True),
                      p.edge_hover.selection_options())
        self.click(p.cancel)
        fresh = old.reopen(self, d)
        fresh.revise(c, plane_dx=2)
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 14)

    def test_shift_and_area_removal_do_not_add_unsupported_edges(self):
        d = self.open_project()
        a = sketch(d, "Two", (0, 0, 4, 0), (4, 0, 4, 4))
        b = sketch(d, "Third", (4, 4, 0, 4))
        self.w.sync()
        p = self.panel("extrude", end=2, output="Sheet")
        v = self.camera()
        p.collector.choose_rule("Single")
        p.collector.pick_group([a + ":Edge1", a + ":Edge2"], append=False, remove=False)
        self.assertAlmostEqual(self.preview(p).Area, 16)
        initial = p.value("section_keys")
        with self.assertRaises(ValueError):
            ui.batch(p, [b + ":Edge1", b + ":Edge19"], append=True, remove=False)
        self.assertEqual(p.value("section_keys"), initial)
        with self.assertRaises(ValueError):
            ui.remove(p, b + ":Edge1")
        p.collector.pick_group([b + ":Edge1"], append=True, remove=False)
        self.assertAlmostEqual(self.preview(p).Area, 24)
        p.collector.remove_last()
        self.assertAlmostEqual(self.preview(p).Area, 16)
        ui.begin(p)
        QTest.mouseClick(v, Qt.LeftButton, Qt.ShiftModifier, v.project((2, 0, 0)).toPoint())
        self.app.processEvents()
        self.assertAlmostEqual(self.preview(p).Area, 8)
        p.collector.clear("section_keys")
        self.assertFalse(p.change or p.value("section_keys"))
        self.click(p.cancel)

    def test_loop_and_whole_sketch_revolve(self):
        d = self.open_project()
        s = d.create("sketch", "Dual ring", plane="ABS.XY", elements=[
            dict(type="rectangle", x=x, y=0, width=2, height=3) for x in (2, 8)])
        self.w.sync()
        p = self.panel("revolve", end=180, axis="ABS.Y")
        self.camera()
        p.collector.choose_rule("Loop")
        self.w.select(s + ":Edge1")
        self.assertAlmostEqual(self.preview(p).Volume, 18 * pi)
        self.assertEqual(p.edge_hover.count, 4)
        ui.clear(p)
        p.collector.choose_rule("Feature")
        self.w.select(s)
        self.assertAlmostEqual(self.preview(p).Volume, 72 * pi)
        self.assertEqual(p.edge_hover.count, 8)
        self.click(p.cancel)

    def test_single_to_connected_keeps_seed_and_multiple_sources(self):
        d = self.open_project()
        a = sketch(d, "Horizontal", (0, 0, 5, 0))
        b = sketch(d, "Vertical", (5, 0, 5, 3))
        self.w.sync()
        p = self.panel("extrude", end=2, output="Sheet")
        p.collector.choose_rule("Single")
        self.w.select(a + ":Edge1")
        self.assertAlmostEqual(self.preview(p).Area, 10)
        p.collector.choose_rule("Connected")
        self.assertAlmostEqual(self.preview(p).Area, 16)
        self.assertEqual(p.proposed["sections"], [b])
        p.collector.set_selection_options({"within_feature": True})
        self.assertAlmostEqual(self.preview(p).Area, 10)
        self.assertNotIn("sections", p.proposed)
        p.collector.choose_rule("Single")
        self.assertAlmostEqual(self.preview(p).Area, 10)
        self.click(p.cancel)
