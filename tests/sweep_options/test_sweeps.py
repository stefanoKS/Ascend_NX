"""Model and exchange checks for sweep laws, guide choices and persistent edge picks."""

from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.cad_values import bounds
from core.design import index
from core.model import Document
from exchange.step import read_step


class Sweeps(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def add(self, op, **fields):
        return self.d.create(op, op + " " + str(self.d.depth), **fields)

    def shape(self, uid):
        s = self.d.active.shapes[uid]
        self.assertTrue(s.isValid())
        s.check(True)
        return s

    def rectangle(self):
        return self.add("sketch", elements=[dict(type="rectangle", x=-5, y=-2, width=10, height=4)])

    def invalid(self, uid, **args):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **args)
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def point(self, shape, xyz, tolerance=1e-5):
        self.assertLess(shape.distToShape(Part.Vertex(Vector(*xyz)))[0], tolerance)

    def test_twist_rebuild_undo_and_native_step(self):
        g = self.add("curve_line", z2=80)
        r = self.rectangle()
        d = self.d
        d.parameter("Turn", "angle", "90 deg")
        uid = self.add("sweep", section=r, guide=g, placement="On guide", twist="Turn")
        s = self.shape(uid)
        self.assertAlmostEqual(s.Volume, 3200, delta=0.002)
        self.point(s, (2, 5, 80))
        self.point(s, (7 / sqrt(2), 3 / sqrt(2), 40))
        before = d.state()
        d.parameter("Turn", "angle", "0 deg")
        self.assertAlmostEqual(self.shape(uid).Volume, 3200)
        self.point(self.shape(uid), (5, 2, 80))
        d.undo()
        self.assertEqual(d.state(), before)
        self.invalid(uid, twist=900)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Rotor.FCStd"
            d.save(path)
            other = Document.open(path)
            try:
                self.point(other.active.shapes[uid], (2, 5, 80))
                output = path.with_suffix(".step")
                other.export_step(output)
                root, products, _ = read_step(output)
                bodies = products[root]["bodies"]
                self.assertEqual(len(bodies), 1)
                exchanged = bodies[0]["shape"]
                self.assertTrue(exchanged.isValid())
                self.assertAlmostEqual(exchanged.Volume, 3200, delta=0.003)
                self.point(exchanged, (7 / sqrt(2), 3 / sqrt(2), 40), 1e-4)
            finally:
                other.close()

    def test_guide_limits_reversed_wall_and_surface(self):
        g = self.add("curve_line", z2=80)
        tube = self.add(
            "tube",
            guide=g,
            size_by="Wall",
            wall="1 mm",
            diameter=12,
            path_start=10,
            path_end=75,
            reverse=True,
        )
        s = self.shape(tube)
        self.assertAlmostEqual(s.Volume, 52 * 11 * pi)
        self.assertAlmostEqual(bounds(s).ZMin, 20)
        self.assertAlmostEqual(bounds(s).ZMax, 72)
        self.invalid(tube, wall=6)
        self.invalid(tube, path_start=75)
        self.invalid(tube, path_end="5 mm")
        self.d.revise(tube, output="Sheet")
        self.assertAlmostEqual(self.shape(tube).Area, 52 * 12 * pi)
        self.d.revise(tube, thickness=1, symmetric=True)
        self.assertAlmostEqual(self.shape(tube).Volume, 52 * 12 * pi, 4)

    def test_station_positions_intervals_and_smooth(self):
        g = self.add("curve_line", z2=80)
        profiles = [self.add("curve_circle", radius=r, x=i * 10) for i, r in enumerate((1, 3, 2))]
        swept = self.add(
            "swept",
            guides=[g],
            sections=profiles,
            stations="0,25,100",
            placement="On guide",
            output="Solid",
            transition="Intervals",
        )
        self.assertAlmostEqual(self.shape(swept).Volume, pi * (20 * 13 + 60 * 19) / 3, 5)
        self.point(self.shape(swept), (3, 0, 20))
        for values in ("0, 25", "0,0,100", "0,110,100", "10,30,100"):
            self.invalid(swept, stations=values)
        self.invalid(swept, law_points=[[50, 1, 45]])
        self.d.revise(swept, transition="Smooth")
        self.point(self.shape(swept), (3, 0, 20))
        self.d.revise(swept, stations="0,50,100", output="Sheet")
        self.assertFalse(self.shape(swept).Solids)
        self.point(self.shape(swept), (3, 0, 40))
        self.d.revise(profiles[1], radius=4)
        self.point(self.shape(swept), (4, 0, 40))

    def test_two_guides_scale_orientation_and_spine_edit(self):
        g = self.add("curve_line", z2=80)
        h = self.add("curve_line", x=10, x2=20, z2=80)
        circle = self.add("curve_circle", radius=5)
        swept = self.add(
            "swept",
            guides=[g, h],
            sections=[circle],
            placement="On guide",
            scale_by_guide=True,
            output="Solid",
        )
        self.assertAlmostEqual(self.shape(swept).Volume, pi * 80 * 175 / 3, delta=0.001)
        self.invalid(swept, guides=[g])
        r = self.rectangle()
        self.d.revise(h, x2=0, y2=10)
        sw = self.add("sweep", guide=g, section=r, placement="On guide", alignment="Spine", path=h)
        self.point(self.shape(sw), (2, 5, 80))
        self.point(self.shape(sw), (7 / sqrt(2), 3 / sqrt(2), 40))
        self.assertAlmostEqual(self.shape(sw).Volume, 3200, delta=0.1)
        self.d.revise(sw, reverse_spine=True)
        self.point(self.shape(sw), (2, 5, 0))
        self.point(self.shape(sw), (5, 2, 80))
        self.invalid(sw, path=g)
        self.invalid(sw, alignment="Fixed up", axis="ABS.Z")
        self.d.revise(sw, alignment="Fixed up", axis="ABS.Y")
        self.point(self.shape(sw), (2, 5, 80))
        self.d.revise(sw, alignment="Parallel")
        self.point(self.shape(sw), (5, 2, 80))

    def test_station_law_offset_sheet_thickness_and_boolean(self):
        g = self.add("curve_line", z2=80)
        c = self.add("curve_circle", radius=4)
        sw = self.add(
            "sweep",
            guide=g,
            section=c,
            section_offset=1,
            placement="On guide",
            law_points=[[25, 2, 0]],
            transition="Intervals",
        )
        self.assertAlmostEqual(self.shape(sw).Volume, pi * 80 * 175 / 3, 5)
        self.point(self.shape(sw), (10, 0, 20))
        for law in ([[0, 1, 0]], [[25, -1, 0]], [[1, 2]], [[50, 1, 0], [30, 1, 90]]):
            self.invalid(sw, law_points=law)
        self.invalid(sw, section_offset=-4)
        line = self.add("curve_line", x=-5, x2=5, z2=0)
        strip = self.add(
            "sweep", guide=g, section=line, output="Sheet", thickness=1, symmetric=True
        )
        self.assertAlmostEqual(self.shape(strip).Volume, 800)
        self.assertAlmostEqual(bounds(self.shape(strip)).YMin, -0.5)
        b = self.add("block", x=-10, y=-10, z=0, length=20, width=20, height=80)
        cut = self.add(
            "variational_sweep",
            guide=g,
            diameter=6,
            mid_diameter=6,
            end_diameter=6,
            boolean="Subtract",
            target=b,
        )
        self.assertAlmostEqual(self.shape(cut).Volume, 32000 - 720 * pi)
        self.assertNotIn(b, self.d.active.outputs)
        self.invalid(cut, output="Sheet")

    def test_edge_reference_moves_with_support_and_reopens(self):
        b = self.add("block", length=30, width=20, height=10)
        t = self.add("tube", guide=b, guide_edges=[[15, 0, 10]], size_by="Wall", wall=1)
        self.assertIn(b, self.d.active.outputs)
        self.assertEqual(
            index(self.d.design[self.d.target]["features"])[t]["args"]["guide_refs"][0]["supports"][
                1:
            ],
            ["Front", "Top"],
        )
        self.invalid(t, guide_edges=[[30, 0, 10]])
        self.invalid(t, guide_edges=[[15, 0, 10], [15, 20, 10]])
        self.d.revise(b, length=20, height=14)
        self.assertAlmostEqual(self.shape(t).Volume, 220 * pi)
        self.assertAlmostEqual(bounds(self.shape(t)).ZMax, 20)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Handle.FCStd"
            self.d.save(path)
            other = Document.open(path)
            try:
                other.revise(b, length=50, height=18)
                self.assertAlmostEqual(other.active.shapes[t].Volume, 550 * pi)
                self.assertAlmostEqual(bounds(other.active.shapes[t]).ZMax, 24)
            finally:
                other.close()

    def test_curved_tangent_guide_partial_and_profile_alignment(self):
        line = self.add("curve_line", x=30, y=-20, x2=30, y2=0, z2=0)
        arc = self.add("curve_arc", radius=30, start=0, end=90)
        path = self.add("composite", sections=[line, arc])
        tube = self.add("tube", guide=path, diameter=6, bore=4, path_start=10, path_end=80)
        self.assertAlmostEqual(self.shape(tube).Volume, (20 + 15 * pi) * 0.7 * 5 * pi, 4)
        r = self.rectangle()
        sweep = self.add(
            "sweep", guide=path, section=r, placement="On guide", alignment="Fixed up", axis="ABS.Z"
        )
        self.assertAlmostEqual(self.shape(sweep).Volume, (20 + 15 * pi) * 40, 3)
        self.point(self.shape(sweep), (32, -20, 5))
        self.point(self.shape(sweep), (0, 32, 5))

    def test_loft_offset_and_legacy_network(self):
        a = self.add("curve_circle", radius=1)
        b = self.add("curve_circle", radius=3, z=20)
        loft = self.add("through_curves", sections=[a, b], output="Solid", section_offset=1)
        self.assertAlmostEqual(self.shape(loft).Volume, 20 * pi * 28 / 3, 5)
        cross1 = self.add("curve_line", x2=5, z2=0)
        cross2 = self.add("curve_line", x2=5, z=10, z2=10)
        guide1 = self.add("curve_line", z2=10)
        guide2 = self.add("curve_line", x=5, x2=5, z2=10)
        sheet = self.add("swept", sections=[cross1, cross2], guides=[guide1, guide2])
        self.assertAlmostEqual(self.shape(sheet).Area, 50, 6)
        self.invalid(sheet, output="Solid")
        self.invalid(sheet, path_end=50)
