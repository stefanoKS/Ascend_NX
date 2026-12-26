"""Multi-edge single stations survive native save, reorder and recalculation."""

from unittest import TestCase

import Part
from FreeCAD import Vector
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from modeling.curve.path_token import station, path_token, indices, read
from tests.extents.test_section_intent import sketch
from tests.selection_rules.test_sweep_regions import reopen
from . import test_path_intent as old


class PathTokens(TestCase):
    def test_tolerance_and_true_chain_order(self):
        shape = Part.makePolygon([Vector(0, 0), Vector(4, 0), Vector(8, 1), Vector(8, 5)])
        source = {"p": shape}
        owner, token = path_token(source, "p:Edge1", "Tangent", tangent_angle=15)
        self.assertEqual(owner, "p")
        self.assertEqual(indices(shape, token), (1, 2))
        self.assertEqual(read(token)["angle_deg"], 15)
        path = station(shape, token)
        self.assertEqual(path.ShapeType, "Wire")
        self.assertAlmostEqual(path.Length, 4 + 17 ** 0.5)
        _, reversed_token = path_token(source, "p:Edge3", "Chain", reverse=True, end="p:Edge2")
        result = station(shape, reversed_token)
        self.assertAlmostEqual(result.OrderedEdges[0].firstVertex(True).Point.y, 5)
        self.assertAlmostEqual(result.OrderedEdges[-1].lastVertex(True).Point.x, 4)
        with self.assertRaises(ValueError):
            path_token(source, "p:Edge1", "Tangent", tangent_angle=12, end="p:Edge2")
        with self.assertRaises(ValueError):
            station(shape, token[:-1])
        with self.assertRaises(ValueError):
            station(shape, token.replace('"owners":[0]', '"owners":[0,1]'))

    def test_stop_inside_one_source_and_exclude_unrelated_edges(self):
        main = Part.makeLine(Vector(-10, 0), Vector(10, 0))
        cutter = Part.makeLine(Vector(4, -3), Vector(4, 3))
        shape = Part.makeCompound([main, cutter])
        _, token = path_token({"p": shape}, "p:Edge1", "Connected", stop_at_intersection=True,
                              pick=(6, 0, 0))
        self.assertAlmostEqual(station(shape, token).Length, 6)
        with self.assertRaises(ValueError):
            path_token({"p": main, "b": cutter}, "p", "Connected", visible=["b"],
                       stop_at_intersection=True, pick=(6, 0, 0))

    def test_station_stop_rejects_another_cut_from_the_same_sketch(self):
        def rail(*cuts):
            return Part.makeCompound([Part.makeLine(Vector(0, 0), Vector(12, 0)),
                                      *(Part.makeLine(Vector(x, -2), Vector(x, 2)) for x in cuts)])
        shape = rail(3, 8, 10)
        _, token = path_token({"p": shape}, "p:Edge1", "Connected",
                              stop_at_intersection=True, pick=(5, 0, 0))
        self.assertAlmostEqual(station(rail(8, 3), token).Length, 5)
        with self.assertRaisesRegex(ValueError, "intersection boundary"):
            station(rail(3, 10), token)


class PathChainUI(TestCase):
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
    setUp = old.PathIntent.setUp
    preview = old.PathIntent.preview
    verify_edit = old.PathIntent.verify_edit

    def lines(self):
        bottom = sketch(self.d, "Bottom", (-10, -6, 0, -6), (0, -6, 10, -6), (15, 15, 16, 15))
        top = sketch(self.d, "Top", (-10, 6, 0, 6), (0, 6, 10, 6), (15, 18, 16, 18))
        self.ready()
        return bottom, top

    def test_through_curves_named_addition_keeps_ordered_edge_handles(self):
        guide = self.d.create("curve_line", "Guide", x=-10, y=16, x2=10, y2=16, z2=0)
        self.ready()
        before = self.d.state()
        p = self.task("through_curves")
        row = p.input_rows.rows["sections"]
        self.click(row.pick)
        self.choose(self.bar.rule, "Single")
        self.tap((0, -6, 0))
        self.tap((0, 6, 0))
        old_rows = p.value("sections")
        old_refs = p.proposed["section_keys"]
        self.assertAlmostEqual(self.preview(p).Area, 240)
        self.click(row.more)
        dlg = row.options_dialog
        dlg.rule.setCurrentIndex(dlg.rule.findData("Feature"))
        available = {dlg.candidates.item(i).data(Qt.UserRole): dlg.candidates.item(i)
                     for i in range(dlg.candidates.count())}
        try:
            available[self.profile].setCheckState(Qt.Checked)
            self.click(dlg.actions.button(QDialogButtonBox.Ok))
            self.assertTrue(dlg.isVisible())
            self.assertIn("share an edge", dlg.problem.text())
            self.assertEqual(p.value("sections"), old_rows)
            self.assertEqual(p.collector.rule, "Single")
            available[self.profile].setCheckState(Qt.Unchecked)
            available[guide].setCheckState(Qt.Checked)
            self.click(dlg.actions.button(QDialogButtonBox.Ok))
            self.assertIsNone(QApplication.activeModalWidget())
        finally:
            if QApplication.activeModalWidget():
                QApplication.activeModalWidget().reject()
        self.assertEqual(p.value("sections"), [*old_rows, guide])
        self.assertEqual(p.proposed["section_keys"], [*old_refs, ""])
        self.assertEqual(p.proposed["sections"], [self.profile, self.profile, guide])
        self.assertEqual(p.collector.rule, "Feature")
        self.assertAlmostEqual(self.preview(p).Area, 440, places=4)
        self.verify_edit(p, before)

    def test_stale_mesh_menu_cannot_change_other_row_or_rule(self):
        p = self.task("curve_mesh", mesh_method="Fitted network", auto_orient=True)
        self.click(p.input_rows.rows["sections"].pick)
        self.choose(self.bar.rule, "Single")
        self.tap((0, -6, 0))
        self.tap((0, 6, 0))
        v = self.w.view
        self.w.context(v.mapToGlobal(v.rect().center()))
        self.app.processEvents()
        menu = self.w.popup
        back = next(a for a in menu.actions() if a.objectName() == "curve_undo")
        rules = next(a.menu() for a in menu.actions() if a.menu()
                     and a.menu().objectName() == "curve_mesh_rules")
        feature = next(a for a in rules.actions() if a.objectName() == "rule_Feature")
        menu.close()
        self.click(p.input_rows.rows["guides"].pick)
        self.choose(self.bar.rule, "Single")
        self.tap((-10, 0, 0))
        self.tap((10, 0, 0))
        original = p.inputs()
        self.assertAlmostEqual(self.preview(p).Area, 240)
        back.trigger()
        feature.trigger()
        self.app.processEvents()
        self.assertIn("selection has changed", self.w.prompt.text())
        self.assertEqual(p.inputs(), original)
        self.assertEqual(p.collector.rule, "Single")
        self.assertAlmostEqual(self.preview(p).Area, 240)
        self.click(p.cancel)

    def test_pending_chain_blocks_confirm_and_direct_apply_with_previous_result(self):
        before = self.d.state(), self.d.depth
        for op in ("composite", "through_curves"):
            self.ready()
            p = self.task(op)
            self.choose(self.bar.rule, "Single")
            self.w.select(self.low)
            self.w.select(self.right if op == "composite" else self.high)
            self.assertTrue(p.change, p.feedback.text())
            self.choose(self.bar.rule, "Chain")
            self.w.select(self.left)
            self.assertTrue(p.collector.pending_chain, self.w.prompt.text())
            self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
            self.w.confirm()
            p.apply_now(False)
            p.apply_now(True)
            self.assertIs(self.w.editor, p)
            self.assertEqual((self.d.state(), self.d.depth), before)
            self.click(self.bar.back)
            self.assertTrue(p.ok.isEnabled())
            self.click(p.cancel)

    def test_swept_and_mesh_pending_confirm_keeps_row_and_history(self):
        guide = self.d.create("curve_line", "Vertical", z2=24)
        before = self.d.state(), self.d.depth
        for op in ("swept", "curve_mesh"):
            self.ready()
            if op == "swept":
                p = self.task(op, sections=[self.profile], guides=[guide], placement="On guide")
                self.click(p.swept_rows["sections"].select)
            else:
                p = self.task(op, mesh_method="Fitted network", auto_orient=True)
                self.click(p.edge_collectors["section"])
                self.w.select(self.low)
                self.w.select(self.high)
                self.click(p.edge_collectors["guide"])
                self.w.select(self.left)
                self.w.select(self.right)
                self.click(p.edge_collectors["section"])
            self.assertTrue(p.change, p.feedback.text())
            self.choose(self.bar.rule, "Chain")
            self.w.select(self.low)
            self.assertTrue(p.collector.pending_chain, self.w.prompt.text())
            self.w.confirm()
            p.apply_now(True)
            self.assertIs(self.w.editor, p)
            self.assertTrue(p.collector.pending_chain)
            self.assertEqual(p.collector.field, "sections")
            self.assertEqual((self.d.state(), self.d.depth), before)
            self.click(p.cancel)

    def test_through_curves_bounded_tangent_reorders_as_one_station(self):
        bottom, top = self.lines()
        before = self.d.state()
        p = self.task("through_curves")
        self.choose(self.bar.rule, "Tangent")
        p.collector.set_selection_options({"chain_between": True, "tangent_angle": 0.1})
        for uid in (bottom, top):
            self.w.select(uid + ":Edge1")
            self.assertTrue(p.collector.first)
            self.assertFalse(p.ok.isEnabled())
            self.w.select(uid + ":Edge2")
            self.assertFalse(p.collector.first)
        self.assertEqual(len(p.value("sections")), 2)
        self.assertAlmostEqual(self.preview(p).Area, 240)
        self.assertEqual(p.proposed["sections"], [bottom, top])
        for key in p.proposed["section_keys"]:
            self.assertEqual(read(key)["row"]["rule"], "Tangent")
            self.assertAlmostEqual(read(key)["angle_deg"], 0.1)
        p.fields["sections"].move_item(-1)
        self.assertEqual(p.proposed["sections"], [top, bottom])
        self.assertAlmostEqual(self.preview(p).Area, 240)
        self.verify_edit(p, before)

    def test_mesh_single_and_connected_together_keep_station_order(self):
        bottom, top = self.lines()
        before = self.d.state()
        p = self.task("curve_mesh", mesh_method="Fitted network", auto_orient=True)
        self.click(p.edge_collectors["section"])
        self.choose(self.bar.rule, "Connected")
        self.w.select(bottom + ":Edge1")
        self.w.select(top + ":Edge1")
        self.assertEqual(len(p.value("sections")), 2)
        self.click(p.edge_collectors["guide"])
        self.w.select(bottom + ":Edge2")
        self.assertFalse(p.value("guides"))
        self.w.select(self.left)
        self.w.select(self.right)
        self.assertAlmostEqual(self.preview(p).Area, 240)
        self.assertEqual(p.proposed["sections"], [bottom, top])
        self.verify_edit(p, before)

    def test_swept_loop_tangent_spine_and_scaling_law(self):
        guide = self.d.create("sketch", "Axis", plane="ABS.ZX", elements=[
            dict(type="line", x=start, y=0, x2=end, y2=0)
            for start, end in ((0, 12), (12, 24), (35, 48))])
        self.ready()
        p = self.task("swept", sections=[], guides=[], placement="On guide", output="Solid")
        self.click(p.swept_rows["sections"].select)
        self.choose(self.bar.rule, "Loop")
        self.w.select(self.low)
        self.assertEqual(len(p.value("sections")), 1)
        self.click(p.swept_rows["guides"].select)
        self.choose(self.bar.rule, "Tangent")
        self.w.select(guide + ":Edge1")
        self.assertAlmostEqual(self.preview(p).Volume, 20 * 12 * 24, places=3)
        self.assertEqual(p.proposed["sections"], [self.profile])
        self.assertEqual(p.proposed["guides"], [guide])
        self.assertEqual(read(p.proposed["guide_keys"][0])["row"]["rule"], "Tangent")
        self.assertEqual(read(p.proposed["section_keys"][0])["row"]["rule"], "Loop")
        origin = p.swept_origins["section"]
        self.assertEqual(origin.menu.count(), 5)
        origin.menu.setCurrentIndex(2)
        origin.change()
        self.assertEqual(p.proposed["section_origins"], {"@section1": 2})
        p.set_value("end_scale", "2")
        self.assertAlmostEqual(self.preview(p).Volume, 20 * 12 * 24 * 7 / 3, places=2)
        uid = self.commit(p)
        p = self.edit(uid)
        self.assertEqual(p.proposed["section_origins"], {"@section1": 2})
        self.assertEqual(p.swept_origins["section"].menu.currentData(), 2)
        self.assertAlmostEqual(self.preview(p).Volume, 20 * 12 * 24 * 7 / 3, places=2)
        self.click(p.cancel)
        fresh = reopen(self, self.d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, 20 * 12 * 24 * 7 / 3, places=2)

    def test_cancel_pending_chain_and_refuse_cross_owner(self):
        a, b = self.lines()
        before = self.d.state(), self.d.depth
        p = self.task("through_curves")
        self.choose(self.bar.rule, "Chain")
        self.w.select(a + ":Edge1")
        self.w.select(b + ":Edge2")
        self.assertFalse(p.value("sections"))
        self.assertTrue(p.collector.first)
        self.click(self.bar.back)
        self.assertFalse(p.collector.first)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_composite_bounded_tangent_waits_for_endpoint(self):
        a, _ = self.lines()
        before = self.d.state()
        p = self.task("composite")
        self.choose(self.bar.rule, "Tangent")
        p.collector.set_selection_options({"chain_between": True})
        self.w.select(a + ":Edge1")
        self.assertFalse(p.value("sections") or p.ok.isEnabled())
        self.w.select(a + ":Edge2")
        self.assertAlmostEqual(self.preview(p).Length, 20)
        self.assertEqual(len(p.proposed["section_keys"]), 2)
        self.verify_edit(p, before)
