"""Check material, support dependencies, radial angles and exact native replay."""

from math import pi, tan, radians
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import FreeCAD  # noqa: F401  Load Part from the pinned runtime.
import Part
from core.model import Document
from core.cad_values import bounds
from exchange.step import read_step


class ExtentTests(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def feature(self, op, **args):
        return self.d.create(op, op.title() + str(self.d.depth), **args)

    def section(self, kind="circle", plane="ABS.XY", **args):
        if kind == "circle":
            args = {"x": 0, "y": 0, "diameter": 4, **args}
        return self.feature("sketch", plane=plane, elements=[dict(type=kind, **args)])

    def block(self, z, **args):
        return self.feature(
            "block", **(dict(x=-5, y=-5, z=z, length=10, width=10, height=5) | args)
        )

    def reject(self, op="extrude", **args):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.feature(op, **args)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def shape(self, uid):
        shape = self.d.active.shapes[uid]
        self.assertTrue(shape.isValid())
        return shape

    def test_independent_next_through_and_multi_target_bore(self):
        d = self.d
        a = self.block(1)
        b = self.block(-8)
        c = self.section()
        gap = self.feature(
            "extrude",
            section=c,
            start_limit="Until Next",
            limit="Until Next",
            target=a,
            targets=[b],
        )
        self.assertAlmostEqual(self.shape(gap).Volume, 16 * pi)
        self.assertTrue({a, b, gap} <= d.active.outputs.keys())
        hole = self.feature(
            "extrude",
            section=c,
            start_limit="Through All",
            limit="Through All",
            target=a,
            targets=[b],
            boolean="Subtract",
        )
        self.assertEqual(len(self.shape(hole).Solids), 2)
        self.assertAlmostEqual(self.shape(hole).Volume, 1000 - 40 * pi)
        self.assertFalse({a, b} & d.active.outputs.keys())
        d.revise(b, z=-10, height=6)
        self.assertAlmostEqual(self.shape(gap).Volume, 20 * pi)
        self.assertAlmostEqual(self.shape(hole).Volume, 1100 - 44 * pi)
        d.undo()
        self.assertAlmostEqual(self.shape(hole).Volume, 1000 - 40 * pi)
        self.reject(
            section=c,
            start_limit="Value",
            limit="Through All",
            target=a,
            targets=[b],
            boolean="Subtract",
        )
        self.reject(section=c, start_limit="Until Next", target=a)
        self.reject(section=c, target=a, targets=[a], limit="Through All")
        bad = self.block(0, x=0)
        self.reject(section=c, target=bad, limit="Until Next")

    def test_multi_target_unite_intersect_and_step(self):
        a, b = self.block(2), self.block(-7)
        c = self.section()
        uid = self.feature(
            "extrude", section=c, target=a, targets=[b], boolean="Unite", start=-4, end=4
        )
        self.assertAlmostEqual(self.shape(uid).Volume, 1000 + 16 * pi)
        self.assertEqual(len(self.shape(uid).Solids), 1)
        self.d.revise(uid, boolean="Intersect")
        self.assertAlmostEqual(self.shape(uid).Volume, 16 * pi)
        self.assertEqual(len(self.shape(uid).Solids), 2)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Two.FCStd"
            self.d.save(path)
            other = Document.open(path)
            try:
                self.assertEqual(len(other.active.shapes[uid].Solids), 2)
                path = path.with_suffix(".step")
                other.export_step(path)
                root, products, _ = read_step(path)
                shapes = [b["shape"] for b in products[root]["bodies"]]
                self.assertEqual(sum(len(s.Solids) for s in shapes), 2)
                self.assertAlmostEqual(sum(s.Volume for s in shapes), 16 * pi, 5)
            finally:
                other.close()

    def test_start_face_selected_end_datum_update_and_reverse(self):
        d = self.d
        a = self.block(-8)
        end = d.add("plane", "Stop", mode="offset", plane="ABS.XY", distance=5)
        c = self.section()
        d.parameter("Over", "length", "2 mm")
        h = self.feature(
            "extrude",
            section=c,
            start_limit="Until Selected",
            start_ref=a + ".Top",
            start_offset=-1,
            limit="Until Selected",
            end_plane=end,
            limit_offset="Over",
        )
        self.assertAlmostEqual(self.shape(h).Volume, 44 * pi)
        self.assertAlmostEqual(bounds(self.shape(h)).ZMin, -4)
        d.edit(end, distance=6)
        self.assertAlmostEqual(self.shape(h).Volume, 48 * pi)
        d.parameter("Over", "length", "1 mm")
        self.assertAlmostEqual(self.shape(h).Volume, 44 * pi)
        n = self.feature(
            "extrude",
            section=c,
            start_limit="Until Selected",
            start_ref=a + ".Top",
            limit="From Start",
            end=4,
            reverse=True,
        )
        self.assertAlmostEqual(bounds(self.shape(n)).ZMin, -7)
        self.assertAlmostEqual(bounds(self.shape(n)).ZMax, -3)
        d.revise(a, height=4)
        self.assertAlmostEqual(bounds(self.shape(n)).ZMax, -4)
        self.reject(section=c, start_limit="Until Selected", start_ref="ABS.YZ")
        self.reject(section=c, start_limit="Through All", start_offset=-1, target=a)

    def test_selected_vs_extended_and_direction_on_open_sheet(self):
        a = self.block(5, x=0)
        c = self.section()
        self.reject(section=c, start_limit="Value", limit="Until Selected", end_plane=a + ".Bottom")
        ext = self.feature("extrude", section=c, limit="Until Extended", end_plane=a + ".Bottom")
        self.assertAlmostEqual(self.shape(ext).Volume, 20 * pi)
        line = self.section("line", x=-1, y=0, x2=1, y2=0)
        sheet = self.feature(
            "extrude",
            section=line,
            direction="ABS.Y",
            start=2,
            end=5,
            limit="From Start",
            output="Sheet",
        )
        self.assertAlmostEqual(self.shape(sheet).Area, 10)
        self.assertAlmostEqual(bounds(self.shape(sheet)).YMax, 7)
        self.assertFalse(self.shape(sheet).Solids)
        edge = self.section("line", x=-1, y=4, x2=1, y2=4)
        face = next(key for key in self.d.active.frames if key.startswith(sheet + "."))
        e = self.feature(
            "extrude",
            section=edge,
            output="Sheet",
            start_limit="Until Selected",
            start_ref=face,
            end=2,
        )
        self.assertAlmostEqual(self.shape(e).Area, 4)

    def test_draft_profile_offset_and_analytic_cone(self):
        c = self.section()
        angle = 10
        slope = tan(radians(angle))
        uid = self.feature(
            "extrude", section=c, section_offset=1, draft_angle=angle, start=-3, end=5
        )
        r0 = 3 - 3 * slope
        r1 = 3 + 5 * slope
        self.assertAlmostEqual(self.shape(uid).Volume, 8 * pi * (r0**2 + r0 * r1 + r1**2) / 3)
        self.assertTrue(any(isinstance(f.Surface, Part.Cone) for f in self.shape(uid).Faces))
        self.d.revise(uid, output="Sheet")
        self.assertAlmostEqual(self.shape(uid).Area, pi * (r1 + r0) * (64 + (r1 - r0) ** 2) ** 0.5)
        p = self.section("rectangle", x=0, y=0, width=6, height=4)
        s = self.feature("extrude", section=p, section_offset=1, draft_angle=angle, end=5)
        self.assertAlmostEqual(
            self.shape(s).Volume, 48 * 5 + 14 * slope * 25 + 4 * slope**2 * 125 / 3
        )
        self.assertTrue(all(isinstance(f.Surface, Part.Plane) for f in self.shape(s).Faces))
        self.reject(section=c, end=10, draft_angle=-15)
        self.reject(section=p, section_offset=-4)
        self.reject(section=c, section_offset=-2)

    def test_symmetric_radial_limits_and_reversed_sheet(self):
        path = self.section("line", "ABS.ZX", x=0, y=5, x2=4, y2=5)
        d = self.d
        d.parameter("Sweep", "angle", "120 deg")
        h = self.feature(
            "revolve", section=path, axis="ABS.Z", limit="Symmetric", end="Sweep", closure="To axis"
        )
        self.assertAlmostEqual(self.shape(h).Volume, 100 * pi / 3)
        self.assertAlmostEqual(bounds(self.shape(h)).YMin, -5 * 3**0.5 / 2)
        self.assertAlmostEqual(bounds(self.shape(h)).YMax, 5 * 3**0.5 / 2)
        d.parameter("Sweep", "angle", "180 deg")
        self.assertAlmostEqual(self.shape(h).Volume, 50 * pi)
        u = self.feature(
            "revolve",
            section=path,
            axis="ABS.Z",
            start_limit="Until Selected",
            start_ref="ABS.YZ",
            start_offset=15,
            limit="Until Selected",
            end_plane="ABS.YZ",
            limit_offset=-15,
            output="Sheet",
        )
        self.assertAlmostEqual(self.shape(u).Area, 20 * radians(150))
        n = self.feature(
            "revolve",
            section=path,
            axis="ABS.Z",
            limit="From Start",
            start=30,
            end=45,
            output="Sheet",
            reverse=True,
        )
        self.assertAlmostEqual(self.shape(n).Area, 5 * pi)
        self.assertAlmostEqual(bounds(self.shape(n)).YMax, -2.5)
        self.reject(
            "revolve",
            section=path,
            axis="ABS.Z",
            limit="Until Selected",
            end_plane="ABS.XY",
            output="Sheet",
        )
        self.reject(
            "revolve",
            section=path,
            axis="ABS.Z",
            limit="From Start",
            start=30,
            end=365,
            output="Sheet",
        )

    def test_open_profile_explicit_closures_and_keep_side(self):
        c = self.section("line", x=0, y=3, x2=3, y2=0)
        h = self.feature("extrude", section=c, closure="Via origin")
        self.assertAlmostEqual(self.shape(h).Volume, 45)
        self.assertEqual(len(self.shape(c).Edges), 1)
        a = self.block(1)
        for side, area in (("Left", 75.5), ("Right", 24.5)):
            cut = self.feature(
                "extrude",
                section=c,
                closure=side + " of line",
                target=a,
                boolean="Subtract",
                limit="Through All",
            )
            self.assertAlmostEqual(self.shape(cut).Volume, area * 5)
        self.reject(section=c, closure="Left of line")
        self.reject(section=c, closure="Join ends")
