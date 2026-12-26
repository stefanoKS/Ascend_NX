from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions
from assembly.constraints import fit, fit_search
from core.frames import Frame
from core.model import Document


class FitTests(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def fixture(self, diameter=8, delta=0):
        d = self.d
        plate = d.commit(actions.add_component(d, "Plate", fixed=True))
        pin = d.commit(actions.add_component(d, "Pin", frame=Frame((5 + delta, 0, 0))))
        d.make_work_part(plate)
        block = d.create("block", "Blank", length=50, width=40, height=10, x=-25, y=-20)
        hole = d.create(
            "hole", "Seat", target=block, plane=block + ".Top", x=5, y=0, diameter=8, through=True
        )
        d.make_work_part(pin)
        shaft = d.create("cylinder", "Shaft", diameter=diameter, height=18)
        d.make_work_part("")
        return pin, plate, shaft, hole

    def test_match_size_only_at_installed_pin_follows_hole_motion_and_diameter(self):
        d = self.d
        pin, plate, shaft, hole = self.fixture(6, delta=1)
        nominal = d.model.owners[pin]
        second = d.commit(actions.add_component(d, "Loose pin", nominal, frame=Frame((-11, 8, 0))))
        old = d.state()
        with self.assertRaisesRegex(ValueError, "radius mismatch"):
            fit.constrain(d, pin, plate, shaft + ".Axis", hole + ".Axis")
        self.assertEqual(d.state(), old)
        d.commit(fit.constrain(d, pin, plate, shaft + ".Axis", hole + ".Axis", match=True))
        self.assertEqual(d.active.freedom[pin], 2)
        self.assertAlmostEqual(d.active.poses[pin].o[0], 5)
        d.make_work_part(plate)
        d.revise(hole, diameter=12, x=9)
        self.assertAlmostEqual(d.model.world[pin].o[0], 9)
        self.assertAlmostEqual(d.model.at(pin).shapes[shaft].Volume, pi * 6**2 * 18)
        self.assertAlmostEqual(d.model.at(second).shapes[shaft].Volume, pi * 3**2 * 18)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "fit.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            self.assertEqual(opened.state(), d.state())
            self.assertAlmostEqual(opened.model.at(pin).shapes[shaft].Volume, pi * 6**2 * 18)
        d.undo()
        self.assertAlmostEqual(d.model.at(pin).shapes[shaft].Volume, pi * 4**2 * 18)

    def test_tolerance_survives_edits_and_rejects_incompatible_size(self):
        d = self.d
        pin, plate, shaft, hole = self.fixture()
        d.commit(
            fit.constrain(
                d, pin, plate, shaft + ".Axis", hole + ".Axis", linear="0.06 mm", lock=True
            )
        )
        self.assertEqual(d.active.freedom[pin], 1)
        d.make_work_part(plate)
        d.revise(hole, diameter=8.1, x=4)
        self.assertAlmostEqual(d.model.world[pin].o[0], 4)
        prior = d.state()
        with self.assertRaisesRegex(ValueError, "radius mismatch"):
            d.revise(hole, diameter=9)
        self.assertEqual(d.state(), prior)

    def test_cone_fit_tracks_moving_apex_with_spin_only(self):
        d = self.d
        first = d.commit(actions.add_component(d, "Plug"))
        second = d.commit(actions.add_component(d, "Taper", frame=Frame((10, 0, 1)), fixed=True))
        d.make_work_part(first)
        a = d.create("cone", "Large", diameter=12, top_diameter=6, height=9)
        d.make_work_part(second)
        b = d.create("cone", "Small", diameter=8, top_diameter=4, height=6)
        d.make_work_part("")
        d.commit(fit.constrain(d, first, second, a + ".Axis", b + ".Axis"))
        self.assertEqual(d.active.freedom[first], 1)
        self.assertAlmostEqual(d.active.poses[first].o[2], -5)
        d.make_work_part(second)
        with self.assertRaisesRegex(ValueError, "half-angle mismatch"):
            d.revise(b, height=8)
        d.revise(b, diameter=10, top_diameter=6)
        self.assertAlmostEqual(d.model.world[first].o[2], -2)

    def test_find_pairs_type_filters_tolerance_and_stale_selection(self):
        d = self.d
        pin, plate, shaft, hole = self.fixture(delta=0.05)
        settings = dict(kinds=["Fit"], linear="0.1 mm", angular="0.1 deg")
        hits = fit_search.search(d, pin, plate, settings)
        self.assertEqual([s.kind for s in hits], ["Fit"])
        self.assertAlmostEqual(hits[0].gap, 0.05)
        narrow = dict(settings, linear="0.01 mm")
        self.assertEqual(fit_search.search(d, pin, plate, narrow), [])
        before = d.state()
        with self.assertRaisesRegex(ValueError, "Refresh"):
            fit_search.plan(d, narrow, moving=pin, reference=plate, selected=hits[0])
        with self.assertRaises(ValueError):
            fit_search.plan(d, dict(settings, kinds=[]))
        self.assertEqual(before, d.state())
        d.commit(fit_search.plan(d, settings, moving=pin, reference=plate, selected=hits[0]))
        self.assertEqual(d.design["root"]["relation_search"], settings)
        self.assertAlmostEqual(d.active.poses[pin].o[0], 5)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_search_touch_requires_real_face_proximity(self):
        d = self.d
        top = d.commit(actions.add_component(d, "Top", frame=Frame((2, 0, 5.03))))
        base = d.commit(actions.add_component(d, "Bottom", fixed=True))
        for cid in (top, base):
            d.make_work_part(cid)
            d.create("block", "Plate", length=10, width=8, height=5)
        d.make_work_part("")
        config = dict(kinds=["Touch"], linear="0.05 mm", angular="0.5 deg")
        (touch,) = fit_search.search(d, top, base, config)
        self.assertAlmostEqual(touch.gap, 0.03)
        d.commit(fit_search.plan(d, config, moving=top, reference=base, selected=touch))
        self.assertAlmostEqual(d.active.poses[top].o[2], 5)
        d.undo()
        d.commit(actions.move(d, top, Frame((70, 0, 5.03))))
        self.assertFalse(fit_search.search(d, top, base, config))
