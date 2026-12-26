"""A whole sketch and one of its edges produce different, replayable inputs."""

from math import dist
import unittest

from PySide6.QtWidgets import QApplication
from verification.actions import roundtrip, undo_redo
from . import test_curve_interaction as ui


class PathIntent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    tearDown = ui.CurveInteraction.tearDown
    task = ui.CurveInteraction.task
    click = ui.CurveInteraction.click
    choose = ui.CurveInteraction.choose
    ready = ui.CurveInteraction.ready
    commit = ui.CurveInteraction.commit
    edit = ui.CurveInteraction.edit
    tap = ui.CurveInteraction.tap

    def setUp(self):
        ui.CurveInteraction.setUp(self)
        self.profile = self.d.create("sketch", "Frame", plane="ABS.XY",
                                     elements=[dict(type="rectangle", x=-10, y=-6,
                                                    width=20, height=12)])
        self.ready()
        edges = self.d.active.shapes[self.profile].Edges

        def ref(x, y):
            i = next(i for i, edge in enumerate(edges, 1)
                     if dist(edge.CenterOfMass, (x, y, 0)) < 1e-6)
            return f"{self.profile}:Edge{i}"

        self.low, self.high = ref(0, -6), ref(0, 6)
        self.left, self.right = ref(-10, 0), ref(10, 0)
        self.bar = self.w.intent

    def preview(self, p):
        self.assertTrue(p.change, p.feedback.text() + " · " + self.w.prompt.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def verify_edit(self, p, before):
        stored = p.proposed
        uid = self.commit(p)
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertTrue(p.change, p.feedback.text())
        for key in ("sections", "guides", "section_keys", "guide_keys", "source_key", "second"):
            if key in stored:
                self.assertEqual(p.proposed[key], stored[key])
        self.click(p.cancel)
        roundtrip(self.d)

    def test_divide_single_edge_or_whole_sketch(self):
        before = self.d.state()
        p = self.task("divide_curve", method="Percentages", percentages="20, 40")
        self.click(p.pick_edge)
        self.assertEqual(self.bar.rule.currentData(), "Single")
        self.tap((0, -6, 0))
        self.assertTrue(p.proposed.get("source_key"), self.w.prompt.text())
        self.assertAlmostEqual(self.preview(p).Length, 20)
        self.choose(self.bar.rule, "Feature")
        self.w.select(self.low)
        self.assertNotIn("source_key", p.proposed)
        self.assertAlmostEqual(self.preview(p).Length, 64)
        self.click(p.source_step.clear)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def test_bridge_one_edge_and_a_whole_feature_then_reopen(self):
        next_path = self.d.create("curve_line", "Next", x=20, y=0, x2=32, y2=0, z2=0)
        self.ready()
        before = self.d.state()
        p = self.task("bridge", continuity="G0")
        self.click(p.curve_buttons["source"])
        self.assertEqual(self.bar.rule.currentData(), "Single")
        self.tap((0, -6, 0))
        self.assertEqual(p.active, "second", self.w.prompt.text())
        self.assertEqual(self.bar.rule.currentData(), "Feature")
        self.w.select(next_path)
        self.preview(p)
        self.assertTrue(p.proposed["source_key"])
        self.assertNotIn("second_key", p.proposed)
        self.verify_edit(p, before)

    def test_through_curves_switch_rule_reorder_and_reopen(self):
        before = self.d.state()
        p = self.task("through_curves")
        self.assertEqual(self.bar.rule.currentData(), "Feature")
        self.assertIn("Chain Between", self.bar.rule.toolTip())
        self.assertGreaterEqual(self.bar.rule.findData("Chain"), 0)
        self.w.select(self.profile)
        self.assertEqual(p.value("sections"), [self.profile])
        self.click(self.bar.back)
        self.choose(self.bar.rule, "Single")
        self.tap((0, -6, 0))
        self.tap((0, 6, 0))
        self.assertEqual(p.proposed["sections"], [self.profile] * 2)
        self.assertAlmostEqual(self.preview(p).Area, 240)
        keys = p.proposed["section_keys"]
        self.assertEqual(len(set(keys)), 2)
        p.fields["sections"].move_item(-1)
        self.assertEqual(p.proposed["section_keys"], keys[::-1])
        self.assertAlmostEqual(self.preview(p).Area, 240)
        self.verify_edit(p, before)

    def test_curve_mesh_separate_collectors_and_review(self):
        before = self.d.state()
        p = self.task("curve_mesh", mesh_method="Fitted network", auto_orient=True)
        self.click(p.edge_collectors["section"])
        self.w.select(self.low)
        self.w.select(self.high)
        self.click(p.edge_collectors["guide"])
        self.assertEqual(self.bar.rule.currentData(), "Single")
        self.w.select(self.low)
        self.assertFalse(p.value("guides"))
        self.w.select(self.left)
        self.w.select(self.right)
        self.assertEqual(p.proposed["sections"], [self.profile] * 2)
        self.assertEqual(p.proposed["guides"], [self.profile] * 2)
        self.assertAlmostEqual(self.preview(p).Area, 240)
        self.assertTrue(self.bar.result.isChecked())
        self.click(self.bar.result)
        self.assertEqual(len(self.w.view.selection_marks), 2)
        self.click(self.bar.result)
        self.assertFalse(self.w.view.selection_marks)
        self.verify_edit(p, before)

    def test_swept_sketch_edge_with_feature_guide_reopens(self):
        guide = self.d.create("curve_line", "Guide", y=-6, y2=-6, z2=24)
        self.ready()
        before = self.d.state()
        p = self.task("swept", sections=[], guides=[], placement="On guide", output="Sheet")
        self.click(p.swept_rows["sections"].select)
        self.choose(self.bar.rule, "Single")
        self.w.select(self.low)
        self.click(p.swept_rows["guides"].select)
        self.assertEqual(self.bar.rule.currentData(), "Feature")
        self.w.select(guide)
        self.assertEqual(p.proposed["sections"], [self.profile])
        self.assertEqual(p.proposed["guides"], [guide])
        self.assertTrue(p.proposed["section_keys"][0])
        self.assertAlmostEqual(self.preview(p).Area, 480)
        self.verify_edit(p, before)
