"""Check seam contact, intermittent spacing, laps and retained material."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assembly import actions, links
from core.geometry_datums import edge_token
from core.model import Document
from structures.schedule import cuts


class WeldGeometry(unittest.TestCase):
    def setUp(self):
        self.d = d = Document()
        self.addCleanup(d.close)
        self.base = d.create("block", "Plate", length=100, width=60, height=4)

    def seam(self, cylinder=False):
        d = self.d
        if cylinder:
            wall = d.create("cylinder", "Pipe", x=50, y=30, z=4, diameter=30, height=28)
        else:
            wall = d.create("block", "Web", length=80, width=4, height=28, x=10, y=28, z=4)
        shape = d.active.shapes[wall]
        seed = next(
            edge_token(shape, f"Edge{i}")
            for i, e in enumerate(shape.Edges, 1)
            if e.BoundBox.XLength > 20 and abs(e.CenterOfMass.z - 4) < 1e-6
        )
        return dict(source=wall, other=self.base, edge_seed=seed, support="Top")

    def lap(self):
        d = self.d
        upper = d.create(
            "frame_member",
            "Plate B",
            section_type="Flat bar",
            width=50,
            height=2,
            points=[[10, 30, 5], [90, 30, 5]],
        )
        return dict(target=upper, other=self.base, face="Bottom", support="Top", x=20, y=18)

    def invalid(self, op, args, **updates):
        d = self.d
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.create(op, "Bad", **{**args, **updates})
        self.assertEqual((d.state(), d.depth), before)

    def readback(self, d, folder):
        path = Path(folder, "Joint.FCStd")
        d.save(path)
        restored = Document.open(path)
        self.addCleanup(restored.close)
        self.assertEqual(d.active.structures, restored.active.structures)
        restored.export_step(path.with_suffix(".stp"))
        imported, _ = Document.from_step(path.with_suffix(".stp"))
        self.addCleanup(imported.close)
        pieces = [s for item in imported.model.scene() for s in item["shape"].Solids]
        self.assertTrue(all(s.isValid() for s in pieces))
        return pieces

    def test_t_joint_associative_intervals_reverse_edit_and_step(self):
        d = self.d
        args = self.seam()
        d.parameter("Leg", "length", 4)
        weld = d.create("fillet_weld", "Root", **args, first_leg="Leg", second_leg=3)
        self.assertAlmostEqual(d.active.shapes[weld].Volume, 480)
        self.assertEqual(len(d.active.outputs), 3)
        d.revise(args["source"], length=75)
        self.assertAlmostEqual(d.active.shapes[weld].Volume, 450)
        d.revise(weld, intermittent=True, segment_length=12, pitch=20, start_gap=6, end_gap=3)
        beads = d.active.shapes[weld].Solids
        self.assertEqual(len(beads), 3)
        self.assertAlmostEqual(beads[0].distToShape(beads[1])[0], 8)
        self.assertAlmostEqual(sum(s.Volume for s in beads), 216)
        old = d.state()
        d.revise(weld, reverse=True)
        self.assertAlmostEqual(
            (d.active.shapes[weld].Solids[0].CenterOfMass - beads[0].CenterOfMass).Length, 51
        )
        d.undo()
        self.assertEqual(d.state(), old)
        d.parameter("Leg", "length", 2)
        self.assertAlmostEqual(d.active.shapes[weld].Volume, 108)
        with TemporaryDirectory() as folder:
            solids = self.readback(d, folder)
            self.assertEqual(len(solids), 5)
            self.assertAlmostEqual(
                sum(s.Volume for s in solids), 100 * 60 * 4 + 75 * 4 * 28 + 108, places=4
            )

    def test_complete_and_intermittent_circular_seam(self):
        d = self.d
        args = self.seam(cylinder=True)
        weld = d.create("fillet_weld", "Ring", **args)
        # Right triangle area 4.5, centroid radius 16.
        self.assertAlmostEqual(d.active.shapes[weld].Volume, 4.5 * 2 * pi * 16)
        d.revise(weld, intermittent=True, reverse=True, count=3, pitch=20, segment_length=10)
        self.assertEqual(len(d.active.shapes[weld].Solids), 3)
        self.assertAlmostEqual(d.active.shapes[weld].Volume, 4.5 * 30 * 16 / 15)
        before = d.state()
        with self.assertRaises(ValueError):
            d.revise(args["source"], diameter=40)
        self.assertEqual(d.state(), before)

    def test_refuses_unsupported_beads_including_a_hole_under_the_weld(self):
        d = self.d
        args = self.seam()
        for changes in [
            dict(first_leg=29),
            dict(second_leg=45),
            dict(support="Bottom"),
            dict(first_leg=0),
            dict(start_gap=50, end_gap=31),
            dict(other=args["source"]),
            dict(edge_seed=""),
            dict(intermittent=True, segment_length=20, pitch=20),
            dict(intermittent=True, segment_length=20, pitch=21, count=5),
            dict(intermittent=True, count=65),
        ]:
            with self.subTest(**changes):
                self.invalid("fillet_weld", args, **changes)
        # Straddling a through void fails even though endpoints and root line fit.
        hole = d.create(
            "hole",
            "Gap",
            target=self.base,
            plane=self.base + ".Top",
            x=60,
            y=26,
            diameter=1,
            through=True,
        )
        self.invalid("fillet_weld", args, other=hole)
        d.revise(args["source"], z=4.1)
        self.invalid("fillet_weld", args, other=hole)

    def test_pocketed_spot_grid_retains_volume_and_pre_weld_stock(self):
        d = self.d
        args = self.lap()
        before = d.state()
        c = d.plan_feature("spot_weld", "Spots", {**args, "count": 3, "rows": 2, "clearance": 1})
        self.assertEqual(d.state(), before)
        self.assertEqual(len(c.model.parts[d.target].shapes[c.uid].Solids), 8)
        uid = d.commit(c)
        self.assertEqual(list(d.active.outputs), [uid])
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 32000)
        self.assertAlmostEqual(d.active.structures[uid]["volume"], 6 * pi * 2.5**2 * 2)
        self.assertEqual(cuts(d.model)[0]["uid"], args["target"])
        self.assertAlmostEqual(cuts(d.model)[0]["volume"], 8000)
        self.invalid("spot_weld", args)
        d.revise(uid, count=2, rows=1, angle=90, depth_b=2)
        self.assertAlmostEqual(d.active.structures[uid]["volume"], 2 * pi * 2.5**2 * 3)
        d.undo()
        with TemporaryDirectory() as folder:
            pieces = self.readback(d, folder)
            self.assertEqual(len(pieces), 8)
            self.assertAlmostEqual(sum(s.Volume for s in pieces), 32000, places=4)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_spot_refuses_overlap_bad_contact_and_nonphysical_inputs(self):
        d = self.d
        args = self.lap()
        for changes in [
            dict(x=11),
            dict(x=13, clearance=1),
            dict(depth_a=3),
            dict(depth_b=5),
            dict(face="Top"),
            dict(support="Front"),
            dict(count=2, pitch=5),
            dict(rows=3, row_pitch=4),
            dict(rows=9, count=8),
            dict(diameter=-1),
            dict(angle="3 mm"),
        ]:
            with self.subTest(**changes):
                self.invalid("spot_weld", args, **changes)
        construction = d.commit(
            d.plan_feature(
                "block", "Reference", dict(length=100, width=60, height=4), construction=True
            )
        )
        with self.assertRaisesRegex(ValueError, "active local"):
            d.create("spot_weld", "Construction", **dict(args, other=construction))
        path = d.commit(actions.add_component(d, "Remote"))
        d.make_work_part(path)
        plate = d.create("block", "External", length=100, width=60, height=4)
        d.make_work_part("")
        helper = d.commit(links.link(d, "Context", path, plate))
        with self.assertRaisesRegex(ValueError, "active local"):
            d.create("spot_weld", "Remote", **dict(args, other=helper))
