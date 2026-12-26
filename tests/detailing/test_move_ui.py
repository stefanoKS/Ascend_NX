"""M073 through the main window, live triad, input fields and the timeline."""

from pathlib import Path
from tempfile import TemporaryDirectory
import math
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import organize
from core.design import index
from ui.window import Window


class MoveObject(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        w = self.w = Window()
        self.d = d = w.doc
        self.v = w.view
        self.a = d.add("csys", "First", offset=[-22, 0, 8])
        self.b = d.add("csys", "Second", offset=[20, 0, 8], angles=[0, 0, 90])
        self.stock = d.create("block", "Shoulder", x=-5, y=-3, z=0, length=10, width=6, height=4)
        self.other = d.create("cylinder", "Hub", x=18, height=6, diameter=5)
        w.sync()
        w.resize(1420, 890)
        w.show()
        self.v.fit()
        self.pump()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def pump(self):
        self.app.processEvents()
        self.v.grab()
        self.app.processEvents()

    def grip(self, key, text):
        self.pump()
        v = self.v
        panel = self.w.editor
        self.assertIsNotNone(v.triad, panel.feedback.text())
        pt = v.triad.grips[key].toPoint()
        QTest.mouseClick(v, Qt.LeftButton, pos=pt)
        self.pump()
        entry = panel.placement.entry
        self.assertTrue(entry.isVisible())
        field = entry.fields[0]
        field.selectAll()
        QTest.keyClicks(field, text)
        self.pump()
        QTest.keyClick(field, Qt.Key_Return)
        self.pump()
        self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
        self.assertFalse(entry.isVisible())

    def test_zero_copy_then_grip_entry_turn_move_and_reload(self):
        w, d = self.w, self.d
        w.select(self.stock)
        w.search("copy object")
        p = w.editor
        self.assertEqual(p.kind, "move_body")
        self.assertEqual(p.value("target"), self.stock)
        self.assertTrue(p.value("copy"))
        self.assertFalse(p.ok.isEnabled())
        before = d.state()
        self.grip("rZ", "Swivel = 90 deg")
        self.grip("X", "Travel = 1 in")
        self.assertEqual(before, d.state())
        self.assertEqual(d.meta["parameters"], {})
        shape = p.change.model.parts[d.target].shapes[p.change.uid]
        self.assertLess(math.dist(tuple(shape.CenterOfMass), (0, 25.4, 2)), 1e-6)
        self.assertAlmostEqual(shape.optimalBoundingBox(False).XLength, 6, 6)
        uid = p.change.uid
        p.ok.click()
        self.assertIsNone(self.v.triad)
        self.assertEqual(set(d.active.outputs), {self.stock, self.other, uid})
        self.assertEqual(set(d.meta["parameters"]), {"Swivel", "Travel"})
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Copies.FCStd"
            d.save(path)
            other = type(d).open(path)
            self.addCleanup(other.close)
            self.assertEqual(other.state(), d.state())
        w.select(uid)
        w.command("edit")
        q = w.editor
        self.assertEqual(len(q.placement.history), 2)
        q.placement.back.click()
        self.assertAlmostEqual(q.change.model.parts[d.target].shapes[uid].CenterOfMass.y, 0)
        q.cancel.click()
        self.assertAlmostEqual(d.active.shapes[uid].CenterOfMass.y, 25.4)
        w.command("undo")
        self.assertEqual(d.state(), before)

    def test_group_collect_copy_divisions_trace_and_apply(self):
        d, w = self.d, self.w
        group = d.commit(organize.group(d, "Unit", [self.stock, self.other]))
        w.sync()
        w.select(group)
        before = d.state()
        w.command("move_body")
        p = w.editor
        self.assertEqual({p.value("target"), *p.value("targets")}, {self.stock, self.other})
        p.set_value("method", "Distance")
        p.set_value("axis", "ABS.Y")
        p.set_value("distance", "Shift = 60 mm")
        p.set_value("copy", True)
        p.set_value("count", "Copies = 3")
        p.set_value("distribution", "Divide span")
        p.show_path.click()
        self.pump()
        self.assertEqual(len(self.v.motion_trace.points), 4)
        self.assertTrue(p.apply.isEnabled(), p.feedback.text())
        fid = p.change.uid
        self.assertEqual(len(p.change.model.parts[d.target].shapes[fid].Solids), 6)
        self.assertIn("distance", p.dimensions.boxes)
        self.assertIn("count", p.dimensions.boxes)
        self.assertEqual(before, d.state())
        p.apply.click()
        self.pump()
        self.assertIsNot(p, w.editor)
        self.assertEqual(w.editor.value("target"), fid)
        self.assertIsNone(self.v.motion_trace)
        solids = d.active.shapes[fid].Solids
        self.assertEqual([round(s.CenterOfMass.y) for s in solids], [20, 20, 40, 40, 60, 60])
        w.cancel()
        w.command("undo")
        self.assertEqual(d.state(), before)

    def test_references_inactive_fields_and_frozen_preview(self):
        d, w = self.d, self.w
        w.select(self.stock)
        w.command("move_body")
        p = w.editor
        p.set_value("rz", "Unused = 60 deg")
        p.set_value("method", "Point to point")
        self.assertFalse(p.ok.isEnabled())
        p.active = "start_ref"
        p.take(self.a + ".O")
        p.take(self.b + ".O")
        p.set_value("associative", False)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = p.change.uid
        p.ok.click()
        self.assertNotIn("Unused", d.meta["parameters"])
        self.assertEqual(index(d.design[d.target]["features"])[uid]["args"]["method"], "Fixed")
        d.edit(self.a, offset=[-4, 0, 10])
        self.assertAlmostEqual(d.active.shapes[uid].CenterOfMass.x, 42)
        w.sync()
        w.select(uid)
        w.command("edit")
        self.assertEqual(w.editor.value("method"), "Fixed")
        self.assertTrue(w.editor.ok.isEnabled(), w.editor.feedback.text())
        w.cancel()

    def test_legacy_orientation_and_invalid_motion_do_not_mutate(self):
        d, w = self.d, self.w
        fid = d.create(
            "move_body", "Prior", target=self.stock, frame=self.a, destination=self.b, x=2, ry=90
        )
        before = d.state()
        w.sync()
        w.select(fid)
        w.command("edit")
        p = w.editor
        self.assertEqual(p.value("method"), "CSYS to CSYS")
        c = p.change.model.parts[d.target].shapes[fid]
        self.assertAlmostEqual(c.common(d.active.shapes[fid]).Volume, 240, 5)
        p.set_value("method", "Angle")
        p.set_value("angle", "Wrong = 1 in")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("angle", "Turn = 45 deg")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIsNotNone(self.v.handle)
        self.assertIn("angle", p.dimensions.boxes)
        self.assertIsNone(self.v.triad)
        w.cancel()
        self.assertEqual(before, d.state())

    def test_open_index_example_edit_in_place_cancel_and_change_pitch(self):
        w = self.w
        self.d.saved = self.d.state()
        w.command("index_set")
        d = self.d = w.doc
        self.pump()
        self.assertFalse(d.dirty)
        self.assertEqual(d.depth, 0)
        self.assertEqual(set(d.meta["parameters"]), {"Station", "Twist"})
        uid = next(
            k for k, x in index(d.design[d.target]["features"]).items() if x["op"] == "move_body"
        )
        w.select(uid)
        w.command("edit")
        p = w.editor
        self.assertEqual(p.value("method"), "Distance and angle")
        self.assertEqual(p.value("distance"), "Station")
        self.assertEqual(p.value("angle"), "Twist")
        self.assertEqual(len(p.value("targets")), 2)
        p.set_value("count", 3)
        self.assertEqual(len(p.change.model.parts[d.target].shapes[uid].Solids), 3)
        w.cancel()
        self.assertEqual(len(d.active.shapes[uid].Solids), 2)
        d.parameter("Station", "length", "100 mm")
        xs = sorted(s.CenterOfMass.x for s in d.active.shapes[uid].Solids)
        for x, goal in zip(xs, [100, 200], strict=True):
            self.assertAlmostEqual(x, goal)
        d.undo()
        self.assertFalse(d.dirty)
