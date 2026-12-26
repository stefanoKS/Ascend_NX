"""Edit, cancel, and operate copy settings on the real offscreen Window."""

import unittest
from math import pi

import Part
from FreeCAD import Vector
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton

from core.cad_values import center_of_mass
from core.design import packed_shape
from ui.window import Window


class PatternPanels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.resize(1000, 740)
        self.w.show()
        self.app.processEvents()
        self.seed = self.d.create("block", "Pad", x=8, y=-1, z=-1, length=4, width=2, height=2)

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, control):
        self.assertTrue(control.isEnabled())
        self.w.editor.scroll.ensureWidgetVisible(control)
        self.app.processEvents()
        QTest.mouseClick(control, Qt.LeftButton)
        self.app.processEvents()

    def panel(self, op, seed, **values):
        self.w.sync()
        self.w.select(seed)
        self.w.command(op)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for key, value in values.items():
            self.assertTrue(p.set_value(key, value), key)
        self.app.processEvents()
        return p

    def preview(self, p):
        self.assertIsNotNone(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def test_body_clock_variance_delete_edit_and_undo(self):
        d = self.d
        before = d.state(), d.depth
        p = self.panel("body_pattern", self.seed, spacing="Pitch and Span", pitch=10, span=30,
                       vary="Scale")
        self.assertFalse(p.fields["count"].isVisible())
        self.assertTrue(p.fields["span"].isVisible())
        self.assertTrue(p.resolved_count.text().endswith("4"))
        self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(len(self.preview(p).Solids), 4)
        p.station_delta[2].setText("3 mm")
        self.click(p.clock_button)
        p.station_value.setText("1.5")
        self.click(p.vary_station)
        second = self.preview(p).Solids[1]
        self.assertAlmostEqual(center_of_mass(second).z, 3)
        self.assertAlmostEqual(second.Volume, 54)
        p.station_number.setValue(3)
        self.click(p.delete_station)
        self.assertEqual(len(self.preview(p).Solids), 3)
        self.assertFalse(p.toggle_station.isEnabled())
        self.assertEqual((d.state(), d.depth), before)
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("edit", uid)
        self.assertEqual(p.value("spacing"), "Pitch and Span")
        self.assertEqual(p.station_value.text(), "1.5")
        self.assertEqual(p.station_delta[2].text(), "3 mm")
        self.click(p.unclock_button)
        self.assertAlmostEqual(center_of_mass(self.preview(p).Solids[1]).z, 0)
        p.station_number.setValue(3)
        self.click(p.delete_station)
        self.assertEqual(len(self.preview(p).Solids), 4)
        p.set_value("span", "2")
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(p.change)
        self.click(p.cancel)
        self.assertEqual(len(d.active.shapes[uid].Solids), 3)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)

    def test_feature_pitch_and_span_diameter_override(self):
        d = self.d
        plate = d.create("block", "Plate", length=70, width=20, height=10)
        hole = d.create("hole", "Seed", target=plate, x=10, y=10, diameter=4)
        p = self.panel("pattern", hole, spacing="Pitch and Span", pitch=20, span=40,
                       vary="Diameter", increment=1)
        p.station_number.setValue(3)
        p.station_value.setText("8 mm")
        self.click(p.vary_station)
        self.assertAlmostEqual(self.preview(p).Volume, 14000-10*pi*(16+25+64)/4)
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("edit", uid)
        self.assertEqual(p.value("variances"), [["3","8 mm"]])
        p.station_number.setValue(3)
        p.station_value.clear()
        self.click(p.vary_station)
        self.assertAlmostEqual(self.preview(p).Volume, 14000-10*pi*(16+25+36)/4)
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume,14000-10*pi*(16+25+64)/4)

    def test_standalone_feature_whole_body_and_scale_reedit(self):
        p = self.panel("pattern", self.seed, spacing="Pitch and Span", pitch=10, span=20,
                       vary="Scale", increment=0.5)
        self.assertEqual(p.value("base"), "")
        self.assertAlmostEqual(self.preview(p).Volume, 16*(1+1.5**3+2**3))
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("edit", uid)
        self.assertEqual(p.value("vary"), "Scale")
        self.assertEqual(len(self.preview(p).Solids), 3)
        self.click(p.cancel)
        self.d.revise(self.seed, width=4)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 32*(1+1.5**3+2**3))

    def test_geometry_circular_rings_and_reference(self):
        p = self.panel("geometry_pattern", self.seed, targets=[self.seed], layout="Circular",
                       axis="ABS.Z", spacing="Pitch and Span", angle=90, sweep_angle=360,
                       spacing2="Pitch and Span", pitch2=6, span2=12)
        self.assertEqual(len(self.preview(p).Solids), 12)
        self.assertFalse(p.fields["count2"].isVisible())
        self.assertTrue(p.fields["span2"].isVisible())
        self.assertTrue(p.resolved_count.text().endswith("4"))
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("body_pattern", self.seed, layout="Reference", source=uid)
        self.assertEqual(len(self.preview(p).Solids),12)
        self.assertFalse(p.fields["spacing"].isVisible())
        self.click(p.cancel)

    def test_boundary_face_pick_and_cancel(self):
        sheet = Part.makePlane(22, 22, Vector(0,-11,3))
        uid = self.d.create("imported", "Limit", brep=packed_shape(sheet))
        p = self.panel("body_pattern", self.seed, count=6, pitch=5)
        fold = next(b for b in p.findChildren(QToolButton) if b.text()=="Boundary")
        self.click(fold)
        p.set_value("boundary", "Face")
        self.click(p.pick_boundary)
        self.w.select(uid + ":Face1")
        self.assertEqual(p.value("other"), uid)
        self.assertTrue(p.value("face_key"))
        p.set_value("follow_face", True)
        p.set_value("projection", "Pattern normal")
        self.assertEqual(len(self.preview(p).Solids), 3)
        self.assertAlmostEqual(center_of_mass(self.preview(p).Solids[1]).z, 3)
        p.set_value("margin", "3 mm")
        self.assertEqual(len(self.preview(p).Solids), 2)
        self.click(p.cancel)

    def test_point_selection_and_layout_specific_controls(self):
        dest = self.d.add("point", "Stop", xyz=(18,0,0))
        p = self.panel("body_pattern", self.seed, spacing="Points")
        self.click(p.pick_points)
        self.w.select(dest)
        self.assertEqual(p.value("point_refs"), [dest])
        self.assertAlmostEqual(center_of_mass(self.preview(p).Solids[1]).x, 18)
        p.set_value("layout", "Helix")
        p.set_value("helix_method", "Count, pitch, turns")
        p.set_value("axis", "ABS.Z")
        self.assertFalse(p.fields["point_refs"].isVisible())
        self.assertTrue(p.fields["turns"].isVisible())
        self.assertAlmostEqual(center_of_mass(self.preview(p).Solids[-1]).z, 10)
        self.click(p.cancel)
