"""Ordered open stations across independent curve owners, in work-part mm."""

from copy import deepcopy
import json
from math import pi, sqrt
from unittest import TestCase

import Part
from FreeCAD import Vector

from core.geometry_datums import edge_token
from core.model import Document
from modeling.curve import path_token
from modeling.curve.station_path import joined_token, members, pack_stations, station
from tests.selection_rules.test_sweep_regions import args, reopen


def line(p, q):
    return Part.makeLine(Vector(*p), Vector(*q))


def points(path):
    edges = path.OrderedEdges
    return [tuple(e.firstVertex(True).Point) for e in edges] + [tuple(edges[-1].lastVertex(True).Point)]


class StationPaths(TestCase):
    def setUp(self):
        self.shapes = {"foot": line((0, 0), (12, 0)), "leg": line((12, 6), (12, 0)),
                       "last": line((12, 6), (21, 6))}

    def test_direction_and_members_through_an_intermediate_owner(self):
        s = self.shapes
        owner, key, pool = joined_token(s, "foot", "last:Edge1", visible=["leg"],
                                        station_sources=("earlier",))
        self.assertEqual((owner, pool), ("foot", ("earlier", "leg", "last")))
        self.assertTrue(key.startswith("section-path/2:"))
        self.assertFalse(any(uid in key for uid in s))
        self.assertNotIn("Edge1", key)
        self.assertEqual(path_token.read(key)["row"]["rule"], "Chain")
        with self.assertRaises(ValueError):
            path_token.station(s[owner], key)
        expected = [(0, 0, 0), (12, 0, 0), (12, 6, 0), (21, 6, 0)]
        for shapes in (s, {k: v.reversed() for k, v in s.items()}):
            self.assertEqual(members(shapes, owner, key, station_sources=pool),
                             ("foot:Edge1", "leg:Edge1", "last:Edge1"))
            self.assertEqual(points(station(shapes, owner, key, station_sources=pool)), expected)
        a, k, extra = joined_token(s, "last", "foot", visible=["leg"], reverse=True)
        self.assertEqual(points(station(s, a, k, station_sources=extra)), expected[::-1])
        self.assertEqual(members(s, a, k, station_sources=extra),
                         ("last:Edge1", "leg:Edge1", "foot:Edge1"))
        self.assertEqual(tuple(s["leg"].firstVertex(True).Point), (12, 6, 0))

    def test_curve_is_exact_and_a_new_neighbor_is_not_a_parent(self):
        arc = Part.Arc(Vector(12, 0), Vector(15, 3), Vector(12, 6)).toShape()
        s = dict(self.shapes, leg=arc)
        uid, key, pool = joined_token(s, "foot", "last", visible=("leg",))
        s["unused"] = line((12, 0), (12, -7))
        path = station(s, uid, key, station_sources=pool)
        self.assertIsInstance(path.OrderedEdges[1].Curve, Part.Circle)
        self.assertAlmostEqual(path.Length, 21 + 3 * pi)
        with self.assertRaises(ValueError):
            station(self.shapes, uid, key, station_sources=pool)

    def test_mirrored_arc_cannot_substitute_for_the_same_length_guide(self):
        def arc(x):
            return Part.Arc(Vector(12, 0), Vector(x, 3), Vector(12, 6)).toShape()

        s = dict(self.shapes, leg=arc(15))
        a, key, extra = joined_token(s, "foot", "leg")
        for x in (15, 14.5):
            changed = dict(s, leg=arc(x).reversed())
            path = station(changed, a, key, station_sources=extra)
            self.assertAlmostEqual(path.Length, 12 + changed["leg"].Length)
        self.assertAlmostEqual(s["leg"].Length, arc(9).Length)
        with self.assertRaisesRegex(ValueError, "changed sides"):
            station(dict(s, leg=arc(9)), a, key, station_sources=extra)

    def test_whole_compound_reports_original_indices_after_sorting_and_reversal(self):
        a, b, c = self.shapes.values()
        for edges, expected in (([a, c, b], (1, 3, 2)), ([b, a, c], (3, 1, 2))):
            source = Part.makeCompound(edges)
            self.assertEqual(members({"p": source}, "p", ""),
                             tuple(f"p:Edge{i}" for i in expected))
            self.assertEqual([tuple(e.firstVertex(True).Point) for e in source.Edges],
                             [tuple(e.firstVertex(True).Point) for e in edges])

    def test_retracing_self_crossing_and_malformed_support_are_rejected(self):
        s = self.shapes
        with self.assertRaises(ValueError):
            joined_token(dict(s, leg=line((12, 0), (4, 0))), "foot", "leg")
        with self.assertRaises(ValueError):
            joined_token(dict(s, last=line((12, 6), (5, -5))), "foot", "last", visible=s)
        owner, key, extra = joined_token(s, "foot", "leg")
        prefix = path_token.JOINED_PREFIX
        record = json.loads(key[len(prefix):])
        for invalid in ({"single": 7}, {"point_mm": [3, 4, 5, 6]}, {"point_mm": [True, 0, 0]}):
            record["edges"][1][1] = json.dumps(invalid)
            with self.assertRaises(ValueError):
                station(s, owner, prefix + json.dumps(record), station_sources=extra)

    def test_no_arbitrary_branch_gap_bridge_closed_path_or_replacement(self):
        s = self.shapes
        fork = dict(s, branch=line((12, 0), (12, -6)))
        with self.assertRaisesRegex(ValueError, "Branch"):
            joined_token(fork, "foot", "last", visible=fork)
        for start, end in (("foot", "last"), ("foot", "foot"), ("leg", "missing"),
                           ("foot:Edge2", "leg"), ("foot", "leg:Edge2")):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                joined_token(s, start, end)
        with self.assertRaises(ValueError):
            joined_token(dict(s, leg=Part.makeBox(1, 2, 3)), "foot", "leg:Edge1")
        with self.assertRaises(ValueError):
            joined_token(dict(s, last=line((12, 6), (0, 0))), "foot", "last", visible=s)
        a, k, extra = joined_token(s, "foot", "leg")
        for shape in (line((12, 6), (12.01, 0)), line((12, 0), (12, -6)),
                      line((12, 0), (17, 0)), Part.makeBox(1, 1, 1)):
            with self.assertRaises(ValueError):
                station(dict(s, leg=shape), a, k, station_sources=extra)
        for sources in ([], ["missing"], [a], ["leg", "leg"], "leg", [None]):
            with self.assertRaises(ValueError):
                members(s, a, k, station_sources=sources)

    def test_ordered_membership_survives_sketch_reorder_and_rejects_a_shortcut(self):
        s = self.shapes
        # A newly available shortcut must not silently skip the middle leg.
        a, key, extra = joined_token(s, "foot", "last", visible=("leg",))
        changed = dict(s, last=line((12, 0), (21, 0)))
        with self.assertRaises(ValueError):
            station(changed, a, key, station_sources=extra)
        spare = line((50, 0), (60, 0))
        first = dict(s, leg=Part.makeCompound([spare, s["leg"]]))
        a, key, extra = joined_token(first, "foot", "last", visible=("leg",))
        changed = dict(s, leg=Part.makeCompound([s["leg"].reversed(), spare]))
        self.assertEqual(members(changed, a, key, station_sources=extra)[1], "leg:Edge1")
        for bad in (line((12, 0), (12, -1)), line((11, 3), (13, 3))):
            changed = dict(s, leg=Part.makeCompound([s["leg"], bad]))
            with self.assertRaises(ValueError):
                station(changed, a, key, station_sources=extra)

    def test_pack_shared_slots_after_remove_reorder_and_rail_origin(self):
        s = self.shapes
        a, low, pool = joined_token(s, "foot", "leg", station_sources=["retired"])
        b, high, pool = joined_token(s, "leg", "last", reverse=True, station_sources=pool)
        self.assertEqual(pool, ("retired", "leg", "last"))
        raw = dict(section_keys=[high], guide_keys=[low], sections=[b], guides=[a],
                   wrap_origin=a + ":" + low, station_sources=list(pool))
        previous = deepcopy(raw)
        packed = pack_stations(raw, pool)
        self.assertEqual(raw, previous)
        self.assertEqual(packed["station_sources"], ["last", "leg"])
        self.assertEqual(packed["wrap_origin"], a + ":" + packed["guide_keys"][0])
        self.assertEqual(pack_stations(packed, packed["station_sources"]), packed)
        self.assertEqual(members(s, b, packed["section_keys"][0], station_sources=packed["station_sources"]),
                         ("leg:Edge1", "last:Edge1"))
        self.assertEqual(pack_stations({"section_keys": [low]}, pool)["station_sources"], ["leg"])
        self.assertNotIn("station_sources", pack_stations({"station_sources": pool}, pool))
        with self.assertRaises(ValueError):
            pack_stations(raw, ["leg"])
        for malformed in (low[:-2], low.replace('"edges":[[0,', '"edges":[[false,'),
                          low.replace('"reverse":false', '"reverse":1')):
            with self.assertRaises(ValueError):
                path_token.read(malformed)

    def test_whole_single_v1_and_legacy_without_direction(self):
        s = {"p": Part.makePolygon([Vector(0, 0), Vector(12, 0), Vector(12, 6)])}
        single = edge_token(s["p"], "Edge2")
        self.assertEqual(members(s, "p", ""), ("p:Edge1", "p:Edge2"))
        self.assertEqual(members(s, "p", single), ("p:Edge2",))
        _, key = path_token.path_token(s, "p:Edge2", "Chain", end="p:Edge1", reverse=True)
        record = path_token.read(key)
        record.pop("seed_direction")
        old = path_token.PREFIX + json.dumps(record)
        for token in (key, old):
            self.assertEqual(members(s, "p", token), ("p:Edge2", "p:Edge1"))
            self.assertEqual(points(station(s, "p", token)), [(12, 6, 0), (12, 0, 0), (0, 0, 0)])
        self.assertEqual(pack_stations({"section_keys": [old]}, ()), {"section_keys": [old]})


def add_line(d, label, p, q):
    return d.create("curve_line", label, x=p[0], y=p[1], z=p[2], x2=q[0], y2=q[1], z2=q[2])


def inputs(op, a, g, **kw):
    fields = dict(section=a, guide=g) if op == "sweep" else dict(sections=[a], guides=[g])
    return dict(output="Sheet", keep_inputs=True, **fields, **kw)


class StationHistory(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def fixture(self, straight=False):
        d = self.d
        end = (18, 0) if straight else (12, 6)
        a = add_line(d, "Foot", (0, 0, 0), (12, 0, 0))
        b = add_line(d, "Leg", (*end, 0), (12, 0, 0))
        c = add_line(d, "Top", (0, 0, 20), (12, 0, 20))
        e = add_line(d, "Return", (*end, 20), (12, 0, 20))
        g = add_line(d, "Left", (0, 0, 0), (0, 0, 20))
        h = add_line(d, "Right", (*end, 0), (*end, 20))
        _, low, pool = joined_token(d.active.shapes, a, b)
        _, high, pool = joined_token(d.active.shapes, c, e, station_sources=pool)
        return a, b, c, e, g, h, low, high, pool

    def create(self, op, data, area):
        d = self.d
        before = d.state(), d.depth
        preview = d.plan_feature(op, "Test " + op, data)
        self.assertAlmostEqual(preview.model.parts[d.target].shapes[preview.uid].Area, area, places=5)
        self.assertEqual((d.state(), d.depth), before)
        uid = d.commit(preview)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertTrue(d.active.shapes[uid].isValid())
        self.assertAlmostEqual(d.active.shapes[uid].Area, area, places=5)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        self.assertAlmostEqual(d.active.shapes[uid].Area, area, places=5)
        return uid

    def test_both_sweeps_secondary_owner_edits_reopen_and_atomic_gap(self):
        a, b, _, _, g, _, low, _, pool = self.fixture()
        ids = []
        for op in ("sweep", "swept"):
            raw = inputs(op, a, g, section_keys=[low], placement="On guide", anchor="Start")
            ids.append(self.create(op, pack_stations(raw, pool), 360))
        d = reopen(self, self.d)
        for uid in ids:
            self.assertEqual(args(d, uid)["station_sources"], [b])
            self.assertEqual(set(d.active.parents[uid]), {a, b, g})
            self.assertEqual(args(d, uid)["section_keys"], [low])
            self.assertAlmostEqual(d.active.shapes[uid].Area, 360)
        before = d.state(), d.depth
        d.revise(b, y="7 mm")
        for uid in ids:
            self.assertAlmostEqual(d.active.shapes[uid].Area, 380)
        changed = d.state(), d.depth
        for proposal in (dict(x2="12.01 mm"), dict(y="-7 mm")):
            with self.assertRaises(ValueError):
                d.revise(b, **proposal)
            self.assertEqual((d.state(), d.depth), changed)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        d = reopen(self, d)
        for uid in ids:
            self.assertAlmostEqual(d.active.shapes[uid].Area, 380)

    def test_ruled_loft_row_move_and_reverse(self):
        a, b, c, e, _, _, low, high, pool = self.fixture()
        raw = dict(sections=[a, c], section_keys=[low, high], output="Sheet", keep_inputs=True,
                   section_match="Segments", ruled=True)
        uid = self.create("through_curves", pack_stations(raw, pool), 360)
        raw.update(sections=[c, a], section_keys=[high, low], section_reverse_rows=[1, 2])
        edited = pack_stations(raw, pool)
        self.d.revise(uid, **edited)
        d = reopen(self, self.d)
        self.assertEqual(set(d.active.parents[uid]), {a, b, c, e})
        self.assertEqual(args(d, uid)["station_sources"], [e, b])
        self.assertEqual(args(d, uid)["section_reverse_rows"], [1, 2])
        self.assertAlmostEqual(d.active.shapes[uid].Area, 360)
        for row, expected in enumerate(((c, e), (a, b))):
            data = args(d, uid)
            names = members(d.active.shapes, data["sections"][row], data["section_keys"][row],
                            station_sources=data["station_sources"])
            self.assertEqual(names, tuple(key + ":Edge1" for key in expected))

    def test_fitted_straight_mesh_reopen(self):
        a, b, c, e, g, h, low, high, pool = self.fixture(straight=True)
        raw = dict(sections=[a, c], section_keys=[low, high], guides=[g, h], output="Sheet",
                   keep_inputs=True, mesh_method="Fitted network", auto_orient=True)
        uid = self.create("curve_mesh", pack_stations(raw, pool), 360)
        d = reopen(self, self.d)
        self.assertEqual(set(d.active.parents[uid]), {a, b, c, e, g, h})
        self.assertAlmostEqual(d.active.shapes[uid].Area, 360, places=5)
        self.assertAlmostEqual(d.active.shapes[uid].optimalBoundingBox(False).XMax, 18, places=5)

    def test_reorder_two_joined_guides_and_repack_without_changing_the_mesh(self):
        a, b, c, e, g, h, low, high, pool = self.fixture(straight=True)
        d = self.d
        d.revise(g, z2=12)
        d.revise(h, z2=12)
        u = add_line(d, "Left end", (0, 0, 20), (0, 0, 12))
        v = add_line(d, "Right end", (18, 0, 20), (18, 0, 12))
        _, left, pool = joined_token(d.active.shapes, g, u, station_sources=pool)
        _, right, pool = joined_token(d.active.shapes, h, v, station_sources=pool)
        raw = dict(sections=[a, c], section_keys=[low, high], guides=[g, h], guide_keys=[left, right],
                   output="Sheet", keep_inputs=True, mesh_method="Fitted network", auto_orient=False)
        uid = self.create("curve_mesh", pack_stations(raw, pool), 360)
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(uid, station_sources=[b, e, v, u])
        self.assertEqual((d.state(), d.depth), before)
        raw.update(guides=[h, g], guide_keys=[right, left], section_reverse_rows=[1, 2])
        d.revise(uid, **pack_stations(raw, pool))
        d = reopen(self, d)
        data = args(d, uid)
        self.assertEqual(data["station_sources"], [b, e, v, u])
        self.assertEqual(set(d.active.parents[uid]), {a, b, c, e, g, h, u, v})
        self.assertAlmostEqual(d.active.shapes[uid].Area, 360, places=5)
        for i, (owner, other) in enumerate(((h, v), (g, u))):
            self.assertEqual(members(d.active.shapes, owner, data["guide_keys"][i],
                                     station_sources=data["station_sources"]),
                             (owner + ":Edge1", other + ":Edge1"))

    def test_replace_last_joined_row_with_a_whole_feature_drops_extra_parent(self):
        a, b, _, _, g, _, low, _, pool = self.fixture()
        d = self.d
        raw = inputs("swept", a, g, section_keys=[low])
        uid = self.create("swept", pack_stations(raw, pool), 360)
        before = d.state(), d.depth
        whole = pack_stations(inputs("swept", a, g), pool)
        edit = d.plan_feature("swept", "Whole foot", whole, uid)
        self.assertAlmostEqual(edit.model.parts[d.target].shapes[uid].Area, 240)
        self.assertEqual((d.state(), d.depth), before)
        d.commit(edit)
        self.assertEqual(set(d.active.parents[uid]), {a, g})
        self.assertNotIn("station_sources", args(d, uid))
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        self.assertIn(b, d.active.parents[uid])
        d.redo()
        d = reopen(self, d)
        self.assertNotIn("station_sources", args(d, uid))
        self.assertEqual(set(d.active.parents[uid]), {a, g})
        self.assertAlmostEqual(d.active.shapes[uid].Area, 240)

    def test_two_rows_share_a_sketch_but_not_the_same_edge(self):
        d = self.d
        a = add_line(d, "Foot", (-12, 0, 0), (0, 0, 0))
        c = add_line(d, "Top", (-12, 0, 20), (0, 0, 20))
        legs = [dict(type="line", x=6, y=z, x2=0, y2=z) for z in (0, 20)]
        b = d.create("sketch", "Both returns", plane="ABS.YZ", elements=legs)
        _, low, pool = joined_token(d.active.shapes, a, b + ":Edge1")
        _, high, pool = joined_token(d.active.shapes, c, b + ":Edge2", station_sources=pool)
        self.assertEqual(pool, (b,))
        raw = dict(sections=[a, c], section_keys=[low, high], output="Sheet", keep_inputs=True,
                   section_match="Segments", ruled=True)
        uid = self.create("through_curves", pack_stations(raw, pool), 360)
        d.revise(b, elements=legs[::-1])
        d = reopen(self, d)
        data = args(d, uid)
        self.assertEqual(data["station_sources"], [b])
        self.assertEqual(set(d.active.parents[uid]), {a, b, c})
        self.assertAlmostEqual(d.active.shapes[uid].Area, 360)
        for row, expected in enumerate(("Edge2", "Edge1")):
            names = members(d.active.shapes, data["sections"][row], data["section_keys"][row],
                            station_sources=data["station_sources"])
            self.assertEqual(names[-1], b + ":" + expected)

    def test_both_families_joined_and_reversal_changes_physical_start(self):
        d = self.d
        a = add_line(d, "Foot", (0, 0, 0), (12, 0, 0))
        b = add_line(d, "Leg", (12, 6, 0), (12, 0, 0))
        g = add_line(d, "Guide", (0, 0, 0), (0, 0, 12))
        h = add_line(d, "Guide end", (0, 0, 20), (0, 0, 12))
        _, low, pool = joined_token(d.active.shapes, a, b)
        _, guide, pool = joined_token(d.active.shapes, g, h, station_sources=pool)
        for op in ("sweep", "swept"):
            raw = inputs(op, a, g, section_keys=[low], guide_keys=[guide], placement="On guide",
                         anchor="Start", section_reverse_rows=[1])
            uid = self.create(op, pack_stations(raw, pool), 360)
            self.assertEqual(args(d, uid)["station_sources"], [b, h])
            self.assertEqual(set(d.active.parents[uid]), {a, b, g, h})
            box = d.active.shapes[uid].optimalBoundingBox(False)
            self.assertAlmostEqual(box.XMin, -12, places=5)
            self.assertAlmostEqual(box.YMin, -6, places=5)
            self.assertAlmostEqual(box.ZMax, 20, places=5)

    def test_joined_row_preserves_its_primary_sketch_origin(self):
        d = self.d
        a = d.create("sketch", "Offset foot", plane="ABS.XY",
                     elements=[dict(type="line", x=3, y=4, x2=15, y2=4)])
        b = add_line(d, "Leg", (15, 10, 0), (15, 4, 0))
        g = add_line(d, "Left", (0, 0, 0), (0, 0, 20))
        _, key, pool = joined_token(d.active.shapes, a, b)
        sheets = []
        for op in ("sweep", "swept"):
            raw = inputs(op, a, g, section_keys=[key], placement="On guide", anchor="Sketch origin")
            sheets.append(self.create(op, pack_stations(raw, pool), 360))
        d = reopen(self, d)
        for uid in sheets:
            box = d.active.shapes[uid].optimalBoundingBox(False)
            self.assertAlmostEqual(box.XMin, 3, places=5)
            self.assertAlmostEqual(box.YMin, 4, places=5)
            self.assertAlmostEqual(box.XMax, 15, places=5)
            self.assertAlmostEqual(box.YMax, 10, places=5)

    def test_guide_percentages_and_independent_row_reversal(self):
        d = self.d
        a = add_line(d, "Foot", (0, 0, 0), (12, 0, 0))
        g = add_line(d, "Guide", (0, 0, 0), (0, 0, 12))
        h = add_line(d, "End", (0, 0, 20), (0, 0, 12))
        _, key, pool = joined_token(d.active.shapes, g, h)
        ids = {}
        for op in ("sweep", "swept"):
            for reverse in (False, True):
                for flip in (False, True):
                    data = inputs(op, a, g, guide_keys=[key], path_start=0, path_end=25,
                                  placement="On guide", anchor="Start", reverse=reverse,
                                  guide_reverse_rows=[1] if flip else [])
                    uid = self.create(op, pack_stations(data, pool), 60)
                    ids[uid] = 15 if flip != reverse else 0
        d = reopen(self, d)
        for uid, z in ids.items():
            bounds = d.active.shapes[uid].optimalBoundingBox(False)
            self.assertAlmostEqual(bounds.ZMin, z, places=5)
            self.assertAlmostEqual(bounds.ZMax, z + 5, places=5)
            self.assertEqual(args(d, uid)["station_sources"], [h])

    def test_stale_or_duplicate_source_and_other_input_modes_are_atomic(self):
        a, b, c, _, g, _, low, _, _ = self.fixture()
        d = self.d
        before = d.state(), d.depth
        for op in ("sweep", "swept"):
            raw = inputs(op, a, g, section_keys=[low], station_sources=[b])
            duplicate = {"guide": b} if op == "sweep" else {"guides": [b]}
            bad = [dict(station_sources=x) for x in ([], [b, b], [b, c], [c], ["unknown"], [a])]
            bad.extend([duplicate, dict(section_keys=[low, low])])
            if op == "sweep":
                bad += [dict(sections=[c]), dict(guide_keys=[low], guide_edges=[[0, 0, 0]])]
            else:
                bad += [dict(sections=[a, b], section_keys=[low, ""])]
            for change in bad:
                with self.subTest(op=op, change=change), self.assertRaises(ValueError):
                    d.plan_feature(op, "Invalid", raw | change)
                self.assertEqual((d.state(), d.depth), before)
        legacy = inputs("sweep", a, g)
        legacy["sections"] = [b]
        self.create("sweep", legacy, 360)

    def test_start_anchor_keeps_side_after_reorder_and_second_reopen(self):
        d = self.d
        rows = [dict(type="line", x=0, y=0, x2=12, y2=0),
                dict(type="line", x=12, y=6, x2=12, y2=0)]
        a = d.create("sketch", "Elbow", plane="ABS.XY", elements=rows)
        g = add_line(d, "Left", (0, 0, 0), (0, 0, 20))
        _, key = path_token.path_token(d.active.shapes, a + ":Edge1", "Connected")
        ids = []
        for op in ("sweep", "swept"):
            raw = inputs(op, a, g, section_keys=[key], placement="On guide", anchor="Start")
            ids.append(self.create(op, raw, 360))
        d = reopen(self, d)
        d.revise(a, elements=rows[::-1])
        d = reopen(self, d)
        for uid in ids:
            sheet = d.active.shapes[uid]
            self.assertAlmostEqual(sheet.Area, 360)
            self.assertAlmostEqual(Part.Vertex(Vector(4, 0, 10)).distToShape(sheet)[0], 0)
            self.assertAlmostEqual(Part.Vertex(Vector(-4, -6, 10)).distToShape(sheet)[0], sqrt(52))
            self.assertEqual(args(d, uid)["section_keys"], [key])
