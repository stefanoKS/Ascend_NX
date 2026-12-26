"""Direct Edit callouts, reference picking, typed declarations and cancellation."""

import math
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
import Part

from core.frames import ABS
from core.model import Document
from core.design import index
from direct.seeds import face_seed
from . import test_face_ui as gui
from .test_faces import plate, openings
from .test_driving import bores


class DriveUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = gui.EditUI.setUp
    tearDown = gui.EditUI.tearDown
    stock = gui.EditUI.stock
    start = gui.EditUI.start
    ok = gui.EditUI.ok
    click = gui.EditUI.click

    def setup_plate(self):
        uid = self.stock(plate())
        w = self.w
        w.sync()
        w.view.orient(ABS)
        w.view.fit()
        self.pump()
        w.select(uid)
        self.shape = self.d.active.shapes[uid]
        self.uid = uid
        self.a, self.b = openings(self.shape)
        return uid

    def pump(self):
        self.app.processEvents()
        self.w.view.grab()
        self.app.processEvents()

    def face(self, key):
        return next(
            f"{self.uid}:Face{i}"
            for i in range(1, len(self.shape.Faces) + 1)
            if face_seed(self.shape, f"Face{i}") == key
        )

    def test_double_click_top_wall_pick_fixed_face_and_type(self):
        w = self.w
        self.setup_plate()
        v = w.view
        w.set_filter("face")
        self.pump()
        point = v.project((7, 8, 10)).toPoint()
        self.assertEqual(v.candidates(point)[0], self.face("Top"))
        QTest.mouseDClick(v, Qt.LeftButton, pos=point)
        self.pump()
        p = w.editor
        self.assertIsNotNone(p, w.prompt.text())
        self.assertEqual(p.kind, "linear_dimension")
        self.assertEqual(p.active, "face2")
        self.assertFalse(p.ok.isEnabled())
        w.select(self.face("Bottom"))
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        field = p.dimensions.boxes["distance"][1]
        self.assertTrue(field.hasSelectedText())
        self.assertEqual(p.value("distance"), "10 mm")
        QTest.keyClicks(field, "Stock = 0.5 in")
        self.pump()
        self.assertIn("12.7 mm", p.feedback.text())
        uid = self.ok(p)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, (6000 - 50 * math.pi) * 12.7)
        self.assertIn("Stock", self.d.meta["parameters"])

    def test_circular_rim_dimension_uses_current_diameter_and_other_bore(self):
        w = self.w
        d = self.d
        uid = self.setup_plate()
        edge = next(
            i
            for i, e in enumerate(self.shape.Edges, 1)
            if isinstance(e.Curve, Part.Circle) and e.CenterOfMass.x < 0
        )
        w.select(uid + ":Edge" + str(edge))
        w.command("dimension")
        self.pump()
        p = w.editor
        self.assertIsNotNone(p, w.prompt.text())
        self.assertEqual(p.kind, "radial_dimension")
        self.assertEqual(p.value("size_type"), "Diameter")
        field = p.dimensions.boxes["diameter"][1]
        self.assertTrue(field.hasSelectedText())
        self.assertEqual(float(field.text()), 10)
        QTest.keyClicks(field, "BoreSize = 12 mm")
        self.click(p.pick_extra)
        w.select(self.face(self.b))
        self.pump()
        self.assertEqual(p.value("companions"), [self.b])
        self.assertIn("2 details", p.feedback.text())
        self.assertEqual(d.meta["parameters"], {})
        result = self.ok(p)
        body = d.active.shapes[result]
        self.assertAlmostEqual(body.Volume, 60000 - 720 * math.pi)
        w.select(result)
        w.command("edit")
        p = w.editor
        self.assertEqual(p.value("diameter"), "BoreSize")
        p.set_value("size_type", "Radius")
        p.set_value("radius", "Other = 7 mm")
        self.pump()
        self.assertNotIn("diameter", p.proposed)
        self.assertTrue(p.dimensions.boxes["diameter"][0].isHidden())
        self.assertAlmostEqual(
            p.change.model.parts[d.target].shapes[result].Volume, 60000 - 980 * math.pi
        )
        w.cancel()
        self.assertNotIn("Other", d.meta["parameters"])
        w.command("undo")
        self.assertEqual(d.meta["parameters"], {})

    def test_context_pitch_swaps_reference_grip_formula_and_reopen(self):
        w, d = self.w, self.d
        uid = self.setup_plate()
        w.select(self.face(self.a))
        w.context(w.mapToGlobal(w.rect().center()))
        self.app.processEvents()
        choice = next(a for a in w.popup.actions() if a.text() == "Drive distance…")
        w.popup.close()
        choice.trigger()
        self.pump()
        p = w.editor
        self.assertEqual(p.active, "face2")
        w.select(self.face(self.b))
        self.pump()
        self.assertEqual(p.value("distance"), "50 mm")
        self.click(p.swap)
        self.assertEqual(p.value("face"), self.b)
        self.assertEqual(p.value("face2"), self.a)
        self.pump()
        v = w.view
        grip = v.handle.knob
        QTest.mousePress(v, Qt.LeftButton, pos=grip.toPoint())
        QTest.mouseMove(v, (grip + v.project((-6, 0, 0)) - v.project((0, 0, 0))).toPoint())
        QTest.mouseRelease(
            v, Qt.LeftButton, pos=(grip + v.project((-6, 0, 0)) - v.project((0, 0, 0))).toPoint()
        )
        self.pump()
        self.assertAlmostEqual(float(str(p.value("distance")).split()[0]), 44, delta=0.45)
        p.set_value("orientation", "Along axis")
        p.set_value("axis", "ABS.Z")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("axis", "ABS.X")
        p.set_value("distance", "Spacing = 40 mm")
        moved = self.ok(p)
        self.assertAlmostEqual(bores(d.active.shapes[moved])[1][0], 15)
        a, b = openings(d.active.shapes[moved])
        panel = self.start(
            "radial_dimension", moved, face=b, size_type="Diameter", diameter="Width = 14 mm"
        )
        enlarged = self.ok(panel)
        self.assertAlmostEqual(bores(d.active.shapes[enlarged])[1][2], 7)
        w.select(moved)
        w.command("edit")
        edit = w.editor
        p = edit.dimensions.boxes["distance"][1]
        QTest.keyClick(p, Qt.Key_F2)
        self.pump()
        self.assertTrue(edit.linked_values.popup.isVisible())
        formula = edit.linked_values.popup.formula
        formula.selectAll()
        QTest.keyClicks(formula, "42 mm")
        QTest.keyClick(formula, Qt.Key_Return)
        self.pump()
        self.ok(edit)
        self.assertAlmostEqual(bores(d.active.shapes[enlarged])[1][0], 17)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Driven.FCStd"
            d.save(path)
            other = Document.open(path)
            try:
                self.assertEqual(d.state(), other.state())
                other.parameter("Spacing", "length", "35 mm")
                self.assertAlmostEqual(bores(other.active.shapes[enlarged])[1][0], 10)
            finally:
                other.close()
        self.assertIn(uid, index(d.design[d.target]["features"]))

    def test_angle_modes_measured_value_and_cancel(self):
        w, d = self.w, self.d
        base = self.stock(Part.makeBox(20, 10, 6))
        before = d.state()
        p = self.start(
            "angular_dimension",
            base,
            angle_type="From reference",
            face="Front",
            face2="Left",
            axis="ABS.Z",
            angle="Tilt = 95 deg",
        )
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(w.view.handle.kind, "rotate")
        self.assertIn("90 deg", p.feedback.text())
        self.click(p.use_input)
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[p.change.uid].Volume, 1200)
        p.set_value("angle_type", "Rotation")
        p.set_value("angle", "5 deg")
        self.assertNotIn("face2", p.proposed)
        self.assertFalse(p.drive_reference.isVisible())
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.cancel)
        self.assertEqual(d.state(), before)

    def test_switch_diameter_radius_preserves_numeric_units_and_a_link(self):
        uid=self.setup_plate()
        self.d.parameter("Drive","length","14 mm")
        p=self.start("radial_dimension",uid,face=self.a,size_type="Diameter",diameter="0.5 in")
        for mode,key,expected in [("Radius","radius","0.25 in"),("Diameter","diameter","0.5 in")]:
            p.set_value("size_type",mode)
            self.pump()
            self.assertEqual(p.fields[key].text(),expected)
            self.assertEqual(p.dimensions.boxes[key][1].text(),expected)
            self.assertAlmostEqual(bores(p.change.model.parts[self.d.target].shapes[p.change.uid])[0][2],6.35)
        p.set_value("diameter","Drive")
        p.set_value("size_type","Radius")
        self.pump()
        self.assertEqual(p.value("radius"),"(Drive) / 2")
        self.assertEqual(p.dimensions.boxes["radius"][1].text(),"(Drive) / 2")
        p.set_value("size_type","Diameter")
        self.assertEqual(p.value("diameter"),"Drive")
        self.assertEqual(p.dimensions.boxes["diameter"][1].text(),"Drive")
        self.click(p.cancel)
