"""Dimensions and support identities are evaluated against analytic fixtures."""

import json
from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import Part

from assembly import actions
from core.frames import Frame
from core.geometry_datums import edge_token
from core.model import Document
from structures.schedule import cuts, totals


class FrameGeometry(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def invalid(self, op, **args):
        d = self.d
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.create(op, "Bad", **args)
        self.assertEqual((d.state(), d.depth), before)

    def test_all_stock_sections_analytic_area_and_volume(self):
        d = self.d
        # 24 by 32 envelope, 2 mm wall or web, 3 mm flanges.
        areas = {
            "Flat bar": 24 * 32,
            "Box tube": 24 * 32 - 20 * 28,
            "Angle": 2 * (32 + 24 - 2),
            "I beam": 24 * 6 + 26 * 2,
            "Channel": 24 * 6 + 26 * 2,
            "T bar": 24 * 3 + 29 * 2,
            "Round bar": pi * 12**2,
            "Round tube": pi * (12**2 - 10**2),
        }
        for kind, area in areas.items():
            with self.subTest(kind=kind):
                member = d.create("frame_member", kind, section_type=kind)
                shape = d.active.shapes[member]
                self.assertEqual(len(shape.Solids), 1)
                self.assertTrue(shape.isValid())
                self.assertAlmostEqual(shape.Volume, 120 * area)
                self.assertAlmostEqual(d.active.structures[member]["area"], area)
                self.assertEqual(
                    any(isinstance(f.Surface, Part.Cylinder) for f in shape.Faces),
                    kind.startswith("Round"),
                )

    def test_sketch_chain_association_miter_gap_at_90_degrees_undo(self):
        d = self.d
        d.parameter("Run", "length", 120)
        path = d.create(
            "sketch",
            "Skeleton",
            plane="ABS.XY",
            elements=[
                dict(type="polyline", points=[[0, 0], ["Run", 0], ["Run", 100]], closed=False)
            ],
        )
        uid = d.create("frame_member", "Angle pair", source=path, joint_gap="1.5 mm")
        self.assertEqual(d.active.parents[uid], [path])
        a, b = d.active.shapes[uid].Solids
        self.assertAlmostEqual(a.distToShape(b)[0], 1.5)
        rows = cuts(d.model)
        self.assertAlmostEqual(rows[0]["end"], 45)
        self.assertAlmostEqual(rows[1]["start"], 45)
        self.assertAlmostEqual(rows[0]["length"], 120 + 12 - 1.5 / sqrt(2))
        old = d.state()
        d.parameter("Run", "length", 150)
        self.assertAlmostEqual(cuts(d.model)[0]["length"], 150 + 12 - 1.5 / sqrt(2))
        d.undo()
        self.assertEqual(d.state(), old)

    def test_placement_open_end_bevel_and_nondefault_units(self):
        d = Document("in")
        self.addCleanup(d.close)
        uid = d.create(
            "frame_member",
            "Rail",
            points=[[0, 0, 0], [10, 0, 0]],
            section_type="Flat bar",
            width=1,
            height="2 in",
            anchor="Bottom",
            offset_x="0.5 in",
            roll=90,
            start_trim=1,
            end_trim="-0.5 in",
            start_angle=45,
        )
        b = d.active.shapes[uid].optimalBoundingBox(False, False)
        self.assertAlmostEqual(b.YMin, -50.8)
        self.assertAlmostEqual(b.YMax, 0)
        self.assertAlmostEqual(b.ZMin, 0)
        self.assertAlmostEqual(b.ZMax, 25.4)
        self.assertAlmostEqual(b.XMin, 0)
        self.assertAlmostEqual(b.XMax, 10.5 * 25.4)
        self.assertAlmostEqual(cuts(d.model)[0]["length"], 10.5 * 25.4)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 10 * 2 * 25.4**3, places=5)

    def test_edge_regeneration_and_refusal_of_ambiguous_or_missing_picks(self):
        d = self.d
        block = d.create("block", "Stock", length=100, width=25, height=6)
        shape = d.active.shapes[block]
        i = next(i for i, e in enumerate(shape.Edges, 1) if e.BoundBox.XLength > 90)
        seed = edge_token(shape, f"Edge{i}")
        member = d.create("frame_member", "Beam", source=block, edge_seed=seed)
        d.revise(block, length=125)
        self.assertAlmostEqual(d.active.shapes[member].BoundBox.XLength, 125)
        self.invalid("frame_member", source=block)
        self.invalid("frame_member", source=block, edge_seed=json.dumps({"point_mm": [0, 0, 0]}))
        self.invalid(
            "frame_member", source=block, edge_seed=json.dumps({"faces": ["Right", "Left"]})
        )
        self.invalid("frame_member", source=block, edge_seed="Edge4")
        circle = d.create("sketch", "Curve", elements=[dict(type="circle", x=0, y=0, diameter=50)])
        self.invalid("frame_member", source=circle)

    def test_plane_then_face_trim_and_cope_follow_actual_intersection(self):
        d = self.d
        m = d.create("frame_member", "Rail", section_type="Round bar", diameter=10)
        a = d.create("frame_trim", "Square", target=m, end_plane="ABS.YZ", offset=10)
        support = d.create("block", "Stop", x=110, y=-20, z=-20, length=20, width=40, height=40)
        b = d.create(
            "frame_trim",
            "Setback",
            target=a,
            treatment="Face",
            other=support,
            support="Left",
            offset=5,
        )
        self.assertEqual(set(d.active.outputs), {support, b})
        self.assertAlmostEqual(cuts(d.model)[0]["length"], 95)
        d.revise(support, x=105)
        self.assertAlmostEqual(cuts(d.model)[0]["length"], 90)
        cutter = d.create("cylinder", "Post", x=100, y=0, z=-20, diameter=30, height=40)
        result = d.create(
            "frame_trim", "Saddle", target=b, treatment="Cope", other=cutter, offset=1
        )
        saddle = d.active.shapes[result]
        self.assertEqual(len(saddle.Solids), 1)
        self.assertAlmostEqual(saddle.distToShape(d.active.shapes[cutter])[0], 1, places=6)
        (row,) = cuts(d.model)
        self.assertEqual(row["treatments"], ("Plane", "Face", "Cope"))
        self.assertAlmostEqual(row["length"], 90 - sqrt(16**2 - 5**2), places=5)
        self.assertAlmostEqual(row["volume"], saddle.Volume)
        self.invalid("frame_trim", target=result, treatment="Cope", other=cutter)
        self.invalid("frame_trim", target=result, offset=500)

    def test_space_frame_auto_up_and_disjoint_miter(self):
        d = self.d
        pts = [[0, 0, 0], [120, 0, 0], [120, 0, 120], [120, 110, 120]]
        rail = d.create(
            "frame_member", "Space frame", points=pts, section_type="Round tube", joint_gap=1
        )
        first, second, last = d.active.shapes[rail].Solids
        self.assertAlmostEqual(first.distToShape(second)[0], 1, places=6)
        self.assertAlmostEqual(second.distToShape(last)[0], 1, places=6)
        self.assertAlmostEqual(cuts(d.model)[1]["length"], 120 + 24 - sqrt(2), places=5)
        with self.assertRaisesRegex(ValueError, "miss at the miter"):
            d.create("frame_member", "Offset", points=pts[:3], offset_x=100)

    def test_repeated_frame_cut_quantities_native_and_step(self):
        d = self.d
        p = d.commit(actions.add_component(d, "Base 1"))
        d.make_work_part(p)
        owner = d.target
        m = d.create(
            "frame_member",
            "Rails",
            mark="B",
            grade="Stock",
            closed=True,
            points=[[0, 0, 0], [120, 0, 0], [120, 100, 0], [0, 100, 0]],
        )
        self.assertEqual(len(d.active.shapes[m].Solids), 4)
        self.assertAlmostEqual(d.active.shapes[m].Volume, 440 * 208)
        d.make_work_part("")
        other = d.commit(actions.add_component(d, "Base 2", owner, frame=Frame((0, 0, 80))))
        rows = cuts(d.model)
        self.assertEqual(len(rows), 4)
        for row, span in zip(rows, [144, 124, 144, 124]):
            self.assertEqual((row["paths"], row["quantity"]), ([p, other], 2))
            self.assertAlmostEqual(row["length"], span)
        self.assertAlmostEqual(sum(totals(rows).values()), 1072)
        self.assertAlmostEqual(sum(totals(cuts(d.model, p)).values()), 536)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Frame.FCStd")
            d.save(path)
            restored = Document.open(path)
            self.addCleanup(restored.close)
            self.assertEqual(rows, cuts(restored.model))
            restored.export_step(path.with_suffix(".step"))
            imported, _ = Document.from_step(path.with_suffix(".step"))
            self.addCleanup(imported.close)
            pieces = [s for item in imported.model.scene() for s in item["shape"].Solids]
            self.assertEqual(len(pieces), 8)
            self.assertAlmostEqual(sum(s.Volume for s in pieces), 2 * 440 * 208, places=3)

    def test_invalid_profiles_overcuts_and_self_intersection(self):
        for variant in [
            dict(wall=12),
            dict(section_type="Angle", wall=24),
            dict(section_type="I beam", flange=16),
            dict(section_type="T bar", flange=32),
            dict(section_type="Round tube", wall=13),
            dict(up="X"),
            dict(start_angle=85),
            dict(start_trim=60, end_trim=60),
            dict(joint_gap=-1),
            dict(points=[[0, 0, 0], [0, 0, 0]]),
            dict(points=[[0, 0, 0], [120, 120, 0], [0, 120, 0], [120, 0, 0]]),
            dict(points=[[0, 0, 0], [120, 0, 0], [120, 2, 0], [0, 2, 0]]),
            dict(points=[[i, 0, 0] for i in range(66)]),
        ]:
            with self.subTest(**variant):
                self.invalid("frame_member", **variant)
