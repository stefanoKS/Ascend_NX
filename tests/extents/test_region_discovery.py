"""Pick a visible enclosed section without letting an implicit default steal it."""
from math import pi

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from tests.selection_rules import test_sweep_regions as base


def plate(x=16):
    return [
        dict(type="rectangle", x=0, y=0, width=40, height=24),
        dict(type="line", x=x, y=0, x2=x, y2=24),
        dict(type="circle", x=7, y=12, diameter=6),
    ]


class RegionDiscovery(base.Panel):
    open_project = base.RegionPicks.open_project
    camera = base.RegionPicks.camera
    pick = base.RegionPicks.pick
    preview = base.RegionPicks.preview
    overlays = base.RegionPicks.overlays

    def setup_part(self, *, overlap=False, plane="ABS.XY"):
        d = self.open_project()
        self.first = d.create("sketch", "Plate", plane=plane, elements=plate())
        box = dict(type="rectangle", x=0 if overlap else -20, y=0, width=17, height=21)
        self.second = d.create("sketch", "Spare", plane=plane, elements=[box])
        self.w.sync()
        return d

    def begin(self, selected=""):
        p = self.panel("extrude", selected, end=5)
        self.v = self.camera(scale=8)
        self.before = self.d.state(), self.d.depth
        p.collector.choose_rule("region_pick")
        self.app.processEvents()
        self.assertFalse(p.ok.isEnabled() or p.change)
        return p

    def test_one_click_other_visible_sketch_uses_its_cell_and_hole(self):
        d = self.setup_part()
        p = self.begin()
        self.assertEqual(p.value("section"), self.second)
        # An earlier window may have left the pointer on this same interior pixel.
        self.pick((11, -4, 0), hover=True)
        self.assertNotIn("_region_hover", self.overlays())
        self.pick((11, 8, 0), hover=True)
        self.assertIn("_region_hover", self.overlays())
        self.assertIn("_region_outline", self.overlays())
        self.assertIn("Plate", p.feedback.text())
        self.assertEqual(p.value("section"), self.second)
        self.assertEqual((d.state(), d.depth), self.before)
        self.pick((11, 8, 0))
        self.assertEqual(p.value("section"), self.first)
        self.assertAlmostEqual(self.preview(p).Volume, (16*24-9*pi)*5)
        self.assertFalse(self.overlays())
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.depth, self.before[1]+1)
        d.undo()
        self.assertEqual((d.state(), d.depth), self.before)
        d.redo()
        restored = base.reopen(self, d)
        self.assertEqual(base.args(restored, uid)["section"], self.first)
        self.assertAlmostEqual(restored.active.shapes[uid].Volume, (16*24-9*pi)*5)

    def test_preselection_locks_one_source_even_over_another_valid_cell(self):
        self.setup_part()
        p = self.begin(self.second)
        self.pick((11, 8, 0))
        self.assertFalse(p.change or p.apply.isEnabled())
        self.assertIn("outside", p.feedback.text().lower())
        self.assertEqual(p.value("section"), self.second)
        self.pick((-10, 10, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 17*21*5)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_suggestion_is_unpicked_and_choosing_same_combo_entry_locks_it(self):
        self.setup_part()
        p = self.begin()
        row = p.extent_rows["section"]
        field = p.fields["section"]
        label = p.form.labelForField(field)
        self.assertEqual((row.count.text(), row.indicator.text()), ("(0)", "✱"))
        self.assertEqual(row.details.text(), "▾")
        self.assertEqual(label.text(), "Suggested")
        self.pick((11, 8, 0), hover=True)
        self.assertEqual(row.count.text(), "(0)")
        self.assertEqual(field.currentData(), self.second)
        field.showPopup()
        self.app.processEvents()
        view = field.view()
        item = field.model().index(field.currentIndex(), 0)
        view.scrollTo(item)
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualRect(item).center())
        self.app.processEvents()
        self.assertIsNone(p.region_picker.search)
        self.assertEqual(label.text(), "Section")
        self.pick((11, 8, 0))
        self.assertFalse(p.ok.isEnabled() or p.change)
        self.assertEqual(row.count.text(), "(0)")
        self.pick((-10, 10, 0))
        self.assertEqual((row.count.text(), row.indicator.text()), ("(1)", "✓"))
        self.assertAlmostEqual(self.preview(p).Volume, 17*21*5)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_two_closed_interiors_require_an_explicit_quick_pick(self):
        self.setup_part(overlap=True)
        p = self.begin()
        self.pick((11, 8, 0), hover=True)
        self.assertNotIn("_region_hover", self.overlays())
        self.pick((11, 8, 0))
        self.assertFalse(p.change or p.ok.isEnabled())
        choices = {a.data(): a for a, _ in self.w.popup.candidates}
        self.assertEqual(set(choices), {self.first, self.second})
        self.w.popup.close()
        choices[self.first].trigger()
        self.app.processEvents()
        self.assertEqual(p.value("section"), self.first)
        self.assertAlmostEqual(self.preview(p).Volume, (16*24-9*pi)*5)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_quick_pick_cannot_land_in_a_different_cell_after_pan(self):
        self.setup_part(overlap=True)
        p = self.begin()
        self.pick((11, 8, 0))
        action = next(a for a, _ in self.w.popup.candidates if a.data() == self.first)
        self.w.popup.close()
        self.v.pan -= QPointF(19*self.v.scale, 0)
        action.trigger()
        self.app.processEvents()
        self.assertTrue(p.region_picker.running)
        self.assertFalse(p.change)
        self.pick((30, 8, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 2880)
        self.click(p.cancel)

    def test_hover_cache_respects_zoom_pan_filters_and_a_display_change(self):
        self.setup_part()
        p = self.begin()
        search = p.region_picker.search
        v = self.v
        pos = v.project((11, 6, 0))
        self.assertEqual(list(search.find(pos)), [self.first])
        self.assertEqual(list(search.profiles), [self.first])
        self.w.set_filter("face")
        self.assertEqual(search.find(pos), {})
        self.w.set_filter("all")
        v.pan += QPointF(21*v.scale, 0)
        self.assertEqual(list(search.find(pos)), [self.second])
        v.scale *= 1.5
        v.perspective = True
        self.w.display()
        self.assertEqual(list(search.find(v.project((11, 6, 0)))), [self.first])
        self.assertEqual(search.find(v.project((41, 6, 0))), {})
        self.click(p.cancel)

    def test_hidden_default_does_not_intercept_and_hover_cancel_is_lossless(self):
        self.setup_part(overlap=True)
        self.w.visibility("hide", targets=(self.second,))
        p = self.begin()
        previous = p.value("section")
        self.pick((11, 8, 0), hover=True)
        self.assertIn("_region_hover", self.overlays())
        self.click(p.pick_region)
        self.assertNotIn("_region_hover", self.overlays())
        self.assertEqual(p.value("section"), previous)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.click(p.pick_region)
        self.pick((11, 8, 0))
        self.assertEqual(p.value("section"), self.first)
        self.assertAlmostEqual(self.preview(p).Volume, (16*24-9*pi)*5)
        self.click(p.cancel)

    def test_after_clearing_section_click_directly_inside_other_cell(self):
        self.setup_part()
        p = self.panel("extrude", end=5)
        self.camera(scale=8)
        p.collector.clear("section")
        self.assertFalse(p.value("section"))
        self.click(p.pick_region)
        self.pick((30, 8, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 24*24*5)
        self.assertEqual(p.value("section"), self.first)
        self.click(p.cancel)

    def test_cancel_and_rearm_never_accepts_a_queued_interior(self):
        self.setup_part(overlap=True)
        p = self.begin()
        self.pick((11, 8, 0))
        self.assertFalse(p.change)
        menu = self.w.popup
        action = menu.candidates[0][0]
        QTest.keyClick(menu, Qt.Key_Escape)
        self.click(p.pick_region)
        self.click(p.pick_region)
        action.trigger()
        self.app.processEvents()
        self.assertTrue(p.region_picker.running)
        self.assertFalse(p.change or p.ok.isEnabled())
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.click(p.cancel)

    def test_cut_away_interior_never_becomes_a_selectable_ghost(self):
        self.setup_part()
        p = self.begin(self.first)
        self.v.set_clip(self.d.active.frames["ABS.YZ"], offset=16)
        self.app.processEvents()
        self.pick((30, 8, 0), hover=True)
        self.assertNotIn("_region_hover", self.overlays())
        self.pick((30, 8, 0))
        self.assertFalse(p.change)
        self.pick((11, 8, 0))
        self.assertAlmostEqual(self.preview(p).Volume, (16*24-9*pi)*5)
        self.click(p.cancel)

    def test_revolve_on_zx_uses_the_correct_plane_and_undo(self):
        d = self.setup_part(plane="ABS.ZX")
        p = self.panel("revolve", axis="ABS.Z", end=180)
        self.camera("ABS.ZX", scale=8)
        before = d.state(), d.depth
        p.collector.choose_rule("region_pick")
        self.pick((8, 0, 30))
        self.assertEqual(p.value("section"), self.first)
        self.assertAlmostEqual(self.preview(p).Volume, .5*pi*24**2*24)
        self.click(p.ok)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
