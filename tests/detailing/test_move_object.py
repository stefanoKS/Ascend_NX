"""M073. Rigid transfers of exact objects and local handle increments."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.design import index
from core.dimension_set import DimensionSet
from core.model import Document
from detailing.move_object import METHODS


class Moves(unittest.TestCase):
    def setUp(self):
        d = self.d = Document()
        self.addCleanup(d.close)
        self.a = d.add("csys", "First", offset=[10, 0, 0])
        self.b = d.add("csys", "Second", offset=[0, 10, 0], angles=[0, 0, 90])
        self.stock = d.create("block", "Block", x=7, y=-2, z=-1, length=6, width=4, height=2)

    def plan(self, method, **kwargs):
        return self.d.plan_feature(
            "move_body", "Moved", dict(method=method, target=self.stock, **kwargs)
        )

    def result(self, method, **kwargs):
        c = self.plan(method, **kwargs)
        return c.model.parts[self.d.target].shapes[c.uid]

    def center(self, shape, xyz):
        self.assertLess(math.dist(tuple(shape.CenterOfMass), xyz), 1e-6)
        self.assertAlmostEqual(shape.Volume, 48, 6)

    def test_twelve_methods_placed_centers_and_preserved_volume(self):
        line = self.d.create("curve_line", "Line", x=0, y=0, z=0, x2=0, y2=20, z2=0)
        pts = dict(start_ref=self.a + ".O", end_ref=self.b + ".O")
        examples = {
            "Dynamic": (dict(x=10, rz=90), (20, 0, 0)),
            "Delta XYZ": (dict(frame=self.b, x="1 in", z=-1), (10, 25.4, -1)),
            "Distance": (dict(axis="ABS.X", distance=20, reverse=True), (-10, 0, 0)),
            "Angle": (dict(axis="ABS.Z", angle=90), (0, 10, 0)),
            "Distance and angle": (dict(axis="ABS.Z", distance="1 in", angle=-90), (0, -10, 25.4)),
            "Point to point": (pts, (0, 10, 0)),
            "Between points": (dict(**pts, axis="ABS.Y", distance=-2), (10, math.sqrt(200) - 2, 0)),
            "Rotate by three points": (dict(**pts, origin="ABS.O"), (0, 10, 0)),
            "Align axes": (dict(axis=self.a + ".X", axis2=self.b + ".X"), (0, 10, 0)),
            "CSYS to CSYS": (dict(frame=self.a, destination=self.b, x=2), (0, 12, 0)),
            "Radial distance": (dict(axis="ABS.Z", distance=4), (14, 0, 0)),
            "Along curve": (dict(path=line, path_start=0.25, path_end=0.75, angle=0), (10, 10, 0)),
        }
        self.assertEqual(set(examples), set(METHODS))
        before = self.d.state()
        for method, (args, expected) in examples.items():
            with self.subTest(method=method):
                f = self.result(method, **args)
                self.center(f, expected)
                if method in (
                    "Angle",
                    "Dynamic",
                    "CSYS to CSYS",
                    "Align axes",
                    "Rotate by three points",
                ):
                    self.assertAlmostEqual(f.optimalBoundingBox(False).YLength, 6, 6)
        self.assertEqual(self.d.state(), before)

    def test_station_span_repetition_and_copy_exclusions(self):
        d = self.d
        for spacing, expected in (("Repeat", [15, 30, 45]), ("Divide span", [5, 10, 15])):
            c = self.plan(
                "Distance", axis="ABS.Y", distance=15, copy=True, count=3, distribution=spacing
            )
            b = c.model.parts[d.target]
            self.assertIn(self.stock, b.outputs)
            self.assertNotIn(self.stock, b.consumed)
            shape = b.shapes[c.uid]
            self.assertEqual(len(shape.Solids), 3)
            for item, y in zip(shape.Solids, expected, strict=True):
                self.center(item, (10, y, 0))
        f = self.result("Angle", axis="ABS.Z", angle=90, copy=True, count=3)
        for item, xyz in zip(f.Solids, [(0, 10, 0), (-10, 0, 0), (0, -10, 0)], strict=True):
            self.center(item, xyz)

    def test_unchanged_on_ambiguous_or_duplicate_moves(self):
        before = self.d.state()
        for method, args in (
            ("Align axes", dict(axis="ABS.X", axis2="ABS.X", reverse=True)),
            ("Angle", dict(copy=True, count=4, angle=90)),
            ("Dynamic", dict(copy=True)),
            ("Distance", dict(copy=True, count=1.5)),
            ("Distance", dict(targets=[self.stock])),
            ("Dynamic", dict(motions=[{"type": "rotate", "axis": "ABS.Z", "angle": 90}])),
            (
                "Rotate by three points",
                dict(origin="ABS.O", start_ref=self.a + ".O", end_ref=self.a + ".O"),
            ),
            ("Radial distance", dict(axis=self.a + ".Z")),
            ("Fixed", dict(transforms=[[[0, 0, 0], [2, 0, 0], [0, 1, 0], [0, 0, 1]]])),
            ("Distance", dict(distance="1 rad")),
            ("Along curve", dict(path=self.stock)),
        ):
            with self.subTest(method=method, args=args), self.assertRaises(ValueError):
                self.plan(method, **args)
            self.assertEqual(self.d.state(), before)

    def test_curve_rotation_and_sheet_transfer(self):
        d = self.d
        guide = d.create("curve_arc", "Guide", plane="ABS.XY", x=0, y=0, radius=10, start=0, end=90)
        shape = self.result("Along curve", path=guide, follow=True, angle=0)
        self.center(shape, (0, 10, 0))
        self.assertAlmostEqual(shape.optimalBoundingBox(False).YLength, 6, 6)
        line = d.create("curve_line", "Boundary", x=0, y=0, z=0, x2=8, y2=0, z2=0)
        sheet = d.create("extrude", "Sheet", section=line, end=3, output="Sheet")
        move = d.create(
            "move_body",
            "Three",
            method="Distance",
            axis="ABS.Z",
            target=self.stock,
            targets=[sheet, guide],
            distance=10,
            copy=False,
        )
        result = d.active.shapes[move]
        self.assertEqual((len(result.Solids), len(result.Faces)), (1, 7))
        self.assertEqual(set(d.active.outputs), {move})
        self.assertAlmostEqual(result.optimalBoundingBox(False).ZMin, 9, 6)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Shapes.FCStd"
            d.save(path)
            second = Document.open(path)
            self.addCleanup(second.close)
            self.assertEqual(d.state(), second.state())
            # Apply the curve switch to the mixed output while retaining the
            # sheet boundaries and all edges of the solid.
            for include, show in ((True, False), (False, False), (False, True)):
                filename = path.with_suffix(".step")
                sent = d.export_step(
                    filename,
                    include_curves=include,
                    visible_only=show,
                    visible={("", move)} if show else None,
                )
                read, info = Document.from_step(filename)
                self.addCleanup(read.close)
                self.assertEqual(
                    (info["solids"], info["sheets"], info["curve_edges"]), (1, 1, int(include))
                )
                self.assertAlmostEqual(info["area_mm2"], 112, 6)
                self.assertEqual(
                    sent["excluded"]["occurrence_counts"],
                    {} if include else {"Curves in mixed outputs": 1},
                )
                self.assertEqual(len(d.active.shapes[move].Edges), 17)

    def test_associative_and_fixed_datum_edit_step_and_native(self):
        d = self.d
        start = d.state()
        for linked in (True, False):
            fid = d.commit(
                self.plan(
                    "Point to point",
                    start_ref=self.a + ".O",
                    end_ref=self.b + ".O",
                    associative=linked,
                )
            )
            args = index(d.design[d.target]["features"])[fid]["args"]
            self.assertEqual(args["method"], "Point to point" if linked else "Fixed")
            self.assertEqual(self.b in d.active.parents[fid], linked)
            d.edit(self.b, offset=[0, 20, 0])
            value = (0, 20 if linked else 10, 0)
            self.center(d.active.shapes[fid], value)
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "Moved.FCStd"
                d.save(path)
                copy = Document.open(path)
                self.addCleanup(copy.close)
                self.center(copy.active.shapes[fid], value)
                exchange = path.with_suffix(".step")
                copy.export_step(exchange, schema="AP242", units="in")
                read, info = Document.from_step(exchange)
                self.addCleanup(read.close)
                self.assertEqual(info["solids"], 1)
                self.center(next(iter(read.active.shapes.values())).Solids[0], value)
            d.undo()
            d.undo()
            self.assertEqual(start, d.state())

    def test_chained_local_rotations_and_dimension_set(self):
        d = self.d
        steps = [
            dict(type="rotate", axis="self.Z", angle=90),
            dict(type="translate", axis="self.X", distance=12),
        ]
        fid = d.commit(self.plan("Dynamic", motions=steps))
        self.center(d.active.shapes[fid], (10, 12, 0))
        fields = DimensionSet(d, [fid])
        key = next(k for k, r in fields.entries.items() if r.path == ("motions", 1, "distance"))
        c, _ = fields.stage({key: "Rise = 3 cm"})
        self.center(c.model.parts[d.target].shapes[fid], (10, 30, 0))
        self.assertNotIn("Rise", d.meta["parameters"])
        d.commit(c)
        d.parameter("Rise", "length", "0.5 in")
        self.center(d.active.shapes[fid], (10, 12.7, 0))
