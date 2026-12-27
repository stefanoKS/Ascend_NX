"""U6 interactions exercise actual Qt events, planar geometry and native undo."""

from math import pi
import unittest

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from sketching.continuity import endpoint
from ui.sketch_tools.menus import ARC_METHODS, arc_menu, circle_menu, rectangle_menu
from ui.sketch_tools.mode import grid_pitch
from ui.window import Window
from verification.actions import roundtrip, undo_redo


LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton
ENTER = Qt.Key.Key_Return
ESC = Qt.Key.Key_Escape


def action(menu, key):
    return next(a for a in menu.actions() if a.data() == key)


class SketchInteractions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.v = self.w.view
        self.w.resize(1560, 910)
        self.w.show()
        self.pump()

    def tearDown(self):
        if self.app.activePopupWidget():
            self.app.activePopupWidget().close()
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def start(self, name="sketch"):
        self.w.command(name)
        self.pump()
        self.v.camera, self.v.focus, self.v.scale = ABS, ABS.o, 5
        self.v.pan = QPointF(self.v.width() % 2 / 2, self.v.height() % 2 / 2)
        self.v.setFocus()
        self.v.update()
        self.pump()
        return self.w.editor

    def point(self, x, y):
        return self.v.project(self.w.editor.frame().point((x, y, 0))).toPoint()

    def pick(self, x, y, button=LEFT):
        pos = self.point(x, y)
        QTest.mouseMove(self.v, pos)
        QTest.mouseClick(self.v, button, pos=pos)
        self.pump()

    def click(self, widget):
        self.assertTrue(widget.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(widget, LEFT)
        self.pump()

    def key(self, key=ENTER):
        QTest.keyClick(self.app.focusWidget(), key)
        self.pump()

    def type(self, widget, value):
        widget.window().activateWindow()
        widget.setFocus()
        widget.selectAll()
        self.pump()
        self.assertIs(self.app.focusWidget(), widget)
        QTest.keyClicks(widget, value)
        self.pump()

    def test_saved_sketch_double_click_immersive_return_and_undo(self):
        t = self.start()
        t.set_element("rectangle", x=-15, y=-10, width=30, height=20)
        self.click(t.ok)
        uid = self.v.selected
        history = self.d.state()
        camera = self.v.camera, self.v.focus, self.v.scale
        self.w.tree.expandAll()
        self.w.tree.scrollToItem(self.w.items[uid])
        self.pump()
        cell = self.w.tree.visualItemRect(self.w.items[uid])
        pos = cell.center()
        pos.setX(min(pos.x(), self.w.tree.columnWidth(0) - 5))
        QTest.mouseClick(self.w.tree.viewport(), LEFT, pos=pos)
        QTest.mouseDClick(self.w.tree.viewport(), LEFT, pos=pos)
        self.pump()
        t = self.w.editor
        self.assertEqual(t.uid, uid)
        self.assertIs(self.v.overlay, t.overlay)
        self.assertFalse(self.w.command_host.isVisible())
        self.assertTrue(t.mode_bar.isVisible())
        self.assertEqual(self.w.tabs.tabText(self.w.tabs.currentIndex()), "Sketch")
        self.assertEqual(self.v.camera.z, t.frame().z)
        self.assertTrue(t.show_grid)
        self.click(t.mode_bar.panel)
        self.assertTrue(self.w.command_host.isVisible())
        self.click(t.mode_bar.panel)
        self.assertFalse(self.w.command_host.isVisible())
        self.type(t.dims.boxes["width"][1], "42")
        self.key()
        self.click(t.mode_bar.finish)
        self.assertIsNone(self.w.editor)
        self.assertIsNone(self.v.overlay)
        self.assertEqual(camera, (self.v.camera, self.v.focus, self.v.scale))
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.XLength, 42)
        undo_redo(self.d, history)
        self.w.sync()
        self.w.set_filter("curve")
        self.v.update()
        self.pump()
        location = self.v.project((1, -10, 0)).toPoint()
        self.assertTrue(self.v.candidates(location))
        QTest.mouseDClick(self.v, LEFT, pos=location)
        self.pump()
        t = self.w.editor
        self.assertEqual(t.uid, uid)
        self.assertFalse(self.w.command_host.isVisible())
        saved = self.d.state()
        self.click(t.mode_bar.cancel)
        self.assertIsNone(self.w.editor)
        self.assertEqual(saved, self.d.state())

    def test_grid_pixels_follow_sketch_only_and_do_not_end_drawing(self):
        t = self.start("line")
        self.pick(3, 5)
        QTest.mouseMove(self.v, self.point(16, 12))
        self.pump()
        self.assertTrue(t.overlay.cursor)
        self.assertFalse(t.elements)
        self.assertEqual(grid_pitch(5, 1), 5)
        self.assertAlmostEqual(grid_pitch(5, 25.4), 0.2 * 25.4)
        rectangle = (100, 175, 250, 126)
        grid = self.v.grab().toImage().copy(*rectangle)
        self.w.command("sketch_grid")
        self.pump()
        self.assertFalse(t.mode_bar.grid.isChecked())
        self.assertFalse(t.grid_button.isChecked())
        no_grid = self.v.grab().toImage().copy(*rectangle)
        self.assertNotEqual(grid, no_grid)
        self.click(t.mode_bar.grid)
        self.assertEqual(grid, self.v.grab().toImage().copy(*rectangle))
        self.assertEqual(t.clicks, [(3, 5)])
        self.assertEqual(self.d.depth, 0)
        self.pick(30, 25, RIGHT)
        menu = self.w.popup
        snap = next(a for a in menu.actions() if a.text() == "Snap to sketch grid")
        menu.close()
        snap.trigger()
        self.assertTrue(t.snap_grid)
        self.pick(19.4, 20.8)
        self.assertEqual((t.elements[0]["x2"], t.elements[0]["y2"]), (20, 20))

    def test_direct_edit_focuses_local_sketch_amid_remote_geometry(self):
        self.d.create("block", "Distant", length=3000, width=2000, height=100)
        self.w.sync()
        t = self.start()
        t.set_element("rectangle", x=650, y=320, width=18, height=12)
        self.click(t.ok)
        self.w.activation(self.v.selected)
        self.pump()
        self.assertAlmostEqual(self.v.focus[0], 659)
        self.assertAlmostEqual(self.v.focus[1], 326)
        self.assertGreater(self.v.scale * 18, self.v.width() / 3)
        self.assertTrue(self.v.rect().contains(self.point(650, 320)))
        self.assertTrue(self.v.rect().contains(self.point(668, 332)))

    def test_default_arc_endpoints_then_through_and_circular_order_markers(self):
        t = self.start("arc")
        self.assertEqual(t.live.placement_method.currentData(), "ends")
        self.pick(-30, 0)
        self.pick(-10, 0)
        self.assertEqual(len(t.overlay.arc_markers(self.v)), 2)
        self.pick(-20, 10)
        arc = t.rules.local()[0]
        self.assertAlmostEqual(arc["radius"], 10)
        self.assertAlmostEqual(arc["end"] - arc["start"], -pi)
        t.tool("arc")
        self.pick(0, 0)
        self.pick(10, 10)
        marker = t.overlay.arc_markers(self.v)[0].toPoint()
        QTest.mouseMove(self.v, marker)
        self.pump()
        self.assertEqual(t.method.currentData(), "three")
        self.assertEqual(t.live.placement_method.currentData(), "three")
        self.assertEqual(t.clicks, [(0, 0), (10, 10)])
        self.pick(20, 0)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.rules.local()[1]["radius"], 10)
        self.assertFalse(t.overlay.arc_markers(self.v))

    def test_rectangle_and_three_point_circle_menus_and_finish_shortcut(self):
        t = self.start("rectangle")
        methods = t.live.placement_method
        for factory, keys in (
            (rectangle_menu, ["corners", "center", "oriented"]),
            (circle_menu, ["circle_center", "circle_three"]),
        ):
            menu = factory(self.w, t.method)
            self.assertEqual([a.data() for a in menu.actions()], keys)
            self.assertTrue(all(not a.icon().isNull() for a in menu.actions()))
        action(rectangle_menu(self.w, t.method), "center").trigger()
        self.assertEqual(methods.currentData(), "center")
        self.pick(-15, 0)
        self.pick(-5, 5)
        self.assertAlmostEqual(t.rules.local()[0]["width"], 20)
        action(circle_menu(self.w, t.method), "circle_three").trigger()
        self.assertEqual(methods.currentData(), "circle_three")
        self.pick(5, 0)
        self.pick(25, 0)
        self.assertEqual(len(t.elements), 1)
        self.pick(15, 0)
        self.assertIn("collinear", t.feedback.text())
        QTest.keyClick(self.v, Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier)
        self.pump()
        self.assertIs(self.w.editor, t)
        self.pick(15, 10)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        circle = t.rules.local()[-1]
        self.assertEqual((circle["x"], circle["y"], circle["diameter"]), (15, 0, 20))
        QTest.keyClick(self.v, Qt.Key.Key_Q, Qt.KeyboardModifier.ControlModifier)
        self.pump()
        self.assertIsNone(self.w.editor)
        roundtrip(self.d)

    def test_rapid_dimension_cycle_from_arc_radius_to_sweep(self):
        t = self.start("arc")
        self.pick(-10, 0)
        self.pick(10, 0)
        self.pick(0, 10)
        self.w.command("rapid_dimension")
        self.pick(0, 10)
        self.assertEqual(t.rapid.kind, "radius")
        self.key(Qt.Key.Key_F6)
        self.assertEqual(t.rapid.kind, "sweep")
        self.assertIn("°", t.rapid.detected.text())
        self.type(t.rapid.value, "SweepSize = 200 deg")
        self.assertFalse(t.dimensions)
        self.key()
        self.assertEqual(t.dimensions[-1]["type"], "sweep")
        arc = t.rules.local()[0]
        self.assertAlmostEqual(arc["end"] - arc["start"], -200 * pi / 180)

    def test_default_arc_through_point_xy_or_typed_radius(self):
        t = self.start("arc")
        self.pick(0, 0)
        self.pick(20, 0)
        self.assertEqual(t.live.keys, ("radius",))
        self.key(Qt.Key.Key_F6)
        self.assertEqual(t.live.keys, ("x", "y"))
        self.type(t.live.edits["x"], "10")
        self.type(t.live.edits["y"], "10")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.rules.local()[0]["radius"], 10)
        self.assertFalse(t.dimensions)
        t.tool("arc")
        self.pick(-30, 0)
        self.pick(-10, 0)
        t.live.mode.setCurrentIndex(t.live.mode.findData("through"))
        self.type(t.live.edits["radius"], "Rim = 20 mm")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.rules.local()[-1]["radius"], 20)
        self.assertEqual(t.dimensions[-1], dict(type="radius", refs=["2"], value="Rim = 20 mm"))

    def test_sweep_driver_crosses_zero_preserves_angle_and_undo(self):
        t = self.start("arc")
        t.method.setCurrentIndex(t.method.findData("center"))
        self.pick(0, 0)
        self.type(t.live.edits["radius"], "10")
        self.type(t.live.edits["start"], "Begin = 350 deg")
        self.key()
        self.key(Qt.Key.Key_F6)
        self.assertEqual(t.live.keys, ("sweep",))
        for bad in ("0", "-90", "360", "40 mm"):
            self.type(t.live.edits["sweep"], bad)
            self.key()
            self.assertFalse(t.elements)
        self.type(t.live.edits["sweep"], "Turn = 40 deg")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        arc = t.rules.local()[0]
        self.assertAlmostEqual(arc["start"], -pi / 18)
        self.assertAlmostEqual(arc["end"] - arc["start"], 2 * pi / 9)
        self.assertEqual(t.dimensions[-1]["type"], "sweep")
        self.assertEqual(t.dims.boxes["D2"][1].property("dimensionKind"), "angle")
        self.assertIn("40°", t.rules.details.text())
        self.v.grab()
        self.click(t.mode_bar.finish)
        uid = self.v.selected
        before = self.d.state()
        self.d.parameter("Turn", "angle", "60 deg")
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 10 * pi / 3)
        undo_redo(self.d, before)
        roundtrip(self.d)

    def test_center_arc_typed_start_and_projected_end_xy(self):
        t = self.start("arc")
        t.method.setCurrentIndex(t.method.findData("clockwise"))
        self.pick(0, 0)
        t.live.mode.setCurrentIndex(t.live.mode.findData("coordinates"))
        self.type(t.live.edits["x"], "10")
        self.type(t.live.edits["y"], "0")
        self.key()
        t.live.mode.setCurrentIndex(t.live.mode.findData("endpoints"))
        self.type(t.live.edits["end_x"], "4")
        self.type(t.live.edits["end_y"], "10")
        self.key()
        self.assertFalse(t.elements)
        self.assertIn("radius", t.feedback.text())
        self.type(t.live.edits["end_x"], "0")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        arc = t.rules.local()[0]
        self.assertAlmostEqual(arc["end"] - arc["start"], -3 * pi / 2)
        self.assertEqual([r["refs"][1] for r in t.dimensions],
                         ["1.start", "1.start", "1.end", "1.end"])

    def test_icon_menu_through_points_and_center_radius_angles(self):
        t = self.start("arc")
        menu = arc_menu(self.w, t.method)
        self.assertEqual([a.data() for a in menu.actions()], [key for key, _ in ARC_METHODS])
        self.assertTrue(all(not a.icon().isNull() for a in menu.actions()))
        self.assertTrue(all(not t.method.itemIcon(i).isNull() for i in range(t.method.count())))
        action(menu, "three").trigger()
        self.assertEqual(t.live.placement_method.currentData(), "three")
        self.assertTrue(t.live.placement_method.isVisible())
        self.pick(-30, 0)
        self.pick(-20, 10)
        self.pick(-10, 0)
        arc = t.rules.local()[0]
        self.assertAlmostEqual(arc["radius"], 10)
        self.assertAlmostEqual(arc["end"] - arc["start"], -pi)
        action(menu, "center").trigger()
        self.pick(0, 0)
        self.type(t.live.edits["radius"], "Reach = 20 mm")
        self.type(t.live.edits["start"], "45")
        self.key()
        self.assertEqual(len(t.elements), 1)
        self.type(t.live.edits["end"], "135")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        arc = t.rules.local()[-1]
        self.assertAlmostEqual(arc["radius"], 20)
        self.assertAlmostEqual(arc["end"] - arc["start"], pi / 2)
        self.assertEqual(t.dimensions[-1]["value"], "Reach = 20 mm")
        self.assertNotIn("Reach", self.d.meta["parameters"])
        self.click(t.mode_bar.finish)
        self.assertEqual(self.d.meta["parameters"]["Reach"][0], "length")
        roundtrip(self.d)

    def test_two_endpoints_and_radius_minor_major_and_invalid_chord(self):
        t = self.start("arc")
        combo = t.live.placement_method
        combo.setCurrentIndex(combo.findData("radius"))
        self.assertEqual(t.method.currentData(), "radius")
        self.pick(0, 0)
        self.pick(20, 0)
        self.type(t.live.edits["radius"], "8")
        self.key()
        self.assertFalse(t.elements)
        self.assertIn("half", t.feedback.text())
        self.type(t.live.edits["radius"], "20")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        small = t.rules.local()[0]
        self.assertAlmostEqual(abs(small["end"] - small["start"]), pi / 3)
        t.tool("arc")
        combo.setCurrentIndex(combo.findData("radius"))
        self.pick(0, -20)
        self.pick(20, -20)
        self.type(t.live.edits["radius"], "20")
        self.key(Qt.Key.Key_F6)
        self.assertEqual(t.live.input_mode, "major")
        self.assertEqual(t.live.locked(), {"radius": "20"})
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        large = t.rules.local()[1]
        self.assertAlmostEqual(abs(large["end"] - large["start"]), 5 * pi / 3)
        self.assertEqual([r["refs"] for r in t.dimensions], [["1"], ["2"]])

    def test_constraints_menu_selects_references_in_order_then_commits(self):
        t = self.start("line")
        t.set_element("line", x=0, y=4, x2=26, y2=4)
        t.tool("line")
        t.set_element("line", x=0, y=14, x2=26, y2=16)
        self.click(t.mode_bar.panel)
        self.w.command("sketch_constraints")
        self.pump()
        menu = t.mode_bar.constraints.menu()
        self.assertTrue(menu.isVisible())
        menu.close()
        action(menu, "parallel").trigger()
        self.pump()
        self.assertTrue(self.w.command_host.isVisible())
        self.assertTrue(t.rules.isVisible())
        self.assertEqual(t.rules.target, 0)
        self.assertFalse(t.rules.keys())
        self.assertIsNone(self.v.childAt(self.point(13, 4)))
        QTest.mouseMove(self.v, self.point(13, 4))
        self.pump()
        self.assertEqual(t.overlay.hover_ref, "1")
        self.assertEqual(self.v.cursor().shape(), Qt.CursorShape.PointingHandCursor)
        self.assertFalse(t.rules.keys())
        self.pick(13, 4)
        self.assertEqual(t.rules.target, 1)
        self.pick(13, 4)
        self.assertIn("different", t.feedback.text())
        self.assertEqual(t.rules.target, 1)
        self.pick(13, 15)
        self.assertIsNone(t.rules.target)
        self.assertEqual(t.rules.keys(), ["1", "2"])
        self.assertFalse(t.dims.boxes["x2"][0].isVisible())  # This endpoint now has a solver constraint.
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(t.relations[0], {"type": "parallel", "refs": ["1", "2"]})
        self.assertIn("R1", t.navigator.entries)
        self.w.command("sketch_navigator")
        self.pump()
        t.navigator.tabs.setCurrentIndex(2)
        self.assertTrue(t.navigator.entries["E1"].isHidden())
        self.assertFalse(t.navigator.entries["R1"].isHidden())
        t.navigator.tabs.setCurrentIndex(0)
        self.click(t.rules.suppress)
        self.assertTrue(t.relations[0]["suppressed"])
        self.click(t.rules.suppress)
        self.assertFalse(t.relations[0]["suppressed"])
        action(menu, "perpendicular").trigger()
        self.key(ESC)
        self.assertIs(self.w.editor, t)
        self.assertIsNone(t.rules.target)
        self.click(t.mode_bar.finish)
        roundtrip(self.d)

    def test_manual_constraint_progression_leaves_add_to_user(self):
        t = self.start("line")
        t.set_element("line", x=0, y=4, x2=26, y2=4)
        t.tool("line")
        t.set_element("line", x=0, y=14, x2=26, y2=16)
        action(t.mode_bar.constraints.menu(), "parallel").trigger()
        self.pump()
        self.assertTrue(t.rules.automatic.isVisible())
        self.click(t.rules.automatic)
        self.pick(13, 4)
        self.assertIsNone(t.rules.target)
        self.assertFalse(t.relations)
        self.click(t.rules.picks[1])
        self.pick(13, 15)
        self.assertFalse(t.relations)
        self.assertTrue(t.dims.boxes["x2"][0].isVisible())
        self.click(t.rules.add)
        self.assertEqual(t.relations, [dict(type="parallel", refs=["1", "2"])])

    def test_picked_spline_g3_endpoint_preview_retry_and_double_click(self):
        t = self.start("line")
        t.set_element("line", x=0, y=0, x2=10, y2=0)
        t.relations.append(dict(type="fix", refs=["1"]))
        t.rules.changed("R1")
        t.tool("pole_spline")
        first, last = t.live.orders
        self.assertTrue(first.isEnabled())
        self.assertEqual([first.itemData(i) for i in range(first.count())],
                         ["", "coincident", "smooth", "curvature", "curvature_rate"])
        first.setCurrentIndex(first.findData("curvature_rate"))
        last.setCurrentIndex(last.findData("smooth"))
        for x, y in ((10, 0), (12, 1), (15, -1), (17, 2)):
            self.pick(x, y)
        QTest.mouseMove(self.v, self.point(23, 6))
        self.pump()
        self.v.grab()
        self.assertGreater(len(t.overlay.preview_stroke), 50)
        self.assertEqual(len(t.elements), 1)
        QTest.mouseDClick(self.v, LEFT, pos=self.point(23, 6))
        self.pump()
        self.assertIn("unique", t.feedback.text())
        self.assertEqual(len(t.clicks), 5)
        self.assertEqual(len(t.elements), 1)
        last.setCurrentIndex(0)
        QTest.mouseDClick(self.v, LEFT, pos=self.point(23, 6))
        self.pump()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(len(t.elements[1]["points"]), 5)
        self.assertEqual(t.relations[1], dict(type="curvature_rate", refs=["2.p1", "1.end"]))
        _, curvature, rate = endpoint(t.rules.local(), "2.p1")
        self.assertAlmostEqual(curvature, 0)
        self.assertAlmostEqual(rate, 0)
        self.click(t.mode_bar.finish)
        roundtrip(self.d)

    def test_unsupported_g2_pair_and_middle_click_end_path(self):
        t = self.start("line")
        t.set_element("line", x=0, y=0, x2=10, y2=0)
        t.tool("line")
        t.set_element("line", x=15, y=5, x2=25, y2=5)
        before = t.change
        menu = t.mode_bar.constraints.menu()
        action(menu, "curvature").trigger()
        self.pick(10, 0)
        self.pick(15, 5)
        self.click(t.rules.add)
        self.assertIn("G1", t.feedback.text())
        self.assertIs(before, t.change)
        self.assertFalse(t.relations)
        t.tool("spline")
        self.pick(0, 15)
        self.pick(8, 20)
        self.pick(15, 15)
        self.pick(15, 15, Qt.MouseButton.MiddleButton)
        self.assertIs(t, self.w.editor)
        self.assertEqual(t.elements[-1]["type"], "spline")
        self.assertEqual(len(t.elements[-1]["points"]), 3)
        QTest.mouseMove(self.v, self.point(5, 0))
        self.pump()
        self.assertEqual(t.overlay.hover, 0)
        self.assertEqual(t.current, 2)
        self.assertEqual(self.d.depth, 0)

    def test_parameter_and_callout_do_not_change_shape_until_enter(self):
        t = self.start()
        t.set_element("rectangle", x=-10, y=-10, width=20, height=10)
        self.click(t.mode_bar.panel)
        original = t.change
        field = t.fields["width"]
        self.type(field, "Span = 44 mm")
        self.assertIs(t.change, original)
        self.assertEqual(t.elements[0]["width"], 20)
        self.assertNotIn("Span", t.preview_q.values)
        self.key()
        self.assertEqual(t.elements[0]["width"], "Span = 44 mm")
        self.assertAlmostEqual(t.rules.local()[0]["width"], 44)
        callout = t.dims.boxes["width"][1]
        original = t.change
        self.type(callout, "-15")
        self.key()
        self.assertIs(t.change, original)
        self.assertTrue(callout.hasFocus())
        self.key(ESC)
        self.assertEqual(callout.text(), "Span = 44 mm")
        self.assertEqual(t.elements[0]["width"], "Span = 44 mm")
        self.type(callout, "5 in")
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(callout.text(), "Span = 44 mm")
        self.assertIs(t.change, original)
        self.type(callout, "2 in")
        self.assertEqual(t.elements[0]["width"], "Span = 44 mm")
        self.key(Qt.Key.Key_Enter)
        self.assertAlmostEqual(t.rules.local()[0]["width"], 50.8)
        self.assertEqual(self.d.depth, 0)

    def test_spline_and_poles_wait_for_real_input_and_edit_points(self):
        for kind in ("spline", "pole_spline"):
            with self.subTest(kind=kind):
                t = self.start(kind)
                self.assertFalse(t.elements)
                self.assertFalse(t.fields["points"].toPlainText())
                self.assertFalse(t.ok.isEnabled())
                self.click(t.use_values)
                self.assertFalse(t.elements)
                self.pick(0, 0)
                self.pick(10, 8)
                self.pick(20, 0)
                self.assertFalse(t.elements)
                self.assertFalse(t.ok.isEnabled())
                self.click(t.mode_bar.open_path)
                self.assertEqual(t.elements[0]["type"], kind)
                self.assertEqual(t.elements[0]["points"], [[0, 0], [10, 8], [20, 0]])
                t.fields["points"].setPlainText("0, 0\n12, 14\n20, 0")
                self.assertFalse(t.ok.isEnabled())
                self.assertEqual(t.elements[0]["points"][1], [10, 8])
                self.click(t.use_values)
                self.assertTrue(t.ok.isEnabled(), t.feedback.text())
                self.assertEqual(t.rules.local()[0]["points"][1], (12, 14))
                self.click(t.mode_bar.cancel)
                self.assertFalse(self.d.active.shapes)

    def test_profile_right_click_switches_and_idle_context_uses_same_tools(self):
        t = self.start("sketch_profile")
        self.pick(0, 0)
        self.pick(15, 0)
        self.pick(25, 10, RIGHT)
        self.assertEqual(t.element_type, "arc")
        self.assertEqual(t.method.currentData(), "tangent")
        self.assertTrue(t.overlay.cursor)
        self.assertEqual(len(t.elements), 1)
        self.pick(25, 10)
        self.assertEqual([e["type"] for e in t.elements], ["line", "arc"])
        self.assertTrue(any(r["type"] == "tangent" for r in t.relations))
        self.key(ESC)
        self.assertFalse(t.chain.profile)
        self.pick(8, 0, RIGHT)
        menu = self.w.popup
        entries = {a.text(): a for a in menu.actions()}
        self.assertTrue(menu.isVisible())
        for label in ("Edit Line 1…", "Dimension here", "Constraints", "Sketch grid",
                      "Finish Sketch", "Cancel Sketch"):
            self.assertIn(label, entries)
        menu.close()
        entries["Sketch grid"].trigger()
        self.assertFalse(t.show_grid)
        entries["Dimension here"].trigger()
        self.assertTrue(t.rapid.active)
        self.assertEqual(t.rapid.kind, "length")
        self.key(ESC)
        self.assertFalse(t.rapid.active)
        self.assertIs(self.w.editor, t)

    def test_middle_button_toggles_line_chain_and_dark_icons_follow_session(self):
        t = self.start("line")
        self.pick(-5, 2, Qt.MiddleButton)
        self.assertTrue(t.chain.enabled.isChecked())
        self.pick(0, 2)
        self.pick(20, 2)
        self.assertEqual(t.clicks, [(20, 2)])
        self.pick(28, 7, Qt.MiddleButton)
        self.assertFalse(t.chain.enabled.isChecked())
        self.assertIs(self.w.editor, t)
        t.tool("spline")
        box = t.live.orders[0]
        prior = box.itemIcon(4).cacheKey()
        self.w.appearance.apply("en", "dark")
        self.pump()
        self.assertNotEqual(box.itemIcon(4).cacheKey(), prior)
        self.assertEqual(box.itemData(4), "curvature_rate")
        self.assertEqual(len(t.elements), 1)
        self.w.appearance.apply("en", "light")
        self.pump()
        self.assertEqual(box.itemIcon(4).cacheKey(), prior)
