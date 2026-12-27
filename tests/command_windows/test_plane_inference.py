"""Actual pointer routes for Inferred Datum Plane in a new millimetre Model."""
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.model import Document
from core.templates import new_project
from ui.shell.language import japanese
from .test_host import WindowCase


class InferredPlane(WindowCase):
    def setUp(self):
        super().setUp()
        self.w.replace(new_project())
        self.d = self.w.doc
        self.v = self.w.view
        self.csys, = self.d.nodes
        self.xy = self.csys + ".XY"
        screen = self.w.screen().availableGeometry()
        self.w.resize(min(1470, screen.width()-10), min(932, screen.height()-24))
        self.w.move(0, 0)
        self.pump()
        self.v.fit()
        self.pump()

    def before(self):
        return self.d.state(), self.d.depth

    def test_finder_matches_inferred_menu_names_and_retains_previous_aliases(self):
        before = self.before()
        for name, key in (("Inferred", "inferred"), ("At Distance", "offset"), ("At Angle", "angle"),
                          ("Offset from plane", "offset"), ("Rotate about axis", "angle"),
                          ("Two Lines", "Two Lines"), ("Offset from datum", "Offset from datum")):
            self.w.search("Datum Plane / " + name)
            self.pump()
            self.assertEqual(self.w.editor.mode.currentData(), key)
            self.press(self.w.editor.cancel)
            self.assertEqual(self.before(), before)

    def press(self, widget, pos=None):
        point = pos if pos is not None else widget.rect().center()
        self.assertIs(self.app.widgetAt(widget.mapToGlobal(point)), widget)
        QTest.mousePress(widget, Qt.LeftButton, pos=point)
        QTest.mouseRelease(widget, Qt.LeftButton, pos=point)
        self.pump()

    def start(self):
        self.press(self.w.ribbon_buttons["plane"])
        p = self.w.editor
        self.assertEqual((p.mode.currentIndex(), p.mode.currentData()), (0, "inferred"))
        self.assertFalse(p.mode.itemIcon(0).isNull())
        self.assertEqual(p.active, "objects")
        self.assertTrue(p.steps["objects"].pick.isChecked())
        self.assertIs(self.w.intent.pointer.source, p.steps["objects"])
        return p

    def type_distance(self, panel, value):
        box = panel.fields["distance"]
        self.press(box)
        box.selectAll()
        QTest.keyClicks(box, value)
        self.pump()

    def outer_plane(self):
        uid = self.d.add("plane", "Elevated", mode="offset", plane=self.xy, distance=5)
        self.w.sync()
        self.v.fit()
        self.pump()
        return uid

    def test_csys_xy_real_pick_preview_native_parent_edit_and_undo(self):
        before = self.before()
        p = self.start()
        self.assertIsNone(p.change)
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        pos = self.v.project((20, 13, 0)).toPoint()
        QTest.mouseMove(self.v, pos, 10)
        self.pump()
        self.assertEqual(self.v.hover, self.xy)
        self.assertEqual(self.v.candidates(QPointF(pos)), [self.xy])
        self.press(self.v, pos)
        self.assertEqual(p.effective_mode(), "offset")
        self.assertEqual(p.steps["objects"].box.currentData(), self.xy)
        self.assertEqual(p.plane_inputs.binding, {"plane": self.xy})
        self.assertEqual(self.v.selected, self.xy)
        self.assertEqual(self.v.handle.kind, "translate")
        self.type_distance(p, "3 deg")
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        self.assertIsNone(self.v.handle)
        self.type_distance(p, "5 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = p.change.uid
        self.assertEqual(self.v.result.frames[uid].o, (0, 0, 5))
        self.assertNotIn(uid, self.v.candidates(self.v.project((36, 25, 5))))
        self.assertEqual(before, self.before())
        self.press(p.ok)
        self.assertEqual(self.d.depth, before[1] + 1)
        self.assertEqual(self.d.nodes[uid]["plane"], self.xy)
        self.assertEqual(self.d.nodes[uid]["mode"], "offset")
        self.d.undo()
        self.assertEqual(self.before(), before)
        self.d.redo()
        self.d.edit(self.csys, offset=(0, 0, 7))
        self.assertEqual(self.d.ref(uid).o, (0, 0, 12))
        committed = self.before()
        with self.assertRaises(ValueError):
            self.d.edit(uid, plane=uid)
        self.assertEqual(self.before(), committed)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Offset.FCStd")
            self.d.save(path)
            restored = Document.open(path)
            try:
                self.assertEqual(restored.nodes[uid]["plane"], self.xy)
                self.assertEqual(restored.ref(uid).o, (0, 0, 12))
            finally:
                restored.close()

    def test_standalone_datum_preselection_apply_and_cancel(self):
        first = self.outer_plane()
        point = self.v.project((36, 25, 5)).toPoint()
        self.press(self.v, point)
        self.assertEqual(self.v.selected, first)
        before = self.before()
        p = self.start()
        self.assertEqual(p.plane_inputs.binding, {"plane": first})
        self.type_distance(p, "5 mm")
        uid = p.change.uid
        self.assertEqual(self.v.result.frames[uid].o, (0, 0, 10))
        self.press(p.apply)
        self.assertEqual(self.d.nodes[uid]["plane"], first)
        self.assertEqual(self.d.depth, before[1]+1)
        self.assertFalse(p.apply.isEnabled())
        self.assertFalse(p.steps["objects"].complete)
        self.w.select(self.xy)
        self.assertTrue(p.ok.isEnabled())
        self.assertEqual(p.plane_inputs.binding, {"plane": self.xy})
        self.press(p.cancel)
        self.assertEqual(self.d.depth, before[1]+1)
        self.assertFalse(self.v.group_picks)
        self.w.command("undo")
        self.assertEqual(before, self.before())

    def test_named_absolute_clear_wrong_pick_and_explicit_method(self):
        self.w.set_filter("solid")
        before = self.before()
        p = self.start()
        self.assertEqual(self.w.filter.currentData(), "all")
        step = p.steps["objects"]
        self.press(step.more)
        dialog = step.options_dialog
        available = {dialog.type.itemData(i) for i in range(dialog.type.count())}
        self.assertTrue({"csys", "plane", "axis", "point", "edge", "face"} <= available)
        choices = dialog.candidates
        item = next(choices.item(i) for i in range(choices.count())
                    if choices.item(i).data(Qt.UserRole) == "ABS.XY")
        choices.scrollToItem(item)
        self.pump()
        self.press(choices.viewport(), choices.visualItemRect(item).center())
        self.press(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.plane_inputs.binding, {"plane": "ABS.XY"})
        self.type_distance(p, "8 mm")
        self.press(p.steps["objects"].clear)
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(self.v.handle)
        self.w.select(self.xy)
        self.assertEqual(self.v.result.frames[p.change.uid].o, (0, 0, 8))
        valid = p.change
        for wrong in ("ABS", "ABS.Z"):
            self.w.select(wrong)
            self.assertIs(p.change, valid)
            self.assertEqual(p.plane_inputs.binding, {"plane": self.xy})
            self.assertEqual(self.v.selected, self.xy)
            self.assertIs(self.w.tree.currentItem(), self.w.items[self.xy])
        p.mode.setCurrentIndex(p.mode.findData("principal"))
        self.pump()
        self.assertEqual(p.active, "parent")
        self.w.select(self.xy)
        self.assertEqual(p.mode.currentData(), "principal")
        self.assertEqual(p.fields["parent"].currentData(), "ABS")
        self.press(p.cancel)
        self.assertEqual(self.w.filter.currentData(), "solid")
        self.assertEqual(before, self.before())

    def test_overlap_quickpick_and_stale_action(self):
        first = self.outer_plane()
        second = self.d.add("plane", "Also elevated", mode="offset", plane="ABS.XY", distance=5)
        self.w.sync()
        self.pump()
        before = self.before()
        p = self.start()
        point = self.v.project((36, 25, 5)).toPoint()
        self.press(self.v, point)
        popup = self.w.popup
        self.assertTrue(popup.current())
        actions = {a.data(): a for a, _ in popup.candidates}
        self.assertEqual(set(actions), {first, second})
        self.assertIsNone(p.change)
        self.press(popup, popup.actionGeometry(actions[second]).center())
        self.assertEqual(p.plane_inputs.binding, {"plane": second})
        self.press(p.steps["objects"].clear)
        self.press(self.v, point)
        popup = self.w.popup
        old = next(a for a, _ in popup.candidates if a.data() == first)
        popup.close()
        p.mode.setCurrentIndex(p.mode.findData("principal"))
        self.pump()
        self.assertFalse(popup.current())
        old.trigger()
        self.assertEqual(p.mode.currentData(), "principal")
        self.assertEqual(p.plane_inputs.refs, ())
        self.press(p.cancel)
        self.assertEqual(before, self.before())

    def test_inferred_reference_combinations_preserve_input_order(self):
        pt = self.d.add("point", "P", xyz=(4, 0, 0))
        pt2 = self.d.add("point", "Q", xyz=(0, 3, 0))
        self.w.sync()
        self.pump()
        before = self.before()
        for picks, mode in [
            ((self.xy, "ABS.X"), "angle"),
            (("ABS.X", self.xy), "angle"),
            (("ABS.X", "ABS.Y"), "axes"),
            ((self.xy, "ABS.YZ"), "bisector"),
            (("ABS.O", pt), "two"),
            (("ABS.O", pt, pt2), "three"),
            ((pt, "ABS.Y"), "axis_point"),
            (("ABS.O", "ABS.YZ"), "parallel"),
        ]:
            with self.subTest(picks=picks):
                self.w.select("")
                p = self.start()
                for uid in picks:
                    self.w.select(uid)
                    self.pump()
                self.assertEqual(p.effective_mode(), mode)
                self.assertEqual(p.plane_inputs.refs, picks)
                self.assertTrue(p.ok.isEnabled(), p.feedback.text())
                self.assertEqual(set(p.plane_inputs.binding.values()), set(picks))
                self.assertIn(f"({len(picks)})", p.steps["objects"].pick.text())
                self.press(p.cancel)
                self.assertEqual(self.before(), before)

    def test_new_model_prompt_switches_without_changing_the_view(self):
        from ui.shell.new_part import show_origin

        w = self.w
        before = self.before()
        w.appearance.apply("ja", "dark")
        show_origin(w)
        en = "Select a datum plane for a sketch or start a modeling command"
        ja = "スケッチ用のデータム平面を選ぶか、モデリングコマンドを開始します。"
        self.assertEqual(w.prompt.text(), ja)
        for language, theme in (("en", "dark"), ("ja", "light"), ("en", "light")):
            w.appearance.apply(language, theme)
            self.pump()
            self.assertEqual(w.prompt.text(), ja if language == "ja" else en)
            self.assertFalse(self.v.visible("ABS"))
            self.assertTrue(self.v.displayed(self.xy, "plane"))
            self.assertEqual(self.before(), before)

    def test_live_plane_normal_switches_without_reformatting_coordinates(self):
        w = self.w
        before = self.before()
        w.appearance.apply("ja", "dark")
        self.pump()
        p = self.start()
        self.press(self.v, self.v.project((20, 13, 0)).toPoint())
        self.type_distance(p, "5 mm")
        self.assertEqual(p.feedback.text(), "ABS   0   0   5 mm\n法線   0   0   1")
        p.fields["distance"].setText("6 mm")
        self.assertEqual(p.feedback.text(), "ABS   0   0   6 mm\n法線   0   0   1")
        reverse = p.fields["reverse"]
        p.scroll.ensureWidgetVisible(reverse)
        self.pump()
        self.press(reverse)
        self.type_distance(p, "12.5 mm")
        change = p.change
        self.assertEqual(change.result.frames[change.uid].z, (0, 0, -1))
        vector = "   1.74533e-06   -0.707107   0.707107"
        self.assertEqual(japanese("Normal" + vector), "法線" + vector)
        self.assertEqual(japanese("Normal   Plane"), "Normal   Plane")
        for language, theme in (("ja", "dark"), ("en", "light"), ("ja", "light"), ("en", "dark")):
            w.appearance.apply(language, theme)
            self.pump()
            label = "法線" if language == "ja" else "Normal"
            self.assertEqual(p.feedback.text(), f"ABS   0   0   12.5 mm\n{label}   0   0   -1")
            self.assertIs(p.change, change)
            self.assertEqual(p.fields["distance"].text(), "12.5 mm")
        self.press(p.cancel)
        self.assertEqual(self.before(), before)

    def test_narrow_inferred_row_localizes_without_changing_the_preview(self):
        p = self.start()
        self.w.select(self.xy)
        self.type_distance(p, "5 mm")
        change = p.change
        self.host.resize(310, 440)
        for language, theme in (("ja", "dark"), ("ja", "light"), ("en", "dark"), ("en", "light")):
            with self.subTest(language=language, theme=theme):
                self.w.appearance.apply(language, theme)
                self.pump()
                text = japanese("Inferred") if language == "ja" else "Inferred"
                self.assertEqual(p.mode.currentText(), text)
                self.assertIs(p.change, change)
                self.assertEqual(p.fields["distance"].text(), "5 mm")
                step = p.steps["objects"]
                self.assertFalse(p.scroll.horizontalScrollBar().isVisible())
                self.assertGreaterEqual(step.pick.width(), step.pick.sizeHint().width())
                self.assertIn(self.xy, p.plane_inputs.refs)
                self.assert_footer(p)
                self.press(step.target)
                self.assertIs(self.w.intent.pointer.source, step)
        self.press(p.cancel)

    def test_linear_edge_pair_offset_grip_native_reference_replay(self):
        first = self.d.create("curve_line", "Rail A", x=40, y=15, z=5, x2=85, y2=15, z2=5)
        second = self.d.create("curve_line", "Rail B", x=40, y=40, z=5, x2=85, y2=40, z2=5)
        self.w.sync()
        self.v.fit()
        self.pump()
        before = self.before()
        # An idle viewport click on a free curve gives the whole feature.
        # Inside Datum Plane the same click identifies its individual edge.
        self.press(self.v, self.v.project((65, 15, 5)).toPoint())
        self.assertEqual(self.v.selected, first)
        self.press(self.w.ribbon_buttons["plane"])
        pre = self.w.editor
        self.assertEqual(pre.value("method"), "Two Lines")
        self.assertEqual(pre.value("source"), first)
        self.assertEqual(pre.active, "edge2")
        proposed = pre.value("name")
        self.press(pre.cancel)
        self.w.select("")
        self.start()
        self.press(self.v, self.v.project((65, 15, 5)).toPoint())
        p = self.w.editor
        self.assertEqual(p.value("name"), proposed)
        self.assertEqual(p.value("method"), "Two Lines")
        self.assertEqual(p.active, "edge2")
        self.assertFalse(p.value("second"))
        self.assertFalse(p.ok.isEnabled())
        self.press(self.v, self.v.project((65, 40, 5)).toPoint())
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual((p.value("source"), p.value("second")), (first, second))
        self.assertEqual({(uid, edges) for uid, _, _, edges in self.v.selection_marks},
                         {(first, (1,)), (second, (1,))})
        self.assertEqual(self.v.result.frames[p.change.uid].o, (40, 15, 5))
        self.press(p.offset_choice)
        box = p.fields["offset"]
        self.press(box)
        box.selectAll()
        QTest.keyClicks(box, "5 mm")
        self.pump()
        self.assertEqual(self.v.result.frames[p.change.uid].o, (40, 15, 10))
        self.assertEqual(self.v.handle.kind, "translate")
        self.assertEqual(before, self.before())
        self.press(p.ok)
        uid = self.v.selected
        self.assertFalse(self.v.selection_marks)
        self.assertEqual(self.d.ref(uid).o, (40, 15, 10))
        self.assertEqual(self.d.depth, before[1]+1)
        # Preselect the resulting feature plane just as a user would any datum.
        self.press(self.w.ribbon_buttons["plane"])
        p = self.w.editor
        self.assertEqual(p.value("method"), "Offset from datum")
        self.assertEqual(p.value("plane"), uid)
        p.set_value("offset", "3 mm")
        self.press(p.ok)
        top = self.v.selected
        self.assertEqual(self.d.ref(top).o, (40, 15, 13))
        self.assertEqual(self.d.depth, before[1]+2)
        with TemporaryDirectory() as folder:
            file = Path(folder, "Rails.FCStd")
            self.d.save(file)
            restored = Document.open(file)
            try:
                restored.revise(first, y=10, y2=10)
                self.assertEqual(restored.ref(top).o, (40, 10, 13))
                valid = restored.state(), restored.depth
                for bad in ({"y":40, "y2":40}, {"y2":22, "z2":11}):
                    with self.assertRaises(ValueError):
                        restored.revise(first, **bad)
                    self.assertEqual((restored.state(), restored.depth), valid)
            finally:
                restored.close()

    def test_planar_face_and_following_datum_in_both_orders(self):
        body = self.d.create("block", "Base", x=65, y=45, z=0, length=40, width=20, height=12)
        self.w.sync()
        self.v.fit()
        self.pump()
        before = self.before()
        self.start()
        pos = self.v.project((85, 55, 12)).toPoint()
        QTest.mouseMove(self.v, pos, 10)
        self.pump()
        chosen = self.v.hover
        self.assertTrue(chosen.startswith(body + ":Face"))
        self.press(self.v, pos)
        p = self.w.editor
        self.assertEqual(p.value("method"), "Planar face")
        self.assertEqual(p.value("source"), body)
        p.set_value("offset", "5 mm")
        self.press(p.ok)
        source = self.v.selected
        self.assertEqual(self.d.ref(source).o, (85, 55, 17))
        self.assertEqual(self.d.depth, before[1]+1)
        self.w.select(chosen)
        self.press(self.w.ribbon_buttons["plane"])
        self.assertEqual(self.w.editor.value("method"), "Planar face")
        self.press(self.w.editor.cancel)
        self.w.select("")
        self.start()
        self.w.select(source)
        p = self.w.editor
        self.assertEqual(p.value("plane"), source)
        p.set_value("offset", "2 mm")
        self.assertEqual(self.v.result.frames[p.change.uid].o, (85, 55, 19))
        self.press(p.cancel)
        self.w.command("undo")
        self.assertEqual(before, self.before())

    def test_inferred_mirrored_direction_normal_and_amount_drag(self):
        self.w.select(self.xy)
        p = self.start()
        self.type_distance(p, "5 mm")
        self.press(p.fields["flip_distance"])
        frame = self.v.result.frames[p.change.uid]
        self.assertEqual((frame.o, frame.z), ((0, 0, -5), (0, 0, -1)))
        self.press(p.fields["reverse"])
        self.assertEqual(self.v.result.frames[p.change.uid].z, (0, 0, 1))
        self.press(p.fields["flip_distance"])
        self.v.repaint()
        handle = self.v.handle
        start = handle.knob.toPoint()
        delta = self.v.project((0, 0, 2)) - self.v.project((0, 0, 0))
        end = start + delta.toPoint()
        self.assertIs(self.app.widgetAt(self.v.mapToGlobal(start)), self.v)
        QTest.mousePress(self.v, Qt.LeftButton, pos=start)
        self.assertIs(self.v.moving, handle)
        QTest.mouseMove(self.v, end, 10)
        QTest.mouseRelease(self.v, Qt.LeftButton, pos=end)
        self.pump()
        self.assertAlmostEqual(self.v.result.frames[p.change.uid].o[2], 7, delta=.25)
        self.press(p.cancel)
        self.assertEqual(self.d.depth, 0)

    def test_motion_row_owns_axis_input_and_clear_restores_draft(self):
        self.w.select(self.xy)
        p = self.start()
        self.type_distance(p, "5 mm")
        self.click(self.section(p, "Position"))
        p.scroll.ensureWidgetVisible(p.motion_buttons)
        self.pump()
        self.press(p.motion_buttons.layout().itemAt(1).widget())
        _kind, box, angle, _, _, field = p.motion_rows[0]
        self.assertEqual(p.active, field)
        self.w.select("ABS.Y")
        self.pump()
        self.assertEqual(p.plane_inputs.refs, (self.xy,))
        self.assertEqual(box.currentData(), "ABS.Y")
        angle.setText("90")
        self.pump()
        self.assertAlmostEqual(self.v.result.frames[p.change.uid].o[0], 5)
        p.scroll.ensureWidgetVisible(p.steps["objects"].clear)
        self.pump()
        self.press(p.steps["objects"].clear)
        self.w.select(self.xy)
        self.pump()
        self.assertEqual(len(p.motion_rows), 1)
        self.assertEqual(p.motion_rows[0][1].currentData(), "ABS.Y")
        self.assertAlmostEqual(self.v.result.frames[p.change.uid].o[0], 5)
        self.press(p.cancel)
        self.assertEqual(self.d.depth, 0)

    def test_after_apply_selection_options_are_immediately_ready(self):
        self.w.select(self.xy)
        p = self.start()
        self.press(p.apply)
        self.assertFalse(p.steps["objects"].complete)
        step = p.steps["objects"]
        self.press(step.more)
        self.assertTrue(hasattr(step, "options_dialog"))
        dialog = step.options_dialog
        self.assertTrue(dialog.isVisible())
        self.press(dialog.actions.button(QDialogButtonBox.Cancel))
        self.press(p.cancel)
        self.assertEqual(self.d.depth, 1)

    def test_empty_panel_recovers_auto_height_and_keeps_manual_resize(self):
        panel = self.start()
        default = self.host.size()
        self.w.select(self.xy)
        self.pump()
        self.assertGreater(self.host.height(), default.height())
        self.press(panel.steps["objects"].clear)
        self.assertEqual(self.host.size(), default)
        self.w.select(self.xy)
        self.pump()
        self.press(panel.cancel)
        self.w.select(self.xy)
        preselected = self.start()
        self.type_distance(preselected, "5 mm")
        self.press(preselected.cancel)
        self.w.select("")
        panel = self.start()
        self.assertEqual(self.host.size(), default)
        self.host.resize(382, 418)
        self.pump()
        manual = self.host.size()
        self.w.select(self.xy)
        self.pump()
        self.assertEqual(self.host.size(), manual)
        self.press(panel.cancel)
        self.w.select("")
        panel = self.start()
        self.assertEqual(self.host.size(), manual)
        self.press(panel.cancel)

    def test_two_lines_keeps_its_position_on_both_sides_of_the_menu(self):
        panel = self.start()
        start = self.before()
        panel.name.setText("Support")
        titles = [panel.mode.itemText(i) for i in range(panel.mode.count())]
        self.assertEqual(titles[:3], ["Inferred", "At Distance", "At Angle"])
        self.assertEqual(titles[5], "Two Lines")
        for index, kind in [(5, "geometry_plane"), (0, "plane")]:
            box = self.w.editor.mode
            box.showPopup()
            self.pump()
            view = box.view()
            item = view.model().index(index, 0)
            view.scrollTo(item)
            self.pump()
            self.press(view.viewport(), view.visualRect(item).center())
            current = self.w.editor
            self.assertEqual(current.kind, kind)
            self.assertEqual(current.mode.currentIndex(), index)
            self.assertEqual([current.mode.itemText(i) for i in range(current.mode.count())], titles)
            self.assertEqual(self.before(), start)
        self.assertEqual(self.w.editor.name.text(), "Support")
        self.press(self.w.editor.cancel)
