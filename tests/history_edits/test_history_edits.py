"""Exact regeneration and native-history regression tests."""

import unittest
from math import pi
from tempfile import TemporaryDirectory
from pathlib import Path

from core import history_edits as h, organize
from core.design import index
from core.library_graph import model_check
from core.model import Document


def plate(d, name="Plate", height=10):
    return d.create("block", name, length=30, width=20, height=height)


def hole(d, owner):
    return d.create(
        "hole", "Bore", target=owner, plane=owner + ".Top", diameter=5, x=10, y=10, through=True
    )


def sketch(d, plane, width=5):
    return d.create(
        "sketch",
        "Profile",
        plane=plane,
        elements=[dict(type="rectangle", x=1, y=1, width=width, height=3)],
    )


class History(unittest.TestCase):
    def test_replacement_updates_shared_mate_and_cross_part_donor_on_reopen(self):
        from assembly.actions import add_component, constrain

        d = self.d
        left = d.commit(add_component(d, "Left", new_name="Shared"))
        d.make_work_part(left)
        source = plate(d)
        alternate = plate(d, "Other", 18)
        key = d.target
        d.make_work_part("")
        right = d.commit(add_component(d, "Right", key))
        d.commit(constrain(d, "Align", left, local=source + ".Top", remote="ABS.XY"))
        link = d.create("linked", "Copy", definition=key, feature=source)
        d.make_work_part(left)
        d.commit(h.replace_feature(d, source, alternate))
        copy = self.reopen()
        self.assertEqual(copy.model.owners[right], copy.model.owners[left])
        self.assertEqual(copy.design["root"]["mates"][0]["local"], alternate + ".Top")
        self.assertAlmostEqual(copy.model.world[left].o[2], -18)
        self.assertAlmostEqual(copy.model.parts["root"].shapes[link].Volume, 10800)

    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def reopen(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "History.FCStd"
            self.d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            return opened

    def test_freeze_preserves_output_chain_hole_axis_and_exact_body(self):
        d = self.d
        parent = plate(d)
        bore = hole(d, parent)
        axis = d.active.frames[bore + ".Axis"]
        child = d.create(
            "hole",
            "Second bore",
            target=bore,
            plane=bore + ".Top",
            diameter=2,
            x=21,
            y=10,
            through=True,
        )
        state = d.state(), d.depth
        preview = h.remove_parameters(d, bore)
        self.assertEqual((d.state(), d.depth), state)
        self.assertEqual(list(preview.model.parts["root"].outputs), [child])
        d.commit(preview)
        self.assertEqual(d.active.parents[bore], [])
        self.assertEqual(d.active.frames[bore + ".Axis"], axis)
        d.undo()
        self.assertEqual(d.state(), state[0])
        d.redo()
        d.revise(parent, height=20)
        self.assertAlmostEqual(d.active.shapes[child].Volume, (600 - 7.25 * pi) * 10)
        self.assertEqual(list(d.active.outputs), [child])
        copy = self.reopen()
        self.assertEqual(copy.active.frames[bore + ".Axis"], axis)
        copy.commit(organize.remove(copy, parent))
        self.assertEqual(list(copy.active.outputs), [child])
        self.assertTrue(copy.active.shapes[child].isValid())
        self.assertEqual(model_check(copy), [])

    def test_explicit_delete_marker_preserves_source_and_survives_undo(self):
        d = self.d
        b = plate(d)
        p = hole(d, b)
        other = plate(d, "Spare", 20)
        with self.assertRaisesRegex(ValueError, "consumed"):
            h.delete_body(d, b)
        marker = d.commit(h.delete_body(d, p))
        self.assertEqual(list(d.active.outputs), [other])
        self.assertEqual(d.active.parents[marker], [p])
        self.assertEqual(model_check(d), [])
        d.revise(p, diameter=8)
        self.assertEqual(list(d.active.outputs), [other])
        copy = self.reopen()
        copy.commit(organize.modify(copy, marker, suppressed=True))
        self.assertEqual(set(copy.active.outputs), {p, other})
        self.assertAlmostEqual(copy.active.shapes[p].Volume, (600 - pi * 16) * 10)
        copy.undo()
        self.assertEqual(list(copy.active.outputs), [other])

    def test_replacement_preserves_supports_and_validates_missing_face(self):
        d = self.d
        a = plate(d)
        s = sketch(d, a + ".Top")
        x = d.create("extrude", "Tab", section=s, end=7)
        b = plate(d, "New plate", 16)
        sphere = d.create("sphere", "Ball", diameter=7)
        state = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Profile.*Top"):
            h.replace_feature(d, a, sphere)
        self.assertEqual((d.state(), d.depth), state)
        d.commit(h.replace_feature(d, a, b))
        self.assertNotIn(a, d.active.shapes)
        self.assertEqual(d.active.parents[s], [b])
        self.assertAlmostEqual(d.active.shapes[x].BoundBox.ZMax, 23)
        self.assertAlmostEqual(d.active.shapes[x].Volume, 105)
        d.undo()
        self.assertEqual(d.state(), state[0])

    def test_suppressed_missing_support_repair_validates_order_and_dimensions(self):
        d = self.d
        old = plate(d)
        new = plate(d, "Alternate support", 12)
        profile = sketch(d, old + ".Top")
        later = plate(d, "Later")
        with self.assertRaisesRegex(ValueError, "Profile"):
            d.commit(organize.modify(d, old, suppressed=True))
        d.commit(organize.modify(d, profile, suppressed=True))
        d.commit(organize.remove(d, old))
        before = d.state(), d.depth
        for invalid in ("ABS.Z", later + ".Top", new + ".Missing"):
            with self.assertRaises(ValueError):
                h.repair_references(d, profile, "plane", invalid, resume=True)
        self.assertEqual((d.state(), d.depth), before)
        d.commit(h.repair_references(d, profile, "plane", new + ".Top", resume=True))
        self.assertAlmostEqual(d.active.shapes[profile].Length, 16)
        self.assertAlmostEqual(d.active.shapes[profile].BoundBox.ZMin, 12)
        self.assertEqual(model_check(d), [])
        d.commit(h.repair_references(d, profile, "plane", "ABS.XY", suppress_parent=True))
        self.assertNotIn(new, d.active.shapes)

    def test_rule_and_timeline_retain_manual_state_under_parameter_updates(self):
        d = self.d
        d.parameter("Depth", "length", "12 mm")
        b = plate(d)
        p = hole(d, b)
        spare = plate(d, "Spare")
        d.commit(organize.modify(d, spare, suppressed=True))
        d.commit(h.feature_rule(d, spare, "Depth < 1 cm"))
        self.assertIn(spare, d.active.outputs)
        with self.assertRaisesRegex(ValueError, "suppression rule"):
            organize.modify(d, spare, suppressed=True)
        d.commit(h.timeline(d, "first_feature"))
        self.assertEqual(list(d.active.outputs), [b])
        d.parameter("Depth", "length", "4 mm")
        d.commit(h.timeline(d, "next_boolean"))
        self.assertEqual(list(d.active.outputs), [p])
        d.commit(h.timeline(d, "previous_feature"))
        d.commit(h.timeline(d, "next_feature"))
        copy = self.reopen()
        copy.commit(h.timeline(copy, "last_feature"))
        self.assertNotIn(spare, copy.active.outputs)
        copy.parameter("Depth", "length", 20)
        self.assertIn(spare, copy.active.outputs)
        copy.commit(h.feature_rule(copy, spare, ""))
        self.assertNotIn(spare, copy.active.outputs)

    def test_sketch_copy_detaches_parameters_only_for_selected_consumers(self):
        d = self.d
        d.parameter("Size", "length", "4 mm")
        d.parameter("Width", "length", "Size * 2")
        profile = sketch(d, "ABS.XY", "Width")
        a = d.create("extrude", "A", section=profile, end=3)
        b = d.create("extrude", "B", section=profile, end=5)
        new = d.commit(h.independent_sketch(d, profile, "Spare", [a]))
        self.assertEqual(d.active.parents[a], [new])
        self.assertEqual(d.active.parents[b], [profile])
        d.parameter("Size", "length", 8)
        self.assertAlmostEqual(d.active.shapes[a].Volume, 72)
        self.assertAlmostEqual(d.active.shapes[b].Volume, 240)
        copy = self.reopen()
        copy.parameter("Spare_Size", "length", 6)
        self.assertAlmostEqual(copy.active.shapes[a].Volume, 108)
        self.assertAlmostEqual(copy.active.shapes[b].Volume, 240)

    def test_native_rejects_malformed_rules_groups_frozen_inputs_and_delete_marker(self):
        d = self.d
        b = plate(d)
        p = hole(d, b)
        d.commit(h.remove_parameters(d, p))
        before = d.state(), d.depth
        for payload in (
            dict(suppression_rule="1 mm < 5 deg"),
            dict(before_rule=True),
            dict(suppressed=1),
            dict(suppressed=True, suppression_rule="NoSuchParam == 0"),
        ):
            design = d.design
            design["root"]["features"][-1].update(payload)
            with self.assertRaises(ValueError):
                d.plan_design(design)
        for payload in (
            dict(consumed_inputs=[p]),
            dict(consumed_inputs=[b, b]),
            dict(frozen_anchors={"Top": []}),
            dict(frozen_anchors={"Axis": [[0, 0, 0]] * 4}),
        ):
            design = d.design
            index(design["root"]["features"])[p]["args"].update(payload)
            with self.assertRaises(ValueError):
                d.plan_design(design)
        with self.assertRaises(ValueError):
            d.plan_feature("delete_body", "Fault", {"target": "missing"}, suppressed=True)
        design = d.design
        design["root"]["edge_groups"] = [dict(target=p, name="Edges", rule="Edge7")]
        with self.assertRaises(ValueError):
            d.plan_design(design)
        self.assertEqual((d.state(), d.depth), before)

    def test_body_group_edge_rule_re_evaluates_and_rejects_datums(self):
        d = self.d
        b = plate(d)
        p = hole(d, b)
        center = d.create("geometry_point", "Center", source=b, method="Body centroid")
        self.assertIn(center, d.active.geometry_datums)
        for action in (h.delete_body, h.remove_parameters):
            with self.assertRaises(ValueError):
                action(d, center)
        d.commit(h.edge_group(d, "Rims", p, "Circular"))
        group = d.commit(h.body_group(d, "Manufactured", [p]))
        d.commit(organize.rename(d, p, "Drilled"))
        d.revise(p, diameter=8)
        copy = self.reopen()
        record = copy.design["root"]["edge_groups"][0]
        rims = h.edges_for(copy.active, record["target"], record["rule"])
        self.assertEqual(len(rims), 2)
        self.assertAlmostEqual(sum(e.Length for e in rims), 16 * pi)
        copy.revise(p, style="Counterbore", head_diameter=12, head_depth=2)
        self.assertEqual(len(h.edges_for(copy.active, p, "Circular")), 4)
        self.assertEqual(index(copy.design["root"]["groups"])[group]["members"], [p])
        copy.commit(h.edge_group(copy, "", previous="Rims", remove=True))
        self.assertFalse(copy.design["root"]["edge_groups"])

    def test_update_model_reuses_geometry_and_does_not_create_an_edit(self):
        d = self.d
        b = plate(d)
        p = hole(d, b)
        before = d.depth, d.state(), dict(d.active.versions)
        self.assertEqual(h.update_model(d), 0)
        self.assertEqual((d.depth, d.state(), d.active.versions), before)
        d.active.signatures.pop(p)
        self.assertEqual(h.update_model(d), 1)
        self.assertIs(d.active.versions[b], before[2][b])
        self.assertIsNot(d.active.versions[p], before[2][p])
