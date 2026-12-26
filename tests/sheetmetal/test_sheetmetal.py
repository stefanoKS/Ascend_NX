"""Analytic checks use a separate bend calculation and the resulting exact solids."""

from math import pi, dist
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
from core.model import Document
from exchange.step import read_step, write_step
from sheetmetal.kernel import preferences


def radii(body):
    return sorted(
        round(f.Surface.Radius, 6) for f in body.Faces if isinstance(f.Surface, Part.Cylinder)
    )


class Stock(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)
        self.d.commit(preferences(self.d, thickness=2, radius=3))
        self.tab = self.d.create("sheet_tab", "Base", length=80, width=40)

    def shape(self, uid):
        body = self.d.active.shapes[uid]
        self.assertTrue(body.isValid())
        self.assertEqual(len(body.Solids), 1)
        return body

    def rejected(self, op, target, **args):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.create(op, "Invalid", target=target, **args)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_bracket_replay_and_exchange_scope(self):
        d = self.d
        b = d.create("sheet_flange", "Vertical", target=self.tab, length=25, angle=90)
        pattern = d.create("flat_pattern", "Developed", target=b, spacing=12)
        folded = self.shape(b)
        flat = self.shape(pattern)
        length = 105 + 2 * pi
        self.assertEqual(set(d.active.outputs), {b, pattern})
        self.assertTrue(d.active.outputs[pattern]["construction"])
        self.assertAlmostEqual(flat.Volume, length * 40 * 2, 6)
        self.assertAlmostEqual(flat.BoundBox.XLength, length)
        self.assertAlmostEqual(flat.BoundBox.XMin - folded.BoundBox.XMax, 12)
        self.assertAlmostEqual(folded.Volume, flat.Volume, 6)
        self.assertEqual(radii(folded), [3, 5])
        self.assertAlmostEqual(folded.BoundBox.XMax, 85)
        self.assertAlmostEqual(folded.BoundBox.ZMax, 30)
        self.assertAlmostEqual(d.active.decorations[pattern].Length, 40)
        self.assertAlmostEqual(
            d.active.decorations[pattern].Edges[0].CenterOfMass.x - flat.BoundBox.XMin, 80 + pi
        )
        with TemporaryDirectory() as td:
            path = Path(td) / "Bracket.FCStd"
            d.save(path)
            reopened = Document.open(path)
            try:
                self.assertAlmostEqual(reopened.active.shapes[pattern].Volume, length * 80, 6)
                self.assertEqual(radii(reopened.active.shapes[b]), [3, 5])
                p = path.with_suffix(".step")
                reopened.export_step(p)
                root, products, _ = read_step(p)
                (body,) = products[root]["bodies"]
                exact = body["shape"]
                self.assertEqual(body["name"], "Vertical")
                self.assertAlmostEqual(exact.Volume, length * 80, 5)
                self.assertEqual(radii(exact), [3, 5])
                self.assertAlmostEqual(exact.BoundBox.ZMax, 30, 5)
                with self.assertRaises(ValueError):
                    reopened.export_step(p, scope="selection", selection=[pattern])
                reopened.revise(b, angle=45)
                self.assertAlmostEqual(reopened.active.sheets[pattern].flat_size[0], 105 + pi)
                reopened.undo()
                self.assertAlmostEqual(reopened.active.sheets[pattern].flat_size[0], length)
            finally:
                reopened.close()

    def test_measured_table_expression_and_preferences_update(self):
        d = self.d
        d.parameter("BendAngle", "angle", "90 deg")
        h = d.create("sheet_flange", "Fold", target=self.tab, length=20, angle="BendAngle")
        blank = d.create("flat_pattern", "Stock", target=h)

        def length():
            return self.shape(blank).BoundBox.XLength

        self.assertAlmostEqual(length(), 100 + 2 * pi)
        d.commit(preferences(d, factor=0.25))
        self.assertAlmostEqual(length(), 100 + 1.75 * pi)
        d.commit(preferences(d, table=[[2, 3, 90, 6.5]]))
        self.assertAlmostEqual(length(), 106.5)
        self.assertAlmostEqual(self.shape(h).Volume, (100 + 2 * pi) * 80)
        d.parameter("BendAngle", "angle", "60 deg")
        self.assertAlmostEqual(length(), 100 + 3.5 * pi / 3)
        d.undo()
        self.assertAlmostEqual(length(), 106.5)
        d.commit(preferences(d, radius=5, thickness=1))
        self.assertEqual(radii(self.shape(h)), [5, 6])
        self.assertAlmostEqual(length(), 100 + 5.25 * pi / 2)
        for update in (
            dict(factor=-0.1),
            dict(table=[[2, 3, 90, 3]]),
            dict(table=[[2, 3, 90, 5]] * 2),
            dict(table=[[1, 2, 3]]),
            dict(radius=0),
        ):
            with self.assertRaises(ValueError):
                preferences(d, **update)
        self.assertAlmostEqual(length(), 100 + 5.25 * pi / 2)

    def test_unbend_punch_rebend_and_edit_through_both_states(self):
        d = self.d
        b = d.create("sheet_flange", "Bend", target=self.tab)
        f = d.create("sheet_unbend", "Unbend", target=b)
        hole = d.create(
            "sheet_cutout", "Flat hole", target=f, panel="Right 1", x=12, y=15, diameter=6
        )
        end = d.create("sheet_rebend", "Finish", target=hole)
        self.assertEqual(set(d.active.outputs), {end})
        for uid, center, axis in ((hole, (92 + 2 * pi, 15, 1), 2), (end, (84, 15, 17), 0)):
            result = self.shape(uid)
            self.assertAlmostEqual(result.Volume, self.shape(b).Volume - 18 * pi)
            (bore,) = [
                f
                for f in result.Faces
                if isinstance(f.Surface, Part.Cylinder) and abs(f.Area - 12 * pi) < 1e-6
            ]
            self.assertAlmostEqual(dist(tuple(bore.CenterOfMass), center), 0)
            self.assertAlmostEqual(abs(bore.Surface.Axis[axis]), 1)
        d.revise(hole, kind="Rectangle", width=8, height=4)
        self.assertAlmostEqual(self.shape(end).Volume, self.shape(b).Volume - 64)
        self.rejected("sheet_cutout", end, panel="Right 1", x=2, y=9, diameter=6)
        self.rejected("sheet_flange", f)
        self.rejected("sheet_rebend", end)
        self.rejected("sheet_unbend", self.tab)

    def test_bend_jog_hem_and_variable_leg(self):
        d = self.d
        bent = d.create("sheet_bend", "Bend", target=self.tab, station=30, edge="Left")
        self.assertAlmostEqual(self.shape(bent).Volume, 6400)
        self.assertAlmostEqual(self.shape(bent).BoundBox.ZMax, 5 + 50 - 2 * pi)
        jog = d.create("sheet_jog", "Offset", target=self.tab, offset=12)
        self.assertEqual(radii(self.shape(jog)), [3, 3, 5, 5])
        self.assertAlmostEqual(self.shape(jog).BoundBox.ZMax, 14)
        self.assertAlmostEqual(d.active.sheets[jog].panels["Right 2"].z[2], 1)
        d.revise(jog, reverse=True)
        self.assertAlmostEqual(self.shape(jog).BoundBox.ZMin, -12)
        hem = d.create("sheet_hem", "Return", target=self.tab, gap=2, length=12)
        self.assertEqual(radii(self.shape(hem)), [1, 3])
        self.assertAlmostEqual(self.shape(hem).BoundBox.ZMax - 2 * 2, 2)
        self.assertAlmostEqual(d.active.sheets[hem].flat_size[0], 92 + 2 * pi)
        taper = d.create("variable_flange", "Taper", target=self.tab, length=25, length2=10)
        self.assertAlmostEqual(self.shape(taper).Volume, (80 + 2 * pi + 17.5) * 80)
        ends = [
            max(v.Point.z for v in self.shape(taper).Vertexes if abs(v.Point.y - y) < 1e-6)
            for y in (0, 40)
        ]
        self.assertEqual([round(z, 6) for z in ends], [30, 15])
        self.rejected("sheet_flange", taper)
        self.rejected("sheet_hem", self.tab, gap=0)
        self.rejected("sheet_jog", self.tab, offset=1)
        self.rejected("sheet_bend", self.tab, station=77)
        self.rejected("sheet_flange", self.tab, angle=180)

    def test_adjacent_bends_relief_rip_and_collision(self):
        d = self.d
        right = d.create("sheet_flange", "Right", target=self.tab)
        top = d.create("sheet_flange", "Back", target=right, edge="Back", gap=4)
        relieved = d.create("sheet_relief", "Notch", target=top, end="Finish", width=3, depth=4)
        self.assertAlmostEqual(
            self.shape(top).Volume - self.shape(relieved).Volume, 6 * (4 + 2 * pi + 25)
        )
        seam = d.create("sheet_rip", "Seam", target=relieved, end="Start", gap=2)
        self.assertAlmostEqual(
            self.shape(relieved).Volume - self.shape(seam).Volume, 4 * (2 * pi + 25)
        )
        flat = d.create("flat_pattern", "Blank", target=seam)
        self.assertEqual(len(d.active.decorations[flat].Edges), 2)
        self.assertAlmostEqual(self.shape(seam).Volume, self.shape(flat).Volume)
        self.rejected("sheet_rip", right, gap=21)
        self.rejected("sheet_relief", right, depth=100)
        self.rejected("sheet_flange", right, edge="Left", length=100, angle=170)

    def test_forms_clearance_depth_and_direction(self):
        for style in ("Dimple", "Bead", "Louver"):
            uid = self.d.create(
                "sheet_form", style, target=self.tab, style=style, x=22, y=20, reverse=True
            )
            body = self.shape(uid)
            if style == "Louver":
                self.assertAlmostEqual(body.BoundBox.ZMin, -2 - 18 / (18**2 + 9) ** 0.5)
            else:
                self.assertAlmostEqual(body.BoundBox.ZMin, -3)
            self.assertAlmostEqual(body.BoundBox.ZMax, 2)
            self.rejected("sheet_form", self.tab, style=style, y=7)
            self.rejected("sheet_form", self.tab, style=style, width=4)

    def test_open_profile_and_sketch(self):
        d = self.d
        points = [[0, 0], [60, 0], [60, 25]]
        section = d.create(
            "sketch",
            "Open",
            plane="ABS.XY",
            elements=[dict(type="polyline", points=points, closed=False)],
        )
        for args in (dict(points=points), dict(section=section)):
            h = d.create("contour_flange", "Contour", width=30, **args)
            self.assertAlmostEqual(self.shape(h).Volume, 60 * (60 + 25 - 8 + 2 * pi))
            self.assertAlmostEqual(self.shape(h).BoundBox.ZLength, 30)
            self.assertEqual(radii(self.shape(h)), [3, 5])
        self.rejected("sheet_tab", "", section=section)
        with self.assertRaises(ValueError):
            d.create("contour_flange", "Bad", points=[[0, 0], [1, 0], [1, 20]])
        circle = d.create("curve_circle", "Disc", frame="ABS", radius=20)
        disc = d.create("sheet_tab", "Tab", section=circle)
        self.assertAlmostEqual(self.shape(disc).Volume, 800 * pi)
        self.rejected("sheet_flange", disc)

    def test_conversion_measures_in_the_selected_plane_without_moving_stock(self):
        d = self.d
        source = d.create("sheet_tab", "Upright", plane="ABS.YZ", length=60, width=40)
        self.rejected("sheet_convert", source, plane="ABS.XY")
        out = d.create("sheet_convert", "Converted", target=source, plane="ABS.YZ")
        self.assertAlmostEqual(d.active.sheets[out].rules.thickness, 2)
        self.assertAlmostEqual(self.shape(source).cut(self.shape(out)).Volume, 0)
        wall = d.create("sheet_flange", "Return", target=out, length=16)
        self.assertAlmostEqual(self.shape(wall).BoundBox.XMax, 21)

    def test_step_plate_conversion_and_rejection_of_blind_pocket(self):
        plate = Part.makeBox(60, 40, 1.2, Vector(10, -5, 8))
        hole = Part.makeCylinder(4, 5, Vector(30, 10, 7))
        blind = Part.makeCylinder(4, 5, Vector(30, 10, 8.6))
        stock = plate.cut(hole)
        products = {
            "root": {
                "name": "Feed",
                "bodies": [
                    {"name": "Plate", "shape": stock},
                    {"name": "Pocket", "shape": plate.cut(blind)},
                ],
                "children": [],
            }
        }
        with TemporaryDirectory() as td:
            path = Path(td) / "Stock.step"
            write_step(path, "root", products)
            other, _ = Document.from_step(path)
            try:
                ids = {r["name"]: uid for uid, r in other.active.outputs.items()}
                c = other.create("sheet_convert", "New", target=ids["Plate"])
                self.assertAlmostEqual(other.active.sheets[c].rules.thickness, 1.2)
                self.assertAlmostEqual(other.active.shapes[c].Volume, stock.Volume)
                self.assertAlmostEqual(other.active.shapes[c].BoundBox.ZMin, 8, 5)
                h = other.create("sheet_flange", "Wall", target=c)
                self.assertEqual(radii(other.active.shapes[h]), [2, 3.2, 4])
                with self.assertRaises(ValueError):
                    other.create("sheet_convert", "Blind", target=ids["Pocket"])
            finally:
                other.close()
