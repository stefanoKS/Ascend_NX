"""Live edge-rule preselection, point hover and regeneration through both sweeps."""

from math import sqrt, pi
from time import perf_counter
from unittest.mock import patch

import Part
from FreeCAD import Vector

from core.design import packed_shape
from tests.selection_rules import test_sweep_regions as old
from ui.commands.extents import extent_options
from .test_nx_cells import bands


def elbow(rise=1):
    return Part.makePolygon([Vector(0, 0, 0), Vector(4, 0, 0),
                             Vector(8, rise, 0), Vector(8, 5, 0)])


class Rules(old.Panel):
    open_project = old.RegionPicks.open_project
    camera = old.RegionPicks.camera
    pick = old.RegionPicks.pick
    preview = old.RegionPicks.preview

    def test_tangent_hover_angle_formula_regrowth_and_undo(self):
        d = self.open_project()
        wire = d.create("imported", "Bend", brep=packed_shape(elbow()))
        self.w.sync()
        before = d.state(), d.depth
        p = self.panel("extrude", end=2, output="Sheet", extent_rule="Tangent")
        v = self.camera()
        self.click(p.extent_rows["section_keys"].select)
        self.assertTrue(p.fields["angle"].isVisible())
        p.set_value("angle", "BreakAngle = 15 deg")
        self.pick((2, 0, 0), hover=True)
        self.assertIn((wire, "seed", (), (1,)), v.selection_marks,
                      (p.active, v.hover, self.w.filter.currentData(), self.w.prompt.text(),
                       v.scene.hits(v, v.project((2, 0, 0)), "edge")))
        self.assertIn((wire, "related", (), (2,)), v.selection_marks)
        self.assertFalse(p.value("section_keys"))
        self.pick((2, 0, 0))
        self.assertAlmostEqual(self.preview(p).Area, 2*(4+sqrt(17)))
        self.assertEqual(p.proposed["section_rule"], "Tangent")
        self.assertEqual(p.proposed["angle"], "BreakAngle")
        self.assertEqual(p.extent_rows["section_keys"].count.text(), "(2)")
        p.set_value("angle", "91 deg")
        self.assertFalse(p.change or p.ok.isEnabled())
        p.set_value("angle", "10 deg")
        self.assertAlmostEqual(self.preview(p).Area, 8)
        p.set_value("extent_rule", "Connected")
        p.fields["extent_rule"].activated.emit(p.fields["extent_rule"].currentIndex())
        self.assertTrue(any(i.preview for i in v.scene.items))
        self.assertAlmostEqual(self.preview(p).Area, 2*(8+sqrt(17)))
        self.assertNotIn("angle", p.proposed)
        p.set_value("extent_rule", "Tangent")
        p.set_value("angle", "BreakAngle = 15 deg")
        uid = p.change.uid
        self.assertEqual(before, (d.state(), d.depth))
        self.click(p.ok)
        self.assertFalse(v.selection_marks)
        p = self.panel("edit", uid)
        self.assertEqual(p.value("extent_rule"), "Tangent")
        self.assertEqual(p.value("angle"), "BreakAngle")
        self.assertAlmostEqual(self.preview(p).Area, 2*(4+sqrt(17)))
        self.click(p.cancel)
        fresh = old.reopen(self, d)
        fresh.revise(wire, brep=packed_shape(elbow(2)))
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 8)
        fresh.parameter("BreakAngle", "angle", "30 deg")
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 2*(4+sqrt(20)))
        fresh.undo()
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 8)

    def test_connected_edges_plus_extra_curves_toggle_seed_and_pick_cells(self):
        d = self.open_project()
        shape = Part.makePlane(12, 8)
        uid = d.create("imported", "Sheet edges", brep=packed_shape(shape))
        cuts = d.create("sketch", "Cuts", elements=bands()[1:], plane="ABS.XY")
        self.w.sync()
        p = self.panel("extrude", end=2, extent_rule="Connected")
        v = self.camera()
        self.click(p.extent_rows["section_keys"].select)
        self.pick((5, 0, 0), hover=True)
        self.assertEqual(sum(len(indices) for owner, _, _, indices in v.selection_marks
                             if owner == uid), 4)
        self.pick((5, 0, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 192)
        self.assertEqual(p.edge_hover.count, 4)
        self.assertTrue(p.proposed["keep_inputs"])
        self.click(p.extent_rows["section_keys"].select)
        self.pick((5, 0, 0))
        self.assertFalse(p.value("section_keys") or p.change)
        self.pick((5, 0, 0))
        p.set_value("sections", [cuts])
        self.click(p.pick_region)
        self.pick((1, 2, 0))
        self.click(p.region_cells.toggle)
        self.pick((11, 2, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 112)
        feature = p.change.uid
        self.click(p.ok)
        fresh = old.reopen(self, d)
        self.assertAlmostEqual(fresh.active.shapes[feature].Volume, 112)
        self.assertEqual(set(fresh.active.parents[feature]), {uid, cuts})
        fresh.revise(cuts, elements=bands(4, 7)[1:])
        self.assertAlmostEqual(fresh.active.shapes[feature].Volume, 144)

    def test_revolve_connected_curve_restore_rule_and_filter(self):
        d = self.open_project()
        ring = d.create("sketch", "Ring", plane="ABS.ZX", elements=[
            dict(type="rectangle", x=0, y=3, width=4, height=2)])
        self.w.sync()
        initial = self.w.filter.currentData()
        p = self.panel("revolve", axis="ABS.Z", end=180, extent_rule="Connected")
        self.camera("ABS.ZX")
        self.click(p.extent_rows["section_keys"].select)
        self.w.select(ring + ":Edge1")
        self.assertAlmostEqual(self.preview(p).Volume, 2*pi*(25-9))
        self.assertEqual(p.edge_hover.count, 4)
        self.click(p.pick_region)
        self.pick((4, 0, 2))
        self.assertAlmostEqual(self.preview(p).Volume, 32*pi)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(initial, self.w.filter.currentData())
        p = self.panel("edit", uid)
        self.assertEqual(p.value("extent_rule"), "Connected")
        self.assertEqual(p.edge_hover.count, 4)
        self.click(p.cancel)

    def test_hover_broad_phase_reuses_partition_and_click_rechecks(self):
        d = self.open_project()
        rows = [dict(type="circle", x=4*x, y=4*y, diameter=3)
                for x in range(6) for y in range(5)]
        src = d.create("sketch", "Circles", plane="ABS.XY", elements=rows)
        self.w.sync()
        p = self.panel("extrude", src, end=3)
        v = self.camera(scale=10)
        self.click(p.pick_region)
        profile = p.region_picker.profile
        self.assertEqual(len(profile.cells), 30)
        with patch.object(profile, "pick", wraps=profile.pick) as full:
            self.pick((0, 0, 0), hover=True)
            stamp = v.scene.revision
            positions = [v.project(((i % 17-8)/10, ((i*7) % 17-8)/10, 0)).toPoint()
                         for i in range(250)]
            start = perf_counter()
            for pos in positions:
                self.assertTrue(extent_options.hover_region(p, pos))
            elapsed = perf_counter()-start
            print(f"30 circles, 250 warm hovers {elapsed*1000:.3f} ms")
            self.assertEqual(v.scene.revision, stamp)
            self.assertEqual(full.call_count, 1)
            self.pick((1.5, 0, 0), hover=True)
            self.assertIsNone(p.region_picker.cell)
            self.pick((.2, 0, 0))
            self.assertEqual(full.call_count, 2)
        self.assertAlmostEqual(self.preview(p).Volume, 3*pi*1.5**2)
