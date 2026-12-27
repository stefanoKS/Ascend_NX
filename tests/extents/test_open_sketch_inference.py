"""Extrude Infer can pick an isolated open path without detaching a touching profile."""

from math import pi, sqrt

from FreeCAD import Vector
from PySide6.QtCore import QPoint, QPointF
from PySide6.QtTest import QTest

from core.design import index
from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session
from ui.view import ISO
from verification.actions import reopened, undo_redo


CIRCLE = dict(type="circle", x=0, y=0, diameter=20)
TANGENT = dict(type="line", x=20, y=0, x2=5, y2=sqrt(75))
LINE = dict(type="line", x=-10, y=-20, x2=10, y2=-20)
CHAIN = dict(type="polyline", closed=False, points=[[-10, -20], [2, -20], [2, -12]])
BOX = dict(type="rectangle", x=18, y=10, width=8, height=11)
UP = dict(type="line", x=10, y=-20, x2=10, y2=-15)
FORK = [LINE, UP, dict(UP, y2=-26)]


class MixedSketch(WindowCase):
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon

    def fixture(self, elements, *, tilted=False):
        w, d = self.w, self.d
        self.v = v = w.view
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1560, screen.width()-12), min(920, screen.height()-60))
        w.activateWindow()
        self.base = d.add("csys", "Datum CSYS", mode="offset",
                          angles=(26, 30, 17) if tilted else (0, 0, 0))
        self.plane = d.add("plane", "Raised", mode="offset", plane=self.base+".XY", distance=5)
        self.sketch = d.create("sketch", "Profiles", plane=self.plane, elements=elements)
        self.frame = d.ref(self.plane)
        w.sync()
        w.select("")
        self.pump()
        v.camera = ISO
        v.scale = 10
        v.focus = self.frame.o
        v.pan = QPointF(90 + v.width()%2/2, v.height()%2/2)
        v.update()
        self.pump()
        self.before = d.state(), d.depth
        return self.start()

    def start(self):
        p = self.ribbon("extrude")
        p.set_value("end", "5 mm")
        self.pump()
        self.assertEqual(self.w.intent.rule.currentData(), "Infer")
        self.assertFalse(p.change)
        return p

    def pos(self, x, y):
        return self.v.project(self.frame.point((x, y, 0))).toPoint()

    def choose(self, rule):
        box = self.w.intent.rule
        self.press(box)
        menu = box.view()
        item = box.model().index(box.findData(rule), 0)
        menu.scrollTo(item)
        self.pump()
        self.press(menu.viewport(), menu.visualRect(item).center())
        self.assertEqual(box.currentData(), rule)

    def choose_pick(self, uid):
        menu = self.w.popup
        actions = {action.data(): action for action, _ in menu.candidates}
        self.press(menu, menu.actionGeometry(actions[uid]).center())

    def preview(self, p):
        self.assertTrue(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def check_pick(self, p, pos, seed, others=()):
        v, owner = self.v, self.sketch
        chosen = f"{owner}:Edge{seed}"
        self.assertEqual(v.candidates(pos), [chosen])
        QTest.mouseMove(v, pos + QPoint(16, 13))
        QTest.mouseMove(v, pos)
        self.pump()
        self.assertEqual(v.hover, chosen)
        marks = {(owner, "seed", (), (seed,))}
        if others:
            marks.add((owner, "related", (), others))
        self.assertEqual(set(v.selection_marks), marks)
        self.press(v, pos)
        shape = self.preview(p)
        self.assertFalse(shape.Solids)
        self.assertEqual(len(shape.Faces), len(others)+1)
        self.assertAlmostEqual(shape.Area, 100)
        self.assertEqual(set(v.selection_marks), marks)
        self.assertEqual(set(p.edge_hover.member_ids), {f"{owner}:Edge{i}" for i in (seed, *others)})
        self.assertEqual(self.w.intent.rule.currentData(), "Infer")
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def commit(self, p, rule):
        uid, d = p.change.uid, self.d
        self.press(p.ok)
        self.assertEqual(d.depth, self.before[1]+1)
        args = index(d.design[d.target]["features"])[uid]["args"]
        self.assertEqual((args["section"], args["output"]), (self.sketch, "Sheet"))
        row, = args["section_intents"]
        self.assertEqual(row["rule"], rule)
        self.assertEqual(row.get("within_feature", False), rule == "Connected")
        self.assertNotIn("Edge3", row["seed"])
        with reopened(d) as other:
            self.assertAlmostEqual(other.active.shapes[uid].Area, 100)
            other.edit(self.plane, distance=9)
            other.edit(self.base, angles=(32, 11, 17))
            self.assertAlmostEqual(other.active.shapes[uid].Area, 100)
            expected = other.ref(self.plane).point((-10, -20, 0))
            self.assertTrue(any((vertex.Point - Vector(*expected)).Length < 1e-6
                                for vertex in other.active.shapes[uid].Vertexes))
            state = other.state(), other.depth
            with self.assertRaises(ValueError):
                other.revise(self.sketch, elements=[CIRCLE, TANGENT, BOX])
            self.assertEqual((other.state(), other.depth), state)
        undo_redo(d, self.before[0])

    def test_isolated_line_on_shared_sketch_cancel_commit_and_parent_move(self):
        p = self.fixture([CIRCLE, TANGENT, LINE, BOX])
        pos = self.pos(0, -20)
        self.check_pick(p, pos, 3)
        p.set_value("output", "Solid")
        self.assertFalse(p.ok.isEnabled())
        self.press(p.cancel)
        self.assertFalse(self.v.selection_marks)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.w.select("")
        p = self.start()
        self.check_pick(p, pos, 3)
        self.commit(p, "Single")

    def test_connected_open_chain_uses_actual_leg_and_keeps_support(self):
        p = self.fixture([CIRCLE, TANGENT, CHAIN, BOX], tilted=True)
        self.assertEqual(len(self.v.candidates(self.pos(2, -20))), 1)
        self.check_pick(p, self.pos(2, -16), 4, (3,))
        keys, marks = p.value("section_keys"), self.v.selection_marks
        self.press(self.v, self.pos(-4, -20))
        self.assertEqual((p.value("section_keys"), self.v.selection_marks), (keys, marks))
        self.assertAlmostEqual(self.preview(p).Area, 100)
        self.commit(p, "Connected")

    def test_whole_feature_and_explicit_rules_stay_whole(self):
        p = self.fixture([CIRCLE, TANGENT, LINE, BOX])
        tree = self.w.tree
        item = self.w.items[self.sketch]
        original = self.host.pos()
        self.host.move(self.v.mapToGlobal(QPoint(12, 6)))
        tree.scrollToItem(item)
        self.pump()
        self.press(tree.viewport(), tree.visualRect(tree.indexFromItem(item, 0)).center())
        self.host.move(original)
        self.pump()
        self.assertFalse(p.change or p.value("section_keys"))
        self.assertEqual(p.value("section"), self.sketch)
        self.choose("section")
        pos = self.pos(0, -20)
        owners = self.v.candidates(pos)
        self.assertIn(self.sketch, owners)
        self.press(self.v, pos)
        if len(owners) > 1:
            self.choose_pick(self.sketch)
        self.assertFalse(p.change or p.value("section_keys"))
        self.choose("Feature")
        self.press(self.v, pos)
        self.assertEqual(p.edge_hover.count, 7)
        self.assertFalse(p.change)
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_no_partial_pick_for_closed_profiles_holes_and_tangencies(self):
        outer = dict(type="rectangle", x=-15, y=-15, width=30, height=30)
        p = self.fixture([CIRCLE, outer])
        pos = self.pos(0, -15)
        self.assertEqual(self.v.candidates(pos), [self.sketch])
        self.press(self.v, pos)
        self.assertFalse(p.value("section_keys"))
        self.assertAlmostEqual(self.preview(p).Volume, (900-100*pi)*5)
        self.press(p.cancel)
        self.d.revise(self.sketch, elements=[CIRCLE, TANGENT, LINE, BOX])
        self.w.sync()
        self.w.select("")
        p = self.start()
        self.v.pan -= QPointF(84, 0)
        self.v.update()
        self.pump()
        pos = self.pos(12.5, sqrt(75)/2)
        self.assertEqual(self.v.candidates(pos), [self.sketch])
        self.press(self.v, pos)
        self.assertFalse(p.change or p.value("section_keys"))

    def test_forks_and_crossings_do_not_pick_an_arbitrary_leg(self):
        cross = dict(type="line", x=0, y=-25, x2=0, y2=-15)
        p = self.fixture([*FORK, CIRCLE])
        pos = self.pos(-4, -20)
        self.assertEqual(self.v.candidates(pos), [self.sketch])
        self.press(self.v, pos)
        self.assertFalse(p.value("section_keys") or p.change or p.ok.isEnabled())
        self.assertIn("share an endpoint", p.feedback.text())
        self.choose("Connected")
        self.press(self.v, pos)
        self.assertFalse(p.change or p.value("section_keys"))
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.d.revise(self.sketch, elements=[LINE, CIRCLE, cross])
        self.w.sync()
        self.w.select("")
        p = self.start()
        self.assertEqual(self.v.candidates(pos), [self.sketch])
        self.press(self.v, pos)
        self.assertFalse(p.change or p.value("section_keys"))

    def test_two_paths_under_cursor_offer_quickpick_before_accepting_one(self):
        p = self.fixture([LINE, dict(LINE, y=-19, y2=-19)])
        self.v.camera = ABS
        self.v.scale = 8
        self.v.update()
        self.pump()
        pos = self.pos(0, -19.5)
        uids = {self.sketch+":Edge1", self.sketch+":Edge2"}
        self.assertEqual(set(self.v.candidates(pos)), uids)
        self.press(self.v, pos)
        self.assertFalse(p.change or p.value("section_keys"))
        self.assertEqual({action.data() for action, _ in self.w.popup.candidates}, uids)
        late = self.w.popup.candidates[0][0]
        self.w.popup.close()
        self.v.pan += QPointF(22, 6)
        self.v.update()
        self.pump()
        late.trigger()
        self.pump()
        self.assertFalse(p.change or p.value("section_keys"))
        self.press(self.v, self.pos(0, -19.5))
        self.choose_pick(self.sketch+":Edge2")
        self.assertAlmostEqual(self.preview(p).BoundBox.YMin, -19)
        self.assertEqual(p.edge_hover.member_ids, (self.sketch+":Edge2",))
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_curve_filter_targets_only_a_matching_open_stroke(self):
        p = self.fixture([CIRCLE, TANGENT, LINE, BOX])
        pos = self.pos(0, -20)
        self.w.filters.restore({"curve": {"Circle"}})
        self.pump()
        self.assertFalse(self.v.candidates(pos))
        self.w.filters.restore({"curve": {"Line"}})
        self.pump()
        self.check_pick(p, pos, 3)
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_fork_guard_checks_just_the_resolved_selection_and_allows_explicit_legacy_edit(self):
        other = dict(LINE, y=-10, y2=-10)
        p = self.fixture([*FORK, other])
        self.w.select(self.sketch)
        self.assertIn("share an endpoint", p.feedback.text())
        self.assertFalse(p.ok.isEnabled() or p.change)
        self.check_pick(p, self.pos(0, -10), 4)
        self.press(p.cancel)
        self.w.select(self.sketch)
        p = self.ribbon("extrude")
        p.set_value("end", 5)
        self.assertIn("share an endpoint", p.feedback.text())
        self.assertFalse(p.ok.isEnabled() or p.change)
        self.choose("section")
        self.assertEqual(len(self.preview(p).Faces), 4)
        self.assertAlmostEqual(self.preview(p).Area, (31 + 20)*5)
        uid = p.change.uid
        self.press(p.ok)
        with reopened(self.d) as other_doc:
            self.assertAlmostEqual(other_doc.active.shapes[uid].Area, 255)
        self.w.select(uid)
        edit = self.open("edit")
        self.assertAlmostEqual(self.preview(edit).Area, 255)
        self.press(edit.cancel)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_nested_inferred_fork_is_rejected_even_with_dimensions_hidden(self):
        p = self.fixture([CIRCLE])
        p.show_dims.setChecked(False)
        self.press(p.begin_section)
        t = self.w.editor
        for line in FORK:
            t.tool("line")
            t.set_element(**line)
        self.pump()
        self.assertEqual(len(t.elements), 3)
        self.press(t.mode_bar.finish)
        self.assertIs(self.w.editor, p)
        self.assertFalse(p.change or p.ok.isEnabled() or p.apply.isEnabled())
        self.assertIn("share an endpoint", p.feedback.text())
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_closed_seam_and_construction_do_not_become_extra_endpoints(self):
        p = self.fixture([LINE, UP, dict(FORK[2], construction=True)])
        self.w.select(self.sketch)
        self.assertAlmostEqual(self.preview(p).Area, 125)
        self.press(p.cancel)
        self.d.revise(self.sketch, elements=[
            CIRCLE, dict(type="line", x=10, y=0, x2=20, y2=0),
            dict(type="line", x=10, y=0, x2=13, y2=4)])
        self.w.sync()
        self.w.select("")
        p = self.start()
        self.w.select(self.sketch)
        self.assertAlmostEqual(self.preview(p).Area, (20*pi + 15)*5)
