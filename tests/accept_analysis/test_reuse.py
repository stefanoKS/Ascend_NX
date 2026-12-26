"""Native metadata, selection identity, dependencies and reuse."""

from math import pi, sqrt
import unittest

from analysis_tools import evaluate
from assembly.actions import add_component
from assembly.components.parts_library import preset
from assembly.components.parts_placement import locate, place
from core import library, organize, picks
from core.library_graph import DependencyGraph, model_check
from core.model import Document
from verification.actions import record, roundtrip, match, undo_redo


class Reuse(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def invalid(self, action):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            action()
        self.assertEqual((self.d.state(), self.d.depth), before)

    def evidence(self, key, action, expected, measure, before, recovery):
        d = self.d
        undo_redo(d, before)
        result = measure(d)
        roundtrip(d, lambda fresh: match(expected, measure(fresh)))
        record(
            key,
            action,
            expected,
            result,
            recovery,
            "Undid and redid the last accepted edit.",
            "Reopened the native project and repeated the check.",
        )

    def test_typed_attribute_search_and_properties_identity(self):
        d = self.d
        part = d.create("block", "Stock")
        occurrence = d.commit(add_component(d, "Insert", new_name="Tool"))
        d.commit(library.attribute(d, d.target, "Group", "Text", "Housing"))
        self.invalid(lambda: library.attribute(d, occurrence, "Qty", "Integer", "2.75"))
        before = d.state()
        d.commit(library.attribute(d, occurrence, "Qty", "Integer", "4"))

        def attributes(doc):
            group = library.search_attributes(doc, "housing")[0]
            qty = library.search_attributes(doc, "Qty", kind="Integer")[0]
            return [
                group["id"] == doc.target,
                group["value"],
                qty["id"] == occurrence,
                qty["value"],
            ]

        self.evidence(
            "T002",
            "Search a text attribute on the part and an integer quantity on its occurrence.",
            [True, "Housing", True, 4],
            attributes,
            before,
            "Refused a fractional quantity and entered four.",
        )
        self.invalid(lambda: organize.modify(d, part, name=""))
        d.commit(library.attribute(d, part, "Checked", "Boolean", "yes"))
        before = d.state()
        d.commit(organize.modify(d, part, name="Housing block", hidden=True))

        def properties(doc):
            feature = doc.active.outputs[part]
            return [
                feature["id"] == part,
                feature["name"],
                feature["hidden"],
                feature["attributes"]["Checked"]["value"],
                part in {item["feature"] for item in doc.model.scene()},
            ]

        self.evidence(
            "H013",
            "Assign a Boolean property, rename and hide a block, then look up its original identity.",
            [True, "Housing block", True, True, False],
            properties,
            before,
            "Corrected a rejected empty name.",
        )

    def test_density_and_units(self):
        d = self.d
        block = d.create("block", "Test", length=20, width=20, height=10)
        self.invalid(lambda: library.material(d, "Test batch", -5))
        d.commit(library.material(d, "Test batch", 3250, "kg/m³"))
        before = d.state()
        d.commit(library.assign_material(d, block, "Test batch"))

        def grade(doc):
            data = doc.active.outputs[block]
            return [
                data["material"],
                data["density"],
                evaluate(doc, "mass_properties", block).values["Mass"],
            ]

        self.evidence(
            "T003",
            "Assign 3250 kg/m³ to a 4 cm³ block. Check density in g/cm³ and mass in grams.",
            ["Test batch", 3.25, 13],
            grade,
            before,
            "Corrected a rejected negative density.",
        )

    def test_trace_edited_hole_through_dependencies(self):
        d = self.d
        d.parameter("Bore", "length", "4 mm")
        stock = d.create("block", "Stock", length=30, width=20, height=5)
        bore = d.create(
            "hole", "Hole", target=stock, x=15, y=10, plane=stock + ".Top", diameter="Bore"
        )
        scaled = d.create("scale_body", "Size", target=bore, factor=2)
        self.invalid(lambda: DependencyGraph(d).trace("absent"))
        before = d.state()
        d.parameter("Bore", "length", "6 mm")

        def traces(doc):
            graph = DependencyGraph(doc)
            up = {r["id"] for r in graph.trace(bore)}
            down = {r["id"]: r["depth"] for r in graph.trace("=Bore", "Downstream")}
            return [
                stock in up,
                "=Bore" in up,
                down[bore],
                down[scaled],
                doc.active.shapes[scaled].Volume,
            ]

        self.evidence(
            "T004",
            "Change the bore to 6 mm, trace its stock and expression, then check both downstream depths and doubled-body volume.",
            [True, True, 1, 2, (600 - 9 * pi) * 40],
            traces,
            before,
            "Rejected an unknown node and traced the actual hole.",
        )

    def test_recall_and_repair_missing_member(self):
        d = self.d
        body = d.create("block", "Keeper")
        old = d.add("csys", "Seat")
        d.commit(library.selection_set(d, "Clamps", [body, old]))
        d.commit(organize.remove(d, old))
        replacement = d.add("csys", "Seat")
        live, stale = library.recall(d, "Clamps")
        self.assertEqual((live, stale), ([body], [old]))
        self.assertIn("Selection", {item["category"] for item in model_check(d)})
        before = d.state()
        d.commit(library.selection_set(d, "Clamps", [body, replacement], action="Update"))
        undo_redo(d, before)

        def check(doc):
            members, unavailable = library.recall(doc, "Clamps")
            return [members == [body, replacement], len(unavailable), len(model_check(doc))]

        expected = [True, 0, 0]
        roundtrip(d, lambda fresh: match(expected, check(fresh)))
        record(
            "T005",
            "Delete one of two members, create a same-named replacement and verify explicit repair.",
            [1, 1, *expected],
            [len(live), len(stale), *check(d)],
            "A missing ID remained stale until the replacement was selected.",
            "Undid and redid the repaired selection set.",
            "Recalled the repaired two-member set after reopening.",
        )

    def test_selected_geometry_names_and_suppressed_references(self):
        d = self.d
        a = d.create("block", "Plate")
        b = d.create("block", "Plate")
        check_state = d.state(), d.depth
        first = model_check(d, selection=[b])
        self.assertEqual([r["id"] for r in first], [b])
        self.assertEqual((d.state(), d.depth), check_state)
        d.commit(organize.rename(d, b, "Right plate"))
        self.assertEqual(model_check(d, selection=[a], names=False, references=False), [])
        boss = d.create("boss", "Boss", target=b, plane=b + ".Top", diameter=4, x=5, y=5)
        d.commit(organize.modify(d, boss, suppressed=True))
        d.revise(boss, plane=b + ".Absent")
        missing = model_check(d, selection=[boss])
        before = d.state()
        d.revise(boss, plane=b + ".Top")
        undo_redo(d, before)
        roundtrip(d, lambda fresh: self.assertEqual(model_check(fresh), []))
        record(
            "T006",
            "Run geometry, duplicate-name and missing-reference checks on selected features.",
            ["Name", "Reference", 0],
            [first[0]["category"], missing[0]["category"], len(model_check(d))],
            "Renamed the duplicate and restored the suppressed boss support.",
            "Undid and redid the repair.",
            "No findings on the reopened model.",
            limits="The selected solid was valid. Invalid-edge inspection is covered separately in N009.",
        )

    def test_library_hex_bolt_reuse(self):
        d = self.d
        forms = preset("hex_bolt")
        a = d.commit(place(d, kind="hex_bolt", forms=forms))
        self.invalid(lambda: place(d, kind="hex_bolt", forms={**forms, "diameter": 0}))
        before = d.state()
        b = d.commit(place(d, kind="hex_bolt", forms=forms, frame=locate(d, offsets=(40, 0, 0))))

        def reuse(doc):
            part = doc.model.owners[a]
            definition = doc.model.parts[part]
            (key,) = definition.outputs
            return [
                doc.model.owners[b] == part,
                len(doc.model.uses(part)),
                doc.model.world[b].o[0],
                definition.shapes[key].Volume,
            ]

        self.evidence(
            "T007",
            "Place the library hex bolt twice, 40 mm apart. Verify shared identity, use count and head plus shaft volume.",
            [True, 2, 40, pi * 9 * 24 + sqrt(3) * 11**2 * 2],
            reuse,
            before,
            "Rejected a zero diameter and inserted the valid preset.",
        )

    def test_four_selection_rules(self):
        d = self.d
        curves = d.create(
            "sketch",
            "Segments",
            elements=[
                dict(type="line", x=a, y=b, x2=c, y2=e)
                for a, b, c, e in ((0, 0, 3, 0), (3, 0, 7, 0), (7, 0, 7, 5), (12, 4, 14, 4))
            ],
        )

        def lengths(doc):
            shape = doc.active.shapes[curves]
            start = next(
                f"Edge{i}" for i, edge in enumerate(shape.Edges, 1) if abs(edge.Length - 3) < 1e-8
            )
            return [
                sum(e.Length for e in picks.edges(shape, start, rule))
                for rule in ("Single", "Tangent", "Connected", "Feature")
            ]

        self.invalid(lambda: picks.edges(d.active.shapes[curves], "Face1", "Connected"))
        before = d.state(), d.depth
        actual = lengths(d)
        self.assertEqual((d.state(), d.depth), before)
        roundtrip(d, lambda fresh: match([3, 7, 12, 14], lengths(fresh)))
        record(
            "H009",
            "Sum selected curve lengths for single, tangent, connected and feature rules from a 3 mm seed.",
            [3, 7, 12, 14],
            actual,
            "Replaced a rejected face seed with an edge.",
            "Selection left state and undo depth unchanged.",
            "Reapplied all rules to the reopened sketch.",
        )
