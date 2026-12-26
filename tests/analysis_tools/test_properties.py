import math
import unittest

from analysis_tools import evaluate
import Part
from analysis_tools.selection import resolve
from assembly.actions import add_component
from core.frames import Frame
from core.guide import guide
from core.model import Document
from core.organize import modify


class Properties(unittest.TestCase):
    def part(self, units="mm"):
        d = Document(units)
        self.addCleanup(d.close)
        return d

    def point(self, actual, expected):
        self.assertLess(math.dist(actual, expected), 1e-6)

    def test_guide_n003_and_cut_volume(self):
        d = guide(True)
        self.addCleanup(d.close)
        items = {d.model.label(i["path"]): i for i in d.model.scene() if i["shape"].Solids}
        pin = items["Pin-L"]
        plate = items["Plate-1"]
        shaft = next(
            i
            for i, f in enumerate(pin["shape"].Faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 5) < 1e-8
        )
        edge = next(
            i
            for i, e in enumerate(plate["shape"].Edges, 1)
            if isinstance(e.Curve, Part.Line) and abs(e.Length - 10) < 1e-8
        )
        measured = evaluate(d, "measure_geometry", pin["id"] + f":Face{shaft}").values
        self.assertAlmostEqual(measured["Diameter"], 10)
        self.assertAlmostEqual(measured["Radius"], 5)
        self.assertAlmostEqual(measured["Axial span"], 10)
        self.point(measured["Axis point"], (-35, 0, 5))
        self.assertAlmostEqual(
            evaluate(d, "measure_geometry", plate["id"] + f":Edge{edge}").values["Length"], 10
        )
        section = evaluate(d, "section_analysis", plate["id"], offset="5 mm").values
        self.assertAlmostEqual(section["Section area"], 7200 - 50 * math.pi)
        self.assertAlmostEqual(section["Boundary length"], 360 + 20 * math.pi)
        self.point(section["Section centroid"], (0, 0, 5))
        mass = evaluate(d, "mass_properties").values
        expected = (
            72000 - 500 * math.pi + 2 * (250 + 256) * math.pi + 2 * (24 * 16 * 8 - 12 * math.pi)
        )
        self.assertAlmostEqual(mass["Volume"], expected)
        self.assertAlmostEqual(mass["Mass"], expected * 7.85 / 1000)
        self.assertEqual(mass["Solids"], 5)

    def test_translated_rotated_nested_geometry_with_root_context(self):
        d = self.part()
        stock = d.create("block", "Root", length=2, width=2, height=2)
        a = d.commit(
            add_component(
                d,
                "Bearing",
                new_name="Assembly",
                frame=Frame((100, 20, 5), (0, 1, 0), (-1, 0, 0), (0, 0, 1)),
                fixed=True,
            )
        )
        d.make_work_part(a)
        b = d.commit(
            add_component(d, "Spacer", new_name="Spacer", frame=Frame((3, 7, 4)), fixed=True)
        )
        path = a + "/" + b
        d.make_work_part(path)
        fid = d.create("block", "Part", length=10, width=20, height=30)
        d.commit(modify(d, fid, density=4))
        state = d.state()
        local = d.active.shapes[fid]
        local_center = tuple(local.CenterOfMass)
        r = evaluate(d, "mass_properties", fid).values
        self.assertAlmostEqual(r["Mass"], 24)
        self.point(r["Center of gravity"], (83, 28, 24))
        self.point(r["Inertia X row"], (24 * (10**2 + 30**2) / 12, 0, 0))
        self.point(r["Inertia Y row"], (0, 24 * (20**2 + 30**2) / 12, 0))
        self.point(r["Inertia Z row"], (0, 0, 24 * (10**2 + 20**2) / 12))
        self.point(r["Principal moments"], (1000, 2000, 2600))
        self.point(evaluate(d, "measure_geometry", "@" + stock).values["Centroid"], (1, 1, 1))
        self.point(
            evaluate(d, "section_analysis", fid, offset=15).values["Section centroid"], (83, 28, 24)
        )
        self.assertEqual(tuple(local.CenterOfMass), local_center)
        self.assertEqual(state, d.state())
        d.make_work_part("")
        self.point(
            evaluate(d, "measure_geometry", path + "@" + fid).values["Centroid"], (83, 28, 24)
        )
        self.point(evaluate(d, "mass_properties", a).values["Center of gravity"], (83, 28, 24))
        with self.assertRaisesRegex(ValueError, "missing"):
            resolve(d, path + "@" + fid + ":Face300")

    def test_mass_parallel_axis_assigned_density_repeats_and_suppression(self):
        d = self.part()
        first = d.commit(add_component(d, "L", new_name="Cube", fixed=True))
        definition = d.model.owners[first]
        d.make_work_part(first)
        uid = d.create("block", "One cm", length=10, width=10, height=10)
        d.commit(modify(d, uid, density=2.5))
        d.make_work_part("")
        second = d.commit(
            add_component(d, "R", definition=definition, frame=Frame((20, 0, 0)), fixed=True)
        )
        d.commit(modify(d, second, hidden=True))
        out = evaluate(d, "mass_properties").values
        self.assertEqual(out["Solids"], 2)
        self.assertAlmostEqual(out["Mass"], 5)
        self.point(out["Center of gravity"], (15, 5, 5))
        self.assertAlmostEqual(out["Inertia Y row"][1], 5 * 200 / 12 + 5 * 100)
        self.assertAlmostEqual(evaluate(d, "mass_properties", density=5).values["Mass"], 10)
        with self.assertRaisesRegex(ValueError, "positive"):
            evaluate(d, "mass_properties", density=-1)
        d.commit(modify(d, second, suppressed=True))
        self.assertAlmostEqual(evaluate(d, "mass_properties").values["Mass"], 2.5)
        d.undo()
        self.assertAlmostEqual(evaluate(d, "mass_properties").values["Mass"], 5)

    def test_closest_points_angular_measurement_and_inch_conversion(self):
        d = self.part("in")
        first = d.create("block", "A", length=2, width=3, height=1)
        other = d.create("block", "B", x=3, length=1, width=3, height=1)
        closest = evaluate(d, "minimum_distance", first, other)
        self.assertAlmostEqual(closest.values["Minimum distance"], 25.4)
        self.assertAlmostEqual(
            math.dist(closest.values["Point A"], closest.values["Point B"]), 25.4
        )
        self.assertEqual(dict(closest.rows("in"))["Minimum distance"], "1 in")
        self.assertEqual(dict(evaluate(d, "measure_geometry", first).rows("in"))["Volume"], "6 in³")
        self.assertAlmostEqual(
            evaluate(d, "minimum_distance", first + ":Face1", first + ":Face3").values["Angle"], 90
        )
        self.assertAlmostEqual(
            evaluate(d, "minimum_distance", first + ":Face1", first + ":Face2").values[
                "Directed angle"
            ],
            180,
        )
        with self.assertRaisesRegex(ValueError, "different"):
            evaluate(d, "minimum_distance", first, first)

    def test_compare_consumed_revision_and_section_miss(self):
        d = self.part()
        first = d.create("block", "Before", length=40, width=30, height=8)
        after = d.create(
            "hole", "After", target=first, plane=first + ".Top", diameter=8, x=15, y=10
        )
        state = d.state()
        result = evaluate(d, "compare_bodies", first, after)
        self.assertAlmostEqual(result.values["Removed · rose"], 8 * 16 * math.pi)
        self.assertAlmostEqual(result.values["Added · teal"], 0)
        self.assertTrue(result.paths)
        reversed_result = evaluate(d, "compare_bodies", after, first)
        self.assertAlmostEqual(reversed_result.values["Added · teal"], 8 * 16 * math.pi)
        with self.assertRaisesRegex(ValueError, "misses"):
            evaluate(d, "section_analysis", after, offset=20)
        self.assertEqual(state, d.state())
