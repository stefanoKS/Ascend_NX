"""M024, M108. Drive local face reconstruction by dragging and entering exact displacements."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.cad_values import center_of_mass
from core.model import Document
from direct.seeds import resolve
from . import test_face_ui as gui
from .test_faces import plate, openings


def centers(shape):
    return [tuple(center_of_mass(resolve(shape, k))) for k in openings(shape)]


class FaceHandles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = gui.EditUI.setUp
    tearDown = gui.EditUI.tearDown
    stock = gui.EditUI.stock
    start = gui.EditUI.start
    click = gui.EditUI.click
    ok = gui.EditUI.ok

    def grip(self, key, travel=0):
        v = self.w.view
        self.app.processEvents()
        v.grab()
        self.assertIsNotNone(v.triad, self.w.editor.feedback.text())
        a = v.triad.grips[key]
        self.assertTrue(v.rect().contains(a.toPoint()))
        if travel:
            b = a + v.triad.directions[key] * (v.scale * travel)
            QTest.mousePress(v, Qt.LeftButton, pos=a.toPoint())
            QTest.mouseMove(v, b.toPoint())
            QTest.mouseRelease(v, Qt.LeftButton, pos=b.toPoint())
        else:
            QTest.mouseClick(v, Qt.LeftButton, pos=a.toPoint())
        self.app.processEvents()

    def test_mirrored_drag_zero_start_typed_expression_save_edit_undo(self):
        d = self.d
        uid = self.stock(plate())
        before = (d.state(), d.depth)
        wall = openings(d.active.shapes[uid])[0]
        p = self.start(
            "move_face", uid, face=[wall], motion="XYZ", face_rule="Mirror", end_plane="ABS.YZ"
        )
        self.w.view.fit()
        self.assertIsNone(p.change)
        self.grip("X", 5)
        self.assertIsNotNone(p.change, p.feedback.text())
        self.assertAlmostEqual(float(p.value("x")), 5, delta=0.6)
        self.assertIn("1 related", p.feedback.text())
        self.grip("X")
        box = p.dimensions.boxes["x"][1]
        self.assertTrue(box.hasSelectedText())
        QTest.keyClicks(box, "Travel = 5 mm")
        self.app.processEvents()
        self.assertEqual(p.value("x"), "Travel = 5 mm")
        self.assertEqual((d.state(), d.depth), before)
        moved = self.ok(p)
        self.assertIsNone(self.w.view.triad)
        pts = centers(d.active.shapes[moved])
        self.assertEqual(len(pts), 2)
        self.assertAlmostEqual(pts[0][0], -20)
        self.assertAlmostEqual(pts[1][0], 20)
        with TemporaryDirectory() as folder:
            file = Path(folder) / "Plate.FCStd"
            d.save(file)
            fresh = Document.open(file)
            try:
                fresh.parameter("Travel", "length", "8 mm")
                self.assertAlmostEqual(centers(fresh.active.shapes[moved])[0][0], -17)
            finally:
                fresh.close()
        d.undo()
        self.assertEqual((d.state(), d.depth), before)

    def test_copy_bore_rotated_csys_and_cancel(self):
        d = self.d
        cs = d.add(
            "csys", "Quarter", mode="offset", parent="ABS", offset=(58, 45, 20), angles=(0, 0, 90)
        )
        uid = self.stock(plate([-20]))
        before = d.state(), d.depth
        wall = openings(d.active.shapes[uid])[0]
        p = self.start("copy_face", uid, face=[wall], motion="XYZ", frame=cs, x=0)
        self.w.view.fit()
        self.grip("X", 15)
        self.assertIsNotNone(p.change, p.feedback.text())
        pts = centers(p.change.model.parts[d.target].shapes[p.change.uid])
        self.assertEqual(len(pts), 2)
        self.assertAlmostEqual(max(a[1] for a in pts), 15, delta=0.5)
        self.assertTrue(all(abs(a[0] + 20) < 1e-6 for a in pts))
        p.translation.enabled.setChecked(False)
        self.assertIsNone(self.w.view.triad)
        p.translation.enabled.setChecked(True)
        self.assertIsNotNone(self.w.view.triad)
        p.set_value("motion", "Rotate")
        self.assertIsNone(self.w.view.triad)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_grip_preserves_formula_and_rejects_impossible_cut(self):
        d = self.d
        d.parameter("Move", "length", "3 mm")
        uid = self.stock(plate())
        wall = openings(d.active.shapes[uid])[0]
        p = self.start("move_face", uid, face=[wall], motion="XYZ", x="Move * 2")
        self.w.view.fit()
        self.grip("X", 5)
        self.assertEqual(p.value("x"), "Move * 2")
        self.assertIsNotNone(p.change, p.feedback.text())
        p.set_value("x", "-50 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNotNone(self.w.view.triad)
        self.grip("X", 4)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertAlmostEqual(float(p.value("x").split()[0]), 4, delta=0.5)
        self.click(p.cancel)
        self.assertIsNone(self.w.view.triad)

    def test_center_snaps_to_datum_point(self):
        d = self.d
        d.add("point", "Goal", parent="ABS", xyz=(10, 8, 5))
        uid = self.stock(plate([-20]))
        wall = openings(d.active.shapes[uid])[0]
        p = self.start("move_face", uid, face=[wall], motion="XYZ")
        p.translation.snap.setChecked(True)
        v = self.w.view
        v.fit()
        self.app.processEvents()
        v.grab()
        a = v.triad.grips["origin"]
        target = v.project((10, 8, 5))
        QTest.mousePress(v, Qt.LeftButton, pos=a.toPoint())
        QTest.mouseMove(v, target.toPoint())
        QTest.mouseRelease(v, Qt.LeftButton, pos=target.toPoint())
        self.app.processEvents()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual([float(p.value(k)) for k in "xyz"], [30, 8, 0])
        moved = self.ok(p)
        center = centers(d.active.shapes[moved])[0]
        for x, goal in zip(center, (10, 8, 5), strict=True):
            self.assertAlmostEqual(x, goal)
