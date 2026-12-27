"""U21 · Check the support, gesture recipient, sketch session and committed display."""

from math import sqrt
from unittest.mock import patch

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton

from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from verification.actions import reopened, undo_redo


class SketchSession(WindowCase):
    def setUp(self):
        super().setUp()
        screen = self.w.screen().availableGeometry()
        self.w.move(screen.topLeft())
        self.w.resize(min(1560, screen.width() - 12), min(920, screen.height() - 60))
        self.v = self.w.view
        self.w.activateWindow()
        self.pump()

    def tearDown(self):
        if self.app.activePopupWidget():
            self.app.activePopupWidget().close()
        super().tearDown()

    def press(self, target, pos=None, button=Qt.LeftButton):
        self.assertTrue(target.isVisible() and target.isEnabled(), self.w.prompt.text())
        pos = pos if pos is not None else target.rect().center()
        self.assertTrue(target.rect().contains(pos), pos)
        QTest.mouseMove(target, pos)
        self.pump()
        at = target.mapToGlobal(pos)
        self.assertTrue(target.screen().availableGeometry().contains(at), (target, at))
        recipient = QApplication.widgetAt(at)
        self.assertIs(recipient, target)
        QTest.mousePress(recipient, button, pos=pos)
        QTest.mouseRelease(recipient, button, pos=pos)
        self.pump()

    def ribbon(self, name):
        button = next(b for b in self.w.findChildren(QToolButton, "tool_" + name) if b.isVisible())
        self.press(button)
        return self.w.editor

    def fixture(self):
        frame = self.d.add("csys", "Datum CSYS", mode="offset")
        ref = self.d.add("plane", "Raised", mode="offset", plane=frame + ".XY", distance=5)
        self.w.sync()
        self.w.select("")
        self.v.fit()
        self.pump()
        return frame, ref

    def camera(self):
        v = self.v
        return v.camera, v.focus, QPointF(v.pan), v.scale

    def line(self, a, b):
        self.ribbon("line")
        t = self.w.editor
        for x, y in (a, b):
            self.press(self.v, self.v.project(t.frame().point((x, y, 0))).toPoint())

    def test_inferred_datum_ok_idle_canvas_finish_undo_parent_edit_and_reopen(self):
        w, v, d = self.w, self.v, self.d
        csys, ref = self.fixture()
        hidden = csys + ".YZ"
        w.visibility("hide", targets=(hidden,))
        before, depth, camera = d.state(), d.depth, self.camera()
        t = self.ribbon("sketch")
        self.assertEqual(t.setup.method.currentData(), "infer")
        self.assertEqual(t.pick_role, "plane")
        self.assertTrue(t.input_rows.rows["plane"].pick.isChecked())
        self.assertFalse(t.ok.isEnabled())
        self.assertEqual(w.tabs.key(w.tabs.currentIndex()), "Home")
        pos = v.project((35, 10, 5)).toPoint()
        self.assertEqual(v.candidates(pos), [ref])
        self.press(v, pos)
        self.assertEqual((v.selected, t.value("plane")), (ref, ref))
        self.assertEqual(t.frame().o, (0, 0, 5))
        self.assertFalse(t.clicks or t.elements)
        self.press(v, v.rect().center(), Qt.RightButton)
        shortcut = next(a for a in w.popup.actions() if a.data() == "cancel")
        w.popup.close()
        self.pump()
        self.press(t.ok)
        self.assertIs(w.editor, t)
        self.assertIsNone(t.setup)
        self.assertIs(v.overlay, t.overlay)
        self.assertEqual(w.tabs.key(w.tabs.currentIndex()), "Sketch")
        self.assertEqual((v.camera.x, v.camera.z), (t.frame().x, t.frame().z))
        self.assertTrue(t.show_grid and t.mode_bar.isVisible() and t.mode_bar.constraints.isVisible())
        self.assertFalse(self.host.isVisible() or t.drawing or t.live.isVisible() or t.ok.isEnabled())
        shortcut.trigger()
        self.pump()
        self.assertIs(w.editor, t)
        self.press(v, v.rect().center())
        self.assertFalse(t.elements or t.clicks)
        self.assertEqual((d.state(), d.depth), (before, depth))
        v.scale = 8
        v.focus = t.frame().o
        v.pan = QPointF(v.width() % 2 / 2, v.height() % 2 / 2)
        self.line((-10, -20), (10, -20))
        self.assertAlmostEqual(t.rules.local()[0]["x2"], 10)
        self.ribbon("circle")
        for x in (0, 10):
            self.press(v, v.project((x, 0, 5)).toPoint())
        t.tool("line")
        t.set_element("line", x=20, y=0, x2=5, y2=sqrt(75))
        t.tool("rectangle")
        t.set_element("rectangle", x=23, y=8, width=8, height=11)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertFalse(self.host.isVisible())
        uid = t.change.uid
        self.press(t.mode_bar.finish)
        self.assertIsNone(w.editor)
        self.assertEqual(d.depth, depth + 1)
        self.assertEqual(self.camera(), camera)
        self.assertEqual(w.tabs.key(w.tabs.currentIndex()), "Home")
        self.assertEqual(d.active.shapes[uid].BoundBox.ZMin, 5)
        self.assertEqual(len(d.active.shapes[uid].Edges), 7)
        w.select("")
        v.grab()
        self.assertIn(uid, w.scene_ids)
        self.assertLess(w.scene_ids[uid]["color"][0], 0.2)
        for key in ("ABS.XY", csys + ".XY", ref):
            self.assertTrue(v.displayed(key, "plane"))
            self.assertIn(key, {key for _, key, _ in v.hits})
        self.assertFalse(v.displayed(hidden, "plane"))
        self.assertIn(uid, v.candidates(v.project((5, -20, 5))))
        undo_redo(d, before)
        w.sync()
        with reopened(d) as other:
            self.assertEqual(other.design[other.target]["features"][-1]["args"]["plane"], ref)
            other.edit(ref, distance=8)
            self.assertAlmostEqual(other.active.shapes[uid].BoundBox.ZMin, 8)
            good = other.state(), other.depth
            with self.assertRaises(ValueError):
                other.edit(ref, distance="UnknownLength")
            self.assertEqual((other.state(), other.depth), good)

    def test_preselection_invalid_orientation_offset_cancel_and_next_command(self):
        w, v, d = self.w, self.v, self.d
        _, ref = self.fixture()
        w.select(ref)
        w.set_filter("solid")
        before, depth, camera = d.state(), d.depth, self.camera()
        t = self.ribbon("sketch")
        self.assertEqual(t.value("plane"), ref)
        t.set_value("horizontal", "ABS.Z")
        self.assertFalse(t.ok.isEnabled())
        self.assertEqual((d.state(), d.depth), (before, depth))
        t.set_value("horizontal", "ABS.X")
        t.setup.method.setCurrentIndex(t.setup.method.findData("new"))
        t.set_value("plane_dx", "4 mm")
        t.set_value("plane_rz", "90 deg")
        self.assertAlmostEqual(t.frame().x[1], 1)
        self.assertEqual(t.frame().o, (4, 0, 5))
        QTest.keyClick(v, Qt.Key_Return)
        self.pump()
        self.assertFalse(self.host.isVisible(), t.feedback.text())
        self.assertEqual(v.camera.x, t.frame().x)
        self.assertEqual(v.pick_filter, "solid")
        QTest.keyClick(v, Qt.Key_Escape)
        self.pump()
        self.assertIsNone(w.editor)
        self.assertIsNone(v.overlay)
        self.assertEqual((d.state(), d.depth, self.camera()), (before, depth, camera))
        t = self.ribbon("sketch")
        self.press(t.cancel)
        self.assertIsNone(w.editor)
        self.assertEqual(v.pick_filter, "solid")
        self.assertEqual((d.state(), d.depth), (before, depth))
        self.assertEqual(self.ribbon("extrude").kind, "extrude")

    def test_front_planar_face_and_explicit_corner_snapshot(self):
        w, v, d = self.w, self.v, self.d
        body = d.create("block", "Stock", length=64, width=32, height=8)
        w.sync()
        v.camera = ABS
        v.fit()
        before, depth = d.state(), d.depth
        t = self.ribbon("sketch")
        pt = v.project((45, 18, 8)).toPoint()
        self.assertEqual(len(v.scene.hits(v, QPointF(pt), "face")), 2)
        self.press(v, pt)
        self.assertEqual(t.value("plane"), body + ".Top")
        self.assertEqual(t.frame().o, (0, 0, 8))
        self.assertFalse(self.app.activePopupWidget())
        corner = v.project((63.88, 31.89, 8)).toPoint()
        self.press(v, corner)
        self.assertEqual(t.frame().o, (64, 32, 8))
        self.assertIn("fixed offsets", t.feedback.text())
        self.press(v, pt)
        self.assertEqual(t.frame().o, (0, 0, 8))
        self.press(v, corner)
        self.press(t.ok)
        self.assertFalse(self.host.isVisible())
        self.assertEqual(t.frame().o, (64, 32, 8))
        t.set_element("line", x=-20, y=-4, x2=-6, y2=-4)
        self.assertEqual((d.state(), d.depth), (before, depth))
        uid = t.change.uid
        self.press(t.mode_bar.finish)
        with reopened(d) as other:
            box = other.active.shapes[uid].BoundBox
            self.assertEqual((box.XMin, box.YMin, box.ZMin), (44, 28, 8))
            other.revise(body, height=12)
            self.assertAlmostEqual(other.active.shapes[uid].BoundBox.ZMin, 12)
        undo_redo(d, before)

    def test_feature_first_cancel_and_finish_preserve_the_form_and_one_undo(self):
        w, d = self.w, self.d
        _, ref = self.fixture()
        w.select(ref)
        before, depth, camera = d.state(), d.depth, self.camera()
        caller = self.ribbon("extrude")
        caller.set_value("end", "5 mm")
        self.press(caller.begin_section)
        t = w.editor
        self.assertEqual(t.value("plane"), ref)
        self.press(t.cancel)
        self.assertIs(w.editor, caller)
        self.assertIsNone(caller.nested)
        self.assertEqual(caller.value("end"), "5 mm")
        self.press(caller.begin_section)
        t = w.editor
        self.press(t.ok)
        self.assertIs(w.caller, caller)
        self.assertFalse(self.host.isVisible())
        t.set_element("rectangle", x=-10, y=-5, width=20, height=10)
        self.press(t.mode_bar.finish)
        self.assertIs(w.editor, caller)
        self.assertTrue(self.host.isVisible())
        self.assertEqual(self.camera(), camera)
        self.assertEqual(caller.nested["args"]["plane"], ref)
        self.assertEqual((d.state(), d.depth), (before, depth))
        self.press(caller.begin_section)
        self.assertIsNone(w.editor.setup)
        self.assertFalse(self.host.isVisible())
        self.press(w.editor.mode_bar.cancel)
        self.assertIs(w.editor, caller)
        self.assertEqual(caller.value("end"), "5 mm")
        uid = caller.change.uid
        self.press(caller.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 1000)
        self.assertEqual(d.depth, depth + 1)
        undo_redo(d, before)

    def test_inference_toggles_follow_parameter_controls_and_context_menu(self):
        self.w.select("ABS.XY")
        task = self.ribbon("sketch")
        self.press(task.ok)
        for toggle, switch in ((task.mode_bar.snap, task.snap), (task.mode_bar.infer, task.infer)):
            old = switch.isChecked()
            self.press(toggle)
            self.assertEqual((toggle.isChecked(), switch.isChecked()), (not old, not old))
            self.press(self.v, self.v.rect().center(), Qt.RightButton)
            menu = self.w.popup
            item = next(a for a in menu.actions() if a.text() == switch.text())
            self.assertFalse(item.icon().isNull())
            self.assertEqual(item.isChecked(), not old)
            menu.close()
            item.trigger()
            self.pump()
            self.assertEqual((toggle.isChecked(), switch.isChecked()), (old, old))
        self.assertFalse(task.elements)
        self.press(task.mode_bar.cancel)
        self.assertEqual(self.d.depth, 0)

    def test_coincident_axis_labels_keep_both_pick_ids_and_separate_after_move(self):
        frame, _ = self.fixture()
        self.v.camera = ABS
        self.v.fit()
        self.pump()

        def counts():
            with patch.object(self.v, "tag", wraps=self.v.tag) as draw:
                self.v.grab()
                labels = [call.args[1] for call in draw.call_args_list]
            return [labels.count(name) for name in "XYZ"]

        self.assertEqual(counts(), [1, 1, 1])
        self.w.set_filter("axis")
        self.pump()
        hits = self.v.candidates(self.v.project((16, 0, 0)).toPoint())
        self.assertTrue({"ABS.X", frame + ".X"}.issubset(hits))
        # Same pixel coordinates in this view, but two different frames in 3D.
        self.d.edit(frame, offset=(0, 0, 10))
        self.w.sync()
        self.pump()
        self.assertEqual(counts(), [2, 2, 2])

    def test_preview_orientation_and_origin_cancel_restore_previous_projection(self):
        w, d, v = self.w, self.d, self.v
        _, ref = self.fixture()
        point = d.add("point", "Station", xyz=(14, 3, 8))
        w.sync()
        w.select(ref)
        v.set_perspective(True)
        v.fit()
        self.pump()
        before, depth, camera = d.state(), d.depth, self.camera()
        task = self.ribbon("sketch")
        self.assertFalse(v.perspective)
        task.setup.origin.setCurrentIndex(task.setup.origin.findData("point"))
        self.pump()
        self.assertEqual(task.pick_role, "origin")
        self.assertFalse(task.ok.isEnabled())
        self.assertTrue(task.input_rows.rows["origin"].isVisible())
        w.select(point)
        self.pump()
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        self.assertEqual(task.frame().o, (14, 3, 5))
        w.select("ABS.Z")
        self.assertEqual(task.value("origin"), point)
        self.press(task.look)
        self.assertEqual(v.camera.z, task.frame().z)
        self.press(task.cancel)
        self.assertTrue(v.perspective)
        self.assertEqual((d.state(), d.depth, self.camera()), (before, depth, camera))

    def test_remote_plane_fits_local_input_and_reveals_offscreen_result(self):
        w, d, v = self.w, self.d, self.v
        frame = d.add("csys", "Remote", offset=(2400, 1800, 0))
        plane = d.add("plane", "Remote support", mode="offset", plane=frame + ".XY", distance=5)
        d.create("block", "Distant assembly context", length=1500, width=300, height=60)
        w.sync()
        v.focus, v.scale, v.pan = ABS.o, 8, QPointF()
        v.show_supports = True
        w.select(plane)
        self.pump()
        original = v.camera
        self.assertFalse(v.rect().contains(v.project(d.ref(plane).o).toPoint()))
        t = self.ribbon("sketch")
        self.press(t.ok)
        self.assertTrue(v.rect().contains(v.project(d.ref(plane).o).toPoint()))
        self.assertGreater(v.scale * 20, 50)
        t.set_element("line", x=-10, y=0, x2=10, y2=0)
        uid = t.change.uid
        self.press(t.mode_bar.finish)
        self.assertEqual(v.camera, original)
        self.assertTrue(v.show_supports)
        self.assertTrue(v.displayed(plane, "plane"))
        self.assertTrue(v.rect().contains(v.project(d.ref(plane).o).toPoint()))
        self.assertEqual(v.selected, uid)
        w.command("fit_selection")
        self.assertGreater(v.scale * 20, 100)

    def test_curves_keep_the_support_visible_and_respect_the_saved_sketch_colour(self):
        w, v, d = self.w, self.v, self.d
        frame, ref = self.fixture()
        uid = d.create("sketch", "Path", plane=ref, elements=[
            dict(type="line", x=-10, y=-20, x2=10, y2=-20)
        ])
        d.create("curve_line", "Rail", x=0, y=10, z=5, x2=20, y2=10, z2=5)
        saved = d.design
        saved[d.target]["features"][0]["color"] = [0.7, 0.1, 0.35]
        d.commit(d.plan_design(saved, uid))
        w.sync()
        self.assertTrue(v.displayed(ref, "plane"))
        self.assertTrue(v.displayed(frame + ".XY", "plane"))
        self.assertEqual(tuple(w.scene_ids[uid]["color"]), (0.7, 0.1, 0.35))
        w.visibility("hide", targets=(ref,))
        self.assertFalse(v.displayed(ref, "plane"))
        w.visibility("show", targets=(ref,))
        self.assertTrue(v.displayed(ref, "plane"))
        d.create("block", "Body", length=20, width=30, height=4)
        w.sync()
        w.select("")
        self.assertFalse(v.displayed(ref, "plane"))
        w.toggle_supports()
        self.assertTrue(v.displayed(ref, "plane"))

    def test_sketch_quiets_3d_labels_until_reference_pick_or_finish(self):
        w, v = self.w, self.v
        frame, ref = self.fixture()
        w.select(ref)
        t = self.ribbon("sketch")
        self.press(t.ok)
        t.set_element("circle", x=0, y=0, diameter=20)
        self.ribbon("line")
        self.press(v, v.project((20, 0, 5)).toPoint())
        QTest.mouseMove(v, v.project((5, sqrt(75), 5)).toPoint())
        self.pump()
        state = v.selected, set(v.hidden), dict(v.flags), t.clicks[:]

        def capture():
            with patch.object(v, "tag", wraps=v.tag) as draw:
                image = v.grab().toImage()
                labels = {call.args[1] for call in draw.call_args_list}
            pos = (v.project((12, 6, 5)) * image.devicePixelRatio()).toPoint()
            return labels, image.pixelColor(pos).blue()

        tags = {"ABS", "Datum CSYS", "WCS", "Raised"}
        quiet, blue = capture()
        self.assertFalse(quiet & tags)
        self.assertTrue(t.show_grid and t.show_axes)
        t.arm("plane")
        self.pump()
        picking, tinted = capture()
        self.assertTrue(tags.issubset(picking))
        self.assertGreater(blue, tinted + 15)
        self.assertIn(ref, v.candidates(v.project((35, 10, 5))))
        t.arm("")
        self.pump()
        self.assertFalse(capture()[0] & tags)
        self.assertEqual((v.selected, v.hidden, v.flags, t.clicks), state)
        self.press(v, v.project((5, sqrt(75), 5)).toPoint())
        self.press(t.mode_bar.finish)
        self.assertTrue(tags.issubset(capture()[0]))
        self.assertTrue(v.displayed(frame + ".XY", "plane"))

    def test_reattach_empty_sketch_clears_reference_target_and_restores_filter(self):
        w, v, d = self.w, self.v, self.d
        _, ref = self.fixture()
        w.set_filter("solid")
        w.select("ABS.XY")
        before = d.state(), d.depth
        t = self.ribbon("sketch")
        self.press(t.ok)
        v.fit()
        self.press(t.mode_bar.panel)
        row = t.input_rows.rows["plane"]
        self.press(row.target)
        self.assertIs(w.intent.pointer.source, row)
        self.assertTrue(row.pick.isChecked())
        pos = v.project((35, 10, 5)).toPoint()
        self.assertEqual(v.candidates(pos), [ref])
        self.press(v, pos)
        self.assertEqual(t.value("plane"), ref)
        self.assertEqual(t.pick_role, "")
        self.assertEqual(v.pick_filter, "solid")
        self.assertFalse(row.pick.isChecked())
        self.assertIsNone(w.intent.pointer.source)
        self.assertFalse(t.elements or t.clicks)
        self.press(t.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def choose_setup(self, box, key):
        index = box.findData(key)
        self.assertGreaterEqual(index, 0, key)
        box.showPopup()
        self.pump()
        view = box.view()
        item = view.model().index(index, 0)
        view.scrollTo(item)
        self.pump()
        self.press(view.viewport(), view.visualRect(item).center())

    def test_fresh_model_xy_and_center_choose_the_visible_datum(self):
        from core.templates import new_project

        w, v = self.w, self.v
        w.replace(new_project())
        self.d = d = w.doc
        csys, = d.nodes
        v.fit()
        self.pump()
        before = d.state(), d.depth
        xy = csys + ".XY"
        pos = v.project((20, 13, 0)).toPoint()
        for command in ("plane", "sketch"):
            w.select("")
            t = self.ribbon(command)
            self.assertEqual(v.candidates(pos), [xy])
            QTest.mouseMove(v, pos)
            self.pump()
            self.assertEqual(v.hover, xy)
            self.press(v, pos)
            self.assertFalse(self.app.activePopupWidget())
            self.assertTrue(t.ok.isEnabled(), t.feedback.text())
            if command == "plane":
                self.assertEqual(t.plane_inputs.binding["plane"], xy)
            else:
                self.assertEqual(t.value("plane"), xy)
                origin = v.project((0, 0, 0)).toPoint()
                self.assertEqual(v.candidates(origin), [csys])
                self.press(v, origin)
                self.assertEqual((v.selected, t.value("plane")), (csys, xy))
            self.press(t.cancel)
            self.assertEqual((d.state(), d.depth), before)
        w.select("")
        w.visibility("hide", targets=(csys,))
        t = self.ribbon("sketch")
        self.assertEqual(v.candidates(pos), ["ABS.XY"])
        self.press(v, pos)
        self.assertEqual(t.value("plane"), "ABS.XY")
        self.press(t.cancel)

    def test_distinct_systems_quickpick_named_absolute_and_new_plane(self):
        w, d, v = self.w, self.d, self.v
        a = d.add("csys", "System A")
        b = d.add("csys", "System B")
        w.sync()
        v.camera = ABS
        v.fit()
        self.pump()
        before = d.state(), d.depth
        t = self.ribbon("sketch")
        pos = v.project((14, 12, 0)).toPoint()
        self.press(v, pos)
        popup = w.popup
        choices = {action.data(): action for action, _ in popup.candidates}
        self.assertEqual(set(choices), {a + ".XY", b + ".XY"})
        self.assertFalse(t.ok.isEnabled())
        self.press(popup, popup.actionGeometry(choices[b + ".XY"]).center())
        self.assertEqual(t.value("plane"), b + ".XY")
        self.choose_setup(t.fields["plane"], "ABS.XY")
        self.assertEqual(t.value("plane"), "ABS.XY")
        self.choose_setup(t.fields["plane"], a)
        self.assertEqual(t.value("plane"), a + ".XY")
        self.choose_setup(t.fields["plane"], b + ".YZ")
        self.choose_setup(t.setup.method, "new")
        self.assertNotIn("csys", t.input_rows.rows["plane"].kinds)
        self.assertFalse(w.selection.accepts(a))
        w.select(a)
        self.assertEqual(t.value("plane"), b + ".YZ")
        self.choose_setup(t.setup.method, "infer")
        self.assertIn("csys", t.input_rows.rows["plane"].kinds)
        self.assertTrue(w.selection.accepts(a))
        self.press(t.cancel)
        self.assertEqual((d.state(), d.depth), before)
        d.edit(b, offset=(0, 0, 10))
        w.sync()
        w.select("")
        t = self.ribbon("sketch")
        # Same projected pixel, different depths. No owner may be silently dropped.
        self.assertEqual(set(v.candidates(pos)), {a + ".XY", b + ".XY"})
        self.press(t.cancel)

    def test_preselected_system_uses_xy_work_origin_undo_and_native_edit(self):
        w, d, v = self.w, self.d, self.v
        frame = d.add("csys", "Fixture", offset=(70, 30, 5), angles=(0, 0, 90))
        w.sync()
        v.fit()
        self.pump()
        before, depth = d.state(), d.depth
        item = w.items[frame]
        w.tree.scrollToItem(item)
        self.pump()
        self.press(w.tree.viewport(), w.tree.visualItemRect(item).center())
        self.assertEqual(v.selected, frame)
        w.set_filter("solid")
        t = self.ribbon("sketch")
        self.assertEqual(t.value("plane"), frame + ".XY")
        self.assertEqual(t.frame().o, (70, 30, 5))
        self.choose_setup(t.setup.origin, "work")
        self.assertEqual(t.value("origin"), "ABS.O")
        self.assertEqual(t.setup.origin.currentData(), "work")
        self.assertFalse(t.input_rows.rows["origin"].isVisible())
        self.assertEqual(t.frame().o, (0, 0, 5))
        self.assertAlmostEqual(t.frame().x[1], 1)
        self.press(t.ok)
        self.assertFalse(self.host.isVisible())
        self.assertNotIn("csys", t.input_rows.rows["plane"].kinds)
        self.assertEqual(t.fields["plane"].findData(frame), -1)
        self.assertEqual(v.pick_filter, "solid")
        self.assertEqual((d.state(), d.depth), (before, depth))
        t.set_element("line", x=2, y=0, x2=12, y2=0)
        uid = t.change.uid
        self.press(t.mode_bar.finish)
        self.assertEqual(d.depth, depth + 1)
        bounds = d.active.shapes[uid].BoundBox
        self.assertAlmostEqual(bounds.XMax, 0)
        self.assertAlmostEqual(bounds.YMax, 12)
        undo_redo(d, before)
        w.sync()
        with reopened(d) as other:
            args = other.design[other.target]["features"][-1]["args"]
            self.assertEqual((args["plane"], args["origin"]), (frame + ".XY", "ABS.O"))
            other.edit(frame, offset=(95, 60, 11), angles=(0, 0, 180))
            bounds = other.active.shapes[uid].BoundBox
            self.assertAlmostEqual(bounds.XMin, -12)
            self.assertAlmostEqual(bounds.YMax, 0)
            self.assertAlmostEqual(bounds.ZMin, 11)
            good = other.state(), other.depth
            with self.assertRaises(ValueError):
                other.edit(frame, offset=("5 deg", 0, 0))
            self.assertEqual((other.state(), other.depth), good)

    def test_rejected_point_preserves_plane_and_describes_current_choices(self):
        w, d = self.w, self.d
        csys = d.add("csys", "Fixture")
        pin = d.add("point", "Pin", xyz=(90, 70, 10))
        w.sync()
        w.select("")
        before = d.state(), d.depth
        t = self.ribbon("sketch")
        item = w.items[pin]
        w.tree.scrollToItem(item)

        def reject():
            # Keep the floating support panel clear of the navigator target.
            self.host.move(415, 180)
            self.pump()
            self.press(w.tree.viewport(), w.tree.visualItemRect(item).center())

        reject()
        self.assertFalse(t.ok.isEnabled())
        self.assertEqual(t.feedback.text(), "Select a work-part CSYS, plane or planar face")
        self.choose_setup(t.fields["plane"], csys)
        self.choose_setup(t.setup.origin, "work")
        w.appearance.apply("ja", "dark")
        self.pump()
        for key in ("new", "infer"):
            self.choose_setup(t.setup.method, key)
            reject()
            self.assertIn("作業パート", t.feedback.text())
            self.assertEqual("座標系" in t.feedback.text(), key == "infer")
            self.assertEqual((t.value("plane"), t.value("origin")), (csys + ".XY", "ABS.O"))
            self.assertTrue(t.ok.isEnabled())
        self.press(t.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_work_origin_discards_corner_and_preserves_explicit_point_choice(self):
        w, d, v = self.w, self.d, self.v
        point = d.add("point", "Pin", xyz=(14, 3, 9))
        d.create("block", "Stock", length=64, width=32, height=8)
        w.sync()
        v.camera = ABS
        v.fit()
        self.pump()
        before = d.state(), d.depth
        t = self.ribbon("sketch")
        self.press(v, v.project((63.88, 31.89, 8)).toPoint())
        self.assertEqual(t.frame().o, (64, 32, 8))
        self.choose_setup(t.setup.origin, "work")
        self.assertEqual(t.frame().o, (0, 0, 8))
        self.assertIsNone(t.setup.corner)
        self.choose_setup(t.setup.origin, "point")
        self.assertFalse(t.ok.isEnabled())
        w.select(point)
        self.assertEqual(t.frame().o, (14, 3, 8))
        self.choose_setup(t.setup.origin, "work")
        self.assertEqual(t.frame().o, (0, 0, 8))
        self.choose_setup(t.setup.origin, "point")
        self.assertEqual(t.value("origin"), point)
        self.assertEqual(t.frame().o, (14, 3, 8))
        self.choose_setup(t.setup.origin, "infer")
        self.assertEqual(t.value("origin"), "")
        self.press(t.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_work_part_origin_is_definition_local_and_both_labels_fit(self):
        from PySide6.QtWidgets import QStyle, QStyleOptionComboBox
        from assembly.actions import add_component
        from core.frames import Frame

        w, d = self.w, self.d
        part = d.commit(add_component(d, "Bracket", frame=Frame((120, 200, 40))))
        w.sync()
        w.switch_work(part)
        frame = d.add("csys", "Datum CSYS", offset=(55, -20, 5))
        d.move_wcs(delta=(13, 8, 2))
        w.sync()
        w.select(frame)
        self.pump()
        before = d.state(), d.depth
        t = self.ribbon("sketch")
        self.choose_setup(t.setup.origin, "work")
        for language, theme in (("ja", "dark"), ("ja", "light"), ("en", "dark"), ("en", "light")):
            w.appearance.apply(language, theme)
            self.pump()
            self.assertEqual((t.value("plane"), t.value("origin")), (frame + ".XY", "ABS.O"))
            self.assertEqual(t.frame().o, (0, 0, 5))
            self.assertEqual(d.model.world[part].point(t.frame().o), (120, 200, 45))
            self.assertEqual(t.setup.origin.currentText(),
                             "作業パートの原点" if language == "ja" else "Use Work Part Origin")
            for box in (t.fields["plane"], t.setup.origin):
                options = QStyleOptionComboBox()
                box.initStyleOption(options)
                area = box.style().subControlRect(QStyle.CC_ComboBox, options,
                                                  QStyle.SC_ComboBoxEditField, box)
                self.assertGreaterEqual(area.width(), box.fontMetrics().horizontalAdvance(box.currentText()) + 4)
        self.press(t.cancel)
        self.assertEqual(d.work, part)
        self.assertEqual((d.state(), d.depth), before)

    def test_named_csys_options_cancel_then_accept_and_finish_caller(self):
        from PySide6.QtWidgets import QDialogButtonBox

        w, d = self.w, self.d
        _, ref = self.fixture()
        raised = d.add("csys", "Raised frame", offset=(12, 8, 6))
        w.sync()
        w.select(ref)
        self.pump()
        before = d.state(), d.depth
        caller = self.ribbon("extrude")
        caller.set_value("end", "5 mm")
        self.press(caller.begin_section)
        t = w.editor
        row = t.input_rows.rows["plane"]
        self.assertEqual(t.value("plane"), ref)
        for action in (QDialogButtonBox.Cancel, QDialogButtonBox.Ok):
            self.press(row.more)
            dialog = row.options_dialog
            self.assertGreaterEqual(dialog.type.findData("csys"), 0)
            choices = dialog.candidates
            target = next(choices.item(i) for i in range(choices.count())
                          if choices.item(i).data(Qt.UserRole) == raised)
            choices.scrollToItem(target)
            self.pump()
            self.press(choices.viewport(), choices.visualItemRect(target).center())
            self.assertEqual(t.value("plane"), ref)
            self.press(dialog.actions.button(action))
        self.assertEqual(t.value("plane"), raised + ".XY")
        self.assertEqual(t.frame().o, (12, 8, 6))
        self.press(t.ok)
        t.set_element("rectangle", x=0, y=0, width=10, height=3)
        self.press(t.mode_bar.finish)
        self.assertIs(w.editor, caller)
        self.assertEqual(caller.value("end"), "5 mm")
        self.assertEqual(caller.nested["args"]["plane"], raised + ".XY")
        self.assertEqual((d.state(), d.depth), before)
        self.press(caller.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def choose_visible(self, box, key):
        self.press(box)
        menu = box.view()
        index = menu.model().index(box.findData(key), 0)
        self.assertTrue(index.isValid(), key)
        menu.scrollTo(index)
        self.pump()
        self.press(menu.viewport(), menu.visualRect(index).center())
        self.assertEqual(box.currentData(), key)

    def test_child_sketch_rearmed_infer_face_returns_after_finish_and_reopens(self):
        w, v, d = self.w, self.v, self.d
        plate = d.create("block", "Plate", length=64, width=32, height=8)
        w.sync()
        self.choose_visible(w.filter, "face")
        before, depth, filters = d.state(), d.depth, w.filters.snapshot()
        v.camera, v.focus, v.scale = ABS, (32, 16, 8), 8
        v.pan = QPointF(v.width()%2/2, v.height()%2/2)
        v.update()
        self.pump()
        pos = v.project((43, 15, 8)).toPoint()
        self.press(v, pos)
        menu = w.popup
        top = next(a for a, _ in menu.candidates if w.face_support(a.data()) == plate+".Top")
        self.press(menu, menu.actionGeometry(top).center())
        t = self.ribbon("extrude")
        p = w.caller
        self.assertEqual(t.value("plane"), plate+".Top")
        self.press(t.cancel)
        self.assertIs(w.editor, p)
        p.set_value("end", "Lift = 5 mm")
        self.choose_visible(w.intent.rule, "Single")
        self.choose_visible(w.intent.rule, "Infer")
        self.assertEqual(p.edge_hover.awaiting, "section_keys")
        self.press(v, pos)
        t = w.editor
        self.assertIs(w.caller, p)
        self.assertEqual(t.frame().o, (0, 0, 8))
        self.press(t.ok)
        self.assertFalse(self.host.isVisible())
        # Exact pixel stations for dimensional assertions even after a compact-view fit.
        v.focus, v.scale = (32, 16, 8), 8
        v.pan = QPointF(v.width()%2/2, v.height()%2/2)
        v.update()
        self.pump()
        self.ribbon("rectangle")
        for xyz in ((18, 10, 8), (38, 20, 8)):
            self.press(v, v.project(xyz).toPoint())
        self.assertTrue(t.mode_bar.finish.isEnabled(), t.feedback.text())
        self.press(t.mode_bar.finish)
        self.assertIs(w.editor, p)
        self.assertEqual((d.state(), d.depth), (before, depth))
        self.assertFalse(p.edge_hover.pending or p.edge_hover.awaiting)
        self.assertEqual(p.nested["args"]["plane"], plate+".Top")
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.press(p.ok)
        self.assertEqual(w.filters.snapshot(), filters)
        self.assertEqual(d.depth, depth + 1)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 1000)
        with reopened(d) as other:
            other.revise(plate, height=12)
            other.parameter("Lift", "length", "7 mm")
            body = other.active.shapes[uid]
            self.assertAlmostEqual(body.Volume, 1400)
            self.assertAlmostEqual(body.BoundBox.ZMin, 12)
            self.assertAlmostEqual(body.BoundBox.ZMax, 19)
        undo_redo(d, before)

    def test_child_sketch_cancel_restores_partial_chain_and_pick_settings(self):
        w, v, d = self.w, self.v, self.d
        sketch = d.create("sketch", "Rail", plane="ABS.XY", elements=[
            dict(type="polyline", closed=False, points=[[2, 2], [18, 2], [18, 14]])])
        w.sync()
        before, filters = (d.state(), d.depth), w.filters.snapshot()
        v.camera, v.focus, v.scale = ABS, (10, 8, 0), 10
        v.update()
        self.pump()
        p = self.ribbon("extrude")
        p.set_value("end", "5 mm")
        self.choose_visible(w.intent.rule, "Chain")
        self.press(v, v.project((10, 2, 0)).toPoint())
        self.assertEqual(p.edge_hover.pending, sketch+":Edge1")
        waiting = (p.active, p.edge_hover.pending, w.filters.snapshot(), self.camera())
        self.press(p.begin_section)
        t = w.editor
        self.press(t.ok)
        self.line((3, 4), (15, 4))
        self.assertTrue(t.mode_bar.finish.isEnabled(), t.feedback.text())
        self.press(t.mode_bar.cancel)
        self.assertIs(w.editor, p)
        self.assertIsNone(p.nested)
        self.assertEqual((p.active, p.edge_hover.pending, w.filters.snapshot(), self.camera()), waiting)
        self.assertEqual(w.intent.rule.currentData(), "Chain")
        self.assertFalse(p.change or p.ok.isEnabled())
        self.press(v, v.project((18, 8, 0)).toPoint())
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[p.change.uid].Area, 140)
        self.press(p.cancel)
        self.assertEqual(w.filters.snapshot(), filters)
        self.assertEqual((d.state(), d.depth), before)

    def test_child_sketch_uses_active_dimensions_while_another_row_waits(self):
        w, d = self.w, self.d
        before = d.state(), d.depth
        p = self.ribbon("extrude")
        p.set_value("end", "Depth = 5 mm")
        p.set_value("thickness", "Wall = 1 mm")
        p.set_value("offset_mode", "Symmetric")
        self.choose_visible(w.intent.rule, "Tangent")
        p.set_value("angle", "OldAngle = 10 deg")
        self.press(p.begin_section)
        t = w.editor
        self.press(t.ok)
        self.assertEqual(set(t.parameters()), {"Depth", "Wall"})
        t.set_element("line", x=0, y=0, x2="Depth + Wall", y2=0)
        self.assertTrue(t.mode_bar.finish.isEnabled(), t.feedback.text())
        self.press(t.mode_bar.cancel)
        self.assertEqual(p.value("angle"), "OldAngle = 10 deg")
        self.choose_visible(w.intent.rule, "section_face")
        self.assertEqual(p.edge_hover.awaiting, "section_face")
        self.press(p.begin_section)
        t = w.editor
        self.press(t.ok)
        t.set_element("line", x=0, y=0, x2="Depth + Wall", y2=0)
        self.assertTrue(t.mode_bar.finish.isEnabled(), t.feedback.text())
        self.press(t.mode_bar.finish)
        self.assertFalse(p.edge_hover.awaiting)
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[p.change.uid].Volume, 30)
        self.press(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
