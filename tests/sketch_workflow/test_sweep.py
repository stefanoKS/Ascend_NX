"""Arc sweep is a directed angular constraint, including major arcs across zero."""

from copy import deepcopy
from math import pi

from tests.accept_sketch.checks import SketchCase, circle, dim, line, rule, solved
from verification.actions import roundtrip, undo_redo


def arc():
    return dict(type="arc", x=0, y=0, radius=10, start=10, end=-30)


class SweepDimensions(SketchCase):
    def test_legacy_arcs_and_named_clockwise_major_arc_rebuild(self):
        d = self.d
        older = self.sketch([arc()], dimensions=[dim("radius", 10, "1")])
        prior_record = deepcopy(d.design[d.target]["features"][0])
        d.parameter("Turn", "angle", "270 deg")
        uid = self.sketch([arc()], dimensions=[dim("sweep", "Turn", "1")])
        record = deepcopy(d.design[d.target]["features"][-1])

        def check(doc, degrees):
            self.assertEqual(doc.design[doc.target]["features"][0], prior_record)
            self.assertAlmostEqual(doc.active.shapes[older].Length, 10 * pi * 40 / 180)
            self.assertEqual(doc.design[doc.target]["features"][-1], record)
            result = solved(doc, uid)[0]
            self.assertAlmostEqual(result["end"] - result["start"], -degrees)
            self.assertAlmostEqual(doc.active.shapes[uid].Length, 10 * pi * degrees / 180)
            self.assertAlmostEqual(doc.active.sketches[uid]["measurements"]["D1"], degrees)

        check(d, 270)
        before = d.state()
        d.parameter("Turn", "angle", "60 deg")
        check(d, 60)
        undo_redo(d, before)
        roundtrip(d, lambda doc: check(doc, 60))

    def test_reject_incompatible_inputs_without_changes_and_measure_reference(self):
        uid = self.sketch([arc()], dimensions=[rule("sweep", "1", reference=True)])
        self.assertAlmostEqual(self.d.active.sketches[uid]["measurements"]["D1"], 40)
        for invalid in ("0", "360", "500 deg", "-20", "30 mm"):
            self.invalid(lambda: self.d.revise(uid, dimensions=[dim("sweep", invalid, "1")]))
        for bad in (line(0, 0, 5, 5), circle(1, 3, 10)):
            self.invalid(lambda: self.sketch([bad], dimensions=[dim("sweep", "30", "1")]))
        roundtrip(self.d)
