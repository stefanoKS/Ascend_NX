"""T16 topology repair, retained regions, signed offsets and boundary edits."""

from math import pi
from FreeCAD import Vector
import Part

from core.cad_values import bounds, center_of_mass
from modeling.refine import report
from modeling.surfaces import free_edges
from tests.accept_curves.actions import NativeCase, distance


def flat(points):
    return Part.Face(Part.makePolygon([Vector(*p) for p in points + points[:1]]))


class Offset(NativeCase):
    def test_cylindrical_limit(self):
        cylinder = self.fixture(Part.makeCylinder(5, 8).Faces[0])
        rev = self.new("reverse_surface", target=cylinder)
        left = self.new("offset_surface", target=cylinder, distance=-2)
        right = self.new("offset_surface", target=rev, distance=2)
        prev = self.d.state()
        for target, offset in [(left, -5), (right, 5), (right, 6)]:
            with self.assertRaisesRegex(ValueError, "fold face 1.*radius 5"):
                self.d.revise(target, distance=offset)
            self.assertEqual(self.d.state(), prev)
        self.proof(
            "S016",
            right,
            "Offset an R5 barrel 2 mm inward with both normal directions. Reject collapse at and past the axis.",
            dict(radii=[3, 3], areas=[48 * pi, 48 * pi]),
            lambda s, d: dict(
                radii=[d.active.shapes[u].Faces[0].Surface.Radius for u in (left, right)],
                areas=[d.active.shapes[u].Area for u in (left, right)],
            ),
            dict(distance=-6),
            ref=left,
            reason="fold face 1",
            limits="Explicit analytic foldover check on cylinders.",
        )
        for value in [10, -10]:
            with self.assertRaisesRegex(ValueError, "fold face 1"):
                self.new("thicken", target=cylinder, distance=value, symmetric=True)
        self.assertEqual(prev, self.d.state())

    def test_thicken(self):
        base = self.fixture(Part.makePlane(10, 8))
        one = self.new("thicken", target=base, distance=2)
        both = self.new("thicken", target=base, distance=2, symmetric=True)

        def read(s, d):
            a, b = [d.active.shapes[u].Solids[0] for u in (one, both)]
            return dict(
                volumes=[a.Volume, b.Volume],
                heights=[[bounds(x).ZMin, bounds(x).ZMax] for x in (a, b)],
            )

        self.proof(
            "S017",
            both,
            "Give a 10×8 sheet 2 mm thickness first on one side and then centered.",
            dict(volumes=[160, 160], heights=[[0, 2], [-1, 1]]),
            read,
            dict(distance=0),
        )

    def test_reverse(self):
        base = self.fixture(Part.makePlane(10, 10))
        normal = self.new("offset_surface", target=base, distance=3)
        rev = self.new("reverse_surface", target=base)
        offset = self.new("offset_surface", target=rev, distance=3)
        self.proof(
            "S075",
            offset,
            "Reverse a planar normal and compare +3 mm offsets of both sheets.",
            dict(z=[3, -3], normal_dot=-1),
            lambda s, d: dict(
                z=[center_of_mass(d.active.shapes[uid]).z for uid in [normal, offset]],
                normal_dot=d.active.shapes[base]
                .Faces[0]
                .normalAt(0, 0)
                .dot(d.active.shapes[rev].Faces[0].normalAt(0, 0)),
            ),
            dict(target="Missing"),
            ref=rev,
        )


class Boundary(NativeCase):
    def test_trim_retain(self):
        base = self.fixture(Part.makePlane(10, 10))
        c = self.new("curve_circle", x=5, y=5, z=3, radius=2)
        part = self.new("trim_sheet", target=base, tool=c, keep_point=[5, 5, 0])
        self.assertAlmostEqual(self.shape(part).Area, 4 * pi)
        self.change(part, keep_point=[1, 5, 0])
        self.proof(
            "S021",
            part,
            "Project an R2 loop from z=3, switch retained region from disc to surrounding sheet.",
            dict(area=100 - 4 * pi, void=2, free=5),
            lambda s, d: dict(area=s.Area, void=distance(s, (5, 5, 0)), free=len(free_edges(s))),
            dict(keep_point=[15, 5, 0]),
        )

    def test_extend_to_plane(self):
        base = self.fixture(Part.makePlane(10, 10))
        datum = self.d.add("csys", "Limit", offset=(17, 0, 0))
        strip = self.new("extend_sheet", target=base, edges=[[10, 5, 0]], end_plane=datum + ".YZ")
        self.proof(
            "S022",
            strip,
            "Extend the right side of a 10×10 sheet to the YZ datum at x=17.",
            dict(area=170, x=17, faces=2),
            lambda s, d: dict(area=s.Area, x=bounds(s).XMax, faces=len(s.Faces)),
            dict(end_plane="ABS.XY"),
        )

    def test_corner(self):
        a = self.fixture(flat([(0, 0, 0), (12, 0, 0), (12, 10, 0), (0, 10, 0)]))
        b = self.fixture(flat([(10, 0, 2), (10, 10, 2), (10, 10, 10), (10, 0, 10)]))
        corner = self.new("trim_extend", target=a, tool=b, edges=[[12, 5, 0], [10, 5, 2]])
        self.proof(
            "S023",
            corner,
            "Trim horizontal overhang by 2 mm and extend the vertical sheet by 2 mm to match.",
            dict(x_end=10, z_start=0, areas=[100, 100], free=6),
            lambda s, d: dict(
                x_end=bounds(s).XMax,
                z_start=bounds(s).ZMin,
                areas=sorted(f.Area for f in s.Faces),
                free=len(free_edges(s)),
            ),
            dict(max_extension=1),
        )

    def test_untrim(self):
        f = Part.makePlane(18, 10).cut(Part.makeCylinder(2, 3, Vector(7, 5, -1)))
        damaged = self.fixture(f)
        u = self.new("untrim", target=damaged)
        self.proof(
            "S065",
            u,
            "Untrim an 18×10 planar patch with an R2 interior cut, preserve outer bounds.",
            dict(area=180, restored=4 * pi, free=4),
            lambda s, d: dict(
                area=s.Area,
                restored=s.Area - d.active.shapes[damaged].Area,
                free=len(free_edges(s)),
            ),
            dict(target="Missing"),
        )


class Repair(NativeCase):
    def test_fill_hole(self):
        box = self.new("block", length=10, width=10, height=6)
        missing = self.new(
            "sheet_faces", target=box, face=["Front", "Back", "Right", "Left", "Bottom"]
        )
        closed = self.new("patch_openings", target=missing, output="Solid")
        self.proof(
            "S045",
            closed,
            "Fill the open top on a 10×10×6 box and restore a watertight solid.",
            dict(free=[4, 0], volume=600),
            lambda s, d: dict(
                free=[len(free_edges(d.active.shapes[missing])), len(free_edges(s))],
                volume=s.Solids[0].Volume,
            ),
            dict(edges=[[5, 0, 0]]),
        )

    def test_selected_hole(self):
        plate = Part.makePlane(20, 10)
        for x in [5, 15]:
            plate = plate.cut(Part.makeCylinder(2, 3, Vector(x, 5, -1)))
        sheet = self.fixture(plate)
        u = self.new("patch_openings", target=sheet, edges=[[7, 5, 0]])
        self.proof(
            "S047",
            u,
            "Repair only the first of two R2 openings in a 20×10 sheet.",
            dict(area=200 - 4 * pi, free=5, clearance=[0, 2]),
            lambda s, d: dict(
                area=s.Area,
                free=len(free_edges(s)),
                clearance=[distance(s, (x, 5, 0)) for x in (5, 15)],
            ),
            dict(edges=[[10, 0, 0]]),
        )

    def test_reconnect(self):
        damaged = self.fixture(Part.makeCylinder(4, 10).Faces[0])
        fixed = self.new("patch_openings", target=damaged, output="Solid")

        def read(s, d):
            rings = [e for e in s.Edges if isinstance(e.Curve, Part.Circle)]
            return dict(
                rings=[len(s.ancestorsOfType(e, Part.Face)) for e in rings],
                volume=s.Solids[0].Volume,
                free=len(free_edges(s)),
            )

        self.proof(
            "S068",
            fixed,
            "Replace both missing caps on an imported Ø8×10 cylinder and inspect each shared circular seam.",
            dict(rings=[2, 2], volume=160 * pi, free=0),
            read,
            dict(edges=[[4, 0, 10]]),
            limits="Patch Openings reconnects closed boundaries on a valid incomplete sheet.",
        )

    def test_sew_and_unsew(self):
        line = self.line((0, 0, 0), (1, 0, 0))
        faces = [self.fixture(f) for f in Part.makeBox(10, 10, 10).Faces]
        cube = self.new("sew", tools=faces, output="Solid")
        self.proof(
            "S024",
            cube,
            "Sew six independent 10 mm squares into a cube. Omit one to check the four-edge warning.",
            dict(solids=1, volume=1000, free=0),
            lambda s, d: dict(solids=len(s.Solids), volume=s.Volume, free=len(free_edges(s))),
            dict(tools=faces[:-1]),
            reason="4 free edges",
        )
        pieces = self.new("unsew", target=cube)
        bottom, top = [
            self.new("sheet_faces", target=pieces, face=[name]) for name in ("Bottom", "Top")
        ]
        edited = self.new("offset_surface", target=top, distance=2)

        def read(s, d):
            body = d.active.shapes[pieces]
            return dict(
                edges=len(body.Edges),
                faces=len(body.Faces),
                solids=len(body.Solids),
                z=[center_of_mass(d.active.shapes[x].Faces[0]).z for x in [bottom, top, edited]],
            )

        self.proof(
            "S069",
            edited,
            "Unsew a cube, extract top and bottom separately and offset only the top by 2 mm.",
            dict(edges=24, faces=6, solids=0, z=[0, 10, 12]),
            read,
            dict(target=line),
            ref=pieces,
            limits="Unsew separates the entire body. Extract Face selects sheets for individual edits.",
        )

    def test_remove_seams(self):
        halves = []
        for x in [0, 5]:
            part = Part.makeBox(5, 10, 10, Vector(x, 0, 0))
            halves.extend(
                self.fixture(f) for f in part.Faces if abs(center_of_mass(f).x - 5) > 1e-7
            )
        shell = self.new("sew", tools=halves, output="Sheet")
        u = self.new("delete_edge", target=shell)
        self.proof(
            "S066",
            u,
            "Merge redundant coplanar seams on a closed 10×10×10 shell assembled from two halves.",
            dict(faces=[10, 6], closed=True, free=0, area=600),
            lambda s, d: dict(
                faces=[len(d.active.shapes[shell].Faces), len(s.Faces)],
                closed=s.isClosed(),
                free=len(free_edges(s)),
                area=s.Area,
            ),
            dict(target=halves[0]),
        )

    def test_heal(self):
        pair = self.fixture(
            Part.makeCompound(
                [Part.makePlane(10, 10), Part.makePlane(10, 10, Vector(10.005, 0, 0))]
            )
        )
        u = self.new("heal_surface", target=pair, tolerance=0.01)

        def read(s, d):
            raw = d.active.shapes[pair]
            return dict(
                free=[len(free_edges(x)) for x in (raw, s)],
                area=s.Area,
                tolerance_ok=s.getTolerance(1) <= 0.01,
                invalid=sum(not e.isValid() for e in s.Edges),
                diagnostic="invalid edges 0" in report("heal_surface", raw, s),
            )

        self.proof(
            "S074",
            u,
            "Heal a 0.005 mm gap within a 0.01 mm budget and inspect invalid-edge diagnostics.",
            dict(free=[8, 6], area=200.05, tolerance_ok=True, invalid=0, diagnostic=True),
            read,
            dict(tolerance=0.001),
        )
