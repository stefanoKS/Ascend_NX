"""The active row owns its candidates in the real command window."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox
from tests.mate_options.test_values import Panel
from verification.base_trials import fixture


class InputRows(Panel):
    def setUp(self):
        doc = fixture()
        self.addCleanup(doc.close)
        self.show(doc)
        self.ids = {rec["name"]:rec["id"] for rec in doc.design[doc.target]["features"]}
        self.start = doc.state(), doc.depth

    def dismiss(self, p):
        self.click(p.cancel)
        self.assertIsNone(self.w.editor)
        self.assertFalse(self.w.intent.pointer.isVisible())
        self.assertEqual((self.d.state(), self.d.depth), self.start)

    def test_solid_target_uses_its_own_filters_and_rejects_cross_input_picks(self):
        p = self.panel("fillet", self.ids["Housing"])
        s = p.input_rows.rows["target"]
        self.click(s.more)
        dialog = s.options_dialog
        self.assertGreaterEqual(dialog.type.findData("solid"), 0)
        self.assertLess(dialog.type.findData("curve"), 0)
        self.assertLess(dialog.type.findData("component"), 0)
        dialog.reject()
        self.app.processEvents()
        self.click(s.target)
        self.assertFalse(self.w.selection.accepts(self.ids["Bore"]))
        self.assertTrue(self.w.selection.accepts(self.ids["Sleeve"]))
        self.w.select(self.ids["Bore"])
        self.assertEqual(p.value("target"), self.ids["Housing"])
        self.w.select(self.ids["Sleeve"])
        self.assertEqual(p.value("target"), self.ids["Sleeve"])
        self.assertFalse(p.value("edges"))
        self.dismiss(p)

    def test_plane_filter_is_compatible_and_explicit_named_choice_does_not_commit(self):
        p = self.panel("block")
        s = p.input_rows.rows["plane"]
        self.click(s.more)
        dlg = s.options_dialog
        self.assertGreaterEqual(dlg.type.findData("plane"), 0)
        self.assertGreaterEqual(dlg.type.findData("face"), 0)
        self.assertLess(dlg.type.findData("solid"), 0)
        dlg.search.setText("ZX")
        xz = next(dlg.candidates.item(i) for i in range(dlg.candidates.count())
                  if dlg.candidates.item(i).data(Qt.UserRole) == "ABS.ZX")
        self.assertFalse(xz.isHidden())
        dlg.candidates.setCurrentItem(xz)
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.value("plane"), "ABS.ZX")
        self.click(s.target)
        self.w.select("ABS.XY")
        self.assertEqual(p.value("plane"), "ABS.XY")
        self.dismiss(p)

    def test_through_curves_ordered_choices_keep_pick_order_and_are_cancellable(self):
        p = self.panel("through_curves")
        s = p.input_rows.rows["sections"]
        self.click(s.more)
        dlg = s.options_dialog
        self.assertTrue(dlg.rule and dlg.rule.findData("Single") >= 0)
        self.assertLess(dlg.type.findData("solid"), 0)
        wanted = [self.ids["Segment"], self.ids["Bore"]]
        before = p.value("sections")
        self.assertFalse(before)
        def check_items(dlg):
            for uid in wanted:
                item = next(dlg.candidates.item(i) for i in range(dlg.candidates.count())
                            if dlg.candidates.item(i).data(Qt.UserRole) == uid)
                item.setCheckState(Qt.Checked)
        check_items(dlg)
        dlg.reject()
        self.app.processEvents()
        self.assertEqual(before, p.value("sections"))
        self.click(s.more)
        dlg = s.options_dialog
        check_items(dlg)
        self.click(dlg.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.value("sections"), wanted)
        self.assertEqual(p.value("guides") if "guides" in p.fields else [], [])
        self.dismiss(p)

    def test_specialized_inputs_only_offer_their_live_categories(self):
        for command, key, kind in (("shell","face","face"),("draft","direction","axis"),
                                   ("sketch","horizontal","axis"),("pcb_layout","plane","plane"),
                                   ("mold_split","target","solid"),("strip_layout","plane","plane")):
            with self.subTest(command=command):
                p = self.panel(command)
                row = p.input_rows.rows[key]
                self.click(row.more)
                dlg = row.options_dialog
                self.assertGreaterEqual(dlg.type.findData(kind), 0)
                self.assertLess(dlg.type.findData("component"), 0)
                self.assertFalse(row.target.icon().isNull())
                self.assertFalse(row.more.icon().isNull())
                dlg.reject()
                self.app.processEvents()
                self.dismiss(p)

    def test_extract_edges_via_view_menu_group_review_and_shift(self):
        uid = self.ids["Housing"]
        p = self.panel("extract_edge", uid)
        self.click(p.edge_step.select)
        w = self.w
        w.context(w.view.mapToGlobal(w.view.rect().center()))
        self.app.processEvents()
        menu = w.popup
        current = next(a.menu() for a in menu.actions() if a.menu()
                       and a.menu().objectName() == "extract_edge_rules")
        self.assertTrue(all(not a.icon().isNull() for a in current.actions()))
        action = next(a for a in current.actions() if a.objectName() == "rule_Face edges")
        menu.close()
        action.trigger()
        self.assertEqual(w.filter.currentData(), "face")
        w.select(uid + ":Face1")
        self.assertEqual(len(p.value("edges")), 4, w.prompt.text())
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.change.model.parts[self.d.target].shapes[p.change.uid].Edges), 4)
        first = p.explicit_edges.members[0]
        w.selection.choose(first, remove=True)
        self.assertEqual(len(p.value("edges")), 3)
        self.click(p.edge_step.clear)
        self.assertFalse(p.value("edges"))
        self.dismiss(p)

    def test_group_selection_round_trip_through_real_collectors(self):
        w = self.w
        picks = w.gestures.picks
        body = self.ids["Housing"]
        pair = (body + ":Edge1", body + ":Edge2")
        for command in ("extract_edge", "composite", "through_curves", "extrude"):
            with self.subTest(command=command):
                p = self.panel(command, body if command == "extract_edge" else "")
                if command == "extract_edge":
                    self.click(p.edge_step.select)
                if command == "extrude":
                    self.click(p.extent_rows["section_keys"].select)
                if command == "through_curves":
                    self.click(p.input_rows.rows["sections"].target)
                bar = w.intent
                bar.rule.setCurrentIndex(bar.rule.findData("Single"))
                self.assertTrue(picks.apply(pair[:1], append=False), w.prompt.text())
                self.assertEqual(picks.current(), pair[:1])
                self.assertTrue(picks.apply(pair[1:], append=True), w.prompt.text())
                self.assertEqual(picks.current(), pair)
                self.assertTrue(picks.apply(pair[:1], remove=True), w.prompt.text())
                self.assertEqual(picks.current(), pair[1:])
                self.dismiss(p)

    def test_two_sheet_supports_remove_last_and_reject_third_pick(self):
        import Part
        from FreeCAD import Vector
        from core.design import packed_shape
        from modeling.picks import side_token

        a, b = [self.d.create("imported", "Sheet " + str(x),
                brep=packed_shape(Part.makePlane(10, 10, Vector(x, 0, 0)))) for x in (0, 12)]
        self.w.sync()
        self.start = self.d.state(), self.d.depth
        p = self.panel("match_edge", a, tool=b)
        self.click(p.edge_step.select)

        def edge(owner, side):
            body = self.d.active.shapes[owner]
            sub = next(f"Edge{i}" for i in range(1, 5) if side_token(body, f"Edge{i}") == side)
            return owner + ":" + sub

        self.assertEqual(self.w.intent.rule.count(), 1)
        self.w.select(edge(a, "U max"))
        self.assertEqual(p.value("edges"), [["U max"]])
        self.w.select(edge(a, "U min"))
        self.assertEqual(p.value("tool"), b)
        self.assertEqual(p.value("edges"), [["U max"]])
        self.w.select(self.ids["Housing"] + ":Edge1")
        self.assertEqual(p.value("edges"), [["U max"]])
        self.w.select(edge(b, "U min"))
        self.assertTrue(p.change, p.feedback.text())
        self.w.select(edge(a, "V min"))
        self.assertEqual(p.value("edges"), [["U max"], ["U min"]])
        self.click(self.w.intent.back)
        self.assertEqual(p.value("edges"), [["U max"]])
        self.dismiss(p)

    def test_armed_chain_cannot_extract_every_edge_or_cross_to_another_support(self):
        a = self.ids["Housing"]
        b = self.d.create("block", "Spare", length=10, width=9, height=12, x=40)
        self.w.sync()
        self.start = self.d.state(), self.d.depth
        p = self.panel("extract_edge", a)
        self.click(p.edge_step.select)
        bar = self.w.intent
        bar.rule.setCurrentIndex(bar.rule.findData("Chain"))
        self.w.select(a + ":Face6")
        self.assertTrue(bar.back.isEnabled())
        self.w.select(b + ":Edge10")
        self.assertEqual(p.value("target"), a)
        self.assertFalse(p.explicit_edges.first)
        self.w.select(a + ":Edge10")
        self.assertEqual(p.explicit_edges.first, "Edge10")
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.apply.isEnabled())
        p.apply_now(close=True)
        self.assertIs(self.w.editor, p)
        self.assertEqual((self.d.state(), self.d.depth), self.start)
        self.click(bar.back)
        self.assertFalse(p.explicit_edges.first)
        self.click(bar.back)
        self.assertFalse(p.explicit_edges.support)
        self.assertEqual(self.w.filter.currentData(), "face")
        self.w.select(b + ":Face6")
        self.assertEqual(p.value("target"), b)
        self.w.select(b + ":Edge10")
        self.w.select(b + ":Edge12")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertFalse(p.advance_selection())
        self.assertGreater(len(p.value("edges")), 1)
        self.assertLess(len(p.value("edges")), 12)
        self.click(p.edge_step.clear)
        self.assertFalse(p.ok.isEnabled())
        self.dismiss(p)

    def test_changing_support_drops_old_points_instead_of_reusing_coincident_edges(self):
        a = self.ids["Housing"]
        b = self.d.create("block", "Coincident", length=30, width=20, height=10)
        self.w.sync()
        self.start = self.d.state(), self.d.depth
        p = self.panel("extract_edge", a)
        self.click(p.edge_step.select)
        self.w.select(a + ":Edge1")
        self.assertEqual(p.explicit_edges.members, (a + ":Edge1",))
        self.click(p.input_rows.rows["target"].target)
        self.w.select(b)
        self.assertEqual(p.value("target"), b)
        self.assertEqual(p.value("edges"), [])
        self.assertFalse(p.ok.isEnabled())
        self.click(p.edge_step.select)
        self.w.select(b + ":Edge2")
        self.assertEqual(p.explicit_edges.members, (b + ":Edge2",))
        self.assertTrue(p.ok.isEnabled())
        self.click(self.w.intent.back)
        self.assertEqual(p.value("edges"), [])
        self.click(p.input_rows.rows["target"].target)
        p.name.setText("Chosen path")
        self.assertFalse(p.ok.isEnabled())
        self.dismiss(p)

    def test_keyboard_search_never_accepts_an_old_or_ambiguous_candidate(self):
        p = self.panel("block")
        step = p.input_rows.rows["plane"]
        self.click(step.more)
        dlg = step.options_dialog
        before = p.value("plane")
        for text in ("nothing here", "ABS"):
            dlg.search.clear()
            QTest.keyClicks(dlg.search, text)
            QTest.keyClick(dlg.search, Qt.Key_Return)
            self.assertTrue(dlg.isVisible())
            self.assertTrue(dlg.problem.isVisible())
            self.assertEqual(p.value("plane"), before)
        dlg.search.clear()
        QTest.keyClicks(dlg.search, "ZX")
        QTest.keyClick(dlg.search, Qt.Key_Return)
        self.assertEqual(p.value("plane"), "ABS.ZX")
        self.app.processEvents()
        self.click(step.more)
        dlg = step.options_dialog
        dlg.search.setText("ABS")
        QTest.keyClick(dlg.search, Qt.Key_Down)
        expected = dlg.candidates.currentItem().data(Qt.UserRole)
        QTest.keyClick(dlg.candidates, Qt.Key_Return)
        self.app.processEvents()
        self.assertEqual(p.value("plane"), expected)
        self.dismiss(p)

    def test_staged_rule_uses_its_own_first_pick_filter(self):
        p = self.panel("extract_edge", self.ids["Housing"])
        self.click(p.edge_step.more)
        dlg = p.edge_step.options_dialog
        for rule, kind in (("Face edges", "face"), ("Single", "edge"), ("Chain", "face")):
            dlg.rule.setCurrentIndex(dlg.rule.findData(rule))
            self.assertEqual(dlg.type.currentData(), kind)
            self.assertEqual(self.w.filter.currentData(), "edge")
        dlg.accept()
        self.app.processEvents()
        self.assertEqual(self.w.filter.currentData(), "face")
        self.w.select(self.ids["Housing"] + ":Face6")
        self.assertEqual(self.w.filter.currentData(), "edge")
        self.dismiss(p)
        p = self.panel("extrude")
        step = p.extent_rows["section_keys"]
        self.click(step.more)
        dlg = step.options_dialog
        for rule, kind in (("Tangent", "edge"), ("Face edges", "face"), ("Infer", "all")):
            dlg.rule.setCurrentIndex(dlg.rule.findData(rule))
            self.assertEqual(dlg.type.currentData(), kind)
        dlg.accept()
        self.app.processEvents()
        self.assertEqual(self.w.filter.currentData(), "all")
        self.dismiss(p)

    def test_stale_command_options_cannot_modify_the_filter_or_input(self):
        p = self.panel("block")
        step = p.input_rows.rows["plane"]
        self.click(step.more)
        dlg = step.options_dialog
        state = p.value("plane"), self.w.filter.currentData(), self.w.selection.priority.currentData()
        dlg.search.setText("ZX")
        dlg.type.setCurrentIndex(dlg.type.findData("face"))
        dlg.priority.setCurrentIndex((dlg.priority.currentIndex()+1) % dlg.priority.count())
        self.d.create("block", "Later", length=4, width=7, height=9)
        self.start = self.d.state(), self.d.depth
        dlg.accept()
        self.assertEqual((p.value("plane"), self.w.filter.currentData(),
                          self.w.selection.priority.currentData()), state)
        self.app.processEvents()
        other = p.input_rows.rows["plane"]
        self.click(other.more)
        self.assertIs(getattr(other, "options_dialog", None), dlg)
        self.dismiss(p)

    def test_stale_type_action_cannot_change_another_row(self):
        p = self.panel("block")
        plane = p.input_rows.rows["plane"]
        position = p.input_rows.rows["position"]
        self.click(plane.target)
        pointer = self.w.intent.pointer
        pointer.populate()
        face = next(a.menu() for a in pointer.menu.actions() if a.data() == "face")
        planar = face.actions()[1]
        self.click(position.target)
        self.assertIs(pointer.source, position)
        active = self.w.filter.currentData()
        planar.trigger()
        self.assertEqual(self.w.filter.currentData(), active)
        self.assertIs(pointer.source, position)
        self.dismiss(p)

    def test_active_options_on_viewport_and_old_menu_after_cancellation(self):
        p = self.panel("extrude")
        self.click(p.extent_rows["section_keys"].select)
        w = self.w
        w.context(w.view.mapToGlobal(w.view.rect().center()))
        self.app.processEvents()
        menu = w.popup
        opt = next(a for a in menu.actions() if a.objectName() == "active_input_options")
        menu.close()
        opt.trigger()
        self.app.processEvents()
        box = p.extent_rows["section_keys"].options_dialog
        self.assertTrue(box.isVisible())
        self.assertGreaterEqual(box.rule.findData("Tangent"), 0)
        box.reject()
        self.app.processEvents()
        self.dismiss(p)
        opt.trigger()
        self.assertIsNone(w.editor)
