"""Region Boundary Curves in real, regenerating Extrude and Revolve features."""

from math import pi
import os
from pathlib import Path
from unittest import TestCase
from uuid import uuid4

import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.design import index
from core.model import Document
from tests.mate_options.test_values import Panel
from ui.commands.extents import extent_options


def divided(x=5, top=10):
    return [
        dict(type="rectangle", x=0, y=0, width=12, height=8),
        dict(type="line", x=x, y=-2, x2=x, y2=top),
    ]


def args(d, uid):
    return index(d.design[d.target]["features"])[uid]["args"]


def reopen(test, d):
    path = Path(os.environ["FREECAD_USER_HOME"]) / f"cell-{uuid4().hex}.FCStd"
    test.addCleanup(path.unlink, missing_ok=True)
    d.host.saveCopy(str(path))
    reopened = Document.open(path)
    test.addCleanup(reopened.close)
    return reopened


class RegionHistory(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_extrude_mixed_curves_regenerates_after_native_reopen(self):
        d = self.d
        circle = dict(type="circle", x=5, y=4, diameter=4)
        source = d.create("sketch", "Divider", plane="ABS.XY", elements=[*divided(), circle])
        original = d.state(), d.depth
        inputs = dict(section=source, region="Inside point", region_x=1, region_y=4, end=3)
        preview = d.plan_feature("extrude", "Half round notch", inputs)
        body = preview.model.parts[d.target].shapes[preview.uid]
        self.assertAlmostEqual(body.Volume, 3 * (40 - 2 * pi))
        self.assertTrue(any(isinstance(f.Surface, Part.Cylinder) for f in body.Faces))
        self.assertEqual((d.state(), d.depth), original)
        uid = d.commit(preview)
        d.undo()
        self.assertEqual((d.state(), d.depth), original)
        d.redo()
        d = reopen(self, d)
        self.assertEqual(args(d, uid)["region"], "Inside point")
        self.assertEqual(args(d, uid)["section"], source)
        self.assertEqual(len(d.active.shapes[source].Edges), 6)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 3 * (40 - 2 * pi))
        d.revise(source, elements=[*divided(6), {**circle, "x": 6}])
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 3 * (48 - 2 * pi))
        original = d.state(), d.depth
        for update in (dict(region_x=6), dict(region_x=4), dict(region_x=-1)):
            with self.subTest(update=update), self.assertRaises(ValueError):
                d.revise(uid, **update)
            self.assertEqual((d.state(), d.depth), original)
        with self.assertRaises(ValueError):
            d.revise(source, elements=divided(1))
        self.assertEqual((d.state(), d.depth), original)

    def test_revolve_datum_projection_and_moving_section(self):
        d = self.d
        source = d.create("sketch", "Bands", plane="ABS.ZX", elements=[
            dict(type="rectangle", x=0, y=4, width=6, height=8),
            dict(type="line", x=-1, y=7, x2=8, y2=7),
        ])
        datum = d.add("point", "Choose band", xyz=(5, 30, 2))
        uid = d.create("revolve", "Band", section=source, axis="ABS.Z", end=180,
                       region="Datum point", position=datum)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 3 * pi * (7**2 - 4**2))
        d = reopen(self, d)
        self.assertEqual(args(d, uid)["position"], datum)
        d.edit(datum, xyz=(9, -50, 2))
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 3 * pi * (12**2 - 7**2))
        with self.assertRaises(ValueError):
            d.edit(datum, xyz=(7, 1, 2))
        d.revise(uid, region="Inside point", region_x=2, region_y=5, position="")
        d.revise(source, plane_dy=3)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 3 * pi * (10**2 - 7**2))

    def test_sheet_and_thin_wall_use_only_picked_perimeter(self):
        d = self.d
        source = d.create("sketch", "Open cutter", plane="ABS.XY", elements=divided())
        uid = d.create("extrude", "Cell", section=source, output="Sheet", end=4,
                       region="Inside point", region_x=1, region_y=4)
        self.assertAlmostEqual(d.active.shapes[uid].Area, 2 * (5 + 8) * 4)
        d.revise(uid, output="Solid", offset_mode="Symmetric", thickness=2)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, (7 * 10 - 3 * 6) * 4)

    def test_opened_divider_must_not_expand_selected_cell(self):
        d = self.d
        source = d.create("sketch", "Cut", plane="ABS.XY", elements=divided())
        uid = d.create("extrude", "Left", section=source, end=2,
                       region="Inside point", region_x=1, region_y=4)
        before = d.state()
        with self.assertRaises(ValueError):
            d.revise(source, elements=divided(top=7.999))
        self.assertEqual(before, d.state())
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 80)

    def test_nested_region_expression_survives_reopen_and_retargeting(self):
        d = self.d
        d.parameter("Station", "length", "4 mm")
        source = d.create("sketch", "Rings", plane="ABS.XY", elements=[
            dict(type="circle", x=0, y=0, diameter=2*r) for r in (5, 8, 2)
        ])
        uid = d.create("extrude", "Ring", section=source, region="Inside point",
                       region_x="Station", region_y=0, end=2)
        d = reopen(self, d)
        self.assertEqual(args(d, uid)["region_x"], "Station")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 2 * pi * (25 - 4))
        d.parameter("Station", "length", "6 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 2 * pi * (64 - 25))
        with self.assertRaises(ValueError):
            d.parameter("Station", "length", "5 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 2 * pi * (64 - 25))

    def test_many_loops_keep_the_existing_split_limit(self):
        d = self.d
        source = d.create("sketch", "Circles", plane="ABS.XY", elements=[
            dict(type="circle", x=4*i, y=0, diameter=2) for i in range(33)
        ])
        with self.assertRaisesRegex(ValueError, "32 loops"):
            d.create("extrude", "Ring", section=source, region="Inside point",
                     region_x=0, region_y=0, end=2)


class RegionPicks(Panel):
    def open_project(self, units="mm"):
        d = Document(units)
        self.addCleanup(d.close)
        self.show(d)
        return d

    def camera(self, support="ABS.XY", scale=12):
        v = self.w.view
        v.orient(self.d.active.frames[support])
        v.scale = scale
        return v

    def pick(self, point, hover=False):
        v = self.w.view
        pos = v.project(point).toPoint()
        self.assertTrue(v.rect().contains(pos))
        if hover:
            QTest.mouseMove(v, pos)
        else:
            QTest.mouseClick(v, Qt.LeftButton, pos=pos)
        self.app.processEvents()

    def preview(self, p):
        self.assertTrue(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def overlays(self):
        return {item.uid for item in self.w.view.scene.items if item.uid.startswith("_")}

    def test_draw_profile_hover_invalid_retry_and_atomic_commit(self):
        d = self.open_project()
        before = d.state(), d.depth
        p = self.panel("extrude", end=4)
        self.click(p.begin_section)
        for element in divided():
            tool = element.pop("type")
            self.w.editor.tool(tool)
            self.w.editor.set_element(tool, **element)
        self.click(self.w.editor.ok)
        self.assertIs(self.w.editor, p)
        v = self.camera()
        self.click(p.pick_region)
        self.assertIn("_section_pick", self.overlays())
        # A previous window can leave the cursor on this exact screen pixel.
        # Enter from outside so Qt delivers a real move into the first cell.
        self.pick((14, 3, 0), hover=True)
        self.assertNotIn("_region_hover", self.overlays())
        self.pick((2, 3, 0), hover=True)
        self.assertIn("_region_hover", self.overlays())
        self.assertAlmostEqual(p.region_picker.cell.Area, 40)
        self.assertIn("40 mm²", p.feedback.text())
        revision = v.scene.revision
        self.pick((3, 4, 0), hover=True)
        self.assertEqual(v.scene.revision, revision)
        self.pick((9, 3, 0), hover=True)
        self.assertAlmostEqual(p.region_picker.cell.Area, 56)
        for point, reason in [((5, 3, 0), "boundary"), ((14, 3, 0), "outside")]:
            self.pick(point)
            self.assertIn(reason, self.w.prompt.text().lower())
            self.assertNotIn("_region_hover", self.overlays())
            self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled() or p.change)
            self.assertEqual(p.value("region"), "All")
            self.assertEqual((d.state(), d.depth), before)
        self.pick((2, 3, 0))
        self.assertEqual(p.value("region"), "Inside point")
        self.assertAlmostEqual(self.preview(p).Volume, 160)
        self.assertNotIn("_section_pick", self.overlays())
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 160)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        restored = reopen(self, d)
        self.assertAlmostEqual(restored.active.shapes[uid].Volume, 160)
        self.assertEqual(len(restored.active.shapes[args(restored, uid)["section"]].Edges), 5)

    def test_source_first_sketch_in_view_and_cancel_restores_preview(self):
        d = self.open_project()
        source = d.create("sketch", "Grid", plane="ABS.XY", elements=divided())
        self.w.sync()
        before = d.state()
        p = self.panel("extrude", end=2)
        self.camera()
        extent_options.start_region(p)
        self.pick((16, 7, 0))
        self.assertIn("curve", self.w.prompt.text().lower())
        self.pick((5, 3, 0))
        self.assertIn("_section_pick", self.overlays())
        self.pick((9, 5, 0))
        self.assertEqual(p.value("section"), source)
        self.assertAlmostEqual(self.preview(p).Volume, 112)
        previous = p.inputs()
        self.click(p.pick_region)
        self.pick((5, 5, 0))
        p.apply_now()
        self.assertEqual(before, d.state())
        self.click(p.pick_region)
        self.assertEqual(p.inputs(), previous)
        self.assertAlmostEqual(self.preview(p).Volume, 112)
        self.click(p.cancel)
        self.assertEqual(d.state(), before)

    def test_changed_revision_cannot_commit_stale_hover(self):
        d = self.open_project()
        source = d.create("sketch", "Grid", plane="ABS.XY", elements=divided())
        self.w.sync()
        p = self.panel("extrude", source, end=2)
        self.camera()
        self.click(p.pick_region)
        self.pick((2, 3, 0), hover=True)
        self.assertIn("_region_hover", self.overlays())
        d.revise(source, elements=divided(6))
        before = d.state(), d.depth
        self.pick((2, 3, 0))
        self.assertIn("reopen", self.w.prompt.text())
        self.assertFalse(p.change or p.ok.isEnabled() or p.apply.isEnabled())
        self.assertNotIn("_region_hover", self.overlays())
        p.apply_now()
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.cancel)

    def test_change_section_while_armed_never_applies_all_loops(self):
        d = self.open_project()
        first = d.create("sketch", "Small", plane="ABS.XY", elements=[divided()[0]])
        second = d.create("sketch", "With hole", plane="ABS.XY", elements=[
            divided()[0], dict(type="circle", x=5, y=4, diameter=4),
        ])
        self.w.sync()
        p = self.panel("extrude", first, end=2)
        self.camera()
        self.assertAlmostEqual(self.preview(p).Volume, 192)
        self.click(p.pick_region)
        p.set_value("section", second)
        self.assertFalse(p.change or p.ok.isEnabled() or p.apply.isEnabled())
        self.click(p.pick_region)
        self.assertEqual(p.value("section"), first)
        self.assertAlmostEqual(self.preview(p).Volume, 192)
        self.click(p.pick_region)
        p.set_value("section", second)
        self.pick((7, 4, 0))
        self.assertIn("boundary", self.w.prompt.text())
        p.set_value("end", 3)
        self.assertFalse(p.change or p.ok.isEnabled() or p.apply.isEnabled())
        self.pick((5, 4, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 12 * pi)
        self.assertEqual(p.value("section"), second)
        self.click(p.cancel)

    def test_coincident_viewport_faces_require_quick_pick(self):
        d = self.open_project()
        block = d.create("block", "Slab", length=12, width=8, height=2)
        self.w.sync()
        p = self.panel("extrude", end=3)
        self.camera()
        self.click(p.pick_region)
        self.pick((4, 3, 2))
        self.assertIn("QuickPick", self.w.prompt.text())
        self.assertFalse(p.change or p.value("section"))
        popup = self.w.popup
        self.assertEqual(len(popup.candidates), 2)
        top = next(i for i, f in enumerate(d.active.shapes[block].Faces, 1)
                   if f.normalAt(0, 0).z > 0.999)
        action = next(a for a, _ in popup.candidates if a.data() == f"{block}:Face{top}")
        popup.close()
        action.trigger()
        self.app.processEvents()
        self.assertIn("_section_pick", self.overlays())
        self.assertFalse(p.value("section"))
        self.pick((4, 3, 2))
        self.assertEqual(p.value("section"), block + ".Top")
        self.assertAlmostEqual(self.preview(p).Volume, 288)
        self.click(p.cancel)

    def test_curve_rule_toolbar_multiple_cells_and_return_to_replace(self):
        d = self.open_project()
        source = d.create("sketch", "Divider", plane="ABS.XY", elements=divided())
        self.w.sync()
        p = self.panel("extrude", source, end=3)
        self.camera()
        rule = self.w.intent.rule
        self.assertLess(rule.findData("region_toggle"), 0)
        rule.setCurrentIndex(rule.findData("region_pick"))
        self.pick((2, 3, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 120)
        self.assertGreaterEqual(rule.findData("region_toggle"), 0)
        rule.setCurrentIndex(rule.findData("region_toggle"))
        self.assertTrue(p.region_picker.toggle)
        self.pick((9, 5, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 288)
        self.assertEqual(rule.currentData(), "region_pick")
        rule.setCurrentIndex(rule.findData("region_toggle"))
        self.pick((2, 3, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 168)
        rule.setCurrentIndex(rule.findData("region_toggle"))
        rule.setCurrentIndex(rule.findData("region_pick"))
        self.assertTrue(p.region_picker.running)
        self.assertFalse(p.region_picker.toggle)
        self.pick((2, 3, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 120)
        self.click(p.cancel)
        self.assertFalse(self.w.intent.isVisible())

    def test_curve_rule_toolbar_pick_toggle_and_edit(self):
        d = self.open_project()
        source = d.create("sketch", "Divider", plane="ABS.XY", elements=divided())
        self.w.sync()
        p = self.panel("extrude", source, end=3)
        self.camera()
        rule = self.w.intent.rule
        self.assertTrue(rule.isVisible())
        region = rule.findData("region_pick")
        self.assertGreaterEqual(region, 0)
        rule.setCurrentIndex(region)
        self.assertIn("_section_pick", self.overlays())
        rule.setCurrentIndex(rule.findData("section"))
        self.assertNotIn("_section_pick", self.overlays())
        self.assertFalse(p.region_picker.running)
        rule.setCurrentIndex(region)
        self.pick((2, 3, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 120)
        self.assertEqual(rule.currentData(), "region_pick")
        uid = p.change.uid
        self.click(p.ok)
        before = d.state()
        p = self.panel("edit", uid)
        self.assertEqual(p.value("region"), "Inside point")
        self.assertAlmostEqual(self.preview(p).Volume, 120)
        self.click(p.pick_region)
        self.pick((9, 5, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 168)
        self.click(p.cancel)
        self.assertEqual(d.state(), before)

    def test_open_source_ambiguous_click_and_edge_on_camera(self):
        d = self.open_project()
        line = d.create("sketch", "Open", plane="ABS.XY", elements=[divided()[1]])
        rings = d.create("sketch", "Circles", plane="ABS.XY", elements=[
            dict(type="circle", x=x, y=0, diameter=10) for x in (-3, 3)
        ])
        self.w.sync()
        p = self.panel("extrude", line, end=2, output="Sheet")
        self.assertTrue(p.change)
        self.click(p.pick_region)
        self.assertFalse(p.change)
        self.assertIn("enclose", self.w.prompt.text())
        self.w.select(rings)
        self.camera("ABS.ZX")
        self.pick((0, 0, 0))
        self.assertIn("Turn the view", self.w.prompt.text())
        self.camera()
        self.pick((0, 4, 0))
        self.assertIn("boundary", self.w.prompt.text())
        self.assertFalse(p.change)
        self.pick((0, 0, 0), hover=True)
        self.assertIn("_region_hover", self.overlays())
        self.assertTrue(all(isinstance(e.Curve, Part.Circle) for e in p.region_picker.cell.Edges))
        self.click(p.cancel)
        self.assertNotIn("_section_pick", self.overlays())
        self.assertNotIn("_region_hover", self.overlays())

    def test_no_prior_section_then_pick_named_face(self):
        d = self.open_project()
        block = d.create("block", "Slab", length=12, width=8, height=2)
        self.w.sync()
        p = self.panel("extrude", end=3)
        self.assertFalse(p.value("section"))
        self.camera()
        self.click(p.pick_region)
        self.assertFalse(p.ok.isEnabled())
        self.w.select(block)
        self.assertIn("planar face", self.w.prompt.text())
        top = next(i for i, f in enumerate(d.active.shapes[block].Faces, 1)
                   if f.normalAt(0, 0).z > 0.999)
        self.w.select(f"{block}:Face{top}")
        self.assertIn("_section_pick", self.overlays())
        self.pick((4, 3, 2))
        self.assertEqual(p.value("section"), block + ".Top")
        self.assertEqual(p.value("region"), "Inside point")
        self.assertAlmostEqual(self.preview(p).Volume, 288)
        self.click(p.cancel)

    def test_revolve_pick_in_inches_keeps_local_units_after_reopen(self):
        d = self.open_project("in")
        source = d.create("sketch", "Bands", plane="ABS.ZX", elements=[
            dict(type="rectangle", x=0, y=0.25, width=0.5, height=1),
            dict(type="line", x=-1, y=0.75, x2=1, y2=0.75),
        ])
        self.w.sync()
        p = self.panel("revolve", selected=source, axis="ABS.Z", end=180)
        v = self.camera("ABS.ZX", 8)
        self.click(p.pick_region)
        self.pick((12.7, 0, 6.35), hover=True)
        self.assertIn("0.25 in²", p.feedback.text())
        self.pick((12.7, 0, 6.35))
        self.assertEqual(p.value("region"), "Inside point", self.w.prompt.text())
        expected = 0.5 * pi * (0.75**2 - 0.25**2) * 0.5 * 25.4**3
        self.assertAlmostEqual(self.preview(p).Volume, expected)
        uid = p.change.uid
        self.click(p.ok)
        restored = reopen(self, d)
        self.assertEqual(restored.units, "in")
        local = args(restored, uid)
        for key, mm in (("region_x", 6.35), ("region_y", 12.7)):
            value = restored.result.quantities.read(local[key], "length")
            self.assertLessEqual(abs(value - mm), 0.51 / v.scale)
        self.assertAlmostEqual(restored.active.shapes[uid].Volume, expected)
        restored.revise(source, plane_dy=0.25)
        self.assertAlmostEqual(restored.active.shapes[uid].Volume,
                               0.5 * pi * (1 - 0.5**2) * 0.5 * 25.4**3)
