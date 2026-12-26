"""Manual, associative symmetry and guide layouts with station metadata."""

from math import dist, pi
from unittest import TestCase

from assembly import actions
from assembly.configuration import edit_pattern
from core.frames import ABS, Frame
from core.model import Document
from core.organize import modify
from core.rigid import mirrored
from .test_reference import record, member


class Layouts(TestCase):
    def setUp(self):
        d = self.d = Document()
        self.addCleanup(d.close)
        self.seed = d.commit(actions.add_component(d, "Pin", frame=Frame((10, 0, 1))))

    def create(self, layout, count=4, axis="ABS.Z", spacing=pi / 2, exclude=(), **options):
        return self.d.commit(
            actions.pattern(
                self.d,
                self.seed,
                axis,
                count,
                spacing,
                layout=layout,
                options=options,
                exclude=exclude,
            )
        )

    def test_grid_stations_do_not_jump_when_column_count_changes(self):
        d = self.d
        d.parameter("Span", "length", "30 mm")
        last = self.create(
            "Linear",
            4,
            "ABS.X",
            "10 mm",
            count2=2,
            pitch2=16,
            stagger=True,
            exclude=[3, 5],
            overrides=[[6, 1, 0, 2, 0]],
        )
        r = record(d, last)
        second = member(r, 1002)
        restored = member(r, 1001)
        self.assertEqual(d.model.world[second].o, (26, 16, 3))
        self.assertNotIn(restored, d.model.world)
        d.commit(edit_pattern(d, last, count=3))
        self.assertEqual(record(d, last)["exclude"], [3, 4])
        self.assertNotIn(restored, d.model.world)
        self.assertNotIn(last, d.model.world)
        self.assertEqual(d.model.world[second].o, (26, 16, 3))
        d.commit(edit_pattern(d, last, count=4, exclude=[]))
        self.assertEqual(d.model.world[restored].o, (15, 16, 1))
        self.assertEqual(d.model.world[last].o, (45, 16, 1))
        d.commit(modify(d, second, hidden=True))
        d.commit(edit_pattern(d, last, exclude=[6]))
        d.commit(edit_pattern(d, last, exclude=[], options={"spacing": "Span", "span": "Span"}))
        self.assertTrue(d.model.occurrences[second]["hidden"])
        self.assertEqual(d.model.world[second].o, (26, 16, 3))

    def test_orbit_orientation_polygon_helix_and_solved_pivot(self):
        d = self.d
        last = self.create("Circular", orientation="Fixed")
        self.assertLess(dist(d.model.world[last].o, (0, -10, 1)), 1e-6)
        self.assertEqual(d.model.world[last].x, ABS.x)
        d.commit(actions.move(d, self.seed, Frame((20, 0, 3))))
        self.assertLess(dist(d.model.world[last].o, (0, -20, 3)), 1e-6)
        polygon = self.create("Polygon", per_side=2)
        self.assertLess(dist(d.model.world[polygon].o, (10, -10, 3)), 1e-6)
        helix = self.create("Helix", 5, rise=12, reverse=True)
        self.assertLess(dist(d.model.world[helix].o, (20, 0, 15)), 1e-6)
        spiral = self.create("Spiral", 5, radial_pitch=8)
        self.assertLess(dist(d.model.world[spiral].o, (28, 0, 3)), 1e-6)

    def test_guide_fill_and_associative_mirror_follow_moved_seed(self):
        d = self.d
        guide = d.create("curve_arc", "Guide", radius=10, start=0, end=90)
        last = d.commit(
            actions.pattern(
                d,
                self.seed,
                "ABS.Z",
                3,
                5,
                layout="Along Curve",
                options=dict(path=guide, spacing="Fill"),
            )
        )
        self.assertLess(dist(d.model.world[last].o, (0, 10, 1)), 1e-6)
        self.assertLess(dist(d.model.world[last].x, (0, 1, 0)), 1e-6)
        d.revise(guide, end=180)
        self.assertLess(dist(d.model.world[last].o, (-10, 0, 1)), 1e-6)
        linked = self.create("Mirror", plane="ABS.ZX")
        pose = ABS.offset((12, 8, 4), (0.5, -0.7, 1))
        d.commit(actions.move(d, self.seed, pose))
        self.assertEqual(d.model.world[linked], mirrored(pose, d.active.frames["ABS.ZX"]))
        self.assertEqual(d.model.owners[linked], d.model.owners[self.seed])
        self.assertEqual(d.active.freedom[linked], 0)

    def test_invalid_layout_changes_are_atomic(self):
        d = self.d
        before = d.state(), d.depth
        for args in (
            dict(layout="Linear", axis="ABS.X", count=3, count2=2, axis2="ABS.X"),
            dict(layout="Linear", count=100, count2=100),
            dict(layout="Polygon", per_side=0),
            dict(layout="Circular", count=5),
            dict(layout="Spiral", radial_pitch="15 deg"),
            dict(layout="Helix", rise=0),
            dict(layout="Along Curve", path="ABS"),
            dict(layout="Along Curve", count="10 mm"),
            dict(layout="Unknown"),
            dict(layout="Linear", overrides=[[2, 0, 0, 1]]),
            dict(layout="Linear", exclude=[1]),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.create(**args)
            self.assertEqual((d.state(), d.depth), before)
