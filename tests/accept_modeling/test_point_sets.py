"""Location methods, sharp turn refinement, point-driven holes and persistence."""

import math
import Part
from FreeCAD import Vector
from PySide6.QtWidgets import QApplication
from core.geometry_datums import edge_token, face_token
from modeling.curve.point_sets import CURVE, FACE, INTERSECT, SPLINE
from ui.window import Window
from verification.actions import match, roundtrip, undo_redo
from .checks import Trial


def coordinates(d, uid):
    return [list(v.Point) for v in d.active.shapes[uid].Vertexes]


class Sets(Trial):
    def line(self):
        return self.d.create("curve_line", "Station line", x=10, y=10, z=0, x2=70, y2=10, z2=0)

    def add(self, mode, **args):
        return self.d.create("point_set", "Group " + str(self.d.depth), distribution=mode, **args)

    def test_associative_holes_and_frozen_spacing(self):
        d = self.d
        blank = d.create("block", "Blank", length=112, width=24, height=8)
        line = self.line()
        fixed = self.add(CURVE[0], count=4, guide=line, associative=False)
        equal = self.add(CURVE[0], count=4, guide=line)
        inc = self.add(CURVE[3], guide=line, spacing=15, include_end=True)
        holes = d.create("hole", "Joint", target=blank, source=equal, diameter=6)
        before = d.state()
        d.revise(line, x2=90)
        self.reject(d.revise, inc, spacing=0)
        self.reject(d.revise, equal, count=1)
        self.reject(d.revise, line, x2=12)

        def inspect(doc):
            def xs(uid):
                return [p[0] for p in coordinates(doc, uid)]

            return dict(
                equal=xs(equal),
                incremental=xs(inc),
                fixed=xs(fixed),
                axes=[doc.ref(holes + ".Axis" + i).o[0] for i in ("", "2", "3", "4")],
                material_removed=doc.active.shapes[blank].Volume - doc.active.shapes[holes].Volume,
            )

        axis = [10, 10 + 80 / 3, 10 + 160 / 3, 90]
        self.check(
            "M006",
            "Lengthen the guide from 60 to 80 mm. Check four equal stations and linked holes, an independent copy and a 15 mm pitch set including the remainder.",
            before,
            dict(
                equal=axis,
                incremental=[10, 25, 40, 55, 70, 85, 90],
                fixed=[10, 30, 50, 70],
                axes=axis,
                material_removed=4 * 72 * math.pi,
            ),
            inspect,
            "Zero pitch, a one-point equal division and overlapping bore positions failed atomically.",
        )

    def test_limits_ratios_reverse_percentages_projection_and_station_list(self):
        d = self.d
        line = self.line()

        def xs(mode, **args):
            return [p[0] for p in coordinates(d, self.add(mode, guide=line, **args))]

        match([64, 40, 16], xs(CURVE[0], begin_pct=10, finish_pct=90, count=3, reverse=True))
        match([10, 30, 50, 70], xs(CURVE[1], count=4))
        match([10, 14, 22, 38, 70], xs(CURVE[2], count=5, ratio=2))
        match([10, 23, 36, 49, 62], xs(CURVE[3], spacing=13))
        match([10, 28, 70], xs(CURVE[5], percentages=[0, 30, 100]))
        match([15, 40, 70], xs(CURVE[7], stations=[[5], ["3 cm"], [60]]))
        p = d.add("point", "Project", xyz=(23, 20, 8))
        match([23, 51], xs(CURVE[6], point_refs=[p], points=[[51, 14, -4]]))
        for mode, args in (
            (CURVE[2], dict(count=10000, ratio=2)),
            (CURVE[3], dict(spacing=0.0001)),
            (CURVE[5], dict(percentages=[120])),
            (CURVE[7], dict(stations=[65])),
            (CURVE[0], dict(begin_pct=80, finish_pct=20)),
        ):
            self.reject(self.add, mode, guide=line, **args)
        roundtrip(d)

    def test_chord_deviation_and_closed_paths(self):
        d = self.d
        c = d.create("curve_circle", "Arc", radius=10)
        pts = coordinates(d, self.add(CURVE[4], guide=c, tolerance=0.05))
        self.assertEqual(len(pts), 32)
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.assertLessEqual(10 - (Vector(*a) + Vector(*b)).Length / 2, 0.05)
        pts = coordinates(d, self.add(CURVE[3], guide=c, spacing="pi * 5 mm", include_end=True))
        self.assertEqual(len(pts), 4)
        spline = d.create(
            "studio_spline", "S", points=[[0, 0, 0], [5, 5, 0], [15, -5, 0], [20, 0, 0]]
        )
        result = coordinates(d, self.add(CURVE[4], guide=spline, tolerance=0.08))
        chords = Part.makePolygon([Vector(*p) for p in result])
        for point in d.active.shapes[spline].discretize(Number=200):
            self.assertLessEqual(Part.Vertex(point).distToShape(chords)[0], 0.08)
        self.reject(self.add, CURVE[4], guide=c, tolerance=0)
        roundtrip(d)

    def test_spline_and_surface_controls(self):
        d = self.d
        input_points = [[0, 0, 0], [5, 5, 0], [15, -5, 0], [20, 0, 0]]
        spline = d.create("studio_spline", "Path", points=input_points)
        for mode in SPLINE[:2]:
            match(input_points, coordinates(d, self.add(mode, guide=spline)))
        controls = self.add(SPLINE[2], guide=spline)
        self.assertEqual(len(coordinates(d, controls)), 6)
        self.reject(self.add, SPLINE[1], guide=self.line())
        grid = [[3 * i, 3 * j, 0.25 * (i * i + j * j)] for i in range(4) for j in range(4)]
        patch = d.create("through_points", "Surface", points=grid, columns=4, poles=True)
        poles = self.add(FACE[2], source=patch)
        points = coordinates(d, poles)
        self.assertEqual(len(points), 16)
        for p in points:
            self.assertLess(min(math.dist(p, q) for q in grid), 1e-6)
        roundtrip(d)

    def test_uv_faces_support_grid_limits_trim_and_repeated_seam(self):
        d = self.d
        a = d.create("block", "Plate", length=30, width=20, height=5)
        b = d.create("hole", "Bore", target=a, x=15, y=10, diameter=6)
        options = dict(source=b, face="Top", count_u=3, count_v=3)
        self.reject(self.add, FACE[0], **options)
        gid = self.add(FACE[0], skip_outside=True, **options)
        self.assertEqual(len(coordinates(d, gid)), 8)
        corners = [
            d.add("point", "Corner " + str(i), xyz=p)
            for i, p in enumerate(((3, 2, 5), (27, 18, 5)))
        ]
        gid = self.add(
            FACE[0],
            diagonal=True,
            position=corners[0],
            end_ref=corners[1],
            count_u=2,
            count_v=2,
            source=a,
            face="Top",
        )
        match([[3, 2, 5], [3, 18, 5], [27, 2, 5], [27, 18, 5]], coordinates(d, gid))
        coords = self.add(FACE[1], source=a, faces=["Top", "Bottom"], uv_percentages=[[50, 50]])
        match([[15, 10, 5], [15, 10, 0]], coordinates(d, coords))
        axis = d.create("cylinder", "Spindle", diameter=12, height=10)
        shape = d.active.shapes[axis]
        i = next(i for i, f in enumerate(shape.Faces, 1) if isinstance(f.Surface, Part.Cylinder))
        wall = face_token(shape, "Face" + str(i))
        c = self.add(FACE[0], source=axis, face=wall, count_u=8, count_v=3)
        self.assertEqual(len(coordinates(d, c)), 24)
        for x, y, z in coordinates(d, c):
            self.assertAlmostEqual(math.hypot(x, y), 6)
            self.assertIn(round(z), [0, 5, 10])
        roundtrip(d)

    def test_read_edge_key_reject_ambiguous_after_bore_and_intersections(self):
        d = self.d
        c = d.create("cylinder", "Turned", diameter=10, height=8)
        shape = d.active.shapes[c]
        i = next(
            i
            for i, e in enumerate(shape.Edges, 1)
            if isinstance(e.Curve, Part.Circle) and abs(e.valueAt(0).z - 8) < 1e-6
        )
        key = edge_token(shape, "Edge" + str(i), follow_rim=True)
        pts = self.add(CURVE[0], guide=c, guide_key=key, count=6)
        d.revise(c, diameter=18, height=16)
        for x, y, z in coordinates(d, pts):
            match([9, 16], [math.hypot(x, y), z])
        bore = d.create("hole", "Through", target=c, x=0, y=0, diameter=4)
        self.reject(d.revise, pts, guide=bore)
        self.reject(self.add, CURVE[0], guide=bore, guide_key=key, count=4)
        loop = d.create("curve_circle", "Loop", radius=8)
        other = d.create("curve_line", "Cut", x=-9, x2=9, z2=0)
        a = self.add(INTERSECT[0], source=loop, second=other)
        match([-8, 8], sorted(p[0] for p in coordinates(d, a)))
        b = self.add(INTERSECT[1], source=loop, plane="ABS.YZ")
        match([-8, 8], sorted(p[1] for p in coordinates(d, b)))
        self.reject(self.add, INTERSECT[1], source=loop, plane="ABS.XY")
        roundtrip(d)


class Panel(Trial):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_enter_spacing_switch_methods_undo_and_cancel(self):
        d = self.d
        pad = d.create("block", "Pad", length=100, width=40, height=10)
        a = d.create("curve_line", "Guide", x=10, x2=90, y=20, y2=20, z=10, z2=10)
        w = Window(d)
        try:
            w.show()
            self.app.processEvents()
            w.select(a)
            before = d.state()
            w.command("point_set")
            p = w.editor
            self.assertTrue(p.set_value("distribution", CURVE[3]))
            p.dimensions.boxes["spacing"][1].setText("StepSize = 15 mm")
            self.assertIn("remainder 5 mm", p.feedback.text())
            self.assertTrue(p.set_value("include_end", True))
            self.assertTrue(p.ok.isEnabled(), p.feedback.text())
            uid = p.change.uid
            p.ok.click()
            self.assertEqual(len(coordinates(d, uid)), 7)
            undo_redo(d, before)
            w.sync()
            w.select(uid)
            w.command("edit")
            p = w.editor
            self.assertEqual(p.value("spacing"), "StepSize")
            p.set_value("distribution", FACE[0])
            p.take(pad + ":Face6")
            self.assertTrue(p.ok.isEnabled(), p.feedback.text())
            self.assertEqual(len(p.change.model.parts[d.target].shapes[uid].Vertexes), 20)
            w.cancel()
            self.assertEqual(len(coordinates(d, uid)), 7)
            roundtrip(d)
        finally:
            w.cancel()
            d.saved = d.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()
