"""Measure exact insert volumes, parting supports, shutoffs and revisions."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import Part
from FreeCAD import Vector

from core.frames import Frame
from core.model import Document
from core.units import Quantities
from tooling.kernel import build


class Mold(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Shrink": ["scalar", "2"], "Backing": ["length", "0.5 in"]})
        self.frames = {"corner": Frame((0, 0, 0)), "split": Frame((0, 0, 3))}
        box = Part.makeBox(40, 30, 10)
        self.parts = {
            "box": box,
            "bore": box.cut(Part.makeCylinder(5, 10, Vector(20, 15, 0))),
            "blind": box.cut(Part.makeCylinder(5, 7, Vector(20, 15, 3))),
            "cone": Part.makeCone(8, 12, 10),
            "sphere": Part.makeSphere(12),
        }

    def split(self, source="box", **args):
        shape, report = build(
            "mold_split", dict(target=source, **args), self.q, self.frames, self.parts
        )
        self.assertTrue(shape.isValid())
        for solid in shape.Solids:
            self.assertTrue(solid.isClosed())
            solid.check(True)
        return shape, report

    def test_off_center_split_and_independent_backing(self):
        pair, data = self.split(
            plane="split",
            centered=False,
            offset=1,
            end_margin=3,
            side_margin=5,
            core_stock=6,
            cavity_stock="Backing",
            opening=14,
        )
        self.assertEqual(len(pair.Solids), 2)
        self.assertAlmostEqual(data["split"], 1)  # Measured in the selected plane frame.
        self.assertAlmostEqual(data["dimensions"]["offset"][1][2], 4)
        self.assertAlmostEqual(data["core_volume"], 46 * 40 * 10 - 1200 * 4)
        self.assertAlmostEqual(data["cavity_volume"], 46 * 40 * 18.7 - 1200 * 6)
        self.assertAlmostEqual(pair.Volume, 46 * 40 * 28.7 - 12000)
        self.assertAlmostEqual(pair.Solids[0].distToShape(pair.Solids[1])[0], 14)
        self.assertEqual(data["core_overlap"], 0)
        self.assertEqual(data["cavity_overlap"], 0)
        self.assertEqual(data["dimensions"]["opening"], ((-3, -5, 4), (-3, -5, 18)))
        self.assertAlmostEqual(self.parts["box"].Volume, 12000)

    def test_shrinkage_and_user_scale_origin(self):
        shape, data = self.split(output="Compensated part", shrinkage="Shrink")
        self.assertAlmostEqual(shape.Volume, 12000 / 0.98**3)
        self.assertAlmostEqual(shape.BoundBox.Center.x, 20)
        self.assertAlmostEqual(data["factor"], 1 / 0.98)
        changed, _ = self.split(
            output="Compensated part", origin="corner", compensation="Scale", factor=1.2
        )
        self.assertAlmostEqual(changed.BoundBox.XMin, 0)
        self.assertAlmostEqual(changed.BoundBox.XMax, 48)
        self.assertAlmostEqual(changed.BoundBox.ZMax, 12)
        tools, report = self.split(shrinkage="Shrink", opening=0)
        self.assertAlmostEqual(tools.Volume + shape.Volume, report["stock_volume"], places=5)
        self.assertTrue(
            all(sum(s.Volume for s in tool.common(shape).Solids) < 1e-6 for tool in tools.Solids)
        )

    def test_parting_lines_and_shutoff_surfaces_follow_pin_assignment(self):
        section, r = self.split("bore", output="Parting surface")
        self.assertEqual(len(section.Faces), 2)
        self.assertAlmostEqual(section.Area, 1800 + 25 * pi)
        self.assertEqual((r["shutoffs"], r["line_count"]), (1, 2))
        for pins, z in [("Split", 5), ("Core", 10), ("Cavity", 0)]:
            with self.subTest(pins=pins):
                shut, _ = self.split("bore", output="Shutoffs", pins=pins)
                self.assertAlmostEqual(shut.Area, pi * 25)
                self.assertAlmostEqual(shut.BoundBox.ZMin, z)
                curves, _ = self.split("bore", output="Parting lines", pins=pins)
                self.assertEqual(len(curves.Wires), 2)
                self.assertAlmostEqual(curves.Length, 140 + 10 * pi)
                self.assertTrue(all(w.isClosed() for w in curves.Wires))
                pair, data = self.split("bore", pins=pins, opening=0)
                expected = 39000 + pi * 25 * {"Split": 5, "Core": 10, "Cavity": 0}[pins]
                self.assertAlmostEqual(data["core_volume"], expected)
                self.assertAlmostEqual(pair.Volume, 78000 + 250 * pi)
                core, _ = self.split("bore", output="Core", pins=pins)
                cavity, _ = self.split("bore", output="Cavity", pins=pins)
                self.assertAlmostEqual(core.Volume, expected)
                self.assertAlmostEqual(cavity.Volume, pair.Volume - expected)
                self.assertAlmostEqual(sum(s.Volume for s in core.common(cavity).Solids), 0)
                self.assertAlmostEqual(core.BoundBox.ZMax, max(5, z))

    def test_different_pull_planes_and_single_offset_overlap(self):
        for reverse, direction in [(False, 1), (True, -1)]:
            pair, r = self.split(plane="ABS.YZ", reverse=reverse, opening=6)
            self.assertAlmostEqual(pair.Volume, 78000)
            start, end = r["dimensions"]["opening"]
            self.assertAlmostEqual(start[0], 20)
            self.assertAlmostEqual(end[0] - start[0], direction * 6)
        sphere, data = self.split("sphere", opening=6)
        self.assertAlmostEqual(sphere.Volume, 44**3 - 4 * pi * 12**3 / 3)
        self.assertEqual(data["cavity_overlap"], 0)
        _, data = self.split("cone", opening=1)
        self.assertGreater(data["cavity_overlap"], 100)
        self.assertEqual(data["core_overlap"], 0)

    def test_invalid_pins_shrinkage_and_split(self):
        before = self.parts["box"].exportBrepToString()
        for args in [
            dict(source="blind"),
            dict(source="blind", pins="Core"),
            dict(output="Shutoffs"),
            dict(pins="Core"),
            dict(compensation="Scale", factor=-1),
            dict(shrinkage="100"),
            dict(offset=5),
            dict(centered=False),
            dict(plane="Missing"),
            dict(origin="Missing"),
            dict(core_stock=-1),
            dict(opening=-1),
            dict(end_margin=0),
            dict(output="Unknown"),
            dict(source="Missing"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.split(**args)
        self.assertEqual(self.parts["box"].exportBrepToString(), before)

    def test_history_change_rollback_native_and_step(self):
        d = Document()
        self.addCleanup(d.close)
        stock = d.create("block", "Product", length=40, width=30, height=10)
        hole = d.create(
            "hole", "Through", target=stock, plane=stock + ".Top", x=20, y=15, diameter=10
        )
        d.parameter("ScaleRate", "scalar", "1.5")
        before = d.state()
        uid = d.create(
            "mold_split",
            "Inserts",
            target=hole,
            plane=hole + ".Top",
            pins="Core",
            shrinkage="ScaleRate",
            opening=6,
        )
        self.assertEqual(set(d.active.outputs), {uid})
        self.assertEqual(d.active.parents[uid], [hole])
        first = d.active.tooling[uid]
        d.undo()
        self.assertEqual(d.state(), before)
        d.redo()
        self.assertAlmostEqual(d.active.tooling[uid]["product_volume"], first["product_volume"])
        d.revise(hole, diameter=12)
        d.parameter("ScaleRate", "scalar", "2")
        nominal = (12000 - 360 * pi) / 0.98**3
        self.assertAlmostEqual(d.active.tooling[uid]["product_volume"], nominal)
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(uid, offset=30)
        self.assertEqual((d.state(), d.depth), before)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Inserts.FCStd")
            d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            self.assertAlmostEqual(fresh.active.tooling[uid]["product_volume"], nominal)
            expected = sorted(s.Volume for s in fresh.active.shapes[uid].Solids)
            fresh.export_step(path.with_suffix(".step"))
            imported, _ = Document.from_step(path.with_suffix(".step"))
            self.addCleanup(imported.close)
            volumes = sorted(
                s.Volume for item in imported.model.scene() for s in item["shape"].Solids
            )
            self.assertEqual(len(volumes), 2)
            for actual, value in zip(volumes, expected):
                self.assertAlmostEqual(actual, value, places=4)
            fresh.revise(uid, output="Core")
            self.assertEqual(len(fresh.active.shapes[uid].Solids), 1)
