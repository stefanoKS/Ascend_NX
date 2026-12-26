"""T16 material balance on a common 40 by 30 by 10 mm stock size."""

from math import pi, radians, tan

from FreeCAD import Vector
import Part
from core.cad_values import bounds, center_of_mass, point
from tests.accept_curves.actions import NativeCase, distance


def material(s, pts):
    return [s.isInside(Vector(*p), 1e-7, False) for p in pts]


class Stock(NativeCase):
    def setUp(self):
        super().setUp()
        self.stock = self.new("block", x=-20, y=-15, length=40, width=30, height=10)


class Bodies(Stock):
    def test_split(self):
        datum = self.d.add("plane", "Parting", mode="offset", plane="ABS.XY", distance=3)
        u = self.new("split", target=self.stock, plane=datum)
        self.proof(
            "M081",
            u,
            "Split 40×30×10 stock at z=3 and retain both closed solids.",
            dict(piece_volumes=[3600, 8400], total=12000, closed=True),
            lambda s, d: dict(
                piece_volumes=sorted(p.Volume for p in s.Solids),
                total=s.Volume,
                closed=all(p.isClosed() for p in s.Solids),
            ),
            dict(plane="ABS.XY"),
        )

    def test_divide(self):
        profile = self.new("curve_circle", radius=5, z=20)
        u = self.new("divide_face", target=self.stock, section=profile, face="Top")
        self.proof(
            "M082",
            u,
            "Project R5 onto a 40×30 top and reconcile the two new areas and original volume.",
            dict(top=[25 * pi, 1200 - 25 * pi], faces=7, volume=12000),
            lambda s, d: dict(
                top=sorted(f.Area for f in s.Faces if abs(center_of_mass(f).z - 10) < 1e-6),
                faces=len(s.Faces),
                volume=s.Volume,
            ),
            dict(x=50),
            ref=profile,
        )

    def test_signed_offset(self):
        a = self.new("offset_body", target=self.stock, distance=-1)
        b = self.new("offset_body", target=self.stock, distance=2)
        self.proof(
            "M086",
            b,
            "Offset all walls of 40×30×10 stock by -1 and +2 mm, reject a 7 mm inward collapse.",
            dict(extents=[[-19, 19, 1, 9], [-22, 22, -2, 12]], volumes=[38 * 28 * 8, 44 * 34 * 14]),
            lambda s, d: dict(
                extents=[
                    [bb.XMin, bb.XMax, bb.ZMin, bb.ZMax]
                    for bb in (bounds(d.active.shapes[a]), bounds(s))
                ],
                volumes=[d.active.shapes[a].Volume, s.Volume],
            ),
            dict(distance=-7),
        )

    def test_scale(self):
        base = self.d.add("csys", "Fixed corner", offset=(20, 15, 10))
        u = self.new("scale_body", target=self.stock, frame=base, factor=1.5)
        self.proof(
            "M087",
            u,
            "Scale stock by 1.5 around (20,15,10). Verify both diagonal corners and cubic volume ratio.",
            dict(ratio=1.5**3, fixed=0, opposite=0),
            lambda s, d: dict(
                ratio=s.Volume / d.active.shapes[self.stock].Volume,
                fixed=distance(s, (20, 15, 10)),
                opposite=distance(s, (-40, -30, -5)),
            ),
            dict(factor=0),
        )

    def test_shell(self):
        u = self.new("shell", target=self.stock, face="Top", thickness=2)

        def read(s, d):
            return dict(
                volume=s.Volume,
                bottom=distance(s, (0, 0, 2)),
                side=distance(s, (18, 0, 6)),
                material=material(
                    s, [(0, 0, 1.99), (0, 0, 2.01), (0, 0, 9.99), (18.01, 0, 6), (17.99, 0, 6)]
                ),
            )

        self.proof(
            "M021",
            u,
            "Open the top and inspect 2 mm bottom and side walls of a 40×30×10 shell.",
            dict(
                volume=12000 - 36 * 26 * 8,
                bottom=0,
                side=0,
                material=[True, False, False, True, False],
            ),
            read,
            dict(thickness=12),
        )

    def test_face_draft(self):
        u = self.new("draft", target=self.stock, face="Right", plane="ABS.XY", angle=6)
        slope = tan(radians(6))
        self.proof(
            "M020",
            u,
            "Draft the right wall inward 6° along +Z while holding x=20 on XY.",
            dict(volume=12000 - 30 * 50 * slope, wall_gaps=[0] * 3),
            lambda s, d: dict(
                volume=s.Volume, wall_gaps=[distance(s, (20 - z * slope, 0, z)) for z in (0, 5, 10)]
            ),
            dict(face="Top"),
        )

    def test_parting(self):
        mid = self.d.add("plane", "Neutral", mode="offset", plane="ABS.XY", distance=5)
        u = self.new(
            "draft_body",
            target=self.stock,
            plane=mid,
            face=["Left", "Right"],
            angle=5,
            opposite_angle=-3,
        )

        def read(s, d):
            xs = [point(v) for v in s.Vertexes]
            return dict(
                widths=[2 * max(p.x for p in xs if abs(p.z - z) < 1e-6) for z in (0, 5, 10)],
                volume=s.Volume,
            )

        a, b = tan(radians(5)), tan(radians(3))
        self.proof(
            "M064",
            u,
            "Draft the opposing sides of a 40×30×10 body +5° and -3° from the z=5 parting plane.",
            dict(widths=[40 + 10 * b, 40, 40 - 10 * a], volume=12000 - 30 * 25 * (a - b)),
            read,
            dict(distance=16),
            ref=mid,
        )


class Profiles(Stock):
    def test_straight_rib(self):
        section = self.line((-10, 0, 15), (10, 0, 15))
        rib = self.new(
            "rib",
            section=section,
            target=self.stock,
            plane=self.stock + ".Top",
            thickness=2,
            height=6,
        )
        self.proof(
            "M065",
            rib,
            "Project an open 20 mm section to the stock top and add a 2×6 rib.",
            dict(solids=1, added=240, z=16, material=[True, True, False]),
            lambda s, d: dict(
                solids=len(s.Solids),
                added=s.Volume - 12000,
                z=bounds(s).ZMax,
                material=material(s, [(0, 0, 10.01), (0, 0.99, 14), (0, 1.01, 14)]),
            ),
            dict(height=-1),
        )

    def test_contour(self):
        a = self.line((-10, 0, 0), (0, 0, 0))
        b = self.line((0, 0, 0), (0, 8, 0))
        path = self.new("composite", sections=[a, b])
        u = self.new("rib", target=self.stock, section=path, side="Center", thickness=2, height=5)
        self.assertAlmostEqual(self.shape(u).Volume, 12180)
        self.change(b, y2=12)
        self.proof(
            "M066",
            u,
            "Extend one arm of a mitered 10×8 rib to 12 mm, inspect the elbow and both connected arms.",
            dict(added=220, solids=1, material=[True, True, True, False]),
            lambda s, d: dict(
                added=s.Volume - 12000,
                solids=len(s.Solids),
                material=material(s, [(-8, 0, 13), (0, 0, 13), (0, 11.99, 13), (0, 12.01, 13)]),
            ),
            dict(y2=-1, x=3),
            ref=b,
            reason="Segment 2",
            limits="Open, connected straight segments.",
        )

    def test_groove(self):
        shaft = self.new("cylinder", diameter=20, height=20)
        u = self.new("groove", target=shaft, axis="ABS.Z", start=6, width=5, depth=3)

        def read(s, d):
            (root,) = [
                f for f in s.Faces if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius < 9
            ]
            bb = bounds(root)
            return dict(radius=root.Surface.Radius, limits=[bb.ZMin, bb.ZMax], volume=s.Volume)

        self.proof(
            "M068",
            u,
            "Cut a 3 mm deep, 5 mm wide groove starting at z=6 in a Ø20×20 shaft.",
            dict(radius=7, limits=[6, 11], volume=pi * (2000 - 51 * 5)),
            read,
            dict(depth=11),
        )

    def test_emboss(self):
        loop = self.new("curve_circle", z=15, radius=4)
        a, b = [
            self.new(
                "emboss", target=self.stock, plane=self.stock + ".Top", section=loop, distance=h
            )
            for h in (3, -2)
        ]
        self.proof(
            "M069",
            b,
            "Raise and recess an R4 loop by +3 and -2 mm on the selected top face.",
            dict(added=48 * pi, removed=32 * pi, cap_errors=[0, 0]),
            lambda s, d: dict(
                added=d.active.shapes[a].Volume - 12000,
                removed=12000 - s.Volume,
                cap_errors=[distance(d.active.shapes[a], (0, 0, 13)), distance(s, (0, 0, 8))],
            ),
            dict(distance=0),
        )

    def test_pocket_slot_and_boss(self):
        pocket = self.new("pocket", target=self.stock, length=20, width=10, depth=4)
        slot = self.new("slot_cut", target=self.stock, length=24, width=10, depth=2, x=18)
        boss = self.new("boss", target=self.stock, height=5, diameter=12)

        def read(s, d):
            a, b = d.active.shapes[pocket], d.active.shapes[slot]
            return dict(
                volumes=[a.Volume, b.Volume, s.Volume],
                floor_errors=[distance(a, (0, 0, 6)), distance(b, (19, 0, 8))],
                cap=bounds(s).ZMax,
                side_open=not b.isInside(Vector(19.9, 0, 9), 1e-7, True),
            )

        self.proof(
            "M151",
            boss,
            "Branch 40×30×10 stock into a 20×10×4 pocket, 24×10 slot breaking out at x=20, and Ø12×5 boss.",
            dict(
                volumes=[11200, 12000 - 2 * (90 + 25 * pi / 2), 12000 + 180 * pi],
                floor_errors=[0, 0],
                cap=15,
                side_open=True,
            ),
            read,
            dict(diameter=0),
        )

    def test_material_side(self):
        a = self.line((-10, 0, 0), (10, 0, 0))
        ids = [
            self.new("thin_extrude", section=a, height=5, side=k, thickness=2)
            for k in ("Left", "Center", "Right")
        ]

        def read(s, d):
            shapes = [d.active.shapes[u] for u in ids]
            return dict(
                y=[[bounds(x).YMin, bounds(x).YMax] for x in shapes],
                volumes=[x.Volume for x in shapes],
            )

        self.proof(
            "M152",
            ids[-1],
            "Extrude a 20 mm open line 5 mm high with a 2 mm wall on the left, center and right.",
            dict(y=[[0, 2], [-1, 1], [-2, 0]], volumes=[200] * 3),
            read,
            dict(thickness=0),
        )

    def test_extracted_cap(self):
        boss = self.new("boss", target=self.stock, height=5, diameter=10)
        cap = self.new("extract_geometry", target=boss, face="Top")
        self.assertAlmostEqual(self.shape(cap).Area, 25 * pi)
        self.change(boss, diameter=12, height=7)
        self.proof(
            "M077",
            cap,
            "Follow an extracted circular cap after changing its boss from Ø10×5 to Ø12×7.",
            dict(area=36 * pi, z=17, preserved=True),
            lambda s, d: dict(
                area=s.Area, z=center_of_mass(s).z, preserved=boss in d.active.outputs
            ),
            dict(face="Missing"),
        )
