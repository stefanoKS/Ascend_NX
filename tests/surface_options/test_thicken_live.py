"""Offscreen Surface ribbon interactions with real preview and scene geometry."""

import unittest

from PySide6.QtWidgets import QToolButton
from FreeCAD import Vector
import Part

from core.cad_values import bounds
from core.frames import ABS
from . import test_thicken_options as old
from .test_thicken_intent import folded, rectangle, reopen


class Live(unittest.TestCase):
    setUpClass = classmethod(old.Panel.setUpClass.__func__)
    setUp = old.Panel.setUp
    tearDown = old.Panel.tearDown
    start = old.Panel.start
    hit = old.Panel.hit
    click = old.Panel.click
    preview = old.Panel.preview

    def fold(self, p, name):
        control = next(x for x in p.findChildren(QToolButton) if x.text().startswith(name))
        if not control.isChecked():
            self.click(control)

    def marked(self, uid):
        self.app.processEvents()
        return uid in [entry.uid for entry in self.w.view.scene.items]

    def test_grow_seed_in_view_reopen_and_change_rule(self):
        d = self.d
        uid = old.body(d, folded())
        first = next(f"Face{i}" for i, f in enumerate(d.active.shapes[uid].Faces, 1)
                     if bounds(f).XMax < 6)
        p = self.start(uid + ":" + first)
        p.set_value("distance", 1)
        self.preview(p, 50)
        p.set_value("face_rule", "Tangent faces")
        p.set_value("angle", "Smooth = 0.25 deg")
        self.app.processEvents()
        self.preview(p, 100)
        self.assertIn("(2)", p.wall_sources.list.item(0).text())
        self.click(p.review_faces)
        self.assertTrue(self.marked("_thicken_seeds"))
        self.assertTrue(self.marked("_thicken_related"))
        self.click(p.review_faces)
        self.assertFalse(self.marked("_thicken_related"))
        self.assertEqual(p.proposed["angle"], "Smooth")
        p.set_value("angle", "Smooth = -1 deg")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("angle", "Smooth = 0.25 deg")
        feature = p.change.uid
        self.click(p.ok)
        fresh = reopen(self, d)
        self.assertAlmostEqual(fresh.active.shapes[feature].Volume, 100)
        self.w.select(feature)
        self.w.command("edit")
        p = self.w.editor
        self.assertEqual(p.value("face_rule"), "Tangent faces")
        p.set_value("face_rule", "Connected faces")
        self.preview(p, 140)
        self.assertNotIn("angle", p.proposed)
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[feature].Volume, 100)

    def test_face_pick_connected_miter_and_pierce_member(self):
        d = self.d
        stock = old.add(d, "block", length=10, width=10, height=10)
        p = self.start(stock)
        self.w.view.orient(ABS)
        p.set_value("face_rule", "Connected faces")
        p.set_value("distance", 1)
        self.click(p.pick_face)
        self.hit((5, 5, 10), stock + ":Face6")
        self.preview(p, 728)
        self.assertEqual(p.proposed["face_rules"], ["Connected faces"])
        self.fold(p, "Piercing")
        s = p.wall_sets
        self.click(s.pick)
        self.w.select(stock + ":Face1")
        s.role.setCurrentIndex(1)
        self.preview(p, 584)
        self.assertEqual(p.proposed["pierce"], [[0, "Left"]])
        self.click(p.cancel)

    def test_replace_whole_sheet_and_recover_excluded_member(self):
        uid = old.body(self.d, folded())
        first = next(f"Face{i}" for i, f in enumerate(self.d.active.shapes[uid].Faces, 1)
                     if bounds(f).XMax < 6)
        last = next(f"Face{i}" for i, f in enumerate(self.d.active.shapes[uid].Faces, 1)
                    if bounds(f).ZMax > 1)
        p = self.start(uid)
        p.set_value("distance", 1)
        p.set_value("face_rule", "Tangent faces")
        self.click(p.pick_face)
        self.w.select(uid + ":" + first)
        self.assertEqual(len(p.wall_sources.value()), 1)
        self.preview(p, 100)
        p.set_value("face_rule", "Connected faces")
        self.preview(p, 140)
        self.fold(p, "Piercing")
        s = p.wall_sets
        self.click(s.pick)
        self.w.select(uid + ":" + last)
        s.role.setCurrentIndex(1)
        self.preview(p, 100)
        p.set_value("face_rule", "Tangent faces")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Previous face", s.face.currentText())
        s.role.setCurrentIndex(0)
        self.preview(p, 100)

    def test_off_face_boundary_marked_and_removed(self):
        sheet = old.plane(self.d)
        loop = old.body(self.d, Part.makeCircle(2, Vector(5, 5, .2)))
        p = self.start(sheet)
        self.fold(p, "Piercing")
        s = p.wall_sets
        self.click(s.pick_loop)
        self.w.select(loop)
        s.role.setCurrentIndex(1)
        self.assertFalse(p.ok.isEnabled())
        self.assertTrue(self.marked("_thicken_boundary_failure"))
        self.assertIn("Region boundary 1", p.feedback.text())
        s.role.setCurrentIndex(0)
        self.preview(p, 200)
        self.assertFalse(self.marked("_thicken_boundary_failure"))

    def test_free_edges_highlight_budget_and_restore(self):
        d = self.d
        a, b = old.plane(d), old.plane(d, 10.005)
        before = d.state(), d.depth
        p = self.start(a)
        self.click(p.pick_sheet)
        self.w.select(b)
        self.assertTrue(self.marked("_thicken_gashes"))
        self.assertIn("Outside", p.wall_alert.text())
        self.fold(p, "Settings")
        p.set_value("tolerance", "Clearance = .001 mm")
        self.preview(p, 400)
        self.assertTrue(self.marked("_thicken_gashes"))
        self.assertIn("0.005", p.wall_alert.text())
        self.assertEqual(len(p.wall_gashes), 1)
        self.assertFalse(p.fields["extend_repair"].isVisible())
        self.click(p.wall_review)
        self.assertTrue(self.marked("_thicken_gashes"))
        self.assertTrue(self.marked(a))
        self.click(p.wall_review)
        self.preview(p, 400)
        p.set_value("heal_gaps", True)
        self.assertTrue(p.fields["extend_repair"].isVisible())
        self.preview(p, 400)
        p.set_value("extend_repair", True)
        self.preview(p, 400.1)
        self.assertEqual((d.state(), d.depth), before)
        feature = p.change.uid
        self.click(p.ok)
        self.assertFalse(self.marked("_thicken_gashes"))
        self.assertAlmostEqual(bounds(d.active.shapes[b]).XMin, 10.005)
        self.w.select(feature)
        self.w.command("edit")
        p = self.w.editor
        self.assertTrue(p.value("extend_repair"))
        p.set_value("heal_gaps", False)
        self.preview(p, 400)
        self.assertNotIn("extend_repair", p.proposed)
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[feature].Volume, 400.1)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)

    def test_automatic_failed_face_excludes_other_island_and_recovers(self):
        d = self.d
        a, b = old.plane(d, 30), old.body(d, Part.makeCylinder(5, 10).Faces[0])
        p = self.start(a)
        self.click(p.pick_sheet)
        self.w.select(b)
        p.set_value("distance", "Depth = -6 mm")
        self.assertTrue(self.marked("_thicken_failures"))
        self.assertTrue(self.marked(a))
        self.assertFalse(self.marked(b))
        self.assertEqual([ref for ref, _ in p.wall_failures], [b + ":Face1"])
        self.assertIn("axis", p.feedback.text())
        self.assertFalse(p.ok.isEnabled())
        self.click(p.show_failure)
        self.assertNotIn(d.active.outputs[a]["name"] + " / ", p.feedback.text())
        p.set_value("distance", "Depth = 1 mm")
        self.assertFalse(self.marked("_thicken_failures"))
        self.assertTrue(p.ok.isEnabled())
        self.assertFalse(p.show_failure.isVisible())
        self.assertFalse(p.wall_failures)

    def test_one_imported_sheet_detects_both_free_edges_on_edit(self):
        owner = old.body(self.d, Part.makeCompound([Part.makePlane(10, 10),
                                                  Part.makePlane(10, 10, Vector(10.005, 0, 0))]))
        p = self.start(owner)
        self.assertTrue(self.marked("_thicken_gashes"))
        item = next(i for i in self.w.view.scene.items if i.uid == "_thicken_gashes")
        self.assertFalse(item.pickable)
        self.assertEqual(item.mesh.kind, "curve")
        self.assertEqual(set(item.mesh.edges), {1, 2})
        self.assertEqual(item.color, (1, .22, .03))
        self.fold(p, "Settings")
        p.set_value("tolerance", ".001 mm")
        p.set_value("heal_gaps", True)
        p.set_value("extend_repair", True)
        self.preview(p, 400.1)
        uid = p.change.uid
        self.click(p.ok)
        self.assertNotIn(owner, self.d.active.outputs)
        self.w.select(uid)
        self.w.command("edit")
        p = self.w.editor
        self.assertTrue(self.marked("_thicken_gashes"))
        self.click(p.wall_review)
        self.assertTrue(self.marked(owner))
        self.assertFalse(self.marked(uid))
        self.click(p.cancel)
        self.assertFalse(self.marked("_thicken_gashes"))
        self.assertTrue(self.marked(uid))

    def test_open_chain_retry_cancel_and_variable_set(self):
        d = self.d
        a = old.plane(d)
        curves = rectangle(d)
        d.parameter("Pad", "length", "4 mm")
        before = d.state(), d.depth
        p = self.start(a)
        self.fold(p, "Piercing")
        s = p.wall_sets
        c = s.chains
        previous = self.w.filter.currentData()
        c.method.setCurrentIndex(c.method.findData("curve"))
        self.click(c.add)
        self.assertFalse(p.ok.isEnabled())
        for uid in curves[:3]:
            self.w.select(uid)
        self.assertTrue(self.marked("_thicken_chain"))
        self.click(c.done)
        self.assertIn("Close", c.info.text())
        self.assertFalse(p.ok.isEnabled())
        self.click(c.back)
        self.assertEqual(len(c.members), 2)
        self.click(c.stop)
        self.assertEqual(previous, self.w.filter.currentData())
        self.preview(p, 200)
        self.assertFalse(self.marked("_thicken_chain"))
        self.click(c.add)
        for uid in curves:
            self.w.select(uid)
        self.click(c.done)
        self.preview(p, 168)
        self.assertEqual(s.role.currentText(), "Pierce")
        self.click(s.add)
        s.first.setText("Pad")
        s.second.setText("-1 mm")
        s.reverse.setChecked(True)
        self.preview(p, 248)
        self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual((d.state(), d.depth), before)
        feature = p.change.uid
        self.click(p.ok)
        self.w.select(feature)
        self.w.command("edit")
        edit = self.w.editor
        self.preview(edit, 248)
        box = edit.wall_sets.face
        box.setCurrentIndex(next(i for i in range(box.count()) if box.itemText(i).startswith("Chain")))
        self.assertTrue(edit.wall_sets.reverse.isChecked())
        self.assertEqual(edit.wall_sets.first.text(), "Pad")
        edit.wall_sets.role.setCurrentIndex(0)
        self.preview(edit, 200)
        self.assertNotIn("targets", edit.proposed)
        self.click(edit.cancel)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)

    def test_pick_face_perimeter_in_view_and_resize(self):
        d = self.d
        a = old.plane(d)
        stock = old.add(d, "block", x=2, y=2, z=-2, length=4, width=4, height=2)
        p = self.start(a)
        self.fold(p, "Piercing")
        c = p.wall_sets.chains
        c.method.setCurrentIndex(c.method.findData("Outer edges of faces"))
        self.w.view.orient(ABS)
        self.click(c.add)
        self.assertEqual(self.w.filter.currentData(), "face")
        self.hit((4, 4, 0), stock + ":Face6")
        self.assertEqual(len(c.members), 4, c.info.text())
        self.click(c.back)
        self.assertFalse(c.members)
        self.assertFalse(self.marked("_thicken_chain"))
        self.hit((4, 4, 0), stock + ":Face6")
        self.assertEqual(len(c.members), 4, c.info.text())
        self.click(c.done)
        self.preview(p, 168)
        self.assertEqual(p.proposed["targets"], [stock])
        feature = p.change.uid
        self.click(p.ok)
        d.revise(stock, width=5)
        self.assertAlmostEqual(d.active.shapes[feature].Volume, 160)

    def test_edge_loop_ambiguity_face_edges_and_mixed_chain(self):
        d = self.d
        sheet = old.plane(d)
        pad = old.body(d, Part.makePlane(4, 4, Vector(2, 2, 0)))
        block = old.add(d, "block", x=2, y=2, z=-2, length=4, width=4, height=2)
        curves = rectangle(d)
        p = self.start(sheet)
        self.fold(p, "Piercing")
        s = p.wall_sets
        c = s.chains
        c.method.setCurrentIndex(c.method.findData("Loop"))
        self.click(c.add)
        self.assertEqual(self.w.filter.currentData(), "edge")
        self.w.select(block + ":Edge1")
        self.assertFalse(c.members)
        self.assertIn("Outer Face Loop", c.info.text())
        self.w.select(pad + ":Edge1")
        self.assertEqual(len(c.members), 4, c.info.text())
        self.click(c.done)
        self.preview(p, 168)
        self.click(s.clear)
        self.preview(p, 200)
        c.method.setCurrentIndex(c.method.findData("Face edges"))
        self.click(c.add)
        self.w.select(pad + ":Face1")
        self.click(c.done)
        self.preview(p, 168)
        self.click(s.clear)
        c.method.setCurrentIndex(c.method.findData("edge"))
        self.click(c.add)
        self.w.select(curves[0] + ":Edge1")
        c.method.setCurrentIndex(c.method.findData("curve"))
        for uid in curves[1:]:
            self.w.select(uid)
        self.click(c.done)
        self.preview(p, 168)
        self.assertEqual(p.proposed["targets"], curves)
        self.assertTrue(p.proposed["boundary_chains"][0][0][1])

    def test_shared_region_set_inherits_expression_remove_one_and_replace(self):
        d = self.d
        sheet = old.plane(d)
        groups = [rectangle(d, x=x, y=2, size=2) for x in (1, 4, 7)]
        p = self.start(sheet)
        p.set_value("distance", "Gauge = 2 mm")
        self.fold(p, "Piercing")
        s = p.wall_sets
        c = s.chains
        c.method.setCurrentIndex(c.method.findData("curve"))

        def collect(owners):
            self.click(c.add)
            for owner in owners:
                self.w.select(owner)
            self.click(c.done)
            self.assertFalse(c.active, c.info.text())

        collect(groups[0])
        self.click(s.add)
        self.assertEqual(s.first.text(), "Gauge")
        s.first.setText("2 * Gauge")
        self.preview(p, 208)
        collect(groups[1])
        s.role.setCurrentIndex(2)
        self.preview(p, 216)
        chains = [i for i in range(s.face.count()) if s.face.itemText(i).startswith("Chain ")]
        self.assertEqual(len(chains), 2)
        self.assertTrue(all("2 * Gauge" in s.face.itemText(i) for i in chains))
        s.face.setCurrentIndex(chains[0])
        self.click(s.clear)
        self.preview(p, 208)
        self.assertEqual(p.proposed["targets"], groups[1])
        collect(groups[2])
        self.preview(p, 200)
        self.assertEqual(p.proposed["targets"], groups[1] + groups[2])
        uid = p.change.uid
        self.click(p.ok)
        d.parameter("Gauge", "length", "3 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 300)
