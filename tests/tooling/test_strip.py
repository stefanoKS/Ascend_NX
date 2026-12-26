"""Conservation of material, explicit stations, die clearances and associative blanks."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import Part
from FreeCAD import Vector

from core.frames import ABS
from core.model import Document
from core.units import Quantities
from modeling.sections import placed
from tooling.kernel import build


class Strip(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Feed": ["length", "1 in"]})
        self.frame = ABS.offset((20, -12, 8), (pi / 2, 0, pi / 3))
        body = Part.makeBox(20, 10, 2)
        bored = body.cut(Part.makeCylinder(2, 2, Vector(5, 4, 2), Vector(0, 0, -1)))
        wire = Part.makePolygon(
            [Vector(*p) for p in [(0, 0, 0), (20, 0, 0), (20, 10, 0), (0, 10, 0), (0, 0, 0)]]
        )
        self.shapes = {
            "part": bored,
            "box": body,
            "curve": wire,
            "flat": Part.Face(wire),
            "blind": body.cut(Part.makeCylinder(2, 1, Vector(10, 5, 1))),
            "angled": placed(bored.copy(), self.frame),
            "open": wire.Edges[0],
            "round": Part.makeCylinder(5, 1),
        }

    def strip(self, source="part", **options):
        shape, data = build(
            "strip_layout",
            dict(target=source, **options),
            self.q,
            {"angledPlane": self.frame},
            self.shapes,
        )
        self.assertTrue(shape.isValid())
        for s in shape.Solids:
            self.assertTrue(s.isClosed())
            s.check(True)
        return shape, data

    def test_station_sequence_idle_pierce_blank_and_rails(self):
        opts = dict(
            stations=5,
            pierce=2,
            blank_last=False,
            blank=4,
            pilots="Both",
            pilot_diameter=2,
            automatic_pitch=False,
            pitch=24,
        )
        strip, r = self.strip(**opts)
        self.assertEqual(r["size"], (120, 20, 2))
        self.assertEqual(
            [e["state"] for e in r["schedule"]], ["Full", "Pierced", "Pierced", "Open", "Open"]
        )
        self.assertEqual([e["holes"] for e in r["schedule"]], [0, 1, 0, 0, 0])
        self.assertEqual([e["blanks"] for e in r["schedule"]], [0, 0, 0, 1, 0])
        self.assertAlmostEqual(strip.Volume, (120 * 20 - 10 * pi - 2 * 4 * pi - 2 * 200) * 2)
        self.assertTrue(strip.isInside(Vector(5, 4, 1), 1e-7, False))
        self.assertFalse(strip.isInside(Vector(5 + 24, 4, 1), 1e-7, False))
        self.assertTrue(strip.isInside(Vector(10 + 2 * 24, 5, 1), 1e-7, False))
        self.assertFalse(strip.isInside(Vector(10 + 3 * 24, 5, 1), 1e-7, False))
        for station in range(5):
            self.assertFalse(strip.isInside(Vector(10 + station * 24, -2.5, 1), 1e-7, False))
        skeleton, _ = self.strip(output="Skeleton", **opts)
        self.assertAlmostEqual(skeleton.Volume, (120 * 20 - 10 * pi - 5 * 200) * 2)

    def test_blanks_and_stock_agree_with_utilization_and_scrap(self):
        opts = dict(rows=2, stations=3, web=2, carrier=3, alternate=True)
        blanks, r = self.strip(output="Blanks", **opts)
        stock, _ = self.strip(output="Stock", **opts)
        self.assertEqual(len(blanks.Solids), 6)
        self.assertEqual(r["size"], (66, 28, 2))
        self.assertAlmostEqual(r["utilization"], blanks.Volume / stock.Volume)
        self.assertAlmostEqual(r["scrap_volume"], stock.Volume - blanks.Volume)
        self.assertFalse(blanks.isInside(Vector(5, 4, 1), 1e-7, False))
        self.assertFalse(blanks.isInside(Vector(15, 18, 1), 1e-7, False))
        self.assertTrue(blanks.isInside(Vector(5, 16, 1), 1e-7, False))
        turned, data = self.strip(output="Blanks", angle=90, **opts)
        self.assertAlmostEqual(data["pitch"], 12)
        self.assertAlmostEqual(data["size"][1], 48)
        self.assertAlmostEqual(turned.Volume, blanks.Volume)

    def test_die_and_punch_clearance_follows_cut_type(self):
        args = dict(clearance=0.25, depth=8, height=12, opening=3, stations=4, pierce=2)
        punches, r = self.strip(output="Punches", **args)
        self.assertEqual(r["punch_count"], 2)
        self.assertAlmostEqual(punches.Volume, (4 * pi + 19.5 * 9.5) * 12)
        die, _ = self.strip(output="Die block", **args)
        self.assertAlmostEqual(die.Volume, (88 * 20 - 2.25**2 * pi - 200) * 8)
        self.assertAlmostEqual(die.BoundBox.ZMax, -3)
        whole, report = self.strip(output="Strip and tools", **args)
        self.assertEqual(len(whole.Solids), 4)
        self.assertAlmostEqual(punches.BoundBox.ZMin, 5)
        self.assertAlmostEqual(whole.Volume, report["strip_volume"] + punches.Volume + die.Volume)
        round_blank, _ = self.strip("round", output="Punches", **args)
        self.assertAlmostEqual(round_blank.Volume, pi * 4.75**2 * 12)

    def test_profiles_rotated_feed_and_reverse(self):
        for source in ("curve", "flat"):
            blank, r = self.strip(
                source,
                output="Blanks",
                stations=3,
                thickness=".05 in",
                automatic_pitch=False,
                pitch="Feed",
            )
            self.assertAlmostEqual(blank.Volume, 3 * 200 * 1.27)
            self.assertAlmostEqual(r["pitch"], 25.4)
        for reverse in (False, True):
            opts = dict(
                output="Blanks",
                plane="angledPlane",
                automatic_pitch=False,
                pitch=27,
                reverse=reverse,
            )
            blanks, r = self.strip("angled", **opts)
            start, end = [self.frame.local_point(p) for p in r["dimensions"]["pitch"]]
            self.assertAlmostEqual(end[0] - start[0], -27 if reverse else 27)
            self.assertAlmostEqual(end[1] - start[1], 0)
            self.assertAlmostEqual(blanks.Volume, self.shapes["part"].Volume * 4)

    def test_no_bent_solid_pitch_conflict_or_collapsed_openings(self):
        before = self.shapes["part"].exportBrepToString()
        invalid = [
            dict(source="blind"),
            dict(source="open"),
            dict(source="angled"),
            dict(rows=0),
            dict(stations=1),
            dict(rows=4, stations=48),
            dict(stations=2.5),
            dict(carrier=0),
            dict(pierce=3, blank_last=False, blank=3),
            dict(pierce=5),
            dict(automatic_pitch=False, pitch=21),
            dict(web=0),
            dict(pilots="Both", pilot_diameter=4),
            dict(output="Die block", clearance=-1),
            dict(output="Punches", clearance=6),
            dict(output="Strip and tools", opening=0),
            dict(output="Die block", clearance=4),
        ]
        for args in invalid:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.strip(**args)
        self.assertEqual(self.shapes["part"].exportBrepToString(), before)

    def test_developed_sheet_station_updates_and_native_reopen(self):
        d = Document()
        self.addCleanup(d.close)
        tab = d.create("sheet_tab", "Tab", length=30, width=20)
        bent = d.create("sheet_flange", "Flange", target=tab, edge="Right", angle=90, length=12)
        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "flat pattern"):
            d.create("strip_layout", "Wrong", target=bent)
        self.assertEqual((d.state(), d.depth), before)
        blank = d.create("flat_pattern", "Flat", target=bent)
        strip = d.create("strip_layout", "Strip", target=blank, web=3, stations=3)
        self.assertEqual(set(d.active.outputs), {bent, strip})
        pitch = d.active.tooling[strip]["pitch"]
        d.revise(bent, length=17)
        self.assertAlmostEqual(d.active.tooling[strip]["pitch"], pitch + 5)
        d.revise(strip, stations=5)
        self.assertAlmostEqual(d.active.tooling[strip]["size"][0], 5 * (pitch + 5))
        with TemporaryDirectory() as folder:
            path = Path(folder, "Layout.FCStd")
            d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            self.assertEqual(fresh.active.tooling[strip]["stations"], 5)
            fresh.revise(bent, length=20)
            self.assertAlmostEqual(fresh.active.tooling[strip]["pitch"], pitch + 8)

    def test_sketch_loops_and_step_tool_count(self):
        d = Document()
        self.addCleanup(d.close)
        profile = d.create(
            "sketch",
            "Profile",
            plane="ABS.XY",
            elements=[
                dict(type="rectangle", width=20, height=10),
                dict(type="circle", x=5, y=4, diameter=4),
            ],
        )
        strip = d.create(
            "strip_layout",
            "Tools",
            target=profile,
            output="Strip and tools",
            pilots="Near",
            stations=3,
            thickness=1.5,
        )
        self.assertEqual(d.active.parents[strip], [profile])
        original = sorted(s.Volume for s in d.active.shapes[strip].Solids)
        self.assertEqual(len(original), 5)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Tools.step")
            d.export_step(path)
            imported, _ = Document.from_step(path)
            self.addCleanup(imported.close)
            pieces = sorted(
                s.Volume for item in imported.model.scene() for s in item["shape"].Solids
            )
            self.assertEqual(len(pieces), len(original))
            for expected, actual in zip(original, pieces):
                self.assertAlmostEqual(expected, actual, places=4)
