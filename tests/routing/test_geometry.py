"""Independent stock length, volume, curvature and exchange checks."""

from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.model import Document
from core.frames import ABS
from core.units import Quantities
from routing.geometry import solve, example
from routing.kernel import cut_layout, wire


class RouteGeometry(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_variable_radius_three_dimensional_run_matches_analytic_volume(self):
        d = self.d
        args = dict(
            start=[0, 0, 0],
            via=[[60, 0, 0], [60, 60, 0]],
            end=[60, 60, 45],
            diameter=12,
            wall=2,
            radii=[12, 16],
        )
        key = d.create("tube_route", "Coolant", **args)
        shape = d.active.shapes[key]
        route = solve("tube_route", args, d.result.quantities, d.active.frames)
        length = 165 - 2 * (12 + 16) + (12 + 16) * pi / 2
        self.assertAlmostEqual(route.length, length)
        self.assertAlmostEqual(shape.Volume, pi * (36 - 16) * length, places=4)
        self.assertTrue(shape.isValid())
        self.assertEqual([s.radius for s in route.bends], [12, 16])
        self.assertEqual(len(shape.Solids), 1)
        self.assertEqual(len([f for f in shape.Faces if type(f.Surface).__name__ == "Toroid"]), 4)

    def test_conductor_paths_keep_transport_and_individual_cut_lengths(self):
        d = self.d
        args = dict(
            via=[[80, 0, 0]],
            end=[80, 80, 0],
            diameter=2,
            spacing=0.5,
            jacket=0.6,
            conductors=4,
            radius=20,
            reserve=12,
        )
        key = d.create("harness_route", "Harness", **args)
        route = solve("harness_route", args, d.result.quantities, d.active.frames)
        ring = 2.5 / sqrt(2)
        base = 120 + 10 * pi
        self.assertAlmostEqual(route.tightest, 20 - ring)
        self.assertAlmostEqual(max(route.cuts), base + ring * pi / 2 + 12)
        self.assertAlmostEqual(min(route.cuts), base - ring * pi / 2 + 12)
        self.assertAlmostEqual(sum(route.cuts), 4 * (base + 12))
        rotated = solve(
            "harness_route", args | {"clocking": 90}, d.result.quantities, d.active.frames
        )
        self.assertAlmostEqual(rotated.cuts[0], route.cuts[1])
        for lane, cut in zip(route.lanes, route.cuts):
            self.assertAlmostEqual(wire(lane).Length, cut - 12)
        self.assertEqual(len(d.active.shapes[key].Solids), 5)
        stock = cut_layout(route)
        self.assertEqual(len(stock), 5)
        for shape, length in zip(stock, route.cuts):
            self.assertAlmostEqual(shape.Volume, length * pi)

    def test_fittings_and_native_exchange_after_named_radius_edit(self):
        d = self.d
        d.parameter("Bend", "length", 20)
        args = example("tube_route") | dict(
            start_fitting="Flange", end_fitting="Sleeve", radius="Bend"
        )
        key = d.create("tube_route", "Oil line", **args)
        d.parameter("Bend", "length", 14)
        body = d.active.shapes[key]
        self.assertEqual(len(body.Solids), 3)
        with TemporaryDirectory() as temp:
            path = Path(temp, "Oil.FCStd")
            d.save(path)
            copy = Document.open(path)
            self.addCleanup(copy.close)
            self.assertAlmostEqual(copy.active.shapes[key].Volume, body.Volume)
            step = path.with_suffix(".step")
            copy.export_step(step)
            result, _ = Document.from_step(step)
            self.addCleanup(result.close)
            solids = [s for i in result.model.scene() for s in i["shape"].Solids]
            self.assertEqual(len(solids), 3)
            self.assertAlmostEqual(sum(s.Volume for s in solids), body.Volume, places=3)

    def test_oblique_multicore_harness_jacket_and_boot_step(self):
        d = self.d
        args = dict(
            via=[[70, 0, 0], [70, 60, 20]],
            end=[130, 60, 65],
            clocking=25,
            stock="3 × 2 mm",
            radius=15,
            end_fitting="Boot",
        )
        uid = d.create("harness_route", "Loom", **args)
        body = d.active.shapes[uid]
        self.assertEqual(len(body.Solids), 5)
        r = solve("harness_route", args, d.result.quantities, d.active.frames)
        self.assertAlmostEqual(sum(r.cuts), 3 * r.length)
        with TemporaryDirectory() as temp:
            path = Path(temp, "Loom.step")
            d.export_step(path)
            loaded, _ = Document.from_step(path)
            self.addCleanup(loaded.close)
            solids = [s for it in loaded.model.scene() for s in it["shape"].Solids]
            self.assertEqual(len(solids), 5)
            self.assertAlmostEqual(sum(s.Volume for s in solids), body.Volume, places=3)

    def test_rule_violations_rollback_and_inch_units(self):
        d = self.d
        start = d.state()
        for op, overrides, reason in (
            ("tube_route", dict(wall=10), "Wall"),
            ("tube_route", dict(minimum=22), "minimum"),
            ("tube_route", dict(radius=5), "diameter"),
            ("tube_route", dict(radius=31), "longer"),
            ("tube_route", dict(radius="10 deg"), "length"),
            ("tube_route", dict(via=[[0, 0, 0]]), "coincide"),
            ("tube_route", dict(via=[[70, 0, 0]], end=[40, 0, 0]), "reverses"),
            ("tube_route", dict(fitting_length=60, end_fitting="Sleeve"), "straight"),
            ("harness_route", dict(conductors=1.5), "whole"),
            ("harness_route", dict(minimum=19.8), "minimum"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                d.create(op, "Invalid", **(example(op) | overrides))
        self.assertEqual(d.state(), start)
        args = dict(start=[0, 0, 0], end=[3, 0, 0], stock="¼ × 0.035 in")
        r = solve("tube_route", args, Quantities("in", {}), {"ABS": ABS})
        self.assertAlmostEqual(r.length, 76.2)
        self.assertAlmostEqual(r.bore, 25.4 * (0.25 - 0.070))

    def test_crossing_stock_is_rejected(self):
        d = self.d
        before = d.state()
        with self.assertRaises(ValueError):
            d.create(
                "tube_route",
                "Crossing",
                start=[0, 0, 0],
                via=[[100, 0, 0], [100, 80, 0], [50, 80, 0]],
                end=[50, -20, 0],
                radius=10,
            )
        self.assertEqual(d.state(), before)
