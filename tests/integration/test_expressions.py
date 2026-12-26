"""T001 · typed expression language and interactive multi-row preview."""

import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from core.model import Document
from core.units import Quantities, value_text
from ui.window import Window


class Formulas(unittest.TestCase):
    def test_dimensions_trigonometry_and_numbers(self):
        q = Quantities(
            "in",
            {
                "Wall": ["length", "0.25 in"],
                "Tilt": ["angle", "atan2(4 mm, 3 mm)"],
                "Dia": ["length", "max(Wall * 4, 2 cm)"],
                "Repeat": ["scalar", "ceil(Dia / Wall)"],
                "Leg": ["length", "Dia * sin(Tilt)"],
                "Count": ["scalar", "2^3 + sqrt(9)"],
            },
        )
        self.assertAlmostEqual(q.read("Leg", "length"), 20.32)
        self.assertAlmostEqual(q.read("cos(Tilt)", None), 0.6)
        self.assertEqual(q.read("Repeat", "scalar"), 4)
        self.assertEqual(q.read("Count", None), 11)
        self.assertEqual(q.read("hypot(3 mm,4 mm)", "length"), 5)
        self.assertEqual(q.read("clamp(2,0,1)", None), 1)
        self.assertAlmostEqual(q.read("sin(30)", None), 0.5)
        self.assertAlmostEqual(q.read("asin(0.5)", "angle"), math.pi / 6)
        self.assertAlmostEqual(q.read("pi / 2 * 1 rad", "angle"), math.pi / 2)
        self.assertEqual(value_text(q.values["Wall"], "in"), "0.25 in")
        self.assertEqual(value_text(q.values["Count"], "mm"), "11")

    def test_bad_units_functions_and_cycles(self):
        q = Quantities("mm", {})
        for bad in (
            "min(1 mm,1 deg)",
            "clamp(2,1,-1)",
            "tan(90°)",
            "cos(1 cm)",
            "sqrt(-1)",
            "abs(1,2)",
            "atan2(0,0)",
            "1 mm + 1",
            "2^100",
            "0^-2",
            "pi.__class__",
            "round(x=1)",
            "missing(42)",
            "1e400",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                q.read(bad, None)
        for definitions in (
            {"Count": ["scalar", "1 mm"]},
            {"A": ["angle", "B"], "B": ["angle", "A"]},
            {"Width": ["length", "atan2(1,2)"]},
        ):
            with self.assertRaises(ValueError):
                Quantities("mm", definitions)


class ExpressionTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def edit(self):
        self.w.command("expressions")
        self.app.processEvents()
        return self.w.editor

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def replace(self, e, key, text):
        r = e.ids.index(key)
        cell = e.grid.item(r, 1)
        e.grid.setCurrentCell(r, 1)
        e.grid.editItem(cell)
        self.app.processEvents()
        entry = next(w for w in e.grid.findChildren(QLineEdit) if w.isVisible())
        entry.selectAll()
        QTest.keyClicks(entry, text)
        QTest.keyClick(entry, Qt.Key.Key_Return)
        self.app.processEvents()

    def test_table_drives_geometry_single_undo_and_reopen(self):
        w, d = self.w, self.w.doc
        d.parameter("Width", "length", "30 mm")
        d.parameter("Thickness", "length", "Width / 3")
        d.parameter("Scale", "scalar", 2)
        d.parameter("Gap", "length", "5 mm")
        block = d.create(
            "block", "Stock", length="Scale * Width", width="Width", height="Thickness"
        )
        w.sync()
        before = d.state(), d.depth
        e = self.edit()
        self.assertFalse(e.apply.isEnabled())
        self.replace(e, "Width", "1 in")
        self.assertIn("Stock", e.impact.text())
        self.replace(e, "Scale", "3")
        self.assertTrue(e.ok.isEnabled(), e.feedback.text())
        i = e.ids.index("Thickness")
        self.assertTrue(e.grid.item(i, 2).text().startswith("8.46666"))
        self.assertAlmostEqual(e.change.model.parts["root"].shapes[block].Volume, 25.4**3)
        self.assertEqual((d.state(), d.depth), before)
        e.changed_only.setChecked(True)
        self.assertTrue(e.grid.isRowHidden(e.ids.index("Gap")))
        self.assertFalse(e.grid.isRowHidden(i))
        e.filter.setText("Thick")
        self.assertTrue(e.grid.isRowHidden(e.ids.index("Width")))
        self.assertFalse(e.grid.isRowHidden(i))
        self.click(e.apply)
        self.assertFalse(e.apply.isEnabled())
        self.click(e.ok)
        self.assertEqual(d.depth, before[1] + 1)
        with TemporaryDirectory() as td:
            file = Path(td) / "Stock.FCStd"
            d.save(file)
            copy = Document.open(file)
            try:
                self.assertAlmostEqual(copy.active.shapes[block].Volume, 25.4**3)
                self.assertEqual(copy.meta["parameters"]["Scale"], ["scalar", "3"])
            finally:
                copy.close()
        w.command("undo")
        self.assertEqual(d.state(), before[0])
        self.assertAlmostEqual(d.active.shapes[block].Volume, 18000)

    def test_add_delete_and_recover_from_invalid_row(self):
        d = self.w.doc
        d.parameter("Pitch", "length", "25 mm")
        d.create("block", "Stock", length="Pitch", width=10, height=5)
        self.w.sync()
        before = d.state(), d.depth
        e = self.edit()
        e.set_value("name", "Total")
        e.set_value("formula", "Pitch * 2")
        self.click(e.stage_button)
        self.assertIn("Total", e.ids)
        e.mode.setCurrentIndex(e.mode.findData("Total"))
        self.assertFalse(e.slider.isEnabled())
        self.click(e.remove_button)
        self.assertNotIn("Total", e.ids)
        e.mode.setCurrentIndex(e.mode.findData("Pitch"))
        self.click(e.remove_button)
        self.assertIn("Stock", e.feedback.text())
        e.set_value("formula", "Pitch + 2 mm")
        self.assertFalse(e.ok.isEnabled())
        self.assertIn("Circular", e.feedback.text())
        self.click(e.reset_button)
        self.assertTrue(e.ok.isEnabled())
        self.click(e.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_drive_linkage_by_slider(self):
        from assembly.kinematics.loops_example import four_bar

        w = self.w
        w.replace(four_bar())
        d = w.doc
        path = next(p for p, r in d.model.occurrences.items() if r["name"] == "Coupler")
        start = d.model.world[path]
        e = self.edit()
        e.mode.setCurrentIndex(e.mode.findData("InputAngle"))
        self.assertTrue(e.slider.isEnabled())
        e.slider.setValue(600)
        self.assertTrue(e.ok.isEnabled(), e.feedback.text())
        self.assertAlmostEqual(
            e.change.result.quantities.read("InputAngle", "angle"), math.radians(76)
        )
        self.assertNotEqual(start, e.change.model.world[path])
        self.assertEqual(start, d.model.world[path])
        self.click(e.ok)
        self.assertNotEqual(start, d.model.world[path])
        w.command("undo")
        self.assertAlmostEqual(d.result.quantities.read("InputAngle", "angle"), math.radians(40))

    def test_direct_in_view_definitions_and_empty_assignment(self):
        w, d = self.w, self.w.doc
        w.command("block")
        e = w.editor
        w.view.fit()
        self.app.processEvents()
        entry = e.dimensions.boxes["width"][1]
        entry.selectAll()
        QTest.keyClicks(entry, "BaseWidth = 25 mm")
        self.assertEqual(e.value("width"), "BaseWidth = 25 mm")
        self.assertGreater(entry.width(), 75)
        e.set_value("length", "=BaseWidth*3")
        e.set_value("height", "Wall = BaseWidth / 5")
        self.assertTrue(e.ok.isEnabled(), e.feedback.text())
        uid = e.change.uid
        self.assertAlmostEqual(e.change.model.parts["root"].shapes[uid].Volume, 9375)
        self.assertEqual(d.meta["parameters"], {})
        self.click(e.apply)
        self.assertEqual(e.value("height"), "Wall")
        self.assertEqual(e.value("width"), "BaseWidth")
        self.assertEqual(e.value("length"), "BaseWidth*3")
        self.click(e.ok)
        self.assertEqual(d.depth, 1)
        self.assertEqual(d.meta["parameters"]["Wall"], ["length", "BaseWidth / 5"])
        self.assertEqual(d.design["root"]["features"][0]["args"]["width"], "BaseWidth")
        w.select(uid)
        w.command("edit")
        e = w.editor
        e.set_value("height", "Wall = 8 mm")
        self.assertFalse(e.ok.isEnabled())
        self.assertIn("already exists", e.feedback.text())
        e.set_value("height", "NewWall = 10 deg")
        self.assertFalse(e.ok.isEnabled())
        e.set_value("height", "NewWall = 10 mm")
        self.assertTrue(e.ok.isEnabled(), e.feedback.text())
        self.click(e.cancel)
        self.assertNotIn("NewWall", d.meta["parameters"])
        w.command("undo")
        self.assertEqual(d.meta["parameters"], {})
        self.assertFalse(d.active.shapes)
        w.command("redo")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 9375)
        d.parameter("BaseWidth", "length", 50)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 75000)

    def test_angle_and_length_in_nested_feature_with_pattern_count(self):
        w, d = self.w, self.w.doc
        w.command("extrude")
        e = w.editor
        e.set_value("end", "Thickness = 1 in")
        self.click(e.begin_section)
        w.editor.set_element("circle", x=4, y=4, diameter=5)
        self.click(w.editor.ok)
        self.assertIs(w.editor, e)
        self.assertTrue(e.ok.isEnabled(), e.feedback.text())
        uid = e.change.uid
        self.click(e.ok)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 6.25 * math.pi * 25.4)
        self.assertEqual(d.depth, 1)
        w.select(uid)
        w.command("body_pattern")
        panel = w.editor
        panel.set_value("layout", "Circular")
        panel.set_value("axis", "ABS.Z")
        panel.set_value("count", "N = 4")
        panel.set_value("angle", "Sector = 360 deg / N")
        self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
        instance = panel.change.uid
        self.click(panel.ok)
        self.assertEqual(len(d.active.shapes[instance].Solids), 4)
        self.assertEqual(d.meta["parameters"]["N"], ["scalar", "4"])
        self.assertAlmostEqual(d.result.quantities.read("Sector", "angle"), math.pi / 2)
        d.parameter("N", "scalar", 5)
        self.assertEqual(len(d.active.shapes[instance].Solids), 5)
        with TemporaryDirectory() as td:
            file = Path(td) / "Pattern.FCStd"
            d.save(file)
            copy = Document.open(file)
            try:
                self.assertAlmostEqual(
                    copy.result.quantities.read("Sector", "angle"), 2 * math.pi / 5
                )
                self.assertEqual(len(copy.active.shapes[instance].Solids), 5)
            finally:
                copy.close()

    def test_cell_escape_cancels_only_cell(self):
        self.w.doc.parameter("Thickness", "length", "5 mm")
        panel = self.edit()
        panel.grid.setCurrentCell(0, 1)
        panel.grid.editItem(panel.grid.item(0, 1))
        self.app.processEvents()
        entry = next(w for w in panel.grid.findChildren(QLineEdit) if w.isVisible())
        entry.selectAll()
        QTest.keyClicks(entry, "99")
        QTest.keyClick(entry, Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertIs(self.w.editor, panel)
        self.assertEqual(panel.grid.item(0, 1).text(), "5 mm")
        self.assertEqual(panel.value("formula"), "5 mm")
        self.click(panel.ok)
        self.assertEqual(self.w.doc.depth, 1)
