"""Exercise the existing Qt part command including nested sketches and on-screen edits."""

from math import pi, dist
import unittest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from core.cad_values import bounds
from ui.window import Window
from verification.actions import roundtrip, undo_redo


class ExtentUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.show()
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

    def start(self, op, **values):
        self.w.command(op)
        self.app.processEvents()
        e = self.w.editor
        self.assertEqual(e.kind, op if op != "edit" else e.kind)
        for k, v in values.items():
            self.assertTrue(e.set_value(k, v), k)
        return e

    def accept(self, e):
        self.assertTrue(e.change, e.feedback.text())
        uid = e.change.uid
        self.click(e.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def test_nested_revolution_sheet_symmetric_and_undo(self):
        self.d.parameter("Turn", "angle", "90 deg")
        self.w.sync()
        e = self.start("revolve", axis="ABS.Z", output="Sheet", end="Turn")
        symmetric = next(b for b in e.findChildren(QPushButton) if b.text() == "Symmetric")
        self.click(symmetric)
        self.click(e.begin_section)
        self.click(self.w.editor.cancel)
        self.assertEqual(e.value("limit"), "Symmetric")
        self.click(e.begin_section)
        self.w.editor.set_element("line", x=0, y=5, x2=4, y2=5)
        self.click(self.w.editor.ok)
        self.assertIs(self.w.editor, e)
        self.assertEqual(e.value("end"), "Turn")
        self.assertTrue(e.change, e.feedback.text())
        sheet = e.change.model.parts[self.d.target].shapes[e.change.uid]
        self.assertAlmostEqual(sheet.Area, 10 * pi)
        self.assertNotIn("start", self.w.view.dimensions.segments)
        e.set_value("output", "Solid")
        self.assertFalse(e.ok.isEnabled())
        e.set_value("closure", "To axis")
        before = self.d.state(), self.d.depth
        uid = self.accept(e)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 25 * pi)
        self.w.command("undo")
        self.assertEqual((self.d.state(), self.d.depth), before)
        self.w.command("redo")
        self.w.select(uid)
        edit = self.start("edit")
        self.assertEqual(edit.value("end"), "Turn")
        self.assertEqual(edit.value("closure"), "To axis")
        self.assertEqual(edit.value("limit"), "Symmetric")
        edit.set_value("limit", "Until Selected")
        edit.set_value("end_plane", "ABS.YZ")
        edit.set_value("limit_offset", "30 deg")
        self.assertIsNone(self.w.view.handle)
        self.assertNotIn("end", self.w.view.dimensions.segments)
        self.assertAlmostEqual(
            edit.change.model.parts[self.d.target].shapes[uid].Volume, 100 * pi / 3
        )
        self.click(edit.cancel)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 25 * pi)

    def test_selected_face_offsets_and_multi_body_cut(self):
        d = self.d
        a = d.create("block", "Above", x=-10, y=-10, z=3, length=20, width=20, height=4)
        b = d.create("block", "Below", x=-10, y=-10, z=-8, length=20, width=20, height=6)
        c = d.create("curve_circle", "Profile", radius=2)
        self.w.sync()
        self.w.select(c)
        e = self.start("extrude", start_limit="Until Selected", limit="Until Selected")
        for field, uid, norm in (("start_ref", b, 1), ("end_plane", a, -1)):
            e.active = field
            i = next(
                i
                for i, f in enumerate(d.active.shapes[uid].Faces, 1)
                if f.normalAt(0, 0).z * norm > 0.999
            )
            self.w.select(uid + ":Face" + str(i))
        self.assertTrue(e.change, e.feedback.text())
        self.assertEqual(e.value("start_ref"), b + ".Top")
        self.assertEqual(e.value("end_plane"), a + ".Bottom")
        self.assertEqual(e.value("section"), c)
        e.set_value("start_offset", 1)
        self.w.view.dimensions.boxes["start_offset"][1].setText("2 mm")
        self.assertEqual(e.value("start_offset"), "2 mm")
        self.assertAlmostEqual(e.change.model.parts[d.target].shapes[e.change.uid].Volume, 12 * pi)
        e.set_value("start_limit", "Through All")
        e.set_value("limit", "Through All")
        e.set_value("boolean", "Subtract")
        e.set_value("target", a)
        self.click(e.pick_targets)
        self.w.select(b)
        self.assertEqual(e.value("targets"), [b])
        uid = self.accept(e)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 4000 - 40 * pi)
        self.w.select(uid)
        edit = self.start("edit")
        self.assertEqual(edit.value("start_limit"), "Through All")
        self.assertEqual(edit.value("targets"), [b])
        self.assertTrue(edit.change, edit.feedback.text())

    def test_reverse_and_origin_preserve_formula_and_nested_section(self):
        self.d.parameter("Depth", "length", "12 mm")
        self.w.sync()
        e = self.start("extrude", start=2, limit="From Start", end="Depth", closure="Via origin")
        self.click(e.begin_section)
        self.w.editor.set_element("line", x=0, y=3, x2=4, y2=0)
        self.click(self.w.editor.ok)
        self.assertTrue(e.change, e.feedback.text())
        self.assertAlmostEqual(self.w.view.handle.axis.o[2], 2)
        self.click(next(b for b in e.findChildren(QPushButton) if b.text() == "Reverse"))
        self.assertTrue(e.value("reverse"))
        self.assertEqual(e.value("end"), "Depth")
        self.assertAlmostEqual(self.w.view.handle.axis.o[2], -2)
        uid = self.accept(e)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 72)
        self.assertAlmostEqual(bounds(self.d.active.shapes[uid]).ZMin, -14)
        self.d.parameter("Depth", "length", "16 mm")
        self.assertAlmostEqual(bounds(self.d.active.shapes[uid]).ZMin, -18)

    def preview(self, e):
        self.assertTrue(e.change, e.feedback.text())
        return e.change.model.parts[self.d.target].shapes[e.change.uid]

    def test_nested_wall_and_named_back_angle_in_view(self):
        d = self.d
        before = d.state()
        e = self.start(
            "extrude",
            offset_mode="Symmetric",
            thickness="Web = 2 mm",
            start=-2,
            end="3 * Web",
            draft_from="Independent",
            draft_angle="Front = 3 deg",
            back_angle="Front / 2",
        )
        self.click(e.begin_section)
        self.w.editor.set_element("circle", x=0, y=0, diameter="5 * Web")
        self.click(self.w.editor.ok)
        self.assertIs(self.w.editor, e)
        original = self.preview(e).Volume
        self.assertEqual(d.state(), before)
        self.assertIn("thickness", self.w.view.dimensions.segments)
        self.assertAlmostEqual(dist(*self.w.view.dimensions.segments["thickness"][:2]), 2)
        self.assertIn("back_angle", self.w.view.dimensions.segments)
        self.w.view.dimensions.boxes["thickness"][1].setText("Web = 3 mm")
        self.assertGreater(self.preview(e).Volume, original)
        self.w.view.dimensions.boxes["back_angle"][1].setText("Back = Front / 3")
        self.assertTrue(e.change, e.feedback.text())
        self.click(e.begin_section)
        self.click(self.w.editor.cancel)
        self.assertEqual(e.value("thickness"), "Web = 3 mm")
        self.assertEqual(e.value("back_angle"), "Back = Front / 3")
        e.set_value("back_angle", -90)
        self.assertFalse(e.ok.isEnabled())
        self.assertEqual(d.state(), before)
        e.set_value("back_angle", "Back = Front / 3")
        value = self.preview(e).Volume
        uid = self.accept(e)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, value)
        args = d.active.outputs[uid]["args"]
        self.assertEqual(args["thickness"], "Web")
        self.assertEqual(args["back_angle"], "Back")
        self.assertNotIn("section_offset", args)
        self.assertIn(args["section"], d.active.shapes)
        self.assertAlmostEqual(d.result.quantities.read("Web", "length"), 3)
        undo_redo(d, before)
        roundtrip(d)
        self.w.sync()
        self.w.select(uid)
        edit = self.start("edit")
        self.assertEqual(edit.value("draft_from"), "Independent")
        self.assertEqual(edit.value("offset_mode"), "Symmetric")
        edit.set_value("draft_from", "Matched ends")
        self.assertTrue(edit.change, edit.feedback.text())
        self.assertNotIn("back_angle", edit.proposed)
        self.click(edit.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, value)

    def test_pick_inside_retained_nested_section_and_cancel(self):
        d = self.d
        before = d.state()
        e = self.start("revolve", axis="ABS.Z", end=180)
        self.click(e.begin_section)
        for y, size in ((15, 8), (30, 10)):
            self.w.editor.tool("circle")
            self.w.editor.set_element("circle", x=4, y=y, diameter=size)
        self.click(self.w.editor.ok)
        self.assertTrue(e.change, e.feedback.text())
        v = self.w.view
        v.orient(d.active.frames["ABS.ZX"])
        v.scale = 5
        self.click(e.pick_region)
        self.assertIn("_section_pick", [entry.uid for entry in v.scene.items])
        target = v.project((30, 0, 4)).toPoint()
        QTest.mouseClick(v, Qt.LeftButton, pos=target)
        self.app.processEvents()
        self.assertEqual(e.value("region"), "Inside point")
        self.assertAlmostEqual(self.preview(e).Volume, 30 * 25 * pi * pi)
        self.assertNotIn("_section_pick", [entry.uid for entry in v.scene.items])
        self.assertIn("region_x", v.dimensions.segments)
        self.assertIn("region_y", v.dimensions.segments)
        v.dimensions.boxes["region_y"][1].setText("Station = 15 mm")
        self.assertAlmostEqual(self.preview(e).Volume, 15 * 16 * pi * pi)
        e.set_value("region_y", 19)
        self.assertFalse(e.ok.isEnabled())
        self.click(e.pick_region)
        self.assertIn("_section_pick", [entry.uid for entry in v.scene.items])
        QTest.mouseClick(v, Qt.LeftButton, pos=target)
        self.assertAlmostEqual(self.preview(e).Volume, 30 * 25 * pi * pi)
        self.click(e.cancel)
        self.assertEqual(before, d.state())

    def test_face_section_picker_datum_reselection_and_active_dimensions(self):
        d = self.d
        block = d.create("block", "Stock", x=-8, y=-6, z=0, length=16, width=12, height=3)
        point = d.add("point", "Inside", xyz=(1, 1, 1))
        self.w.sync()
        before = d.state()
        e = self.start("extrude", end=4)
        self.click(e.pick_boundary)
        self.assertEqual(self.w.filter.currentData(), "face")
        i = next(
            i for i, f in enumerate(d.active.shapes[block].Faces, 1) if f.normalAt(0, 0).z > 0.9999
        )
        self.w.select(block + ":Face" + str(i))
        self.assertEqual(e.value("section"), block + ".Top")
        self.assertAlmostEqual(self.preview(e).Volume, 16 * 12 * 4)
        e.set_value("region", "Datum point")
        self.assertFalse(e.ok.isEnabled())
        e.active = "position"
        self.w.select(point)
        self.assertEqual(e.value("position"), point)
        e.set_value("offset_mode", "Two offsets")
        e.set_value("first_offset", "Inset = -2 mm")
        e.set_value("second_offset", 0)
        self.assertAlmostEqual(self.preview(e).Volume, (16 * 12 - 12 * 8) * 4)
        self.assertIn("first_offset", self.w.view.dimensions.segments)
        self.assertIn("second_offset", self.w.view.dimensions.segments)
        uid = self.accept(e)
        undo_redo(d, before)
        d.revise(block, height=5)
        self.assertAlmostEqual(bounds(d.active.shapes[uid]).ZMin, 5)
        roundtrip(d)
