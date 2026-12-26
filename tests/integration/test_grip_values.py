"""T00 / M002 / A019 · numerical grip input is local to a preview."""

import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from ui.window import Window


class GripValues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.view = self.w.view
        self.w.show()
        self.pump()

    def tearDown(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def pump(self):
        self.app.processEvents()
        self.view.grab()
        self.app.processEvents()

    def click_grip(self, key):
        self.pump()
        entry = self.w.editor
        self.assertIsNotNone(self.view.triad, entry.feedback.text())
        pos = self.view.triad.grips[key].toPoint()
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=pos)
        self.pump()
        box = entry.placement.entry
        self.assertTrue(box.isVisible())
        self.assertTrue(self.view.rect().contains(box.geometry()), box.geometry())
        self.assertEqual(entry.placement.current, key)
        return box

    def type(self, widget, text):
        widget.selectAll()
        QTest.keyClicks(widget, text)
        self.pump()

    def key(self, entry, key):
        QTest.keyClick(entry, key)
        self.pump()

    def accept(self):
        panel = self.w.editor
        self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
        uid = panel.change.uid
        panel.ok.click()
        self.pump()
        self.assertIsNone(self.w.editor)
        return uid

    def test_origin_tab_rotate_and_step_back(self):
        w, d = self.w, self.d
        w.command("csys")
        panel = w.editor
        box = self.click_grip("origin")
        self.type(box.fields[0], "Spacing = 1 in")
        self.key(box.fields[0], Qt.Key.Key_Tab)
        self.type(box.fields[1], "Spacing / 2")
        self.type(box.fields[2], "5 mm")
        self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
        self.assertFalse(box.geometry().contains(self.view.triad.grips["origin"].toPoint()))
        origin = (25.4, 12.7, 5)
        self.assertLess(math.dist(panel.change.result.frames[panel.change.uid].o, origin), 1e-9)
        self.key(box.fields[2], Qt.Key.Key_Return)
        self.assertTrue(box.isHidden())
        self.assertIs(w.editor, panel)
        self.assertEqual(d.depth, 0)
        self.assertEqual(d.meta["parameters"], {})
        box = self.click_grip("Z")
        self.type(box.fields[0], "Spacing = 2 mm")
        self.assertFalse(panel.ok.isEnabled())
        self.key(box.fields[0], Qt.Key.Key_Return)
        self.assertTrue(box.isVisible())
        self.key(box.fields[0], Qt.Key.Key_Escape)
        self.assertTrue(box.isHidden())
        self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
        box = self.click_grip("rZ")
        self.type(box.fields[0], "Turn = 90 deg")
        self.assertIn("90", panel.placement.edits[0].text())
        box.accept.click()
        self.pump()
        uid = self.accept()
        self.assertEqual(d.depth, 1)
        self.assertLess(math.dist(d.ref(uid).o, origin), 1e-9)
        self.assertLess(math.dist(d.ref(uid).x, (0, 1, 0)), 1e-9)
        self.assertEqual(d.meta["parameters"]["Turn"], ["angle", "90 deg"])
        d.parameter("Spacing", "length", "2 in")
        self.assertAlmostEqual(d.ref(uid).o[1], 25.4)
        w.command("undo")
        w.command("undo")
        self.assertFalse(d.nodes)
        self.assertEqual(d.meta["parameters"], {})

    def test_manual_csys_named_values_plane_pitch_and_angle(self):
        w, d = self.w, self.d
        w.command("csys")
        panel = w.editor
        panel.placement.automatic.setChecked(False)
        panel.fields["offset"][0].setText("Rise = 10 mm")
        panel.fields["offset"][1].setText("2 * Rise")
        panel.fields["angles"][2].setText("Spin = 90 deg")
        self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
        self.assertIsNotNone(self.view.handle)
        uid = self.accept()
        self.assertLess(math.dist(d.ref(uid).o, (10, 20, 0)), 1e-9)
        w.select(uid + ".XY")
        w.command("offsetplane")
        plane = w.editor
        plane.fields["distance"].setText("Pitch = Rise / 2")
        plane.fields["count"].setText("3")
        self.assertTrue(plane.ok.isEnabled(), plane.feedback.text())
        plane.handle_input = plane.fields["distance"]
        plane.bind_handle()
        plane.adjust(8)
        self.assertEqual(plane.fields["distance"].text(), "Pitch = 8")
        first = self.accept()
        self.assertAlmostEqual(d.ref(first).o[2], 8)
        self.assertEqual(sorted(round(d.ref(k).o[2]) for k in d.nodes), [0, 8, 16, 24])
        w.select(first)
        w.command("angled")
        panel = w.editor
        axis = panel.fields["axis"]
        axis.setCurrentIndex(axis.findData(uid + ".X"))
        panel.fields["angle"].setText("Tilt = Spin / 2")
        a = self.accept()
        self.assertAlmostEqual(abs(d.ref(a).z[2]), math.sqrt(0.5))
        d.parameter("Spin", "angle", "60 deg")
        self.assertAlmostEqual(abs(d.ref(a).z[2]), math.sqrt(0.75))

    def test_geometry_datum_saved_grip_history_and_reedit(self):
        w, d = self.w, self.d
        block = d.create("block", "Stock", length=60, width=40, height=10)
        w.sync()
        self.view.fit()
        top = next(
            i for i, f in enumerate(d.active.shapes[block].Faces, 1) if f.normalAt(0, 0).z > 0.99
        )
        w.select(block + ":Face" + str(top))
        w.command("csys")
        panel = w.editor
        self.assertEqual(panel.kind, "geometry_csys")
        panel.set_value("offset", "Gap = 4 mm")
        box = self.click_grip("Z")
        self.type(box.fields[0], "Lift = Gap / 2")
        uid = self.accept()
        self.assertAlmostEqual(d.ref(uid).o[2], 16)
        with TemporaryDirectory() as td:
            path = Path(td) / "OnFace.FCStd"
            d.save(path)
            w.replace(Document.open(path))
            d = w.doc
            w.select(uid)
            w.command("edit")
            panel = w.editor
            self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
            self.assertEqual(panel.placement.motions()[0]["distance"], "Lift")
            panel.set_value("offset", "2 * Gap")
            self.assertAlmostEqual(panel.change.model.parts[d.target].frames[uid].o[2], 20)
            panel.ok.click()
            d.revise(block, height=15)
            self.assertAlmostEqual(d.ref(uid).o[2], 25)
            d.undo()
            d.undo()
            self.assertAlmostEqual(d.ref(uid).o[2], 16)

    def test_component_grip_cancel_and_entry_cleanup(self):
        from tests.assembly_review.test_review import boxes

        d, w = self.d, self.w
        _, moving, _ = boxes(d)
        w.sync()
        self.view.fit()
        w.select(moving)
        before = d.state(), d.depth
        w.command("move_component")
        entry = self.click_grip("Y")
        self.type(entry.fields[0], "1 in")
        self.assertAlmostEqual(w.editor.change.model.world[moving].o[1], 25.4)
        self.assertEqual((d.state(), d.depth), before)
        self.key(entry.fields[0], Qt.Key.Key_Return)
        w.cancel()
        self.pump()
        self.assertEqual((d.state(), d.depth), before)
        self.assertFalse(
            any(i.isVisible() for i in self.view.findChildren(type(entry), "gripEntry"))
        )
