"""S017 intent, explicit repair bounds, independent sets and native replay."""

import os
from pathlib import Path
import unittest
from uuid import uuid4

from FreeCAD import Vector
import Part

from core.cad_values import bounds
from core.design import packed_shape
from core.geometry_datums import edge_token
from core.model import Document
from modeling.surface.thicken import diagnose
from modeling.surface.thicken_gashes import scan
from modeling.surface.thicken_selection import selection, token_for
from .test_thicken_options import add, body, plane


def rectangle(d, x=2, y=2, size=4):
    points = [Vector(x, y), Vector(x + size, y), Vector(x + size, y + size), Vector(x, y + size)]
    return [body(d, Part.makeLine(a, b)) for a, b in zip(points, points[1:] + points[:1])]


def folded():
    # Two coplanar patches, then a right-angle return. Leave the intermediate
    # edge intact to distinguish tangent from connected propagation.
    raw = Part.makeCompound([Part.makePlane(5, 10), Part.makePlane(5, 10, Vector(5, 0, 0)),
                             Part.makePlane(10, 5, Vector(10, 0, 0), Vector(1, 0, 0),
                                            Vector(0, 1, 0))])
    raw.sewShape(1e-7)
    return raw.Shells[0]


def reopen(case, document):
    path = Path(os.environ["FREECAD_USER_HOME"]) / f"thicken-{uuid4().hex}.FCStd"
    case.addCleanup(path.unlink, missing_ok=True)
    document.host.saveCopy(str(path))
    fresh = Document.open(path)
    case.addCleanup(fresh.close)
    return fresh


class Geometry(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def measure(self, uid, volume, count=1, doc=None):
        shape = (doc or self.d).active.shapes[uid]
        shape.check(True)
        self.assertTrue(shape.isValid())
        self.assertEqual(len(shape.Solids), count)
        self.assertAlmostEqual(shape.Volume, volume, 5)

    def reject(self, uid, **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **changes)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_tangent_connected_and_individual_override(self):
        shape = folded()
        self.assertEqual(len(shape.Faces), 3)
        uid = body(self.d, shape)
        shape = self.d.active.shapes[uid]
        seed = next(f"Face{i}" for i, f in enumerate(shape.Faces, 1) if bounds(f).XMax < 6)
        key = token_for(shape, seed)
        args = dict(target=uid, distance=1, face_keys=[key], face_rules=["Tangent faces"])
        wall = add(self.d, "thicken", **args)
        self.measure(wall, 100)
        self.d.revise(wall, face_rules=["Faces"])
        self.measure(wall, 50)
        self.d.revise(wall, face_rules=["Adjacent faces"])
        self.measure(wall, 100)
        self.d.revise(wall, face_rules=["Connected faces"])
        self.assertEqual(len(selection(self.d.active.outputs[wall]["args"],
                                      self.d.result.quantities, self.d.active.shapes)), 3)
        self.assertAlmostEqual(self.d.active.shapes[wall].Volume, 140, 5)
        self.d.revise(wall, face_rules=["Tangent faces"], pierce=[[0, key]])
        self.measure(wall, 50)
        self.reject(wall, face_rules=["Unknown"])
        self.reject(wall, angle="95 deg")
        self.assertEqual(scan(shape.Faces, .01), [])

    def test_connected_faces_regrow_on_block_edit(self):
        uid = add(self.d, "block", length=10, width=10, height=10)
        wall = add(self.d, "thicken", target=uid, distance=1, face_keys=["Top"],
                   face_rules=["Connected faces"])
        self.measure(wall, 728)
        self.assertIn(uid, self.d.active.outputs)
        self.d.revise(uid, length=12)
        self.measure(wall, 14*12*12 - 1200)
        self.d.revise(wall, pierce=[[0, "Bottom"]])
        self.measure(wall, 14*12*11 - 1200)
        self.reject(wall, face_rules=["Tangent faces"])

    def test_angle_cutoff_on_a_fifteen_degree_fold(self):
        hinge = Vector(5, 0, 0)
        leaf = Part.makePlane(5, 10, hinge)
        leaf.rotate(hinge, Vector(0, 1, 0), -15)
        shape = Part.makeCompound([Part.makePlane(5, 10), leaf])
        shape.sewShape(1e-7)
        uid = body(self.d, shape.Shells[0])
        shape = self.d.active.shapes[uid]
        seed = next(f"Face{i}" for i, f in enumerate(shape.Faces, 1) if bounds(f).XMax < 6)
        wall = add(self.d, "thicken", target=uid, distance=1, face_keys=[token_for(shape, seed)],
                   face_rules=["Tangent faces"], angle="14 deg")
        self.measure(wall, 50)
        self.d.revise(wall, angle="16 deg")
        self.assertGreater(self.d.active.shapes[wall].Volume, 90)
        self.assertEqual(len(selection(self.d.active.outputs[wall]["args"],
                                      self.d.result.quantities, self.d.active.shapes)), 2)
        self.d.undo()
        self.measure(wall, 50)

    def test_four_curve_pierce_and_variable_set_reopen(self):
        sheet = plane(self.d)
        curves = rectangle(self.d)
        self.d.parameter("Rise", "length", "4 mm")
        entries = [[i, ""] for i in range(4)]
        w = add(self.d, "thicken", target=sheet, distance=2, targets=curves,
                boundary_chains=[entries], pierce=[["boundary", 0]])
        self.measure(w, 168)
        self.assertEqual(set(self.d.active.parents[w]), {sheet, *curves})
        self.reject(w, boundary_chains=[entries[:3]])
        self.reject(w, boundary_chains=[entries + [entries[0]]])
        self.reject(w, boundary_chains=[entries + [[8, ""]]])
        self.reject(curves[0], brep=packed_shape(Part.makeLine(Vector(2, 2), Vector(6, 2, .1))))
        group = dict(faces=[["boundary", 0]], distance="Rise", second_offset=-1, reverse=True)
        self.d.revise(w, pierce=[], regions=[group])
        self.measure(w, 248)
        fresh = reopen(self, self.d)
        self.measure(w, 248, doc=fresh)
        fresh.parameter("Rise", "length", "5 mm")
        self.measure(w, 264, doc=fresh)
        fresh.undo()
        self.measure(w, 248, doc=fresh)

    def test_edge_loop_on_external_body_tracks_resize(self):
        sheet = plane(self.d)
        block = add(self.d, "block", x=2, y=2, z=-2, length=4, width=4, height=2)
        shape = self.d.active.shapes[block]
        edges = [[0, edge_token(shape, f"Edge{i}")] for i, e in enumerate(shape.Edges, 1)
                 if bounds(e).ZMin > -1e-6]
        self.assertEqual(len(edges), 4)
        wall = add(self.d, "thicken", target=sheet, distance=2, targets=[block],
                   boundary_chains=[edges], pierce=[["boundary", 0]])
        self.measure(wall, 168)
        self.d.revise(block, length=5)
        self.measure(wall, 160)
        self.assertIn(block, self.d.active.outputs)
        self.reject(block, height=3)

    def test_budget_and_source_immutability(self):
        a, b = plane(self.d), plane(self.d, 10.005)
        s = self.d.active.shapes
        gaps = scan([s[a].Faces[0], s[b].Faces[0]], .01)
        self.assertEqual(len(gaps), 1)
        self.assertAlmostEqual(gaps[0].gap, .005)
        self.assertFalse(gaps[0].reason)
        w = add(self.d, "thicken", target=a, tools=[b], distance=2, tolerance=.001, heal_gaps=True)
        self.measure(w, 400, 2)
        self.d.revise(w, extend_repair=True)
        self.measure(w, 400.1)
        self.assertAlmostEqual(bounds(s[b]).XMin, 10.005)
        self.assertAlmostEqual(bounds(s[a]).XMax, 10)
        self.reject(w, heal_gaps=False)
        self.d.revise(w, tolerance=.0004)
        self.measure(w, 400, 2)
        self.d.undo()
        fresh = reopen(self, self.d)
        self.measure(w, 400.1, doc=fresh)
        self.assertAlmostEqual(bounds(fresh.active.shapes[b]).XMin, 10.005)

    def test_unsafe_pair_rejected_and_diagnosed(self):
        a, b = plane(self.d), plane(self.d, 10.005, .002)
        args = dict(target=a, tools=[b], distance=2, tolerance=.001, heal_gaps=True)
        w = add(self.d, "thicken", **args)
        self.reject(w, extend_repair=True)
        errors = diagnose({**args, "extend_repair": True}, self.d.result.quantities, self.d.active.shapes)
        self.assertEqual({name for name, _ in errors}, {a+":Face1", b+":Face1"})
        self.assertTrue(all("planes" in reason for _, reason in errors))

    def test_shorter_seam_is_never_stretched_by_extended_repair(self):
        a = plane(self.d)
        b = body(self.d, Part.makePlane(10, 9.997, Vector(10.005, 0, 0)))
        with self.assertRaisesRegex(ValueError, "full lengths"):
            add(self.d, "thicken", target=a, tools=[b], distance=2, tolerance=.001,
                heal_gaps=True, extend_repair=True)

    def test_matching_circular_rims_detected_without_widening_curves(self):
        faces = [Part.makeCylinder(5, 10, Vector(0, 0, z)).Faces[0] for z in (0, 10.004)]
        gaps = scan(faces, .01)
        self.assertEqual(len(gaps), 1)
        self.assertAlmostEqual(gaps[0].gap, .004)
        self.assertIn("curved", gaps[0].reason)
        a, b = [body(self.d, f) for f in faces]
        uid = add(self.d, "thicken", target=a, tools=[b], distance=1, tolerance=.001,
                  heal_gaps=True)
        self.reject(uid, extend_repair=True)
        self.assertEqual(len(self.d.active.shapes[uid].Solids), 2)

    def test_tenfold_threshold_and_ambiguous_partner(self):
        a, b = plane(self.d), plane(self.d, 10.005)
        w = add(self.d, "thicken", target=a, tools=[b], distance=2, tolerance=.0005,
                heal_gaps=True, extend_repair=True)
        self.measure(w, 400.1)
        self.d.revise(w, tolerance=.00049)
        self.measure(w, 400, 2)
        c = plane(self.d, 10.007, .001)
        with self.assertRaisesRegex(ValueError, "Ambiguous gash"):
            add(self.d, "thicken", target=a, tools=[b, c], distance=2,
                tolerance=.001, heal_gaps=True, extend_repair=True)

    def test_failure_localization_excludes_sound_island(self):
        a = plane(self.d, 25)
        b = body(self.d, Part.makeCylinder(5, 10).Faces[0])
        args = dict(target=a, tools=[b], distance=-6)
        errors = diagnose(args, self.d.result.quantities, self.d.active.shapes)
        self.assertEqual([ref for ref, _ in errors], [b + ":Face1"])
