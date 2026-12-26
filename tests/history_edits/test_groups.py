"""Group hierarchy, dependency protection, rollback, rule updates and local names."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from assembly.actions import add_component, make_unique
from core import display, organize
from core.design import index
from core.feature_groups import expand
from core.history_edits import feature_rule
from core.model import Document


class GroupOperations(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def seed(self):
        d = self.d
        return [
            d.create("block", "Pad " + str(i), x=20 * i, length=12, width=10, height=5)
            for i in range(4)
        ]

    def persisted(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        file = Path(folder.name) / "Sets.FCStd"
        self.d.save(file)
        other = Document.open(file)
        self.addCleanup(other.close)
        return other

    def reject(self, pattern, fn, *args, **settings):
        before = self.d.state(), self.d.depth
        with self.assertRaisesRegex(ValueError, pattern):
            fn(self.d, *args, **settings)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def order(self):
        return [o["id"] for o in self.d.design[self.d.target]["features"]]

    def test_floating_consecutive_and_reorder_undo(self):
        d = self.d
        a, b, c, e = self.seed()
        group = d.commit(organize.group(d, "Set", [a, c]))
        self.assertEqual(self.order(), [a, b, c, e])
        self.reject("Timestamped", organize.reorder, group, 1)
        baseline = d.state()
        d.commit(organize.group(d, "Set", [a, c], group, timestamped=True))
        self.assertEqual(self.order(), [a, c, b, e])
        self.reject("consecutive", organize.reorder, c, 1)
        d.commit(organize.reorder(d, group, 1))
        self.assertEqual(self.order(), [b, a, c, e])
        updated = self.persisted()
        self.assertTrue(updated.design["root"]["groups"][0]["timestamped"])
        d.undo()
        d.undo()
        self.assertEqual(d.state(), baseline)
        d.commit(organize.group(d, "Set", [a, c], group, timestamped=False))
        d.commit(organize.reorder(d, c, 1))
        self.assertEqual(self.order(), [a, b, e, c])

    def test_timestamp_with_necessary_predecessor_and_forbidden_cycle(self):
        d = self.d
        a, b, c, e = self.seed()
        bore = d.create("hole", "Drill", target=c, x=45, y=5, diameter=2)
        second = d.create("hole", "Ream", target=bore, x=49, y=5, diameter=2)
        self.reject("intervening", organize.group, "Linked", [c, second], timestamped=True)
        g = d.commit(organize.group(d, "Drilling", [a, bore], timestamped=True))
        self.assertEqual(self.order(), [c, a, bore, b, e, second])
        self.assertAlmostEqual(d.active.shapes[second].Volume, 600 - 10 * 3.141592653589793)
        self.reject("later|Missing", organize.reorder, g, -1)
        self.reject("suppressed", organize.modify, g, suppressed=True)

    def test_nesting_cycle_guard_release_and_reference_set_update(self):
        d = self.d
        a, b, c, e = self.seed()
        sub = d.commit(organize.group(d, "Members", [a, b]))
        group = d.commit(organize.group(d, "Outer", [sub, c]))
        self.reject("parents", organize.group, "Members", [a, b, group], sub)
        self.reject("already grouped", organize.group, "Other", [b, e])
        d.commit(display.reference_set(d, "Review", [group]))
        self.assertEqual(d.model.subsets["root", "Review"], {a, b, c})
        d.commit(organize.group(d, "Members", [a, b, e], sub))
        self.assertEqual(d.model.subsets["root", "Review"], {a, b, c, e})
        d.commit(organize.ungroup(d, sub))
        self.assertEqual(index(d.design["root"]["groups"])[group]["members"], [a, b, e, c])
        d.commit(organize.ungroup(d, group))
        self.assertEqual(d.design["root"]["groups"], [])
        self.assertEqual(d.model.subsets["root", "Review"], {a, b, c, e})
        d.undo()
        self.assertEqual(len(d.design["root"]["groups"]), 1)

    def test_nested_suppression_rule_hidden_and_rollback_restore_prior_state(self):
        d = self.d
        a, b, c, e = self.seed()
        d.commit(organize.modify(d, b, suppressed=True))
        d.commit(organize.modify(d, c, hidden=True))
        d.parameter("Gauge", "length", "3 mm")
        d.commit(feature_rule(d, e, "Gauge < 5 mm"))
        inner = d.commit(organize.group(d, "Inner", [a, b]))
        g = d.commit(organize.group(d, "Outer", [inner, c, e]))
        d.commit(organize.modify(d, inner, suppressed=True))
        d.commit(organize.modify(d, g, suppressed=True, hidden=True))
        self.assertFalse(d.active.shapes)
        self.reject("containing", organize.modify, a, suppressed=False)
        d.parameter("Gauge", "length", "7 mm")
        d.commit(organize.rollback(d, a))
        p = self.persisted()
        p.commit(organize.modify(p, g, suppressed=False, hidden=False))
        self.assertFalse(p.active.shapes)
        p.commit(organize.rollback(p))
        self.assertEqual(set(p.active.shapes), {c, e})
        p.commit(organize.modify(p, inner, suppressed=False))
        self.assertEqual(set(p.active.shapes), {a, c, e})
        self.assertTrue(p.active.outputs[c]["hidden"])
        self.assertFalse(p.active.outputs[e].get("hidden"))
        p.parameter("Gauge", "length", "2 mm")
        self.assertNotIn(e, p.active.shapes)
        p.commit(organize.modify(p, g, suppressed=True))
        p.commit(organize.remove(p, g))
        self.assertEqual(set(p.active.shapes), {a, c})

    def test_delete_only_descendant_prunes_empty_ancestors(self):
        d = self.d
        a, *_ = self.seed()
        g = d.commit(organize.group(d, "Child", [a]))
        d.commit(organize.group(d, "Parent", [g]))
        d.commit(organize.remove(d, a))
        self.assertFalse(d.design["root"]["groups"])
        d.undo()
        self.assertEqual(len(d.design["root"]["groups"]), 2)

    def test_datum_renaming_identity_and_independent_copy(self):
        d = self.d
        first = d.commit(add_component(d, "Right", new_name="Jig", fixed=True))
        pid = d.model.owners[first]
        other = d.commit(add_component(d, "Left", definition=pid))
        d.make_work_part(first)
        datum = d.add("point", "Origin", xyz=(12, 4, 0))
        a, b, c, _ = self.seed()
        inner = d.commit(organize.group(d, "Set", [a, b], timestamped=True))
        outer = d.commit(organize.group(d, "Unit", [inner, c, datum]))
        self.reject("Floating", organize.group, "Unit", [outer], timestamped=True)
        self.reject("floating", organize.modify, outer, suppressed=True)
        self.reject("printable", organize.rename_many, {datum: "New origin", a: "  "})
        d.commit(organize.rename_many(d, {datum: "Point A", a: "Stop", outer: "Guide"}))
        self.assertEqual(d.local_nodes[datum]["name"], "Point A")
        self.assertEqual(d.active.outputs[a]["name"], "Stop")
        d.make_work_part("")
        d.commit(make_unique(d, other, "Independent"))
        new = d.design[d.model.owners[other]]
        groups = index(new["groups"])
        leaves = expand(groups, [new["groups"][-1]["id"]])
        self.assertEqual(len(leaves), 4)
        self.assertFalse(set(leaves) & {datum, a, b, c})
        self.assertEqual(new["groups"][-1]["name"], "Guide")
