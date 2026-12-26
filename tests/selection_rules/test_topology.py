"""Physical expectations for one exact Work Part shape at a time."""

from dataclasses import FrozenInstanceError
from math import pi, radians, tan
import unittest

import Part
from FreeCAD import Vector

from core.geometry_datums import face_by_token
from core.picks import edges, midpoints
from core.selection_rules import resolve, SelectionResult


def subname(shape, item):
    kind = item.ShapeType
    objects = shape.Faces if kind == "Face" else shape.Edges
    return kind + str(next(i for i, other in enumerate(objects, 1) if other.isSame(item)))


def face(shape, token):
    return subname(shape, face_by_token(shape, token))


def edge_at(shape, xyz):
    hits = [e for e in shape.Edges if (e.CenterOfMass - Vector(*xyz)).Length < 1e-6]
    if len(hits) != 1:
        raise AssertionError(f"Fixture needs one edge near {xyz}")
    return subname(shape, hits[0])


class Faces(unittest.TestCase):
    def setUp(self):
        self.shape = Part.makeBox(30, 20, 10)
        self.top, self.bottom, self.right = (
            face(self.shape, token) for token in ("Top", "Bottom", "Right")
        )

    def test_one_ring_seed_inclusion_and_connected_component(self):
        s = self.shape
        for rule, count, area in [
            ("Faces", 1, 600), ("Adjacent only", 4, 1000),
            ("Adjacent faces", 5, 1600), ("Tangent faces", 1, 600),
            ("Connected faces", 6, 2200), ("All faces", 6, 2200),
        ]:
            with self.subTest(rule=rule):
                result = resolve(s, rule, () if rule == "All faces" else (self.top,))
                self.assertEqual(len(set(result.faces)), count)
                self.assertEqual(result.edges, ())
                self.assertAlmostEqual(sum(s.getElement(n).Area for n in result.faces), area)
                self.assertEqual(self.top in result.faces, rule != "Adjacent only")
        result = resolve(s, "Faces", [self.top, self.bottom])
        self.assertEqual(result, SelectionResult((self.top, self.bottom), ()))
        with self.assertRaises(FrozenInstanceError):
            result.faces = ()

    def test_region_seed_stops_exposed_edges_and_order(self):
        s = self.shape
        options = dict(stops=(self.top, self.bottom))
        names = resolve(s, "Region", (self.right,), **options).faces
        self.assertEqual(names[0], self.right)
        self.assertEqual(len(names), 4)
        self.assertTrue(set(names).isdisjoint(options["stops"]))
        exposed = resolve(s, "Region boundary", names)
        self.assertEqual(exposed, resolve(s, "Region boundary", (self.right,), **options))
        self.assertEqual(exposed, resolve(s, "Outer edges of faces", names))
        self.assertEqual(exposed.faces, ())
        self.assertEqual(len(exposed.edges), 8)
        self.assertAlmostEqual(sum(s.getElement(n).Length for n in exposed.edges), 200)
        self.assertEqual(len(resolve(s, "Face edges", names).edges), 12)
        order = (self.top, self.right, self.bottom)
        self.assertEqual(resolve(s, "Face chain", order).faces, order)
        with self.assertRaises(ValueError):
            resolve(s, "Face chain", (self.top, self.bottom))
        with self.assertRaises(ValueError):
            resolve(s, "Region boundary", resolve(s, "All faces", ()).faces)

    def test_tangent_stops_on_fillet(self):
        s = self.shape
        corner = s.makeFillet(2, [s.getElement(edge_at(s, (0, 10, 10)))])
        top, left = (face(corner, k) for k in ("Top", "Left"))
        smooth = resolve(corner, "Tangent faces", (top,), angle_rad=radians(0.1))
        self.assertEqual(len(smooth.faces), 3)
        limited = resolve(corner, "Tangent faces", (top,), stops=(left,))
        self.assertEqual(len(limited.faces), 2)
        self.assertNotIn(left, limited.faces)
        self.assertAlmostEqual(sum(corner.getElement(k).Area for k in limited.faces), 20 * (28 + pi))
        with self.assertRaisesRegex(ValueError, "boundary face"):
            resolve(corner, "Tangent faces", (top,), stops=(face(corner, "Bottom"),))

    def test_coincident_edges_in_separate_solids_never_connect(self):
        s = Part.makeCompound([self.shape, Part.makeBox(8, 20, 10, Vector(30, 0, 0))])
        seed = subname(s, face_by_token(self.shape, "Top"))
        self.assertEqual(len(resolve(s, "Connected faces", (seed,)).faces), 6)
        self.assertEqual(len(resolve(s, "Adjacent only", (seed,)).faces), 4)
        with self.assertRaisesRegex(ValueError, "boundary face"):
            resolve(s, "Region", (seed,), stops=("Face7",))
        with self.assertRaisesRegex(ValueError, "connected component"):
            resolve(s, "Connected faces", (seed, "Face7"))
        with self.assertRaisesRegex(ValueError, "connected component"):
            resolve(s, "Connected", ("Edge1", "Edge13"))
        for rule in ("Connected", "Body edges"):
            self.assertEqual(len(resolve(s, rule, ("Edge1",)).edges), 12)
        self.assertEqual(len(resolve(s, "Feature", ("Edge1",)).edges), 24)

    def test_inner_loops_and_shared_edge_removal(self):
        s = self.shape.cut(Part.makeCylinder(3, 10, Vector(5, 5, 0)))
        top, bore = face(s, "Top"), face(s, "Unique Cylinder")
        inner = subname(s, next(e for e in s.getElement(top).Edges if e.isClosed()))
        self.assertEqual(len(resolve(s, "Perimeter", (top,)).edges), 4)
        self.assertEqual(len(resolve(s, "Face edges", (top,)).edges), 5)
        self.assertEqual(resolve(s, "Loop", (inner,), face=top).edges, (inner,))
        for cross in (False, True):
            grown = resolve(s, "Adjacent only", (top,), cross_inner=cross)
            self.assertEqual(bore in grown.faces, cross)
        union = resolve(s, "Face edges", (top, bore))
        self.assertEqual(len(union.edges), 6)
        outer = resolve(s, "Outer edges of faces", (top, bore))
        self.assertEqual(len(outer.edges), 5)
        self.assertNotIn(inner, outer.edges)
        self.assertEqual(len(resolve(s, "Body edges", (inner,)).edges), 14)
        seam = subname(s, next(e for e in s.Edges if e.isSeam(s.getElement(bore))))
        with self.assertRaises(ValueError):
            resolve(s, "Connected", (seam,))

    def test_reject_invalid_stale_and_mixed_input(self):
        s = self.shape
        for rule, seeds, options in [
            ("Unknown", (), {}), ("Faces", (), {}), ("Faces", ("Face0",), {}),
            ("Faces", ("Edge1",), {}), ("Single", ("Face1",), {}),
            ("Single", ("Edge13",), {}), ("Faces", ("Face1", "Face1"), {}),
            ("Faces", ("Face1",), {"stops": ("Face2",)}),
            ("All faces", (self.top,), {}), ("Region", (self.top,), {}),
            ("Region", (self.top,), {"stops": (self.top,)}),
            ("Region", (self.top,), {"stops": ("Face9",)}),
            ("Tangent faces", (self.top,), {"angle_rad": float("nan")}),
            ("Tangent", ("Edge1",), {"angle_rad": -1}),
            ("Tangent", ("Edge1",), {"angle_rad": pi}),
            ("Connected", ("Edge1",), {"reverse": True}),
            ("Single", ("Edge1",), {"end": "Edge2"}),
            ("Single", ("Edge1",), {"face": self.top}),
            ("Perimeter", (self.top, self.bottom), {}),
        ]:
            with self.subTest(rule=rule, seeds=seeds, options=options), self.assertRaises(ValueError):
                resolve(s, rule, seeds, **options)
        for invalid in (Part.Shape(), None):
            with self.assertRaises(ValueError):
                resolve(invalid, "Faces", (self.top,))


class Edges(unittest.TestCase):
    def test_loop_support_branch_and_controlled_chain_between(self):
        s = Part.makeBox(30, 20, 10)
        top, bottom = face(s, "Top"), face(s, "Bottom")
        start = edge_at(s, (15, 0, 10))
        end = edge_at(s, (15, 20, 10))
        self.assertEqual(len(resolve(s, "Connected", (start,)).edges), 12)
        self.assertEqual(resolve(s, "Tangent", (start,)).edges, (start,))
        self.assertEqual(resolve(s, "Single", (start, end)).edges, (start, end))
        with self.assertRaisesRegex(ValueError, "supporting face"):
            resolve(s, "Loop", (start,))
        with self.assertRaisesRegex(ValueError, "branch"):
            resolve(s, "Chain", (start,), end=end)
        loop = resolve(s, "Loop", (start,), face=top).edges
        self.assertEqual(loop[0], start)
        self.assertEqual(len(loop), 4)
        self.assertEqual(set(loop), set(resolve(s, "Perimeter", (top,)).edges))
        self.assertEqual(resolve(s, "Loop", (start,), face=top, reverse=True).edges,
                         (start, *reversed(loop[1:])))
        forward = resolve(s, "Chain", (start,), face=top, end=end).edges
        reverse = resolve(s, "Chain", (start,), face=top, end=end, reverse=True).edges
        self.assertEqual(forward[::2], (start, end))
        self.assertEqual(reverse[::2], (start, end))
        self.assertNotEqual(forward[1], reverse[1])
        self.assertEqual(set(forward + reverse), set(loop))
        for opts in (dict(end=start), dict(face=bottom), dict(end="Edge88"),
                     dict(end=edge_at(s, (15, 20, 0)), face=top)):
            with self.assertRaises(ValueError):
                resolve(s, "Chain", (start,), **opts)

    def test_straight_joins_tolerance_and_open_chain(self):
        w = Part.makePolygon([Vector(), Vector(2, 0, 0), Vector(4, 0, 0),
                              Vector(5, tan(radians(2)), 0), Vector(6, 2, 0)])
        first = ("Edge1",)
        self.assertEqual(resolve(w, "Connected", first).edges, ("Edge1", "Edge2", "Edge3", "Edge4"))
        self.assertEqual(resolve(w, "Tangent", first).edges, ("Edge1", "Edge2"))
        self.assertEqual(resolve(w, "Tangent", first, angle_rad=radians(2.1)).edges,
                         ("Edge1", "Edge2", "Edge3"))
        self.assertEqual(resolve(w, "Tangent", first, end="Edge2").edges, ("Edge1", "Edge2"))
        self.assertEqual(resolve(w, "Chain", ("Edge2",), reverse=True).edges, ("Edge2", "Edge1"))
        with self.assertRaises(ValueError):
            resolve(w, "Loop", first)
        with self.assertRaises(ValueError):
            resolve(w, "Tangent", first, end="Edge3")
        with self.assertRaises(ValueError):
            resolve(w, "Chain", first, end="Edge3", reverse=True)

    def test_touching_but_unjoined_lines_do_not_chain(self):
        a = Part.makeLine(Vector(), Vector(3, 0, 0))
        b = Part.makeLine(Vector(3, 0, 0), Vector(8, 0, 0))
        loose = Part.makeCompound([a, b])
        joined = Part.Wire([a, b])
        for rule in ("Connected", "Tangent"):
            self.assertEqual(resolve(loose, rule, ("Edge1",)).edges, ("Edge1",))
            self.assertEqual(resolve(joined, rule, ("Edge1",)).edges, ("Edge1", "Edge2"))
            self.assertEqual(len(edges(loose, "Edge1", rule)), 1)
            self.assertEqual(len(edges(joined, "Edge1", rule)), 2)
        with self.assertRaisesRegex(ValueError, "unreachable"):
            resolve(loose, "Chain", ("Edge1",), end="Edge2")

    def test_compatibility_adapters_and_sheet_body(self):
        s = Part.makeBox(30, 20, 10)
        start = edge_at(s, (15, 0, 10))
        top = face(s, "Top")
        self.assertEqual(midpoints(s, start, "Single"), [(15, 0, 10)])
        self.assertTrue(edges(s, start)[0].isSame(s.getElement(start)))
        self.assertEqual(len(midpoints(s, start, "Loop", face=top)), 4)
        self.assertEqual(len(edges(s, top, "Perimeter")), 4)
        self.assertEqual(len(edges(s, start, "Feature")), 12)
        self.assertEqual(len(edges(s, start, "Connected")), 12)
        for key in ("Face1", "Edge0", "Edge999", "Edge1junk", "bogus"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                edges(s, key)
        sheet = s.getElement(top)
        self.assertEqual(len(resolve(sheet, "Body edges", ("Edge1",)).edges), 4)
        self.assertEqual(len(resolve(sheet, "Loop", ("Edge1",)).edges), 4)

    def test_tangent_branch_requires_direction_or_support(self):
        # At the box corner the two possible continuations are both 90 degrees.
        s = Part.makeBox(30, 20, 10)
        first = edge_at(s, (15, 0, 10))
        with self.assertRaisesRegex(ValueError, "branch"):
            resolve(s, "Tangent", (first,), angle_rad=pi/2)
        support = face(s, "Top")
        rim = resolve(s, "Tangent", (first,), face=support, angle_rad=pi/2)
        self.assertEqual(len(rim.edges), 4)
        self.assertEqual(set(rim.edges), set(resolve(s, "Perimeter", (support,)).edges))

    def test_rounded_box_tangent_ring_is_only_the_top_rim(self):
        s = Part.makeBox(30, 20, 10)
        rounded = s.makeFillet(3, [e for e in s.Edges if abs(e.Length - 10) < 1e-6])
        first = edge_at(rounded, (15, 0, 10))
        rim = resolve(rounded, "Tangent", (first,)).edges
        self.assertEqual(len(rim), 8)
        self.assertEqual(set(rim), set(resolve(rounded, "Perimeter", (face(rounded, "Top"),)).edges))
        self.assertAlmostEqual(sum(rounded.getElement(i).Length for i in rim), 76 + 6 * pi)
