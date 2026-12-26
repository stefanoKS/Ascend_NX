"""Analytic material changes, stable hole references and native replay."""

from math import pi, tan, radians, dist
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
from assembly.actions import add_component, constrain
from core.design import index, packed_shape
from core.model import Document
from core.topology import axis_reference
from exchange.step import read_step


def points(d):
    elements = [
        dict(type="sketch_point", x=x, y=12, anchor=i) for x, i in ((10, 3), (30, 6), (50, 8))
    ]
    return d.create("sketch", "Hole sketch", plane="ABS.XY", elements=elements), elements


class Holes(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)
        self.a = self.d.create("block", "Stock", length=70, width=50, height=16)

    def drill(self, op="hole", **settings):
        data = dict(target=self.a, x=10, y=10, diameter=4)
        return self.d.create(op, "Drilling", **(data | settings))

    def removed(self, uid):
        body = self.d.active.shapes[uid]
        self.assertEqual(len(body.Solids), 1)
        self.assertTrue(body.isValid())
        return self.d.active.shapes[self.a].Volume - body.Volume

    def reject(self, op="hole", **settings):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.drill(op, **settings)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_seated_positions_deviations_replay_and_transfer(self):
        d = self.d
        d.parameter("Spacing", "length", "20 mm")
        h = self.drill(
            centers=[[10, 10], ["10 mm + Spacing", 10], [50, 10]],
            style="Counterbore",
            head_depth=3,
            head_diameter=10,
        )
        self.assertAlmostEqual(self.removed(h), 3 * pi * (13 * 4 + 3 * 25))
        self.assertEqual(d.active.anchors[h + ".Axis"].o, (10, 10, 13))
        self.assertEqual(d.active.anchors[h + ".Axis2"].o, (30, 10, 13))
        self.assertEqual(d.active.anchors[h + ".Axis3"].o, (50, 10, 13))
        wall = next(
            f
            for f in d.active.shapes[h].Faces
            if isinstance(f.Surface, Part.Cylinder)
            and abs(f.Surface.Center.x - 30) < 1e-6
            and abs(f.Surface.Radius - 2) < 1e-6
        )
        self.assertEqual(axis_reference(d.active, h, wall), h + ".Axis2")
        d.parameter("Spacing", "length", "22 mm")
        self.assertEqual(d.active.anchors[h + ".Axis2"].o, (32, 10, 13))
        d.undo()
        self.assertEqual(d.active.anchors[h + ".Axis2"].o, (30, 10, 13))
        d.revise(h, style="Countersink", angle=90)
        self.assertAlmostEqual(self.removed(h), 3 * pi * (13 * 4 + 3 * (25 + 10 + 4) / 3))
        with TemporaryDirectory() as td:
            path = Path(td) / "Seats.FCStd"
            d.save(path)
            doc = Document.open(path)
            try:
                self.assertAlmostEqual(dist(doc.active.anchors[h + ".Axis3"].o, (50, 10, 13)), 0)
                p = path.with_suffix(".step")
                doc.export_step(p)
                root, products, _ = read_step(p)
                (body,) = products[root]["bodies"]
                result = body["shape"]
                self.assertEqual(
                    len([f for f in result.Faces if isinstance(f.Surface, Part.Cone)]), 3
                )
                self.assertAlmostEqual(result.Volume, doc.active.shapes[h].Volume, 5)
            finally:
                doc.close()

    def test_project_datums_point_set_and_sketch_centres(self):
        d = self.d
        left = d.add("point", "P", xyz=(10, 10, 20))
        right = d.add("point", "Q", xyz=(45, 25, -3))
        h = self.drill(point_refs=[left, right])
        self.assertEqual(d.active.anchors[h + ".Axis"].o, (10, 10, 16))
        d.edit(right, xyz=(39, 26, 2))
        self.assertEqual(d.active.anchors[h + ".Axis2"].o, (39, 26, 16))
        path = d.create("curve_line", "Pitch", x=12, y=20, z=0, x2=60, y2=20, z2=0)
        group = d.create("point_set", "Stations", guide=path, count=4)
        set_hole = self.drill(source=group)
        self.assertAlmostEqual(self.removed(set_hole), 4 * 16 * 4 * pi)
        self.assertAlmostEqual(dist(d.active.anchors[set_hole + ".Axis3"].o, (44, 20, 16)), 0)
        d.revise(path, x2=54)
        self.assertAlmostEqual(dist(d.active.anchors[set_hole + ".Axis3"].o, (40, 20, 16)), 0)
        circles = d.create(
            "sketch",
            "Locators",
            plane="ABS.XY",
            elements=[
                dict(type="circle", x=20, y=22, diameter=2),
                dict(type="circle", x=38, y=19, diameter=3),
            ],
        )
        c = self.drill(source=circles)
        self.assertAlmostEqual(self.removed(c), 2 * 64 * pi)
        self.assertEqual(d.active.frames[c + ".Axis2"].o, (38, 19, 16))
        self.reject(centers=[[10, 10]], point_refs=[left])
        self.reject(source=group, centers=[[10, 10]])
        self.reject(centers=[[1, 2], [3, 5]])
        self.reject(centers=[[5, 7], [9, 7]])
        self.reject(point_refs=[left, left])
        self.reject(source=path)

    def test_axis_two_keeps_a_mated_pin_when_sketch_is_reordered(self):
        d = self.d
        base = d.commit(add_component(d, "Carrier", new_name="Plate", fixed=True))
        d.make_work_part(base)
        stock = d.create("block", "Support", length=70, width=40, height=10)
        source, rows = points(d)
        uid = d.create("hole", "Bores", target=stock, source=source, diameter=6)
        d.make_work_part("")
        pin = d.commit(add_component(d, "Pin", new_name="Dowel"))
        d.make_work_part(pin)
        d.create("cylinder", "Pin", diameter=6, height=12)
        d.make_work_part("")
        d.commit(constrain(d, "Coaxial", pin, base, "ABS.Z", uid + ".Axis2"))
        self.assertEqual(d.active.poses[pin].o[:2], (30, 12))
        d.make_work_part(base)
        moved = [dict(r, x=34 if r["anchor"] == 6 else r["x"]) for r in rows]
        d.revise(source, elements=[moved[1], moved[2], moved[0]])
        self.assertEqual(d.active.anchors[uid + ".Axis2"].o, (34, 12, 10))
        self.assertEqual(d.model.parts["root"].poses[pin].o[:2], (34, 12))
        before = d.state()
        with self.assertRaises(ValueError):
            d.revise(source, elements=[rows[0], rows[2]])
        self.assertEqual(d.state(), before)
        args = index(d.design[d.target]["features"])[uid]["args"]
        self.assertEqual(args["source_points"], [source + ".Point" + str(i) for i in (3, 6, 8)])
        with TemporaryDirectory() as td:
            path = Path(td) / "Coaxial.FCStd"
            d.save(path)
            reopened = Document.open(path)
            try:
                self.assertEqual(reopened.active.poses[pin].o[:2], (34, 12))
            finally:
                reopened.close()

    def test_start_until_offset_next_and_symmetric_material(self):
        d = self.d

        def plane(z):
            return d.add("plane", "Station " + str(z), mode="offset", plane="ABS.XY", distance=z)

        above = plane(20)
        mid = plane(8)
        near = plane(12)
        h = self.drill(
            through=False, depth=12, start_mode="Placement plane", plane=above, start_offset=1
        )
        self.assertAlmostEqual(self.removed(h), pi * 4 * 7)
        h = self.drill(termination="Until selected", end_plane=mid, end_offset=2)
        self.assertAlmostEqual(self.removed(h), pi * 4 * 10)
        d.edit(mid, distance=7)
        self.assertAlmostEqual(self.removed(h), pi * 4 * 11)
        h = self.drill(termination="Offset from exit", end_offset=2)
        self.assertAlmostEqual(self.removed(h), pi * 4 * 14)
        h = self.drill(termination="Symmetric", depth=10, plane=near)
        self.assertAlmostEqual(self.removed(h), pi * 4 * 9)
        blank = Part.makeBox(70, 50, 16).cut(Part.makeBox(30, 52, 4, Vector(-1, -1, 6)))
        split = d.create("imported", "Channel", brep=packed_shape(blank))
        for args, length in ((dict(termination="To next"), 6), (dict(centers=[[10, 10]]), 12)):
            h = self.drill(target=split, **args)
            self.assertAlmostEqual(blank.Volume - d.active.shapes[h].Volume, pi * 4 * length)
        self.reject(termination="Until selected", end_plane="ABS.YZ")
        self.reject(termination="Symmetric", depth=3, plane=near)
        self.reject(termination="Offset from exit", end_offset=19)
        self.reject(through=False, depth=10, start_mode="Placement plane", plane=mid)

    def test_drill_point_depth_options_and_reverse(self):
        cone = 2 / tan(radians(59))
        h = self.drill(through=False, bottom="Conical", tip_angle=118, depth=8)
        self.assertAlmostEqual(self.removed(h), pi * 4 * (8 + cone / 3))
        self.d.revise(h, depth_to="Tip", reverse=True)
        self.assertAlmostEqual(self.removed(h), pi * 4 * (8 - 2 * cone / 3))
        self.assertEqual(self.d.active.anchors[h + ".Axis"].o, (10, 10, 0))
        self.reject(bottom="Conical", through=False, depth=15)
        self.reject(bottom="Conical", through=False, depth=10, tip_angle=180)
        self.reject(bottom="Conical")

    def test_metric_thread_pilot_full_wall_and_symbolic_limits(self):
        d = self.d
        for fit, diameter in (("Fine", 6.4), ("Medium", 6.6), ("Coarse", 7.0)):
            h = self.drill(fastener="M6", fit=fit)
            self.assertAlmostEqual(self.removed(h), pi * diameter**2 * 4)
        s = self.drill(
            "threaded_hole",
            fastener="M6",
            centers=[[10, 10], [32, 25]],
            clearance=0.1,
            through=False,
            depth=11,
            style="Counterbore",
            head_diameter=9,
            head_depth=2,
            bottom="Conical",
            tip_angle=90,
            hand="Left",
            start=1,
            thread_span="Full wall",
            representation="Symbolic",
        )
        self.assertAlmostEqual(self.removed(s), 2 * pi * (2 * 4.5**2 + (9 + 2.6 / 3) * 2.6**2))
        paths = d.active.decorations[s]
        self.assertEqual(len(paths.Edges), 2)
        for e in paths.Edges:
            self.assertEqual(sorted(round(v.Point.z, 6) for v in e.Vertexes), [5, 13])
            self.assertAlmostEqual(e.Length, 8 * (1 + (2 * pi * 2.6) ** 2) ** 0.5, 4)
        self.assertEqual(d.active.frames[s + ".Axis2"].o, (32, 25, 14))
        self.reject(
            "threaded_hole", fastener="M6", centers=[[12, 8], [17.9, 8]], representation="Symbolic"
        )
        for args in (
            dict(clearance=0.55),
            dict(length=12),
            dict(thread_span="Full wall", start=11),
        ):
            self.reject(
                "threaded_hole",
                fastener="M6",
                through=False,
                depth=11,
                representation="Symbolic",
                **args,
            )

    def test_modeled_metric_bore_retains_unthreaded_run_past(self):
        d = self.d
        h = self.drill(
            "threaded_hole",
            fastener="M6",
            length=4,
            through=False,
            depth=8,
            representation="Modeled",
        )
        pilot = 8 * pi * 2.5**2
        self.assertGreater(self.removed(h), pilot)
        self.assertLess(self.removed(h), pilot + 4 * pi * (3**2 - 2.5**2))
        self.assertNotIn(h, d.active.decorations)
        self.assertEqual(d.active.frames[h + ".Axis"].o, (10, 10, 16))
        body = d.active.shapes[h]
        self.assertTrue(body.isInside(Vector(12.6, 10, 10), 1e-6, False))
        self.assertFalse(body.isInside(Vector(12.4, 10, 10), 1e-6, False))
