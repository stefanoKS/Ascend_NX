"""U7. Real command starts, support clicks, exact endpoint jets and curve intent."""

from math import dist
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu
from core import organize
from modeling.curves import endpoint
from tests.accept_curves.actions import NativeCase
from ui.selection.collectors import open_picker
from verification.actions import roundtrip, undo_redo
from . import test_panels


class SplineContinuity(NativeCase):
    def test_g0_follows_position_without_tangent(self):
        source = self.new("curve_arc", radius=5, start=-90, end=0)
        uid = self.new("studio_spline", points=[[1, 1, 1], [16, 0, 0]],
                       start_condition="Position", source=source)
        self.assertLess(dist(endpoint(self.shape(uid))[0], (5, 0, 0)), 1e-7)
        self.assertLess(dist(endpoint(self.shape(uid))[1], (1, 0, 0)), 1e-7)
        self.change(source, radius=7)
        self.assertAlmostEqual(self.shape(uid).Length, 9)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_g3_auto_degree_both_ends_reverse_and_rebuild(self):
        a = self.new("curve_arc", radius=5, start=-90, end=0)
        b = self.new("curve_arc", radius=3, x=4, y=10, start=0, end=90)
        uid = self.new(
            "studio_spline", points=[[5, 0, 0], [8, 5, 1], [7, 10, 0]],
            start_condition="Curvature derivative", source=a, influence=1.25,
            end_condition="Curvature derivative", second=b, end_influence=0.8,
        )

        def check(radius, sign):
            edge = self.shape(uid)
            self.assertEqual(edge.Curve.Degree, 4)
            for t, r, direction in zip(edge.ParameterRange, (radius, 3), (sign, 1)):
                _, first, second, third = edge.Curve.getD3(t)
                speed = first.Length
                self.assertLess(dist(first / speed, (0, direction, 0)), 1e-7)
                self.assertLess(dist(second / speed**2, (-1 / r, 0, 0)), 1e-7)
                self.assertLess(dist(third / speed**3, (0, -direction / r**2, 0)), 1e-7)

        check(5, 1)
        before = self.d.state()
        for invalid in (dict(degree=3), dict(closed=True), dict(source="")):
            with self.assertRaises(ValueError):
                self.d.revise(uid, **invalid)
            self.assertEqual(self.d.state(), before)
        self.change(a, radius=6)
        self.change(uid, reverse=True)
        check(6, -1)
        undo_redo(self.d, self.before)
        roundtrip(self.d)


class CurveInteraction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_panels.Panels.setUp
    tearDown = test_panels.Panels.tearDown
    task = test_panels.Panels.task
    click = test_panels.Panels.click
    tap = test_panels.Panels.tap
    commit = test_panels.Panels.commit
    edit = test_panels.Panels.edit

    def choose(self, box, data):
        index = box.findData(data)
        self.assertGreaterEqual(index, 0)
        if not box.view().isVisible():
            box.showPopup()
        self.app.processEvents()
        item = box.model().index(index, 0)
        box.view().scrollTo(item)
        rect = box.view().visualRect(item)
        QTest.mouseClick(box.view().viewport(), Qt.LeftButton, pos=rect.center())
        self.app.processEvents()
        self.assertEqual(box.currentData(), data)

    def line(self, name, x, y, x2, y2):
        return self.d.create("curve_line", name, x=x, y=y, z=0, x2=x2, y2=y2, z2=0)

    def context(self, point, modifiers=Qt.NoModifier):
        view = self.w.view
        QTest.mouseClick(view, Qt.RightButton, modifiers, pos=view.project(point).toPoint())
        self.app.processEvents()
        self.assertTrue(self.w.popup.isVisible())
        return self.w.popup

    def pick_menu(self, menu, name):
        action = next(a for a in menu.actions() if a.objectName() == name)
        self.assertTrue(action.isEnabled())
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
        self.app.processEvents()

    def ready(self):
        self.w.sync()
        self.w.select("")
        self.w.view.scale = 6
        self.app.processEvents()

    def chain(self):
        a = self.line("Lead", -24, 0, -8, 0)
        b = self.line("Reverse", 8, 0, -8, 0)
        c = self.line("Turn", 8, 0, 8, 12)
        self.ready()
        return a, b, c

    def test_start_empty_click_twice_preview_only_then_cancel(self):
        self.ready()
        before = self.d.state(), self.d.depth
        p = self.task("studio_spline")
        self.assertEqual(p.value("points"), [])
        self.assertFalse(p.grips.xyz)
        self.assertTrue(p.add_points.isChecked())
        self.assertFalse(p.change or p.ok.isEnabled() or p.apply.isEnabled())
        self.tap((-16, -5, 0))
        self.assertEqual(len(p.grips.xyz), 1)
        self.assertFalse(p.ok.isEnabled())
        self.tap((10, 5, 0))
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.grips.xyz), 2)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)
        self.assertIsNone(p.grips)

    def test_right_click_only_opens_menu_then_edit_at_point(self):
        self.ready()
        before = self.d.state()
        p = self.task("studio_spline")
        menu = self.context((-15, -4, 0))
        self.assertFalse(p.grips.xyz)
        self.pick_menu(menu, "spline_add")
        self.tap((0, 6, 0))
        self.tap((14, 0, 0))
        menu = self.context((-15, -4, 0))
        start = menu.findChild(QMenu, "spline_start_condition")
        self.assertIsNotNone(start)
        self.assertIsNone(menu.findChild(QMenu, "spline_end_condition"))
        self.assertTrue(any(a.text().startswith("G3") for a in start.actions()))
        self.assertEqual(p.fields["points"].rowCount(), 3)
        self.pick_menu(menu, "spline_comb")
        self.assertGreater(len(p.grips.samples), 30)
        menu = self.context((0, 6, 0), Qt.ControlModifier)
        self.assertIsNone(menu.findChild(QMenu, "spline_start_condition"))
        self.pick_menu(menu, "spline_delete")
        self.assertEqual(p.fields["points"].rowCount(), 2)
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def test_composite_right_click_rules_and_remove(self):
        a, b, c = self.chain()
        p = self.task("composite")
        self.tap((-16, 0, 0))
        menu = self.context((8, 6, 0))
        choices = menu.findChild(QMenu, "composite_rules")
        self.assertIsNotNone(choices)
        self.assertEqual(len(choices.actions()), self.w.intent.rule.count())
        self.assertEqual(p.value("sections"), [a])
        self.pick_menu(menu, "curve_undo")
        self.assertFalse(p.value("sections"))
        self.click(p.cancel)

    def test_start_with_g0_click_near_start_then_set_g3(self):
        source = self.line("Parent", -20, 2, 6, 2)
        self.ready()
        p = self.task("studio_spline")
        box = p.fields["start_condition"]
        self.assertEqual([box.itemText(i)[:2] for i in range(2, 6)], ["G0", "G1", "G2", "G3"])
        self.choose(box, "Position")
        self.assertFalse(p.add_points.isChecked())
        self.tap((-17, 2, 0))
        self.assertEqual(p.value("source"), source, self.w.prompt.text())
        self.assertEqual(p.value("contact"), "Start")
        self.assertEqual(p.grips.xyz, [(-20, 2, 0)])
        self.assertTrue(p.add_points.isChecked())
        self.tap((6, 18, 0))
        self.assertTrue(p.change, p.feedback.text())
        self.assertNotIn("influence", p.proposed)
        self.assertEqual(p.fields["points"].locked, {0})
        self.assertEqual(p.grips.constraints, {0: "G0"})
        self.choose(box, "Curvature derivative")
        self.assertEqual(p.grips.constraints, {0: "G3"})
        self.assertTrue(p.change, p.feedback.text())
        uid = self.commit(p)
        p = self.edit(uid)
        self.assertEqual(p.value("start_condition"), "Curvature derivative")
        self.assertEqual(p.fields["points"].rowCount(), 2)
        self.assertFalse(p.add_points.isChecked())
        self.click(p.cancel)
        roundtrip(self.d)

    def test_g1_end_first_inserts_interior_points_before_anchor(self):
        source = self.line("Parent", 12, 2, 25, 2)
        self.ready()
        p = self.task("studio_spline")
        self.choose(p.fields["end_condition"], "Tangent")
        self.tap((13, 2, 0))
        self.assertEqual(p.value("second"), source)
        self.tap((-16, 0, 0))
        self.tap((2, 6, 0))
        self.assertEqual(p.fields["points"].locked, {2})
        self.assertLess(dist(p.grips.xyz[-1], (12, 2, 0)), 1e-6)
        self.assertLess(dist(p.grips.xyz[1], (2, 6, 0)), 0.2)
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.spline_tools["clear"])
        self.assertFalse(p.grips.xyz)
        self.assertEqual(p.value("end_condition"), "Free")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)

    def test_first_free_point_then_end_match_and_change_contact(self):
        self.line("Parent", 12, 2, 25, 2)
        self.ready()
        p = self.task("studio_spline")
        self.tap((-16, 0, 0))
        self.choose(p.fields["end_condition"], "Position")
        self.tap((13, 2, 0))
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.grips.xyz), 2)
        self.assertLess(dist(p.grips.xyz[0], (-16, 0, 0)), 0.2)
        self.assertLess(dist(p.grips.xyz[-1], (12, 2, 0)), 1e-6)
        self.click(p.spline_tools["clear"])
        self.choose(p.fields["end_condition"], "Position")
        self.tap((13, 2, 0))
        p.set_value("contact2", "End")
        self.assertEqual(p.grips.xyz, [(25, 2, 0)])
        self.click(p.curve_buttons["second"])
        self.tap((13, 2, 0))
        self.assertEqual(p.grips.xyz, [(12, 2, 0)])
        self.assertFalse(p.change)
        self.click(p.cancel)

    def test_composite_floating_menu_connected_tangent_reedit_and_shift(self):
        a, b, c = self.chain()
        before = self.d.state()
        p = self.task("composite")
        bar = self.w.intent
        self.assertTrue(bar.isVisible())
        self.assertEqual(bar.rule.currentText(), "Single Curve")
        self.assertTrue(open_picker(p, "sections"))
        self.assertTrue(bar.rule.view().isVisible())
        self.choose(bar.rule, "Tangent")
        self.tap((-16, 0, 0))
        self.assertEqual(p.value("sections"), [a, b], self.w.prompt.text())
        self.assertEqual(p.proposed["reversed_rows"], [2])
        self.assertEqual(len(self.w.view.selection_marks), 2)
        self.click(bar.back)
        self.assertFalse(p.value("sections"))
        self.choose(bar.rule, "Connected")
        self.tap((-16, 0, 0))
        self.assertEqual(p.value("sections"), [a, b, c], self.w.prompt.text())
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, Qt.ShiftModifier, pos=v.project((8, 6, 0)).toPoint())
        self.app.processEvents()
        self.assertEqual(p.value("sections"), [a, b])
        self.choose(bar.rule, "Single")
        self.tap((8, 6, 0))
        self.assertTrue(p.change, p.feedback.text())
        self.click(bar.result)
        self.assertFalse(v.selection_marks)
        uid = self.commit(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 44)
        self.assertFalse(bar.isVisible())
        undo_redo(self.d, before)
        self.w.sync()
        p = self.edit(uid)
        self.assertTrue({a, b, c}.issubset(self.w.scene_ids))
        self.assertNotIn(uid, self.w.scene_ids)
        self.assertEqual(p.proposed["reversed_rows"], [2])
        self.click(p.cancel)
        self.assertNotIn(a, self.w.scene_ids)
        self.assertIn(uid, self.w.scene_ids)
        self.assertFalse(open_picker(p))
        roundtrip(self.d)

    def test_branch_rejected_and_two_click_chain_resolves(self):
        a, b, c = self.chain()
        self.line("Branch", -8, 0, -8, -12)
        self.ready()
        before = self.d.state()
        p = self.task("composite")
        self.choose(self.w.intent.rule, "Connected")
        self.tap((-16, 0, 0))
        self.assertFalse(p.value("sections"))
        self.assertIn("Branch", self.w.prompt.text())
        self.choose(self.w.intent.rule, "Chain")
        self.tap((-16, 0, 0))
        self.assertFalse(p.ok.isEnabled())
        self.assertTrue(self.w.intent.reverse.isVisible())
        self.tap((0, 0, 0))
        self.assertEqual(p.value("sections"), [a, b], self.w.prompt.text())
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.path_step.clear)
        self.assertFalse(p.value("sections"))
        self.assertFalse(self.w.view.selection_marks)
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def test_group_feature_face_and_outer_loop(self):
        a, b, c = self.chain()
        group = self.d.commit(organize.group(self.d, "Path", [a, b, c]))
        stock = self.d.create("block", "Stock", length=30, width=20, height=10)
        self.ready()
        p = self.task("composite")
        self.choose(self.w.intent.rule, "Group")
        self.w.select(group)
        self.assertEqual(p.value("sections"), [a, b, c], self.w.prompt.text())
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.path_step.clear)
        self.choose(self.w.intent.rule, "Feature")
        self.w.select(a + ":Edge1")
        self.assertEqual(p.value("sections"), [a])
        for rule in ("Perimeter", "Face edges"):
            self.click(p.path_step.clear)
            self.choose(self.w.intent.rule, rule)
            self.w.select(stock + ":Face6")
            self.assertEqual(len(p.value("sections")), 4, self.w.prompt.text())
            self.assertEqual(p.proposed["sections"], [stock] * 4)
            self.assertEqual(len(set(p.proposed["section_keys"])), 4)
            self.assertTrue(p.change, p.feedback.text())
        uid = self.commit(p)
        contour = self.d.active.shapes[uid]
        self.assertTrue(contour.isClosed())
        self.assertAlmostEqual(contour.Length, self.d.active.shapes[stock].Faces[5].OuterWire.Length)
        roundtrip(self.d)
