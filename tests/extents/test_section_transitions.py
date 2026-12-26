"""Offscreen section transitions must never promote an empty edge set to a whole solid."""

from math import pi

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.selection_rules import test_sweep_regions as base


class SectionTransitions(base.Panel):
    open_project = base.RegionPicks.open_project
    pick = base.RegionPicks.pick
    preview = base.RegionPicks.preview

    def sketch(self, *, split=False, turn=False):
        d = self.open_project()
        elements = [dict(type="rectangle", x=0, y=3 if turn else 0, width=40, height=24)]
        if split:
            elements.extend([dict(type="line", x=16, y=0, x2=16, y2=24),
                             dict(type="circle", x=7, y=12, diameter=6)])
        plane = "ABS.ZX" if turn else "ABS.XY"
        sid = d.create("sketch", "Profile", plane=plane, elements=elements)
        self.w.sync()
        self.w.view.orient(d.active.frames[plane])
        self.w.view.fit()
        self.app.processEvents()
        return sid

    def rule(self, value):
        box = self.w.intent.rule
        i = box.findData(value)
        self.assertGreaterEqual(i, 0, value)
        box.showPopup()
        menu = box.view()
        idx = box.model().index(i, 0)
        menu.scrollTo(idx)
        self.app.processEvents()
        QTest.mouseClick(menu.viewport(), Qt.LeftButton, pos=menu.visualRect(idx).center())
        self.app.processEvents()
        self.assertEqual(box.currentData(), value)

    def blocked(self, p):
        self.assertIsNone(p.change)
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        before = self.d.state(), self.d.depth
        p.apply_now()
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_pending_picks_release_preview_callouts_without_changing_preference(self):
        sid = self.sketch()
        p = self.panel("extrude", sid, end=5)
        v = self.w.view
        before = self.d.state(), self.d.depth
        self.assertTrue(p.show_dims.isChecked())
        start = v.dimensions.boxes["start"][0]
        self.assertTrue(start.isVisible())
        self.rule("Tangent")
        self.assertFalse(start.isVisible())
        self.assertFalse(v.dimensions.segments)
        self.assertIsNone(v.handle)
        self.assertTrue(p.show_dims.isChecked())
        self.rule("section")
        self.assertTrue(start.isVisible())
        self.assertAlmostEqual(self.preview(p).Volume, 4800)
        self.click(p.pick_boundary)
        self.assertFalse(start.isVisible())
        self.assertFalse(v.dimensions.segments)
        self.assertIsNone(v.handle)
        self.rule("section")
        self.assertTrue(start.isVisible())
        self.click(p.show_dims)
        self.rule("Chain")
        self.pick((26, 0, 0))
        self.assertTrue(p.edge_hover.pending)
        self.rule("section")
        self.assertFalse(p.show_dims.isChecked())
        self.assertFalse(start.isVisible())
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_empty_single_ok_cannot_commit_default_whole_sketch(self):
        sid = self.sketch()
        p = self.panel("extrude", sid, end=5)
        self.assertAlmostEqual(self.preview(p).Volume, 4800)
        before = self.d.state(), self.d.depth
        self.rule("Single")
        self.assertEqual(self.w.intent.total.text(), "0 edges")
        QTest.mouseClick(p.ok, Qt.LeftButton)
        self.app.processEvents()
        self.assertEqual(self.d.depth, before[1], "OK committed the unpicked 4800 mm³ sketch")
        self.assertIs(self.w.editor, p)
        self.blocked(p)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_revolve_empty_tangent_apply_and_axis_change(self):
        sid = self.sketch(turn=True)
        p = self.panel("revolve", sid, axis="ABS.Z", end=180)
        volume = 20*pi*(27**2 - 3**2)
        self.assertAlmostEqual(self.preview(p).Volume, volume)
        depth = self.d.depth
        self.rule("Tangent")
        QTest.mouseClick(p.apply, Qt.LeftButton)
        self.app.processEvents()
        self.assertEqual(self.d.depth, depth, "Apply revolved the unpicked profile")
        self.blocked(p)
        self.click(p.extent_rows["axis"].select)
        self.w.select("ABS.Z")
        self.blocked(p)
        self.click(p.extent_rows["section_keys"].select)
        self.rule("section")
        self.assertAlmostEqual(self.preview(p).Volume, volume)

    def test_chain_to_region_and_cancel_without_a_silent_whole_section(self):
        sid = self.sketch(split=True)
        p = self.panel("extrude", sid, end=5)
        before = self.d.state(), self.d.depth
        self.rule("Chain")
        self.pick((26, 0, 0))
        self.assertEqual(p.edge_hover.pending, sid + ":Edge1")
        self.blocked(p)
        self.rule("region_pick")
        self.assertFalse(p.edge_hover.pending)
        self.assertIsNotNone(p.region_picker.profile, p.feedback.text())
        self.assertTrue(p.extent_rows["section"].property("collecting"))
        self.assertIs(self.w.intent.pointer.source, p.extent_rows["section"])
        self.pick((16, 9, 0))
        self.blocked(p)
        self.pick((31, 9, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 2880)
        self.assertFalse(p.value("section_keys"))
        self.assertEqual(p.value("region"), "Inside point")
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_remove_seed_reselect_and_restore_explicit_whole_after_undo(self):
        sid = self.sketch()
        d = self.d
        before = d.state(), d.depth
        p = self.panel("extrude", sid, end=5)
        self.rule("Chain")
        self.pick((26, 0, 0))
        self.click(self.w.intent.back)
        self.assertFalse(p.edge_hover.pending)
        self.blocked(p)
        self.click(p.pick_region)
        self.click(p.pick_region)
        self.blocked(p)
        self.rule("Connected")
        self.pick((26, 0, 0))
        self.assertEqual(p.edge_hover.count, 4)
        self.assertIn("end", p.dimensions.segments)
        self.click(p.extent_rows["section_keys"].select)
        self.assertFalse(p.dimensions.segments)
        self.assertTrue(p.show_dims.isChecked())
        self.click(self.w.intent.back)
        self.blocked(p)
        self.assertEqual(self.w.intent.total.text(), "0 edges")
        self.assertNotIn("4 section edges", self.w.prompt.text())
        self.pick((26, 0, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 4800)
        self.assertIn("end", p.dimensions.segments)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.depth, before[1]+1)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        self.w.sync()
        fresh = base.reopen(self, d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, 4800)
        saved = base.args(fresh, uid)
        self.assertEqual(saved["section_intents"][0]["rule"], "Connected")
        p = self.panel("edit", uid)
        self.assertEqual(p.edge_hover.count, 4)
        self.click(self.w.intent.back)
        self.blocked(p)
        self.rule("section")
        self.assertAlmostEqual(self.preview(p).Volume, 4800)
        self.assertFalse(p.value("section_keys"))
        self.click(p.cancel)
        self.assertEqual(base.args(d, uid), saved)

    def test_subset_region_keeps_edges_until_explicit_complete_section(self):
        sid = self.sketch(split=True)
        p = self.panel("extrude", sid, end=5)
        self.rule("Single")
        self.pick((10, 12, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 45*pi)
        keys = p.value("section_keys")
        self.rule("region_pick")
        self.assertIn("Complete Section", self.w.intent.rule.toolTip())
        self.pick((31, 9, 0))
        self.blocked(p)
        self.assertEqual(p.value("section_keys"), keys)
        self.pick((7, 12, 0))
        self.assertEqual(p.value("section_keys"), keys)
        self.assertAlmostEqual(self.preview(p).Volume, 45*pi)
        self.rule("section")
        self.assertFalse(p.value("section_keys"))
        self.assertEqual(p.value("section"), sid)
        self.rule("region_pick")
        self.pick((4, 5, 0))
        self.assertAlmostEqual(self.preview(p).Volume, (16*24 - 9*pi)*5)
        self.assertFalse(p.proposed.get("section_keys"))

    def test_pending_chain_to_complete_section_and_face_pick(self):
        sid = self.sketch()
        plate = self.d.create("block", "Plate", length=40, width=24, height=4)
        self.w.sync()
        p = self.panel("extrude", sid, end=5)
        self.rule("Chain")
        self.w.select(sid + ":Edge1")
        self.assertTrue(p.edge_hover.pending)
        self.rule("section")
        self.assertFalse(p.edge_hover.pending)
        self.assertAlmostEqual(self.preview(p).Volume, 4800)
        self.click(p.pick_boundary)
        self.blocked(p)
        self.w.select(sid + ":Edge1")
        self.blocked(p)
        self.rule("Chain")
        self.w.select(sid + ":Edge1")
        self.rule("section_face")
        self.assertFalse(p.edge_hover.pending)
        self.blocked(p)
        self.w.select(plate + ":Face6")
        self.assertEqual(p.value("section"), plate + ".Top")
        self.assertAlmostEqual(self.preview(p).Volume, 4800)
        self.assertAlmostEqual(self.preview(p).BoundBox.ZMin, 4)

    def test_stale_menu_and_hidden_direction_do_not_change_section(self):
        sid = self.sketch()
        other = self.d.create("sketch", "Other", plane="ABS.XY", elements=[
            dict(type="circle", x=7, y=12, diameter=6)])
        self.w.sync()
        p = self.panel("extrude", sid, end=5)
        self.click(p.extent_rows["section_keys"].select)
        self.blocked(p)
        pointer = self.w.intent.pointer
        pointer.populate()
        action = next(a for a in pointer.menu.actions() if a.data() == "section")
        self.click(p.extent_rows["direction"].select)
        self.assertIsNone(self.w.intent.target)
        action.trigger()
        self.w.select("ABS.Z")
        self.assertEqual(p.value("direction"), "ABS.Z")
        self.blocked(p)
        p.set_value("vector_method", "Two Points")
        self.assertTrue(p.extent_rows["direction"].isHidden())
        self.w.select(other)
        self.assertEqual(p.value("section"), sid)
        p.set_value("vector_method", "Vector")
        p.set_value("end", 10)
        self.blocked(p)
        self.click(p.extent_rows["section"].select)
        self.w.select(other)
        self.assertEqual(p.value("section"), other)
        self.assertAlmostEqual(self.preview(p).Volume, 90*pi)

    def test_row_icons_and_active_region_survive_appearance_switch(self):
        from ui.selection.selection_art import rule_icon

        sid = self.sketch()
        p = self.panel("extrude", sid, end=5)
        self.rule("region_pick")
        section = p.extent_rows["section"]
        for language, theme in (("en", "light"), ("ja", "dark"), ("en", "light")):
            self.w.appearance.apply(language, theme)
            self.app.processEvents()
            for key, rule in (("section", "region_pick"), ("section_keys", "Single")):
                button = p.extent_rows[key].select
                self.assertFalse(button.icon().isNull())
                expected = rule_icon(rule, theme == "dark", family="section")
                self.assertEqual(button.icon().pixmap(16).toImage(), expected.pixmap(16).toImage())
            self.assertTrue(section.property("collecting"))
            self.assertIn("#ffda59", section.styleSheet().lower())
            self.assertEqual(section.select.text(), self.w.tabs.caption("Pick inside region"))
        self.pick((26, 10, 0))
        self.assertEqual(section.select.text(), section.title)
        self.assertAlmostEqual(self.preview(p).Volume, 4800)

    def test_narrow_region_controls_and_rule_icons(self):
        sid = self.sketch(split=True)
        p = self.panel("extrude", sid, end=5)
        self.assertEqual(p.extent_rows["section"].select.property("artKey"), "section")
        for rule in ("Connected", "Tangent", "Chain"):
            self.rule(rule)
            self.assertEqual(p.extent_rows["section_keys"].select.property("artKey"), rule)
        self.rule("section_face")
        self.assertEqual(p.extent_rows["section"].select.property("artKey"), "section_face")
        self.rule("region_pick")
        self.pick((3, 6, 0))
        self.click(p.region_cells.toggle)
        self.assertEqual(p.extent_rows["section"].select.property("artKey"), "region_toggle")
        self.pick((31, 11, 0))
        self.assertAlmostEqual(self.preview(p).Volume, (40*24 - 9*pi)*5)
        for width in (305, 282, 380):
            self.w.command_host.resize(width, 560)
            for lang, theme in (("ja", "dark"), ("en", "light")):
                self.w.appearance.apply(lang, theme)
                for _ in range(3):
                    self.app.processEvents()
                sizes = {k: row.minimumSizeHint().width() for k, row in p.extent_rows.items()
                         if row.isVisible()}
                self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0, (width, lang, sizes))
                for key in ("section", "sections", "section_keys"):
                    row = p.extent_rows[key]
                    button = row.select
                    self.assertEqual(button.accessibleName(), row.title)
                    self.assertIn(self.w.tabs.caption(row.title), button.toolTip())
                    icon = 0 if button.icon().isNull() else button.iconSize().width() + 4
                    needed = button.fontMetrics().horizontalAdvance(button.text()) + icon + 4
                    self.assertLessEqual(needed, button.width(), (key, width, lang, button.text()))
                    if width == 380:
                        self.assertEqual(button.text(), self.w.tabs.caption(row.title))

    def test_hidden_list_cannot_release_obligation_during_numeric_edit(self):
        sid = self.sketch()
        p = self.panel("extrude", sid, end=5)
        self.rule("Connected")
        self.click(p.extent_rows["section"].details)
        source = p.fields["section"]
        self.assertFalse(source.isVisibleTo(p))
        source.activated.emit(source.currentIndex())
        self.blocked(p)
        QTest.mouseClick(p.fields["end"], Qt.LeftButton)
        p.set_value("end", 3)
        self.blocked(p)
        self.pick((26, 0, 0))
        self.assertEqual(p.edge_hover.count, 4)
        self.assertAlmostEqual(self.preview(p).Volume, 2880)

    def test_rejected_edge_does_not_discard_explicit_supplemental_curves(self):
        d = self.open_project()
        first = d.create("curve_circle", "First", x=-5, radius=2)
        second = d.create("curve_circle", "Second", x=5, radius=1)
        self.w.sync()
        p = self.panel("extrude", first, end=4)
        self.click(p.extent_rows["sections"].select)
        self.w.select(second)
        self.assertAlmostEqual(self.preview(p).Volume, 20*pi)
        self.click(p.extent_rows["section_keys"].select)
        self.w.select(first + ":Edge999")
        self.blocked(p)
        self.rule("section")
        self.assertEqual(p.value("sections"), [second])
        self.assertAlmostEqual(self.preview(p).Volume, 20*pi)
        uid = p.change.uid
        self.click(p.ok)
        d.revise(second, radius=3)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 52*pi)
