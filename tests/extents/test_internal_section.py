"""The pending sketch is a selectable section, not a separate history operation."""
from math import sqrt

from PySide6.QtCore import QPointF

from core.design import index
from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session
from verification.actions import reopened, undo_redo


class InternalSection(WindowCase):
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon
    choose = test_sketch_session.SketchSession.choose_visible

    def camera(self):
        v = self.w.view
        v.camera, v.focus, v.scale = ABS, (32, 16, 8), 8
        v.pan = QPointF(40 + v.width()%2/2, v.height()%2/2)
        v.update()
        self.pump()

    def pos(self, x, y):
        return self.w.view.project((x, y, 8)).toPoint()

    def begin(self, *, preselect=False):
        w, d = self.w, self.d
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1560, screen.width()-12), min(920, screen.height()-60))
        w.activateWindow()
        self.plate = d.create("block", "Plate", length=64, width=32, height=8)
        w.sync()
        self.pump()
        self.camera()
        self.before = d.state(), d.depth
        if preselect:
            self.choose(w.filter, "face")
            self.press(w.view, self.pos(43, 15))
            menu = w.popup
            top = next(a for a, _ in menu.candidates if w.face_support(a.data()) == self.plate+".Top")
            self.press(menu, menu.actionGeometry(top).center())
        self.filters = w.filters.snapshot()
        self.selected = w.view.selected
        self.ribbon("extrude")
        if not preselect:
            w.editor.set_value("end", "Lift = 5 mm")
            self.press(w.view, self.pos(43, 15))
        t = w.editor
        self.assertIsNotNone(w.caller)
        self.assertEqual(t.value("plane"), self.plate+".Top")
        self.press(t.ok)
        self.camera()
        return t

    def finish(self, t):
        w, d = self.w, self.d
        p = w.caller
        self.press(t.mode_bar.finish)
        self.assertIs(w.editor, p)
        if p.value("end") != "Lift = 5 mm":
            p.set_value("end", "Lift = 5 mm")
        self.camera()
        self.choose(w.intent.rule, "Single")
        self.owner = p.nested["id"]
        self.assertIn(self.owner, w.scene_ids)
        self.assertNotIn(self.owner, d.active.shapes)
        self.assertFalse(p.change or p.ok.isEnabled())
        self.assertEqual((d.state(), d.depth), self.before)
        return p

    def mixed(self, preselect):
        t = self.begin(preselect=preselect)
        for tool, first, last in (("circle", (22, 16), (32, 16)),
                                  ("line", (42, 16), (27, 16 + sqrt(75))),
                                  ("line", (12, 3), (32, 3))):
            self.ribbon(tool)
            self.press(self.w.view, self.pos(*first))
            self.press(self.w.view, self.pos(*last))
        self.assertIn("tangent", [r["type"] for r in t.relations])
        return self.finish(t)

    def sheet(self, p, area):
        self.assertTrue(p.change, p.feedback.text())
        body = p.change.model.parts[self.d.target].shapes[p.change.uid]
        self.assertFalse(body.Solids)
        self.assertEqual(len(body.Faces), 1)
        self.assertAlmostEqual(body.Area, area)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_preselected_support_single_repick_cancel_and_next_command(self):
        w, d = self.w, self.d
        p = self.mixed(True)
        pos = self.pos(22, 3)
        edge = self.owner+":Edge3"
        self.assertEqual(w.view.candidates(pos), [edge])
        w.filters.restore({"curve": {"Circle"}})
        self.assertFalse(w.view.candidates(pos))
        w.filters.restore({"curve": {"Line"}})
        self.assertEqual(w.view.candidates(pos), [edge])
        self.press(w.view, pos)
        self.sheet(p, 100)
        self.assertEqual(p.edge_hover.member_ids, (edge,))
        self.assertIn((self.owner, "seed", (), (3,)), w.view.selection_marks)
        p.set_value("output", "Solid")
        self.assertFalse(p.change or p.ok.isEnabled())
        self.assertEqual(w.view.candidates(pos), [edge])
        self.press(p.extent_rows["section_keys"].clear)
        self.assertFalse(p.value("section_keys") or p.ok.isEnabled())
        p.set_value("output", "Inferred")
        self.press(w.view, pos)
        self.sheet(p, 100)
        self.press(p.cancel)
        self.assertEqual(w.filters.snapshot(), self.filters)
        self.assertNotIn(self.owner, w.names)
        self.assertNotIn(self.owner, w.scene_ids)
        self.assertFalse(w.view.selection_marks)
        self.assertEqual(w.view.selected, self.selected)
        w.select("")
        self.assertEqual((d.state(), d.depth), self.before)
        self.choose(w.filter, "all")
        p = self.ribbon("extrude")
        self.assertIsNone(p.nested)
        self.assertFalse(p.value("section_keys") or p.change)
        self.press(p.cancel)

    def test_feature_first_tangent_reedit_commit_reopen_parent_edit_and_lost_seed(self):
        w, d = self.w, self.d
        p = self.mixed(False)
        self.press(w.view, self.pos(34.5, 16 + sqrt(75)/2))
        expected = sqrt(300)*5
        self.sheet(p, expected)
        keys = p.value("section_keys")
        self.assertEqual(p.edge_hover.member_ids, (self.owner+":Edge2",))
        for cancel in (True, False):
            self.press(p.begin_section)
            t = w.editor
            t.name.setText("Renamed")
            self.pump()
            self.press(t.mode_bar.cancel if cancel else t.mode_bar.finish)
            self.assertEqual(p.value("section_keys"), keys)
            self.assertEqual(w.names[self.owner] == "Renamed", not cancel)
            self.sheet(p, expected)
        uid = p.change.uid
        self.press(p.ok)
        self.assertEqual(d.depth, self.before[1] + 1)
        with reopened(d) as other:
            args = index(other.design[other.target]["features"])[uid]["args"]
            self.assertEqual((args["section"], args["section_keys"]), (self.owner, keys))
            other.revise(self.plate, height=12)
            body = other.active.shapes[uid]
            self.assertAlmostEqual(body.Area, expected)
            self.assertAlmostEqual(body.BoundBox.ZMin, 12)
            self.assertAlmostEqual(body.BoundBox.ZMax, 17)
            held = other.state(), other.depth
            with self.assertRaises(ValueError):
                other.revise(self.owner, elements=[dict(type="circle", x=22, y=16, diameter=20)],
                             relations=[])
            self.assertEqual((other.state(), other.depth), held)
        w.select(uid)
        edit = self.open("edit")
        self.assertTrue(edit.change, edit.feedback.text())
        self.assertEqual(edit.value("section_keys"), keys)
        self.press(edit.cancel)
        undo_redo(d, self.before[0])

    def test_stale_quickpick_after_parent_expression_moves_the_sketch(self):
        w, d = self.w, self.d
        t = self.begin()
        for y in ("Lift - 2 mm", "Lift - 1 mm"):
            t.tool("line")
            t.set_element("line", x=12, y=y, x2=32, y2=y)
        p = self.finish(t)
        self.press(w.view, self.pos(22, 3.5))
        menu = w.popup
        self.assertEqual(len(menu.candidates), 2)
        late = menu.candidates[0][0]
        menu.close()
        generation = p.collector.pick_generation
        p.set_value("end", "Lift = 10 mm")
        self.pump()
        self.assertNotEqual(p.collector.pick_generation, generation)
        late.trigger()
        self.pump()
        self.assertFalse(p.value("section_keys") or p.change)
        self.assertFalse(w.view.candidates(self.pos(22, 3.5)))
        self.press(w.view, self.pos(22, 8))
        self.sheet(p, 200)
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[p.change.uid].BoundBox.YMin, 8)
        self.press(p.cancel)
        self.assertEqual((d.state(), d.depth), self.before)

    def test_reediting_pending_geometry_cannot_silently_retarget_the_seed(self):
        w, d = self.w, self.d
        t = self.begin()
        for y in (4, 12):
            t.tool("line")
            t.set_element("line", x=12, y=y, x2=32, y2=y)
        p = self.finish(t)
        self.press(w.view, self.pos(22, 4))
        self.sheet(p, 100)
        keys = p.value("section_keys")
        self.press(p.begin_section)
        t = w.editor
        t.set_element("line", x=12, y=7, x2=32, y2=7)
        self.press(t.mode_bar.finish)
        self.assertFalse(p.change or p.ok.isEnabled())
        self.assertEqual(p.value("section_keys"), keys)
        self.assertFalse(w.view.selection_marks)
        self.assertFalse(w.view.candidates(self.pos(22, 4)))
        self.press(p.extent_rows["section_keys"].clear)
        self.press(w.view, self.pos(22, 7))
        self.sheet(p, 100)
        self.assertNotEqual(p.value("section_keys"), keys)
        self.press(p.cancel)
        self.assertEqual((d.state(), d.depth), self.before)

    def test_pending_sketch_cannot_be_added_as_a_dangling_secondary_owner(self):
        w, d = self.w, self.d
        p = self.mixed(False)
        pos = self.pos(45, 0)
        choices = w.view.candidates(pos)
        self.press(w.view, pos)
        if len(choices) > 1:
            menu = w.popup
            shape = d.active.shapes[self.plate]
            top = next(a for a, _ in menu.candidates
                       if shape.getElement(a.data().partition(":")[2]).BoundBox.ZMin > 7)
            self.press(menu, menu.actionGeometry(top).center())
        self.assertEqual(p.value("section"), self.plate)
        self.assertTrue(p.change, p.feedback.text())
        saved = p.change.uid, p.value("section_keys"), w.view.selection_marks
        self.press(w.view, self.pos(22, 3))
        self.assertEqual((p.change.uid, p.value("section_keys"), w.view.selection_marks), saved)
        self.assertIn("internal sketch first", w.prompt.text())
        self.press(p.cancel)
        self.assertEqual((d.state(), d.depth), self.before)

    def test_deleting_an_earlier_curve_renumbers_the_label_but_keeps_the_saved_edge(self):
        w = self.w
        t = self.begin()
        for y in (4, 12, 20):
            t.tool("line")
            t.set_element("line", x=12, y=y, x2=32, y2=y)
        p = self.finish(t)
        self.press(w.view, self.pos(22, 12))
        self.sheet(p, 100)
        box = p.fields["section_keys"]
        keys = box.value()
        self.assertEqual(box.list.item(0).text(), "Edge2")
        self.press(p.begin_section)
        t = w.editor
        self.assertEqual(t.current, 0)
        self.press(t.mode_bar.panel)
        t.scroll.ensureWidgetVisible(t.remove)
        self.pump()
        self.press(t.remove)
        self.press(t.mode_bar.panel)
        self.press(t.mode_bar.finish)
        self.assertEqual(box.value(), keys)
        self.assertEqual(box.list.item(0).text(), "Edge1")
        self.assertEqual(box.menu.currentText(), "Edge1")
        self.assertEqual(p.edge_hover.member_ids, (self.owner+":Edge1",))
        self.sheet(p, 100)
        body = p.change.model.parts[self.d.target].shapes[p.change.uid]
        self.assertAlmostEqual(body.BoundBox.YMin, 12)
        self.press(p.cancel)
