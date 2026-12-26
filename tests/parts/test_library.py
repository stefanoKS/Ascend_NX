"""Check true geometry, member identity, role reuse, placements and exchange."""

from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions
from assembly.components import insert
from assembly.components.parts_library import FAMILIES, preset, table
from assembly.components.parts_placement import anchor, locate, place, substitute
from core.frames import Frame
from core.model import Document


def body(doc, pid):
    state = doc.model.parts[pid]
    (key,) = state.outputs
    return state.shapes[key]


class PartsTests(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def add(self, kind="hex_bolt", **kwargs):
        return self.d.commit(place(self.d, kind=kind, forms=preset(kind), **kwargs))

    def test_each_family_is_one_analytic_solid_with_editable_history(self):
        d = self.d
        expected = dict(
            hex_bolt=pi * 9 * 24 + sqrt(3) * 11**2 / 2 * 4,
            hex_nut=(sqrt(3) * 11**2 / 2 - pi * 3.1**2) * 5,
            washer=pi * (13**2 - 6.5**2) / 4 * 1.5,
            round=pi * 6**2 * 80,
            rectangular=80 * 40 * 10,
            box_proxy=40 * 30 * 20,
            round_proxy=pi * 10**2 * 40,
            sphere_proxy=4 / 3 * pi * 12**3,
        )
        for kind in FAMILIES:
            with self.subTest(kind=kind):
                cid = self.add(kind)
                pid = d.model.owners[cid]
                shape = body(d, pid)
                self.assertTrue(shape.isValid())
                self.assertEqual(len(shape.Solids), 1)
                self.assertAlmostEqual(shape.Volume, expected[kind], delta=1e-5)
                self.assertTrue(all(f["op"] != "imported" for f in d.design[pid]["features"]))
                if kind == "hex_bolt":
                    self.assertAlmostEqual(shape.BoundBox.ZMin, -24)
                    self.assertAlmostEqual(shape.BoundBox.ZMax, 4)

    def test_t007_physical_sizes_share_one_definition_in_inch_document(self):
        d = Document("in")
        self.addCleanup(d.close)
        a = d.commit(place(d, kind="round", forms=dict(length=1, diameter="0.5 in")))
        b = d.commit(
            place(
                d,
                kind="round",
                forms=dict(length="25.4 mm", diameter="12.7 mm"),
                frame=locate(d, offsets=(3, 0, 0)),
            )
        )
        self.assertEqual(d.model.owners[a], d.model.owners[b])
        self.assertAlmostEqual(d.active.poses[b].o[0], 76.2)
        self.assertAlmostEqual(body(d, d.model.owners[a]).BoundBox.ZLength, 25.4)

    def test_a033_edit_table_keeps_mating_roles_valid_and_is_atomic(self):
        d = self.d
        first = self.add(quantity=2)
        bolt = d.model.owners[first]
        roles = d.design[bolt]["family"]["roles"]
        ref = roles["shank"] + ".Axis"
        d.commit(actions.constrain(d, "Coaxial", first, local=ref, remote="ABS.Z"))
        before = d.state()
        second = ("", "Short", preset("hex_bolt", 0))
        row = (bolt, "Long", dict(preset("hex_bolt"), length="2 in"))
        change = table(d, "hex_bolt", [row, second])
        self.assertEqual(d.state(), before)
        d.commit(change)
        self.assertEqual(len(d.model.uses(bolt)), 2)
        self.assertEqual(d.design[bolt]["family"]["roles"], roles)
        self.assertIn(ref, d.model.parts[bolt].frames)
        self.assertAlmostEqual(body(d, bolt).BoundBox.ZMin, -50.8)
        short = next(k for k, p in d.design.items() if p["name"] == "Short")
        self.assertAlmostEqual(body(d, short).BoundBox.ZMin, -16)
        d.undo()
        self.assertEqual(d.state(), before)
        d.redo()
        next_id = d.commit(place(d, definition=short))
        self.assertEqual(d.model.owners[next_id], short)

    def test_controlled_inputs_and_invalid_second_row_never_change_the_graph(self):
        d = self.d
        self.add()
        old = d.state(), d.depth
        for kind, key, bad in [
            ("hex_bolt", "diameter", 11),
            ("hex_nut", "bore", 11),
            ("washer", "bore", 13),
            ("round", "diameter", 0),
            ("rectangular", "length", "9 deg"),
        ]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                table(d, kind, [("", "New", preset(kind)), ("", "Bad", {**preset(kind), key: bad})])
        for layout in [
            dict(quantity=2, pitch=0),
            dict(quantity=1.5),
            dict(quantity="3 mm"),
            dict(axis="R"),
            dict(quantity=0),
        ]:
            with self.assertRaises(ValueError):
                self.add(**layout)
        self.assertEqual(old, (d.state(), d.depth))

    def test_a033_conflicting_mate_blocks_the_entire_resize(self):
        d = self.d
        cid = self.add("round", fixed=True)
        pid = d.model.owners[cid]
        reference = d.design[pid]["family"]["roles"]["stock"] + ".Top"
        d.commit(
            actions.constrain(d, "Distance", cid, local=reference, remote="ABS.XY", distance=80)
        )
        old = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "conflict"):
            table(
                d,
                "round",
                [("", "Extra bar", preset("round", 0)), (pid, "Long bar", preset("round", 2))],
            )
        self.assertEqual((d.state(), d.depth), old)

    def test_nested_work_context_world_rim_and_repeated_occurrences(self):
        d = self.d
        base = self.add("round", frame=Frame((25, 36, 17)))
        pid = d.model.owners[base]
        fid = d.design[pid]["family"]["roles"]["stock"]
        shape = body(d, pid)
        rim = next(i for i, edge in enumerate(shape.Edges, 1) if edge.BoundBox.ZMin > 79)
        curved = next(i for i, face in enumerate(shape.Faces, 1) if face.BoundBox.ZLength > 79)
        with self.assertRaisesRegex(ValueError, "flat face"):
            anchor(d, f"{base}@{fid}:Face{curved}")
        frame = locate(d, offsets=(7, 9, 15), angles=(20, 50, 60))
        first = d.commit(actions.add_component(d, "First", frame=frame))
        second = d.commit(
            actions.add_component(d, "Second", d.model.owners[first], frame=Frame((80, 0, 0)))
        )
        d.make_work_part(first)
        frame = locate(d, f"{base}@{fid}:Edge{rim}", flip=True)
        placed = self.add("washer", frame=frame)
        global_frame = d.model.world[first + "/" + placed]
        for a, b in zip(global_frame.o, (25, 36, 97)):
            self.assertAlmostEqual(a, b)
        self.assertIn(second + "/" + placed, d.model.world)
        self.assertEqual(d.work, first)
        self.assertEqual(len(d.model.uses(d.model.owners[first + "/" + placed])), 2)

    def test_manual_edit_and_ambiguous_duplicates_are_never_overwritten(self):
        d = self.d
        first = self.add("round", quantity=2)
        pid = d.model.owners[first]
        d.commit(actions.make_unique(d, first, "Custom"))
        with self.assertRaisesRegex(ValueError, "Multiple members"):
            self.add("round")
        graph = d.design
        graph[pid]["features"][0]["args"]["height"] = "1 in"
        d.commit(d.plan_design(graph))
        with self.assertRaisesRegex(ValueError, "edited separately"):
            table(d, "round", [(pid, "Revised", preset("round", 0))])
        again = self.add("round")
        self.assertNotEqual(d.model.owners[again], pid)
        self.assertAlmostEqual(body(d, pid).BoundBox.ZLength, 25.4)

    def test_a028_a029_proxy_and_selection_keep_local_pose(self):
        d = self.d
        frame = locate(d, "ABS.YZ", (7, 8, 9), (0, 0, 30))
        cid = self.add("box_proxy", frame=frame, fixed=True)
        finished = self.add("round")
        proxy = d.model.owners[cid]
        feature = d.design[proxy]["features"][0]["id"]
        shape = body(d, proxy)
        top = next(i for i, f in enumerate(shape.Faces, 1) if f.normalAt(0, 0).z > 0.9)
        placed = anchor(d, f"{cid}@{feature}:Face{top}")
        for a, b in zip(placed.o, frame.point((20, 15, 20))):
            self.assertAlmostEqual(a, b)
        self.assertEqual(placed.z, frame.z)
        pos = anchor(d, f"{cid}@{feature}:Vertex1")
        for a, b in zip(pos.o, frame.point(tuple(shape.Vertexes[0].Point))):
            self.assertAlmostEqual(a, b)
        d.commit(substitute(d, cid, d.model.owners[finished]))
        self.assertEqual(d.model.owners[cid], d.model.owners[finished])
        self.assertEqual(d.active.poses[cid], frame)
        self.assertTrue(d.model.occurrences[cid]["fixed"])
        with self.assertRaises(ValueError):
            substitute(d, cid, proxy)
        d.undo()
        self.assertEqual(d.model.owners[cid], proxy)

    def test_a001_repeated_nested_native_product_and_step_preserve_sharing(self):
        d = self.d
        with TemporaryDirectory() as tmp:
            native = Path(tmp) / "pair.FCStd"
            target = Path(tmp) / "assembly.FCStd"
            step = Path(tmp) / "assembly.step"
            self.add(quantity=2, pitch="2 cm")
            d.save(native)
            product = insert.stage(native)
            host = Document()
            self.addCleanup(host.close)
            change = place(
                host, source=product, quantity=2, frame=Frame((3, 4, 5)), pitch=80, axis="Y"
            )
            self.assertEqual(len(host.design), 1)
            host.commit(change)
            host.save(target)
            restored = Document.open(target)
            self.addCleanup(restored.close)
            self.assertEqual(host.state(), restored.state())
            restored.export_step(step)
            exchange, report = Document.from_step(step)
            self.addCleanup(exchange.close)
            for doc in (restored, exchange):
                leaves = [p for p in doc.model.world if p.count("/") == 1]
                self.assertEqual(len(leaves), 4)
                self.assertEqual(len({doc.model.owners[p] for p in leaves}), 1)
                self.assertEqual(
                    {tuple(round(v, 6) for v in doc.model.world[p].o) for p in leaves},
                    {(3, 4, 5), (23, 4, 5), (3, 84, 5), (23, 84, 5)},
                )
            pid = next(k for k, p in restored.design.items() if "family" in p)
            restored.commit(table(restored, "hex_bolt", [(pid, "Short", preset("hex_bolt", 0))]))
            self.assertEqual(len(restored.model.uses(pid)), 4)
            self.assertAlmostEqual(body(restored, pid).BoundBox.ZMin, -16)
            host.undo()
            self.assertEqual(len(host.design), 1)
            host.commit(place(host, source=insert.stage(step), quantity=2, pitch=150))
            leaves = [p for p in host.model.world if p.count("/") == 2]
            self.assertEqual(len(leaves), 8)
            self.assertEqual(len({host.model.owners[p] for p in leaves}), 1)

    def test_a029_replacement_that_would_slide_a_mated_occurrence_is_blocked(self):
        d = self.d
        cid = self.add("round_proxy")
        actual = self.add("round")
        pid = d.model.owners[cid]
        ref = d.design[pid]["family"]["roles"]["stock"] + ".Top"
        d.commit(actions.constrain(d, "Distance", cid, local=ref, remote="ABS.XY", distance=40))
        old = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "move the part"):
            substitute(d, cid, d.model.owners[actual])
        self.assertEqual((d.state(), d.depth), old)
