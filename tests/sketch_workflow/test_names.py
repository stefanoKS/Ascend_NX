"""Named sketch inputs remain provisional until the enclosing transaction commits."""

from copy import deepcopy
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QPointF, Qt, QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from core.model import Document
from core.units import Quantities
from sketching.declarations import normalize
from ui.window import Window


LEFT = Qt.MouseButton.LeftButton
ENTER = Qt.Key.Key_Return
ESC = Qt.Key.Key_Escape
TAB = Qt.Key.Key_Tab
from tests.sketch_workflow.placement import enter_sketch


class Normalization(unittest.TestCase):
    def test_only_dimension_values_change_and_forward_references_resolve(self):
        raw = dict(
            plane="Do=not=touch",
            elements=[
                dict(type="line", x="X0 = Reach / 2", y="= 0", x2="Reach", y2=2),
                dict(type="polyline", points=[["Reach=1 in", 0], ["X0", "= 4 mm"]]),
                dict(type="polygon", rotation="Clock = 22 deg", sides="Sides=6", radius=3),
                dict(type="sketch_conic", points=[[0, 0], [5, 1], [6, 0]], weight="Wgt = .5"),
                dict(
                    type="pattern",
                    seed=1,
                    mode="linear",
                    options=dict(dx="Pitch=Reach", dy=0, count="N=3"),
                ),
                dict(
                    type="corner",
                    mode="fillet",
                    seed=1,
                    options=dict(size="Fillet=Pitch/10", boundary=2),
                ),
                dict(type="trace", brep="Blob=="),
            ],
            relations=[dict(type="fix", refs=["1"], target=[1, 2])],
            dimensions=[
                dict(type="angle", value="Slope=Clock/2", refs=["1"]),
                dict(type="length", reference=True, value="Ignore=2", refs=["1"]),
            ],
        )
        saved = deepcopy(raw)
        params = {"Base": ["length", "4 mm"]}
        clean = normalize(raw, params)
        self.assertEqual(raw, saved)
        self.assertEqual(clean["plane"], raw["plane"])
        self.assertEqual(clean["elements"][-1], raw["elements"][-1])
        self.assertEqual(clean["elements"][1]["points"], [["Reach", 0], ["X0", "4 mm"]])
        self.assertNotIn("value", clean["dimensions"][-1])
        self.assertNotIn("Ignore", params)
        q = Quantities("mm", params)
        self.assertAlmostEqual(q.read("X0", "length"), 12.7)
        self.assertAlmostEqual(q.read("Slope", "angle"), 11 * pi / 180)
        self.assertEqual(q.read("N*Sides*Wgt", None), 9)
        self.assertAlmostEqual(q.read("Fillet", "length"), 2.54)
        clean["relations"][0]["target"].append(3)
        self.assertEqual(raw, saved)

    def test_failed_collection_does_not_publish_earlier_names(self):
        for bad in (
            "A = 4",
            "Existing = 4",
            "bad name = 6",
            "pi = 22",
            "_n = 4",
            "2nd = 3",
            "B =",
            "B = C = 2",
        ):
            with self.subTest(bad=bad):
                params = {"Existing": ["length", 10]}
                with self.assertRaises(ValueError):
                    normalize(dict(elements=[dict(type="circle", x="A = 2", diameter=bad)]), params)
                self.assertEqual(params, {"Existing": ["length", 10]})


class NamedSketch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.v = self.w.view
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

    def start(self, kind):
        self.w.command(kind)
        self.pump()
        self.v.camera = ABS
        self.v.scale = 5
        self.v.pan = QPointF(self.v.width() % 2 / 2, self.v.height() % 2 / 2)
        self.v.focus = ABS.o
        self.v.setFocus()
        return self.w.editor

    def click(self, widget):
        QTest.mouseClick(widget, LEFT)
        self.pump()

    def edit(self, field, text):
        field.setFocus()
        field.selectAll()
        self.type(text)

    def type(self, text):
        for s in text:
            QTest.keyClicks(self.app.focusWidget(), s)
        self.pump()

    def key(self, key):
        QTest.keyClick(self.app.focusWidget(), key)
        self.pump()

    def pick(self, x, y, move=False):
        p = self.v.project((x, y, 0)).toPoint()
        if move:
            QTest.mouseMove(self.v, p)
        else:
            QTest.mouseClick(self.v, LEFT, pos=p)
        self.pump()

    def commit(self, t):
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        return uid

    def test_feature_first_live_declarations_cancel_reedit_reopen_and_undo(self):
        d = self.d
        before = d.state(), d.depth
        for cancel in (True, False):
            parent = self.start("extrude")
            parent.set_value("end", "Depth = 8 mm")
            self.click(parent.begin_section)
            t = enter_sketch(self, "rectangle", calibrated=True)
            self.pick(0, 0)
            self.pick(16, 8, True)
            self.type("Width = Depth * 3")
            self.key(TAB)
            self.type("Height = Width / 2")
            self.assertEqual(t.overlay.cursor[0], (24, 12))
            self.key(ENTER)
            self.assertTrue(t.ok.isEnabled(), t.feedback.text())
            self.assertEqual(t.preview_q.values["Width"], (24, "length"))
            self.click(t.ok)
            self.assertIs(self.w.editor, parent)
            self.assertEqual(parent.nested["args"]["dimensions"][0]["value"], "Width = Depth * 3")
            self.assertEqual((d.state(), d.depth), before)
            self.assertAlmostEqual(
                parent.change.model.parts[d.target].shapes[parent.change.uid].Volume, 2304
            )
            self.click(parent.begin_section)
            nested = self.w.editor
            nested.dims.boxes["D1"][1].setText("Width = Depth * 5")
            self.assertEqual(nested.preview_q.values["Height"], (20, "length"))
            self.click(nested.cancel)
            self.assertAlmostEqual(
                parent.change.model.parts[d.target].shapes[parent.change.uid].Volume, 2304
            )
            if cancel:
                self.click(parent.cancel)
                self.assertEqual((d.state(), d.depth), before)
        uid = self.commit(parent)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertEqual(set(d.meta["parameters"]), {"Width", "Height", "Depth"})
        records = d.design[d.target]["features"]
        self.assertEqual(
            [r["value"] for r in records[0]["args"]["dimensions"]], ["Width", "Height"]
        )
        self.assertEqual(records[1]["args"]["end"], "Depth")
        with TemporaryDirectory() as folder:
            path = Path(folder, "Names.FCStd")
            d.save(path)
            reopened = Document.open(path)
            self.addCleanup(reopened.close)
            reopened.parameter("Depth", "length", 10)
            self.assertAlmostEqual(reopened.active.shapes[uid].Volume, 4500, places=5)
        d.undo()
        self.assertEqual(d.state(), before[0])
        d.redo()
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 2304)

    def test_grip_drag_preserves_callout_declaration_apply_and_second_apply(self):
        d = self.d
        self.start("sketch")
        t = enter_sketch(self, parameters=True, calibrated=True)
        t.set_element("rectangle", x=-10, y=2, width=20, height=12)
        field = t.dims.boxes["width"][1]
        self.assertEqual(field.property("dimensionKind"), "length")
        self.edit(field, "Stock = 25 mm")
        self.key(ENTER)
        self.assertEqual(t.rules.local()[0]["width"], 25)
        self.assertEqual(t.elements[0]["width"], "Stock = 25 mm")
        a, b = (self.v.project(p).toPoint() for p in ((-10, 2, 0), (-15, 7, 0)))
        QTest.mousePress(self.v, LEFT, pos=a)
        QTest.mouseMove(self.v, b)
        QTest.mouseRelease(self.v, LEFT, pos=b)
        self.pump()
        self.assertAlmostEqual(t.rules.local()[0]["x"], -15, places=4)
        self.assertEqual(t.elements[0]["width"], "Stock = 25 mm")
        self.assertNotIn("Stock", d.meta["parameters"])
        self.click(t.apply)
        uid = t.uid
        self.assertEqual(t.elements[0]["width"], "Stock")
        self.assertEqual(t.value("width"), "Stock")
        t.set_value("height", "Half = Stock / 2")
        self.assertTrue(t.apply.isEnabled(), t.feedback.text())
        self.click(t.apply)
        self.assertEqual(set(d.meta["parameters"]), {"Stock", "Half"})
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.YLength, 12.5)
        self.click(t.cancel)
        d.undo()
        self.assertEqual(set(d.meta["parameters"]), {"Stock"})
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.YLength, 12)
        d.undo()
        self.assertEqual(d.meta["parameters"], {})

    def test_rapid_declarations_and_dimension_editor_esc_restore(self):
        d = self.d
        t = self.start("rectangle")
        self.pick(0, 0)
        self.pick(24, 12)
        self.key(Qt.Key.Key_D)
        self.pick(12, 0)
        self.type("Across = 28 mm")
        self.key(ENTER)
        self.assertEqual(t.preview_q.values["Across"], (28, "length"))
        self.assertEqual(t.dims.boxes["D1"][1].property("dimensionKind"), "length")
        edit = t.dims.boxes["D1"][1]
        self.edit(edit, "Across = 30 mm")
        self.assertEqual(edit.text(), "Across = 30 mm")
        self.assertAlmostEqual(t.solved[0]["width"], 28)
        self.assertEqual(t.preview_q.values["Across"], (28, "length"))
        self.key(ESC)
        self.assertAlmostEqual(t.solved[0]["width"], 28)
        self.key(Qt.Key.Key_D)
        self.pick(0, 6)
        self.type("Across = 14 mm")
        self.key(ENTER)
        self.assertIn("already exists", t.feedback.text())
        self.assertEqual(len(t.dimensions), 1)
        self.key(ESC)
        self.assertEqual(t.preview_q.values, {"Across": (28, "length")})
        rules = t.rules
        self.click(rules.show_rules)
        self.click(rules.new)
        rules.kind.setCurrentIndex(rules.kind.findData("height"))
        rules.inputs[0].setCurrentIndex(rules.inputs[0].findData("1"))
        self.edit(rules.value, "High = Across / 2")
        self.click(rules.add)
        uid = self.commit(t)
        self.assertEqual(d.meta["parameters"]["High"], ["length", "Across / 2"])
        d.parameter("Across", "length", "2 in")
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.YLength, 25.4)

    def test_live_stage_history_invalid_back_escape_and_tool_switch(self):
        t = self.start("line")
        self.key(TAB)
        self.type("StartX = 5 mm")
        self.key(TAB)
        self.type("=StartX")
        self.key(ENTER)
        self.assertEqual(t.clicks, [(5, 5)])
        self.type("Run = StartX * 4")
        self.key(TAB)
        self.type("Lean = 10 mm")
        self.key(ENTER)
        self.assertIn("angle", t.feedback.text())
        self.assertFalse(t.elements)
        self.key(ESC)
        self.click(t.back)
        self.assertEqual(t.live.locked()["x"], "StartX = 5 mm")
        t.tool("circle")
        self.assertEqual(t.live.history, [])
        self.pick(0, 0)
        self.type("Size=StartX")
        self.key(ENTER)
        self.assertIn("Unknown parameter", t.feedback.text())
        self.key(ESC)
        self.type("Dome=20 mm")
        self.key(ENTER)
        self.assertEqual(t.preview_q.values, {"Dome": (20, "length")})
        t.tool("line")
        self.pick(15, 0)
        self.type("Reach=Dome")
        self.key(TAB)
        self.type("Incline=30 deg")
        self.key(ENTER)
        self.assertAlmostEqual(t.rules.local()[1]["y2"], 10)
        self.assertEqual(t.dims.boxes["D3"][1].property("dimensionKind"), "angle")
        self.commit(t)
        self.assertEqual(set(self.d.meta["parameters"]), {"Dome", "Reach", "Incline"})

    def test_angles_crossing_zero_and_scalar_polygon_count(self):
        d = self.d
        t = self.start("arc")
        t.method.setCurrentIndex(t.method.findData("center"))
        self.pick(0, 0)
        self.type("ArcR = 10 mm")
        self.key(TAB)
        self.type("Begin = 350 deg")
        self.key(ENTER)
        self.type("Stop = 30 deg")
        self.key(ENTER)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.rules.local()[0]["start"], -pi / 18)
        self.assertAlmostEqual(
            t.change.model.parts[d.target].shapes[t.change.uid].Length, 10 * pi * 40 / 180
        )
        t.tool("polygon")
        t.set_element("polygon", x=40, y=20, sides="Faces = 5", radius="=ArcR/2", rotation="Stop")
        self.assertEqual(t.preview_q.values["Faces"], (5, None))
        uid = self.commit(t)
        arc, polygon = d.design[d.target]["features"][0]["args"]["elements"]
        self.assertNotIn("_turns", arc)
        self.assertEqual(polygon["sides"], "Faces")
        self.assertEqual(polygon["radius"], "ArcR/2")
        self.assertEqual(len(d.active.shapes[uid].Edges), 6)
        d.parameter("Faces", "scalar", 6)
        self.assertEqual(len(d.active.shapes[uid].Edges), 7)

    def test_invalid_declaration_and_forward_reference_do_not_commit(self):
        d = self.d
        t = self.start("sketch")
        t.set_element("rectangle", width="A = B * 2", height="B = A / 4")
        self.assertIn("Circular", t.feedback.text())
        for wrong in (
            "A = 2",
            "pi = 4",
            "bad name = 3",
            "2N = 4",
            "B = 2 deg",
            "B =",
            "for = 2",
            "mm = 1",
        ):
            t.set_value("height", wrong)
            self.assertFalse(t.ok.isEnabled(), wrong)
            self.assertFalse(d.meta["parameters"])
        t.set_value("height", "B = 0.5 in")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertAlmostEqual(t.rules.local()[0]["width"], 25.4)
        self.click(t.cancel)
        self.assertEqual(self.d.depth, 0)
        self.assertFalse(d.meta["parameters"])

    def test_first_point_lock_blocks_finish_and_escape_releases_the_name(self):
        t = self.start("circle")
        self.pick(0, 0)
        self.pick(10, 0)
        t.tool("line")
        self.v.setFocus()
        self.key(TAB)
        self.type("Unplaced = 10 mm")
        self.assertFalse(t.ok.isEnabled())
        self.assertFalse(t.apply.isEnabled())
        t.apply_now(True)
        self.assertIs(self.w.editor, t)
        self.key(ESC)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.commit(t)
        self.assertFalse(self.d.meta["parameters"])

    def test_shared_menu_names_and_linked_pattern_follow_first_pick(self):
        t = self.start("rectangle")
        self.pick(1, 1)
        self.pick(12, 8, True)
        self.type("Side = 10 mm")
        self.key(TAB)
        self.type("Rise = ")
        self.assertIn("Side", t.live.quantities(1).values)
        self.type("Side / 2")
        self.key(ENTER)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        modify = t.modify
        self.click(modify.show_tools)
        modify.command.setCurrentIndex(modify.command.findData("linear"))
        modify.fields["dx"].setText("Step = Side * 2")
        modify.fields["count"].setText("Repeat = 2")
        self.click(modify.apply)
        self.assertEqual(t.elements[-1]["type"], "pattern")
        self.assertEqual(t.preview_q.values["Step"], (20, "length"))
        uid = self.commit(t)
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.XLength, 50)
        self.d.parameter("Side", "length", 15)
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.XLength, 75)
        self.d.parameter("Repeat", "scalar", 3)
        self.assertEqual(len(self.d.active.shapes[uid].Edges), 16)

    def test_nested_revolve_forward_reference_and_parent_parameter_duplicate(self):
        d = self.d
        parent = self.start("revolve")
        parent.set_value("axis", "ABS.Z")
        parent.set_value("end", "Turn = Tilt * 2")
        self.click(parent.begin_section)
        t = self.w.editor
        t.set_value("plane", "ABS.ZX")
        t.set_element("rectangle", x=0, y=5, width="Run = 4 mm", height="Turn = 5 mm")
        self.assertFalse(t.ok.isEnabled())
        self.assertIn("already exists", t.feedback.text())
        t.set_value("height", "=Run")
        t.tool("line")
        t.set_element("line", x=0, y=0, x2=10, y2=10, construction=True)
        t.dimensions.append(dict(type="angle", refs=["2"], value="Tilt = 45 deg"))
        t.rules.changed("D1")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.click(t.ok)
        uid = self.commit(parent)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, pi * (9**2 - 5**2), places=5)
        d.parameter("Tilt", "angle", 90)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 2 * pi * (9**2 - 5**2), places=5)
