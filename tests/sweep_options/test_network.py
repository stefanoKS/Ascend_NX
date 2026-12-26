"""Full-family fitted sheets, independent measurements and invalid networks."""

from math import dist, pi, sin, cos
from pathlib import Path
from tempfile import TemporaryDirectory
from exchange.step import read_step
from core.geometry_datums import edge_token
from tests.accept_curves.actions import NativeCase, distance
from verification.actions import roundtrip, undo_redo


class Network(NativeCase):
    def reject(self, u, **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(u, **changes)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_arcs_between_crossings_and_one_sheet_step(self):
        rows = [self.new("curve_arc", radius=10, start=0, end=90, z=z) for z in (0, 5, 20)]
        cols = [
            self.line((10 * cos(t), 10 * sin(t), -2), (10 * cos(t), 10 * sin(t), 21))
            for t in (0, pi / 4, pi / 2)
        ]
        u = self.new(
            "curve_mesh",
            sections=rows,
            guides=cols,
            mesh_method="Fitted network",
            fit_tolerance="0.0002 mm",
        )

        def measure(s):
            self.assertEqual(len(s.Faces), 1)
            self.assertAlmostEqual(s.Area, 100 * pi, delta=0.006)
            for k in range(41):
                t = pi * k / 80
                self.assertLess(distance(s, (10 * cos(t), 10 * sin(t), 12)), 0.00025)

        measure(self.shape(u))
        self.change(u, mesh_order="Quintic")
        self.assertEqual(self.shape(u).Faces[0].Surface.UDegree, 5)
        measure(self.shape(u))
        self.reject(u, mesh_order="other")
        self.reject(u, fit_tolerance=0)
        undo_redo(self.d, self.before)
        roundtrip(self.d)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Fitted.step"
            self.d.export_step(path)
            root, tree, _ = read_step(path)
            measure(tree[root]["bodies"][0]["shape"])

    def test_emphasis_gap_limits_parameters_and_thickness(self):
        a, b = [self.line((0, y, 0), (25, y, 0)) for y in (0, 20)]
        c, d = [self.line((x, 0, 0.04), (x, 20, 0.04)) for x in (0, 25)]
        self.d.parameter("Gap", "length", "0.05 mm")
        u = self.new(
            "curve_mesh",
            sections=[a, b],
            guides=[c, d],
            mesh_method="Fitted network",
            intersection_tolerance="Gap",
        )
        for emphasis, z in (("Both", 0.02), ("Primary", 0), ("Cross", 0.04)):
            self.change(u, emphasis=emphasis)
            s = self.shape(u)
            self.assertAlmostEqual(s.Area, 500)
            self.assertLess(distance(s, (4, 17, z)), 1e-7)
        self.reject(u, intersection_tolerance=0.0399)
        self.reject(u, emphasis="Other")
        self.reject(u, mesh_spacing="Other")
        self.reject(u, mesh_method="Boundary patches")
        self.change(u, thickness=2, symmetric=True)
        self.assertAlmostEqual(self.shape(u).Volume, 1000)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_curved_interiors_of_both_families_and_parent_changes(self):
        row = [
            self.new(
                "studio_spline", points=[[0, y, 0], [5, y, 2], [10, y, 0], [15, y, 2], [20, y, 0]]
            )
            for y in (0, 10, 20)
        ]
        col = [
            self.new(
                "studio_spline", points=[[x, 20, 0], [x, 15, 1], [x, 10, 0], [x, 5, 1], [x, 0, 0]]
            )
            for x in (0, 10, 20)
        ]
        u = self.new(
            "curve_mesh",
            sections=row,
            guides=col,
            auto_orient=True,
            mesh_method="Fitted network",
            fit_tolerance=0.001,
        )
        s = self.shape(u)
        self.assertEqual(len(s.Faces), 1)
        for k in row + col:
            for pt in self.shape(k).discretize(Number=33):
                self.assertLess(distance(s, tuple(pt)), 0.0012)
        self.reject(u, auto_orient=False)
        self.reject(u, guide_flips=col)
        self.reject(u, guides=[col[0], col[2], col[1]])
        self.change(u, auto_orient=False, guide_flips=col, mesh_spacing="Centripetal")
        self.change(row[1], points=[[0, 10, 0], [5, 10, 3], [10, 10, 0], [15, 10, 3], [20, 10, 0]])
        self.assertLess(distance(self.shape(u), (5, 10, 3)), 0.0012)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_spacing_reparameterizes_nonuniform_lines(self):
        rows = [self.line((0, y, 0), (25, y, 0)) for y in (0, 10)]
        cols = [self.line((x, 0, 0), (x, 10, 0)) for x in (0, 8, 25)]
        u = self.new("curve_mesh", sections=rows, guides=cols, mesh_method="Fitted network")

        def location():
            return tuple(self.shape(u).Faces[0].Surface.value(0.5, 0.5))

        self.assertLess(dist(location(), (12.5, 5, 0)), 1e-6)
        self.change(u, mesh_spacing="Uniform")
        self.assertLess(dist(location(), (8, 5, 0)), 1e-6)
        self.change(u, mesh_spacing="Centripetal")
        self.assertTrue(8 < location()[0] < 12.5)
        self.reject(u, guides=[cols[0], cols[0]])
        roundtrip(self.d)

    def test_keyed_both_families_keep_owners_and_consume_receiver(self):
        a = self.new("block", length=30, width=20, height=10)
        s = self.shape(a)

        def edge(x, y):
            name = next(
                f"Edge{i}"
                for i, e in enumerate(s.Edges, 1)
                if dist(tuple(e.valueAt(sum(e.ParameterRange) / 2)), (x, y, 10)) < 1e-6
            )
            return edge_token(s, name)

        rows = [edge(15, y) for y in (0, 20)]
        cols = [edge(x, 10) for x in (0, 30)]
        u = self.new(
            "curve_mesh",
            sections=[a, a],
            guides=[a, a],
            section_keys=rows,
            guide_keys=cols,
            auto_orient=True,
            mesh_method="Fitted network",
        )
        self.assertEqual(set(self.d.active.outputs), {a, u})
        self.assertAlmostEqual(self.shape(u).Area, 600)
        self.reject(u, guide_keys=[rows[0], cols[1]])
        self.reject(u, section_keys=["gone", rows[0]])
        self.reject(u, section_keys=[rows[0]])
        self.reject(u, guide_reverse_rows=[3])
        self.change(u, thickness=2, symmetric=True, target=a, boolean="Unite")
        self.assertEqual(set(self.d.active.outputs), {u})
        self.assertAlmostEqual(self.shape(u).Volume, 6600)
        self.change(a, length=40, height=14)
        self.assertAlmostEqual(self.shape(u).Volume, 12000)
        undo_redo(self.d, self.before)
        roundtrip(self.d)

    def test_g1_both_ends_and_side_plane_compatibility(self):
        top = self.d.add("plane", "Upper", mode="offset", plane="ABS.XY", distance=10)
        rows = [
            self.line((0, 0, 0), (20, 0, 0)),
            self.new("studio_spline", points=[[0, 15, 5], [10, 15, 7], [20, 15, 5]]),
            self.line((0, 30, 10), (20, 30, 10)),
        ]
        cols = [
            self.new(
                "studio_spline",
                method="By poles",
                degree=3,
                points=[[x, 0, 0], [x, 10, 0], [x, 20, 10], [x, 30, 10]],
            )
            for x in (0, 20)
        ]
        u = self.new(
            "curve_mesh",
            mesh_method="Fitted network",
            sections=rows,
            guides=cols,
            start_plane="ABS.XY",
            end_plane=top,
        )
        for degree in ("Cubic", "Quintic"):
            self.change(u, mesh_order=degree)
            s = self.shape(u).Faces[0].Surface
            for i in range(25):
                x = i / 24
                for v in (0, 1):
                    self.assertAlmostEqual(s.value(x, v).z, v * 10, places=6)
                    self.assertAlmostEqual(abs(s.normal(x, v).z), 1, places=7)
            self.assertLess(distance(self.shape(u), (10, 15, 7)), 0.01)
        self.reject(u, end_plane="ABS.XY")
        self.reject(u, x_plane="ABS.YZ")
        self.reject(u, start_plane="missing")
        self.change(
            u,
            sections=cols,
            guides=rows,
            start_plane="",
            end_plane="",
            x_plane="ABS.XY",
            y_plane=top,
        )
        s = self.shape(u).Faces[0].Surface
        self.assertAlmostEqual(abs(s.normal(0, 0.5).z), 1)
        self.assertAlmostEqual(abs(s.normal(1, 0.5).z), 1)
        undo_redo(self.d, self.before)
        roundtrip(self.d)
