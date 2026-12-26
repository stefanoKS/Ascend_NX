"""Shared command host, real selection, grips and disposable native previews."""

from math import dist, pi

from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest

from core.design import index
from core.frames import ABS, along
from tests.command_windows.test_host import WindowCase
from verification.actions import undo_redo
from .test_nx_profiles import reopen


class Commands(WindowCase):
    def start(self, kind="hole"):
        self.w.resize(1420, 890)
        self.w.sync()
        self.w.select(self.stock)
        self.w.view.orient(ABS)
        self.w.view.fit()
        return self.open(kind)

    def plate(self):
        self.stock = self.d.create("block", "Plate", length=60, width=40, height=16)

    def fill(self, panel, **kw):
        for key, val in kw.items():
            self.assertTrue(panel.set_value(key, val), key)
        self.pump()

    def shape(self, p):
        self.assertTrue(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def args(self, uid):
        return index(self.d.design[self.d.target]["features"])[uid]["args"]

    def edit_callout(self, p, key, text):
        self.assertIn(key, p.dimensions.segments, p.feedback.text())
        field = p.dimensions.boxes[key][1]
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, text)
        QTest.keyClick(field, Qt.Key_Return)
        self.pump()
        self.assertIs(self.w.editor, p)
        self.assertTrue(p.change, p.feedback.text())

    def test_point_body_and_axis_steps_and_projected_edit(self):
        self.plate()
        d = self.d
        pt = d.add("point", "Above", xyz=(17, 12, 20))
        axis = d.add("axis", "Skew", mode="direction", first="ABS.O", direction=(3, 0, -4))
        before = d.state()
        p = self.start()
        self.assert_footer(p)
        self.click(p.hole_steps["target"].clear)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.hole_steps["target"].pick)
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project((36, 26, 16)).toPoint())
        self.pump()
        self.assertEqual(p.value("target"), self.stock, self.w.prompt.text())
        self.click(p.hole_steps["position"].pick)
        p.take(axis)
        self.assertEqual(p.value("position"), "")
        self.assertTrue(p.hole_steps["position"].pick.isChecked())
        self.w.select(pt)
        self.pump()
        self.assertEqual(p.value("position"), pt)
        self.assertFalse(p.fields["x"].isVisible())
        self.fill(p, hole_direction="Along vector", diameter=6)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.hole_steps["direction"].pick)
        self.w.select(axis)
        self.pump()
        self.assertEqual(p.value("direction"), axis)
        self.assertAlmostEqual(self.shape(p).Volume, 38400 - pi * 180, 4)
        self.assertFalse(p.hole_steps["direction"].pick.isChecked())
        self.assertEqual(d.state(), before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertLess(dist(d.active.anchors[uid + ".Axis"].o, (20, 12, 16)), 1e-6)
        undo_redo(d, before)
        self.w.sync()
        self.w.select(uid)
        e = self.open("edit")
        self.assertEqual(e.value("direction"), axis)
        self.assertEqual(e.value("position"), pt)
        saved = d.state()
        self.fill(e, project_point=False)
        self.assertIn("tolerance", e.feedback.text())
        self.assertFalse(e.apply.isEnabled())
        self.click(e.hole_steps["position"].clear)
        self.assertTrue(e.fields["x"].isVisible())
        self.click(e.cancel)
        self.assertEqual(d.state(), saved)
        reopen(self, d, lambda m: self.assertAlmostEqual(m.shapes[uid].Volume, 38400 - pi * 180, 4))

    def test_depth_grip_toggle_drag_and_cancel(self):
        self.plate()
        before = self.d.state()
        p = self.start()
        v = self.w.view
        self.fill(p, depth=6, through=False, diameter=6)
        self.assertTrue(v.handle)
        self.click(p.show_dims)
        self.assertIsNone(v.handle)
        self.click(p.show_dims)
        v.repaint()
        self.pump()
        pos = v.handle.knob.toPoint()
        end = pos + QPoint(0, 21)
        QTest.mousePress(v, Qt.LeftButton, pos=pos)
        QTest.mouseMove(v, end)
        QTest.mouseRelease(v, Qt.LeftButton, pos=end)
        self.pump()
        depth = float(p.value("depth"))
        self.assertGreater(depth, 6)
        self.assertAlmostEqual(self.shape(p).Volume, 38400 - 9 * pi * depth, 4)
        self.fill(p, depth=-2)
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(v.handle)
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def test_positive_without_target_and_switch_back(self):
        p = self.open("hole")
        self.fill(p, hole_boolean="None", depth=9, diameter=8, x=10, y=10)
        self.assertFalse(p.fields["target"].isVisible())
        self.assertFalse(p.fields["through"].isVisible())
        self.assertAlmostEqual(self.shape(p).Volume, 144 * pi, 5)
        uid = p.change.uid
        self.click(p.ok)
        self.w.select(uid)
        e = self.open("edit")
        self.assertEqual(e.value("hole_boolean"), "None")
        self.fill(e, hole_boolean="Subtract")
        self.assertFalse(e.ok.isEnabled())
        self.assertTrue(e.fields["target"].isVisible())
        self.click(e.cancel)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 144 * pi, 5)

    def test_form_sizes_and_fit_remember_custom_dimensions(self):
        self.plate()
        p = self.start()
        self.fill(p, diameter=5, hole_size="Drill size", drill_size="1/4 in")
        self.assertAlmostEqual(self.shape(p).Volume, 38400 - pi * 3.175**2 * 16, 5)
        self.fill(p, hole_size="Screw clearance", fastener="M8", fit="Fine")
        self.assertFalse(p.fields["drill_size"].isVisible())
        self.assertAlmostEqual(self.shape(p).Volume, 38400 - pi * 4.2**2 * 16, 5)
        self.fill(p, hole_size="Custom")
        self.assertTrue(p.fields["diameter"].isVisible())
        self.assertAlmostEqual(self.shape(p).Volume, 38400 - pi * 100, 5)
        self.fill(p, hole_size="Drill size")
        self.assertEqual(p.value("drill_size"), "1/4 in")
        self.fill(p, hole_size="Screw clearance")
        self.assertEqual(p.value("fastener"), "M8")
        uid = p.change.uid
        self.click(p.ok)
        self.assertNotIn("hole_size", self.args(uid))
        self.w.select(uid)
        edit = self.open("edit")
        self.assertEqual(edit.value("hole_size"), "Screw clearance")
        self.assertAlmostEqual(self.shape(edit).Volume, 38400 - pi * 4.2**2 * 16, 5)
        self.click(edit.cancel)

    def test_custom_tap_relief_expression_and_apply(self):
        self.plate()
        before = self.d.state()
        p = self.start("threaded_hole")
        self.host.set_docked(True)
        self.click(self.section(p, "Relief and chamfers"))
        self.fill(p, representation="Symbolic", fastener="M6", radial_engage="Custom",
                  diameter=5.2, relief=True, relief_width=8, relief_depth=1.5,
                  relief_chamfer=True, first_offset=0.5)
        self.assertTrue(p.fields["diameter"].isVisible())
        self.assertNotIn("start_chamfer", p.arguments())
        self.edit_callout(p, "relief_depth", "Recess = 2 mm")
        self.assertEqual(p.surface_grip.focused, "relief_depth")
        self.assertAlmostEqual(p.window.view.handle.value, 2, 5)
        uid = p.change.uid
        volume = self.shape(p).Volume
        self.assertEqual(before, self.d.state())
        self.click(p.apply)
        self.assertEqual(self.args(uid)["relief_depth"], "Recess")
        self.fill(p, relief_width=5)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, volume, 5)
        undo_redo(self.d, before)
        self.w.sync()
        self.w.select(uid)
        e = self.open("edit")
        self.assertTrue(e.fields["relief_depth"].isVisible())
        self.assertEqual(e.value("relief_depth"), "Recess")
        self.assertAlmostEqual(self.shape(e).Volume, volume, 5)
        self.fill(e, radial_engage="50%", relief=False)
        for key in ("diameter", "relief_depth", "first_offset", "half_angle"):
            self.assertNotIn(key, e.arguments())
        self.assertGreater(self.shape(e).Volume, volume)
        self.click(e.ok)
        reopen(self, self.d, lambda m: self.assertIn(uid, m.decorations))

    def test_center_pick_and_separate_angles(self):
        self.plate()
        p = self.start()
        self.click(p.center_button)
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project((25, 19, 16)).toPoint())
        self.pump()
        self.assertEqual(p.value("plane"), self.stock + ".Top")
        self.fill(p, style="Counterbore", diameter=6, head_diameter=12, rim_chamfers=True,
                  independent_angles=True, start_chamfer=1, neck_chamfer=1, end_chamfer=1,
                  start_angle=30, back_angle=45, end_angle=60)
        self.assertNotIn("chamfer_angle", p.arguments())
        initial = self.shape(p).Volume
        self.fill(p, end_angle=30)
        self.assertLess(self.shape(p).Volume, initial)
        self.fill(p, end_angle=92)
        self.assertFalse(p.ok.isEnabled())
        self.fill(p, through=False)
        self.assertNotIn("end_angle", p.arguments())
        self.assertTrue(p.change, p.feedback.text())
        self.click(p.cancel)

    def test_curved_face_pick_uv_follows_radius_and_height(self):
        self.stock = self.d.create("cylinder", "Shaft", diameter=40, height=30)
        p = self.start()
        self.fill(p, diameter=6, through=False, depth=10)
        v = self.w.view
        v.orient(along((0, 0, 0), (0, 1, 0)))
        v.fit()
        self.click(p.center_button)
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project((0, 20, 15)).toPoint())
        self.pump()
        self.assertEqual(p.value("placement"), "Face point", self.w.prompt.text())
        self.assertTrue(p.change, p.feedback.text())
        self.assertLess(dist(p.hole_axis.o, (0, 20, 15)), 0.15)
        self.fill(p, u=101)
        self.assertFalse(p.ok.isEnabled())
        self.fill(p, u=25, v=50)
        self.assertNotIn("x", p.arguments())
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.d.revise(self.stock, diameter=44, height=36)
        def check(model):
            self.assertLess(dist(model.anchors[uid + ".Axis"].o, (0, 22, 18)), 1e-5)
        check(self.d.active)
        reopen(self, self.d, check)
        self.w.sync()
        self.w.select(uid)
        edit = self.open("edit")
        self.assertEqual(edit.value("placement"), "Face point")
        self.assertTrue(edit.change, edit.feedback.text())
        self.fill(edit, placement="Single")
        self.assertNotIn("hole_face", edit.arguments())
        self.click(edit.cancel)

    def test_multiple_centers_reject_other_solid_and_empty_space(self):
        self.plate()
        self.d.create("block", "Other", x=65, length=40, width=40, height=16)
        p = self.start()
        self.fill(p, diameter=6, placement="Locations")
        self.click(p.multi_button)
        v = self.w.view

        def pick(x):
            QTest.mouseClick(v, Qt.LeftButton, pos=v.project((x, 20, 16)).toPoint())
            self.pump()

        pick(15)
        self.assertEqual(len(p.value("centers")), 1)
        first = self.shape(p).Volume
        pick(80)
        self.assertIn("same target", self.w.prompt.text())
        self.assertAlmostEqual(self.shape(p).Volume, first, 5)
        pick(62)
        self.assertEqual(len(p.value("centers")), 1)
        pick(45)
        self.assertEqual(len(p.value("centers")), 2, self.w.prompt.text())
        self.click(p.multi_button)
        self.assertAlmostEqual(first - self.shape(p).Volume, pi * 144, 5)
        self.click(p.cancel)

    def test_apply_then_pick_second_bore_continues_on_same_solid(self):
        self.plate()
        before = self.d.state()
        p = self.start()
        self.fill(p, diameter=6, x=15, y=20)
        first = p.change.uid
        self.click(p.apply)
        applied = self.d.state()
        self.assertEqual(p.value("target"), first)
        self.click(p.center_button)
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project((45, 20, 16)).toPoint())
        self.pump()
        self.assertAlmostEqual(self.shape(p).Volume, 38400 - 288 * pi, 5)
        second = p.change.uid
        self.click(p.ok)
        self.assertEqual(list(self.d.active.outputs), [second])
        self.assertEqual(self.args(second)["target"], first)
        self.d.undo()
        self.assertEqual(self.d.state(), applied)
        self.d.undo()
        self.assertEqual(self.d.state(), before)
