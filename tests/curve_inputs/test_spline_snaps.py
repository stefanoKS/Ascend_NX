"""U21 · Real oblique Studio Spline picks and native association to trimmed curves."""
from math import dist, hypot
import unittest
import json

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from core.design import index
from core.frames import ABS, dot
from tests.command_windows.test_host import WindowCase
from tests.curve_inputs import test_panels
from tests.sketch_workflow import test_sketch_session
from verification.actions import roundtrip


class SplineSnaps(unittest.TestCase):
    setUpClass = classmethod(test_panels.Panels.setUpClass.__func__)
    tearDown = test_panels.Panels.tearDown
    task = test_panels.Panels.task
    click = test_panels.Panels.click
    commit = test_panels.Panels.commit
    edit = test_panels.Panels.edit

    def setUp(self):
        test_panels.Panels.setUp(self)
        d = self.d
        self.plane = d.add("plane", "Raised", mode="offset", plane="ABS.XY", distance=5)
        self.circle = d.create("sketch", "Wheel", plane=self.plane, elements=[
            dict(type="circle", x=0, y=0, diameter=20)])
        self.line = d.create("curve_line", "Rail", x=-10, y=-20, z=5, x2=10, y2=-20, z2=5)
        self.w.sync()
        v = self.w.view
        v.orient(ABS)
        v.orbit((0, 0, 5), 47, 49)
        v.fit()
        self.app.processEvents()
        self.before = d.state(), d.depth

    def move(self, point):
        view = self.w.view
        pos = view.project(point).toPoint()
        self.assertTrue(view.rect().contains(pos))
        QTest.mouseMove(view, pos + (QPointF(3, 12).toPoint()))
        QTest.mouseMove(view, pos)
        self.app.processEvents()
        return pos

    def press(self, p, point, kind="", modifiers=Qt.NoModifier):
        view = self.w.view
        pos = self.move(point)
        if kind:
            self.assertIsNotNone(p.grips.snap, (point, kind, p.window.prompt.text()))
            self.assertEqual(p.grips.snap.kind, kind)
            self.assertEqual(view.hover, p.grips.snap.uid)
            if p.grips.bar.mode != "center":  # A rim click explicitly names its distant center.
                self.assertLess((view.project(p.grips.snap.xyz) - QPointF(pos)).manhattanLength(), 11)
        QTest.mousePress(view, Qt.LeftButton, modifiers, pos)
        QTest.mouseRelease(view, Qt.LeftButton, modifiers, pos)
        self.app.processEvents()

    def test_oblique_center_rim_endpoint_and_midpoint_then_edit_reopen(self):
        p = self.task("studio_spline")
        table = p.fields["points"]
        expected = [((0, 0, 5), "center"), ((6, 8, 5), "curve"),
                    ((10, -20, 5), "end"), ((0, -20, 5), "mid")]
        for i, (point, kind) in enumerate(expected):
            self.press(p, point, kind)
            self.assertEqual(table.rowCount(), i+1)
            self.assertEqual((self.d.state(), self.d.depth), self.before)
            actual = p.grips.xyz[i]
            if kind == "curve":
                self.assertAlmostEqual(actual[2], 5)
                self.assertAlmostEqual(hypot(*actual[:2]), 10, places=7)
                self.assertLess(dist(actual, point), .2)
            else:
                self.assertLess(dist(actual, point), 1e-8)
        uid = self.commit(p)
        d = self.d
        self.assertEqual(set(d.active.parents[uid]), {self.circle, self.line})
        self.assertEqual(d.depth, self.before[1]+1)
        self.assertEqual(len(index(d.design[d.target]["features"])[uid]["args"]["curve_snaps"]), 4)
        roundtrip(d)
        d.edit(self.plane, distance=7)
        d.revise(self.circle, elements=[dict(type="circle", x=2, y=1, diameter=24)])
        self.w.sync()
        edit = self.edit(uid)
        self.assertLess(dist(edit.grips.xyz[0], (2, 1, 7)), 1e-8)
        self.assertAlmostEqual(dist(edit.grips.xyz[1], (2, 1, 7)), 12, places=6)
        self.assertEqual(edit.fields["points"].locked, {0, 1, 2, 3})
        self.click(edit.cancel)
        held = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(self.circle, elements=[dict(type="line", x=0, y=0, x2=3, y2=4)])
        self.assertEqual((d.state(), d.depth), held)
        roundtrip(d)

    def test_free_placement_alt_and_release_keep_the_last_actual_coordinates(self):
        p = self.task("studio_spline")
        self.press(p, (0, 0, 5), "center")
        table = p.fields["points"]
        self.assertIn(0, table.locked)
        self.click(p.spline_tools["unlink"])
        self.assertFalse(table.locked)
        self.assertEqual([float(n) for n in table.value()[0]], [0., 0., 5.])
        self.press(p, (6, 8, 5), modifiers=Qt.AltModifier)
        self.assertEqual(table.rowCount(), 2)
        self.assertEqual(p.value("draw_plane"), "View")
        self.assertAlmostEqual(dot(p.grips.xyz[-1], self.w.view.camera.z), 0)
        p.set_value("draw_plane", "XY")
        self.press(p, (-6, 8, 5), modifiers=Qt.AltModifier)
        self.assertEqual(table.rowCount(), 3)
        self.assertAlmostEqual(p.grips.xyz[-1][2], 0)
        self.assertNotIn("curve_snaps", p.proposed)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_new_degree_location_groups_and_legacy_edit_are_independent(self):
        w, d = self.w, self.d
        p = self.task("studio_spline")
        self.assertEqual((p.value("method"), str(p.value("degree"))), ("Through points", "5"))
        location = p.form.section_heading(p.point_step)
        constraint = p.form.section_heading(p.fields["start_condition"])
        self.assertEqual(location.text(), "Point Location")
        self.assertTrue(constraint.isVisible())
        self.click(p.point_step.details)
        self.assertFalse(p.fields["points"].isVisible())
        self.click(p.point_step.details)
        self.assertTrue(p.fields["points"].isVisible())
        p.set_value("method", "By poles")
        self.assertEqual(location.text(), "Pole Location")
        self.assertFalse(constraint.isVisible())
        self.assertFalse(p.point_step.select.icon().isNull())
        w.appearance.apply("ja", "dark")
        self.app.processEvents()
        self.assertEqual(location.text(), "制御点の位置")
        p.set_value("method", "Through points")
        self.assertEqual(location.text(), "点の位置")
        w.appearance.apply("en", "light")
        self.app.processEvents()
        self.press(p, (0, 0, 5), "center")
        self.press(p, (0, -20, 5), "mid")
        uid = self.commit(p)
        args = index(d.design[d.target]["features"])[uid]["args"]
        self.assertTrue(args["balanced_knots"])
        self.assertEqual(d.active.shapes[uid].Edges[0].Curve.Degree, 5)
        edit = self.edit(uid)
        self.assertTrue(edit.proposed["balanced_knots"])
        self.click(edit.cancel)
        old = d.create("studio_spline", "Legacy", points=[[0, 0, 0], [6, -8, 0], [0, -20, 0]])
        w.sync()
        edit = self.edit(old)
        self.assertEqual(str(edit.value("degree")), "0")
        self.assertNotIn("balanced_knots", edit.proposed)
        self.assertTrue(edit.change)
        self.click(edit.cancel)

    def test_translated_frame_converts_xyz_and_cancel_releases_the_toolbar(self):
        d, w = self.d, self.w
        frame = d.add("csys", "Local", offset=(12, 7, 3), angles=(0, 0, 90))
        w.sync()
        p = self.task("studio_spline", frame=frame)
        self.assertTrue(p.grips.bar.isVisible())
        self.press(p, (0, 0, 5), "center")
        values = [float(v) for v in p.fields["points"].coordinates(0)]
        self.assertLess(dist(values, (-7, 12, 2)), 1e-8)
        self.press(p, (10, -20, 5), "end")
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        self.assertFalse(any(x.isVisible() for x in w.view.findChildren(QWidget, "splineSnapBar")))

    def test_snap_toolbar_ellipsis_modes_visibility_and_stale_menu(self):
        w, v = self.w, self.w.view
        p = self.task("studio_spline")
        self.assertTrue(p.point_step.property("collecting"))
        bar = p.grips.bar
        self.assertTrue(all(not b.icon().isNull() for b in bar.buttons.values()))
        self.click(p.point_step.more)
        from PySide6.QtWidgets import QMenu
        menu = p.point_step.more.findChild(QMenu, "spline_snap_choices")
        self.assertIsNotNone(menu)
        action = next(a for a in menu.actions() if a.objectName() == "snap_center")
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
        self.app.processEvents()
        self.assertEqual(bar.mode, "center")
        self.press(p, (6, 8, 5), "center")
        self.assertLess(dist(p.grips.xyz[0], (0, 0, 5)), 1e-8)
        self.press(p, (-5, -20, 5))
        self.assertEqual(len(p.grips.xyz), 1)
        self.click(bar.buttons["quadrant"])
        self.press(p, (-10, 0, 5), "quadrant")
        self.assertLess(dist(p.grips.xyz[1], (-10, 0, 5)), 1e-8)
        self.click(p.point_step.clear)
        self.assertIsNone(p.change)
        self.click(bar.buttons["center"])
        v.hidden.add(self.circle)
        w.display()
        self.app.processEvents()
        self.press(p, (0, 0, 5))
        self.assertFalse(p.grips.xyz)
        v.hidden.discard(self.circle)
        v.set_clip(ABS, offset=1)
        w.display()
        self.app.processEvents()
        self.press(p, (0, 0, 5))
        self.assertFalse(p.grips.xyz)
        v.set_clip()
        w.display()
        self.click(p.point_step.more)
        stale = next(m for m in p.point_step.more.findChildren(QMenu) if m.isVisible())
        free = next(a for a in stale.actions() if a.objectName() == "snap_free")
        stale.hide()
        self.click(p.cancel)
        nxt = self.task("studio_spline")
        free.trigger()
        self.app.processEvents()
        self.assertEqual(nxt.grips.bar.mode, "infer")
        self.assertEqual(nxt.fields["points"].rowCount(), 0)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_overlapping_centers_quickpick_preserves_owner_and_rejects_stale_action(self):
        second = self.d.create("curve_circle", "Outer", x=0, y=0, z=5, radius=14)
        self.w.sync()
        p = self.task("studio_spline")
        self.press(p, (0, 0, 5))
        menu = self.w.popup
        self.assertTrue(menu.isVisible())
        self.assertEqual(p.fields["points"].rowCount(), 0)
        choices = {item.data():item for item, _ in menu.candidates}
        self.assertEqual(set(choices), {self.circle + ":Edge1", second + ":Edge1"})
        e = choices[self.circle + ":Edge1"]
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(e).center())
        self.app.processEvents()
        self.assertEqual(p.fields["points"].refs[0]["owner"], self.circle)
        self.click(p.point_step.clear)
        self.press(p, (0, 0, 5))
        menu = self.w.popup
        late = menu.candidates[0][0]
        menu.hide()
        self.click(p.grips.bar.buttons["end"])
        late.trigger()
        self.app.processEvents()
        self.assertEqual(p.fields["points"].rowCount(), 0)
        self.click(p.cancel)

    def test_intersection_is_exact_and_follows_both_parents_on_native_reopen(self):
        d = self.d
        upr = d.create("curve_line", "Upright", x=6, y=-23, z=5, x2=6, y2=-13, z2=5)
        self.w.sync()
        p = self.task("studio_spline")
        self.press(p, (6, -20, 5), "intersection")
        self.assertLess(dist(p.grips.xyz[0], (6, -20, 5)), 1e-8)
        self.press(p, (0, 0, 5), "center")
        uid = self.commit(p)
        self.assertEqual(set(d.active.parents[uid]), {upr, self.line, self.circle})
        roundtrip(d)
        d.revise(upr, x=8, x2=8)
        self.assertAlmostEqual(d.active.shapes[uid].Length, hypot(8, 20), places=6)
        state = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(upr, z=6, z2=6)
        self.assertEqual((d.state(), d.depth), state)

    def test_explicit_snap_off_associativity_and_arc_center_in_both_languages(self):
        self.d.create("curve_arc", "Corner", x=20, y=10, z=2, radius=4, start=0, end=90)
        self.w.sync()
        self.w.view.fit()
        p = self.task("studio_spline", snap_associative=False)
        self.click(p.grips.bar.buttons["center"])
        for language, theme in (("ja", "dark"), ("en", "light")):
            self.w.appearance.apply(language, theme)
            self.app.processEvents()
            self.assertEqual(p.grips.bar.theme, (theme=="dark", language))
            self.assertEqual(p.grips.bar.buttons["center"].accessibleName(),
                             "円弧中心" if language=="ja" else "Arc Center")
            self.assertTrue(p.grips.bar.buttons["center"].isChecked())
            self.assertFalse(self.w.intent.pointer.geometry().intersects(p.grips.bar.geometry()))
        self.press(p, (20, 10, 2), "center")
        self.press(p, (0, 0, 5), "center")
        self.assertFalse(p.fields["points"].locked)
        uid = self.commit(p)
        self.assertFalse(self.d.active.parents[uid])
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, dist((20,10,2), (0,0,5)))

    def test_drag_off_an_explicit_snap_restores_preview_unless_alt_is_held(self):
        p = self.task("studio_spline", points=[[-7, 4, 0], [3, 5, 0], [10, 9, 0]])
        view = self.w.view
        self.click(p.grips.bar.buttons["center"])
        table = p.fields["points"]
        before, original = table.records(), p.grips.xyz[:]
        start = view.project(original[1]).toPoint()
        center = view.project((0, 0, 5)).toPoint()
        blank = view.project((-6, -13, 5)).toPoint()
        self.press(p, (-6, -13, 5))
        self.assertEqual(table.records(), before)
        for modifiers in (Qt.NoModifier, Qt.AltModifier):
            QTest.mousePress(view, Qt.LeftButton, modifiers, start)
            QTest.mouseMove(view, center)
            self.app.processEvents()
            self.assertLess(dist(p.grips.xyz[1], (0, 0, 5)), 1e-7)
            QTest.mouseMove(view, blank)
            self.app.processEvents()
            QTest.mouseRelease(view, Qt.LeftButton, modifiers, blank)
            self.app.processEvents()
            if modifiers == Qt.NoModifier:
                self.assertEqual(table.records(), before)
                self.assertEqual(p.grips.xyz, original)
                self.assertIn("matching snap", self.w.prompt.text())
            else:
                self.assertGreater(dist(p.grips.xyz[1], original[1]), 5)
                self.assertFalse(table.locked)
            self.assertEqual(p.grips.bar.mode, "center")
            self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_move_an_unconstrained_point_onto_a_real_center_then_release(self):
        p = self.task("studio_spline", points=[[-7, 4, 0], [3, 5, 0], [10, 9, 0]])
        view = self.w.view
        a = view.project((3,5,0)).toPoint()
        b = view.project((0,0,5)).toPoint()
        QTest.mousePress(view, Qt.LeftButton, pos=a)
        QTest.mouseMove(view,b)
        self.app.processEvents()
        QTest.mouseRelease(view,Qt.LeftButton,pos=b)
        self.app.processEvents()
        self.assertEqual(len(p.grips.xyz), 3)
        self.assertLess(dist(p.grips.xyz[1], (0,0,5)),1e-8)
        self.assertEqual(p.fields["points"].refs[1]["owner"], self.circle)
        self.assertEqual(p.fields["points"].locked, {1})
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_curve_filter_rejects_unrelated_geometry_before_restoring_filter(self):
        p = self.task("studio_spline")
        self.w.filters.restore({"curve": {"Circle"}})
        self.app.processEvents()
        self.press(p, (0,-20,5))
        self.assertFalse(p.grips.xyz)
        self.press(p, (0,0,5), "center")
        self.assertEqual(p.fields["points"].refs[0]["owner"], self.circle)
        self.click(p.cancel)
        self.assertFalse(self.w.filters.rules)

    def test_ellipsis_filter_circle_survives_changing_snap_mode_and_cancel(self):
        from PySide6.QtWidgets import QDialogButtonBox, QMenu

        p = self.task("studio_spline")
        step = p.point_step
        bar = p.grips.bar

        def options():
            self.click(step.more)
            menu = next(item for item in step.more.findChildren(QMenu) if item.isVisible())
            action = next(a for a in menu.actions() if a.objectName() == "snap_selection_options")
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
            self.app.processEvents()
            box = step.options_dialog
            self.assertTrue(box.isVisible())
            return box

        def select(box, value):
            box.showPopup()
            self.app.processEvents()
            target = box.model().index(box.findData(value), 0)
            self.assertTrue(target.isValid())
            view = box.view()
            view.scrollTo(target)
            self.app.processEvents()
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualRect(target).center())
            self.app.processEvents()
            self.assertEqual(box.currentData(), value)

        first = options()
        select(first.type, "curve")
        select(first.subtype, "Circle")
        self.click(first.actions.button(QDialogButtonBox.Cancel))
        self.assertFalse(self.w.filters.rules)
        box = options()
        select(box.type, "curve")
        select(box.subtype, "Circle")
        self.click(box.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(self.w.filters.rules, {"curve": {"Circle"}})
        self.click(bar.buttons["mid"])
        self.assertEqual(self.w.filters.rules, {"curve": {"Circle"}})
        self.press(p, (0, -20, 5))
        self.assertFalse(p.grips.xyz)
        self.click(bar.buttons["center"])
        self.press(p, (6, 8, 5), "center")
        self.assertEqual(p.fields["points"].refs[0]["owner"], self.circle)
        self.click(p.cancel)
        self.assertFalse(self.w.filters.rules)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_compact_coordinate_is_display_only_and_precision_remains_editable(self):
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QLineEdit, QStyleOptionViewItem

        raw = "-7.99635254348"
        p = self.task("studio_spline", points=[[0, 0, 5], [6, raw, 5], [0, -20, 5]])
        table = p.fields["points"]
        index = table.model().index(1, 1)
        option = QStyleOptionViewItem()
        option.initFrom(table)
        option.rect = QRect(0, 0, 76, 24)
        table.itemDelegate().initStyleOption(option, index)
        self.assertLessEqual(option.fontMetrics.horizontalAdvance(option.text), 68)
        self.assertAlmostEqual(float(option.text), float(raw), places=4)
        self.assertEqual(index.data(Qt.ToolTipRole), raw)
        self.assertEqual(table.value()[1][1], raw)
        table.edit(index)
        self.app.processEvents()
        editor = table.findChild(QLineEdit)
        self.assertEqual(editor.text(), raw)
        QTest.keyClick(editor, Qt.Key_Escape)
        self.assertEqual(table.value()[1][1], raw)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_point_filter_owns_its_pick_and_a_selected_datum_seeds_one_row(self):
        point = self.d.add("point", "Pin", xyz=(3, 2, 4))
        self.w.sync()
        self.w.select(point)
        p = self.task("studio_spline")
        self.assertEqual(p.fields["points"].refs, [point])
        self.assertFalse(p.ok.isEnabled())
        self.click(p.input_rows.rows["frame"].pick)
        self.assertFalse(p.grips.bar.isVisible())
        self.assertFalse(p.point_step.property("collecting"))
        self.click(p.point_step.target)
        self.assertTrue(p.grips.bar.isVisible())
        self.assertTrue(p.point_step.property("collecting"))
        self.press(p, (0, -20, 5), "mid")
        self.assertEqual(len(p.grips.xyz), 2)
        self.assertTrue(p.change, p.feedback.text())


class SnapFocus(WindowCase):
    """A temporary reference filter must not follow the user back to point placement."""
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon

    def setUp(self):
        super().setUp()
        from ui.view import ISO

        w, d = self.w, self.d
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1560, screen.width()-12), min(920, screen.height()-60))
        w.activateWindow()
        plane = d.add("plane", "Raised", mode="offset", plane="ABS.XY", distance=5)
        self.frame = d.add("csys", "Offset", offset=(14, 4, 5))
        self.pin = d.add("point", "Pin", xyz=(0, 0, 5))
        self.wheel = d.create("sketch", "Wheel", plane=plane, elements=[
            dict(type="circle", x=0, y=0, diameter=20),
            dict(type="line", x=-10, y=-20, x2=10, y2=-20)])
        w.sync()
        w.select("")
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.key(i) == "Curve"))
        self.pump()
        v = w.view
        v.camera, v.focus, v.scale = ISO, (0, 0, 5), 8
        v.pan = QPointF(64 + v.width()%2/2, v.height()%2/2)
        v.update()
        self.pump()
        self.before = d.state(), d.depth
        self.p = self.ribbon("studio_spline")
        self.bar = self.p.grips.bar
        self.table = self.p.fields["points"]

    def control(self, widget):
        self.host.activateWindow()
        self.p.scroll.ensureWidgetVisible(widget, 8, 8)
        self.pump()
        self.press(widget)

    def pick(self, x, y):
        view = self.w.view
        self.press(view, view.project((x, y, 5)).toPoint())

    def test_frame_to_degree_focus_after_quickpick_cancel_restores_snaps(self):
        w, p = self.w, self.p
        self.pick(0, 0)
        menu = w.popup
        choices = {action.data(): action for action, _ in menu.candidates}
        self.assertEqual(set(choices), {self.wheel+":Edge1", self.pin})
        QTest.keyClick(menu, Qt.Key_Escape)
        self.pump()
        self.control(p.input_rows.rows["frame"].pick)
        self.assertEqual(w.view.pick_filter, "csys")
        degree = p.fields["degree"]
        self.control(degree)
        self.assertIs(self.app.focusWidget(), degree)
        QTest.keyClick(degree, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClick(degree, Qt.Key_3)
        self.pump()
        self.assertTrue(p.point_step.property("collecting"))
        self.assertEqual(w.view.pick_filter, "all")
        self.press(self.bar.buttons["center"])
        choices[self.pin].trigger()
        self.pump()
        self.assertFalse(self.table.refs)
        for mode, point in (("center", (0, 0)), ("curve", (6, -8)), ("mid", (0, -20))):
            self.press(self.bar.buttons[mode])
            self.pick(*point)
        self.assertEqual([r["kind"] for r in self.table.refs], ["center", "curve", "mid"])
        self.assertEqual(p.grips.xyz[0], (0, 0, 5))
        self.assertEqual(p.grips.xyz[2], (0, -20, 5))
        self.assertTrue(p.change, p.feedback.text())
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.assertFalse(w.filters.rules or self.bar.isVisible())

    def test_frame_target_label_reentry_and_accept_keep_deliberate_filter(self):
        w, p = self.w, self.p
        circles = {"curve": {"Circle"}}
        w.filters.restore(circles)
        frame = p.input_rows.rows["frame"]
        for control in (p.point_step.select, p.point_step.target):
            self.control(frame.pick)
            self.control(frame.target)
            self.assertFalse(self.bar.isVisible())
            self.control(control)
            self.assertTrue(self.bar.isVisible() and p.point_step.property("collecting"))
            self.assertEqual(w.filters.rules, circles)
            self.pick(0, -20)
            self.assertFalse(self.table.refs)
        self.control(frame.pick)
        self.pick(14, 4)
        self.assertEqual(p.value("frame"), self.frame)
        self.assertTrue(self.bar.isVisible())
        self.assertEqual(w.filters.rules, circles)
        self.pick(0, 0)
        self.assertEqual(self.table.refs[0]["owner"], self.wheel)
        self.press(p.cancel)
        self.assertFalse(w.filters.rules)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_focus_only_returns_to_points_and_manual_filter_override_survives(self):
        w, p = self.w, self.p
        frame = p.input_rows.rows["frame"]
        self.control(frame.pick)
        self.control(p.fields["degree"])
        self.pick(0, -20)
        self.assertEqual(self.table.refs[0]["kind"], "mid")
        self.assertFalse(frame.pick.isChecked())
        self.control(frame.pick)
        w.filters.restore({"curve": {"Line"}})
        self.control(p.point_step.target)
        self.assertEqual(w.filters.rules, {"curve": {"Line"}})
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)


class LocalLinks(unittest.TestCase):
    """The source's placement is free to move while the chosen edge remains identifiable."""
    def test_corrupt_intersection_and_duplicate_rows_are_rejected_atomically(self):
        from core.model import Document
        from modeling.curve.snap_points import crossings, reference

        d = Document()
        self.addCleanup(d.close)
        a = d.create("curve_line", "Horizontal", x=-10, y=0, z=0, x2=10, y2=0, z2=0)
        b = d.create("curve_line", "Vertical", x=0, y=-10, z=0, x2=0, y2=10, z2=0)
        sa, sb = (d.active.shapes[uid] for uid in (a, b))
        [(key, _)] = crossings(sa.Edges[0], sb.Edges[0])
        link = dict(reference(a, sa, "Edge1", "intersection"), row=1, crossing=list(key),
                    other=reference(b, sb, "Edge1", "intersection"))
        before = d.state(), d.depth
        for rows in ([dict(link, closed=0)], [dict(link, crossing=[False, False, True])],
                     [dict(link, crossing=[0., 0., 1.])], [dict(link, ends_mm=[[], []])],
                     [dict(link, other=dict(link["other"], kind="center"))], [link, link]):
            with self.assertRaises(ValueError):
                d.create("studio_spline", "Invalid", points=[[0, 0, 0], [2, 5, 2]], curve_snaps=rows)
            self.assertEqual((d.state(), d.depth), before)

    def test_periodic_curve_reseam_reversal_and_rescale_after_native_reopen(self):
        from core.model import Document
        from modeling.curve.snap_points import reference, resolve
        from verification.actions import reopened

        d = Document()
        self.addCleanup(d.close)
        pts = [[10, 0, 0], [0, 10, 0], [-10, 0, 0], [0, -10, 0]]
        parent = d.create("studio_spline", "Loop", points=pts, degree=3, closed=True)
        guides = {}
        for i, station in enumerate((.125, .25, .375)):
            link = dict(reference(parent, d.active.shapes[parent], "Edge1", "curve", station), row=1)
            pos = list(resolve(link, d.active.shapes))
            uid = d.create("studio_spline", f"Guide {i}", points=[pos, [20, 6, 2], [35, 12, 3]],
                           curve_snaps=[link])
            guides[uid] = pos
        with reopened(d) as model:
            for revised, scale in ((pts[1:]+pts[:1], 1), ([pts[0], *pts[:0:-1]], 1),
                                   (pts[2:]+pts[:2], 1), ([[2*x, 2*y, z] for x,y,z in pts], 2)):
                model.revise(parent, points=revised)
                for uid, pos in guides.items():
                    actual = model.active.shapes[uid].firstVertex(True).Point
                    self.assertLess(dist(actual, [scale*q for q in pos]), 1e-7)
                model.undo()

    def test_edited_arc_or_pivoted_line_does_not_reverse_spline_rows(self):
        from math import cos, radians, sin
        from core.model import Document
        from modeling.curve.snap_points import reference, resolve
        from verification.actions import reopened

        d = Document()
        self.addCleanup(d.close)
        arc = d.create("curve_arc", "Arc", x=0, y=0, z=0, radius=10, start=0, end=60)
        line = d.create("curve_line", "Arm", x=0, y=0, z=0, x2=20, y2=0, z2=0)
        guides = {}
        for owner in (arc, line):
            tags = ("start", "curve", "end")
            links = [dict(reference(owner, d.active.shapes[owner], "Edge1", tag, .25), row=i)
                     for i, tag in enumerate(tags, 1)]
            points = [list(resolve(link, d.active.shapes)) for link in links]
            guides[owner] = d.create("studio_spline", "Guide " + str(len(guides)),
                                     points=points, curve_snaps=links)
        with reopened(d) as model:
            for end in (240, 300):
                model.revise(arc, end=end)
                shape = model.active.shapes[guides[arc]]
                for last, angle in ((False, 0), (True, end)):
                    vertex = shape.lastVertex(True) if last else shape.firstVertex(True)
                    self.assertLess(dist(vertex.Point, (10*cos(radians(angle)), 10*sin(radians(angle)), 0)), 1e-7)
                link = index(model.design[model.target]["features"])[guides[arc]]["args"]["curve_snaps"][1]
                quarter = resolve(link, model.active.shapes)
                self.assertLess(dist(quarter, (10*cos(radians(end/4)), 10*sin(radians(end/4)), 0)), 1e-7)
            for x, y in ((0, 20), (-10, 17.32), (-10, 0)):
                model.revise(line, x2=x, y2=y)
                shape = model.active.shapes[guides[line]]
                self.assertLess(dist(shape.firstVertex(True).Point, (0, 0, 0)), 1e-7)
                self.assertLess(dist(shape.lastVertex(True).Point, (x, y, 0)), 1e-7)

    def test_crossing_retains_both_sides_across_one_or_both_circle_seams(self):
        from math import cos, sin, sqrt
        from core.model import Document
        from modeling.curve.snap_points import crossings, reference
        from verification.actions import reopened

        d = Document()
        self.addCleanup(d.close)
        a = d.create("curve_circle", "Wheel", x=0, y=0, z=0, radius=10)
        b = d.create("curve_circle", "Rim", x=4, y=0, z=0, radius=6.01)
        sa, sb = (d.active.shapes[uid] for uid in (a, b))
        x = (10**2 + 4**2 - 6.01**2) / 8
        y = sqrt(100 - x*x)
        guides = {}
        for key, pt in crossings(sa.Edges[0], sb.Edges[0]):
            side = 1 if pt.y > 0 else -1
            self.assertLess(dist(pt, (x, side*y, 0)), 1e-7)
            link = dict(reference(a, sa, "Edge1", "intersection"),
                        other=reference(b, sb, "Edge1", "intersection"),
                        crossing=list(key), row=1)
            guides[side] = d.create("studio_spline", f"Guide {side}",
                                    points=[list(pt), [20, 6, 2], [35, 12, 3]], curve_snaps=[link])
        self.assertEqual(set(guides), {-1, 1})
        with reopened(d) as model:
            before = model.state(), model.depth
            for angle in (.08, .12, -.12):
                c, s = cos(angle), sin(angle)
                model.revise(b, x=4*c, y=4*s)
                for side, uid in guides.items():
                    target = x*c-side*y*s, x*s+side*y*c, 0
                    actual = model.active.shapes[uid].firstVertex(True).Point
                    self.assertLess(dist(actual, target), 1e-7)
                model.undo()
                self.assertEqual((model.state(), model.depth), before)
            for offset in (3.99, 3.98):
                with self.assertRaises(ValueError):
                    model.revise(b, x=offset)
                self.assertEqual((model.state(), model.depth), before)

    def test_crossing_of_line_and_circle_follows_line_order_through_seam(self):
        import Part
        from modeling.curve.snap_points import crossings, reference, resolve

        circle = Part.makeCircle(10)
        line = Part.makeLine((-15, -.5, 0), (15, -.5, 0))
        for a, b in ((circle, line), (line, circle)):
            for key, pt in crossings(a, b):
                link = dict(reference("a", a, "Edge1", "intersection"),
                            other=reference("b", b, "Edge1", "intersection"), crossing=list(key))
                for start, end in ((-15, 15), (15, -15)):
                    revised = Part.makeLine((start, .5, 0), (end, .5, 0))
                    edges = (circle, revised) if a is circle else (revised, circle)
                    actual = resolve(link, dict(zip(("a", "b"), edges)))
                    self.assertLess(dist(actual, (pt.x, .5, 0)), 1e-7)

    def test_preserve_endpoint_and_curve_location_during_reversal(self):
        from FreeCAD import Vector
        import Part
        from modeling.curve.snap_points import reference, resolve

        first, last = Vector(-10,-20,5), Vector(10,-20,5)
        edge = Part.makeLine(first, last)
        extra = Part.makeLine(Vector(-4, 0, 5), Vector(2, 0, 5))
        before = Part.makeCompound([edge, extra])
        start = reference("owner", before, "Edge1", "start")
        quarter = reference("owner", before, "Edge1", "curve", .25)
        for changed in (edge, edge.reversed(), Part.makeLine(last, first)):
            shapes = {"owner": Part.makeCompound([extra, changed])}
            self.assertLess(dist(resolve(start, shapes), tuple(first)), 1e-9)
            self.assertLess(dist(resolve(quarter, shapes), (-5, -20, 5)), 1e-9)

    def test_mixed_sketch_keeps_the_same_edge_after_rigid_move_and_rejects_replacements(self):
        from core.model import Document
        from modeling.curve.snap_points import reference
        from modeling.extents.limits_edges import section_token

        d = Document()
        self.addCleanup(d.close)
        frame = d.add("csys", "Datum CSYS", mode="offset")
        plane = d.add("plane", "Raised", mode="offset", plane=frame+".XY", distance=5)
        circle = dict(type="circle", x=0, y=0, diameter=20)
        line = dict(type="line", x=-10, y=-20, x2=10, y2=-20)
        sketch = d.create("sketch", "Wheel and line", plane=plane, elements=[circle,line])
        shape = d.active.shapes[sketch]
        name = next(f"Edge{i}" for i,e in enumerate(shape.Edges,1) if not e.isClosed())
        mid = reference(sketch, shape, name, "mid")
        center = reference(sketch, shape, "Edge1" if name=="Edge2" else "Edge2", "center")
        spline = d.create("studio_spline", "Guide", points=[[0,0,5],[0,-20,5]],
                          curve_snaps=[dict(center, row=1),dict(mid, row=2)])
        sheet = d.create("extrude","Ribbon", section=sketch, output="Sheet",
                         section_keys=[section_token(shape, name)],end=5)
        roundtrip(d)
        d.edit(plane, distance=11)
        d.edit(frame, angles=(0,0,90))
        for feature in (sheet, spline):
            self.assertAlmostEqual(d.active.shapes[feature].BoundBox.ZMin, 11)
        self.assertAlmostEqual(d.active.shapes[sheet].Area, 100)
        self.assertAlmostEqual(d.active.shapes[spline].Length, 20)
        d.revise(sketch,elements=[dict(line,x=10,x2=-10),circle])
        original=d.state(), d.depth
        cross = dict(type="line", x=0, y=-23, x2=0, y2=-17)
        for elements in ([circle, cross], [circle, line, cross], [circle],
                         [circle, dict(line,x=0,x2=20)], [circle,line,dict(circle,x=25)]):
            with self.assertRaises(ValueError):
                d.revise(sketch,elements=elements)
            self.assertEqual((d.state(), d.depth), original)
        roundtrip(d)

    def test_legacy_absolute_and_local_edge_keys_are_distinct(self):
        from FreeCAD import Vector
        import Part
        from sketching.references import edge_key, selected_edge
        from modeling.curve.station_path import _witness
        shape = Part.makeCompound([Part.makeLine((0,0,0),(5,0,0)),
                                   Part.makeLine((0,2,0),(5,2,0))])
        local = edge_key(shape,"Edge1")
        absolute = {"point_mm": [2.5, 0, 0]}
        _witness(json.dumps(local))
        self.assertTrue(selected_edge(shape,absolute).isSame(shape.Edges[0]))
        shape.translate(Vector(0,0,3))
        with self.assertRaises(ValueError):
            selected_edge(shape, absolute)
        self.assertTrue(selected_edge(shape,local).isSame(shape.Edges[0]))
        for invalid in ([], ["Line",False,[1,2,3],[0,0,0]],
                        ["Line",False,[True,0,0],[1,0,0]]):
            with self.assertRaises(ValueError):
                _witness(json.dumps({"local_edge_v1": invalid}))

    def test_closed_contact_follows_a_diameter_translation_on_tilted_support(self):
        from math import atan2, tau
        from core.model import Document
        from modeling.curve.snap_points import reference, resolve
        from verification.actions import reopened, undo_redo

        d = Document()
        self.addCleanup(d.close)
        base = d.add("csys", "Datum", mode="offset")
        plane = d.add("plane", "Raised", mode="offset", plane=base+".XY", distance=5)
        circle = dict(type="circle", x=0, y=0, diameter=20)
        line = dict(type="line", x=-10, y=-20, x2=10, y2=-20)
        source = d.create("sketch", "Source", plane=plane, elements=[circle, line])
        shape = d.active.shapes[source]
        links = [
            dict(reference(source, shape, "Edge1", "center"), row=1),
            dict(reference(source, shape, "Edge2", "mid"), row=2),
            dict(reference(source, shape, "Edge1", "curve", atan2(8, 6)/tau), row=3),
        ]
        guide = d.create("studio_spline", "Guide", degree=5, balanced_knots=True,
                         points=[list(resolve(link, d.active.shapes)) for link in links],
                         curve_snaps=links)

        def check(model, xy, rim):
            frame = model.active.frames[plane]
            edge = model.active.shapes[guide]
            for last, pt in ((False, xy), (True, rim)):
                end = edge.lastVertex(True) if last else edge.firstVertex(True)
                self.assertLess(dist(end.Point, frame.point((*pt, 0))), 1e-7)

        check(d, (0, 0), (6, 8))
        d.edit(plane, distance=11)
        d.edit(base, angles=(23, -17, 38))
        d.revise(source, elements=[dict(circle, diameter=24), line])
        check(d, (0, 0), (7.2, 9.6))
        d.undo()
        moved = dict(circle, x=12, y=16)
        before = d.state()
        d.revise(source, elements=[line, moved])
        check(d, (12, 16), (18, 24))
        undo_redo(d, before)
        roundtrip(d, lambda model: check(model, (12, 16), (18, 24)))
        saved = d.state(), d.depth
        for invalid in (None, [1, 2], [True, 0, 0], [6, 8, 0], [11, 3, 4]):
            with self.assertRaises(ValueError):
                d.revise(guide, curve_snaps=[*links[:2], dict(links[2], conic_center_mm=invalid)])
            self.assertEqual((d.state(), d.depth), saved)

        # Legacy station-only links are valid unless a translated rim and
        # a reversed seam are indistinguishable.
        d.undo()
        legacy = dict(links[2])
        del legacy["conic_center_mm"]
        d.revise(guide, curve_snaps=[*links[:2], legacy])
        with reopened(d) as model:
            check(model, (0, 0), (6, 8))
            model.revise(source, elements=[dict(moved, y=15.9), line])
            check(model, (12, 15.9), (18, 23.9))
            model.undo()
            before = model.state(), model.depth
            with self.assertRaisesRegex(ValueError, "Ambiguous"):
                model.revise(source, elements=[moved, line])
            self.assertEqual((model.state(), model.depth), before)

    def test_reseaming_and_reversing_a_closed_conic_keeps_the_same_side(self):
        from math import atan2, tau
        from FreeCAD import Vector
        import Part
        from modeling.curve.snap_points import reference, resolve

        for edge, y in ((Part.makeCircle(10), 8), (Part.Ellipse(Vector(), 10, 6).toShape(), 4.8)):
            link = reference("owner", Part.makeCompound([edge]), "Edge1", "curve", atan2(8, 6)/tau)
            for reverse in (False, True):
                for seam in (0, 180):
                    changed = edge.copy()
                    if reverse:
                        changed.rotate(Vector(), Vector(1, 0, 0), 180)
                    changed.rotate(Vector(), Vector(0, 0, 1), seam)
                    legacy = dict(link)
                    del legacy["conic_center_mm"]
                    p = resolve(legacy, {"owner": Part.makeCompound([changed])})
                    self.assertLess(dist(p, (6, y, 0)), 1e-7)
                    changed.translate(Vector(12, 2*y, 0))
                    for current in (changed, changed.reversed()):
                        p = resolve(link, {"owner": Part.makeCompound([current])})
                        self.assertLess(dist(p, (18, 3*y, 0)), 1e-7)

    def test_arc_retrim_at_previous_end_and_true_reversal(self):
        from math import cos, radians, sin
        from core.model import Document
        from modeling.curve.snap_points import reference, resolve
        from verification.actions import reopened

        d = Document()
        self.addCleanup(d.close)
        guides = []
        for sign in (1, -1):
            arc = d.create("curve_arc", f"Arc {sign}", radius=10, start=0, end=90*sign)
            links = [dict(reference(arc, d.active.shapes[arc], "Edge1", kind, .25), row=i)
                     for i, kind in enumerate(("start", "curve", "end"), 1)]
            guide = d.create("studio_spline", f"Guide {sign}", curve_snaps=links,
                             points=[list(resolve(link, d.active.shapes)) for link in links])
            guides.append((sign, arc, guide))
        with reopened(d) as model:
            for sign, arc, guide in guides:
                for start, end in ((90, 0), (90, 180), (180, 90)):
                    model.revise(arc, start=sign*start, end=sign*end)
                    edge = model.active.shapes[guide]
                    saved = index(model.design[model.target]["features"])[guide]["args"]
                    points = [edge.firstVertex(True).Point,
                              resolve(saved["curve_snaps"][1], model.active.shapes),
                              edge.lastVertex(True).Point]
                    for p, offset in zip(points, (0, 22.5, 90)):
                        t = radians(sign * (min(start, end) + offset))
                        self.assertLess(dist(p, (10*cos(t), 10*sin(t), 0)), 1e-7)
