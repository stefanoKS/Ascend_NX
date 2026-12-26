"""Offscreen Qt controls, live callouts and non-mutating ply inspection."""

import unittest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from composites.layup import starter
from ui.window import Window


class LayupUI(unittest.TestCase):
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

    def start(self, kind, selection):
        self.w.sync()
        self.w.select(selection)
        self.w.command(kind)
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        return self.w.editor

    def test_rows_and_callout_atomic_commit_edit_cancel(self):
        d = self.d
        base = d.create("block", "Form", length=30, width=18, height=5)
        before = d.state(), d.depth
        p = self.start("laminate", base)
        self.assertEqual(len(p.report["plies"]), 4)
        self.click(p.add_button)
        self.assertEqual(len(p.plies), 5)
        p.set_value("material", "Woven")
        self.click(p.down)
        self.assertEqual(p.plies[2]["material"], "Woven")
        self.click(p.up)
        self.click(p.delete_button)
        self.assertEqual(len(p.plies), 4)
        p.set_value("check_symmetry", True)
        self.assertFalse(p.ok.isEnabled())
        p.set_value("mirror", True)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.ply_list.setCurrentRow(0)
        edit = p.dims.boxes["thickness"][1]
        edit.setFocus()
        edit.selectAll()
        QTest.keyClicks(edit, "Tape = 0.4 mm")
        self.app.processEvents()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual((d.state(), d.depth), before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertAlmostEqual(d.active.laminates[uid]["thickness"], 2.3)
        self.assertIn("Tape", d.meta["parameters"])
        saved = d.state(), d.depth
        p = self.start("edit", uid)
        self.assertEqual(p.kind, "laminate")
        self.assertEqual(p.value("thickness"), "Tape")
        p.set_value("height", "2 mm")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), saved)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)

    def test_cylinder_preselection_limits_and_schedule_edit(self):
        d = self.d
        uid = d.create("cylinder", "Mandrel", diameter=16, height=28)
        import Part

        i = next(
            i
            for i, face in enumerate(d.active.shapes[uid].Faces, 1)
            if isinstance(face.Surface, Part.Cylinder)
        )
        p = self.start("laminate", uid + ":Face" + str(i))
        self.assertEqual(p.value("face"), "Unique Cylinder")
        p.set_value("sector", True)
        p.set_value("sweep_angle", "120 deg")
        p.set_value("rotation", 15)
        p.set_value("reveal", True)
        p.ply_list.setCurrentRow(2)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.value("angle"), "-45")
        layup = p.change.uid
        self.click(p.ok)
        saved = d.state(), d.depth
        p = self.start("ply_schedule", layup)
        self.assertEqual(p.value("layup"), layup)
        self.assertEqual(p.ply_list.count(), 4)
        p.ply_list.setCurrentRow(2)
        self.assertIn("Cylinder", p.details.text())
        self.assertIn("ply 3", p.details.text())
        p.set_value("guides", False)
        self.click(p.edit_button)
        self.assertEqual((d.state(), d.depth), saved)
        p = self.w.editor
        self.assertEqual(p.uid, layup)
        self.assertEqual(p.value("sweep_angle"), "120 deg")
        self.assertEqual(p.value("rotation"), "15")
        p.set_value("sweep_angle", 60)
        self.click(p.ok)
        self.assertEqual(d.depth, saved[1] + 1)
        self.assertAlmostEqual(
            d.active.laminates[layup]["volume"], 28 * 17 * 3.141592653589793 / 6, 5
        )

    def test_pick_from_view_and_keep_form(self):
        d = self.d
        base = d.create("block", "Tool", length=30, width=18, height=4)
        face = next(
            i for i, f in enumerate(d.active.shapes[base].Faces, 1) if f.normalAt(0, 0).x > 0.99
        )
        p = self.start("laminate", base)
        p.arm()
        self.w.select(base + ":Face" + str(face))
        self.assertEqual(p.value("face"), "Right")
        p.set_value("keep_original", True)
        p.set_value("axis", "ABS.Y")
        self.click(p.apply)
        self.assertIn(base, d.active.outputs)
        self.assertEqual(len(d.active.laminates), 1)
        self.click(p.ok)
        self.assertEqual(len(d.active.laminates), 1)

    def test_schedule_chooses_preselected_laminate(self):
        d = self.d
        base = d.create("block", "Tool", length=20, width=18, height=3)
        a = d.create("laminate", "Skin 1", target=base, face="Top", plies=starter())
        b = d.create("laminate", "Skin 2", target=base, face="Bottom", plies=starter()[:2])
        p = self.start("ply_schedule", b)
        self.assertEqual(p.ply_list.count(), 2)
        self.assertTrue(p.set_value("layup", a))
        self.assertEqual(p.ply_list.count(), 4)
        self.click(p.cancel)
        self.assertEqual(set(d.active.laminates), {a, b})
