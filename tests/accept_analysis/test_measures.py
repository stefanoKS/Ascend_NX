"""Independent analytical references for the read-only measurements and maps."""

from math import dist, pi
import unittest

# FreeCAD registers the Part extension in a fresh interpreter.
from FreeCAD import Vector
import Part

from analysis_tools import evaluate
from analysis_tools.results import PINK
from analysis_tools.sampling import examine
from analysis_tools.selection import Pick
from assembly.actions import add_component
from core.design import packed_shape
from core.frames import Frame
from core.guide import guide
from core.model import Document
from core.organize import modify
from modeling.surfaces import _sew
from verification.actions import match, record, roundtrip, undo_redo


class Inspection(unittest.TestCase):
    def document(self, d=None):
        self.d = d or Document()
        self.addCleanup(self.d.close)
        return self.d

    def shape(self, s):
        return self.d.create("imported", f"Sample {self.d.depth + 1}", brep=packed_shape(s))

    def check(self, code, action, expected, measure, bad, recovery, limits="", edits=""):
        d = self.d
        state = d.depth, d.state()
        with self.assertRaises(ValueError):
            bad(d)
        self.assertEqual((d.depth, d.state()), state)
        actual = measure(d)
        self.assertEqual((d.depth, d.state()), state)
        roundtrip(d, lambda fresh: match(expected, measure(fresh)))
        record(
            code,
            action,
            expected,
            actual,
            recovery,
            (edits + " " if edits else "") + "Inspection left history and model unchanged.",
            "Reopened the native source and repeated the measurement.",
            limits=limits,
        )

    def test_measured_guide_assembly(self):
        d = self.document(guide(True))
        items = {d.model.label(i["path"]): i for i in d.model.scene() if i["shape"].Solids}
        pin, plate = items["Pin-L"], items["Plate-1"]
        plate_id = plate["id"]

        def measure(doc):
            a = next(item["shape"] for item in doc.model.scene() if item["id"] == pin["id"])
            b = next(item["shape"] for item in doc.model.scene() if item["id"] == plate_id)
            shaft = max(
                (
                    (f.ParameterRange[3] - f.ParameterRange[2], i)
                    for i, f in enumerate(a.Faces, 1)
                    if isinstance(f.Surface, Part.Cylinder)
                )
            )[1]
            edge = next(
                i
                for i, e in enumerate(b.Edges, 1)
                if isinstance(e.Curve, Part.Line) and abs(e.tangentAt(e.FirstParameter).z) > 0.999
            )
            p = evaluate(doc, "measure_geometry", pin["id"] + f":Face{shaft}").values
            h = evaluate(doc, "measure_geometry", plate_id + f":Edge{edge}").values
            return dict(radius=p["Radius"], diameter=p["Diameter"], depth=h["Length"])

        self.check(
            "N003",
            "Measure the Guide shaft face and a vertical plate edge in mm.",
            dict(radius=5, diameter=10, depth=10),
            measure,
            lambda doc: evaluate(doc, "measure_geometry", plate_id + ":Edge900"),
            "Rejected a missing edge and selected a vertical edge.",
        )

        def plate_props(doc):
            data = evaluate(doc, "measure_geometry", plate_id).values
            return dict(area_mm2=data["Area"], volume_mm3=data["Volume"])

        self.check(
            "N005",
            "Check the 120 × 60 × 10 mm trimmed plate with two diameter 10 through-holes.",
            dict(area_mm2=18000 + 100 * pi, volume_mm3=72000 - 500 * pi),
            plate_props,
            lambda doc: evaluate(doc, "measure_geometry", plate_id + ":Face501"),
            "Rejected a missing face and measured the complete plate.",
        )

        def section(doc):
            data = evaluate(doc, "section_analysis", plate_id, offset=5).values
            return [data["Section area"], data["Boundary length"], list(data["Section centroid"])]

        self.check(
            "N018",
            "Slice the perforated Guide plate at Z = 5 mm and check area, perimeter and center.",
            [7200 - 50 * pi, 360 + 20 * pi, [0, 0, 5]],
            section,
            lambda doc: evaluate(doc, "section_analysis", plate_id, offset=50),
            "Moved a section that missed the plate back into its interior.",
        )

    def test_spatial_gap_and_block_inertia(self):
        d = self.document()
        a = d.create("block", "A", length=20, width=40, height=30)
        b = d.create("block", "B", length=4, width=4, height=4, x=23, y=44, z=42)

        def closest(doc):
            data = evaluate(doc, "minimum_distance", a, b).values
            return [data["Minimum distance"], list(data["Point A"]), list(data["Point B"])]

        self.check(
            "N004",
            "Measure a 3, 4, 12 mm corner separation and both nearest points.",
            [13, [20, 40, 30], [23, 44, 42]],
            closest,
            lambda doc: evaluate(doc, "minimum_distance", a, a),
            "Rejected a repeated selection and picked the other body.",
        )

        def weights(doc):
            return [
                evaluate(doc, "mass_properties", a, density=rho).values["Mass"] for rho in (2.5, 5)
            ]

        self.check(
            "N006",
            "Double trial density from 2.5 to 5 g/cm³ for a 24 cm³ block. Measure grams.",
            [60, 120],
            weights,
            lambda doc: evaluate(doc, "mass_properties", a, density=-1),
            "Rejected negative density and repeated with positive values.",
        )

        def tensor(doc):
            data = evaluate(doc, "mass_properties", a, density=2.5).values
            return [
                list(map(float, data[k]))
                for k in ("Center of gravity", "Inertia X row", "Inertia Y row", "Inertia Z row")
            ]

        self.check(
            "N007",
            "Measure the centroid in mm and inertia rows in g·mm² of a 60 g rectangular block.",
            [[10, 20, 15], [12500, 0, 0], [0, 6500, 0], [0, 0, 10000]],
            tensor,
            lambda doc: evaluate(doc, "mass_properties", a + ":Face1"),
            "Switched from an unsupported face to the solid.",
        )

    def test_shared_mass_suppression(self):
        d = self.document()
        first = d.commit(add_component(d, "One", new_name="Block", fixed=True))
        d.make_work_part(first)
        d.create("block", "Unit", length=10, width=10, height=10)
        d.make_work_part("")
        second = d.commit(
            add_component(
                d, "Two", definition=d.model.owners[first], frame=Frame((40, 0, 0)), fixed=True
            )
        )

        def mass(doc):
            return evaluate(doc, "mass_properties", density=3).values["Mass"]

        before = d.state()
        both = mass(d)
        d.commit(modify(d, second, suppressed=True))
        undo_redo(d, before)
        one = mass(d)
        roundtrip(d, lambda fresh: self.assertAlmostEqual(mass(fresh), 3))
        d.commit(modify(d, second, suppressed=False))
        self.assertAlmostEqual(mass(d), 6)
        roundtrip(d, lambda fresh: self.assertAlmostEqual(mass(fresh), 6))
        record(
            "N008",
            "Roll up two shared 1 cm³ blocks at 3 g/cm³, suppress one and restore it.",
            [6, 3, 6],
            [both, one, mass(d)],
            "Restored the suppressed occurrence and remeasured.",
            "Undid and redid suppression.",
            "Both native configurations retained their mass in grams.",
        )

    def test_quality_diagnostics_and_edge_recovery(self):
        d = self.document()
        cube = Part.makeBox(18, 21, 15)
        shell = self.shape(Part.makeShell(cube.Faces[:-1]))
        flipped = cube.Faces[0]
        flipped.reverse()
        mismatch = self.shape(Part.makeCompound([flipped, cube.Faces[2]]))
        # Change only the terminal vertex of a disconnected test copy to put it off the line.
        good = Part.makeLine(Vector(), Vector(10, 0, 0))
        invalid = Part.Shape()
        raw = good.exportBrepToString()
        invalid.importBrepFromString(raw.replace("10 0 0\n0 0", "10 2 0\n0 0"))
        self.assertFalse(invalid.isValid())
        state = d.state(), d.depth
        bad = examine(Pick("test", "Inconsistent endpoint", invalid)).values["Invalid edges"]
        with self.assertRaises(ValueError):
            packed_shape(invalid)
        valid = self.shape(good)

        def measure(doc):
            x = evaluate(doc, "examine_geometry", shell).values
            return [
                x["Open shells"],
                x["Free boundary edges"],
                evaluate(doc, "examine_geometry", mismatch).values["Orientation mismatches"],
                evaluate(doc, "examine_geometry", valid).values["Invalid edges"],
            ]

        save = (d.state(), d.depth)
        self.assertEqual(save[1], state[1] + 1)
        actual = measure(d)
        self.assertEqual(save, (d.state(), d.depth))
        roundtrip(d, lambda fresh: match([1, 4, 1, 0], measure(fresh)))
        record(
            "N009",
            "Check invalid edges, open shells, free boundaries, opposed face ordering and repaired edges.",
            [1, 1, 4, 1, 0],
            [bad, *actual],
            "Refused to store a line with an off-curve endpoint. Replaced it with a valid line.",
            "Examination preserved model and undo depth.",
            "Reopened the shell, adjacent faces and corrected edge.",
            limits="The deliberately invalid edge was examined in memory before native validation.",
        )

    def test_comb_edited_parabola_and_fit_gap(self):
        d = self.document()

        def parabola(rise):
            s = Part.BSplineCurve()
            s.buildFromPolesMultsKnots(
                [Vector(-2, rise), Vector(0, -rise), Vector(2, rise)], [3, 3], [0.0, 1.0], False, 2
            )
            return s.toShape()

        curve = self.shape(parabola(1))
        first = evaluate(d, "curve_comb", curve, samples=9).values
        self.assertAlmostEqual(first["Maximum curvature"], 0.5)
        before = d.state()
        d.revise(curve, brep=packed_shape(parabola(2)))
        undo_redo(d, before)

        def comb(doc):
            out = evaluate(doc, "curve_comb", curve, samples=9)
            return [
                out.values["Minimum curvature"],
                out.values["Maximum curvature"],
                len(out.paths),
            ]

        self.check(
            "N010",
            "Double the rise to obtain y = x²/2 on [−2,2]. Check endpoint and peak curvature and path count.",
            [1 / (5**1.5), 1, 10],
            comb,
            lambda doc: evaluate(doc, "curve_comb", curve, samples=1),
            "Rejected one sample and restored nine.",
            "Nine samples include the symmetric vertex.",
            "Undid and redid the pole change.",
        )
        source = self.shape(Part.makeCircle(8))
        fit = Part.makeCircle(8).toNurbs()
        fit.translate(Vector(0, 0, 1.25))
        uid = self.shape(fit)

        def gap(doc):
            data = evaluate(doc, "deviation_analysis", source, uid, samples=11).values
            return [data["Sampled maximum"], data["Mean"]]

        self.check(
            "N013",
            "Check peak and mean distances from a circle to its parallel rational spline representation, 1.25 mm above.",
            [1.25, 1.25],
            gap,
            lambda doc: evaluate(doc, "deviation_analysis", source, source),
            "Selected the distinct spline after a repeated edge was refused.",
            "Eleven samples each way.",
        )

    def test_curvature_saddle_and_draft(self):
        self.document()
        tube = Part.makeCylinder(9, 8).cut(Part.makeCylinder(3, 8))
        faces = sorted(
            (f for f in tube.Faces if isinstance(f.Surface, Part.Cylinder)),
            key=lambda f: f.Surface.Radius,
        )
        inside, outside = [self.shape(f) for f in faces]
        patch = self.shape(
            Part.makeRuledSurface(
                Part.makeLine(Vector(0, 0, 1), Vector(5, 0, -1)),
                Part.makeLine(Vector(0, 6, -1), Vector(5, 6, 1)),
            )
        )

        def map_signs(doc):
            return [
                evaluate(doc, "surface_curvature", key, samples=4).values[name + " samples"]
                for key, name in ((inside, "Concave"), (outside, "Convex"), (patch, "Saddle"))
            ]

        self.check(
            "N011",
            "Classify the inner and outer cylinder faces and a bilinear saddle on a 4 × 4 grid.",
            [16, 16, 16],
            map_signs,
            lambda doc: evaluate(doc, "surface_curvature", inside, samples=64),
            "Corrected an excessive sample count to four per axis.",
        )
        ramp = Part.makePlane(7, 9)
        ramp.rotate(Vector(), Vector(0, 1, 0), 30)
        uid = self.shape(ramp)

        def slope(doc):
            return [
                evaluate(doc, "draft_analysis", uid, samples=5, reverse=flag).values[
                    "Minimum draft"
                ]
                for flag in (False, True)
            ]

        self.check(
            "N015",
            "Check a plane tilted 30° from XY against both Z pull directions.",
            [60, -60],
            slope,
            lambda doc: evaluate(doc, "draft_analysis", uid, axis="missing"),
            "Replaced a missing pull axis with absolute Z.",
        )

    def test_sewn_reflections_and_face_continuity(self):
        self.document()
        left = Part.makePlane(8, 6)
        right = Part.makePlane(8, 6, Vector(8, 0, 0))
        right.rotate(Vector(8, 0, 0), Vector(0, 1, 0), 40)
        joined = self.shape(_sew([left, right]))

        def seam(doc):
            r = evaluate(doc, "reflection_lines", joined, bands=6, samples=7)
            return [
                r.values["Shared boundaries"],
                r.values["Peak tangent-plane angle"],
                sum(col == PINK for _, col in r.paths),
            ]

        self.check(
            "N012",
            "Check the reflection break across a single 40° crease and its rose highlight.",
            [1, 40, 1],
            seam,
            lambda doc: evaluate(doc, "reflection_lines", joined, bands=1),
            "Rejected one band and recomputed with six.",
            "One planar patch pair.",
        )
        right.translate(Vector(0.25, 0, 0))
        a, b = self.shape(left), self.shape(right)

        def gap(doc):
            values = evaluate(doc, "face_continuity", a, b, samples=9).values
            return [
                values[k]
                for k in ("Maximum seam gap", "Maximum normal angle", "Principal curvature jump")
            ]

        self.check(
            "N014",
            "Measure the separated planar seam in mm, angle in degrees and principal curvature jump.",
            [0.25, 40, 0],
            gap,
            lambda doc: evaluate(doc, "face_continuity", a),
            "Added the required second patch.",
            "Nine corresponding boundary samples.",
        )

    def test_thickness_and_comparison(self):
        d = self.document()
        stock = d.create("block", "Start", length=26, width=22, height=10)
        shell = d.create("shell", "Open", target=stock, face="Top", thickness=1.2)

        def walls(doc):
            out = evaluate(doc, "wall_thickness", shell, samples=7, threshold=1.3)
            a = out.values
            return [
                a["Sampled minimum"],
                dist(a["From"], a["To"]),
                a["Below threshold"] > 0,
                any(col == PINK for _, _, col in out.markers),
            ]

        self.check(
            "N016",
            "Locate a 1.2 mm shell wall below a 1.3 mm threshold. Verify the measured ray and warning marker.",
            [1.2, 1.2, True, True],
            walls,
            lambda doc: evaluate(doc, "wall_thickness", shell, threshold=0),
            "Replaced a zero threshold with 1.3 mm.",
            "Sampled along inward normals.",
        )

        def compare(doc):
            loss = evaluate(doc, "compare_bodies", stock, shell)
            gain = evaluate(doc, "compare_bodies", shell, stock)
            return [
                loss.values["Removed · rose"],
                gain.values["Added · teal"],
                bool(loss.paths),
                bool(gain.paths),
            ]

        cavity = 23.6 * 19.6 * 8.8
        self.check(
            "N017",
            "Reverse a stock-to-shell comparison to verify removed and added volumes in mm³ and both outlines.",
            [cavity, cavity, True, True],
            compare,
            lambda doc: evaluate(doc, "compare_bodies", stock, stock),
            "Replaced the duplicate selection with the shell.",
        )
