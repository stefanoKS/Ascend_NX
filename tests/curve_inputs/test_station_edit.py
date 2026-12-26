"""Editing an ordered section series from the dialog and the actual viewport."""
from unittest import TestCase

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QToolButton

from tests.selection_rules.test_sweep_regions import reopen, args
from . import test_panels as panels
from . import test_path_intent as path


class EditRows(TestCase):
    setUpClass = classmethod(panels.Panels.setUpClass.__func__)
    setUp = panels.Panels.setUp
    tearDown = panels.Panels.tearDown
    task = panels.Panels.task
    click = panels.Panels.click
    tap = panels.Panels.tap
    commit = panels.Panels.commit
    edit = panels.Panels.edit
    preview = path.PathIntent.preview

    def part(self):
        d = self.d
        self.lines = [d.create("curve_line", "Line "+str(i),
                               x=-10, y=y, z=0, x2=10, y2=y, z2=0)
                      for i, y in enumerate((-9, 0, 9, -5))]
        self.w.sync()
        self.w.view.scale = 11
        self.app.processEvents()
        self.before = d.state(), d.depth
        p = self.task("through_curves", output="Sheet", section_match="Arc length")
        p.collector.arm_list("sections")
        self.tap((1, -9, 0))
        self.tap((1, 0, 0))
        self.assertAlmostEqual(self.preview(p).Area, 180)
        return p

    def action(self, p, name, key="sections"):
        button = p.fields[key].findChild(QToolButton, name+"_"+key)
        self.assertIsNotNone(button)
        self.assertTrue(button.isVisibleTo(p))
        self.assertTrue(button.isEnabled())
        self.assertFalse(button.icon().isNull())
        self.click(button)

    def test_replace_keeps_slot_other_members_and_undo_after_reopen(self):
        p = self.part()
        box = p.fields["sections"]
        box.list.setCurrentRow(0)
        self.action(p, "replace")
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        self.assertTrue(p.collector.pending_chain)
        self.tap((1, 0, 0))
        self.assertEqual(p.value("sections"), self.lines[:2])
        self.assertTrue(p.station_edit.replacing)
        self.assertFalse(p.ok.isEnabled())
        self.tap((1, -5, 0))
        self.assertFalse(p.collector.pending_chain)
        self.assertEqual(p.value("sections"), [self.lines[3], self.lines[1]])
        self.assertEqual(box.list.currentRow(), 0)
        self.assertAlmostEqual(self.preview(p).Area, 100.)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        uid = self.commit(p)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.d.redo()
        saved = reopen(self, self.d)
        self.assertAlmostEqual(saved.active.shapes[uid].Area, 100.)
        self.assertEqual(args(saved, uid)["sections"], [self.lines[3], self.lines[1]])

    def test_pending_replace_cannot_commit_and_cancel_restores_row(self):
        p = self.part()
        self.action(p, "replace")
        p.set_value("count", 9)
        p.apply_now(True)
        self.assertIs(self.w.editor, p)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.action(p, "replace")
        self.assertFalse(p.collector.pending_chain)
        self.assertEqual(p.value("sections"), self.lines[:2])
        self.assertAlmostEqual(self.preview(p).Area, 180)
        self.assertTrue(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_rejected_profile_restores_sources_and_sketch_reference_menu(self):
        # A closed circle cannot replace an open line in an open-section loft.
        circles = self.d.create("sketch", "Circles", plane="ABS.XY", elements=[
            dict(type="circle", x=0, y=-12, diameter=2),
            dict(type="circle", x=5, y=-12, diameter=2)])
        p = self.part()
        box = p.fields["sections"]
        box.list.setCurrentRow(0)
        initial = p.value("sections"), dict(box.options), dict(p.network_edges), box.menu.count()
        self.action(p, "replace")
        self.assertIn("1", p.station_edit.prompts["sections"].text())
        p.collector.choose_rule("Single")
        self.w.select(circles + ":Edge1")
        self.app.processEvents()
        self.assertEqual((p.value("sections"), box.options, p.network_edges, box.menu.count()), initial)
        self.assertTrue(p.station_edit.replacing)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.assertAlmostEqual(self.preview(p).Area, 180)
        self.action(p, "replace")
        self.assertFalse(p.station_edit.replacing)
        self.assertTrue(p.ok.isEnabled())
        self.click(p.cancel)

    def test_swept_clear_and_other_role_cannot_override_pending_replacement(self):
        p = self.part()
        self.click(p.cancel)
        p = self.task("swept", output="Sheet")
        p.collector.clear("sections")
        p.collector.arm_list("sections")
        self.tap((1, -9, 0))
        self.assertEqual(p.value("sections"), self.lines[:1])
        p.swept_rows["sections"].details.setChecked(True)
        p.swept_rows["sections"].select.click()
        self.action(p, "replace")
        self.assertFalse(p.swept_rows["sections"].clear.isEnabled())
        self.assertFalse(p.swept_rows["guides"].select.isEnabled())
        self.assertFalse(p.section_order.control.isEnabled())
        self.click(p.swept_rows["sections"].clear)
        self.assertEqual(p.value("sections"), self.lines[:1])
        self.action(p, "replace")
        self.assertFalse(p.station_edit.replacing)
        self.assertTrue(p.swept_rows["guides"].select.isEnabled())
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_middle_click_arms_another_section_instead_of_finishing_early(self):
        p = self.part()
        view = self.w.view
        QTest.mouseClick(view, Qt.MiddleButton, pos=view.project((-14, 3, 0)).toPoint())
        self.app.processEvents()
        self.assertIs(self.w.editor, p)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.assertFalse(p.collector.show_result)
        self.tap((1, 9, 0))
        self.assertEqual(p.value("sections"), self.lines[:3])
        self.assertAlmostEqual(self.preview(p).Area, 360.)
        self.click(p.cancel)

    def test_add_then_replace_a_consumed_section_on_edit(self):
        p = self.part()
        self.action(p, "add_new")
        self.tap((1, 9, 0))
        uid = self.commit(p)
        first = self.d.state(), self.d.depth
        self.assertNotIn(self.lines[0], self.w.scene_ids)
        p = self.edit(uid)
        p.fields["sections"].list.setCurrentRow(0)
        self.action(p, "replace")
        self.assertIn(self.lines[0], self.w.scene_ids)
        self.assertNotIn(uid, self.w.scene_ids)
        self.tap((1, -5, 0))
        self.assertEqual(p.value("sections"), [self.lines[3], *self.lines[1:3]])
        self.assertAlmostEqual(self.preview(p).Area, 280.)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), first)
        self.assertIn(uid, self.w.scene_ids)
        self.assertNotIn(self.lines[0], self.w.scene_ids)

    def test_input_review_respects_hidden_layers_after_consumption(self):
        from core.display import layer
        uid = self.commit(self.part())
        self.d.commit(layer(self.d, 8, target=self.lines[0]))
        self.w.sync()
        self.w.view.hidden_layers.add(8)
        before = self.d.state(), self.d.depth
        p = self.edit(uid)
        self.action(p, "replace")
        self.assertIn(self.lines[1], self.w.scene_ids)
        self.assertNotIn(self.lines[0], self.w.scene_ids)
        self.w.view.hidden_layers.remove(8)
        self.w.refresh_scene()
        self.assertIn(self.lines[0], self.w.scene_ids)
        self.assertEqual(self.w.scene_ids[self.lines[0]]["layers"], [8])
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_mesh_new_primary_and_cross_buttons_are_separate(self):
        p = self.part()
        self.click(p.cancel)
        p = self.task("curve_mesh")
        self.action(p, "add_new", "guides")
        self.assertEqual((p.active, p.collector.field), ("guides", "guides"))
        self.action(p, "add_new", "sections")
        self.assertEqual((p.active, p.collector.field), ("sections", "sections"))
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
