"""Independent measurements on exact synthetic plates and round stock."""

from math import dist, pi, sqrt
from pathlib import Path
import os
from uuid import uuid4

import Part
from FreeCAD import Vector

from core.model import Document
from tests.accept_modeling.checks import Trial
from verification.actions import undo_redo
from .test_kernel import cone, inside, plates


def reopen(case, doc, verify):
    path = Path(os.environ["FREECAD_USER_HOME"]) / (uuid4().hex + ".FCStd")
    try:
        doc.host.saveCopy(str(path))
        opened = Document.open(path)
        try:
            case.assertEqual(opened.state(), doc.state())
            verify(opened.active)
        finally:
            opened.close()
    finally:
        path.unlink(missing_ok=True)


class Geometry(Trial):
    def plate(self):
        self.b = self.d.create("block", "Plate", length=60, width=40, height=16)
        self.inputs = dict(target=self.b, plane=self.b + ".Top", x=20, y=12, diameter=6)

    def bore(self, **kw):
        return self.d.create("hole", "Bore", **(self.inputs | kw))

    def thread(self, **kw):
        return self.d.create("threaded_hole", "Tap", **(self.inputs | dict(
            fastener="M6", representation="Symbolic") | kw))

    def removed(self, uid):
        return 38400 - self.d.active.shapes[uid].Volume

    def test_recess_and_flat_bottom(self):
        self.plate()
        before = self.d.state()
        uid = self.bore(style="Countersink", head_diameter=12, relief=True,
                        relief_depth=2, through=False, depth=10, bottom="Flat")
        self.assertAlmostEqual(self.removed(uid), pi * (36 * 2 + 9 * 5) + cone(6, 3, 3), 5)
        self.assertEqual(self.d.active.anchors[uid + ".Axis"].o, (20, 12, 11))
        undo_redo(self.d, before)
        self.reject(self.d.revise, uid, relief_depth=7)
        self.reject(self.d.revise, uid, style="Simple")
        self.d.revise(uid, relief_depth=1)
        reopen(self, self.d, lambda m: self.assertEqual(m.anchors[uid + ".Axis"].o[2], 12))

    def test_independent_rim_angles(self):
        self.plate()
        uid = self.bore(style="Counterbore", head_diameter=12, head_depth=4,
                        independent_angles=True, start_chamfer=1, neck_chamfer=1, end_chamfer=1,
                        start_angle=30, back_angle=45, end_angle=60)
        expected = (cone(7, 6, sqrt(3)) + pi * 36 * (4 - sqrt(3))
                    + cone(4, 3, 1 + 1 / sqrt(3)) + pi * 9 * (11 - 1 / sqrt(3)))
        self.assertAlmostEqual(self.removed(uid), expected, 5)
        self.reject(self.d.revise, uid, back_angle=90)
        self.reject(self.d.revise, uid, start_angle=10)
        self.d.revise(uid, independent_angles=False)
        self.assertAlmostEqual(self.removed(uid), cone(7, 6, 1) + pi * 198 + cone(4, 3, 2), 5)

    def test_metric_tap_engagement_relief_and_pitch_link(self):
        self.plate()
        uid = self.thread(radial_engage="Custom", diameter=5.2, relief=True, relief_width=8,
                          relief_depth=2, half_angle=45, relief_chamfer=True, first_offset=1,
                          depth_from_thread=True, through=False, pitch_multiplier=2)
        expected = cone(5, 4, 1) + pi * 16 + cone(4, 2.6, 1.4) + pi * 2.6**2 * 8
        self.assertAlmostEqual(self.removed(uid), expected, 5)
        self.assertAlmostEqual(self.d.active.decorations[uid].BoundBox.ZMax, 12.6, 5)
        self.reject(self.d.revise, uid, relief_width=6)
        self.reject(self.d.revise, uid, first_offset=2.1)
        self.reject(self.d.revise, uid, start_chamfer=1)
        self.reject(self.d.revise, uid, diameter=6.1)
        for pct in (50, 60, 65, 70, 75, 80):
            self.d.revise(uid, radial_engage=f"{pct}%", relief=False, relief_chamfer=False)
            radius = 3 - 3 * sqrt(3) / 8 * pct / 100
            self.assertAlmostEqual(self.removed(uid), pi * radius**2 * 8, 5)
        reopen(self, self.d, lambda m: self.assertAlmostEqual(
            m.shapes[uid].Volume, 38400 - pi * radius**2 * 8, 5))

    def test_matching_series(self):
        top, mid, base = plates(self.d)
        uid = self.d.create("threaded_hole", "Set", target=top, targets=[mid, base],
                            series="Series", x=20, y=16, fastener="M6", match_clearance=True,
                            representation="Symbolic", series_fit="Fine")
        for size, fit, last in (("M6", 3.2, 2.5), ("M8", 4.2, 3.4)):
            if size != "M6":
                self.d.revise(uid, fastener=size)
            self.assertAlmostEqual(self.d.active.shapes[uid].Volume,
                                   62400 - pi * (fit**2 * 14 + last**2 * 12), 5)
        self.reject(self.d.revise, uid, fastener="Custom")

    def test_modeled_tap_retains_major_radius_after_customization(self):
        self.plate()
        uid = self.thread(radial_engage="Custom", diameter=5.2, representation="Modeled",
                          relief=True, relief_width=8, relief_depth=1, length=4, start=1,
                          hand="Left")
        pilot = pi * (16 + (16 - 1 - 1.4) * 2.6**2) + cone(4, 2.6, 1.4)
        self.assertGreater(self.removed(uid), pilot)
        self.assertLess(self.removed(uid), pilot + 4 * pi * (9 - 2.6**2))
        self.assertNotIn(uid, self.d.active.decorations)

        def gauge(model):
            shape = model.shapes[uid]
            self.assertTrue(shape.isValid())
            for r, count in ((2.8, 2), (3.01, 0)):
                ring = Part.makeCircle(r, Vector(20, 12, 10.713))
                self.assertEqual(len(shape.section(ring).Vertexes), count)

        gauge(self.d.active)
        reopen(self, self.d, gauge)

    def test_positive_standalone_tools(self):
        uid = self.d.create("hole", "Tools", hole_boolean="None", target="", through=False,
                            depth=8, centers=[[4, 4], [22, 4]], diameter=6,
                            style="Counterbore", head_depth=2, head_diameter=12)
        shape = self.d.active.shapes[uid]
        self.assertEqual(len(shape.Solids), 2)
        self.assertAlmostEqual(shape.Volume, 2 * pi * (36 * 2 + 9 * 6), 5)
        self.assertEqual(self.d.active.anchors[uid + ".Axis2"].o, (22, 4, -2))
        self.reject(self.d.revise, uid, through=True)
        self.reject(self.d.revise, uid, centers=[[4, 4], [12, 4]])
        reopen(self, self.d, lambda m: self.assertAlmostEqual(m.shapes[uid].Volume, shape.Volume, 5))

    def test_along_vector_projection_extension_and_reverse(self):
        self.plate()
        d = self.d
        axis = d.add("axis", "Direction", mode="direction", first="ABS.O", direction=(3, 0, -4))
        pt = d.add("point", "Above", xyz=(17, 12, 20))
        uid = self.bore(hole_direction="Along vector", direction=axis, position=pt)
        self.assertAlmostEqual(self.removed(uid), 9 * pi * 20, 4)
        a = d.active.anchors[uid + ".Axis"]
        self.assertLess(dist(a.o, (20, 12, 16)), 1e-6)
        self.assertLess(dist(a.z, (-0.6, 0, 0.8)), 1e-6)
        self.reject(d.revise, uid, direction="")
        self.reject(d.revise, uid, reverse=True)
        self.reject(d.revise, uid, project_point=False)
        d.revise(uid, extend_start=False)
        self.assertAlmostEqual(self.removed(uid), 9 * pi * 20 - 2 * 27 / 3 * 0.75, 4)
        d.revise(uid, extend_start=True, through=False, depth=9)
        self.assertAlmostEqual(self.removed(uid), 9 * pi * 9, 4)
        self.reject(d.revise, uid, depth=19)
        reopen(self, d, lambda m: self.assertAlmostEqual(m.shapes[uid].Volume, 38400 - 81 * pi, 4))

    def test_face_tolerance_ambiguity_and_rebuild(self):
        self.plate()
        pt = self.d.add("point", "Near", xyz=(20, 12, 16.05))
        args = dict(hole_direction="Normal to face", position=pt, project_point=False)
        self.reject(self.bore, **args)
        uid = self.bore(**args, tolerance=0.1)
        self.assertAlmostEqual(self.removed(uid), pi * 144, 5)
        self.assertIn("Ambiguous", self.reject(self.d.edit, pt, xyz=(0, 12, 16)))
        self.d.edit(pt, xyz=(60, 12, 8))
        self.assertAlmostEqual(self.removed(uid), pi * 9 * 60, 5)
        self.assertEqual(self.d.active.anchors[uid + ".Axis"].z, (1, 0, 0))

    def test_radial_round_stock(self):
        body = self.d.create("cylinder", "Round", diameter=40, height=30)
        p = self.d.add("point", "Rim", xyz=(0, 20, 15))
        uid = self.d.create("hole", "Radial", target=body, position=p, project_point=False,
                            hole_direction="Normal to face", diameter=6, through=False, depth=10)
        result = self.d.active.shapes[uid]
        self.assertTrue(result.isValid())
        self.assertTrue(inside(result, 0, 9.99, 15))
        self.assertFalse(inside(result, 0, 10.01, 15))
        self.assertLess(dist(self.d.active.anchors[uid + ".Axis"].z, (0, 1, 0)), 1e-7)
        self.d.revise(uid, through=True)
        self.assertFalse(inside(self.d.active.shapes[uid], 0, -19.9, 15))
