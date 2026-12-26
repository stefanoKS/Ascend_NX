"""U7 · configure chaining from the input row and persist the exact result."""

import unittest

import Part
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from core.design import index
from modeling.curve.path_selection import ordered_picks
from verification.actions import roundtrip, undo_redo
from . import test_curve_interaction as ui


class CurveModifiers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = ui.CurveInteraction.setUp
    tearDown = ui.CurveInteraction.tearDown
    task = ui.CurveInteraction.task
    click = ui.CurveInteraction.click
    tap = ui.CurveInteraction.tap
    line = ui.CurveInteraction.line
    ready = ui.CurveInteraction.ready
    commit = ui.CurveInteraction.commit
    edit = ui.CurveInteraction.edit

    def dialog(self, step, rule):
        self.click(step.more)
        dlg = step.options_dialog
        self.assertTrue(dlg.isVisible())
        dlg.rule.setCurrentIndex(dlg.rule.findData(rule))
        self.app.processEvents()
        self.assertEqual(dlg.rule.currentData(), rule)
        return dlg

    def test_small_window_tangent_options_cancel_then_apply_and_reopen(self):
        a = self.line("Start", -21, 0, 0, 0)
        b = self.line("Lead", 20, 1, 0, 0)  # 2.86 degrees, reversed
        self.w.resize(1024, 640)
        self.ready()
        before = self.d.state()
        p = self.task("composite")
        c = p.collector
        dlg = self.dialog(p.path_step, "Tangent")
        self.assertEqual(set(dlg.modifiers),
                         {"within_feature", "boundary_only", "follow_fillet", "tangent_angle",
                          "chain_between"})
        self.assertLess(dlg.width(), 768)
        self.assertLess(dlg.height(), 560)
        for entry in (*dlg.modifiers.values(), dlg.actions):
            self.assertTrue(entry.isVisible())
            self.assertTrue(dlg.rect().contains(entry.mapTo(dlg, entry.rect().bottomRight())))
        dlg.modifiers["tangent_angle"].setValue(3)
        dlg.modifiers["within_feature"].click()
        dlg.rule.setCurrentIndex(dlg.rule.findData("Connected"))
        self.assertNotIn("tangent_angle", dlg.modifiers)
        self.assertTrue(dlg.modifiers["within_feature"].isChecked())
        dlg.rule.setCurrentIndex(dlg.rule.findData("Tangent"))
        self.assertEqual(dlg.modifiers["tangent_angle"].value(), 3)
        self.click(dlg.actions.button(QDialogButtonBox.Cancel))
        self.assertEqual(c.rule, "Single")
        self.assertEqual(c.modifiers, {})
        dlg = self.dialog(p.path_step, "Tangent")
        dlg.modifiers["tangent_angle"].setValue(3)
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(c.modifiers, {"tangent_angle": 3})
        self.assertEqual(c.rule, "Tangent")
        self.assertFalse(p.value("sections"))
        self.tap((-12, 0, 0))
        self.assertEqual(p.value("sections"), [a, b], self.w.prompt.text())
        self.assertEqual(p.proposed["reversed_rows"], [2])
        uid = self.commit(p)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(p.value("sections"), [a, b])
        self.assertEqual(p.collector.rule, "Single")
        self.click(p.cancel)
        roundtrip(self.d)

    def test_angle_feature_limit_and_invalid_draft_are_atomic(self):
        a = self.line("First", -21, 0, 0, 0)
        b = self.line("Second", 0, 0, 20, 1)
        self.ready()
        before = self.d.state(), self.d.depth
        p = self.task("composite")
        c = p.collector
        self.assertEqual(c.selection_options(), ())
        c.choose_rule("Tangent")
        c.set_selection_options({"tangent_angle": 2})
        self.w.select(a)
        self.assertEqual(p.value("sections"), [a])
        for invalid in (-1, 90.1, float("nan"), float("inf"), True, "3"):
            with self.assertRaises(ValueError):
                c.set_selection_options({"follow_fillet": True, "tangent_angle": invalid})
            self.assertEqual(c.modifiers, {"tangent_angle": 2})
            self.assertEqual(p.value("sections"), [a])
        c.clear()
        c.choose_rule("Connected")
        for values in ({"follow_fillet": 1}, {"tangent_angle": 3}, {"unknown": False}):
            with self.assertRaises(ValueError):
                c.set_selection_options(values)
        c.set_selection_options({"within_feature": True})
        self.w.select(a)
        self.assertEqual(p.value("sections"), [a])
        c.clear()
        c.set_selection_options({"within_feature": False})
        self.w.select(a)
        self.assertEqual(p.value("sections"), [a, b])
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_follow_fillet_resolves_one_arc_and_rejects_two(self):
        a = self.line("Start", -19, 0, 0, 0)
        self.line("Straight alternative", 0, 0, 20, 0)
        b = self.d.create("curve_arc", "Fillet", x=0, y=5, radius=5, start=-90, end=0)
        end = self.line("Tangent exit", 5, 5, 5, 18)
        self.line("Branch on exit", 5, 5, 20, 5)
        self.ready()
        p = self.task("composite")
        c = p.collector
        c.choose_rule("Connected")
        self.w.select(a)
        self.assertFalse(p.value("sections"))
        self.assertIn("Branch", self.w.prompt.text())
        c.set_selection_options({"follow_fillet": True})
        self.w.select(a)
        self.assertEqual(p.value("sections"), [a, b, end], self.w.prompt.text())
        self.assertTrue(p.change, p.feedback.text())
        c.clear()
        c.choose_rule("Tangent")
        self.w.select(a)
        self.assertEqual(p.value("sections"), [a, b, end])
        self.click(p.cancel)
        self.d.create("curve_arc", "Second fillet", x=0, y=8, radius=8, start=-90, end=0)
        self.ready()
        p = self.task("composite")
        c = p.collector
        c.choose_rule("Connected")
        c.set_selection_options({"follow_fillet": True})
        self.w.select(a)
        self.assertFalse(p.value("sections"))
        self.assertIn("Branch", self.w.prompt.text())
        self.click(p.cancel)

    def sheet(self):
        stock = self.d.create("block", "Plate", length=30, width=20, height=10)
        sheet = self.d.create("extract_geometry", "Corner", target=stock, extract="Faces",
                              face=["Top", "Right"], join_faces=True, hide_original=True)
        shape = self.d.active.shapes[sheet]
        free, inside = [], []
        for i, edge in enumerate(shape.Edges, 1):
            faces = shape.ancestorsOfType(edge, Part.Face)
            (free if len(faces) == 1 else inside).append(f"Edge{i}")
        self.assertEqual((len(free), len(inside)), (6, 1))
        self.ready()
        return stock, sheet, free, inside[0]

    def test_boundary_limits_walk_before_any_branch_and_rejects_solid(self):
        stock, sheet, free, internal = self.sheet()
        p = self.task("composite")
        c = p.collector
        c.choose_rule("Connected")
        c.set_selection_options({"boundary_only": True})
        for invalid in (stock + ":Edge1", sheet + ":" + internal):
            with self.assertRaisesRegex(ValueError, "boundary edge"):
                ordered_picks(self.d.active.shapes, invalid, "Connected", boundary_only=True)
        self.w.select(sheet + ":" + internal)
        self.assertFalse(p.value("sections"))
        self.w.select(sheet + ":" + free[0])
        self.assertEqual(len(p.value("sections")), 6, self.w.prompt.text())
        self.assertEqual(len(set(p.proposed["section_keys"])), 6)
        uid = self.commit(p)
        self.assertTrue(self.d.active.shapes[uid].isClosed())
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 120)
        roundtrip(self.d)

    def test_boundary_of_face_with_hole_stays_on_picked_loop(self):
        face = Part.makePlane(30, 20).cut(Part.makeCylinder(4, 10, Part.Vertex(12, 9, -5).Point)).Faces[0]
        shapes = {"sheet": face}
        hole = next(f"sheet:Edge{i}" for i, edge in enumerate(face.Edges, 1) if edge.isClosed())
        outer = next(f"sheet:Edge{i}" for i, edge in enumerate(face.Edges, 1) if not edge.isClosed())
        self.assertEqual(ordered_picks(shapes, hole, "Connected", boundary_only=True), [(hole, False)])
        rim = ordered_picks(shapes, outer, "Connected", boundary_only=True)
        self.assertEqual(len(rim), 4)
        self.assertNotIn(hole, [key for key, _ in rim])

    def test_extract_hover_boundary_preview_matches_explicit_committed_selection(self):
        _, sheet, free, internal = self.sheet()
        self.w.select(sheet)
        before = self.d.state()
        p = self.task("extract_geometry/Edges")
        c = p.collector
        c.choose_rule("Connected")
        self.assertEqual(c.selection_options(), (("boundary_only", "Boundary Edges Only", False),))
        c.set_selection_options({"boundary_only": True})
        c.choose_rule("Single")
        seed = sheet + ":" + free[0]
        self.w.select(seed)
        bar = self.w.active_selection
        bar.offer(seed, QPoint(180, 140))
        self.assertTrue(bar.isVisible())
        bar.preview("Connected")
        self.assertEqual(bar.count.text(), "6")
        preview = {f"Edge{k}" for k in self.w.view.intent_preview[0][3]} | {free[0]}
        self.assertNotIn(internal, preview)
        self.assertEqual(preview, set(free))
        self.click(bar.buttons["Connected"])
        self.assertEqual(set(c.result), preview)
        self.assertEqual(len(p.value("edges")), 6)
        uid = self.commit(p)
        self.assertEqual(len(self.d.active.shapes[uid].Edges), 6)
        undo_redo(self.d, before)
        roundtrip(self.d)

    def test_detail_custom_angle_expands_before_commit_without_reexpansion_on_edit(self):
        stock = self.d.create("block", "Plate", length=30, width=20, height=10)
        corners = [[x, y, 5] for x in (0, 30) for y in (0, 20)]
        body = self.d.create("fillet", "Corners", target=stock, edges=corners, radius=3)
        self.ready()
        seed = next(i for i, edge in enumerate(self.d.active.shapes[body].Edges, 1)
                    if (edge.CenterOfMass - Part.Vertex(15, 0, 10).Point).Length < 1e-6)
        before = self.d.state()
        self.w.select(f"{body}:Edge{seed}")
        p = self.task("fillet", radius=.5)
        c = p.collector
        self.assertEqual([key for key, _, _ in c.selection_options()], ["tangent_angle"])
        c.set_selection_options({"tangent_angle": 1.25})
        self.assertEqual(len(c.result), 8)
        self.assertEqual(len(p.value("edges")), 1)
        self.assertEqual(len(p.proposed["edges"]), 8)
        self.assertNotIn("edge_rule", p.proposed)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            c.set_selection_options({"tangent_angle": 90})
        self.assertEqual(c.modifiers, {"tangent_angle": 1.25})
        self.assertEqual(len(p.proposed["edges"]), 8)
        uid = self.commit(p)
        args = index(self.d.design[self.d.target]["features"])[uid]["args"]
        self.assertNotIn("edge_rule", args)
        self.assertEqual(len(args["edges"]), 8)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(p.edge_rule.currentData(), "Single")
        self.assertEqual(len(p.collector.result), 8)
        self.assertEqual(len(p.value("edges")), 8)
        self.click(p.cancel)
        roundtrip(self.d)
