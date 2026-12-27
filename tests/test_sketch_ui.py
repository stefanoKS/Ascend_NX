"""F1 sketch interactions in the actual shared window, with isolated native documents."""

import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS, Frame, Z
from core.model import Document
from modeling.fields import ELEMENTS
from ui.sketch import SketchTask
from ui.window import Window
from tests.sketch_workflow.placement import enter_sketch


class SketchChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if not QFontDatabase.families():
            for font in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
                QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font))

    def setUp(self):
        self.w = Window()
        self.w.resize(1560, 860)
        self.v, self.d = self.w.view, self.w.doc
        self.w.show()
        self.pump()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text() if self.w.editor else "")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.pump()

    def start(self, command="sketch"):
        self.w.command(command)
        self.pump()
        self.assertIsInstance(self.w.editor, SketchTask, self.w.prompt.text())
        if command == "sketch":
            enter_sketch(self, parameters=True)
        self.assertIs(self.v.overlay, self.w.editor.overlay)
        return self.w.editor

    def look(self, frame=ABS):
        self.v.camera = frame
        self.v.scale = 5
        self.v.focus = frame.o
        self.v.pan = QPointF(self.v.width() % 2 / 2, self.v.height() % 2 / 2)
        self.v.update()
        self.pump()

    def point(self, x, y):
        frame = self.w.editor.frame()
        pos = self.v.project(frame.point((x, y, 0))).toPoint()
        QTest.mouseMove(self.v, pos)
        self.pump()
        QTest.mouseClick(self.v, Qt.MouseButton.LeftButton, pos=pos)
        self.pump()

    def drag(self, start, end):
        frame = self.w.editor.frame()
        a, b = [self.v.project(frame.point((*p, 0))).toPoint() for p in (start, end)]
        QTest.mousePress(self.v, Qt.MouseButton.LeftButton, pos=a)
        QTest.mouseMove(self.v, b)
        self.pump()
        QTest.mouseRelease(self.v, Qt.MouseButton.LeftButton, pos=b)
        self.pump()

    def rule(self, kind, *refs, value=None, reference=False):
        rules = self.w.editor.rules
        if not rules.show_rules.isChecked():
            self.click(rules.show_rules)
        self.click(rules.new)
        rules.kind.setCurrentIndex(rules.kind.findData(kind))
        for box, ref in zip(rules.inputs, refs):
            self.assertGreaterEqual(box.findData(ref), 0)
            box.setCurrentIndex(box.findData(ref))
        if value is not None:
            rules.value.setText(value)
        rules.reference.setChecked(reference)
        self.click(rules.add)

    def test_inference_rank_dimension_edit_conflict_native_undo(self):
        self.d.parameter("Size", "length", "1 in")
        self.w.sync()
        p = self.start("line")
        self.look()
        p.infer.setChecked(True)
        self.point(0, 0)
        self.point(10, 0.4)
        self.assertEqual({r["type"] for r in p.relations}, {"horizontal", "coincident"})
        self.assertIn("1 DOF", p.feedback.text())
        self.rule("length", "1", value="Size")
        self.assertIn("Fully defined", p.feedback.text())
        self.assertAlmostEqual(p.solved[0]["x2"], 25.4)
        self.assertLessEqual(p.scroll.widget().minimumSizeHint().width(), 307)
        self.rule("distance", "1.start", "1.end", reference=True)
        self.assertIn("25.4 mm (ref)", p.rules.details.text())
        self.rule("length", "1", value="1 in")
        self.assertIn("Redundant D3", p.feedback.text())
        self.v.dimensions.boxes["D3"][1].setText("26")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Conflicting", p.feedback.text())
        self.assertIn("D1", p.feedback.text())
        self.assertIn("D3", p.feedback.text())
        self.assertEqual(self.d.depth, 1)
        self.click(p.rules.suppress)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertAlmostEqual(p.solved[0]["x2"], 25.4)
        self.click(p.rules.suppress)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.rules.remove)
        self.click(p.ok)
        uid = self.v.selected
        self.d.parameter("Size", "length", "3 cm")
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 30)
        with self.assertRaisesRegex(ValueError, "Circular"):
            self.d.parameter("Size", "length", "2 * Size")
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 30)
        self.d.undo()
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 25.4)
        with TemporaryDirectory() as td:
            path = Path(td) / "Defined.FCStd"
            self.d.save(path)
            restored = Document.open(path)
            try:
                self.assertEqual(restored.active.sketches[uid]["dof"], 0)
                self.assertAlmostEqual(restored.active.shapes[uid].Length, 25.4)
                self.assertEqual(
                    restored.design[restored.target]["features"][0]["args"]["dimensions"][0][
                        "value"
                    ],
                    "Size",
                )
            finally:
                restored.close()
        self.w.sync()
        self.w.select(uid)
        self.w.command("edit")
        p = self.w.editor
        self.v.dimensions.boxes["D1"][1].setText("18 mm")
        self.assertAlmostEqual(p.solved[0]["x2"], 18)
        self.click(p.cancel)
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 25.4)

    def test_point_on_construction_line_mouse_drag_and_release(self):
        p = self.start("line")
        self.look()
        p.set_element("line", x=-16, y=-3, x2=25, y2=-3, construction=True)
        self.rule("fix", "1")
        p.tool("line")
        self.point(0, -3)
        self.point(8, 8)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.rules.new)
        p.rules.kind.setCurrentIndex(p.rules.kind.findData("point_on_curve"))
        self.click(p.rules.picks[0])
        self.point(0, -3)
        self.assertEqual(p.rules.inputs[0].currentData(), "2.start")
        self.click(p.rules.picks[1])
        self.point(-5, -3)
        self.assertEqual(p.rules.inputs[1].currentData(), "1")
        self.click(p.rules.add)
        self.assertIn("3 DOF", p.feedback.text())
        self.drag((0, -3), (12, 4))
        self.assertAlmostEqual(p.solved[1]["x"], 12)
        self.assertAlmostEqual(p.solved[1]["y"], -3)
        self.click(p.remove)
        self.assertEqual(len(p.elements), 2)
        self.assertIn("Delete relations", p.feedback.text())
        self.click(p.rules.suppress)
        self.drag((12, -3), (6, 5))
        self.assertAlmostEqual(p.solved[1]["y"], 5)
        self.click(p.rules.suppress)
        self.assertAlmostEqual(p.solved[1]["y"], -3)
        self.click(p.ok)
        uid = self.v.selected
        self.assertEqual(len(self.d.active.shapes[uid].Edges), 1)
        self.assertEqual(self.d.active.sketches[uid]["dof"], 3)

    def test_sketch_point_polygon_and_ellipse_from_view(self):
        p = self.start("sketch_point")
        self.look()
        self.point(0, 0)
        self.assertIn("Sketch points", p.feedback.text())
        p.tool("polygon")
        self.point(-20, 0)
        self.point(-10, 0)
        self.assertEqual(p.elements[-1]["type"], "polygon")
        p.tool("sketch_ellipse")
        self.point(15, 0)
        self.point(15, 10)
        self.point(19, 8)
        self.assertEqual(p.elements[-1]["major"], 10)
        self.assertEqual(p.elements[-1]["minor"], 4)
        self.assertEqual(p.elements[-1]["rotation"], 90)
        self.click(p.ok)
        self.assertEqual(len(self.d.active.shapes[self.v.selected].Edges), 7)

    def test_projected_origin_horizontal_and_reverse_normal(self):
        anchor = self.d.add("point", "Anchor", xyz=(20, 5, 30))
        self.w.sync()
        p = self.start("line")
        self.click(p.origin_pick)
        self.assertEqual(self.v.pick_filter, "point")
        self.w.select(anchor)
        self.assertEqual(p.value("origin"), anchor)
        p.set_value("horizontal", "ABS.Y")
        p.set_value("flip_normal", True)
        self.assertEqual(p.frame().o, (20, 5, 0))
        self.assertEqual(p.frame().z, (0, 0, -1))
        self.look(p.frame())
        self.point(0, 0)
        self.point(10, 5)
        self.click(p.ok)
        uid = self.v.selected
        shape = self.d.active.shapes[uid]

        def positions(s):
            return {tuple(round(x, 8) for x in v.Point) for v in s.Vertexes}

        self.assertEqual(positions(shape), {(20, 5, 0), (25, 15, 0)})
        self.d.edit(anchor, xyz=(0, 3, 12))
        self.assertEqual(positions(self.d.active.shapes[uid]), {(0, 3, 0), (5, 13, 0)})

    def test_old_positional_point_names_survive_deletion_and_copy(self):
        uid = self.d.create(
            "sketch",
            "Positions",
            plane="ABS.XY",
            elements=[dict(type="sketch_point", x=5, y=6), dict(type="sketch_point", x=10, y=8)],
        )
        self.w.sync()
        self.w.select(uid)
        self.w.command("edit")
        p = self.w.editor
        self.click(p.remove)
        self.assertEqual(p.elements[0]["anchor"], 2)
        self.click(p.modify.show_tools)
        p.modify.command.setCurrentIndex(p.modify.command.findData("copy"))
        self.click(p.modify.apply)
        self.assertEqual(p.elements[1]["anchor"], 3)
        p.fields["x"].setText("25")
        self.click(p.ok)
        self.assertNotIn(uid + ".Point1", self.d.active.frames)
        self.assertEqual(self.d.active.frames[uid + ".Point2"].o, (10, 8, 0))
        self.assertEqual(self.d.active.frames[uid + ".Point3"].o, (25, 8, 0))
        self.d.undo()
        self.assertEqual(self.d.active.frames[uid + ".Point1"].o, (5, 6, 0))

    def test_line_to_tangent_arc_persistent_join_and_driving_radius(self):
        p = self.start("line")
        p.set_element("line", x=-15, y=0, x2=0, y2=0)
        self.rule("fix", "1")
        p.tool("arc")
        p.method.setCurrentIndex(p.method.findData("tangent"))
        self.look()
        self.point(10, 10)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual([r["type"] for r in p.relations], ["fix", "coincident", "tangent"])
        self.assertIn("2 DOF", p.feedback.text())
        self.rule("radius", "2", value="12")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertAlmostEqual(p.solved[1]["radius"], 12)
        self.assertAlmostEqual(p.solved[1]["y"], 12)
        self.click(p.ok)
        edges = self.d.active.shapes[self.v.selected].Edges
        self.assertEqual(len(edges), 2)
        self.assertAlmostEqual(
            abs(
                edges[0]
                .tangentAt(edges[0].LastParameter)
                .dot(edges[1].tangentAt(edges[1].FirstParameter))
            ),
            1,
        )

    def test_modify_geometry_preflight_and_clicks(self):
        p = self.start("line")
        p.set_element("line", x=0, y=0, x2=10, y2=0)
        p.tool("line")
        p.set_element("line", x=5, y=-5, x2=5, y2=5, construction=True)
        p.selection.setCurrentIndex(0)
        m = p.modify
        self.click(m.show_tools)
        m.command.setCurrentIndex(m.command.findData("trim"))
        self.click(m.apply)
        self.assertEqual(p.elements[0]["x2"], 5)
        m.command.setCurrentIndex(m.command.findData("extend"))
        self.click(m.apply)
        self.assertIn("beyond", p.feedback.text())
        self.assertEqual(p.elements[0]["x2"], 5)
        m.command.setCurrentIndex(m.command.findData("split"))
        self.click(m.apply)
        self.assertEqual(p.elements[0]["x2"], 2.5)
        self.assertEqual(p.elements[-1]["x"], 2.5)
        m.command.setCurrentIndex(m.command.findData("copy"))
        m.fields["dy"].setText("1 in")
        self.click(m.apply)
        self.assertEqual(p.elements[-1]["y"], 25.4)
        self.click(p.ok)
        self.assertEqual(len(self.d.active.shapes[self.v.selected].Edges), 3)

    def test_nested_return_cancel_reedit_and_one_undo(self):
        self.w.command("extrude")
        caller = self.w.editor
        caller.fields["end"].setText("10 mm")
        self.click(caller.begin_section)
        enter_sketch(self)
        self.assertFalse(self.w.editor.ok.isEnabled())
        self.click(self.w.editor.cancel)
        self.assertIs(self.w.editor, caller)
        self.assertEqual(caller.value("end"), "10 mm")
        self.assertIsNone(self.v.overlay)
        self.click(caller.begin_section)
        p = self.w.editor
        p.set_element("rectangle", x=-60, y=-30, width=120, height=64)
        self.assertEqual(self.d.depth, 0)
        self.assertFalse(p.apply.isVisible())
        self.click(p.ok)
        self.assertIs(self.w.editor, caller)
        self.assertEqual(caller.value("end"), "10 mm")
        self.assertAlmostEqual(
            caller.change.model.parts[self.d.target].shapes[caller.change.uid].Volume, 76800
        )
        first = caller.nested["id"]
        self.click(caller.begin_section)
        self.w.editor.fields["height"].setText("60")
        self.click(self.w.editor.ok)
        self.assertEqual(caller.nested["id"], first)
        caller.fields["end"].setText("12 mm")
        self.pump()
        self.assertAlmostEqual(
            caller.change.model.parts[self.d.target].shapes[caller.change.uid].Volume, 86400
        )
        self.click(caller.cancel)
        self.assertEqual(self.d.depth, 0)
        self.assertFalse(self.d.active.shapes)
        self.w.command("extrude")
        caller = self.w.editor
        self.click(caller.begin_section)
        self.w.editor.set_element("rectangle", x=-60, y=-30, width=120, height=64)
        self.w.command("finish_sketch")
        self.click(caller.ok)
        self.assertEqual(len(self.d.active.shapes), 2)
        self.assertEqual(self.d.depth, 1)
        self.w.command("undo")
        self.assertFalse(self.d.active.shapes)
        self.w.command("redo")
        self.assertEqual(len(self.d.active.shapes), 2)

    def test_mouse_calls_dimension_edit_reopen_and_undo(self):
        self.d.parameter("Span", "length", "60 mm")
        self.w.sync()
        p = self.start()
        self.w.command("rectangle")
        self.look()
        self.point(-60, -30)
        self.assertFalse(p.ok.isEnabled())
        self.point(60, 34)
        self.assertEqual(p.elements[0], dict(type="rectangle", x=-60, y=-30, width=120, height=64))
        dim = self.v.dimensions.boxes["width"][1]
        dim.setText("1 deg")
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.fields["width"].text(), "1 deg")
        dim.setText("2 * Span")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.w.command("circle")
        self.point(0, 0)
        self.point(5, 0)
        self.assertEqual(p.elements[1]["diameter"], 10)
        self.point(60, 10)
        self.assertEqual(p.current, 0)
        self.click(p.ok)
        uid = self.v.selected
        self.assertIsNone(self.v.overlay)
        self.assertIsNone(self.v.dimensions)
        self.assertEqual(len(self.d.active.shapes[uid].Edges), 5)
        self.w.command("edit")
        p = self.w.editor
        self.assertEqual(p.fields["width"].text(), "2 * Span")
        p.selection.setCurrentIndex(1)
        self.click(p.remove)
        self.click(p.apply)
        self.click(p.cancel)
        self.assertEqual(len(self.d.active.shapes[uid].Edges), 4)
        self.w.command("undo")
        with TemporaryDirectory() as td:
            path = Path(td) / "Sketch.FCStd"
            self.d.save(path)
            fresh = Document.open(path)
            try:
                self.assertEqual(len(fresh.active.shapes[uid].Edges), 5)
                rec = fresh.design[fresh.target]["features"][0]
                self.assertEqual(rec["args"]["elements"][0]["width"], "2 * Span")
            finally:
                fresh.close()

    def test_datum_preselection_origin_snap_projection_and_sheet(self):
        f = self.d.add("csys", "Tilted", offset=(17, 21, 15), angles=(30, 0, 25))
        self.w.sync()
        self.w.select(f + ".XY")
        p = self.start("line")
        self.assertEqual(p.value("plane"), f + ".XY")
        self.click(p.axis_pick)
        self.assertEqual(self.v.pick_filter, "axis")
        self.w.select(f + ".Y")
        self.assertEqual(p.value("horizontal"), f + ".Y")
        self.assertEqual(self.v.pick_filter, "all")
        self.look(p.frame())
        self.point(0.2, 0.2)
        self.point(20, 0.4)
        self.assertEqual(p.elements[0], dict(type="line", x=0, y=0, x2=20, y2=0))
        p.set_value("horizontal", f + ".Z")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("horizontal", f + ".Y")
        self.click(p.ok)
        uid = self.v.selected
        shape = self.d.active.shapes[uid]
        expected = self.d.active.frames[f].point((0, 20, 0))
        self.assertLess(min(math.dist(tuple(v.Point), expected) for v in shape.Vertexes), 1e-7)
        self.w.command("extrude/Sheet")
        e = self.w.editor
        self.assertEqual(e.value("section"), uid)
        self.click(e.cancel)
        self.assertIn(uid, self.d.active.shapes)

    def test_edge_on_plane_shifted_grid_and_tab_continuity(self):
        support = self.d.add(
            "csys", "Grid", grid=10, grid_options={"origin_x": 1, "origin_y": 2, "rotation": 90}
        )
        self.w.sync()
        self.w.select(support + ".XY")
        p = self.start("line")
        self.look(Frame(y=Z, z=(0, -1, 0)))
        self.point(10, 10)
        self.assertIn("edge-on", p.feedback.text())
        self.assertFalse(p.clicks)
        self.look()
        self.point(11.4, 12.2)
        self.assertLess(math.dist(p.clicks[0], (11, 12)), 1e-8)
        for i in range(self.w.tabs.count()):
            self.w.tabs.setCurrentIndex(i)
            self.pump()
            self.assertIs(self.w.editor, p)
            self.assertEqual(self.v.camera, ABS)
            self.assertEqual(len(p.clicks), 1)
        self.point(31.4, 12.2)
        self.assertAlmostEqual(p.elements[0]["x2"], 31)
        self.assertAlmostEqual(p.elements[0]["y2"], 12)
        self.click(p.cancel)
        self.assertEqual(self.d.depth, 1)

    def test_planar_face_filter_polyline_and_construction(self):
        block = self.d.create("block", "Stock", length=40, width=30, height=8)
        self.w.sync()
        p = self.start("polyline")
        self.click(p.face_pick)
        self.assertEqual(self.v.pick_filter, "face")
        shape = self.d.active.shapes[block]
        i = next(i for i, f in enumerate(shape.Faces, 1) if abs(f.CenterOfMass.z - 8) < 1e-6)
        self.w.select(f"{block}:Face{i}")
        self.assertEqual(p.value("plane"), block + ".Top")
        self.assertEqual(self.v.pick_filter, "all")
        self.look(p.frame())
        for xy in ((2, 2), (20, 2), (20, 20), (2, 20), (2, 2)):
            self.point(*xy)
        self.assertTrue(p.elements[0]["closed"])
        p.tool("line")
        p.set_element("line", x=0, y=1, x2=22, y2=1, construction=True)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.ok)
        result = self.d.active.shapes[self.v.selected]
        self.assertEqual(len(result.Edges), 4)
        self.assertAlmostEqual(result.BoundBox.ZMin, 8)

    def test_all_numeric_tools_and_incomplete_path_cancel(self):
        p = self.start()
        for kind in ELEMENTS:
            with self.subTest(kind=kind):
                p.set_element(kind)
                self.assertTrue(p.ok.isEnabled(), p.feedback.text())
                self.assertEqual(len(p.elements), 1)
                self.assertLessEqual(p.scroll.widget().minimumSizeHint().width(), 307)
        p.tool("spline")
        self.look()
        self.point(-10, -10)
        self.point(0, 0)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.back)
        self.assertEqual(len(p.clicks), 1)
        self.click(p.cancel)
        self.assertFalse(self.d.active.shapes)
        self.assertEqual(self.d.depth, 0)

    def test_project_link_copy_reference_output_and_reattach(self):
        d = self.d
        first = d.create("curve_circle", "Ring", x=12, y=4, z=10, radius=5)
        plane = d.add("plane", "Raised", mode="offset", plane="ABS.XY", distance=7)
        self.w.sync()
        p = self.start()
        p.set_element("circle", x=0, y=0, diameter=4)
        self.rule("diameter", "1", value="6")
        tools = p.references
        self.click(tools.toggle)
        self.click(tools.pick)
        self.w.select(first)
        self.assertEqual(tools.source.currentData(), first)
        self.click(tools.project)
        self.assertIn("link", p.elements[1])
        self.assertFalse(p.fields["diameter"].isEnabled())
        self.assertEqual(len(p.change.model.parts[d.target].shapes[p.change.uid].Edges), 1)
        self.assertLessEqual(p.scroll.widget().minimumSizeHint().width(), 307)
        QTest.mouseClick(
            p.fields["construction"], Qt.MouseButton.LeftButton, pos=QPointF(8, 11).toPoint()
        )
        self.pump()
        self.assertEqual(len(p.change.model.parts[d.target].shapes[p.change.uid].Edges), 2)
        self.click(p.ok)
        uid = self.v.selected
        d.revise(first, radius=6)
        self.w.sync()
        self.w.select(uid)
        self.w.command("edit")
        p = self.w.editor
        self.click(p.plane_pick)
        self.w.select(plane)
        p.selection.setCurrentIndex(1)
        self.assertEqual(p.value("plane"), plane)
        self.assertAlmostEqual(float(p.value("diameter")), 12)
        self.assertAlmostEqual(p.solved[0]["diameter"], 6)
        self.click(p.references.toggle)
        self.click(p.references.detach)
        self.assertNotIn("link", p.elements[1])
        self.assertTrue(p.fields["diameter"].isEnabled())
        self.click(p.ok)
        d.revise(first, radius=8)
        self.assertAlmostEqual(d.active.shapes[uid].Length, 18 * math.pi)
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.ZMin, 7)
        self.assertEqual(d.active.parents[uid], [plane])

    def test_picked_edge_and_intersection_return_to_extrude(self):
        d = self.d
        stock = d.create("block", "Block", width=20, length=30, height=8, z=-4)
        self.w.sync()
        before = d.depth
        self.w.command("extrude")
        caller = self.w.editor
        caller.set_value("end", 12)
        self.click(caller.begin_section)
        p = enter_sketch(self, parameters=True)
        refs = p.references
        self.click(refs.toggle)
        self.click(refs.edge)
        self.assertEqual(self.v.pick_filter, "edge")
        i = next(
            i for i, e in enumerate(d.active.shapes[stock].Edges, 1) if abs(e.Length - 30) < 1e-7
        )
        self.w.select(f"{stock}:Edge{i}")
        self.assertEqual(p.elements[0]["type"], "line")
        self.assertTrue(p.elements[0]["construction"])
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(self.v.pick_filter, "all")
        refs.construction.setChecked(False)
        self.click(refs.intersect)
        self.assertEqual(p.elements[1]["type"], "trace")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.validate_profile)
        self.assertEqual(p.findings.count(), 0)
        self.click(p.ok)
        self.assertIs(self.w.editor, caller)
        self.assertEqual(caller.value("end"), "12")
        self.click(caller.ok)
        pad = self.v.selected
        self.assertEqual(d.depth, before + 1)
        self.assertAlmostEqual(d.active.shapes[pad].Volume, 7200)
        d.revise(stock, length=40)
        self.assertAlmostEqual(d.active.shapes[pad].Volume, 9600)

    def test_pattern_edit_seed_deletion_guard_and_independent_copy(self):
        p = self.start()
        p.set_element("circle", x=5, y=0, diameter=2)
        m = p.modify
        self.click(m.show_tools)
        m.command.setCurrentIndex(m.command.findData("linear"))
        self.click(m.apply)
        self.assertEqual(p.elements[1]["type"], "pattern")
        m.fields["dx"].setText("15")
        m.fields["count"].setText("3")
        self.click(m.apply)
        p.selection.setCurrentIndex(0)
        self.click(p.remove)
        self.assertIn("seed", p.feedback.text())
        p.set_value("diameter", "4")
        m.command.setCurrentIndex(m.command.findData("mirror"))
        m.associative.setChecked(False)
        self.click(m.apply)
        self.assertEqual(p.elements[2]["type"], "circle")
        p.selection.setCurrentIndex(0)
        p.set_value("x", "10")
        self.click(p.ok)
        sketch = self.d.active.shapes[self.v.selected]
        self.assertEqual(
            sorted(round(e.Curve.Location.x) for e in sketch.Edges), [-5, 10, 25, 40, 55]
        )
        self.assertAlmostEqual(sketch.Length, 20 * math.pi)

    def test_profile_findings_and_driven_corner_trim(self):
        p = self.start()
        p.set_element("line", x=0, y=0, x2=10, y2=0)
        self.rule("fix", "1.start")
        self.rule("horizontal", "1")
        self.rule("length", "1", value="10")
        p.tool("line")
        p.set_element("line", x=10, y=0, x2=10, y2=10)
        self.rule("coincident", "1.end", "2.start")
        self.rule("vertical", "2")
        self.click(p.validate_profile)
        self.assertIn("Open endpoints", p.feedback.text())
        self.assertEqual(len(p.overlay.issues), 2)
        m = p.modify
        self.click(m.show_tools)
        m.command.setCurrentIndex(m.command.findData("fillet"))
        self.click(m.apply)
        self.assertEqual(p.elements[2]["type"], "corner")
        self.assertEqual(len(p.dimensions), 1)
        m.fields["size"].setText("20")
        self.click(m.apply)
        self.assertIn("positive length", p.feedback.text())
        self.assertEqual(p.elements[2]["options"]["size"], "2")
        self.click(p.ok)
        uid = self.v.selected
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 16 + math.pi)
        dimensions = [dict(type="length", refs=["1"], value=15)]
        self.d.revise(uid, dimensions=dimensions)
        self.assertAlmostEqual(self.d.active.shapes[uid].Length, 21 + math.pi)

    def test_quick_trim_preserves_unaffected_anchor_and_axis(self):
        p = self.start()
        p.set_element("line", x=0, y=0, x2=20, y2=0)
        self.rule("fix", "1.start")
        self.rule("horizontal", "1")
        self.rule("length", "1", reference=True)
        p.tool("line")
        p.set_element("line", x=11, y=-4, x2=11, y2=4, construction=True)
        p.selection.setCurrentIndex(0)
        m = p.modify
        self.click(m.show_tools)
        m.command.setCurrentIndex(m.command.findData("trim"))
        self.click(m.apply)
        self.assertEqual([r["type"] for r in p.relations], ["fix", "horizontal"])
        self.assertAlmostEqual(p.solved[0]["x2"], 11)
        self.assertIn("11 mm (ref)", p.rules.details.text())
        self.click(p.ok)
        self.assertAlmostEqual(self.d.active.shapes[self.v.selected].Length, 11)

    def test_control_spline_conic_and_smooth_endpoint(self):
        p = self.start()
        p.set_element("line", x=0, y=0, x2=10, y2=0)
        self.rule("fix", "1")
        p.tool("pole_spline")
        self.look()
        for xy in ((10, 0), (16, 4), (20, 10), (25, 8)):
            self.point(*xy)
        self.click(p.open_path)
        self.rule("smooth", "1.end", "2.p1")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertAlmostEqual(p.solved[1]["points"][1][1], 0)
        p.tool("sketch_conic")
        for xy in ((0, -10), (10, -20), (20, -10)):
            self.point(*xy)
        p.set_value("weight", "0.5")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.ok)
        self.assertEqual(len(self.d.active.shapes[self.v.selected].Edges), 3)

    def test_inch_arc_slot_and_angled_rectangle(self):
        self.w.replace(Document("in"))
        self.d = self.w.doc
        p = self.start("arc")
        self.look()
        p.method.setCurrentIndex(p.method.findData("three"))
        self.point(-25.4, 0)
        self.point(0, 25.4)
        self.point(25.4, 0)
        self.assertAlmostEqual(p.elements[0]["radius"], 1)
        self.assertAlmostEqual(p.elements[0]["end"] - p.elements[0]["start"], -180)
        self.click(p.remove)
        p.tool("slot")
        self.point(-15, 0)
        self.point(15, 0)
        self.point(15, 5)
        self.assertAlmostEqual(p.elements[0]["width"], 10 / 25.4)
        self.click(p.remove)
        p.tool("rectangle")
        p.method.setCurrentIndex(p.method.findData("oriented"))
        for xy in ((0, 0), (10, 10), (0, 20)):
            self.point(*xy)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertTrue(p.elements[0]["closed"])
        self.assertEqual(len(p.elements[0]["points"]), 4)
        self.click(p.ok)
        self.assertAlmostEqual(self.d.active.shapes[self.v.selected].Length, 40 * math.sqrt(2))
