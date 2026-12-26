"""Measured placement, loft correspondence and crossing-network behavior."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory

from core.cad_values import bounds
from exchange.step import read_step
from tests.accept_curves.actions import NativeCase, distance
from verification.actions import undo_redo, roundtrip


class Alignment(NativeCase):
    def reject(self, uid, **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **changes)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_placement_in_section_frame(self):
        g = self.line((0, 0, 0), (0, 0, 10))
        s = self.new("sketch", elements=[dict(type="rectangle", x=3, y=5, width=10, height=4)])
        p = self.d.add("point", "Attachment", xyz=(3, 5, 40))
        u = self.new(
            "swept", sections=[s], guides=[g], placement="On guide", output="Solid", x=2, y=-3
        )

        def check(minx, miny):
            box = bounds(self.shape(u))
            self.assertAlmostEqual(box.XMin, minx, places=5)
            self.assertAlmostEqual(box.YMin, miny, places=5)
            self.assertAlmostEqual(self.shape(u).Volume, 400)

        check(-3, -5)
        self.change(u, anchor="Sketch origin")
        check(5, 2)
        self.change(u, anchor="Start")
        check(2, -3)
        self.change(u, anchor="At percent", parameter=50)
        check(-8, -7)
        self.reject(u, parameter=110)
        self.change(u, anchor="Datum", position=p)
        check(2, -3)
        self.change(p, xyz=(8, 7, 0))
        check(-3, -5)
        self.reject(u, position="")
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_automatic_closed_loft(self):
        refs = [self.line((x, y, 0), (x, y, 10)) for x, y in ((0, 0), (30, 0), (30, 10), (0, 10))]
        u = self.new("through_curves", sections=refs, ruled=True)
        self.assertAlmostEqual(self.shape(u).Area, 700)
        self.change(u, closed_v=True)
        self.assertAlmostEqual(self.shape(u).Area, 800)
        self.assertEqual(len(self.shape(u).Faces), 4)
        self.reject(u, sections=refs[:2])
        self.reject(u, section_match="Segments")
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_circular_seams_exact_volume_native_and_step(self):
        rings = [self.new("curve_circle", radius=10, z=z) for z in (0, 20)]
        u = self.new(
            "through_curves", sections=rings, ruled=True, output="Solid", section_match="Arc length"
        )
        self.assertAlmostEqual(self.shape(u).Volume, 2000 * pi, delta=1e-4)
        self.change(u, seams={rings[1]: 25})
        # Linear interpolation between unit directions 90 degrees apart
        # yields radius^2 = R^2 ((1-t)^2+t^2).
        s = self.shape(u)
        self.assertAlmostEqual(s.Volume, 2000 * pi * 2 / 3, delta=0.001)
        self.assertLess(distance(s, (5, 5, 10)), 1e-6)
        self.reject(u, count=0)
        self.reject(u, seams={rings[1]: 100})
        self.reject(u, seams={"gone": 20})
        self.reject(u, section_flips=["gone"])
        self.reject(u, normal_to_ends=True)
        undo_redo(self.d, self.before)
        roundtrip(self.d)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Aligned.step"
            self.d.export_step(path)
            root, parts, _ = read_step(path)
            body = parts[root]["bodies"][0]["shape"]
            self.assertTrue(body.isValid())
            self.assertAlmostEqual(body.Volume, 2000 * pi * 2 / 3, delta=0.003)
            self.assertLess(distance(body, (5, 5, 10)), 1e-5)

    def test_smooth_normal_to_both_end_sections(self):
        rings = [self.new("curve_circle", radius=r, z=10 * i) for i, r in enumerate((5, 7, 5))]
        u = self.new(
            "through_curves", sections=rings, section_match="Segments", ruled=True, output="Solid"
        )
        self.assertAlmostEqual(self.shape(u).Volume, 20 * pi * (25 + 35 + 49) / 3, delta=1e-4)
        self.change(u, ruled=False, output="Sheet", normal_to_ends=True)
        for face in self.shape(u).Faces:
            a, b, c, d = face.ParameterRange
            for t in (c, d):
                self.assertAlmostEqual(face.normalAt((a + b) / 2, t).z, 0, places=6)
        self.assertLess(distance(self.shape(u), (7, 0, 10)), 1e-6)
        self.change(rings[1], radius=9)
        self.assertLess(distance(self.shape(u), (9, 0, 10)), 1e-6)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_unlike_segment_counts_and_reversal(self):
        a = self.line((0, 0, 0), (10, 0, 0))
        x = self.line((10, 5, 0), (8, 5, 0))
        y = self.line((8, 5, 0), (0, 5, 0))
        b = self.new("composite", sections=[x, y])
        u = self.new(
            "through_curves", sections=[a, b], section_match="Arc length", section_flips=[b]
        )
        self.assertAlmostEqual(self.shape(u).Area, 50)
        self.assertLess(distance(self.shape(u), (3, 2, 0)), 1e-6)
        self.reject(u, section_match="Segments")
        self.reject(u, seams={a: 5})
        self.reject(u, section_flips=[])
        roundtrip(self.d)

    def test_mesh_orient_and_crossings_only(self):
        a = self.line((0, 0, 0), (10, 0, 0))
        b = self.new(
            "studio_spline", points=[[10, 5, 0], [7.5, 5, 3], [5, 5, 0], [2.5, 5, 3], [0, 5, 0]]
        )
        c = self.line((0, 10, 0), (10, 10, 0))
        guides = [self.line((x, 10, 0), (x, 0, 0)) for x in (0, 5, 10)]
        u = self.new("curve_mesh", sections=[a, b, c], guides=guides, auto_orient=True)
        self.assertEqual(len(self.shape(u).Faces), 4)
        self.assertLess(distance(self.shape(u), (7.5, 5, 3)), 1e-6)
        self.reject(u, auto_orient=False)
        self.reject(u, guides=[guides[1], guides[0], guides[2]])
        self.change(u, auto_orient=False, section_flips=[b], guide_flips=guides)
        self.assertLess(distance(self.shape(u), (7.5, 5, 3)), 1e-6)
        self.change(u, mesh_method="Through crossings")
        self.assertEqual(len(self.shape(u).Faces), 1)
        self.assertAlmostEqual(self.shape(u).Area, 100)
        self.assertAlmostEqual(distance(self.shape(u), (7.5, 5, 3)), 3)
        for x in (0, 5, 10):
            for y in (0, 5, 10):
                self.assertLess(distance(self.shape(u), (x, y, 0)), 1e-6)
        self.reject(u, mesh_method="Invalid")
        undo_redo(self.d, self.before)
        roundtrip(self.d)
