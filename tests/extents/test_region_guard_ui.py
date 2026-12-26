"""A pick protects the intended material until the user explicitly retargets it."""
from math import pi
from FreeCAD import Vector
from PySide6.QtCore import QPointF

from tests.selection_rules import test_sweep_regions as base
from .test_region_discovery import plate


class PickedMaterial(base.Panel):
    open_project = base.RegionPicks.open_project
    pick = base.RegionPicks.pick
    preview = base.RegionPicks.preview

    def camera(self, scale):
        v = base.RegionPicks.camera(self, scale=scale)
        v.focus = (20., 12., 0.)
        # Align integer millimetres with pixels on odd-sized viewports too.
        v.pan = QPointF((v.width() % 2) / 2, (v.height() % 2) / 2)
        return v

    def test_shift_divider_by_two_tenths_preserves_the_right_slab_or_rejects(self):
        d = self.open_project()
        d.parameter("SplitX", "length", "19.9 mm")
        source = d.create("sketch", "Two bays", plane="ABS.XY", elements=plate("SplitX")[:2])
        self.w.sync()
        p = self.panel("extrude", source, end=5)
        self.camera(scale=12)
        self.click(p.pick_region)
        self.pick((20, 6, 0))
        self.assertAlmostEqual(self.preview(p).Volume, 2412)
        self.assertAlmostEqual(self.preview(p).BoundBox.XMin, 19.9)
        uid = p.change.uid
        self.click(p.ok)
        d = base.reopen(self, d)
        original = base.args(d, uid)
        self.assertEqual(d.result.quantities.read(original["region_x"], "length"), 20)
        self.assertEqual(len(original["region_guards"]), 1)
        self.assertTrue(original["region_guards"][0])
        saved = d.state(), d.depth
        for new in ["20 mm", "20.1 mm"]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                d.parameter("SplitX", "length", new)
            self.assertEqual((d.state(), d.depth), saved)
            slab = d.active.shapes[uid]
            self.assertAlmostEqual(slab.Volume, 2412)
            self.assertAlmostEqual(slab.CenterOfMass.x, 29.95)
            self.assertTrue(slab.isInside(Vector(30, 6, 2.5), 1e-6, True))
            self.assertFalse(slab.isInside(Vector(4, 6, 2.5), 1e-6, True))
        d.parameter("SplitX", "length", "19.8 mm")
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 2424)
        self.assertEqual(base.args(d, uid), original)
        d.undo()
        self.assertEqual((d.state(), d.depth), saved)

    def test_move_a_hole_remove_a_divider_or_deliberately_repick(self):
        d = self.open_project()
        source = d.create("sketch", "Two bays", plane="ABS.XY", elements=plate())
        self.w.sync()
        p = self.panel("extrude", source, end=5)
        self.camera(scale=10)
        self.click(p.pick_region)
        self.pick((11, 12, 0))
        a = p.change.uid
        self.click(p.ok)
        state = d.state(), d.depth
        before = base.args(d, a)["region_guards"]
        for els in ([plate()[0], plate()[2]], plate()[:2], [*plate()[:2], dict(plate()[2], x=11)]):
            with self.subTest(els=els), self.assertRaises(ValueError):
                d.revise(source, elements=els)
            self.assertEqual((d.state(), d.depth), state)
        p = self.panel("edit", a)
        self.assertEqual(p.proposed["region_guards"], before)
        p.set_value("end", 6)
        self.assertEqual(p.proposed["region_guards"], before)
        self.camera(scale=10)
        self.click(p.pick_region)
        self.pick((30, 10, 0))
        self.assertNotEqual(p.proposed["region_guards"], before)
        self.assertAlmostEqual(self.preview(p).Volume, 3456)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), state)
        p = self.panel("edit", a)
        self.camera(scale=10)
        self.click(p.pick_region)
        self.pick((30, 10, 0))
        self.click(p.ok)
        self.assertAlmostEqual(d.active.shapes[a].Volume, 2880)
        d.revise(source, elements=plate(17))
        self.assertAlmostEqual(d.active.shapes[a].Volume, 2760)
        restored = base.reopen(self, d)
        self.assertAlmostEqual(restored.active.shapes[a].Volume, 2760)
        self.assertNotEqual(base.args(restored, a)["region_guards"], before)

    def test_removing_or_typing_a_cell_does_not_retarget_the_others(self):
        d = self.open_project()
        source = d.create("sketch", "Split plate", plane="ABS.XY", elements=plate())
        self.w.sync()
        p = self.panel("extrude", source, end=5)
        self.camera(scale=10)
        r = p.region_cells
        self.click(p.pick_region)
        self.pick((11, 6, 0))
        first = p.proposed["region_guards"][0]
        self.click(r.toggle)
        self.pick((30, 6, 0))
        second = p.proposed["region_guards"][1]
        self.assertNotEqual(first, second)
        self.assertAlmostEqual(self.preview(p).Volume, (40*24-9*pi)*5)
        r.x.setText("32 mm")
        self.app.processEvents()
        self.assertEqual(p.proposed["region_guards"], [first, None])
        self.click(p.pick_region)
        self.pick((30, 7, 0))
        self.assertEqual(p.proposed["region_guards"], [first, second])
        r.list.setCurrentIndex(0)
        self.app.processEvents()
        self.click(r.remove)
        self.assertEqual(p.proposed["region_guards"], [second])
        self.assertNotIn("region_points", p.proposed)
        self.assertAlmostEqual(self.preview(p).Volume, 2880)
        p.set_value("region_x", "12 mm")
        self.app.processEvents()
        self.assertNotIn("region_guards", p.proposed)
        self.assertAlmostEqual(self.preview(p).Volume, (16*24-9*pi)*5)
        self.click(p.cancel)

    def test_old_coordinate_feature_has_no_implicit_guard_until_repick(self):
        d = self.open_project()
        source = d.create("sketch", "Split plate", plane="ABS.XY", elements=plate())
        uid = d.create("extrude", "Legacy", section=source, region="Inside point",
                       region_x="11 mm", region_y="6 mm", end=5)
        self.w.sync()
        p = self.panel("edit", uid)
        self.assertNotIn("region_guards", p.proposed)
        self.camera(scale=10)
        self.click(p.pick_region)
        self.pick((11, 6, 0))
        self.click(p.ok)
        self.assertEqual(len(base.args(d, uid)["region_guards"]), 1)
        d.undo()
        self.assertNotIn("region_guards", base.args(d, uid))
