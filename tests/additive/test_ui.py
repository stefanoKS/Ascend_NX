"""Exercise the actual shared Modeling window and offscreen Qt controls."""

from math import pi
import unittest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from core.frames import Frame, ZERO
from assembly.actions import move
from ui.window import Window
from .test_build import pair


class Panels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.resize(1440, 900)
        self.w.show()
        self.d = self.w.doc
        self.app.processEvents()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def start(self, kind, sel=""):
        self.w.sync()
        self.w.select(sel)
        self.w.command(kind)
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        return self.w.editor

    def test_feature_first_pick_reedit_and_print_frame_default(self):
        d = self.d
        f = d.create("block", "Stock", length=30, width=20, height=5)
        p = self.start("print_csys")
        p.set_value("method", "Bed face")
        right = next(
            i for i, face in enumerate(d.active.shapes[f].Faces, 1) if face.normalAt(0, 0).x > 0.99
        )
        self.w.select(f + ":Face" + str(right))
        self.assertEqual(p.value("face"), "Right")
        uid = p.change.uid
        self.click(p.ok)
        self.assertAlmostEqual(d.active.frames[uid].z[0], -1)
        p = self.start("edit", uid)
        self.assertEqual(p.uid, uid)
        self.assertEqual(p.value("face"), "Right")
        p.set_value("method", "Minimum height")
        self.click(p.ok)
        self.assertAlmostEqual(d.active.frames[uid].z[2], 1)
        p = self.start("build_setup")
        self.assertEqual(p.value("frame"), uid)
        p.set_value("height", "4 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("volume", p.feedback.text())
        p.set_value("height", "20 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        edit = p.dims.boxes["z"][1]
        edit.setFocus()
        edit.selectAll()
        QTest.keyClicks(edit, "Raise = 5 mm")
        self.app.processEvents()
        self.assertEqual(p.value("z"), "Raise = 5 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertNotIn("Raise", d.meta["parameters"])
        self.click(p.ok)
        self.assertEqual(d.design["root"]["build_tray"]["z"], "Raise")
        self.assertAlmostEqual(d.model.trays["root"].height, 10)
        d.undo()
        self.assertNotIn("Raise", d.meta["parameters"])
        self.assertNotIn("build_tray", d.design["root"])

    def test_support_preview_selection_cancel_clear_and_remove(self):
        d = self.d
        stock = d.create("block", "Stock", length=30, width=20, height=5)
        bottom = next(
            i
            for i, face in enumerate(d.active.shapes[stock].Faces, 1)
            if face.normalAt(0, 0).z < -0.99
        )
        before = d.state(), d.depth
        p = self.start("build_support")
        self.assertEqual(p.regions.count(), 1)
        self.w.select(stock + ":Face" + str(bottom))
        self.assertEqual(p.selected, [("", stock, "Bottom")])
        self.assertIn("BuildSupport0", self.w.scene_ids)
        self.assertAlmostEqual(p.change.model.trays["root"].volume, 24 * pi)
        self.w.select("BuildSupport0:Face1")
        self.assertEqual(p.selected, [])
        self.click(p.all_faces)
        self.assertIn("BuildSupport0", self.w.scene_ids)
        self.click(p.cancel)
        self.assertNotIn("BuildSupport0", self.w.scene_ids)
        self.assertEqual((d.state(), d.depth), before)
        p = self.start("build_support")
        self.click(p.all_faces)
        p.set_value("style", "Block")
        self.click(p.apply)
        self.assertAlmostEqual(d.model.trays["root"].volume, 2400)
        self.assertEqual(d.depth, before[1] + 1)
        self.click(p.ok)
        self.assertEqual(d.depth, before[1] + 1)
        p = self.start("build_setup")
        self.assertEqual(len(p.selected), 1)
        self.click(p.clear_faces)
        self.click(p.ok)
        self.assertFalse(d.model.trays["root"].supports)
        p = self.start("build_setup")
        p.set_value("remove", True)
        self.click(p.ok)
        self.assertNotIn("build_tray", d.design["root"])
        d.undo()
        self.assertIn("build_tray", d.design["root"])

    def test_group_pick_repair_and_single_body(self):
        d = self.d
        a, b, f, frame = pair(d)
        p = self.start("build_support")
        self.assertTrue(p.set_value("frame", a + "@" + frame))
        self.assertEqual(p.regions.count(), 2)
        bottom = next(
            i
            for i, face in enumerate(d.model.at(b).shapes[f].Faces, 1)
            if face.normalAt(0, 0).z < -0.99
        )
        self.w.select(b + "@" + f + ":Face" + str(bottom))
        self.assertEqual(p.selected, [(b, f, "Bottom")])
        self.click(p.ok)
        d.commit(move(d, b, Frame((45, 0, 10)).offset(ZERO, (0, pi, 0))))
        p = self.start("build_support")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("face", p.feedback.text())
        self.click(p.clear_faces)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.set_value("scope", "Body")
        p.set_value("source", a + "@" + f)
        self.click(p.all_faces)
        self.click(p.ok)
        self.assertEqual(set(d.model.trays["root"].supports), {(a, f, "Bottom")})
