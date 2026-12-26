"""Exact material partitions, discrepancies, checkpoints and native history."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from cam_review.fields import MARGINS
from cam_review.kernel import build
from core.design import index
from core.frames import ABS
from core.model import Document
from core.units import Quantities
from modeling.sections import placed


class StockGeometry(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Roll": ["angle", "30 deg"], "Extra": ["length", "0.1 in"]})
        stock = Part.makeBox(40, 20, 10)
        removal = Part.makeCylinder(4, 12, Vector(10, 10, -1))
        self.shapes = dict(
            blank=stock,
            exact=removal,
            part=stock.cut(removal),
            first=Part.makeCylinder(2, 12, Vector(10, 10, -1)),
            wide=Part.makeCylinder(6, 12, Vector(10, 10, -1)),
            clamp=Part.makeBox(8, 8, 2, Vector(6, 6, 10)),
            contact=Part.makeBox(2, 4, 1, Vector(19, 12, 9)),
            small=Part.makeBox(28, 20, 10),
            half=Part.makeBox(40, 20, 5),
            missing=Part.makeBox(3, 3, 3, Vector(50, 50, 0)),
            surface=Part.makePlane(8, 9),
            split=Part.makeBox(1, 20, 10, Vector(24, 0, 0)),
            pair=Part.makeCompound([stock, Part.makeBox(4, 4, 4, Vector(-7, 0, 0))]),
        )
        self.frame = ABS.offset((55, -12, 36), (pi / 2, 0, pi / 3))
        self.shapes["tilted"] = placed(self.shapes["part"].copy(), self.frame)

    def plan(self, source="part", **options):
        result, r = build(
            "stock_plan", dict(source=source, **options), self.q, {"setup": self.frame}, self.shapes
        )
        self.assertTrue(result.isValid())
        for body in result.Solids:
            self.assertTrue(body.isClosed())
        self.assertAlmostEqual(result.Volume, r["stages"][-1]["remaining"], places=5)
        for step in r["stages"]:
            self.assertAlmostEqual(step["removed"] + step["remaining"], r["stock"], places=5)
            self.assertAlmostEqual(step["residual"] + step["kept"], step["remaining"], places=5)
            self.assertAlmostEqual(
                step["gouge"] + step["kept"] + r["shortage"], r["part"], places=5
            )
        return result, r

    def test_equal_geometric_slices_of_an_actual_bore(self):
        s, r = self.plan(stock="Body", tool="blank", count=4)
        self.assertAlmostEqual(s.Volume, 8000 - 160 * pi)
        self.assertAlmostEqual(r["stock"], 8000)
        self.assertAlmostEqual(r["planned"], 160 * pi)
        self.assertEqual(r["issues"], [])
        self.assertEqual(len(r["stages"]), 5)
        for i, item in enumerate(r["stages"]):
            self.assertAlmostEqual(item["removed"], i * 40 * pi)
            self.assertAlmostEqual(item["residual"], (4 - i) * 40 * pi)
            self.assertEqual(item["gouge"], 0)
        self.assertEqual(r["stages"][1]["levels"], (10, 7.5))
        half, r = self.plan(stock="Body", tool="blank", count=4, stop=2, side="-Z")
        self.assertEqual(r["stop"], 2)
        self.assertEqual(r["count"], 4)
        self.assertAlmostEqual(half.Volume, 8000 - 80 * pi)
        self.assertFalse(half.isInside(Vector(10, 10, 2), 1e-7, False))
        self.assertTrue(half.isInside(Vector(10, 10, 7), 1e-7, False))

    def test_oriented_dynamic_box_six_margins_and_equivalent_zero_difference(self):
        _, r = self.plan(
            source="tilted", frame="setup", side="+Y", count=3, xmin="Extra", ymax=4, zmin=0
        )
        lo, hi = r["bounds"]
        for got, expected in zip((*lo, *hi), (-2.54, -2, 0, 42, 24, 12)):
            self.assertAlmostEqual(got, expected)
        self.assertAlmostEqual(r["stock"], 44.54 * 26 * 12)
        self.assertAlmostEqual(r["stages"][1]["levels"][0], 24)
        self.assertAlmostEqual(r["stages"][-1]["residual"], 0)
        self.assertEqual(set(r["dimensions"]), set(MARGINS))
        a, b = r["dimensions"]["xmin"]
        self.assertAlmostEqual((Vector(*a) - Vector(*b)).Length, 2.54)
        zero = {k: 0 for k in MARGINS}
        _, r = self.plan(source="blank", **zero)
        self.assertAlmostEqual(r["planned"], 0)
        self.assertTrue(all(stage["delta"] == 0 for stage in r["stages"]))
        _, r = self.plan(source="blank", turn="Roll", strategy="Compare", **zero)
        self.assertAlmostEqual(r["stock"], (40 * 3**0.5 / 2 + 10) * (20 * 3**0.5 / 2 + 20) * 10)

    def test_selected_volumes_order_gouges_fixture_outside_blank_and_recovery(self):
        spec = dict(
            stock="Body",
            tool="blank",
            strategy="Volumes",
            tools=["first", "exact", "wide"],
            targets=["clamp", "contact"],
        )
        _, r = self.plan(**spec)
        initial, a, b, c = r["stages"]
        self.assertAlmostEqual(initial["fixture_overlap"]["contact"], 8)
        self.assertNotIn("clamp", initial["fixture_overlap"])
        self.assertAlmostEqual(a["delta"], 40 * pi)
        self.assertAlmostEqual(b["delta"], 120 * pi)
        self.assertEqual(b["residual"], 0)
        self.assertEqual(b["gouge"], 0)
        self.assertAlmostEqual(c["gouge"], 200 * pi)
        self.assertAlmostEqual(c["new_gouge"], 200 * pi)
        self.assertAlmostEqual(b["removal_overlap"]["clamp"], 16 * pi)
        self.assertAlmostEqual(c["removal_overlap"]["clamp"], 64)
        self.assertAlmostEqual(c["shapes"]["gouge"].Volume, 200 * pi)
        self.assertTrue(any("Stage 3" in msg for msg in r["issues"]))
        recovered, review = self.plan(**spec, stop=2)
        self.assertAlmostEqual(recovered.Volume, self.shapes["part"].Volume)
        self.assertEqual(review["stages"][-1]["gouge"], 0)
        spec.update(tools=["wide", "first"])
        _, r = self.plan(**spec)
        self.assertAlmostEqual(r["stages"][2]["delta"], 0)
        self.assertIn("Stage 2 removes no stock", r["issues"])

    def test_initial_shortage_is_never_counted_as_a_gouge(self):
        _, r = self.plan(stock="Body", tool="small", strategy="Compare")
        self.assertEqual(len(r["stages"]), 1)
        self.assertAlmostEqual(r["shortage"], 2400)
        self.assertAlmostEqual(r["shortage_shape"].Volume, 2400)
        self.assertEqual(r["stages"][0]["gouge"], 0)
        _, r = self.plan(stock="Body", tool="small", strategy="Volumes", tools=["wide"])
        self.assertAlmostEqual(r["shortage"], 2400)
        self.assertAlmostEqual(r["stages"][1]["gouge"], 200 * pi)
        self.assertAlmostEqual(r["planned"], 160 * pi)

    def test_multiple_pieces_are_reported_and_whole_stock_removal_is_rejected(self):
        spec = dict(stock="Body", tool="blank", strategy="Volumes")
        shape, r = self.plan(**spec, tools=["split"])
        self.assertEqual(len(shape.Solids), 2)
        self.assertIn("Stage 1 leaves 2 separate solids", r["issues"])
        # A later invalid operation can be retained beyond the active checkpoint.
        self.shapes["all"] = self.shapes["blank"].copy()
        _, r = self.plan(**spec, tools=["first", "all"], stop=1)
        self.assertEqual(r["count"], 2)
        self.assertEqual(r["stop"], 1)
        with self.assertRaisesRegex(ValueError, "all material"):
            self.plan(**spec, tools=["first", "all"])

    def test_invalid_inputs_leave_original_geometry_untouched(self):
        original = self.shapes["part"].exportBrepToString()
        for case in (
            dict(source="surface"),
            dict(source="pair"),
            dict(stock="Body", tool="missing"),
            dict(stock="Body", tool="part"),
            dict(stock="Body"),
            dict(frame="unknown"),
            dict(strategy="Volumes"),
            dict(strategy="Compare", tools=["first"]),
            dict(strategy="Volumes", tools=["first", "first"]),
            dict(targets=["part"]),
            dict(targets=["surface"]),
            dict(targets=["fixture"] * 9),
            dict(count=2.5),
            dict(count=13),
            dict(stop=5),
            dict(stop=-2),
            dict(side="Up"),
            dict(xmin=-1),
            dict(xmin="Roll"),
            dict(turn="Extra"),
            dict(strategy="bad"),
        ):
            with self.subTest(args=case), self.assertRaises(ValueError):
                self.plan(**case)
        self.assertEqual(self.shapes["part"].exportBrepToString(), original)


class StockHistory(unittest.TestCase):
    def test_revision_reuse_prior_stock_undo_reopen_and_step_exclusion(self):
        d = Document()
        self.addCleanup(d.close)
        stock = d.create("block", "Original", length=40, width=20, height=10)
        part = d.create(
            "hole", "Target", target=stock, plane=stock + ".Top", x=10, y=10, diameter=8
        )
        before = d.state(), d.depth
        a = d.create("stock_plan", "First", source=part, stock="Body", tool=stock, count=4, stop=1)
        b = d.create("stock_plan", "Second", source=part, stock="Body", tool=a, count=3)
        self.assertEqual(set(d.active.parents[a]), {part, stock})
        self.assertEqual(set(d.active.parents[b]), {part, a})
        record = index(d.design[d.target]["features"])[a]
        self.assertTrue(record["hidden"])
        self.assertTrue(record["construction"])
        self.assertEqual({s["feature"] for s in d.model.scene()}, {part})
        self.assertAlmostEqual(d.active.stock_plans[b]["planned"], 120 * pi)
        d.revise(a, stop=2)
        self.assertAlmostEqual(d.active.stock_plans[b]["planned"], 80 * pi)
        d.undo()
        self.assertAlmostEqual(d.active.stock_plans[b]["planned"], 120 * pi)
        saved = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(a, zmin=-3, stock="Box", tool="")
        with self.assertRaises(ValueError):
            d.plan_feature("stock_plan", "Other", record["args"], a, construction=False)
        self.assertEqual((d.state(), d.depth), saved)
        with TemporaryDirectory() as directory:
            path = Path(directory, "Stock.FCStd")
            d.save(path)
            reopened = Document.open(path)
            self.addCleanup(reopened.close)
            self.assertEqual(reopened.active.stock_plans[a]["stop"], 1)
            reopened.revise(part, diameter=10)
            self.assertAlmostEqual(reopened.active.stock_plans[b]["planned"], 187.5 * pi)
            step = Path(directory, "Product.step")
            reopened.export_step(step)
            imported, _ = Document.from_step(step)
            self.addCleanup(imported.close)
            items = [solid for i in imported.model.scene() for solid in i["shape"].Solids]
            self.assertEqual(len(items), 1)
            self.assertAlmostEqual(items[0].Volume, 8000 - 250 * pi, places=5)
        d.undo()
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
