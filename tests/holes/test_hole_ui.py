"""Continuous PartTask workflow, point selection, exact previews and history edits."""

from math import dist, pi
import unittest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from core.model import Document
from ui.window import Window
from ui.part import PartTask
from .test_holes import points


class HoleUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.stock = self.d.create("block", "Body", length=70, width=50, height=16)
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.resize(1450, 850)
        self.w.show()
        self.v = self.w.view
        self.v.orient(ABS)
        self.pump()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        self.app.processEvents()

    def click(self, widget):
        self.assertTrue(widget.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(widget, Qt.LeftButton)
        self.pump()

    def task(self, uid, op="hole"):
        self.w.select(uid)
        self.w.command(op)
        self.pump()
        task = self.w.editor
        self.assertIsInstance(task, PartTask, self.w.prompt.text())
        return task

    def accept(self, t):
        self.assertTrue(t.change, t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        return uid

    def test_three_viewport_centres_inline_diameter_and_seat_edit(self):
        w, d, v = self.w, self.d, self.v
        before = d.state(), d.depth
        t = self.task(self.stock)
        t.set_value("placement", "Locations")
        t.set_value("diameter", 4)
        self.assertFalse(t.ok.isEnabled())
        v.fit()
        self.click(t.multi_button)
        coords = [(12, 12, 16), (30, 12, 16), (48, 12, 16)]
        for c in coords:
            QTest.mouseClick(v, Qt.LeftButton, pos=v.project(c).toPoint())
            self.pump()
        self.assertEqual(len(t.value("centers")), 3)
        self.click(t.multi_button)
        self.assertFalse(t.adding_centers)
        self.assertIn("3 bores", t.feedback.text())
        self.assertNotIn("x", v.dimensions.segments)
        v.dimensions.boxes["diameter"][1].setText("5 mm")
        self.assertEqual(t.value("diameter"), "5 mm")
        self.assertEqual((d.state(), d.depth), before)
        result = self.accept(t)
        self.assertEqual(d.depth, before[1] + 1)
        for i, c in enumerate(coords, 1):
            key = result + (".Axis" if i == 1 else f".Axis{i}")
            self.assertLess(dist(c, d.active.anchors[key].o), 0.25)
        self.assertAlmostEqual(d.active.shapes[result].Volume, 56000 - 3 * pi * 2.5**2 * 16)
        t = self.task(result, "edit")
        self.assertEqual(t.value("placement"), "Locations")
        self.assertEqual(len(t.value("centers")), 3)
        t.set_value("style", "Countersink")
        t.set_value("head_diameter", 10)
        self.assertTrue(t.change)
        self.click(t.cancel)
        self.assertAlmostEqual(d.active.shapes[result].Volume, 56000 - 3 * pi * 2.5**2 * 16)
        w.command("undo")
        self.assertEqual((d.state(), d.depth), before)

    def test_point_collection_metric_control_and_drill_bottom(self):
        d = self.d
        p = d.add("point", "A", xyz=(12, 14, 0))
        q = d.add("point", "B", xyz=(40, 14, 0))
        self.w.sync()
        t = self.task(self.stock)
        t.set_value("placement", "Locations")
        self.click(t.refs_button)
        self.w.select(p)
        self.w.select(q)
        self.assertEqual(t.value("point_refs"), [p, q])
        t.set_value("fastener", "M6")
        t.set_value("fit", "Coarse")
        self.assertNotIn("diameter", self.v.dimensions.segments)
        t.set_value("advanced_hole", True)
        t.set_value("through", False)
        t.set_value("depth", 8)
        t.set_value("bottom", "Conical")
        t.set_value("tip_angle", 0)
        self.assertFalse(t.ok.isEnabled())
        t.set_value("tip_angle", 90)
        t.set_value("depth_to", "Tip")
        h = self.accept(t)
        self.assertAlmostEqual(d.active.shapes[h].Volume, 56000 - 2 * pi * 3.5**2 * (4.5 + 3.5 / 3))
        e = self.task(h, "edit")
        self.assertTrue(e.value("advanced_hole"))
        self.assertEqual(e.value("fit"), "Coarse")
        self.assertEqual(e.value("depth_to"), "Tip")
        self.assertEqual(e.value("point_refs"), [p, q])

    def test_preselected_sketch_and_threaded_feature_termination(self):
        d = self.d
        sketch, _ = points(d)
        plane = d.add("plane", "Floor", mode="offset", plane="ABS.XY", distance=6)
        d.create(
            "threaded_hole",
            "Earlier",
            target=self.stock,
            x=10,
            y=15,
            diameter=5,
            representation="Symbolic",
        )
        self.w.sync()
        t = self.task(sketch)
        self.assertEqual(t.value("placement"), "Feature")
        self.assertEqual(t.value("source"), sketch)
        self.click(t.cancel)
        prior = d.design[d.target]["features"][-1]["id"]
        e = self.task(prior, "edit")
        self.assertEqual(e.kind, "threaded_hole")
        e.set_value("placement", "Feature")
        e.set_value("source", sketch)
        e.set_value("fastener", "M6")
        e.set_value("advanced_hole", True)
        e.set_value("termination", "Until selected")
        e.set_value("end_plane", plane)
        e.set_value("thread_span", "Full wall")
        self.assertIn("pitch 1", e.feedback.text())
        result = self.accept(e)
        self.assertEqual(result, prior)
        self.assertAlmostEqual(d.active.shapes[result].Volume, 56000 - 3 * pi * 2.5**2 * 10)
        self.assertEqual(len(d.active.decorations[result].Edges), 3)
        self.assertEqual(d.active.frames[result + ".Axis3"].o, (50, 12, 16))
