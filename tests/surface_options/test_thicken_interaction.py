"""U15. Exercise the Surface ribbon, actual hits, disposable picks and exact wall."""

from math import pi, radians, tan

from FreeCAD import Vector
import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.cad_values import bounds
from core.design import packed_shape
from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from .test_thicken_intent import folded, rectangle, reopen
from .test_thicken_options import body, plane


def plate(length=20):
    return Part.makeBox(length, 20, 8).cut(Part.makeCylinder(3, 8, Vector(10, 10, 0)))


class ThickenInteraction(WindowCase):
    def start(self, selected=""):
        w = self.w
        w.resize(1400, 850)
        w.sync()
        w.view.orient(ABS)
        w.view.fit()
        w.select(selected)
        self.before = self.d.state(), self.d.depth
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.tabText(i) == "Surface"))
        self.pump()
        self.click(w.ribbon_buttons["thicken"])
        self.assertEqual(w.editor.kind, "thicken")
        return w.editor

    def press(self, widget, point, shift=False):
        modifier = Qt.ShiftModifier if shift else Qt.NoModifier
        QTest.mousePress(widget, Qt.LeftButton, modifier, pos=point)
        QTest.mouseRelease(widget, Qt.LeftButton, modifier, pos=point)
        self.pump()

    def hit(self, xyz, expected, shift=False):
        w = self.w
        point = w.view.project(xyz).toPoint()
        self.assertTrue(w.view.rect().contains(point))
        QTest.mouseMove(w.view, point)
        self.press(w.view, point, shift)
        popup = getattr(w, "popup", None)
        if popup and popup.isVisible():
            action = next(a for a in popup.actions() if a.data() == expected)
            self.press(popup, popup.actionGeometry(action).center())

    def choose(self, combo, value):
        index = next(i for i in range(combo.count()) if combo.itemData(i) == value)
        combo.showPopup()
        self.pump()
        view = combo.view()
        item = view.model().index(index, 0)
        view.scrollTo(item)
        self.press(view.viewport(), view.visualRect(item).center())
        self.assertEqual(combo.currentData(), value)

    def check_reference(self, dialog, uid):
        items = dialog.candidates
        item = next(items.item(i) for i in range(items.count()) if items.item(i).data(Qt.UserRole) == uid)
        items.scrollToItem(item)
        items.setCurrentItem(item)
        QTest.keyClick(items, Qt.Key_Space)
        self.pump()

    def preview(self, p, volume):
        self.assertIsNotNone(p.change, p.feedback.text())
        shape = p.change.model.parts[self.d.target].shapes[p.change.uid]
        shape.check(True)
        self.assertTrue(shape.isValid())
        self.assertAlmostEqual(shape.Volume, volume, 5)
        return shape

    def selected_faces(self, owner):
        return {(role, n) for uid, role, faces, _ in self.w.view.selection_marks
                if uid == owner for n in faces}

    def test_mixed_part_tangent_pick_overlap_shift_cancel_and_next_command(self):
        sheet = body(self.d, folded())
        body(self.d, Part.makeBox(10, 10, 10, Vector(20, 0, 0)))
        self.w.set_filter("solid")
        p = self.start()
        self.assertFalse(p.wall_sources.value())
        self.assertIsNone(p.change)
        self.assertEqual(self.w.filter.currentData(), "face")
        self.assertIs(self.w.intent.source_row(), p.wall_step)
        self.choose(self.w.intent.rule, "Tangent faces")
        self.hit((2.5, 5, 0), sheet + ":Face1")
        self.preview(p, 2 * 10 * 10)
        self.assertEqual(self.selected_faces(sheet), {("seed", 1), ("related", 2)})
        self.assertEqual(self.w.intent.total.text(), "2 faces")
        before = p.change, p.wall_sources.value(), p.wall_rules.copy(), p.proposed.copy()
        self.hit((7.5, 5, 0), sheet + ":Face2")
        self.assertIn("already selected", self.w.prompt.text())
        self.assertEqual((p.change, p.wall_sources.value(), p.wall_rules, p.proposed), before)
        self.click(self.w.intent.result)
        self.assertIn(sheet, self.w.scene_ids)
        self.assertNotIn(p.change.uid, self.w.scene_ids)
        self.assertFalse(p.dimensions.segments)
        self.assertIsNone(self.w.view.handle)
        self.click(self.w.intent.result)
        self.assertIn("distance", p.dimensions.segments)
        self.assertIsNotNone(self.w.view.handle)
        self.click(self.w.intent.result)
        self.hit((7.5, 5, 0), sheet + ":Face2", shift=True)
        self.assertEqual(p.wall_sources.value(), [])
        self.assertFalse(self.w.view.selection_marks)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertEqual(self.w.filter.currentData(), "solid")
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        next_panel = self.open("block")
        self.assertFalse(self.w.view.selection_marks)
        self.click(next_panel.cancel)

    def test_whole_folded_sheet_direction_apply_undo_reselect_consumed_parent(self):
        sheet = body(self.d, folded())
        p = self.start()
        self.assertEqual(p.wall_sources.value(), [sheet + ":"])
        # Two perpendicular strips of length 10 and 5 share a 2 × 2 corner.
        self.preview(p, (10 * 2 + 5 * 2 - 2 * 2) * 10)
        axis = self.w.view.handle.axis.z
        self.click(p.fields["reverse"])
        self.preview(p, (10 * 2 + 5 * 2 + 2 * 2) * 10)
        self.assertEqual(self.w.view.handle.axis.z, tuple(-v for v in axis))
        feature = p.change.uid
        self.click(p.apply)
        self.click(p.cancel)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.assertNotIn(sheet, self.d.active.outputs)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.d.redo()
        fresh = reopen(self, self.d)
        self.assertAlmostEqual(fresh.active.shapes[feature].Volume, 340)
        self.assertTrue(fresh.active.outputs[feature]["args"]["reverse"])
        self.w.sync()
        self.w.select(feature)
        edit = self.open("edit")
        self.click(edit.wall_step.clear)
        self.assertIn(sheet, self.w.scene_ids)
        self.assertNotIn(feature, self.w.scene_ids)
        self.click(edit.pick_face)
        self.hit((2.5, 5, 0), sheet + ":Face1")
        self.preview(edit, 100)
        self.click(edit.cancel)
        self.assertNotIn(sheet, self.w.scene_ids)
        self.assertIn(feature, self.w.scene_ids)
        self.assertAlmostEqual(self.d.active.shapes[feature].Volume, 340)

    def test_drilled_plate_growth_reverse_parent_resize_and_invalid_replacement(self):
        d = self.d
        owner = body(d, plate())
        faces = d.active.shapes[owner].Faces
        top = next(i for i, f in enumerate(faces, 1) if bounds(f).ZMin > 7.99)
        bottom = next(i for i, f in enumerate(faces, 1) if bounds(f).ZMax < .01)
        p = self.start()
        p.fields["distance"].selectAll()
        QTest.keyClicks(p.fields["distance"], "1")
        self.choose(self.w.intent.rule, "Tangent faces")
        self.hit((4, 5, 8), owner + f":Face{top}")
        self.assertEqual(self.selected_faces(owner), {("seed", top)})
        self.assertAlmostEqual(bounds(self.preview(p, 400 - 9*pi)).ZMax, 9)
        self.assertEqual(p.proposed["face_keys"], ["Top"])
        self.choose(self.w.intent.rule, "Adjacent faces")
        adjacent = {("seed" if i == top else "related", i) for i in range(1, 8) if i != bottom}
        self.assertEqual(self.selected_faces(owner), adjacent)
        original = (400 - 9*pi) * 8
        self.preview(p, (22**2 - 4*pi) * 9 - original)
        self.choose(self.w.intent.rule, "Connected faces")
        self.assertEqual(self.selected_faces(owner), adjacent | {("related", bottom)})
        self.preview(p, (22**2 - 4*pi) * 10 - original)
        self.click(p.fields["reverse"])
        self.preview(p, original - (18**2 - 16*pi) * 6)
        self.assertEqual((d.state(), d.depth), self.before)
        feature = p.change.uid
        self.click(p.ok)
        self.assertFalse(self.w.view.selection_marks)
        d.revise(owner, brep=packed_shape(plate(24)))
        volume = (24*20 - 9*pi) * 8 - (22*18 - 16*pi) * 6
        self.assertAlmostEqual(d.active.shapes[feature].Volume, volume)
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(owner, brep=packed_shape(Part.makeSphere(8)))
        self.assertEqual((d.state(), d.depth), before)
        fresh = reopen(self, d)
        self.assertEqual(fresh.active.outputs[feature]["args"]["face_rules"], ["Connected faces"])
        self.assertAlmostEqual(fresh.active.shapes[feature].Volume, volume)

    def test_options_preserve_order_and_filter_when_whole_sheet_overlaps_seed(self):
        sheet = body(self.d, folded())
        other = plane(self.d, 20)
        p = self.start(sheet)
        self.assertEqual(p.wall_sources.value(), [sheet + ":"])
        self.click(p.wall_step.more)
        dialog = p.wall_step.options_dialog
        self.choose(dialog.rule, "Tangent faces")
        self.assertEqual(dialog.type.currentData(), "face")
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(self.w.filter.currentData(), "face")
        self.assertIsNone(p.change)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("seed face", p.feedback.text())
        self.choose(self.w.intent.rule, "Faces")
        self.preview(p, 260)
        self.choose(self.w.intent.rule, "Tangent faces")
        self.hit((2.5, 5, 0), sheet + ":Face1")
        p.set_value("angle", "Smooth = .5 deg")
        self.preview(p, 200)
        before = p.wall_sources.value(), p.proposed.copy(), self.w.filter.currentData()
        self.click(p.wall_step.more)
        dialog = p.wall_step.options_dialog
        self.check_reference(dialog, sheet + ":")
        self.choose(dialog.type, "sheet")
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertIn("already selected", dialog.problem.text())
        self.assertEqual((p.wall_sources.value(), p.proposed, self.w.filter.currentData()), before)
        self.check_reference(dialog, sheet + ":")
        self.check_reference(dialog, other + ":")
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.wall_sources.value(), [*before[0], other + ":"])
        self.assertEqual(p.proposed["face_rules"], ["Tangent faces", "Faces"])
        self.assertEqual(p.proposed["angle"], "Smooth")
        self.assertEqual(self.w.filter.currentData(), "sheet")
        self.preview(p, 400)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_options_rule_only_cannot_overlap_an_existing_face_or_escape_to_chain(self):
        sheet = body(self.d, folded())
        p = self.start(sheet)
        self.click(p.pick_face)
        self.hit((2.5, 5, 0), sheet + ":Face1")
        self.hit((7.5, 5, 0), sheet + ":Face2")
        self.preview(p, 200)
        before = p.wall_sources.value(), p.proposed.copy()
        self.click(p.wall_step.more)
        dialog = p.wall_step.options_dialog
        self.choose(dialog.rule, "Tangent faces")
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertIn("already selected", dialog.problem.text())
        self.assertEqual((p.wall_sources.value(), p.proposed), before)
        self.assertEqual(p.value("face_rule"), "Faces")
        c = p.wall_sets.chains
        ok = dialog.actions.button(QDialogButtonBox.Ok)
        QTest.mousePress(ok, Qt.LeftButton)
        self.click(c.add)
        self.assertIs(self.w.intent.source_row(), c.step)
        self.assertFalse(ok.isEnabled())
        QTest.mouseRelease(ok, Qt.LeftButton)
        # A confirmation already queued before the active row changed is stale too.
        dialog.accept()
        self.pump()
        self.assertEqual(self.w.filter.currentData(), "edge")
        self.assertEqual(p.value("face_rule"), "Faces")
        self.click(c.stop)
        self.assertEqual((p.wall_sources.value(), p.proposed), before)
        self.click(p.cancel)

    def test_staged_tangent_limit_checks_the_other_seed_before_applying(self):
        hinge = Vector(5, 0, 0)
        leaf = Part.makePlane(5, 10, hinge)
        leaf.rotate(hinge, Vector(0, 1, 0), -15)
        shape = Part.makeCompound([Part.makePlane(5, 10), leaf])
        shape.sewShape(1e-7)
        sheet = body(self.d, shape.Shells[0])
        p = self.start(sheet)
        p.set_value("distance", 1)
        self.choose(self.w.intent.rule, "Tangent faces")
        p.set_value("angle", "14 deg")
        self.hit((1, 3, 0), sheet + ":Face1")
        self.preview(p, 50)
        self.hit((8, 7, .8), sheet + ":Face2")
        self.assertEqual(self.selected_faces(sheet), {("seed", 1), ("seed", 2)})
        before = p.change, p.wall_sources.value(), p.proposed.copy()
        self.click(p.wall_step.more)
        dialog = p.wall_step.options_dialog
        dialog.modifiers["tangent_angle"].setValue(16)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertIn("already selected", dialog.problem.text())
        self.assertEqual((p.change, p.wall_sources.value(), p.proposed), before)
        self.assertEqual(p.value("angle"), "14 deg")
        self.click(dialog.actions.button(QDialogButtonBox.Cancel))
        self.click(self.w.intent.back)
        self.assertEqual(self.w.intent.total.text(), "1 face")
        self.click(p.wall_step.more)
        dialog = p.wall_step.options_dialog
        dialog.modifiers["tangent_angle"].setValue(16)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(self.w.intent.total.text(), "2 faces")
        self.assertEqual(self.selected_faces(sheet), {("seed", 1), ("related", 2)})
        # Each leaf loses half the miter wedge at the crease.
        self.preview(p, 10 * (10 - tan(radians(7.5))))
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_edit_named_boundary_cannot_steal_another_regions_curve(self):
        d = self.d
        sheet = plane(d)
        a, b, other = [body(d, Part.makeCircle(r, Vector(x, y, 0)))
                       for r, x, y in ((1, 3, 3), (1, 7, 7), (1.5, 7, 3))]
        p = self.start(sheet)
        self.click(self.section(p, "Piercing and variable offsets"))
        s, c = p.wall_sets, p.wall_sets.chains
        self.choose(s.face, ("boundary", a))
        self.choose(s.role, 0)
        self.choose(s.face, ("boundary", b))
        self.click(s.add)
        s.first.setText("4 mm")
        self.preview(p, 200)
        self.choose(s.face, ("boundary", a))
        self.choose(c.method, "curve")
        self.click(c.edit)
        self.assertEqual(c.members, [(a, "")])
        self.click(c.step.clear)
        self.hit((8, 7, 0), b)
        self.click(c.done)
        self.assertTrue(c.active)
        self.assertIn("one treatment", c.info.text())
        self.assertFalse(p.ok.isEnabled())
        self.click(c.back)
        self.hit((8.5, 3, 0), other)
        self.click(c.done)
        self.assertEqual(s.role.currentText(), "Pierce")
        self.assertEqual(p.proposed["targets"], [other, b])
        self.assertEqual(p.proposed["regions"][0]["faces"], [["boundary", 1]])
        self.preview(p, 200 - 2.5*pi)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), self.before)

    def test_region_picks_remove_repair_cancel_and_edit_keep_variable_offsets(self):
        d = self.d
        sheet = plane(d)
        curves = rectangle(d)
        replacement = body(d, Part.makeCircle(1, Vector(7, 7, 0)))
        p = self.start(sheet)
        self.click(self.section(p, "Piercing and variable offsets"))
        s, c = p.wall_sets, p.wall_sets.chains
        self.choose(c.method, "curve")
        self.click(c.add)
        points = [(4, 2, 0), (6, 4, 0), (4, 6, 0), (2, 4, 0)]
        for point, curve in zip(points, curves):
            self.hit(point, curve)
        self.assertEqual(c.members, [(uid, "") for uid in curves])
        self.hit(points[1], curves[1], shift=True)
        self.assertEqual([k for k, _ in c.members], [curves[0], *curves[2:]])
        self.click(c.done)
        self.assertTrue(c.active)
        self.assertFalse(p.apply.isEnabled())
        self.hit(points[1], curves[1])
        self.click(c.done)
        self.preview(p, 168)
        self.click(s.add)
        s.first.setText("4 mm")
        s.second.setText("-1 mm")
        self.click(s.reverse)
        self.preview(p, 248)
        feature = p.change.uid
        self.click(p.ok)
        self.w.select(feature)
        p = self.open("edit")
        s, c = p.wall_sets, p.wall_sets.chains
        selector = next(s.face.itemData(i) for i in range(s.face.count()) if s.face.itemText(i).startswith("Chain"))
        self.choose(s.face, selector)
        before = d.state(), d.depth
        original = p.proposed.copy()
        self.click(c.edit)
        self.assertEqual(len(c.members), 4)
        self.choose(c.picks, 1)
        self.click(c.remove)
        self.assertEqual(len(c.members), 3)
        self.click(c.done)
        self.assertTrue(c.active)
        self.click(c.stop)
        self.assertEqual(p.proposed, original)
        self.assertEqual((d.state(), d.depth), before)
        self.assertEqual(s.face.currentData(), selector)
        self.click(c.edit)
        self.click(c.step.clear)
        self.choose(c.method, "curve")
        self.hit((8, 7, 0), replacement)
        self.click(c.done)
        self.assertFalse(c.active, c.info.text())
        self.assertEqual(p.proposed["targets"], [replacement])
        self.assertEqual(s.role.currentText(), "Set 1")
        self.assertTrue(s.reverse.isChecked())
        self.assertEqual((s.first.text(), s.second.text()), ("4 mm", "-1 mm"))
        self.preview(p, 200 + 3*pi)
        self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
        self.click(p.ok)
        self.assertEqual(d.depth, before[1] + 1)
        fresh = reopen(self, d)
        self.assertAlmostEqual(fresh.active.shapes[feature].Volume, 200 + 3*pi, 5)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
