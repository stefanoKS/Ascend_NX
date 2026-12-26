"""Cell unions and section editing for M010 and M011, with synthetic sketches."""

from math import pi
import unittest

import Part

from core.model import Document
from tests.selection_rules import test_sweep_regions as previous


def bands(a=3, b=8):
    return [previous.divided()[0], previous.divided(a)[1], previous.divided(b)[1]]


class Regions(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def sketch(self, elements, plane="ABS.XY"):
        return self.d.create("sketch", "Cells", elements=elements, plane=plane)

    def measure(self, uid, volume, count=1):
        shape = self.d.active.shapes[uid]
        self.assertTrue(shape.isValid())
        shape.check(True)
        self.assertAlmostEqual(shape.Volume, volume, 5)
        self.assertEqual(len(shape.Solids), count)
        return shape

    def test_adjacent_detached_all_and_sheet_without_internal_seams(self):
        d = self.d
        src = self.sketch(bands())
        w = d.create("extrude", "Regions", section=src, region="Inside point", region_x=2,
                     region_y=4, region_points=[[5, 4]], end=3)
        self.measure(w, 8*8*3)
        d.revise(w, output="Sheet")
        self.assertAlmostEqual(d.active.shapes[w].Area, 32*3)
        d.revise(w, output="Solid", region_points=[[10, 4]])
        self.measure(w, (3+4)*8*3, 2)
        d.revise(w, region_points=[[10, 4], [5, 2]])
        self.measure(w, 12*8*3)
        d.undo()
        self.measure(w, (3+4)*8*3, 2)

    def test_duplicate_missing_malformed_and_moved_divider_are_atomic(self):
        d = self.d
        src = self.sketch(bands())
        d.parameter("Probe", "length", "5 mm")
        w = d.create("extrude", "Cells", section=src, region="Inside point", region_x=2,
                     region_y=4, region_points=[["Probe", "0.1 in"]], end=3)
        self.measure(w, 192)
        before = d.state(), d.depth
        for rows in ([[2, 3]], [[3, 3]], [[19, 4]], [[1]], [[False, 8]], [[5, 4]] * 128):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "[Rr]egion"):
                d.revise(w, region_points=rows)
            self.assertEqual((d.state(), d.depth), before)
        for elements in (bands(5), bands(6), previous.divided(8)):
            with self.assertRaisesRegex(ValueError, "Region 2"):
                d.revise(src, elements=elements)
            self.assertEqual((d.state(), d.depth), before)
        with self.assertRaises(ValueError):
            d.revise(w, region="All")
        d = self.d = previous.reopen(self, d)
        self.measure(w, 192)
        d.revise(src, elements=bands(3, 9))
        self.measure(w, 216)
        d.parameter("Probe", "length", "10 mm")
        self.measure(w, 144, 2)
        d.undo()
        self.measure(w, 216)

    def test_rings_nested_fill_and_intersecting_arcs(self):
        d = self.d
        src = self.sketch([dict(type="circle", x=0, y=0, diameter=2*r) for r in (2, 4, 6)])
        w = d.create("extrude", "Rings", section=src, region="Inside point", region_x=0,
                     region_y=0, region_points=[[5, 0]], end=2)
        self.measure(w, (4 + 36 - 16)*pi*2, 2)
        d.revise(w, region_points=[[3, 0]])
        self.measure(w, 16*pi*2)
        d.revise(w, region_points=[[3, 0], [5, 0]])
        self.measure(w, 36*pi*2)
        d.revise(src, elements=[dict(type="circle", x=3, y=0, diameter=12),
                                previous.divided(2, 10)[1] | {"y": -10},
                                previous.divided(4, 10)[1] | {"y": -10}])
        shape = self.measure(w, 36*pi*2)
        self.assertTrue(any(isinstance(f.Surface, Part.Cylinder) for f in shape.Faces))

    def test_revolve_separated_bands_merge_and_reopen(self):
        d = self.d
        src = self.sketch([dict(type="rectangle", x=0, y=2, width=6, height=10),
                           *(dict(type="line", x=-1, y=y, x2=8, y2=y) for y in (5, 8))], "ABS.ZX")
        uid = d.create("revolve", "Twin bands", section=src, axis="ABS.Z", end=180,
                       region="Inside point", region_x=2, region_y=3, region_points=[[3, 9]])
        self.measure(uid, 3*pi*(25-4+144-64), 2)
        d = self.d = previous.reopen(self, d)
        d.revise(uid, region_points=[["3 mm", "6 mm"]], end=90)
        self.measure(uid, 1.5*pi*(64-4))
        d.undo()
        self.measure(uid, 3*pi*(25-4+144-64), 2)

    def test_combined_profile_subtract_and_invalid_point_contact(self):
        d = self.d
        block = d.create("block", "Stock", length=12, width=8, height=4)
        src = self.sketch(bands())
        w = d.create("extrude", "Cut", section=src, region="Inside point", region_x=2,
                     region_y=2, region_points=[[10, 6]], end=3, target=block, boolean="Subtract")
        self.measure(w, 384-168)
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(src, elements=[*previous.divided(5), dict(type="line", x=-1, y=4, x2=13, y2=4)])
        self.assertEqual((d.state(), d.depth), before)


class CellPicks(previous.Panel):
    open_project = previous.RegionPicks.open_project
    camera = previous.RegionPicks.camera
    pick = previous.RegionPicks.pick
    preview = previous.RegionPicks.preview
    overlays = previous.RegionPicks.overlays

    def test_toggle_highlight_active_replace_cancel_native_and_undo(self):
        d = self.open_project()
        src = d.create("sketch", "Regions", plane="ABS.XY", elements=bands())
        self.w.sync()
        before = d.state(), d.depth
        p = self.panel("extrude", src, end="Rise = 3 mm")
        v = self.camera()
        r = p.region_cells
        self.click(p.pick_region)
        self.pick((1, 3, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 72)
        self.assertTrue(r.toggle.isVisible())
        self.click(r.toggle)
        self.assertIn("_region_selected_1", self.overlays())
        self.pick((10, 2, 0), hover=True)
        self.assertIn("_region_hover", self.overlays())
        self.assertIn("Add cell", p.feedback.text())
        stamp = v.scene.revision
        self.pick((9, 4, 0), hover=True)
        self.assertEqual(v.scene.revision, stamp)
        self.pick((8, 4, 0))
        self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled() or p.change)
        self.assertIn("boundary", p.feedback.text())
        self.pick((10, 2, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 168)
        self.assertEqual(r.active, 1)
        self.assertIn("mm", p.proposed["region_points"][0][0])
        self.assertEqual(p.proposed["end"], "Rise")
        self.click(p.pick_region)
        self.pick((1, 2, 0))
        self.assertIn("already", p.feedback.text())
        self.pick((5, 2, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 192)
        self.click(r.toggle)
        self.pick((1, 2, 0), hover=True)
        self.assertIn("Remove region 1", p.feedback.text())
        self.click(p.pick_region)
        self.assertAlmostEqual(self.preview(p).Volume, 192)
        self.assertFalse(any(k.startswith("_region_") for k in self.overlays()))
        self.assertEqual(before, (d.state(), d.depth))
        uid = p.change.uid
        self.click(p.ok)
        fresh = previous.reopen(self, d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, 192)
        self.assertEqual(previous.args(fresh, uid)["end"], "Rise")
        p = self.panel("edit", uid)
        self.camera()
        r = p.region_cells
        self.assertEqual(r.list.count(), 2)
        self.click(r.toggle)
        self.pick((1, 3, 0))
        self.assertNotIn("region_points", p.proposed)
        self.assertAlmostEqual(self.preview(p).Volume, 120)
        self.click(r.toggle)
        self.pick((4, 2, 0))
        self.assertFalse(p.change)
        self.assertIn("Keep one", p.feedback.text())
        self.click(p.pick_region)
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 192)
        d.undo()
        self.assertEqual(before, (d.state(), d.depth))

    def test_numeric_secondary_coordinate_repair_keeps_tools_and_targets(self):
        d = self.open_project()
        d.parameter("Station", "length", "10 mm")
        block = d.create("block", "Stock", length=12, width=8, height=5)
        src = d.create("sketch", "Regions", plane="ABS.XY", elements=bands())
        self.w.sync()
        p = self.panel("extrude", src, region="Inside point", region_x=1, region_y=2,
                       boolean="Subtract", target=block, end=2)
        self.camera()
        self.click(p.region_cells.toggle)
        stock = next(i for i in self.w.view.scene.items if i.uid == block)
        self.assertLess(stock.opacity, .5)
        self.assertEqual(self.w.scene_ids[block].get("opacity", 1), 1)
        self.pick((5, 4, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 480-128)
        r = p.region_cells
        self.assertTrue(r.x.isVisible())
        self.assertFalse(p.fields["region_x"].isVisible())
        for n in ("3 mm", "1 mm", "50 mm", "0.5 deg"):
            r.x.setText(n)
            self.assertFalse(p.ok.isEnabled() or p.apply.isEnabled() or p.change)
            self.assertIn("Region 2", p.feedback.text())
        r.x.setText("Station")
        r.y.setText("0.1 in")
        self.assertAlmostEqual(self.preview(p).Volume, 480-112)
        self.assertEqual(p.proposed["target"], block)
        self.assertEqual(p.proposed["region_points"], [["Station", "0.1 in"]])
        self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
        uid = p.change.uid
        self.click(p.ok)
        p = self.panel("edit", uid)
        r = p.region_cells
        r.list.setCurrentIndex(1)
        self.assertEqual(r.x.text(), "Station")
        self.click(r.remove)
        self.assertAlmostEqual(self.preview(p).Volume, 480-48)
        self.assertNotIn("region_points", p.proposed)
        self.click(p.ok)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 480-112)

    def test_repick_only_failed_row_and_block_stale_section_members(self):
        d = self.open_project()
        src = d.create("sketch", "Grid", plane="ABS.XY", elements=bands())
        curve = d.create("curve_circle", "Spare", x=18, radius=1)
        self.w.sync()
        before = d.state(), d.depth
        p = self.panel("extrude", src, region="Inside point", region_x=1, region_y=2, end=2)
        self.camera()
        r = p.region_cells
        self.click(r.toggle)
        self.pick((5, 4, 0))
        r.x.setText("8 mm")
        self.assertFalse(p.change)
        self.click(p.pick_region)
        self.assertIn("_region_selected_1", self.overlays())
        self.assertNotIn("_region_selected_2", self.overlays())
        self.pick((10, 4, 0))
        self.assertEqual(p.value("region_x"), "1")
        self.assertAlmostEqual(self.preview(p).Volume, 112)
        self.click(r.toggle)
        p.set_value("sections", [curve])
        self.pick((5, 4, 0))
        self.assertIn("members changed", self.w.prompt.text())
        self.assertFalse(p.ok.isEnabled() or p.change)
        self.click(p.pick_region)
        self.assertAlmostEqual(self.preview(p).Volume, 112)
        self.click(p.cancel)
        self.assertEqual(before, (d.state(), d.depth))

    def test_nested_caller_and_several_disjoint_curves(self):
        d = self.open_project()
        before = d.state(), d.depth
        p = self.panel("extrude", end=2)
        self.click(p.begin_section)
        for item in bands():
            kind = item.pop("type")
            self.w.editor.tool(kind)
            self.w.editor.set_element(kind, **item)
        self.click(self.w.editor.ok)
        self.assertIs(self.w.editor, p)
        self.camera()
        self.click(p.pick_region)
        self.pick((2, 2, 0))
        self.click(p.region_cells.toggle)
        self.pick((10, 5, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 112)
        self.click(p.ok)
        self.assertEqual(d.depth, before[1]+1)
        d.undo()
        self.assertEqual(before, (d.state(), d.depth))
        left = d.create("curve_circle", "A", x=-5, radius=2)
        right = d.create("curve_circle", "B", x=5, radius=3)
        self.w.sync()
        p = self.panel("extrude", left, sections=[right], end=2)
        self.camera()
        self.click(p.pick_region)
        self.pick((-5, 0, 0))
        self.click(p.region_cells.toggle)
        self.pick((5, 0, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 26*pi)
        self.assertEqual(p.proposed["sections"], [right])

    def test_revolve_inches_and_cancel_active_pick(self):
        d = self.open_project("in")
        src = d.create("sketch", "Bands", plane="ABS.ZX", elements=[
            dict(type="rectangle", x=0, y=.25, width=.5, height=1),
            dict(type="line", x=-1, y=.75, x2=1, y2=.75)])
        self.w.sync()
        p = self.panel("revolve", src, axis="ABS.Z", end=180)
        self.camera("ABS.ZX", 8)
        self.click(p.pick_region)
        self.pick((12.7, 0, 6.35))
        self.click(p.region_cells.toggle)
        self.pick((25.4, 0, 6.35))
        expected = .25*pi*(1.25**2 - .25**2)*25.4**3
        self.assertAlmostEqual(self.preview(p).Volume, expected)
        self.assertTrue(all(n.endswith(" in") for n in p.proposed["region_points"][0]))
        uid = p.change.uid
        self.click(p.ok)
        fresh = previous.reopen(self, d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, expected)
        p = self.panel("edit", uid)
        self.click(p.region_cells.toggle)
        self.click(p.cancel)
        self.assertFalse(any(k.startswith("_region_") for k in self.overlays()))
        self.assertAlmostEqual(d.active.shapes[uid].Volume, expected)
