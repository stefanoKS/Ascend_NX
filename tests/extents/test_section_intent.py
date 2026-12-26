"""Exact section picks from mixed sketches, curves and boundary edges."""

from math import pi, sqrt
from unittest import TestCase

import Part
from FreeCAD import Vector

from core.model import Document
from modeling.curve.section_intent import resolve_intent, combine_intents
from modeling.limits import profile_source
from tests.selection_rules.test_sweep_regions import args, reopen


def line(a, b):
    return Part.makeLine(Vector(*a), Vector(*b))


def polyline(*points):
    return Part.makePolygon([Vector(*p) for p in points])


def box(x=0, width=5, height=3):
    return polyline((x, 0), (x + width, 0), (x + width, height), (x, height), (x, 0))


def sketch(d, name, *segments):
    return d.create("sketch", name, plane="ABS.XY", elements=[
        dict(type="line", x=x, y=y, x2=a, y2=b) for x, y, a, b in segments
    ])


class SectionRules(TestCase):
    def test_infer_feature_and_loop_different_islands(self):
        shapes = {"p": Part.makeCompound([box(), box(10, 2, 2)]), "s": Part.makePlane(4, 2)}
        for rule, seed, count in (
            ("Feature", "p", 8), ("Feature", "p:Edge1", 8), ("Infer", "p", 8),
            ("Infer", "p:Edge1", 8), ("Infer", "s:Edge1", 1),
            ("Connected", "p:Edge2", 4), ("Loop", "p:Edge6", 4),
            ("Sheet edges", "s:Edge2", 4), ("Perimeter", "s:Face1", 4),
        ):
            with self.subTest(rule=rule, seed=seed):
                choice = resolve_intent(shapes, seed, rule)
                replay = profile_source(choice.args, shapes)
                self.assertEqual(len(replay.Edges), count)
                self.assertEqual(len(choice.members), count)
                self.assertAlmostEqual(replay.Length, choice.shape.Length)
        with self.assertRaises(ValueError):
            resolve_intent(shapes, "s:Edge1", "Feature")
        with self.assertRaises(ValueError):
            resolve_intent({"b": Part.makeBox(3, 4, 5)}, "b:Edge1", "Loop")
        with self.assertRaises(ValueError):
            resolve_intent({"b": Part.makeBox(3, 4, 5)}, "b:Edge1", "Sheet edges")

    def test_bound_direction_and_scope(self):
        shapes = {"p": box(), "q": box(10)}
        forward = resolve_intent(shapes, "p:Edge2", "Chain", end="p:Edge3")
        backward = resolve_intent(shapes, "p:Edge2", "Connected", end="p:Edge3", reverse=True)
        self.assertEqual(forward.members, ("p:Edge2", "p:Edge3"))
        self.assertEqual(backward.members, ("p:Edge2", "p:Edge1", "p:Edge4", "p:Edge3"))
        self.assertAlmostEqual(forward.shape.Length, 8)
        self.assertAlmostEqual(backward.shape.Length, 16)
        with self.assertRaises(ValueError):
            resolve_intent(shapes, "p:Edge2", "Chain", end="q:Edge2", visible=["q"])
        with self.assertRaises(ValueError):
            resolve_intent(shapes, "p:Edge2", "Connected", end="p:Edge3",
                           pick=(5, 1, 0), stop_at_intersection=True)
        with self.assertRaises(ValueError):
            resolve_intent(shapes, "p:Edge2", "Chain")

    def test_loop_from_independent_sketch_lines_rejects_gaps_and_forks(self):
        edges = [line((0, 0), (5, 0)), line((5, 3), (5, 0)),
                 line((5, 3), (0, 3)), line((0, 3), (0, 0))]
        loose = line((9, 0), (10, 0))
        shapes = {"p": Part.makeCompound([*edges, loose])}
        loop = resolve_intent(shapes, "p:Edge1", "Loop")
        self.assertEqual(loop.members, ("p:Edge1", "p:Edge2", "p:Edge3", "p:Edge4"))
        self.assertAlmostEqual(profile_source(loop.args, shapes).Length, 16)
        reverse = resolve_intent(shapes, "p:Edge1", "Loop", reverse=True)
        self.assertEqual(reverse.members, ("p:Edge1", "p:Edge4", "p:Edge3", "p:Edge2"))
        for shape in (Part.makeCompound(edges[:-1]), polyline((0, 0), (5, 0), (5, 3)),
                      Part.makeCompound([*edges, line((5, 0), (8, 5))])):
            with self.assertRaises(ValueError):
                resolve_intent({"p": shape}, "p:Edge1", "Loop")

    def test_tangent_tolerance_and_nonassociative_false_connections(self):
        shapes = {"a": line((0, 0), (4, 0)), "b": line((8, 1), (4, 0)),
                  "c": line((8, 1), (8, 6)), "d": line((0, 0, 2), (4, 0, 2))}
        narrow = resolve_intent(shapes, "a", "Tangent", visible=shapes, tangent_angle=10)
        wide = resolve_intent(shapes, "a", "Tangent", visible=shapes, tangent_angle=15)
        self.assertEqual(narrow.members, ("a:Edge1",))
        self.assertEqual(wide.picks, (("a:Edge1", False), ("b:Edge1", True)))
        self.assertAlmostEqual(wide.shape.Length, 4 + sqrt(17))
        self.assertEqual(resolve_intent(shapes, "a", "Connected", visible=shapes,
                                        within_feature=True).members, narrow.members)
        self.assertEqual(len(resolve_intent(shapes, "a", "Connected", visible=shapes).members), 3)
        shapes["branch"] = line((4, 0), (8, -1))
        with self.assertRaisesRegex(ValueError, "[Bb]ranch"):
            resolve_intent(shapes, "a", "Tangent", visible=shapes, tangent_angle=15)
        for bad in (-1, 91, float("nan"), True):
            with self.subTest(angle=bad), self.assertRaises(ValueError):
                resolve_intent(shapes, "a", "Tangent", tangent_angle=bad)

    def test_true_intersections_trim_both_sides_ignore_projected_crossing(self):
        shapes = {"a": line((0, 0), (12, 0)), "b": line((3, -2), (3, 2)),
                  "c": line((8, 2), (8, -2)), "away": line((6, 2, 3), (6, -2, 3))}
        hit = resolve_intent(shapes, "a", "Connected", visible=shapes,
                             stop_at_intersection=True, pick=(6, 0, 0))
        self.assertAlmostEqual(hit.shape.Length, 5)
        self.assertEqual(set(hit.args["sections"]), {"b", "c"})
        self.assertAlmostEqual(profile_source(hit.args, shapes).Length, 5)
        shapes["c"] = line((9, 3), (9, -2))
        self.assertAlmostEqual(profile_source(hit.args, shapes).Length, 6)
        shapes["c"] = line((9, 3, 1), (9, -2, 1))
        with self.assertRaises(ValueError):
            profile_source(hit.args, shapes)
        with self.assertRaises(ValueError):
            resolve_intent(shapes, "a", "Connected", visible=shapes,
                           stop_at_intersection=True, pick=(3, 0, 0))

    def test_stop_on_circle_keeps_exact_trim_across_seam(self):
        shapes = {"a": Part.makeCircle(4), "b": line((0, -6), (0, 6))}
        for x in (4, -4):
            with self.subTest(x=x):
                hit = resolve_intent(shapes, "a", "Connected", stop_at_intersection=True,
                                     visible=shapes, pick=(x, 0, 0))
                result = profile_source(hit.args, shapes)
                self.assertAlmostEqual(result.Length, 4 * pi)
                self.assertTrue(all(isinstance(e.Curve, Part.Circle) for e in result.Edges))
                self.assertAlmostEqual(result.BoundBox.XMax, max(x, 0), places=5)

    def test_two_intersections_on_one_cutter_must_keep_both_sides(self):
        shapes = {"rail": line((0, 0), (12, 0)),
                  "cuts": Part.makeCompound([line((3, -3), (3, 3)), line((9, -3), (9, 3))])}
        pick = resolve_intent(shapes, "rail", "Connected", visible=shapes, pick=(5, 0, 0),
                              stop_at_intersection=True)
        self.assertAlmostEqual(pick.shape.Length, 6)
        shapes["cuts"] = line((3, -3), (3, 3))
        with self.assertRaisesRegex(ValueError, "intersection boundary"):
            profile_source(pick.args, shapes)

    def test_stop_rejects_substitution_even_when_cutter_count_and_owner_match(self):
        def cutters(*positions):
            return Part.makeCompound([line((x, -2), (x, 2)) for x in positions])

        shapes = {"rail": line((0, 0), (12, 0)), "cuts": cutters(3, 8, 10)}
        pick = resolve_intent(shapes, "rail", "Tangent", visible=shapes, pick=(5, 0, 0),
                              reverse=True, stop_at_intersection=True)
        shapes["cuts"] = cutters(10, 8, 3, 11)
        self.assertAlmostEqual(profile_source(pick.args, shapes).Length, 5)
        for positions in ((3, 10, 11), (3, 7, 8, 10), (2, 8, 10), (3, 8, 4)):
            with self.subTest(positions=positions), self.assertRaisesRegex(ValueError, "intersection boundary"):
                shapes["cuts"] = cutters(*positions)
                profile_source(pick.args, shapes)
        # Multi-edge sources in older records cannot prove which cutter was picked.
        del pick.args["section_intents"][0]["stop_edges"]
        with self.assertRaisesRegex(ValueError, "intersection boundary"):
            profile_source(pick.args, shapes)

    def test_a_spline_crossing_cannot_swap_for_an_equal_length_interval(self):
        # This one Bezier crosses the rail at 2.4, 6 and 9.6 mm.
        def wave(dx):
            curve = Part.BezierCurve()
            curve.setPoles([Vector(dx + k * 4, y, 0) for k, y in enumerate((-8, 14, -14, 8))])
            return curve.toShape()

        shapes = {"rail": line((0, 0), (12, 0)), "wave": wave(0)}
        pick = resolve_intent(shapes, "rail", "Connected", visible=shapes,
                              stop_at_intersection=True, pick=(5, 0, 0))
        for shift in (0, 0.4):
            span = profile_source(pick.args, dict(shapes, wave=wave(shift)))
            self.assertAlmostEqual(span.Length, 3.6)
            self.assertAlmostEqual(span.BoundBox.XMin, 2.4 + shift)
            self.assertAlmostEqual(span.BoundBox.XMax, 6 + shift)
        # The next interval now contains the pick at X=5. Its length is also 3.6.
        with self.assertRaisesRegex(ValueError, "intersection boundary"):
            profile_source(pick.args, dict(shapes, wave=wave(-2)))

    def test_boundary_witnesses_survive_batch_remap_and_reject_invalid_references(self):
        shapes = {"rail": line((0, 0), (12, 0)), "cuts": line((8, -2), (8, 2)),
                  "other": line((0, 5), (12, 5))}
        pick = resolve_intent(shapes, "rail", "Connected", visible=shapes, pick=(5, 0, 0),
                              stop_at_intersection=True)
        combined = combine_intents([resolve_intent(shapes, "other", "Single").args, pick.args])
        self.assertAlmostEqual(profile_source(combined, shapes).Length, 20)
        row = combined["section_intents"][1]
        ref = row["stop_edges"][1][0][1]
        for bad in ([], None, [[], []], [[], [True]], [[], [[2, "bad", 0, 1]]],
                    [[], [[True, ref, 0, 1]]], [[], [[1, "bad", 0, 1]]],
                    [[], [[1, ref, 0, True]]], [[], [[1, ref, 1, 1]]]):
            row["stop_edges"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                profile_source(combined, shapes)
        del row["stop_edges"]
        # The parent may have lost a second cutter since the pick was made.
        with self.assertRaisesRegex(ValueError, "intersection boundary"):
            profile_source(combined, shapes)

    def test_same_sketch_midpoint_crossing_and_missing_return_portion(self):
        shape = Part.makeCompound([line((0, 0), (12, 0)), line((6, -3), (6, 3))])
        pick = resolve_intent({"p": shape}, "p:Edge1", "Connected", pick=(8, 0, 0),
                              stop_at_intersection=True)
        self.assertAlmostEqual(pick.shape.Length, 6)
        interrupted = {"p": box(), "other": line((2, 2), (2, 5))}
        with self.assertRaisesRegex(ValueError, "both ends"):
            resolve_intent(interrupted, "p:Edge1", "Connected", visible=interrupted,
                           stop_at_intersection=True, pick=(1, 0, 0))

    def test_multiple_sources_validate_and_preserve_extra_features(self):
        shapes = {"a": box(), "b": box(8), "c": box(15)}
        one = resolve_intent(shapes, "a:Edge1", "Loop")
        two = resolve_intent(shapes, "b:Edge3", "Loop")
        data = combine_intents([one.args, two.args], extras=["c"])
        self.assertAlmostEqual(profile_source(data, shapes).Length, 48)
        for malformed in (
            dict(section_intents=[{}]), dict(section_keys=["unexpected"]),
            dict(sections=["c"]), dict(section_intents=[{"rule": "Feature", "owners": [True]}]),
            dict(section_intents=[{"rule": "Feature", "owners": [-1]}]),
        ):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                profile_source({**data, **malformed}, shapes)


class History(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_mixed_loop_from_reversed_edges_native_undo_edit(self):
        d = self.d
        a = sketch(d, "Bottom", (0, 0, 6, 0))
        b = sketch(d, "Returns", (6, 4, 6, 0), (6, 4, 0, 4), (0, 4, 0, 0),
                   (12, 0, 18, 0))
        choice = resolve_intent(d.active.shapes, a, "Connected", visible=[a, b])
        self.assertEqual(len(choice.members), 4)
        before = d.state(), d.depth
        p = d.plan_feature("extrude", "Joined", dict(**choice.args, end=3))
        self.assertAlmostEqual(p.model.parts[d.target].shapes[p.uid].Volume, 72)
        self.assertEqual(before, (d.state(), d.depth))
        uid = d.commit(p)
        self.assertEqual(set(d.active.parents[uid]), {a, b})
        d.undo()
        self.assertEqual(before, (d.state(), d.depth))
        d.redo()
        d = reopen(self, d)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 72)
        self.assertEqual(args(d, uid)["section_intents"], choice.args["section_intents"])
        rows = [dict(row) for row in args(d, b)["elements"]]
        rows[0]["y"] = rows[1]["y"] = rows[1]["y2"] = rows[2]["y"] = 5
        d.revise(b, elements=rows)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 90)
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(b, elements=rows[1:])
        self.assertEqual(before, (d.state(), d.depth))
        d.undo()
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 72)

    def test_trimmed_sheet_rebuilds_with_cutter_and_rejects_missing_stop(self):
        d = self.d
        a = sketch(d, "Rail", (0, 0, 10, 0))
        b = sketch(d, "Stop", (4, -2, 4, 2))
        result = resolve_intent(d.active.shapes, a, "Connected", visible=[a, b],
                                pick=(1, 0, 0), stop_at_intersection=True)
        uid = d.create("extrude", "Trimmed sheet", output="Sheet", end=2, **result.args)
        d = reopen(self, d)
        self.assertAlmostEqual(d.active.shapes[uid].Area, 8)
        self.assertEqual(set(d.active.parents[uid]), {a, b})
        d.revise(b, plane_dx=2)
        self.assertAlmostEqual(d.active.shapes[uid].Area, 12)
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(b, plane_dz=1)
        self.assertEqual(before, (d.state(), d.depth))

    def test_stop_rejects_deleted_sketch_segment_on_native_reopen(self):
        d = self.d
        a = sketch(d, "Rail", (0, 0, 12, 0))
        b = sketch(d, "Cuts", (3, -2, 3, 2), (8, -2, 8, 2), (10, -2, 10, 2))
        choice = resolve_intent(d.active.shapes, a, "Connected", visible=(a, b),
                                pick=(5, 0, 0), stop_at_intersection=True)
        uid = d.create("extrude", "Five by two", output="Sheet", end=2, **choice.args)
        d = reopen(self, d)
        self.assertAlmostEqual(d.active.shapes[uid].Area, 10)

        def cutters(*xs):
            return [dict(type="line", x=x, y=-2, x2=x, y2=2) for x in xs]

        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "intersection boundary"):
            d.revise(b, elements=cutters(3, 10))
        self.assertEqual(before, (d.state(), d.depth))
        self.assertAlmostEqual(d.active.shapes[uid].Area, 10)
        d.revise(b, elements=cutters(8, 3))
        self.assertAlmostEqual(d.active.shapes[uid].Area, 10)
        d.undo()
        self.assertEqual(d.state(), before[0])

    def test_group_subset_revolves_without_unrelated_curves(self):
        d = self.d
        a = sketch(d, "Bottom", (2, 0, 6, 0))
        b = sketch(d, "Sides", (6, 0, 6, 2), (6, 2, 2, 2), (2, 2, 2, 0))
        result = resolve_intent(d.active.shapes, a, "Group", group=(a, b))
        uid = d.create("revolve", "Sleeve", axis="ABS.Y", end=180, **result.args)
        d = reopen(self, d)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 32 * pi)

    def test_selected_rectangular_sides_follow_translation_and_size_change(self):
        d = self.d
        item = dict(type="rectangle", x=0, y=0, width=10, height=4)
        owner = d.create("sketch", "Frame", plane="ABS.XY", elements=[item])
        pick = resolve_intent(d.active.shapes, owner + ":Edge1", "Chain", end=owner + ":Edge2")
        uid = d.create("extrude", "Adjacent walls", output="Sheet", end=3, **pick.args)
        d = reopen(self, d)
        self.assertAlmostEqual(d.active.shapes[uid].Area, 42)
        d.revise(owner, plane_dx=40, plane_dy=8, elements=[dict(item, width=16)])
        self.assertAlmostEqual(d.active.shapes[uid].Area, 60)
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.XMin, 40)
        with self.assertRaises(ValueError):
            d.revise(owner, elements=[dict(type="circle", diameter=4)])
        self.assertAlmostEqual(d.active.shapes[uid].Area, 60)
