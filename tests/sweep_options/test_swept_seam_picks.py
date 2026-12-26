"""Seam percentages stay on picked Swept sections through list and native edits."""

from math import pi

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from .test_mesh_origin_picks import StationWindow


class SweptSeamPicks(StationWindow):
    def swept(self, rings, first="Connected"):
        guide = self.line((0, 0, 0), (0, 0, 20))
        p = self.start("swept", sections=[], guides=[guide], output="Solid", placement="On guide",
                       section_alignment="Arc length", interpolation_method="Linear")
        self.click(p.swept_rows["sections"].select)
        self.rule(first)
        self.tap((10, 0, 0), rings[0] + ":Edge1")
        self.click(p.station_edit.buttons["sections"][0])
        if first != "Connected":
            self.rule("Connected")
        self.tap((10, 0, 20), rings[1] + ":Edge1")
        self.volume(p, 2000 * pi)
        return p

    def row(self, p, i):
        rows = p.section_order.list
        item = rows.item(i)
        rows.scrollToItem(item)
        QTest.mouseClick(rows.viewport(), Qt.LeftButton, pos=rows.visualItemRect(item).center())
        self.pump()
        self.assertEqual(rows.currentRow(), i)
        return p.section_order.start

    def seam(self, p, i, percent):
        field = self.row(p, i)
        self.assertTrue(field.isVisible() and field.isEnabled())
        field.selectAll()
        QTest.keyClicks(field, str(percent))
        self.pump()

    def volume(self, p, expected):
        shape = self.preview(p)
        self.assertTrue(shape.isValid())
        self.assertAlmostEqual(shape.Volume, expected, places=4)

    def test_twist_follows_path_identity_through_reopen_and_move(self):
        rings = self.rings()
        p = self.swept(rings)
        self.assertTrue(all(p.proposed["section_keys"]))
        self.seam(p, 1, 100)
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        self.assertIn("less than 100", p.feedback.text())
        self.seam(p, 1, 25)
        # Linear interpolation with a quarter turn gives squared radius
        # R² ((1-t)² + t²). Its integral is 2/3 of the cylinder's.
        twisted = 4000 * pi / 3
        self.volume(p, twisted)
        self.assertEqual(p.proposed["seams"], {"@section2": "25"})
        self.assertEqual(self.state(), self.before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.d.undo()
        self.assertEqual(self.state(), self.before)
        self.d.redo()
        saved = self.reopen(uid)
        self.assertEqual(saved["seams"], {"@section2": "25"})
        self.assertEqual(saved["sections"], rings)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, twisted, places=4)
        before = self.state()
        p = self.edit(uid)
        self.assertEqual(self.row(p, 0).text(), "0")
        self.assertEqual(self.row(p, 1).text(), "25")
        self.click(p.fields["sections"].order_buttons[0])
        self.assertEqual(p.proposed["sections"], rings[::-1])
        self.assertEqual(p.proposed["seams"], {"@section1": "25"})
        self.volume(p, twisted)
        self.assertTrue(p.set_value("section_alignment", "Parameter"))
        self.assertNotIn("seams", p.proposed)
        self.volume(p, 2000 * pi)
        self.assertTrue(p.set_value("section_alignment", "Arc length"))
        self.volume(p, twisted)
        self.click(p.ok)
        self.assertEqual(self.d.depth, before[1] + 1)
        self.d.undo()
        self.assertEqual(self.state(), before)
        self.d.redo()
        saved = self.reopen(uid)
        self.assertEqual(saved["sections"], rings[::-1])
        self.assertEqual(saved["seams"], {"@section1": "25"})
        before = self.state()
        p = self.edit(uid)
        self.assertEqual(self.row(p, 0).text(), "25")
        self.seam(p, 0, 0)
        self.assertNotIn("seams", p.proposed)
        self.volume(p, 2000 * pi)
        self.click(p.cancel)
        self.assertEqual(self.state(), before)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, twisted, places=4)

    def test_mixed_whole_and_path_replacement_retains_both_seams(self):
        rings = self.rings()
        larger = self.d.create("curve_circle", "Replacement", radius=12, z=20)
        p = self.swept(rings, "Feature")
        self.assertEqual(p.proposed["section_keys"][0], "")
        self.seam(p, 1, 25)
        self.volume(p, 4000 * pi / 3)
        self.seam(p, 0, 25)
        seams = {rings[0]: "25", "@section2": "25"}
        self.assertEqual(p.proposed["seams"], seams)
        self.volume(p, 2000 * pi)
        self.row(p, 1)
        self.click(p.station_edit.buttons["sections"][1])
        previous = p.change
        self.tap((10, 0, 0), rings[0] + ":Edge1")
        self.assertIs(p.change, previous)
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled())
        self.assertEqual(p.proposed["seams"], seams)
        self.tap((12, 0, 20), larger + ":Edge1")
        self.assertEqual(p.section_order.start.text(), "25")
        self.assertEqual(p.proposed["sections"], [rings[0], larger])
        self.assertEqual(p.proposed["seams"], seams)
        # Equal seam positions give a circular frustum.
        self.volume(p, 20 * pi * (100 + 120 + 144) / 3)
        self.assertEqual(self.state(), self.before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.reopen(uid)["seams"], seams)
        p = self.edit(uid)
        self.assertEqual(self.row(p, 1).text(), "25")
        self.click(p.fields["sections"].order_buttons[0])
        self.assertEqual(p.proposed["seams"], {"@section1": "25", rings[0]: "25"})
        self.volume(p, 20 * pi * (100 + 120 + 144) / 3)
        self.click(p.cancel)
        self.d.revise(larger, radius=13)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 20 * pi * (100 + 130 + 169) / 3, places=4)
        before = self.state()
        with self.assertRaises(ValueError):
            self.d.revise(larger, radius=0)
        self.assertEqual(self.state(), before)
