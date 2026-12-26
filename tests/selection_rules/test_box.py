"""Exact 3D selection on disposable, placed OCCT geometry. No display required."""

from math import pi, sqrt
from unittest import TestCase

import Part
from FreeCAD import Vector

from assembly import actions
from core.frames import ABS, Frame
from core.model import Document
from core.selection_box import bounds, select_box
from tests.selection_rules.test_topology import edge_at, face


def entry(shape, frame=ABS, **metadata):
    return dict(shape=shape, frame=frame, **metadata)


def point(x, y, z):
    return Part.Vertex(Vector(x, y, z))


class BoxSelection(TestCase):
    def assertBounds(self, actual, low, high):
        self.assertIsInstance(actual, tuple)
        for corner, expected in zip(actual, (low, high), strict=True):
            self.assertIsInstance(corner, tuple)
            for value, target in zip(corner, expected, strict=True):
                self.assertIsInstance(value, float)
                self.assertAlmostEqual(value, target, places=6)

    def test_live_work_part_scene_preserves_shared_definition_and_history(self):
        d = Document()
        self.addCleanup(d.close)
        rotated = ABS.offset((100, 10, 0), (0, 0, pi/2))
        first = d.commit(actions.add_component(d, "Left", frame=rotated))
        d.make_work_part(first)
        shared = d.target
        uid = d.create("block", "Key", x=0, y=0, z=0, length=4, width=2, height=3)
        d.make_work_part("")
        second = d.commit(actions.add_component(d, "Right", shared, frame=Frame((100, 30, 0))))
        d.make_work_part(first)
        entries = {row["id"]: row for row in d.model.scene(d.work)}
        other = second + "@" + uid
        self.assertIs(entries[uid]["shape"], entries[other]["shape"])
        original = d.state(), d.work, d.revision, d.depth
        self.assertBounds(bounds(entries, [uid]), (0, 0, 0), (4, 2, 3))
        self.assertBounds(bounds(entries, [other]), (20, -4, 0), (22, 0, 3))
        self.assertEqual(select_box(entries, entries, (19, -3, 1), (21, -1, 2)), (other,))
        self.assertEqual((d.state(), d.work, d.revision, d.depth), original)

    def test_shared_shape_local_translation_and_distinct_rotated_occurrences(self):
        shape = Part.makeBox(4, 2, 3)
        shape.translate(Vector(1, 2, 3))
        left, right = "A@F1", "B/C@F1"
        entries = {
            left: entry(shape, Frame((20, 10, -2)).offset((0, 0, 0), (0, 0, pi/2)), path="A"),
            right: entry(shape, Frame((-10, 1, 8)), path="B/C"),
        }
        before = shape.exportBrepToString()
        self.assertBounds(bounds(entries, [left]), (16, 11, 1), (18, 15, 4))
        self.assertBounds(bounds(entries, [right]), (-9, 3, 11), (-5, 5, 14))
        self.assertBounds(bounds(entries, [right, left, right]), (-9, 3, 1), (18, 15, 14))
        ids = [right, left, left, right]
        box = ((16, 11, 1), (18, 15, 4))
        self.assertEqual(select_box(entries, ids, *box, crossing=False), (left,))
        self.assertEqual(select_box(entries, ids, *box, invert=True), (right,))
        self.assertEqual(select_box(entries, ids, *bounds(entries, ids)), (right, left))
        self.assertEqual(before, shape.exportBrepToString())
        self.assertIs(entries[left]["shape"], entries[right]["shape"])
        self.assertEqual(ids, [right, left, left, right])

    def test_subnames_are_local_even_after_occurrence_rotation(self):
        shape = Part.makeBox(30, 20, 10)
        top = "A@F3:" + face(shape, "Top")
        bottom = "A@F3:" + face(shape, "Bottom")
        rim = "A@F3:" + edge_at(shape, (15, 0, 10))
        frame = Frame((1, 2, 3)).offset((0, 0, 0), (pi/2, 0, 0))
        entries = {"A@F3": entry(shape, frame)}
        ids = ("A@F3", top, bottom, rim, top)
        self.assertBounds(bounds(entries, (top,)), (1, -8, 3), (31, -8, 23))
        self.assertBounds(bounds(entries, (rim,)), (1, -8, 3), (31, -8, 3))
        box = ((0, -8, 2), (32, -7, 24))
        self.assertEqual(select_box(entries, ids, *box, crossing=False), (top, rim))
        self.assertEqual(select_box(entries, ids, *box), ("A@F3", top, rim))
        self.assertEqual(select_box(entries, ids, (9, -9, 8), (10, -7, 9)), ("A@F3", top))
        self.assertEqual(select_box(entries, ids, (9, -7, 8), (10, -6, 9)), ("A@F3",))

    def test_tilted_circle_extrema_use_exact_geometry(self):
        ring = Part.makeCircle(5)
        ring.tessellate(2)
        orientation = ABS.offset((3, 4, -1), (pi/4, 0, pi/4))
        entries = {"ring": entry(ring, orientation)}
        # Extent of a tilted circle along axis i is r sqrt(1-normal[i]^2).
        spans = (5 * sqrt(3)/2, 5 * sqrt(3)/2, 5 / sqrt(2))
        low = tuple(a - s for a, s in zip(orientation.o, spans))
        high = tuple(a + s for a, s in zip(orientation.o, spans))
        self.assertBounds(bounds(entries, ["ring"]), low, high)
        self.assertEqual(select_box(entries, ("ring",), low, high, crossing=False), ("ring",))
        crop = (high[0] - 0.02, *high[1:])
        self.assertEqual(select_box(entries, ("ring",), low, crop, crossing=False), ())
        self.assertEqual(select_box(entries, ("ring",), low, crop), ("ring",))

    def test_order_deduplication_and_inversion_only_among_candidates(self):
        entries = {
            "out": entry(point(8, 0, 0)),
            "in": entry(Part.makeBox(1, 1, 1)),
            "cross": entry(Part.makeLine(Vector(-3, 0, 0), Vector(3, 0, 0))),
            "on": entry(point(-1, 1, 1)),
            "excluded": entry(point(0, 0, 0)),
        }
        ids = ["on", "cross", "on", "out", "in", "out"]
        box = (-1, -1, -1), (1, 1, 1)
        for crossing, invert, expected in [
            (True, False, ("on", "cross", "in")), (True, True, ("out",)),
            (False, False, ("on", "in")), (False, True, ("cross", "out")),
        ]:
            self.assertEqual(select_box(entries, iter(ids), *box, crossing=crossing, invert=invert),
                             expected)
        self.assertBounds(bounds(entries, ["on"]), (-1, 1, 1), (-1, 1, 1))
        self.assertEqual(select_box(entries, [], *box, invert=True), ())
        with self.assertRaises(ValueError):
            bounds(entries, [])

    def test_tube_hole_and_enclosed_box_in_material(self):
        tube = Part.makeCylinder(10, 12).cut(Part.makeCylinder(4, 12))
        disk = Part.makeCylinder(4, 12)
        entries = {"tube": entry(tube), "core": entry(disk)}
        ids = tuple(entries)
        self.assertEqual(select_box(entries, ids, (-1, -1, 1), (1, 1, 2)), ("core",))
        self.assertEqual(select_box(entries, ids, (5, 1, 1), (6, 2, 2)), ("tube",))
        self.assertEqual(select_box(entries, ids, (8, 8, 1), (9, 9, 2)), ())
        self.assertEqual(select_box(entries, ids, (3, -1, 1), (5, 1, 2)), ids)
        self.assertEqual(select_box(entries, ids, (3, -1, 1), (5, 1, 2), crossing=False), ())

    def test_trimmed_sheet_and_edge_intersections_without_endpoint_hits(self):
        outer = Part.Wire(Part.makeCircle(8))
        inner = Part.Wire(Part.makeCircle(4))
        sheet = Part.makeFace([outer, inner], "Part::FaceMakerBullseye")
        entries = {
            "sheet": entry(sheet),
            "arc": entry(Part.makeCircle(6)),
            "diagonal": entry(Part.makeLine(Vector(-9, -9, -9), Vector(9, 9, 9))),
        }
        ids = tuple(entries)
        self.assertEqual(select_box(entries, ids, (-1, -1, -1), (1, 1, 1)), ("diagonal",))
        self.assertEqual(select_box(entries, ids, (-1, 5.9, -1), (1, 6.1, 1)), ("sheet", "arc"))
        self.assertEqual(select_box(entries, ids, (-1, 7, -1), (1, 7.5, 1)), ("sheet",))
        self.assertEqual(select_box(entries, ids, (4, -5, 1), (5, -4, 2)), ())
        self.assertEqual(select_box(entries, ids, (-1, 5.9, -1), (1, 6.1, 1), crossing=False), ())

    def test_exact_tangency_counts_but_small_gap_does_not(self):
        entries = {
            "ball": entry(Part.makeSphere(5)),
            "ring": entry(Part.makeCircle(5)),
            "side": entry(Part.makeBox(1, 1, 1, Vector(4, -1, -1))),
        }
        ids = tuple(entries)
        self.assertEqual(select_box(entries, ids, (5, -1, -1), (6, 1, 1)), ids)
        self.assertEqual(select_box(entries, ids, (5.0001, -1, -1), (6, 1, 1)), ())
        self.assertEqual(select_box(entries, ids, (3, 4, -1), (4, 5, 1)), ("ball", "ring"))
        self.assertEqual(select_box(entries, ids, (3.001, 4, -1), (4, 5, 1)), ())

    def test_disconnected_components_and_empty_gap(self):
        entries = {
            "parts": entry(Part.makeCompound([Part.makeBox(5, 5, 5),
                                              Part.makeBox(5, 5, 5, Vector(10, 0, 0))])),
            "points": entry(Part.makeCompound([point(-2, 4, 4), point(12, 2, 2)])),
        }
        ids = tuple(entries)
        self.assertEqual(select_box(entries, ids, (6, 1, 1), (7, 2, 2)), ())
        self.assertEqual(select_box(entries, ids, (11, 1, 1), (13, 3, 3)), ids)
        self.assertEqual(select_box(entries, ids, (11, 1, 1), (13, 3, 3), crossing=False), ())

    def test_sheet_shell_does_not_inherit_solid_interior(self):
        solid = Part.makeBox(10, 10, 10)
        entries = {"shell": entry(solid.Shells[0]), "solid": entry(solid)}
        self.assertEqual(select_box(entries, entries, (1, 1, 1), (2, 2, 2)), ("solid",))
        self.assertEqual(select_box(entries, entries, (1, 1, -1), (2, 2, 1)), tuple(entries))

    def test_multiple_instances_stay_independent_across_box_moves(self):
        shared = Part.makeCylinder(3, 8)
        entries = {f"Row/{i}@F1": entry(shared, Frame((i * 10, 0, 0))) for i in range(100)}
        for i in (55, 0, 99):
            low, high = (i * 10 - 1, -1, 1), (i * 10 + 1, 1, 2)
            self.assertEqual(select_box(entries, entries, low, high), (f"Row/{i}@F1",))

    def test_new_placement_and_replaced_topology_between_queries(self):
        entries = {"part": entry(Part.makeBox(3, 3, 3))}
        ids = ["part", "part:Face6", "part:Edge12"]
        initial = bounds(entries, ids)
        self.assertEqual(select_box(entries, ids, *initial), tuple(ids))
        entries["part"]["frame"] = Frame((15, 0, 0))
        self.assertEqual(select_box(entries, ids, *initial), ())
        self.assertBounds(bounds(entries, ids), (15, 0, 0), (18, 3, 3))
        entries["part"]["shape"] = Part.makeCylinder(1, 2)
        for stale in ids[1:]:
            with self.subTest(stale=stale):
                with self.assertRaises(ValueError):
                    bounds(entries, ["part", stale])
                with self.assertRaises(ValueError):
                    select_box(entries, ["part", stale], *initial, invert=True)

    def test_zero_span_bounds_are_not_an_implicit_selection_volume(self):
        entries = {"pin": entry(point(2, -1, 3), Frame((9, 7, 5))),
                   "sheet": entry(Part.makePlane(7, 2))}
        self.assertEqual(bounds(entries, ["pin"]), ((11., 6., 8.), (11., 6., 8.)))
        self.assertBounds(bounds(entries, ["sheet"]), (0, 0, 0), (7, 2, 0))
        for uid in entries:
            with self.assertRaises(ValueError):
                select_box(entries, [uid], *bounds(entries, [uid]))
        for high in [(1, 1, 1e-7), (1, -1, 1), (1, 1, float("nan"))]:
            with self.assertRaises(ValueError):
                select_box(entries, [], (0, 0, 0), high)

    def test_invalid_bounds_options_and_stale_ids_fail_as_a_whole(self):
        shape = Part.makeBox(2, 2, 2)
        before = shape.exportBrepToString()
        entries = {
            "good": entry(shape), "missing": {}, "badframe": entry(shape, None),
            "null": entry(Part.Shape()), "old": entry(shape, id="replaced"),
            "mesh": entry(None), "proxy": entry(shape, approximate=True),
        }
        box = (-1, -1, -1), (3, 3, 3)
        for name in ["", None, 2, [], "none", "old", "badframe", "null", "mesh", "missing",
                     "proxy", "good:", "good:Edge0", "good:Edge13", "good:Face7", "good:Face01",
                     "good:Vertex1", "good:Face-1", "good:Edge1:Face1", "good:face1", "good:Face"]:
            with self.subTest(name=name):
                ids = ("good", "good:Face1", name)
                with self.assertRaises(ValueError):
                    bounds(entries, ids)
                with self.assertRaises(ValueError):
                    select_box(entries, ids, *box, invert=True)
        for bad in [(0, 0), (1, 2, 3, 4), (True, 1, 1), (float("nan"), 1, 1),
                    (0, float("inf"), 2), "123", None, (4, 0, 0), (0, 3, 0)]:
            with self.subTest(low=bad), self.assertRaises(ValueError):
                select_box(entries, ["good"], bad, box[1])
        for options in (dict(crossing=1), dict(invert="no")):
            with self.assertRaises(ValueError):
                select_box(entries, [], *box, **options)
        for candidates in (None, "good", 5):
            with self.assertRaises(ValueError):
                select_box(entries, candidates, *box)
        self.assertEqual(shape.exportBrepToString(), before)
