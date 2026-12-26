"""Spline grids, local control and differential checks on both sides of a join."""

from math import atan2, degrees
import Part

from modeling.surfaces import free_edges
from tests.accept_curves.actions import NativeCase, distance


def face(s):
    return s.Faces[0]


def grid(x=0, z=0):
    return [[x + 3 * i, 3 * j, z + 0.25 * (i * i + j * j)] for i in range(4) for j in range(4)]


class Control(NativeCase):
    def test_interpolation(self):
        pts = [[x, y, x * y / 20] for x in (0, 10, 20) for y in (0, 10, 20)]
        u = self.new("through_points", points=pts, columns=3)
        self.proof(
            "S043",
            u,
            "Interpolate the nine samples of z=xy/20 on a 3×3 grid.",
            dict(max_gap=0, corners=4),
            lambda s, d: dict(max_gap=max(distance(s, p) for p in pts), corners=len(s.Vertexes)),
            dict(columns=2),
        )

    def test_poles(self):
        net = [[i * 5, j * 5, 0] for i in range(3) for j in range(3)]
        u = self.new("through_points", points=net, columns=3, poles=True)
        self.assertAlmostEqual(face(self.shape(u)).valueAt(0.5, 0.5).z, 0)
        moved = net[:4] + [[5, 5, 8]] + net[5:]
        self.change(u, points=moved)
        samples = [(0, 0.5), (0.5, 0), (0.25, 0.5), (0.5, 0.5), (1, 0.5), (0.5, 1)]
        self.proof(
            "S044",
            u,
            "Raise the center pole of a biquadratic patch 8 mm. Compare six Bernstein weights.",
            dict(heights=[0, 0, 1.5, 2, 0, 0]),
            lambda s, d: dict(heights=[face(s).valueAt(a, b).z for a, b in samples]),
            dict(points=moved[:-1]),
        )

    def test_edit_and_swap(self):
        points = [[10 * i, 10 * j, i * i + j] for i in range(3) for j in range(4)]
        g = self.new("through_points", points=points, poles=True, columns=4)
        change = self.new("surface_pole", target=g, row=2, column=2, z=2)
        self.d.undo()
        self.assertNotIn(change, self.d.active.shapes)
        self.assertEqual(tuple(face(self.shape(g)).Surface.getPole(2, 2)), (10, 10, 2))
        self.d.redo()

        def read(s, d):
            orig = face(d.active.shapes[g])
            return dict(
                before=tuple(orig.Surface.getPole(2, 2)),
                after=tuple(face(s).Surface.getPole(2, 2)),
                center_rise=face(s).valueAt(0.5, 0.5).z - orig.valueAt(0.5, 0.5).z,
            )

        self.proof(
            "S025",
            change,
            "Edit pole (2,2) by +2 mm on a 3×4 net, undo, inspect the restored pole and redo.",
            dict(before=[10, 10, 2], after=[10, 10, 4], center_rise=3 / 8),
            read,
            dict(row=4),
        )
        swap = self.new("change_uv", target=change, uv_action="Swap")

        def swapped(s, d):
            orig = face(d.active.shapes[change])
            new = face(s)
            return dict(
                area_change=new.Area - orig.Area,
                point_error=max(
                    (orig.valueAt(i, j) - new.valueAt(j, i)).Length
                    for i, j in [(0.2, 0.7), (0, 1), (1, 0), (0.5, 0.5)]
                ),
                normal_dot=orig.normalAt(0.2, 0.7).dot(new.normalAt(0.7, 0.2)),
                poles=[new.Surface.NbUPoles, new.Surface.NbVPoles],
            )

        self.proof(
            "S076",
            swap,
            "Swap U and V on a 3×4 patch and measure coincident locations and normals.",
            dict(area_change=0, point_error=0, normal_dot=1, poles=[4, 3]),
            swapped,
            dict(uv_action="Missing"),
        )

    def test_corners(self):
        pts = [[0, 0, 0], [0, 8, 0], [12, 0, 0], [12, 8, 6]]
        u = self.new("through_points", points=pts, columns=2, poles=True)

        def read(s, d):
            f = face(s)
            return dict(
                gaps=[distance(s, p) for p in pts],
                top_direction=tuple((f.valueAt(1, 1) - f.valueAt(1, 0)).normalize()),
                bottom_direction=tuple((f.valueAt(1, 0) - f.valueAt(0, 0)).normalize()),
            )

        self.proof(
            "S048",
            u,
            "Form a bilinear sheet on four corners with one raised 6 mm and inspect edge directions.",
            dict(gaps=[0] * 4, top_direction=[0, 0.8, 0.6], bottom_direction=[1, 0, 0]),
            read,
            dict(points=pts[:3]),
        )


def residuals(sheet, side, end):
    gaps, angles, curvatures = [], [], []
    for i in range(9):
        t = i / 8
        a = side.normalAt(1 - end, t)
        b = sheet.normalAt(t, end)
        gaps.append((sheet.valueAt(t, end) - side.valueAt(1 - end, t)).Length)
        angles.append(degrees(atan2(a.cross(b).Length, a.dot(b))))

        def k(surface, u, v, p, q):
            return a.dot(surface.getDN(u, v, 2 * p, 2 * q)) / surface.getDN(u, v, p, q).Length ** 2

        curvatures.append(abs(k(sheet.Surface, t, end, 0, 1) - k(side.Surface, 1 - end, t, 1, 0)))
    return dict(gap_mm=max(gaps), normal_deg=max(angles), curvature_per_mm=max(curvatures))


class Transitions(NativeCase):
    def pair(self):
        left = self.new("through_points", points=grid(), columns=4, poles=True)
        right = self.new("through_points", points=grid(16, 3), columns=4, poles=True)
        return dict(target=left, tool=right, edges=[["U max"], ["U min"]])

    def test_influence(self):
        pair = self.pair()
        u = self.new("bridge_surface", **pair, continuity="G1")
        start = face(self.shape(u)).valueAt(0.5, 0.25)
        self.change(u, influence=0.5)

        def read(s, d):
            contacts = [
                residuals(face(s), face(d.active.shapes[pair[k]]), i)
                for i, k in enumerate(["target", "tool"])
            ]
            return dict(
                adjusted=(face(s).valueAt(0.5, 0.25) - start).Length > 1e-3,
                gap=max(r["gap_mm"] for r in contacts),
                angle=max(r["normal_deg"] for r in contacts),
            )

        self.proof(
            "S040",
            u,
            "Halve G1 bridge influence between two curved sheets, inspect both boundaries.",
            dict(adjusted=True, gap=0, angle=0),
            read,
            dict(influence=0),
        )
        self.change(u, continuity="G2")
        self.proof(
            "S088",
            u,
            "Raise to G2, measure gap, normal angle and transverse normal curvature at nine stations per side.",
            [dict(gap_mm=0, normal_deg=0, curvature_per_mm=0)] * 2,
            lambda s, d: [
                residuals(face(s), face(d.active.shapes[pair[k]]), i)
                for i, k in enumerate(["target", "tool"])
            ],
            dict(reverse_second=True),
            limits="Differential samples along both matched spline boundaries.",
        )

    def test_match(self):
        pair = self.pair()
        u = self.new("match_edge", **pair, continuity="G2", influence=0.7)

        def read(s, d):
            f = face(s)
            left = face(d.active.shapes[pair["target"]])
            return dict(
                **residuals(f, face(d.active.shapes[pair["tool"]]), 1),
                held=max((left.valueAt(0, i / 8) - f.valueAt(i / 8, 0)).Length for i in range(9)),
            )

        self.proof(
            "S027",
            u,
            "Match one U boundary to its neighbor at 0.7 influence and hold the far side.",
            dict(gap_mm=0, normal_deg=0, curvature_per_mm=0, held=0),
            read,
            dict(influence=0),
        )

    def test_extension(self):
        a = self.new("through_points", points=grid(), poles=True, columns=4)
        nat, tan = [
            self.new("extend_surface", target=a, edges=[["U max"]], distance=2.5, extension_mode=m)
            for m in ("Natural", "Tangent")
        ]

        def read(s, d):
            orig = face(d.active.shapes[a])
            n = orig.normalAt(1, 0.5)
            p = orig.valueAt(1, 0.5)
            strips = [min(d.active.shapes[uid].Faces, key=lambda f: f.Area) for uid in (nat, tan)]
            return dict(
                lengths=[f.Surface.uIso(0.5).length() for f in strips],
                dots=[n.dot(f.normalAt(0.5, 0)) for f in strips],
                unbent=abs(n.dot(strips[1].valueAt(0.5, 1) - p)),
                bent=abs(n.dot(strips[0].valueAt(0.5, 1) - p)) > 1e-3,
            )

        self.proof(
            "S055",
            tan,
            "Extend the U maximum edge 2.5 mm by natural and tangent rules, compare midspan deflection.",
            dict(lengths=[2.5] * 2, dots=[1] * 2, unbent=0, bent=True),
            read,
            dict(edges=[["U lost"]]),
        )

    def test_corner(self):
        b = self.new("block", length=20, width=20, height=20)
        edges = [[5, 0, 0], [0, 5, 0], [0, 0, 5]]
        u = self.new("blend_corner", target=b, edges=edges, radius=2)
        self.proof(
            "S041",
            u,
            "Join three perpendicular R2 rounds at the origin of a 20 mm cube.",
            dict(closed=True, seams=0, rolls=[2] * 3, caps=[2]),
            lambda s, d: dict(
                closed=s.isClosed(),
                seams=len(free_edges(s)),
                rolls=[f.Surface.Radius for f in s.Faces if isinstance(f.Surface, Part.Cylinder)],
                caps=[f.Surface.Radius for f in s.Faces if isinstance(f.Surface, Part.Sphere)],
            ),
            dict(edges=edges[:2] + [[20, 20, 3]]),
        )
