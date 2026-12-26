"""T16 sweeps, curve families and sheet profiles with T17 reference dimensions."""

from math import cos, pi, sin, sqrt
from FreeCAD import Vector
import Part

from core.cad_values import center_of_mass
from modeling.surfaces import free_edges
from tests.accept_curves.actions import NativeCase, distance


class Paths(NativeCase):
    def test_guide(self):
        p = self.d.add("point", "Foot", xyz=(0, 0, 0))
        q = self.d.add("point", "Head", xyz=(0, 0, 80))
        guide = self.new("curve_line", start_ref=p, end_ref=q)
        rect = self.new("sketch", elements=[dict(type="rectangle", x=-5, y=-2, width=10, height=4)])
        line = self.line((-5, 0, 0), (5, 0, 0))
        solid = self.new("sweep", section=rect, guide=guide)
        strip = self.new("sweep", section=line, guide=guide, output="Sheet")
        self.proof(
            "S031",
            strip,
            "Sweep 10×4 and open 10 mm sections on the same 80 mm datum guide.",
            dict(solid_volume=3200, sheet_area=800, sheet_solids=0),
            lambda s, d: dict(
                solid_volume=d.active.shapes[solid].Solids[0].Volume,
                sheet_area=s.Area,
                sheet_solids=len(s.Solids),
            ),
            dict(output="Solid"),
        )

    def test_tube(self):
        path = self.new("curve_line", z2=80)
        lead = self.line((30, -20, 0), (30, 0, 0))
        bend = self.new("curve_arc", radius=30, start=0, end=90)
        elbow = self.new("composite", sections=[lead, bend])
        tube = self.new("tube", guide=path, diameter=12, bore=8)
        straight = self.shape(tube).Volume
        self.assertAlmostEqual(straight, 1600 * pi, places=5)
        self.change(tube, guide=elbow)

        def read(s, d):
            return dict(
                straight_volume=straight,
                elbow_volume=s.Volume,
                wall=[
                    s.isInside(Vector(r / sqrt(2), r / sqrt(2), 0), 1e-7, True)
                    for r in (30, 35, 37)
                ],
            )

        self.proof(
            "S034",
            tube,
            "Replace an 80 mm centerline by a 20 mm lead and R30 elbow in a Ø12/8 tube.",
            dict(
                straight_volume=1600 * pi,
                elbow_volume=20 * pi * (20 + 15 * pi),
                wall=[False, True, False],
            ),
            read,
            dict(diameter=62),
            atol=1e-4,
        )

    def test_section_network(self):
        bottom = self.line((0, 0, 0), (20, 0, 0))
        arch = self.fixture(
            Part.Arc(Vector(0, 20, 0), Vector(10, 20, 10), Vector(20, 20, 0)).toShape()
        )
        left = self.line((0, 0, 0), (0, 20, 0))
        right = self.line((20, 0, 0), (20, 20, 0))
        swept = self.new("swept", sections=[bottom, arch], guides=[left, right])

        def read(s, d):
            samples = []
            for i in range(13):
                t = i / 12
                samples.extend(
                    [
                        (20 * t, 0, 0),
                        (0, 20 * t, 0),
                        (20, 20 * t, 0),
                        (10 + 10 * cos(pi * t), 20, 10 * sin(pi * t)),
                    ]
                )
            return dict(
                max_rail_error=max(distance(s, p) for p in samples),
                faces=len(s.Faces),
                boundary=len(free_edges(s)),
            )

        self.proof(
            "S011",
            swept,
            "Sweep a line into an R10 semicircle between parallel guides. Check both sections and both untwisted sides.",
            dict(max_rail_error=0, faces=1, boundary=4),
            read,
            dict(y2=19),
            ref=right,
            reason="Section 2 and guide 2",
            atol=1e-5,
        )

    def test_through(self):
        rails = [self.new("curve_circle", radius=r, z=z) for r, z in [(2, 0), (4, 10), (5, 20)]]
        loft = self.new("through_curves", sections=rails, ruled=True, output="Solid")

        def read(s, d):
            return dict(
                volume=s.Volume,
                profile_error=max(
                    distance(s, (r * cos(i * pi / 4), r * sin(i * pi / 4), z))
                    for z, r in [(0, 2), (10, 4), (20, 5)]
                    for i in range(8)
                ),
                seam_points=max(
                    min((Vector(r, 0, z) - v.Point).Length for v in s.Vertexes)
                    for z, r in [(0, 2), (10, 4), (20, 5)]
                ),
            )

        self.proof(
            "S012",
            loft,
            "Loft coaxial R2, R4 and R5 profiles at z=0,10,20 with aligned +X seams.",
            dict(volume=10 * pi * (28 + 61) / 3, profile_error=0, seam_points=0),
            read,
            dict(sections=rails[:1]),
            atol=1e-5,
        )

    def test_grid(self):
        grid = [[[15 * i, 20 * j, 4 * ((i + j) % 3)] for i in range(3)] for j in range(3)]
        rows = [self.new("studio_spline", points=row) for row in grid]
        cols = [self.new("studio_spline", points=[row[i] for row in grid]) for i in range(3)]
        u = self.new("curve_mesh", sections=rows, guides=cols)

        def read(s, d):
            return dict(
                patches=len(s.Faces),
                free=len(free_edges(s)),
                max_guide_error=max(
                    distance(s, p)
                    for uid in rows + cols
                    for p in d.active.shapes[uid].Edges[0].discretize(Number=13)
                ),
            )

        self.proof(
            "S013",
            u,
            "Cross two families of three spatial splines. Inspect 13 points on each of six rails.",
            dict(patches=4, free=8, max_guide_error=0),
            read,
            dict(points=[[15, 0, 4], [15, 20, 9], [15, 40, 0]]),
            ref=cols[1],
            atol=1e-5,
        )

    def test_ruled(self):
        a = self.line((-5, 0, 0), (5, 0, 0))
        b = self.line((-10, 0, 30), (10, 0, 30))
        u = self.new("ruled", section=a, second=b)
        self.proof(
            "S036",
            u,
            "Connect centered 10 and 20 mm lines 30 mm apart with linear generators.",
            dict(area=450, max_generator_gap=0),
            lambda s, d: dict(
                area=s.Area,
                max_generator_gap=max(
                    distance(s, (x * (5 + 5 * t), 0, 30 * t))
                    for x in (-1, 0, 1)
                    for t in (0, 0.25, 0.5, 0.75, 1)
                ),
            ),
            dict(second=a),
        )

    def test_fill(self):
        corners = [[0, 0, 0], [10, 0, 0], [15, 5, 0.2], [10, 10, 0.1], [0, 10, 0]]
        sides = [self.line(a, b) for a, b in zip(corners, corners[1:] + corners[:1])]
        u = self.new("fill", sections=sides)
        self.proof(
            "S037",
            u,
            "Fill a nonplanar pentagon and inspect all five seams at nine stations each.",
            dict(sides=5, gaps=[0] * 5, closed=True),
            lambda s, d: dict(
                sides=len(free_edges(s)),
                gaps=[
                    max(distance(s, p) for p in d.active.shapes[k].Edges[0].discretize(Number=9))
                    for k in sides
                ],
                closed=s.Faces[0].OuterWire.isClosed(),
            ),
            dict(sections=sides[:-1]),
            atol=1e-4,
            limits="Shallow rise 0.2 mm. OCCT rejected a 2 mm rise with this profile.",
        )


class Profiles(NativeCase):
    def test_extruded(self):
        line = self.line((0, 0, 0), (12, 0, 0))
        circle = self.new("curve_circle", radius=3)
        ribbon = self.new("extrude", section=line, output="Sheet", end=7)
        cylinder = self.new("extrude", section=circle, output="Sheet", end=7)
        self.proof(
            "S086",
            cylinder,
            "Extrude an open 12 mm segment and a closed R3 circle 7 mm as sheets.",
            dict(areas=[84, 42 * pi], solids=[0, 0]),
            lambda s, d: dict(
                areas=[d.active.shapes[ribbon].Area, s.Area],
                solids=[len(d.active.shapes[ribbon].Solids), len(s.Solids)],
            ),
            dict(end=0),
        )

    def test_revolved(self):
        edge = self.line((5, 0, 0), (5, 0, 8))
        u = self.new("revolve", section=edge, axis="ABS.Z", end=360, output="Sheet")

        def read(s, d):
            f = s.Faces[0]
            return dict(
                area=s.Area,
                solids=len(s.Solids),
                seam=[tuple(center_of_mass(e)) for e in s.Edges if e.isSeam(f)],
            )

        self.proof(
            "S087",
            u,
            "Revolve an 8 mm axial line at x=5 through 360° about Z, locate the seam.",
            dict(area=80 * pi, solids=0, seam=[[5, 0, 4]]),
            read,
            dict(end=0),
        )

    def test_bounded(self):
        border = self.new(
            "sketch", elements=[dict(type="rectangle", x=-5, y=-5, width=10, height=10)]
        )
        circle = self.new("curve_circle", radius=2)
        u = self.new("bounded_plane", sections=[border, circle])
        self.proof(
            "S046",
            u,
            "Bound a plane by a 10×10 loop with a central R2 opening.",
            dict(area=100 - 4 * pi, loops=2, void=2),
            lambda s, d: dict(area=s.Area, loops=len(s.Wires), void=distance(s, (0, 0, 0))),
            dict(z=2),
            ref=circle,
        )

    def test_linked(self):
        box = self.new("block", length=20, width=10, height=4)
        u = self.new("sheet_faces", target=box, face=["Top", "Right"])
        self.assertAlmostEqual(self.shape(u).Area, 240)
        self.change(box, height=6)
        self.proof(
            "S049",
            u,
            "Follow top and right faces as a 20×10 block grows from 4 to 6 mm high.",
            dict(area=260, faces=2, edges=7, shared=1),
            lambda s, d: dict(
                area=s.Area,
                faces=len(s.Faces),
                edges=len(s.Edges),
                shared=sum(len(s.ancestorsOfType(e, Part.Face)) == 2 for e in s.Edges),
            ),
            dict(face=["Top", "Missing"]),
        )
