"""Real task controls for station edits, collected features and direct details."""

from math import pi
import unittest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import index
from direct.seeds import face_options
from ui.window import Window


class PatternUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.show()
        self.d = self.w.doc
        self.app.processEvents()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def task(self, command, uid, **fields):
        self.w.sync()
        self.w.select(uid)
        self.w.command(command)
        self.app.processEvents()
        p = self.w.editor
        self.assertTrue(p, self.w.prompt.text())
        for k, v in fields.items():
            self.assertTrue(p.set_value(k, v), k)
        return p

    def commit(self, p):
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def test_parameter_controls_station_adjustments_and_named_edit(self):
        d = self.d
        b = d.create("block", "Seed", x=8, y=-1, z=0, length=4, width=2, height=2)
        before = d.state(), d.depth
        p = self.task("body_pattern", b, count=4, layout="Circular", axis="ABS.Z", spacing="Fill")
        p.name.setText("Rotor pads")
        self.click(p.toggle_station)
        self.assertEqual(p.value("skip"), "2")
        self.assertEqual(p.toggle_station.text(), "Restore")
        self.assertNotIn("pitch", self.w.view.dimensions.segments)
        p.station_number.setValue(3)
        self.click(p.edit_station)
        self.assertEqual(p.value("overrides"), [["3", "0", "0", "0", "0"]])
        p.fields["overrides"].setPlainText("3, -2 mm, 0, 1, 15 deg")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual((d.state(), d.depth), before)
        uid = self.commit(p)
        self.assertEqual(len(d.active.shapes[uid].Solids), 3)
        self.assertEqual(index(d.design[d.target]["features"])[uid]["name"], "Rotor pads")
        e = self.task("edit", uid)
        self.assertEqual(e.value("spacing"), "Fill")
        self.assertEqual(e.value("skip"), "2")
        self.assertEqual(e.value("overrides")[0][-1], "15 deg")
        self.click(e.toggle_station)
        self.assertEqual(len(e.change.model.parts[d.target].shapes[uid].Solids), 4)
        self.click(e.cancel)
        self.assertEqual(len(d.active.shapes[uid].Solids), 3)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth), before)

    def test_grouped_feature_and_direct_face_pattern(self):
        d = self.d
        plate = d.create("block", "Plate", x=-40, y=-40, length=80, width=80, height=10)
        a = d.create("hole", "First", target=plate, x=-20, y=-8, diameter=4)
        b = d.create("hole", "Second", target=a, x=-20, y=8, diameter=4)
        p = self.task("pattern", b, count=3, spacing="Span", span="40 mm")
        self.assertEqual(p.value("base"), a)
        self.click(p.pick_extra)
        self.w.select(a)
        self.assertEqual(p.value("targets"), [a])
        self.assertIn("span", self.w.view.dimensions.segments)
        uid = self.commit(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 64000 - 240 * pi)
        self.w.command("undo")
        keys = [key for key, _ in face_options(d.active.shapes[b], "pattern_face")]
        f = self.task("pattern_face", b, face=keys, count=3, pitch=20, skip="2")
        self.assertTrue(f.change, f.feedback.text())
        uid = self.commit(f)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 64000 - 160 * pi)
        self.w.command("undo")
        m = self.task("mirror_face", b, face=keys, plane="ABS.YZ")
        uid = self.commit(m)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 64000 - 160 * pi)

    def test_along_curve_and_mixed_geometry(self):
        d = self.d
        b = d.create("block", "Pad", x=8, y=-1, z=0, length=4, width=2, height=2)
        line = d.create("curve_line", "Guide mark", x=10, y=0, z=0, x2=10, y2=5, z2=0)
        arc = d.create("curve_arc", "Motion", radius=10, start=0, end=90)
        p = self.task(
            "geometry_pattern",
            b,
            targets=[b, line],
            count=3,
            layout="Along Curve",
            path=arc,
            axis="ABS.Z",
            spacing="Fill",
        )
        self.assertFalse(p.form.isRowVisible(p.fields["pitch"]))
        self.assertTrue(p.form.isRowVisible(p.fields["path"]))
        uid = self.commit(p)
        self.assertEqual(len(d.active.shapes[uid].Solids), 3)
        self.assertIn(arc, d.active.outputs)
        e = self.task("edit", uid)
        self.assertEqual(e.value("targets"), [b, line])
        self.assertEqual(e.value("path"), arc)
        e.set_value("spacing", "Pitch")
        e.set_value("pitch", 100)
        self.assertFalse(e.ok.isEnabled())
