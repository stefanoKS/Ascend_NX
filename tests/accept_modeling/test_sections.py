"""M1 features and model-driven references with analytic expected values."""

from math import pi, sqrt
import Part
from core.cad_values import bounds, center, center_of_mass
from core.design import feature
from core.geometry_datums import face_token, edge_token
from core.history_edits import update_model
from verification.actions import match
from .checks import Trial


def positions(s):
    return sorted(center(f.Surface).x for f in s.Faces if isinstance(f.Surface, Part.Cylinder))


def cylinder_face(d, uid):
    s = d.active.shapes[uid]
    n = next(i for i, f in enumerate(s.Faces, 1) if isinstance(f.Surface, Part.Cylinder))
    return face_token(s, "Face" + str(n))


class Sections(Trial):
    def test_extrude_separate_and_internal_sections(self):
        d = self.d
        axis = d.add("csys", "Support", offset=(5, 3, 4))
        plane = axis + ".XY"
        internal = feature(
            "sketch",
            "Rectangle",
            dict(
                plane=plane, elements=[dict(type="rectangle", x=-60, y=-30, width=120, height=64)]
            ),
        )
        shape = d.commit(
            d.plan_feature(
                "extrude", "Blank", dict(section=internal["id"], start=-2, end=8), nested=internal
            )
        )
        path = d.create(
            "sketch", "Edge", plane=plane, elements=[dict(type="line", x=-62, x2=62, y=30, y2=30)]
        )
        before = d.state()
        sheet = d.create("extrude", "Limit", section=path, output="Sheet", start=-2, end=12)
        self.reject(d.revise, sheet, output="Solid")
        self.reject(d.revise, shape, start=8, end=8)

        def measure(doc):
            a, b = [doc.active.shapes[i] for i in (shape, sheet)]
            return dict(
                volume=a.Volume,
                solid_z=[bounds(a).ZMin, bounds(a).ZMax],
                sheet_z=[bounds(b).ZMin, bounds(b).ZMax],
                sheet_area=b.Area,
                sheet_solids=len(b.Solids),
            )

        self.check(
            "M010",
            "Extrude an internal 120 × 64 profile and a separate 124 mm open section at distinct limits on a displaced plane.",
            before,
            dict(volume=76800, solid_z=[2, 12], sheet_z=[2, 16], sheet_area=1736, sheet_solids=0),
            measure,
            "A solid from the open line and a zero extent were both refused.",
        )

    def test_revolve_axis_pin_and_partial(self):
        d = self.d
        axis = d.add("csys", "Spin frame")
        points = [[-10, 0], [-10, 5], [0, 5], [0, 8], [4, 8], [4, 0]]
        path = d.create(
            "sketch",
            "Spindle",
            plane=axis + ".ZX",
            elements=[dict(type="polyline", points=points, closed=True)],
        )
        pin = d.create("revolve", "Spindle stock", section=path, axis=axis + ".Z", end="360 deg")
        radial = d.create(
            "sketch",
            "Sheet generator",
            plane=axis + ".ZX",
            elements=[dict(type="line", x=0, y=4, x2=12, y2=4)],
        )
        before = d.state()
        sheet = d.create(
            "revolve", "120 degree sheet", section=radial, axis=axis + ".Z", end=120, output="Sheet"
        )
        self.reject(d.revise, sheet, end=0)
        self.reject(d.revise, sheet, end=361)

        def measure(doc):
            a, b = [doc.active.shapes[key] for key in (pin, sheet)]
            return dict(
                volume=a.Volume,
                extent=[bounds(a).ZMin, bounds(a).ZMax],
                area=b.Area,
                solids=len(b.Solids),
            )

        self.check(
            "M011",
            "Revolve a stepped pin through one turn, then a 12 mm generator at radius 4 mm through 120° as a sheet on the datum axis.",
            before,
            dict(volume=506 * pi, extent=[-10, 4], area=32 * pi, solids=0),
            measure,
            "Rejected zero sweep and a turn exceeding 360°.",
        )

    def test_hole_by_point_depth(self):
        d = self.d
        point = d.add("point", "Target", xyz=(12, 9, 18))
        a = d.create("block", "Blank", length=40, width=24, height=12)
        b = d.create("hole", "Seat", target=a, position=point, diameter=4, through=True)
        match(48 * pi, 40 * 24 * 12 - d.active.shapes[b].Volume)
        match([12, 9, 12], d.ref(b + ".Axis").o)
        d.revise(b, through=False, depth=3)
        match(12 * pi, 40 * 24 * 12 - d.active.shapes[b].Volume)
        before = d.state()
        d.revise(b, depth=7)
        self.reject(d.edit, point, xyz=(48, 9, 18))
        self.check(
            "M012",
            "Project the datum (12, 9, 18) into a 12 mm plate. Change a through bore to blind depths 3 and 7 mm without shifting its axis.",
            before,
            dict(origin=[12, 9, 12], cut=28 * pi),
            lambda doc: dict(
                origin=doc.ref(b + ".Axis").o, cut=11520 - doc.active.shapes[b].Volume
            ),
            "A datum outside the plate failed. The original 7 mm deep hole remained.",
        )

    def test_reverse_plate_trim(self):
        d = self.d
        plate = d.create("block", "Blank", x=-60, y=-30, length=120, width=64, height=10)
        guide = d.create("curve_line", "Trim line", x=-62, x2=62, y=30, y2=30, z=0, z2=0)
        sheet = d.create("extrude", "Back limit", section=guide, output="Sheet", start=-2, end=12)
        trimmed = d.create("trim", "Square", target=plate, tool=sheet, keep="Origin")
        match(72000, d.active.shapes[trimmed].Volume)
        before = d.state()
        d.revise(trimmed, keep="Opposite")
        self.reject(d.revise, guide, y=40, y2=40)
        self.check(
            "M015",
            "Cut the Guide blank at Y = 30 using a 124 × 14 sheet. Check the 72,000 mm³ primary piece and keep the opposite strip.",
            before,
            dict(volume=4800, center=(0, 32, 5)),
            lambda doc: dict(
                volume=doc.active.shapes[trimmed].Volume,
                center=tuple(center_of_mass(doc.active.shapes[trimmed])),
            ),
            "Moving the entire cutting sheet outside the stock kept the previous trim.",
        )

    def test_mirror_removed_feature(self):
        d = self.d
        d.parameter("HalfSpacing", "length", "35 mm")
        a = d.create("block", "Plate", length=120, width=60, height=10, x=-60, y=-30)
        h = d.create("hole", "Driven through", target=a, x="-HalfSpacing", y=0, diameter=10)
        pair = d.create("mirror", "Pair", base=a, target=h, plane="ABS.YZ")
        match([-35, 35], positions(d.active.shapes[pair]))
        before = d.state()
        d.parameter("HalfSpacing", "length", "40 mm")
        self.reject(d.parameter, "HalfSpacing", "length", "70 mm")
        self.check(
            "M023",
            "Mirror the removed material of one Ø10 bore across YZ. Change HalfSpacing from 35 to 40 mm.",
            before,
            dict(x=[-40, 40], remainder=72000 - 500 * pi),
            lambda doc: dict(
                x=positions(doc.active.shapes[pair]), remainder=doc.active.shapes[pair].Volume
            ),
            "A 70 mm half spacing moved the input outside the stock. Both accepted bores stayed.",
        )

    def test_incremental_update(self):
        d = self.d
        a = d.create("block", "Stock", length=70, width=40, height=10)
        h = d.create("hole", "Pilot", target=a, x=20, y=20, diameter=5)
        s = d.create("sphere", "Independent", diameter=10, x=100)
        self.assertEqual(update_model(d), 0)
        before = d.state()
        old = d.active.versions.copy()
        d.revise(a, height=14)
        self.assertIs(old[s], d.active.versions[s])
        for key in a, h:
            self.assertIsNot(old[key], d.active.versions[key])
        self.assertIn("Pilot", self.reject(d.revise, a, length=10))

        def measure(doc):
            return dict(
                unchanged_update=update_model(doc),
                bore_length=bounds(doc.active.shapes[h]).ZLength,
                stock_volume=doc.active.shapes[a].Volume,
                other_volume=doc.active.shapes[s].Volume,
            )

        self.check(
            "M032",
            "Change plate thickness from 10 to 14. Check new generations for stock and bore, an unchanged sphere generation and zero redundant rebuilds.",
            before,
            dict(unchanged_update=0, bore_length=14, stock_volume=39200, other_volume=500 * pi / 3),
            measure,
            "Shortening the stock beyond its bore was rejected with the first failing feature name Pilot.",
        )

    def boolean(self, code, mode, x, expected):
        d = self.d
        a = d.create("block", "Target", length=12, width=6, height=4)
        b = d.create("block", "Tool", x=x, length=6, width=6, height=4)
        loose = d.create("block", "Remote", x=22, length=5, width=6, height=4)
        keep = mode == "Subtract"
        before = d.state()
        c = d.create("boolean", mode, target=a, tool=b, boolean=mode, retain_tool=keep)
        self.reject(d.revise, c, tool=loose)

        def measure(doc):
            s = doc.active.shapes[c]
            return dict(volume=s.Volume, solids=len(s.Solids), tool_visible=b in doc.active.outputs)

        self.check(
            code,
            f"{mode} on a 12 × 6 × 4 block with a 6 × 6 × 4 tool starting at X = {x}. Check the tool setting.",
            before,
            dict(volume=expected, solids=1, tool_visible=keep),
            measure,
            "Substituting a disjoint tool was refused without changing the active outputs.",
        )

    def test_unite(self):
        self.boolean("M013", "Unite", 12, 432)

    def test_subtract(self):
        self.boolean("M014", "Subtract", 9, 216)

    def test_intersect(self):
        self.boolean("M016", "Intersect", 9, 72)


class GeometryDatums(Trial):
    def test_plane_sources(self):
        d = self.d
        plate = d.create("block", "Plate", length=20, width=16, height=8)
        shaft = d.create("cylinder", "Guide", diameter=16, height=10)
        edge = next(
            "Edge" + str(i)
            for i, e in enumerate(d.active.shapes[plate].Edges, 1)
            if e.Length > 19 and abs(center_of_mass(e).z - 8) < 1e-6
        )
        path = d.create("curve_line", "Line", x=2, x2=22, z2=0)
        flat = d.create(
            "geometry_plane", "Seat", method="Planar face", source=plate, face="Top", offset=2
        )
        angle = d.create(
            "geometry_plane",
            "Incline",
            method="At angle along edge",
            edge=edge_token(d.active.shapes[plate], edge),
            source=plate,
            plane="ABS.XY",
            angle=45,
        )
        tangent = d.create(
            "geometry_plane",
            "Touch",
            method="Tangent to face",
            source=shaft,
            face=cylinder_face(d, shaft),
            u=0.25,
            v=0.5,
        )
        normal = d.create(
            "geometry_plane", "Normal", method="Normal to curve", source=path, fraction=0.75
        )
        before = d.state()
        d.revise(plate, height=12)
        self.reject(d.revise, flat, source=shaft, face="missing")

        def measure(doc):
            return dict(
                flat=doc.ref(flat).o,
                incline=[doc.ref(angle).o[2], abs(doc.ref(angle).z[2])],
                tangent=doc.ref(tangent).o,
                normal=doc.ref(normal).o,
                direction=doc.ref(normal).z,
            )

        self.check(
            "M143",
            "Create an offset from a face, a 45° side plane, a tangent plane and a plane normal to a guide. Raise the plate from 8 to 12.",
            before,
            dict(
                flat=(10, 8, 14),
                incline=[12, sqrt(0.5)],
                tangent=(0, 8, 5),
                normal=(17, 0, 0),
                direction=(1, 0, 0),
            ),
            measure,
            "A missing planar support was rejected while the original named face kept working.",
        )

    def test_axis_intersection(self):
        d = self.d
        a = d.create("cylinder", "Spindle", x=8, y=-4, height=20, diameter=4)
        axis = d.create(
            "geometry_axis", "Center line", source=a, method="Face axis", face=cylinder_face(d, a)
        )
        pair = d.create(
            "geometry_axis",
            "Intersection",
            plane="ABS.XY",
            end_plane="ABS.YZ",
            method="Intersection of planes",
        )
        before = d.state()
        d.revise(a, height=24, diameter=8)
        self.reject(d.revise, pair, end_plane="ABS.XY")
        self.check(
            "M144",
            "Derive an axis from the only cylindrical wall and another from the XY and YZ planes. Increase shaft height and diameter.",
            before,
            dict(origin=(8, -4, 12), axis=(0, 0, 1), along_y=1),
            lambda doc: dict(
                origin=doc.ref(axis).o, axis=doc.ref(axis).z, along_y=abs(doc.ref(pair).z[1])
            ),
            "Two identical planes failed to define an axis.",
        )

    def test_derived_points(self):
        d = self.d
        a = d.create("curve_line", "Rail", x=-10, x2=10, z2=0)
        b = d.create("curve_line", "Crossing", x=2, x2=2, y=-5, y2=5, z2=0)
        c = d.create("curve_circle", "Ring", x=3, z=2, radius=5)

        def point(method, **args):
            return d.create("geometry_point", method, method=method, **({"source": a} | args))

        group = [
            point("Arc center", source=c),
            point("Endpoint", last=True),
            point("Intersection", second=b),
            point("Curve parameter", fraction=0.25),
            point("Along curve", station=6),
        ]
        before = d.state()
        d.revise(a, x2=30)
        self.reject(d.revise, b, x=40, x2=40)
        self.reject(d.revise, group[-1], station=41)
        self.check(
            "M145",
            "Lengthen a path and check a circle center, end, crossing, quarter parameter and 6 mm station.",
            before,
            [(3, 0, 2), (30, 0, 0), (2, 0, 0), (0, 0, 0), (-4, 0, 0)],
            lambda doc: [doc.ref(k).o for k in group],
            "Both the deleted crossing and the out-of-range station were rejected.",
        )
