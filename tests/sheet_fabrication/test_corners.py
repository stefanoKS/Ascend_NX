"""Compare measured seams and neutral-fiber lengths against folded and flat stock."""

from math import cos, pi, radians, sin, sqrt, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.model import Document
from exchange.step import read_step
from sheetmetal.kernel import preferences


class CornerFabrication(unittest.TestCase):
    def setUp(self):
        self.d = d = Document()
        self.addCleanup(d.close)
        d.commit(preferences(d, thickness=2, radius=3))
        self.tab = d.create("sheet_tab", "Flat", length=80, width=40)

    def body(self, uid):
        result = self.d.active.shapes[uid]
        self.assertTrue(result.isValid())
        self.assertTrue(result.isClosed())
        self.assertEqual(len(result.Solids), 1)
        return result

    def rejected(self, op, target, **args):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.create(op, "Invalid", target=target, **args)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_true_miter_at_three_angles_and_reverse_direction(self):
        d = self.d
        d.parameter("Wall", "length", 15)
        tray = d.create("sheet_multi_flange", "Pair", target=self.tab, length="Wall", seam=0.7)
        flat = d.create("flat_pattern", "Blank", target=tray)
        for angle in (90, 50, 120, -75):
            with self.subTest(angle=angle):
                d.revise(tray, angle=angle)
                stock = d.active.sheets[tray]
                theta = radians(abs(angle))
                offset = 3 * sin(theta) - 0.7 / sqrt(2)
                addition = 15 * offset + 15**2 * cos(theta) / 2
                expected = 2 * (80 * 40 + 120 * (15 + 4 * theta) + 2 * addition)
                self.assertAlmostEqual(self.body(tray).Volume, expected, places=5)
                self.assertAlmostEqual(self.body(flat).Volume, expected, places=5)
                self.assertAlmostEqual(stock.corner_stats[0]["measured"], 0.7)
                self.assertAlmostEqual(stock.bends[0]["tip_width"], 40 + offset + 15 * cos(theta))
                self.assertAlmostEqual(self.body(flat).BoundBox.XLength, stock.flat_size[0])
                self.assertAlmostEqual(self.body(flat).BoundBox.YLength, stock.flat_size[1])
                self.assertAlmostEqual(d.active.decorations[flat].Length, 120)
                self.assertEqual(self.body(tray).BoundBox.ZMin < -0.1, angle < 0)
        d.parameter("Wall", "length", 20)
        self.assertAlmostEqual(d.active.sheets[tray].corner_stats[0]["measured"], 0.7)
        self.assertAlmostEqual(d.active.sheets[tray].flat_size[0], 100 + 4 * radians(75))

    def test_overlap_sides_exact_measurements_and_seam_rip(self):
        d = self.d
        first = d.create("sheet_flange", "Side", target=self.tab, edge="Right")
        next_wall = d.create("sheet_flange", "Back", target=first, edge="Back")
        close = d.create(
            "sheet_corner", "Overlap", target=next_wall, treatment="Overlap first", seam=0.8
        )

        def top_limits(shape):
            top = [v.Point for v in shape.Vertexes if v.Point.z > 29.99]
            right = max(v.y for v in top if v.x >= 83 - 1e-7)
            back = max(v.x for v in top if v.y >= 43 - 1e-7 and v.x < 83 - 1e-7)
            return right, back

        a, b = top_limits(self.body(close))
        self.assertAlmostEqual(a, 45)
        self.assertAlmostEqual(b, 82.2)
        self.assertAlmostEqual(d.active.sheets[close].corner_stats[0]["measured"], 0.8)
        seam = d.create(
            "sheet_rip", "Reopen", target=close, edge="Back", end="Start", rip_mode="Seam", gap=1.5
        )
        self.assertAlmostEqual(self.body(close).Volume - self.body(seam).Volume, 0.7 * 25 * 2)
        self.assertAlmostEqual(d.active.sheets[seam].corner_stats[0]["measured"], 1.5)
        self.rejected("sheet_rip", seam, edge="Back", end="Finish", rip_mode="Seam", gap=1.5)
        self.rejected("sheet_rip", close, edge="Right", end="Finish", gap=1)
        self.rejected("sheet_corner", close, corner="Front / Right")
        self.rejected("sheet_corner", close, seam=0)
        self.rejected("sheet_flange", close, edge="Right")
        before = d.state()
        with self.assertRaisesRegex(ValueError, "matching"):
            d.revise(first, angle=55)
        self.assertEqual(d.state(), before)

    def test_four_wall_corner_reliefs_independent_edits_table_and_native_step(self):
        d = self.d
        sides = ["Right", "Left", "Front", "Back"]
        fold = d.create(
            "sheet_multi_flange",
            "Tray",
            target=self.tab,
            sides=sides,
            length=20,
            notch="Circular",
            size=3,
            treatment="Miter",
            seam=1,
        )
        one = d.create(
            "sheet_corner",
            "Square",
            target=fold,
            corner="Left / Front",
            notch="Square",
            size=3,
            treatment="Miter",
            seam=1,
        )
        two = d.create(
            "sheet_corner",
            "One overlap",
            target=one,
            corner="Front / Right",
            notch="V",
            size=3,
            treatment="Overlap second",
            seam=0.5,
        )
        self.assertAlmostEqual(self.body(fold).Volume - self.body(one).Volume, 2 * 9 * (1 - pi / 4))
        stats = {c["corner"]: c for c in d.active.sheets[two].corner_stats}
        self.assertEqual(len(stats), 4)
        self.assertEqual(stats["Left / Front"]["notch"], "Square")
        self.assertAlmostEqual(stats["Right / Back"]["measured"], 1)
        self.assertAlmostEqual(stats["Front / Right"]["measured"], 0.5)
        flat = d.create("flat_pattern", "Flat", target=two)
        self.assertAlmostEqual(self.body(flat).Volume, self.body(two).Volume, places=5)
        self.assertEqual(len(d.active.decorations[flat].Edges), 4)
        self.assertAlmostEqual(d.active.decorations[flat].Length, 216)
        d.commit(preferences(d, table=[[2, 3, 90, 6.5]]))
        self.assertAlmostEqual(
            self.body(flat).Volume - self.body(two).Volume, 2 * 216 * (6.5 - 2 * pi), places=5
        )
        self.assertAlmostEqual(self.body(flat).BoundBox.XLength, 133)
        self.assertAlmostEqual(self.body(flat).BoundBox.YLength, 93)
        with TemporaryDirectory() as folder:
            native = Path(folder) / "Tray.FCStd"
            step = Path(folder) / "Tray.step"
            d.save(native)
            restored = Document.open(native)
            self.addCleanup(restored.close)
            self.assertEqual(restored.active.parents[two], [one])
            self.assertAlmostEqual(restored.active.shapes[flat].Volume, self.body(flat).Volume)
            restored.export_step(step)
            root, products, _ = read_step(step)
            (body,) = products[root]["bodies"]
            self.assertEqual(body["name"], "One overlap")
            self.assertAlmostEqual(body["shape"].Volume, self.body(two).Volume, places=4)
            radii = [
                round(f.Surface.Radius, 6)
                for f in body["shape"].Faces
                if isinstance(f.Surface, Part.Cylinder)
            ]
            self.assertEqual(radii.count(5), 4)
            old = restored.state()
            restored.revise(two, seam=0.75)
            self.assertAlmostEqual(
                restored.active.shapes[two].Volume, self.body(two).Volume - 10, places=5
            )
            restored.undo()
            self.assertEqual(restored.state(), old)

    def test_length_reference_radius_and_two_different_end_miters(self):
        d = self.d
        leg = d.create(
            "sheet_flange",
            "Mitered",
            target=self.tab,
            bend_radius=4,
            length=24,
            length_basis="Outside",
            start_angle=15,
            finish_angle=20,
        )
        sheet = d.active.sheets[leg]
        height = 18
        expected_tip = 40 - height * (tan(radians(15)) + tan(radians(20)))
        self.assertAlmostEqual(sheet.bends[0]["tip_width"], expected_tip)
        self.assertAlmostEqual(self.body(leg).BoundBox.ZMax, 24)
        expected = 2 * (80 * 40 + 40 * 5 * pi / 2 + height * (40 + expected_tip) / 2)
        self.assertAlmostEqual(self.body(leg).Volume, expected)
        d.revise(leg, length_basis="Inside")
        self.assertAlmostEqual(self.body(leg).BoundBox.ZMax, 26)
        d.revise(leg, length_basis="Mid-plane")
        self.assertAlmostEqual(self.body(leg).BoundBox.ZMax, 25)
        self.rejected("sheet_flange", leg)
        for args in (
            dict(start_angle=89),
            dict(finish_angle=-5),
            dict(bend_radius=-1),
            dict(length=3, length_basis="Outside"),
        ):
            self.rejected("sheet_flange", self.tab, **args)

    def test_web_relief_profiles_and_end_independence(self):
        d = self.d
        fold = d.create("sheet_flange", "Side", target=self.tab)
        area = {"Round": 4 + 2 * pi, "V": 6, "Square": 12}
        for style, cut in area.items():
            form = d.create(
                "sheet_relief",
                style,
                target=fold,
                end="Start",
                profile_shape=style,
                width=4,
                depth=3,
            )
            self.assertAlmostEqual(
                self.body(fold).Volume - self.body(form).Volume, 2 * (cut + 4 * (2 * pi + 25))
            )
        second = d.create(
            "sheet_relief",
            "Other",
            target=form,
            end="Finish",
            profile_shape="Round",
            width=4,
            depth=3,
        )
        self.assertAlmostEqual(
            self.body(form).Volume - self.body(second).Volume,
            2 * (area["Round"] + 4 * (2 * pi + 25)),
        )
        self.rejected("sheet_relief", fold, width=4, depth=1, profile_shape="Round")
        self.rejected("sheet_multi_flange", fold, sides=["Right", "Back"])
        self.rejected("sheet_multi_flange", self.tab, sides=["Back", "Back"])
        self.rejected("sheet_multi_flange", self.tab, angle=60, treatment="Overlap second")
        self.rejected("sheet_multi_flange", self.tab, size=42, notch="Square")

    def test_patterned_slot_in_flat_leg_rebends_and_louver_clears(self):
        d = self.d
        fold = d.create("sheet_multi_flange", "Pair", target=self.tab, length=30)
        flat = d.create("sheet_unbend", "Unbend", target=fold)
        cut = d.create(
            "sheet_cutout",
            "Slots",
            target=flat,
            kind="Slot",
            panel="Right 1",
            x=8,
            y=10,
            rotation=30,
            width=4,
            height=8,
            columns=2,
            rows=2,
            pitch_x=12,
            pitch_y=16,
            clearance=2,
        )
        rebend = d.create("sheet_rebend", "Formed", target=cut)
        expected = 4 * 2 * (4 * pi + 4 * 4)
        self.assertAlmostEqual(
            self.body(fold).Volume - self.body(rebend).Volume, expected, places=5
        )
        self.assertAlmostEqual(self.body(cut).Volume, self.body(rebend).Volume, places=5)
        self.assertFalse(self.body(rebend).isInside(Vector(84, 10, 13), 1e-6, True))
        self.assertTrue(self.body(rebend).isInside(Vector(84, 10, 19), 1e-6, True))
        self.rejected("sheet_cutout", fold, kind="Slot", height=4, width=8)
        self.rejected("sheet_cutout", fold, kind="Circle", columns=2, pitch_x=2)
        self.rejected("sheet_cutout", fold, kind="Circle", columns=9, rows=8)
        louver = d.create(
            "sheet_form",
            "Vent",
            target=self.tab,
            style="Louver",
            width=9,
            length=22,
            x=17,
            y=19,
            columns=2,
            pitch_x=36,
            rotation=25,
        )
        self.assertGreater(self.body(louver).BoundBox.ZMax, 4)
        self.assertEqual(len(d.active.sheets[louver].details), 2)
        self.rejected(
            "sheet_form",
            self.tab,
            style="Louver",
            width=9,
            length=22,
            x=17,
            y=19,
            rotation=25,
            clearance=8,
        )
