"""Verify explicit promotion policies for assembly changes and legacy documents."""

from math import pi
from assembly import operations
from assembly.components import insert
from core.frames import ABS
from core.organize import modify
from tests.accept_assembly.trial import Trial, volume
from tests.mate_options.test_values import Panel
from verification.actions import roundtrip, undo_redo


class Associativity(Trial, Panel):
    def test_machined_master_rollback_and_ambiguity(self):
        d = self.d
        left, right = self.pair()
        self.show(d)
        before = d.state(), d.depth
        p = self.panel("promote_body", left, name="Variant")
        self.assertTrue(p.value("follow_output"))
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.panel("promote_body", left, name="Variant")
        self.click(p.ok)
        d.make_work_part(right)
        key = next(iter(d.active.outputs))
        before = d.state()
        hole = d.create("hole", "Bore", target=key, x=2, y=2, diameter=2)
        undo_redo(d, before)
        d.commit(modify(d, hole, suppressed=True))
        self.assertAlmostEqual(volume(d, left), 480)
        d.undo()
        self.reject(
            lambda: d.plan_feature("hole", "Fork", dict(target=key, x=6, y=2, diameter=2)),
            "unambiguous",
        )
        self.reject(
            lambda: d.plan_feature("body_pattern", "Several", dict(target=hole, count=2, pitch=20)),
            "unambiguous",
        )
        d.create("hole", "Drill", target=hole, x=6, y=2, diameter=2)
        self.assertAlmostEqual(volume(d, left), 480 - 16 * pi)
        d.make_work_part(left)
        promoted = next(iter(d.active.outputs))
        d.create("hole", "Special", target=promoted, x=10, y=2, diameter=2)
        d.make_work_part("")

        def inspect(r, prefix=""):
            self.assertAlmostEqual(volume(r, prefix + left), 480 - 24 * pi)
            self.assertAlmostEqual(volume(r, prefix + right), 480 - 16 * pi)

        inspect(d)
        roundtrip(d, inspect)
        file = self.folder / "Machined.FCStd"
        d.save(file)
        receiver = self.new_doc()
        stage = insert.stage(file)
        receiver.commit(insert.insert(receiver, stage, "Installed", ABS))
        self.assertEqual(
            sorted(
                round(volume(receiver, path), 6)
                for path in receiver.model.world
                if path.count("/") == 1
            ),
            sorted([round(480 - 24 * pi, 6), round(480 - 16 * pi, 6)]),
        )
        roundtrip(receiver)

    def test_explicit_feature_binding_and_legacy_shape(self):
        d = self.d
        left, right = self.pair()
        self.show(d)
        p = self.panel("promote_body", left, name="Before drill", follow_output=False)
        self.click(p.ok)
        rule = d.design[d.model.owners[left]]["promotion"]
        self.assertNotIn("follow_outputs", rule)
        d.make_work_part(right)
        key = next(iter(d.active.outputs))
        d.create("hole", "Later operation", target=key, x=2, y=2, diameter=2)
        self.assertAlmostEqual(volume(d, left), 480)
        d.revise(key, height=9)

        def inspect(r):
            self.assertAlmostEqual(volume(r, left), 540)
            self.assertAlmostEqual(volume(r, right), 540 - 9 * pi)

        inspect(d)
        roundtrip(d, inspect)

    def test_assembly_cut_follows_master(self):
        d = self.d
        left, right = self.pair()
        cutter = d.create("block", "Trim", x=10, y=4, z=0, length=8, width=8, height=12)
        d.commit(operations.cut(d, "Trim", cutter, {left: ""}))
        self.assertAlmostEqual(volume(d, left), 280)
        d.make_work_part(right)
        key = next(iter(d.active.outputs))
        d.create("hole", "New through bore", target=key, x=2, y=2, diameter=2)

        def inspect(r):
            self.assertAlmostEqual(volume(r, left), 280 - 8 * pi)
            self.assertAlmostEqual(volume(r, right), 480 - 8 * pi)

        inspect(d)
        roundtrip(d, inspect)
