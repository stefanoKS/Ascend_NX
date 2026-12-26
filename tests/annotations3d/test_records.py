"""Measure analytic geometry independently of the persisted annotation records."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from math import pi, dist

from core.model import Document
from core import organize
from core.design import packed_shape
from core.frames import Frame
from assembly.actions import add_component, move
from annotations3d import records as r
from annotations3d.anchors import pick
from annotations3d.labels import positions
import Part


def repeated(d):
    a = d.commit(add_component(d, "Near", new_name="Carrier", frame=Frame((10, 0, 0))))
    d.make_work_part(a)
    shared = d.target
    feature = d.create("block", "Block", length=10, width=6, height=4)
    d.make_work_part("")
    b = d.commit(add_component(d, "Far", shared, frame=Frame((40, 0, 0))))
    return a, b, feature


def witnesses(d):
    scene = {i["id"]: i for i in d.model.scene(d.work)}
    return {i["row"]["id"]: i["points"] for i in positions(d.model, d.work, scene, "")}


class Records(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)
        self.base = self.d.create("block", "Base", length=30, width=12, height=6)
        self.target = "@" + self.base

    def add(self, kind, **fields):
        target = fields.pop("target", self.target)
        return self.d.commit(r.plan(self.d, kind, kind, target=target, **fields))

    def row(self, uid):
        return self.d.model.annotations[uid]

    def reopen(self):
        with TemporaryDirectory() as td:
            path = Path(td) / "Dimensions.FCStd"
            self.d.save(path)
            doc = Document.open(path)
            self.addCleanup(doc.close)
            return doc

    def test_dimension_expression_fit_limits_undo_reopen(self):
        d = self.d
        d.parameter("clearance", "length", "0.02 mm")
        dim = self.add(
            "annotation_dimension",
            measure="Length Z",
            upper="clearance",
            lower="-0.003 mm",
            fit="H7",
        )
        self.assertEqual(self.row(dim)["limits"], (-0.003, 0.02))
        self.assertEqual(self.row(dim)["text"], "6.000 mm  +0.020 / -0.003  H7")
        d.revise(self.base, height=8)
        self.assertAlmostEqual(self.row(dim)["value"], 8)
        d.parameter("clearance", "length", ".04 mm")
        again = self.reopen()
        self.assertEqual(again.model.annotations[dim]["limits"], (-0.003, 0.04))
        self.assertIn("H7", again.model.annotations[dim]["text"])
        d.undo()
        self.assertEqual(self.row(dim)["limits"], (-0.003, 0.02))
        d.undo()
        self.assertAlmostEqual(self.row(dim)["value"], 6)
        before = d.state(), d.depth
        for lower, upper in ((1, 0), ("", 1), ("2 deg", "3 deg")):
            with self.assertRaises(ValueError):
                self.add("annotation_dimension", lower=lower, upper=upper)
        self.assertEqual((d.state(), d.depth), before)

    def test_axis_follows_diameter_and_linked_note_then_detaches(self):
        d = self.d
        pin = d.create("cylinder", "Pin", x=50, diameter=8, height=15)
        target = "@" + pin
        number = next(
            i
            for i, f in enumerate(d.active.shapes[pin].Faces, 1)
            if isinstance(f.Surface, Part.Cylinder)
        )
        support = pick(d.model, target, f"Face{number}")
        self.assertNotIn(f"Face{number}", support)
        diameter = self.add("annotation_dimension", target=target, measure="Diameter", face=support)
        radius = self.add("annotation_dimension", target=target, measure="Radius", face=support)
        note = self.add("linked_annotation", source=diameter, text="{name} needs {source}")
        self.assertEqual(self.row(note)["text"], "Base needs Ø8.000 mm")
        d.revise(pin, diameter=10, x=52)
        self.assertEqual(self.row(note)["text"], "Base needs Ø10.000 mm")
        self.assertAlmostEqual(dist(*witnesses(d)[diameter]), 10)
        self.assertAlmostEqual(dist(*witnesses(d)[radius]), 5)
        d.commit(organize.rename(d, self.base, "Body"))
        self.assertIn("Body needs", self.row(note)["text"])
        d.commit(organize.remove(d, pin))
        for uid in (diameter, radius, note):
            self.assertTrue(self.row(uid)["errors"])
            self.assertNotIn(uid, witnesses(d))
        d.create("cylinder", "Pin", x=52, diameter=10, height=15)
        self.assertTrue(self.row(diameter)["errors"])
        again = self.reopen()
        self.assertTrue(again.model.annotations[note]["errors"])

    def test_datum_ids_control_validation_and_repair(self):
        d = self.d
        datum = self.add("inspection_datum", label="A", face="Top")
        secondary = self.add("inspection_datum", label="B", face="Front")
        frame = self.add(
            "feature_control",
            control="Perpendicularity",
            face="Right",
            primary=datum,
            secondary=secondary,
        )
        self.assertEqual(self.row(frame)["cells"], ["Perpendicularity", "0.05 mm", "A", "B"])
        d.commit(r.plan(d, "inspection_datum", "Reference", datum, label="D"))
        self.assertEqual(self.row(frame)["cells"][-2:], ["D", "B"])
        for fields in (
            dict(control="Flatness", primary=datum),
            dict(control="Runout", primary=datum),
            dict(control="Position", secondary=secondary),
            dict(control="Position", primary=datum, secondary=datum),
        ):
            with self.assertRaises(ValueError):
                self.add("feature_control", face="Right", **fields)
        with self.assertRaises(ValueError):
            self.add("inspection_datum", label="D", face="Right")
        d.commit(r.manage(d, datum, "Delete"))
        self.assertTrue(self.row(frame)["errors"])
        new = self.add("inspection_datum", label="D", face="Top")
        self.assertTrue(self.row(frame)["errors"])
        d.commit(r.plan(d, "feature_control", "Repair", frame, primary=new))
        self.assertFalse(r.issues(d.model))
        self.assertEqual(self.row(frame)["cells"][-2:], ["D", "B"])

    def test_occurrence_scoped_distance_angle_and_finish_follow_move(self):
        d = self.d
        a, b, feature = repeated(d)
        near = a + "@" + feature
        far = b + "@" + feature
        finish = self.add("surface_finish", target=far, face="Top", plane="Face")
        distance = self.add(
            "annotation_dimension",
            measure="Distance",
            target=near,
            face="Right",
            other=far,
            face2="Left",
        )
        angle = self.add(
            "annotation_dimension",
            measure="Angle",
            target=near,
            face="Right",
            other=far,
            face2="Left",
            lower=-0.2,
            upper=0.2,
        )
        mention = self.add(
            "linked_annotation", target=near, source=distance, text="{path} · {source}"
        )
        self.assertAlmostEqual(self.row(distance)["value"], 20)
        self.assertAlmostEqual(self.row(angle)["value"], 180)
        self.assertAlmostEqual(dist(witnesses(d)[finish][0], (45, 3, 4)), 0)
        d.commit(move(d, b, Frame((50, 0, 0))))
        self.assertAlmostEqual(self.row(distance)["value"], 30)
        self.assertAlmostEqual(dist(witnesses(d)[finish][0], (55, 3, 4)), 0)
        self.assertEqual(self.row(mention)["text"], "Near · 30.000 mm")
        d.commit(move(d, b, Frame((50, 0, 0)).offset((0, 0, 0), (0, 0, pi / 2))))
        self.assertAlmostEqual(self.row(angle)["value"], 90)
        self.assertAlmostEqual(dist(witnesses(d)[finish][0], (47, 5, 4)), 0)
        again = self.reopen()
        self.assertAlmostEqual(dist(witnesses(again)[finish][0], (47, 5, 4)), 0)
        d.make_work_part(a)
        self.assertAlmostEqual(dist(witnesses(d)[finish][0], (37, 5, 4)), 0)
        d.make_work_part("")
        d.commit(organize.remove(d, b))
        self.assertTrue(self.row(finish)["errors"])
        self.assertTrue(self.row(mention)["errors"])
        d.undo()
        self.assertFalse(r.issues(d.model))

    def test_rules_missing_links_invalid_metadata_cycles_and_resolution(self):
        d = self.d
        bare = self.add("annotation_dimension", style="Compact")
        linked = self.add("linked_annotation", source=bare)
        other = self.add("linked_annotation", source=linked)
        with self.assertRaisesRegex(ValueError, "Circular annotation"):
            d.commit(r.plan(d, "linked_annotation", "Cycle", linked, source=other))
        d.commit(r.rules(d, require_tolerance=True, precision=2, units="in", style="Inspection"))
        self.assertEqual(self.row(bare)["text"], "1.18 in")
        self.assertEqual(len(self.row(bare)["issues"]), 2)
        d.commit(r.rules(d, clear_overrides=True))
        self.assertEqual(len(self.row(bare)["issues"]), 1)
        self.assertTrue(all(x["appearance"] == "Inspection" for x in d.model.annotations.values()))
        d.commit(r.manage(d, bare, "Delete"))
        self.assertTrue(self.row(other)["errors"])
        for key, value in (("flip", 1), ("plane", "Unknown"), ("dx", "nan"), ("id", "fake")):
            malformed = d.design
            malformed["root"]["annotations"]["items"][0][key] = value
            with self.assertRaises(ValueError):
                d.plan_design(malformed)

    def test_hollow_part_witnesses_stay_on_material(self):
        d = self.d
        tube = Part.makeCylinder(12, 20).cut(Part.makeCylinder(9, 20))
        target = "@" + d.create("imported", "Tube", brep=packed_shape(tube))
        dim = self.add("annotation_dimension", measure="Length Z", target=target)
        note = self.add("surface_finish", target=target, face="Top")
        points = witnesses(d)
        self.assertAlmostEqual(points[dim][1][2] - points[dim][0][2], 20)
        for x, y, z in points[dim] + points[note]:
            self.assertGreaterEqual((x * x + y * y) ** 0.5, 9 - 1e-7)
            self.assertLessEqual((x * x + y * y) ** 0.5, 12 + 1e-7)

    def test_same_body_lost_plane_and_manual_repair(self):
        d = self.d
        imported = d.create("imported", "Step", brep=packed_shape(Part.makeBox(8, 7, 6)))
        note = self.add("annotation_note", target="@" + imported, face="Top")
        self.assertAlmostEqual(dist(witnesses(d)[note][0], (4, 3.5, 6)), 0)
        d.revise(imported, brep=packed_shape(Part.makeSphere(6)))
        self.assertTrue(self.row(note)["errors"])
        d.commit(r.plan(d, "annotation_note", "Repair", note, target=self.target, face="Top"))
        self.assertAlmostEqual(dist(witnesses(d)[note][0], (15, 6, 6)), 0)
