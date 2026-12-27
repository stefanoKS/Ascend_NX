"""Inference from a real Line/Profile gesture on a circle, including the saved contact."""

from math import dist, pi, sqrt
import unittest

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from core.units import Quantities
from sketching.inference import circle_hit, tangent_line
from sketching.solve import solve
from ui.view import ISO
from ui.window import Window
from verification.actions import reopened, roundtrip, undo_redo


LEFT = Qt.MouseButton.LeftButton
UPPER = (5, sqrt(75))
LOWER = (5, -sqrt(75))


class TangentSolutions(unittest.TestCase):
    def test_ambiguity_clipped_arc_and_interior(self):
        def pixels(a, b):
            return 10 * dist(a, b)

        c = dict(type="circle", x=0, y=0, diameter=20)
        self.assertIsNone(circle_hit([c, c], UPPER, pixels))
        for y in (0, -1/30, 1/30):
            rim = circle_hit([c], (10.3, y), pixels)
            self.assertIsNone(tangent_line([c], (20, 0), (10.3, y), None, rim, pixels))
        arc = dict(type="arc", x=0, y=0, radius=10, start=0, end=pi / 2)
        self.assertIsNone(circle_hit([arc], LOWER, pixels))
        rim = circle_hit([arc], UPPER, pixels)
        self.assertIsNone(tangent_line([arc], (4, 0), UPPER, None, rim, pixels))
        self.assertIsNone(tangent_line([arc], (10, 0), UPPER, None, rim, pixels))
        self.assertLess(dist(tangent_line([arc], (20, 0), UPPER, None, rim, pixels).end, UPPER), 1e-9)
        # A click on the arc does not license moving onto its extension.
        limited = dict(arc, end=pi / 4)
        short = circle_hit([limited], (8.2, 6.3), pixels)
        self.assertIsNotNone(short)
        self.assertIsNone(tangent_line([limited], (20, 0), short.point, None, short, pixels))

    def test_large_radius_change_preserves_each_selected_branch_and_endpoint(self):
        circle = dict(type="circle", x=0, y=0, diameter=20)
        for direction in (1, -1):
            for side in (1, -1):
                with self.subTest(direction=direction, side=side):
                    a, b = (20, 0), (5, side * sqrt(75))
                    start, end = "2.start", "2.end"
                    if direction == -1:
                        a, b, start, end = b, a, end, start
                    line = dict(type="line", x=a[0], y=a[1], x2=b[0], y2=b[1])
                    args = dict(
                        elements=[circle, line],
                        relations=[
                            dict(type="fix", refs=["1.center"]),
                            dict(type="fix", refs=[start]),
                            dict(type="point_on_curve", refs=[end, "1"]),
                            dict(type="tangent", refs=["1", "2"]),
                        ],
                        dimensions=[dict(type="radius", refs=["1"], value=0.1)],
                    )
                    (_, line), state = solve(args, Quantities("mm", {}))
                    key = "2" if direction == 1 else ""
                    x = 0.1**2 / 20
                    self.assertAlmostEqual(line["x" + key], x)
                    self.assertAlmostEqual(line["y" + key], side * sqrt(0.1**2 - x*x))
                    self.assertEqual(state["dof"], 0)
                    self.assertFalse(state["redundant"])

    def test_four_common_tangents_have_independent_endpoint_normals(self):
        def pixels(a, b):
            return 12 * dist(a, b)

        circles = [dict(type="circle", x=x, y=0, diameter=d) for x, d in ((0, 20), (30, 10))]
        for first, last in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            with self.subTest(first=first, last=last):
                a, b = (0, first * 10.4), (30, last * 5.4)
                snap = tangent_line(circles, a, b, circle_hit(circles, a, pixels),
                                    circle_hit(circles, b, pixels), pixels)
                self.assertEqual((snap.first, snap.last), ("1", "2"))
                x, y = snap.start
                u, v = snap.end
                self.assertGreater(first * y, 0)
                self.assertGreater(last * v, 0)
                self.assertAlmostEqual(x * x + y * y, 100)
                self.assertAlmostEqual((u - 30) ** 2 + v * v, 25)
                self.assertAlmostEqual(x * (u - x) + y * (v - y), 0)
                self.assertAlmostEqual((u - 30) * (u - x) + v * (v - y), 0)


class CircleGesture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d, self.v = self.w.doc, self.w.view
        self.w.resize(1560, 920)
        self.w.show()
        self.addCleanup(self.close)
        csys = self.d.add("csys", "Datum CSYS")
        self.plane = self.d.add("plane", "Offset 5", mode="offset", plane=csys + ".XY", distance=5)
        self.w.sync()
        self.w.select(self.plane)
        self.before = self.state()
        self.w.command("circle")
        self.pump()
        self.t = self.w.editor
        self.assertEqual(self.t.value("plane"), self.plane)
        self.assertTrue(self.t.snap.isChecked())
        self.assertTrue(self.t.infer.isChecked())
        self.t.enter_sketch()
        self.pump()
        v = self.v
        v.camera, v.focus, v.scale = ABS, self.t.frame().o, 10
        v.pan = QPointF(v.width() % 2 / 2, v.height() % 2 / 2)
        v.setFocus()
        v.update()
        self.pump()
        self.pick((0, 0))
        self.pick((10, 0))
        self.tool("line")

    def close(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def state(self):
        return self.d.state(), self.d.depth

    def pump(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def tool(self, name):
        self.w.command(name)
        self.pump()

    def hover(self, xy):
        at = self.v.project(self.t.frame().point((*xy, 0))).toPoint()
        self.assertTrue(self.v.rect().contains(at))
        self.assertIsNone(self.v.childAt(at))
        pos = self.v.mapToGlobal(at)
        if self.app.screenAt(pos) is not None:
            self.assertIs(self.app.widgetAt(pos), self.v)
        QTest.mouseMove(self.v, at)
        self.pump()
        return at

    def pick(self, xy, modifiers=Qt.NoModifier):
        at = self.hover(xy)
        QTest.mousePress(self.v, LEFT, modifiers, pos=at)
        QTest.mouseRelease(self.v, LEFT, modifiers, pos=at)
        self.pump()

    def button(self, button):
        self.assertTrue(button.isEnabled(), self.t.feedback.text())
        QTest.mouseClick(button, LEFT)
        self.pump()

    def test_moving_across_circle_replaces_preview_and_radius_edit_survives(self):
        t, d = self.t, self.d
        self.pick((20, 0))
        for contact in (LOWER, UPPER):
            self.hover(contact)
            pt, hint = t.overlay.cursor
            self.assertEqual(hint, "Tangent 1")
            self.assertLess(dist(pt, contact), 1e-8)
            self.assertAlmostEqual(float(t.live.edits["length"].text()), sqrt(300), places=6)
            self.assertEqual(len(t.elements), 1)
            self.assertEqual(self.state(), self.before)
        self.pick(UPPER)
        self.assertEqual([r["type"] for r in t.relations],
                         ["coincident", "point_on_curve", "tangent"])
        self.assertTrue(all(r["inferred"] for r in t.relations))
        self.assertEqual(t.relations[1]["refs"], ["2.end", "1"])
        self.assertEqual(t.relations[2]["refs"], ["2", "1"])
        uid = t.change.uid
        self.button(t.mode_bar.finish)
        self.assertEqual(d.depth, self.before[1] + 1)
        undo_redo(d, self.before[0])
        self.assertAlmostEqual(d.active.shapes[uid].Length, 20 * pi + sqrt(300), places=6)
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.ZMin, 5)
        # Hold the indicated outer point still, then drive R10 -> R12.
        rules = d.design[d.target]["features"][-1]["args"]["relations"]
        d.revise(uid, relations=[*rules, dict(type="fix", refs=["2.start"])],
                 dimensions=[dict(type="radius", refs=["1"], value=12)])

        def verify(doc):
            result = doc.active.sketches[uid]
            self.assertEqual(result["dof"], 0)
            self.assertFalse(result["redundant"])
            circle, line = result["elements"]
            self.assertAlmostEqual(circle["diameter"], 24)
            self.assertAlmostEqual(line["x2"], 7.2)
            self.assertAlmostEqual(line["y2"], 9.6)
            self.assertAlmostEqual(doc.active.shapes[uid].Length, 24 * pi + 16, places=6)

        verify(d)
        unchanged = self.state()
        with self.assertRaises(ValueError):
            d.revise(uid, dimensions=[dict(type="radius", refs=["1"], value=21)])
        self.assertEqual(self.state(), unchanged)
        roundtrip(d, verify)

    def test_start_on_circle_slides_with_profile_while_origin_stays_uncommitted(self):
        t = self.t
        self.tool("sketch_profile")
        self.pick((0, -10.3))
        initial = list(t.clicks)
        self.hover((20, 0))
        self.assertEqual(t.overlay.cursor[1], "Tangent 1")
        self.assertLess(dist(t.overlay.tangent.start, LOWER), 1e-8)
        self.assertAlmostEqual(float(t.live.edits["length"].text()), sqrt(300), places=6)
        self.assertEqual(t.clicks, initial)
        self.hover((-20, 0))
        x, y = t.overlay.tangent.start
        u, v = t.overlay.tangent.end
        # At fractional scale Qt can deliver a fractional logical pixel.
        # Measure against the actual cursor and also check its screen target.
        self.assertLess(dist((u, v), (-20, 0)) * self.v.scale, 1)
        self.assertLess(x, 0)
        self.assertLess(y, 0)
        self.assertAlmostEqual(x*x + y*y, 100)
        self.assertAlmostEqual((u - x)*x + (v - y)*y, 0)
        self.assertEqual(t.clicks, initial)
        self.pick((20, 0))
        self.assertEqual(t.relations[-2]["refs"], ["2.start", "1"])
        self.assertEqual(t.relations[-1]["type"], "tangent")
        self.assertEqual(t.clicks, [(20, 0)])
        self.pick((22, -11))
        self.assertIn(["3.start", "2.end"], [r["refs"] for r in t.relations])
        self.button(t.mode_bar.cancel)
        self.assertEqual(self.state(), self.before)

    def test_outer_rims_display_two_contacts_and_commit_one_line(self):
        t = self.t
        self.tool("circle")
        self.pick((30, 0))
        self.pick((35, 0))
        self.tool("line")
        self.pick((0, 10.3))
        self.hover((30, 5.3))
        self.assertEqual(t.overlay.cursor[1], "Tangent 1 + 2")
        self.pick((30, 5.3))
        self.assertEqual(len(t.elements), 3)
        self.assertEqual([r["refs"] for r in t.relations if r["type"] == "tangent"],
                         [["3", "1"], ["3", "2"]])
        line = t.solved[2]
        contacts = [p for p, _, _ in t.overlay.active_tangents()]
        self.assertEqual(len(contacts), 2)
        self.assertLess(dist(contacts[0], (line["x"], line["y"])), 1e-8)
        self.assertLess(dist(contacts[1], (line["x2"], line["y2"])), 1e-8)
        self.assertAlmostEqual(dist((line["x"], line["y"]), (line["x2"], line["y2"])),
                               sqrt(30**2 - 5**2))
        uid = t.change.uid
        self.button(t.mode_bar.finish)
        self.assertFalse(self.d.active.sketches[uid]["redundant"])
        roundtrip(self.d)

    def test_shift_click_commits_the_horizontal_preview_instead_of_removing(self):
        t, v = self.t, self.v
        self.pick((20, 0))
        at = self.hover(UPPER)
        self.assertEqual(t.overlay.cursor[1], "Tangent 1")
        QTest.keyPress(v, Qt.Key_Shift, Qt.ShiftModifier)
        try:
            for dx in (2, 0):
                here = QPointF(at) + QPointF(dx, 0)
                move = QMouseEvent(QEvent.Type.MouseMove, here, v.mapToGlobal(here),
                                   Qt.NoButton, Qt.NoButton, Qt.ShiftModifier)
                QApplication.sendEvent(v, move)
                self.pump()
            point, hint = t.overlay.cursor
            self.assertEqual(hint, "Horizontal")
            self.assertLess(dist(point, (5, 0)), 1e-8)
            self.assertEqual(len(t.elements), 1)
            QTest.mousePress(v, LEFT, Qt.ShiftModifier, pos=at)
            QTest.mouseRelease(v, LEFT, Qt.ShiftModifier, pos=at)
            self.pump()
        finally:
            QTest.keyRelease(v, Qt.Key_Shift)
        self.assertEqual(len(t.elements), 2)
        self.assertEqual([r["type"] for r in t.relations], ["coincident", "horizontal"])
        self.assertEqual((t.solved[-1]["x2"], t.solved[-1]["y2"]), point)
        self.assertEqual(self.state(), self.before)
        uid = t.change.uid
        self.button(t.mode_bar.finish)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 20 * pi + 15, places=6)
        undo_redo(self.d, self.before[0])
        roundtrip(self.d)

    def test_shift_line_vertical_then_regular_rim_and_cancel(self):
        t = self.t
        self.pick((20, 0))
        self.pick((17, 14), Qt.ShiftModifier)
        self.assertEqual(len(t.elements), 2)
        self.assertEqual(t.relations[-1]["type"], "vertical")
        self.assertEqual((t.solved[-1]["x2"], t.solved[-1]["y2"]), (20, 14))
        self.tool("line")
        self.pick((20, 0))
        self.pick(LOWER)
        self.assertEqual(t.relations[-1]["type"], "tangent")
        self.assertLess(t.solved[-1]["y2"], 0)
        self.button(t.mode_bar.cancel)
        self.assertEqual(self.state(), self.before)

    def test_inside_rim_alt_and_free_pick_do_not_force_tangency(self):
        t = self.t
        self.pick((20, 0))
        self.hover((4.9, 8.4))
        self.assertEqual(t.overlay.cursor[1], "On 1")
        self.pick((4.9, 8.4))
        self.assertEqual(t.relations[-1]["type"], "point_on_curve")
        self.assertNotIn("tangent", [r["type"] for r in t.relations])
        self.tool("line")
        self.pick((20, -12))
        count = len(t.relations)
        self.pick((16, -7))
        self.assertEqual(len(t.relations), count)
        self.tool("line")
        self.pick((20, 0), Qt.AltModifier)
        self.pick(LOWER, Qt.AltModifier)
        self.assertEqual(len(t.relations), count)
        self.assertEqual(t.solved[-1]["y2"], -8.7)

    def test_oblique_view_cancel_and_next_command(self):
        t = self.t
        self.v.camera = ISO
        self.v.update()
        self.pump()
        self.pick((20, 0))
        start = t.clicks[0]
        self.pick(UPPER)
        line = t.solved[1]
        x, y = line["x2"], line["y2"]
        self.assertAlmostEqual(x * x + y * y, 100, places=6)
        self.assertAlmostEqual((start[0] - x) * x + (start[1] - y) * y, 0, places=6)
        self.assertGreater(y, 0)
        self.assertEqual(t.relations[-1]["type"], "tangent")
        self.button(t.mode_bar.cancel)
        self.assertEqual(self.state(), self.before)
        self.w.select(self.plane)
        self.tool("line")
        self.assertFalse(self.w.editor.overlay.accepted)
        self.assertIsNone(self.w.editor.overlay.tangent)

    def test_japanese_readout_in_dark_appearance_keeps_same_target(self):
        t = self.t
        self.w.appearance.apply("ja", "dark")
        self.pump()
        self.pick((20, 0))
        self.hover(UPPER)
        xy, _ = t.overlay.cursor
        self.assertIn("長さ", t.live.readout(xy))
        self.assertIn("角度", t.live.readout(xy))
        self.assertLess(dist(xy, UPPER), 1e-8)
        self.pick(UPPER)
        self.assertEqual(t.relations[-1]["refs"], ["2", "1"])
        self.button(t.mode_bar.cancel)
        self.assertEqual(self.state(), self.before)

    def test_manual_suggestions_and_locked_line_keep_user_control(self):
        t = self.t
        count = len(t.relations)
        t.infer.setChecked(False)
        self.pick((20, 0))
        self.pick(UPPER)
        self.assertEqual(len(t.relations), count)
        self.assertEqual({t.suggestions.itemData(i)["type"] for i in range(t.suggestions.count())},
                         {"point_on_curve", "tangent"})
        self.tool("line")
        t.infer.setChecked(True)
        self.pick((0, -10.3))
        self.hover((20, 0))
        self.assertEqual(t.overlay.cursor[1], "Tangent 1")
        QTest.keyClicks(self.v, "14")
        self.pump()
        self.assertIn("length", t.live.locked())
        QTest.keyClick(self.app.focusWidget(), Qt.Key_Return)
        self.pump()
        line = t.solved[-1]
        self.assertAlmostEqual(dist((line["x"], line["y"]), (line["x2"], line["y2"])), 14)
        self.assertFalse(any(r["type"] == "tangent" for r in t.relations))

    def test_visible_diameter_edit_then_cancel_preserves_tangent(self):
        t = self.t
        self.pick((20, 0))
        self.pick(LOWER)
        QTest.mouseDClick(self.v, LEFT, pos=self.hover((-10, 0)))
        self.pump()
        self.assertEqual(t.rapid.kind, "diameter")
        t.rapid.value.selectAll()
        QTest.keyClicks(t.rapid.value, "24")
        self.pump()
        self.assertEqual(t.solved[0]["diameter"], 20)
        QTest.keyClick(t.rapid.value, Qt.Key_Return)
        self.pump()
        circle, line = t.solved
        self.assertAlmostEqual(circle["diameter"], 24)
        x, y = line["x2"], line["y2"]
        self.assertAlmostEqual(x*x + y*y, 144, places=6)
        self.assertAlmostEqual((line["x"] - x)*x + (line["y"] - y)*y, 0, places=6)
        self.assertLess(y, 0)
        self.button(t.mode_bar.cancel)
        self.assertEqual(self.state(), self.before)

    def test_implicit_cleanup_after_reopen_keeps_unrelated_relations(self):
        t, d = self.t, self.d
        self.pick((20, 0))
        self.pick(UPPER)
        self.tool("line")
        self.pick((-10, -20))
        self.pick((10, -20))
        self.tool("rectangle")
        self.pick((-34, -10))
        self.pick((-22, 0))
        uid = t.change.uid
        self.button(t.mode_bar.finish)
        self.assertAlmostEqual(d.active.shapes[uid].Length, 20*pi + sqrt(300) + 20 + 44)
        with reopened(d) as other:
            args = other.design[other.target]["features"][-1]["args"]
            self.assertTrue(all(r.get("automatic") is True for r in args["relations"]))
            self.assertEqual(len(args["relations"]), 4)
        self.w.select(uid)
        self.tool("edit")
        t = self.t = self.w.editor
        t.select(1)
        self.button(t.remove)
        self.assertEqual(len(t.elements), 3)
        self.assertEqual([r["refs"] for r in t.relations], [["1.center", "origin"], ["2"]])
        self.assertEqual(t.relations[-1]["type"], "horizontal")
        self.button(t.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Length, 20*pi + 20 + 44)
        roundtrip(d)

    def test_explicit_tangent_promotes_implicit_relation_and_guards_deletion(self):
        t = self.t
        self.pick((20, 0))
        self.pick(UPPER)
        count = len(t.relations)
        self.assertIs(t.relations[-1]["automatic"], True)
        t.begin_constraint("tangent")
        self.pump()
        t.enter_sketch()
        self.pump()
        self.pick((-10, 0))
        self.pick((12.5, UPPER[1] / 2))
        self.assertEqual(len(t.relations), count)
        self.assertEqual(t.relations[-1], dict(type="tangent", refs=["1", "2"]))
        before = t.inputs()
        t.delete_element()
        self.assertIn("Delete relations", t.feedback.text())
        self.assertEqual(t.inputs(), before)
        self.button(t.mode_bar.finish)
        roundtrip(self.d)

    def test_polyline_preserves_contact_index_and_follows_radius_edit(self):
        self.tool("polyline")
        t = self.t
        self.pick((22, -8))
        self.pick((20, 0))
        self.pick(UPPER)
        self.button(t.mode_bar.open_path)
        self.assertEqual([r["refs"] for r in t.relations if r["type"] == "tangent"],
                         [["2.s2", "1"]])
        uid = t.change.uid
        self.button(t.mode_bar.finish)
        self.d.revise(uid, dimensions=[dict(type="radius", refs=["1"], value=11)])
        self.assertFalse(self.d.active.sketches[uid]["redundant"])
        roundtrip(self.d)

    def test_failed_repeat_back_and_alt_do_not_reuse_previous_side(self):
        t = self.t
        self.pick((20, 0))
        self.hover(UPPER)
        self.assertIsNotNone(t.overlay.tangent)
        self.pick((20, 0))
        self.assertIn("distinct", t.feedback.text())
        self.assertEqual(t.clicks, [(20, 0)])
        self.assertIsNone(t.overlay.tangent)
        self.assertEqual(len(t.elements), 1)
        self.pick(LOWER)
        self.assertLess(t.solved[-1]["y2"], 0)
        self.tool("line")
        self.pick((0, 10.3))
        self.hover((-20, 0))
        self.assertIsNotNone(t.overlay.tangent)
        t.back_point()
        self.assertFalse(t.overlay.accepted)
        self.pick((-20, 0))
        self.pick((-10, 6.4))
        self.assertEqual(sum(r["type"] == "tangent" for r in t.relations), 1)
        self.button(t.mode_bar.cancel)
        self.assertEqual(self.state(), self.before)

    def test_reviewed_suggestion_is_not_an_automatically_discarded_snap(self):
        t = self.t
        t.infer.setChecked(False)
        self.pick((20, 0))
        self.pick(UPPER)
        i = next(i for i in range(t.suggestions.count())
                 if t.suggestions.itemData(i)["type"] == "tangent")
        t.suggestions.setCurrentIndex(i)
        t.suggestion(True)
        self.assertEqual(t.relations[-1], dict(type="tangent", refs=["2", "1"], inferred=True))
        before = t.inputs()
        t.delete_element()
        self.assertIn("Delete relations", t.feedback.text())
        self.assertEqual(t.inputs(), before)
        self.button(t.mode_bar.finish)
        roundtrip(self.d)

    def test_symmetric_candidate_stays_ordinary_and_snap_off_is_free(self):
        t = self.t
        self.pick((20, 0))
        self.hover((10.3, 0))
        self.assertIsNone(t.overlay.tangent)
        self.pick((10.3, 0))
        self.assertEqual(t.relations[-1]["type"], "point_on_curve")
        self.assertNotIn("tangent", [r["type"] for r in t.relations])
        self.tool("line")
        t.snap.setChecked(False)
        count = len(t.relations)
        self.pick((20, 0))
        self.pick(UPPER)
        self.assertEqual(t.solved[-1]["y2"], 8.7)
        self.assertEqual(len(t.relations), count)
        self.button(t.mode_bar.cancel)
        self.assertEqual(self.state(), self.before)

    def test_turning_snap_off_from_mode_bar_or_menu_refreshes_enter(self):
        t = self.t
        self.pick((20, 0))
        pos = self.hover((5.3, 8.8))
        self.assertEqual(t.overlay.cursor[1], "Tangent 1")
        self.button(t.mode_bar.snap)
        free, hint = t.overlay.cursor
        self.assertFalse(hint)
        self.assertLess(dist(free, (5.3, 8.8)) * self.v.scale, 1)
        self.assertIsNone(t.overlay.tangent)
        self.button(t.mode_bar.snap)
        self.assertLess(dist(t.overlay.cursor[0], UPPER), 1e-8)
        QTest.mouseClick(self.v, Qt.RightButton, pos=pos)
        self.pump()
        menu = self.w.popup
        item = next(a for a in menu.actions() if a.text() == t.snap.text())
        QTest.mouseClick(menu, LEFT, pos=menu.actionGeometry(item).center())
        self.pump()
        self.assertFalse(t.snap.isChecked())
        self.assertEqual(t.overlay.cursor, (free, ""))
        self.assertEqual(self.state(), self.before)
        QTest.keyClick(self.v, Qt.Key_Return)
        self.pump()
        line = t.elements[-1]
        self.assertLess(dist((line["x2"], line["y2"]), free), 1e-8)
        self.assertEqual([r["type"] for r in t.relations], ["coincident"])

    def test_shift_enter_and_alt_refresh_stationary_line_end(self):
        t = self.t
        self.pick((20, 0))
        self.hover((5.3, 8.8))
        for key, label, y in ((Qt.Key_Shift, "Horizontal", 0), (Qt.Key_Alt, "", 8.8)):
            QTest.keyPress(self.v, key)
            self.pump()
            try:
                xy, hint = t.overlay.cursor
                self.assertEqual(hint, label)
                self.assertLess(dist(xy, (5.3, y)) * self.v.scale, 1)
                self.assertIsNone(t.overlay.tangent)
            finally:
                QTest.keyRelease(self.v, key)
                self.pump()
            self.assertEqual(t.overlay.cursor[1], "Tangent 1")
            self.assertLess(dist(t.overlay.cursor[0], UPPER), 1e-8)
        QTest.keyClick(self.v, Qt.Key_Return, Qt.ShiftModifier)
        self.pump()
        self.assertEqual([r["type"] for r in t.relations], ["coincident", "horizontal"])
        self.assertAlmostEqual(t.elements[-1]["y2"], 0)
        self.assertEqual(self.state(), self.before)

    def test_snap_changes_preserve_locked_values_and_manual_inference(self):
        t = self.t
        self.pick((20, 0))
        self.hover(LOWER)
        self.button(t.mode_bar.infer)
        self.assertEqual(t.overlay.cursor[1], "Tangent 1")
        QTest.keyClick(self.v, Qt.Key_Return)
        self.pump()
        self.assertEqual([r["type"] for r in t.relations], ["coincident"])
        self.assertEqual({t.suggestions.itemData(i)["type"] for i in range(t.suggestions.count())},
                         {"point_on_curve", "tangent"})
        self.tool("line")
        self.pick((20, 0))
        self.hover(UPPER)
        QTest.keyClicks(self.v, "14")
        self.pump()
        self.button(t.mode_bar.snap)
        self.button(t.mode_bar.infer)
        self.assertEqual(t.live.locked(), {"length": "14"})
        QTest.keyClick(self.app.focusWidget(), Qt.Key_Return)
        self.pump()
        line = t.solved[-1]
        self.assertAlmostEqual(dist((line["x"], line["y"]), (line["x2"], line["y2"])), 14)
        self.assertFalse(any(r["type"] == "tangent" for r in t.relations))
