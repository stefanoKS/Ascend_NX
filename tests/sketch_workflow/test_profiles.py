"""Sketch plane placement, continuous line entry and direct editing in the common viewport."""

from math import dist, sqrt
import unittest

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.frames import ABS
from core.model import Document
from ui.window import Window
from verification.actions import roundtrip, undo_redo
from tests.sketch_workflow.placement import enter_sketch


class Profiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.v = self.w.view
        self.d = self.w.doc
        self.w.resize(1560, 860)
        self.w.show()
        self.pump()

    def tearDown(self):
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

    def start(self, cmd):
        self.w.command(cmd)
        self.pump()
        self.v.camera = ABS
        self.v.scale = 5
        self.v.focus = ABS.o
        self.v.pan = QPointF(self.v.width() % 2 / 2, self.v.height() % 2 / 2)
        self.v.setFocus()
        return self.w.editor

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.LeftButton)
        self.pump()

    def pick(self, x, y, double=False):
        point = self.v.project(self.w.editor.frame().point((x, y, 0))).toPoint()
        QTest.mouseMove(self.v, point)
        self.pump()
        method = QTest.mouseDClick if double else QTest.mouseClick
        method(self.v, Qt.LeftButton, pos=point)
        self.pump()

    def draw(self, *points):
        for p in points:
            self.pick(*p)

    def type(self, text):
        for c in text:
            QTest.keyClicks(self.app.focusWidget(), c)
        self.pump()

    def key(self, key=Qt.Key_Return):
        QTest.keyClick(self.app.focusWidget(), key)
        self.pump()

    def test_closed_chain_named_inputs_and_live_rebuild(self):
        d = self.d
        before = d.state()
        t = self.start("line")
        self.click(t.chain.enabled)
        t.infer.setChecked(True)
        self.pick(0, 0)
        QTest.mouseMove(self.v, self.v.project((22, 0, 0)).toPoint())
        self.key(Qt.Key_Tab)
        self.type("LengthA = 30 mm")
        self.key()
        self.assertEqual(t.clicks, [(30, 0)])
        self.assertFalse(t.ok.isEnabled())
        self.assertFalse(t.chain.close.isEnabled())
        self.pick(30, 10)
        self.pick(0, 10)
        self.assertTrue(t.chain.close.isEnabled())
        self.click(t.chain.close)
        self.assertEqual(len(t.elements), 4)
        self.assertFalse(t.clicks)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(sum(r["type"] == "coincident" for r in t.relations), 5)
        uid = t.change.uid
        self.click(t.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Length, 80)
        undo_redo(d, before)
        d.parameter("LengthA", "length", 25)

        def verify(doc):
            s = doc.active.shapes[uid]
            self.assertEqual(len(s.Wires), 1)
            self.assertTrue(s.Wires[0].isClosed())
            self.assertAlmostEqual(s.Length, 70, places=5)

        verify(d)
        roundtrip(d, verify)

    def test_pending_segment_follows_previous_driver(self):
        t = self.start("line")
        self.click(t.chain.enabled)
        t.infer.setChecked(True)
        self.pick(0, 0)
        QTest.mouseMove(self.v, self.v.project((17, 0, 0)).toPoint())
        self.type("20")
        self.key()
        self.assertEqual(t.clicks, [(20, 0)])
        t.dims.boxes["D1"][1].setText("30 mm")
        self.assertLess(dist(t.clicks[0], (30, 0)), 1e-6)
        self.pick(30, 15)
        self.click(t.chain.end)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.solved[1]["x"], 30, places=6)
        self.assertAlmostEqual(t.solved[1]["y2"], 15, places=6)

    def test_open_chain_escape_switch_and_invalid_pick(self):
        t = self.start("line")
        t.infer.setChecked(False)
        self.click(t.chain.enabled)
        self.draw((-15, 8), (15, 8), (15, 8))
        self.assertEqual(len(t.elements), 1)
        self.assertIn("distinct", t.feedback.text())
        self.pick(25, 18)
        self.key(Qt.Key_Escape)
        self.assertFalse(t.drawing)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual([r["refs"] for r in t.relations], [["2.start", "1.end"]])
        self.w.command("line")
        self.draw((-15, -8), (15, -8))
        self.w.command("circle")
        self.draw((0, -22), (5, -22))
        self.assertEqual([e["type"] for e in t.elements], ["line", "line", "line", "circle"])
        self.assertEqual(len(t.relations), 1)
        self.click(t.cancel)
        self.assertEqual(self.d.depth, 0)

    def test_chain_closes_at_start_without_infer(self):
        t = self.start("line")
        t.infer.setChecked(False)
        self.click(t.chain.enabled)
        self.draw((-20, -5), (20, -5), (20, 10), (-20, -5))
        self.assertFalse(t.drawing)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(len(t.relations), 3)
        self.assertTrue(all(r["type"] == "coincident" for r in t.relations))
        uid = t.change.uid
        self.click(t.ok)
        self.assertTrue(self.d.active.shapes[uid].Wires[0].isClosed())

    def test_find_existing_relation_and_double_click_drive(self):
        t = self.start("line")
        t.infer.setChecked(False)
        self.draw((-20, 10), (20, 10))
        self.click(t.skip_suggestion)
        self.assertEqual(t.relations, [])
        self.click(t.find_relations)
        self.assertEqual(t.suggestions.currentData()["type"], "horizontal")
        self.click(t.keep_suggestion)
        self.click(t.find_relations)
        self.assertFalse(t.suggestions.count())
        self.pick(0, 10, True)
        self.assertEqual(t.rapid.kind, "length")
        self.type("Span = 2 in")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.solved[0]["x2"] - t.solved[0]["x"], 50.8)
        self.w.command("circle")
        self.draw((0, -12), (8, -12))
        self.pick(0, 10)
        self.assertEqual(t.navigator.selected, "E1")
        self.pick(0, 10, True)
        self.assertEqual(t.rapid.record, 0)
        self.assertIn("Span", t.rapid.value.text())
        self.type("bad_value")
        self.key()
        self.assertTrue(t.rapid.active)
        self.key(Qt.Key_Escape)
        self.click(t.ok)
        self.assertAlmostEqual(self.d.result.quantities.read("Span", "length"), 50.8)

    def test_existing_radius_driver_edited_in_place(self):
        d = self.d
        uid = d.create(
            "sketch",
            "Driven",
            elements=[dict(type="circle", x=20, y=0, diameter=12)],
            dimensions=[dict(type="radius", refs=["1"], value=6)],
        )
        before = d.state()
        self.w.sync()
        self.w.select(uid)
        t = self.start("edit")
        self.pick(26, 0, True)
        self.assertEqual((t.rapid.kind, t.rapid.record), ("radius", 0))
        self.type("10")
        self.key()
        self.assertEqual(len(t.dimensions), 1)
        self.click(t.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Edges[0].Curve.Radius, 10)
        undo_redo(d, before)

    def test_dimension_typing_leaves_geometry_unchanged_until_enter(self):
        d = self.d
        before = d.state()
        t = self.start("line")
        self.draw((0, 4), (10, 4))
        self.pick(5, 4, True)
        original = self.v.result
        self.type("LengthB = 3 cm")
        QTest.qWait(225)
        self.pump()
        self.assertIs(self.v.result, original)
        self.assertAlmostEqual(t.change.model.parts[d.target].shapes[t.change.uid].Length, 10)
        self.assertEqual(t.rapid.value.text(), "LengthB = 3 cm")
        self.assertEqual(t.dimensions, [])
        self.assertEqual(d.state(), before)
        self.key(Qt.Key_Escape)
        self.assertIs(self.v.result, original)
        self.assertNotIn("LengthB", self.v.result.quantities.values)
        self.pick(5, 4, True)
        self.type("InvalidLength")
        QTest.qWait(225)
        self.assertNotIn("InvalidLength", t.feedback.text())
        self.key()
        self.assertIs(self.v.result, original)
        self.assertIn("InvalidLength", t.feedback.text())
        self.key(Qt.Key_Escape)
        uid = t.change.uid
        self.click(t.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Length, 10)
        self.assertNotIn("LengthB", d.meta["parameters"])

    def test_reverse_vertical_axis_offset_rotate_apply(self):
        d = self.d
        point = d.add("point", "Origin", xyz=(10, 5, 20))
        self.w.sync()
        t = self.start("line")
        self.click(t.pose_button)
        t.set_value("origin", point)
        t.set_value("horizontal", "ABS.X")
        t.set_value("vertical_reference", True)
        self.assertLess(dist(t.frame().x, (0, -1, 0)), 1e-8)
        self.assertLess(dist(t.frame().y, (1, 0, 0)), 1e-8)
        t.set_value("reverse_reference", True)
        t.set_value("plane_dx", "Run = 1 cm")
        t.set_value("plane_dy", "Run / 2")
        t.set_value("plane_dz", "2 mm")
        t.set_value("plane_rz", "Spin = 90 deg")
        self.assertLess(dist(t.frame().o, (5, 15, 2)), 1e-8)
        self.assertLess(dist(t.frame().x, (-1, 0, 0)), 1e-8)
        t.set_element("line", x=0, y=0, x2="Run", y2=0)
        uid = t.change.uid
        self.click(t.apply)
        self.assertEqual(t.value("plane_dx"), "Run")
        self.assertEqual(t.value("plane_rz"), "Spin")
        t.set_value("plane_dz", "1 deg")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("plane_dz", "Run")
        self.click(t.ok)

        def verify(doc):
            s = doc.active.shapes[uid]
            pts = sorted(tuple(v.Point) for v in s.Vertexes)
            for p, expected in zip(pts, [(-5, 15, 10), (5, 15, 10)]):
                self.assertLess(dist(p, expected), 1e-7)

        verify(d)
        roundtrip(d, verify)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[uid].CenterOfMass.z, 2)
        d.parameter("Spin", "angle", 0)
        self.assertLess(dist(d.active.shapes[uid].CenterOfMass, (5, 20, 2)), 1e-7)

    def test_nested_offset_and_angle_drive_extrusion_normal(self):
        d = self.d
        before = d.state()
        parent = self.start("extrude")
        parent.set_value("end", "Depth = 8 mm")
        self.click(parent.begin_section)
        t = self.w.editor
        t.setup.method.setCurrentIndex(t.setup.method.findData("new"))
        t.set_value("plane_dz", "BaseZ = Depth / 2")
        t.set_value("plane_rx", "Slope = 30 deg")
        t.set_element("rectangle", x=-10, y=-5, width=20, height=10)
        self.click(t.ok)
        self.assertIs(self.w.editor, parent)
        self.assertEqual(d.state(), before)
        self.assertTrue(parent.ok.isEnabled(), parent.feedback.text())
        self.assertLess(dist(self.v.handle.axis.z, (0, -0.5, sqrt(3) / 2)), 1e-7)
        uid = parent.change.uid
        self.click(parent.ok)
        self.assertEqual(d.depth, 1)
        self.assertLess(dist(d.active.shapes[uid].CenterOfMass, (0, -2, 4 + 2 * sqrt(3))), 1e-7)
        undo_redo(d, before)
        d.parameter("Slope", "angle", 90)
        d.parameter("Depth", "length", 12)

        def verify(doc):
            solid = doc.active.shapes[uid]
            self.assertAlmostEqual(solid.Volume, 2400)
            self.assertLess(dist(solid.CenterOfMass, (0, -6, 6)), 1e-7)

        verify(d)
        roundtrip(d, verify)

    def test_inch_tilted_point_and_plane_change_cancel(self):
        self.w.replace(Document("in"))
        self.d = self.w.doc
        t = self.start("sketch_point")
        t.set_value("plane_dx", "0.5")
        t.set_value("plane_ry", "90 deg")
        t.set_element("sketch_point", x=1, y=0)
        uid = t.change.uid
        self.click(t.ok)
        self.assertLess(dist(self.d.active.frames[uid + ".Point1"].o, (12.7, 0, -25.4)), 1e-7)
        before = self.d.state()
        self.w.select(uid)
        self.w.command("edit")
        p = self.w.editor
        p.set_value("horizontal", "ABS.Z")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("horizontal", "ABS.Y")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def pair(self, first, second):
        self.key(Qt.Key_Tab)
        self.type(first)
        self.key(Qt.Key_Tab)
        self.type(second)
        self.key()

    def test_absolute_endpoint_switch_and_parameter_replay(self):
        d = self.d
        before = d.state()
        t = self.start("line")
        t.infer.setChecked(True)
        self.pair("StartX = 10 mm", "5")
        self.assertEqual(t.clicks, [(10, 5)])
        self.type("11")
        self.key(Qt.Key_F6)
        self.assertEqual(t.live.keys, ("end_x", "end_y"))
        self.assertFalse(t.live.locked())
        self.key(Qt.Key_F6)
        self.assertEqual(t.live.keys, ("delta_x", "delta_y"))
        self.key(Qt.Key_F6)
        self.assertEqual(t.live.locked(), {"length": "11"})
        self.key(Qt.Key_F6)
        self.pair("FinishX = StartX + 12 mm", "-4")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual([r["type"] for r in t.dimensions], ["distance_x", "distance_y"] * 2)
        self.assertEqual(t.dimensions[2]["refs"], ["origin", "1.end"])
        uid = t.change.uid
        self.click(t.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Length, 15)
        undo_redo(d, before)
        d.parameter("FinishX", "length", "StartX - 12 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Length, 15, places=5)
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.XMin, -2, places=5)
        roundtrip(d)

    def test_chain_signed_steps_repeat_inference_and_end(self):
        d = self.d
        before = d.state()
        t = self.start("line")
        t.infer.setChecked(True)
        self.click(t.chain.enabled)
        self.pick(0, 0)
        self.key(Qt.Key_F6)
        self.key(Qt.Key_F6)
        self.click(t.live.repeat)
        self.pair("Pitch = -12 mm", "Rise = 0 mm")
        self.assertEqual(t.clicks, [(-12, 0)])
        self.assertEqual(t.live.locked(), {"delta_x": "Pitch", "delta_y": "Rise"})
        self.assertEqual(t.relations[0]["refs"], ["1.start", "origin"])
        self.assertNotIn("horizontal", [r["type"] for r in t.relations])
        self.key()
        self.assertLess(dist(t.clicks[0], (-24, 0)), 1e-7)
        self.assertEqual(t.dimensions[2]["refs"], ["2.start", "2.end"])
        self.assertEqual(t.dimensions[2]["value"], "Pitch")
        self.assertEqual(t.dimensions[3]["value"], "Rise")
        self.key(Qt.Key_Escape)
        self.assertEqual(t.live.locked(), {})
        self.click(t.chain.end)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        undo_redo(d, before)
        d.parameter("Rise", "length", "5 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Length, 26, places=5)
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.YMax, 10, places=5)
        roundtrip(d)

    def test_nested_circle_radius_drives_reopened_wall(self):
        d = self.d
        before = d.state()
        caller = self.start("extrude")
        caller.set_value("end", "Height = 8 mm")
        self.click(caller.begin_section)
        t = enter_sketch(self, "circle", calibrated=True)
        self.pick(0, 0)
        self.assertEqual(t.live.keys, ("diameter",))
        self.key(Qt.Key_F6)
        self.assertEqual(t.live.keys, ("radius",))
        self.key(Qt.Key_Tab)
        self.type("Bore = Height/2")
        QTest.mouseMove(self.v, self.v.project((12, 0, 0)).toPoint())
        self.pump()
        self.assertIn("Radius 4 mm", t.live.readout(t.overlay.cursor[0]))
        self.key()
        self.assertEqual(t.dimensions[0]["type"], "radius")
        self.click(t.ok)
        self.assertTrue(caller.change, caller.feedback.text())
        self.assertEqual(d.state(), before)
        uid = caller.change.uid
        self.click(caller.ok)
        undo_redo(d, before)
        from math import pi

        self.assertAlmostEqual(d.active.shapes[uid].Volume, 128 * pi)
        d.parameter("Height", "length", "10 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 250 * pi, places=5)
        roundtrip(d)

    def test_polyline_delta_back_restores_current_inputs(self):
        t = self.start("polyline")
        self.pick(4, 6)
        self.key(Qt.Key_F6)
        self.key(Qt.Key_F6)
        self.pair("Side = 6 mm", "-8 mm")
        self.key(Qt.Key_F6)
        self.assertEqual(t.live.input_mode, "polar")
        self.click(t.back)
        self.assertEqual(t.live.input_mode, "delta")
        self.assertEqual(t.live.locked(), {"delta_x": "Side = 6 mm", "delta_y": "-8 mm"})
        self.v.setFocus()
        self.key()
        self.key(Qt.Key_F6)
        self.key(Qt.Key_F6)
        self.pair("20", "-2")
        self.click(t.open_path)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(t.dimensions[0]["refs"], ["1.p1", "1.p2"])
        self.assertEqual(t.dimensions[2]["refs"], ["origin", "1.p3"])
        self.assertAlmostEqual(t.change.model.parts[self.d.target].shapes[t.change.uid].Length, 20)

    def test_angle_can_release_inferred_alignment_only_on_accept(self):
        d = self.d
        before = d.state()
        t = self.start("line")
        t.infer.setChecked(True)
        self.draw((0, 0), (20, 0))
        index = next(i for i, r in enumerate(t.relations) if r["type"] == "horizontal")
        self.pick(10, 0, True)
        self.assertEqual(t.rapid.kind, "length")
        self.key(Qt.Key_F6)
        self.assertEqual(t.rapid.kind, "angle")
        self.assertTrue(t.rapid.release.isVisible())
        self.assertEqual(t.rapid.alignment, index)
        self.type("Tilt = 35 deg")
        self.key()
        self.assertTrue(t.rapid.active)
        self.assertFalse(t.relations[index].get("suppressed"))
        self.click(t.rapid.release)
        self.assertNotIn("Tilt", self.v.result.quantities.values)
        self.assertTrue(t.rapid.release.isChecked())
        self.assertNotIn("suppressed", t.relations[index])
        self.key(Qt.Key_Escape)
        self.assertNotIn("suppressed", t.relations[index])
        self.assertEqual(d.state(), before)
        self.pick(10, 0, True)
        self.key(Qt.Key_F6)
        self.type("Tilt = 30 deg")
        self.click(t.rapid.release)
        self.click(t.rapid.apply)
        self.assertTrue(t.relations[index]["suppressed"])
        self.assertEqual([r["type"] for r in t.dimensions], ["angle"])
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        undo_redo(d, before)
        self.assertAlmostEqual(
            d.active.shapes[uid].BoundBox.YLength / d.active.shapes[uid].Length, 0.5, 6
        )
        roundtrip(d)

    def test_rapid_converts_radius_driver_without_duplicate_or_lost_name(self):
        d = self.d
        t = self.start("circle")
        self.pick(20, 0)
        self.key(Qt.Key_F6)
        self.key(Qt.Key_Tab)
        self.type("Rad = 6 mm")
        self.key()
        self.pick(26, 0, True)
        self.assertEqual((t.rapid.kind, t.rapid.record), ("radius", 0))
        self.key(Qt.Key_F6)
        self.assertEqual((t.rapid.kind, t.rapid.record), ("diameter", 0))
        self.type("20 mm")
        self.key()
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertEqual(len(t.dimensions), 1)
        self.assertEqual(t.dimensions[0]["type"], "radius")
        self.assertAlmostEqual(t.preview_q.read("Rad", "length"), 10)
        uid = t.change.uid
        self.click(t.ok)
        self.w.select(uid)
        t = self.start("edit")
        self.pick(30, 0, True)
        self.key(Qt.Key_F6)
        self.assertEqual(t.rapid.value.text(), "(Rad) * 2")
        self.key()
        self.assertEqual(len(t.dimensions), 1)
        self.assertEqual(t.dimensions[0]["type"], "diameter")
        self.click(t.ok)
        d.parameter("Rad", "length", "3 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Edges[0].Curve.Radius, 3)
        roundtrip(d)

    def test_rapid_two_points_cycle_and_restore_formula(self):
        t = self.start("line")
        self.draw((10, 4), (20, 15))
        self.click(t.dimension_button)
        self.draw((10, 4), (20, 15))
        self.assertEqual(t.rapid.kind, "distance")
        self.key(Qt.Key_F6)
        self.assertEqual(t.rapid.kind, "distance_x")
        self.type("Across = 18 mm")
        self.key(Qt.Key_F6)
        self.assertEqual(t.rapid.kind, "distance_y")
        self.key(Qt.Key_F6)
        self.key(Qt.Key_F6)
        self.assertEqual(t.rapid.value.text(), "Across = 18 mm")
        self.key()
        self.assertEqual(t.dimensions[0]["type"], "distance_x")
        self.assertAlmostEqual(t.rules.local()[0]["x2"] - t.rules.local()[0]["x"], 18, places=6)

    def test_clockwise_arc_diameter_and_invalid_angle(self):
        t = self.start("arc")
        t.method.setCurrentIndex(t.method.findData("clockwise"))
        self.pick(10, 10)
        self.key(Qt.Key_F6)
        self.assertEqual(t.live.keys, ("diameter", "start"))
        self.pair("Span = 20 mm", "435")
        self.assertEqual(len(t.clicks), 1)
        self.assertFalse(t.ok.isEnabled())
        self.app.focusWidget().selectAll()
        self.type("90 deg")
        self.key()
        self.assertEqual(t.live.keys, ("end",))
        self.type("0")
        self.key()
        self.assertEqual(t.dimensions[0]["type"], "diameter")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        from math import pi

        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 5 * pi)
        self.d.parameter("Span", "length", "12 mm")
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 3 * pi, places=6)

    def test_small_view_keeps_repeat_and_rapid_controls_inside(self):
        self.w.resize(1000, 700)
        t = self.start("line")
        t.infer.setChecked(True)
        self.click(t.chain.enabled)
        self.pick(0, 0)

        def inside(bar):
            self.assertTrue(bar.isVisible())
            self.assertTrue(self.v.rect().contains(bar.geometry()), (bar.rect(), self.v.rect()))
            for group in bar.groups():
                for w in group:
                    if w.isVisible():
                        self.assertTrue(bar.rect().contains(w.geometry()), w)

        inside(t.live)
        self.click(t.live.repeat)
        self.pair("Module = 20 mm", "0 deg")
        self.assertEqual(t.live.locked(), {"length": "Module", "angle": "0 deg"})
        self.key()
        self.assertLess(dist(t.clicks[0], (40, 0)), 1e-6)
        self.click(t.chain.end)
        self.pick(10, 0, True)
        self.key(Qt.Key_F6)
        self.assertEqual(t.rapid.kind, "angle")
        inside(t.rapid)
        self.w.resize(1560, 860)
        self.pump()
        inside(t.rapid)
