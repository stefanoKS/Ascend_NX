"""Mouse picking, inferred faces, manipulator edits and atomic preview controls."""

from math import pi
import unittest
from FreeCAD import Vector
import Part
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.cad_values import bounds
from core.design import packed_shape
from core.frames import ABS, along
from direct.seeds import face_options
from ui.window import Window
from .test_faces import plate, openings


class EditUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.resize(1440, 900)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def stock(self, shape):
        return self.d.create("imported", "Stock " + str(self.d.depth), brep=packed_shape(shape))

    def start(self, kind, target, **fields):
        w = self.w
        w.sync()
        w.select(target)
        w.command(kind)
        self.app.processEvents()
        p = w.editor
        self.assertIsNotNone(p, w.prompt.text())
        for key, value in fields.items():
            self.assertTrue(p.set_value(key, value), key)
        self.app.processEvents()
        return p

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.LeftButton)
        self.app.processEvents()

    def ok(self, p):
        self.assertIsNotNone(p.change, p.feedback.text())
        result = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return result

    def hit(self, point):
        v = self.w.view
        QTest.mouseClick(v, Qt.LeftButton, pos=v.project(point).toPoint())
        self.app.processEvents()
        menu = getattr(self.w, "popup", None)
        if menu and menu.isVisible():
            first = next(a for a in menu.actions() if not a.isSeparator())
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
            self.app.processEvents()

    def test_pick_replace_default_arrow_drag_type_and_undo(self):
        b = self.stock(plate())
        p = self.start("move_face", b)
        before = self.d.state(), self.d.depth
        v = self.w.view
        v.orient(along((0, 0, 0), (1, 0, 0)))
        v.fit()
        self.app.processEvents()
        p.arm_face()
        self.hit((50, 12, 5))
        self.assertEqual(p.value("face"), ["Right"])
        v.orient(ABS)
        v.fit()
        v.repaint()
        self.app.processEvents()
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(v.handle.kind, "translate")
        point = v.handle.knob.toPoint()
        target = point + QPoint(22, 0)
        QTest.mousePress(v, Qt.LeftButton, pos=point)
        QTest.mouseMove(v, target, 20)
        QTest.mouseRelease(v, Qt.LeftButton, pos=target)
        self.app.processEvents()
        self.assertGreater(float(p.value("distance")), 2)
        v.dimensions.boxes["distance"][1].setText("Travel = 4 mm")
        self.assertEqual(p.value("distance"), "Travel = 4 mm")
        self.assertEqual((self.d.state(), self.d.depth), before)
        result = self.ok(p)
        self.assertAlmostEqual(bounds(self.d.active.shapes[result]).XMax, 54)
        e = self.start("edit", result)
        self.assertEqual(e.value("distance"), "Travel")
        self.assertEqual(e.value("face"), ["Right"])
        e.set_value("distance", -22)
        self.assertFalse(e.ok.isEnabled())
        self.click(e.cancel)
        self.w.command("undo")
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_mirror_review_and_clone_resize_delete(self):
        pid = self.stock(plate())
        seed = openings(self.d.active.shapes[pid])[0]
        before = self.d.state(), self.d.depth
        p = self.start(
            "move_face", pid, face=[seed], motion="XYZ", x=4, face_rule="Mirror", end_plane="ABS.YZ"
        )
        self.assertIn("1 related", p.feedback.text())
        QTest.mousePress(p.review_button, Qt.LeftButton)
        self.app.processEvents()
        self.assertTrue(any(item.uid.endswith(":related") for item in self.w.view.scene.items))
        QTest.mouseRelease(p.review_button, Qt.LeftButton)
        self.app.processEvents()
        self.assertFalse(any(item.uid.endswith(":related") for item in self.w.view.scene.items))
        self.assertEqual((self.d.state(), self.d.depth), before)
        self.assertTrue({"x", "y", "z"} <= self.w.view.dimensions.segments.keys())
        uid = self.ok(p)
        edit = self.start("edit", uid)
        self.assertTrue(edit.change, edit.feedback.text())
        self.assertEqual(edit.value("face_rule"), "Mirror")
        edit.set_value("end_plane", "ABS.XY")
        self.assertFalse(edit.ok.isEnabled())
        self.click(edit.cancel)
        seed = openings(self.d.active.shapes[uid])[0]
        p = self.start("resize_hole", uid, face=[seed], face_rule="Clones")
        self.w.view.dimensions.boxes["diameter"][1].setText("HoleSize = 12 mm")
        larger = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[larger].Volume, 60000 - 720 * pi)
        e = self.start("edit", larger)
        self.assertEqual(e.value("diameter"), "HoleSize")
        self.click(e.cancel)
        p = self.start(
            "delete_face", larger, face=openings(self.d.active.shapes[larger]), keep_original=True
        )
        restored = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[restored].Volume, 60000)
        self.assertEqual(set(self.d.active.outputs), {larger, restored})

    def test_tilted_normal_offset_and_pull_stop(self):
        pid = self.stock(plate())
        plane = self.d.add("plane", "Stop", mode="offset", plane="ABS.XY", distance=18)
        p = self.start(
            "move_face", pid, motion="Rotate", axis="ABS.Y", through_center=True, angle=3
        )
        self.assertEqual(self.w.view.handle.kind, "rotate")
        self.w.view.dimensions.boxes["angle"][1].setText("Tilt = 5 deg")
        uid = self.ok(p)
        edit = self.start("edit", uid)
        self.assertEqual(edit.value("angle"), "Tilt")
        self.click(edit.cancel)
        self.w.command("undo")
        p = self.start(
            "pull_face", pid, limit="Until Selected", plane=plane, distance=1, reverse=True
        )
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(self.w.view.handle.axis.o[2], 18)
        pulled = self.ok(p)
        self.assertAlmostEqual(bounds(self.d.active.shapes[pulled]).ZMax, 17)
        p = self.start("offset_region", pulled, face=["Top", "Left"], distance=3)
        result = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[result].Volume, (103 * 60 - 50 * pi) * 20)

    def test_replace_reference_and_copy_paste_to_datum(self):
        b = self.stock(plate([-20]))
        donor = self.stock(Part.makeBox(10, 10, 14))
        p = self.start("replace_face", b, replacement="Face", base=donor, face2="Top", distance=1)
        self.assertTrue(p.change, p.feedback.text())
        raised = self.ok(p)
        self.assertAlmostEqual(bounds(self.d.active.shapes[raised]).ZMax, 15)
        edit = self.start("edit", raised)
        self.assertEqual(edit.value("base"), donor)
        self.assertEqual(edit.value("replacement"), "Face")
        self.click(edit.cancel)
        wall = openings(self.d.active.shapes[raised])[0]
        p = self.start("copy_face", raised, face=[wall], motion="Rotate", axis="ABS.Z", angle=90)
        copied = self.ok(p)
        self.assertEqual(len(face_options(self.d.active.shapes[copied], "resize_hole")), 2)
        mark = self.d.add("point", "Mark", parent="ABS", xyz=(12, 6, 99))
        p = self.start(
            "paste_face", copied, face="Top", base=raised, face2=wall, position=mark, x=1
        )
        result = self.ok(p)
        self.assertFalse(self.d.active.shapes[result].isInside(Vector(13, 6, 5), 1e-6, False))
