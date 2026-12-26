"""The shared Assembly tasks expose all previewed mirror and axial options."""

from math import dist, pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions
from assembly.configuration import edit_pattern, find_pattern
from core.frames import Frame
from core.model import Document
from core.rigid import compose, mirrored
from tests.mate_options.test_values import Panel
from .test_hands import refs, keyed, uses, shape


def instance(rule, slot):
    return rule["members"][rule["slots"].index(slot)]


class Axial(TestCase):
    def test_stagger_taper_skips_ring_identity_and_negative_cases(self):
        d = Document()
        self.addCleanup(d.close)
        d.parameter("Cone", "angle", "45 deg")
        a = d.commit(actions.add_component(d, "Insert", frame=Frame((20, 0, 1))))
        key = d.commit(
            actions.pattern(
                d,
                a,
                "ABS.Z",
                4,
                pi / 2,
                layout="Axial",
                exclude=[7],
                options=dict(count2=3, pitch2=4, stagger=True, symmetric2=True, taper="Cone"),
            )
        )

        def record():
            return find_pattern(d.design["root"], key)

        r = record()
        first = instance(r, 1001)
        bottom = instance(r, 2001)
        omitted = instance(r, 1003)
        self.assertLess(dist(d.model.world[first].o, (12 * sqrt(2), 12 * sqrt(2), 5)), 1e-7)
        self.assertLess(dist(d.model.world[bottom].o, (8 * sqrt(2), 8 * sqrt(2), -3)), 1e-7)
        self.assertNotIn(omitted, d.model.world)
        d.commit(edit_pattern(d, key, count=5, options=dict(spacing="Fill")))
        self.assertEqual(record()["exclude"], [8])
        self.assertEqual(instance(record(), 2001), bottom)
        self.assertEqual(len(d.active.poses), 14)
        d.commit(edit_pattern(d, key, exclude=[]))
        self.assertIn(omitted, d.model.world)
        before = d.state(), d.depth
        for settings in (
            dict(taper="1 mm"),
            dict(taper="-90 deg"),
            dict(taper="85 deg"),
            dict(pitch2=0),
            dict(count2=2),
            dict(count2=300),
        ):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                edit_pattern(d, key, options=settings)
            self.assertEqual((d.state(), d.depth), before)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Rings.FCStd")
            d.save(path)
            other = Document.open(path)
            self.addCleanup(other.close)
            self.assertEqual(other.state(), d.state())
            other.parameter("Cone", "angle", "0 deg")
            self.assertAlmostEqual(dist(other.model.world[first].o, (0, 0, 5)), 20)


class Options(Panel):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_reuse_existing_alignment_edit_and_release(self):
        d = self.d
        a, b, ka, kb = refs(d)
        self.show(d)
        before = d.state(), d.depth
        p = self.panel("mirror_component", a, method="Existing hand")
        self.assertFalse(p.ok.isEnabled())
        p.active = "existing"
        p.take(b)
        self.assertEqual(p.value("existing"), d.model.owners[b])
        self.assertTrue(p.set_value("source_frame", ka))
        self.assertTrue(p.set_value("target_frame", kb))
        p.set_value("follow", True)
        self.assertTrue(p.change, p.feedback.text())
        target = p.change.uid
        placed = p.change.model.world[target]
        x = compose(d.model.world[a], d.model.at(a).frames[ka])
        y = compose(placed, d.model.at(b).frames[kb])
        self.assertLess(dist(mirrored(x, d.active.frames["ABS.YZ"]).o, y.o), 1e-7)
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.ok)
        old = d.state()
        p = self.panel("mirror_component", target)
        self.assertEqual(p.value("source_frame"), ka)
        self.assertEqual(p.value("target_frame"), kb)
        self.assertEqual(p.value("moving"), a)
        p.set_value("normal", "Y")
        p.set_value("plane", "ABS.XY")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.change.uid, target)
        self.assertNotEqual(p.change.model.world[target], placed)
        self.click(p.cancel)
        self.assertEqual(d.state(), old)
        p = self.panel("mirror_component", target, follow=False)
        self.click(p.ok)
        self.assertEqual(d.active.freedom[target], 6)
        d.undo()
        self.assertEqual(d.state(), old)

    def test_nested_live_mirror_follows_new_feature_and_sibling_in_one_undo(self):
        d = self.d
        parent, pin, stock, last = keyed(d)
        companion = d.commit(actions.add_component(d, "Spare", d.model.owners[parent + "/" + pin]))
        self.show(d)
        old = d.state()
        p = self.panel("mirror_component", parent, method="Linked hand", follow=True, several=True)
        p.take(companion)
        self.assertEqual(p.value("other"), companion)
        p.mirror_options.add()
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("2 selected", p.feedback.text())
        target = p.change.uid
        self.click(p.ok)
        other = list(d.active.poses)[-1]
        self.assertEqual(d.model.owners[companion], d.model.owners[other])
        self.assertEqual(len(uses(d, target)), 3)
        self.w.command("undo")
        self.assertEqual(d.state(), old)
        self.w.command("redo")
        self.w.switch_work(parent + "/" + pin)
        d.create("hole", "Keyway", target=stock, x=4, y=4, diameter=3)
        self.w.sync()
        self.assertAlmostEqual(shape(d, uses(d, target)[0]).Volume, 480 - 13.5 * pi)
        self.assertEqual(d.work, parent + "/" + pin)

    def test_component_axial_preview_edit_and_cancel(self):
        d = self.d
        a = d.commit(actions.add_component(d, "Fastener", frame=Frame((20, 0, 0))))
        self.show(d)
        p = self.panel(
            "component_pattern",
            a,
            layout="Axial",
            axis="ABS.Z",
            count=4,
            count2=2,
            pitch2="6 mm",
            distribution="Fill",
            taper="45 deg",
        )
        self.assertTrue(p.change, p.feedback.text())
        edited = p.change.uid
        self.assertLess(dist(p.change.model.world[edited].o, (0, -26, 6)), 1e-6)
        self.assertFalse(p.fields["axis2"].isVisible())
        self.click(p.ok)
        before = d.state(), d.depth
        p = self.panel("edit_pattern", edited)
        self.assertEqual(p.value("layout"), "Axial")
        self.assertEqual(p.value("taper"), "45 deg")
        p.set_value("pitch2", "-6 mm")
        self.assertLess(dist(p.change.model.world[edited].o, (0, -14, -6)), 1e-6)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
