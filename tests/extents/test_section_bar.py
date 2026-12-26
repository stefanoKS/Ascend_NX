"""Active row, graphics toolbar and detailed selection use the same exact inputs."""
from math import sqrt

from core.design import packed_shape
from tests.selection_rules import test_sweep_regions as base
from .test_nx_edge_intent import elbow


class SectionBar(base.Panel):
    open_project = base.RegionPicks.open_project
    camera = base.RegionPicks.camera
    pick = base.RegionPicks.pick
    preview = base.RegionPicks.preview

    def open_bend(self):
        doc = self.open_project()
        wire = doc.create("imported", "Elbow", brep=packed_shape(elbow()))
        self.w.sync()
        p = self.panel("extrude", end=2, output="Sheet")
        self.camera()
        return p, wire

    def choose_rule(self, key, box=None):
        box = box or self.w.intent.rule
        i = box.findData(key)
        self.assertGreaterEqual(i, 0, key)
        self.assertFalse(box.itemIcon(i).isNull(), key)
        box.setCurrentIndex(i)
        self.app.processEvents()

    def test_section_row_offers_real_curve_rules_and_stages_settings(self):
        p, uid = self.open_bend()
        state = self.d.state(), self.d.depth
        row = p.extent_rows["section"]
        self.click(row.more)
        dlg = row.options_dialog
        for key in ("Infer", "Single", "Connected", "Feature", "Loop", "Chain", "Group",
                    "Face edges", "Outer edges of faces", "Perimeter", "Sheet edges", "Body edges",
                    "section_face", "region_pick"):
            i = dlg.rule.findData(key)
            self.assertGreaterEqual(i, 0, key)
            self.assertFalse(dlg.rule.itemIcon(i).isNull(), key)
        self.choose_rule("Tangent", dlg.rule)
        dlg.modifiers["tangent_angle"].setValue(17.5)
        dlg.reject()
        self.app.processEvents()
        self.assertNotEqual(p.value("extent_rule"), "Tangent")
        self.assertEqual((self.d.state(), self.d.depth), state)
        self.click(row.more)
        dlg = row.options_dialog
        self.choose_rule("Tangent", dlg.rule)
        dlg.modifiers["tangent_angle"].setValue(15.0)
        dlg.accept()
        self.app.processEvents()
        self.assertEqual(p.active, "section_keys")
        self.assertEqual(p.value("extent_rule"), "Tangent")
        self.assertEqual(self.w.intent.rule.currentData(), "Tangent")
        self.assertTrue(self.w.intent.options.isVisible())
        self.pick((2, 0, 0))
        self.assertAlmostEqual(self.preview(p).Area, 2*(4+sqrt(17)))
        self.assertEqual(p.edge_hover.count, 2)
        self.assertEqual(self.w.intent.total.text(), "2 edges")
        self.assertTrue(self.w.intent.back.isEnabled())
        self.click(self.w.intent.back)
        self.assertFalse(p.value("section_keys"))
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), state)

    def test_section_edge_row_intent_filter_and_shift_remove(self):
        p, uid = self.open_bend()
        self.click(p.extent_rows["section_keys"].select)
        self.choose_rule("Single")
        self.pick((2, 0, 0))
        self.assertAlmostEqual(self.preview(p).Area, 8)
        row = p.extent_rows["section_keys"]
        self.click(row.more)
        dlg = row.options_dialog
        self.assertEqual(dlg.rule.currentData(), "Single")
        self.assertEqual(dlg.type.findData("component"), -1)
        self.assertEqual(dlg.type.findData("solid"), -1)
        self.assertEqual(dlg.type.findData("annotation"), -1)
        self.choose_rule("Connected", dlg.rule)
        dlg.accept()
        self.app.processEvents()
        self.assertEqual(self.w.intent.rule.currentData(), "Connected")
        self.assertAlmostEqual(self.preview(p).Area, 2*(8+sqrt(17)))
        self.assertEqual(len(self.w.gestures.picks.current()), 3)
        self.click(row.select)
        self.w.selection.choose(uid + ":Edge999", remove=True)
        self.assertTrue(p.value("section_keys"))
        # Removing a member freezes the other two edges into a simple list.
        self.w.selection.choose(uid + ":Edge2", remove=True)
        self.assertEqual(set(p.edge_hover.member_ids), {uid + ":Edge1", uid + ":Edge3"})
        self.assertEqual(self.w.intent.rule.currentData(), "Single")
        self.assertAlmostEqual(self.preview(p).Area, 16)
        self.w.selection.choose(uid + ":Edge3", remove=True)
        self.w.selection.choose(uid + ":Edge1", remove=True)
        self.assertFalse(p.value("section_keys"))
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)

    def test_rule_does_not_consume_an_unrelated_input_or_a_stale_pick(self):
        p, uid = self.open_bend()
        self.choose_rule("Connected")
        self.pick((2, 0, 0))
        saved = p.value("section_keys")
        self.assertTrue(saved)
        self.click(p.extent_rows["direction"].select)
        self.assertEqual(p.active, "direction")
        self.assertIsNone(self.w.intent.target)
        self.assertFalse(self.w.intent.isVisible())
        self.assertIs(self.w.intent.pointer.source, p.extent_rows["direction"])
        p.collector.remove_last()
        p.collector.choose_rule("Single")
        self.assertEqual(p.value("extent_rule"), "Connected")
        self.assertEqual(p.value("section_keys"), saved)
        self.w.select("ABS.Z")
        self.assertEqual(p.value("direction"), "ABS.Z")
        self.assertEqual(p.value("section_keys"), saved)
        self.click(p.extent_rows["section_keys"].select)
        self.d.revise(uid, brep=packed_shape(elbow(2)))
        self.w.select(uid + ":Edge1")
        self.assertEqual(p.value("section_keys"), saved)
        self.click(p.cancel)

    def test_curve_type_filters_the_hit_on_a_multi_element_sketch(self):
        d = self.open_project()
        sid = d.create("sketch", "Mixed", plane="ABS.XY", elements=[
            dict(type="rectangle", x=0, y=0, width=10, height=8),
            dict(type="circle", x=5, y=4, diameter=2)])
        self.w.sync()
        p = self.panel("extrude", sid, end=2)
        v = self.camera()
        self.choose_rule("Single")
        self.click(self.w.intent.options)
        opts = p.extent_rows["section_keys"].options_dialog
        opts.type.setCurrentIndex(opts.type.findData("curve"))
        opts.subtype.setCurrentIndex(opts.subtype.findData("Circle"))
        opts.accept()
        self.app.processEvents()
        self.assertEqual(self.w.filters.rules, {"curve":{"Circle"}})
        self.assertEqual(v.candidates(v.project((5, 0, 0))), [])
        hits = v.candidates(v.project((6, 4, 0)))
        self.assertEqual(len(hits), 1, hits)
        self.assertTrue(hits[0].startswith(sid + ":Edge"))
        self.pick((6, 4, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 2*3.141592653589793)
        self.click(p.cancel)
        self.assertFalse(self.w.filters.rules)

    def test_infer_prefers_a_body_edge_to_its_owner_and_keeps_a_planar_face(self):
        d = self.open_project()
        plate = d.create("block", "Plate", length=10, width=8, height=5)
        self.w.sync()
        p = self.panel("extrude", end=3, output="Sheet")
        v = self.camera()
        self.choose_rule("Infer")
        edge_hits = v.candidates(v.project((5, 0, 5)))
        self.assertTrue(edge_hits)
        self.assertTrue(all(key.startswith(plate + ":Edge") for key in edge_hits), edge_hits)
        face_hits = v.candidates(v.project((5, 4, 5)))
        self.assertTrue(face_hits)
        self.assertTrue(all(key.startswith(plate + ":Face") for key in face_hits), face_hits)
        self.w.selection.choose(edge_hits[0])
        self.assertEqual(p.edge_hover.count, 1, self.w.prompt.text())
        self.assertAlmostEqual(self.preview(p).Area, 30)
        self.click(p.cancel)

    def test_axes_have_no_active_section_undo(self):
        d = self.open_project()
        ring = d.create("sketch", "Ring", plane="ABS.ZX", elements=[
            dict(type="rectangle", x=0, y=3, width=4, height=2)])
        self.w.sync()
        p = self.panel("revolve", ring, axis="ABS.Z", end=180)
        self.choose_rule("Connected")
        self.w.select(ring + ":Edge1")
        before = p.value("section_keys")
        self.assertTrue(before)
        self.click(p.extent_rows["axis"].select)
        self.assertIsNone(self.w.intent.target)
        self.assertIs(self.w.intent.pointer.source, p.extent_rows["axis"])
        self.w.intent.back.click()
        self.assertEqual(p.value("section_keys"), before)
        self.click(p.cancel)
