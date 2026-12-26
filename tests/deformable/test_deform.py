from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from analysis_tools.selection import occurrence
from assembly import actions
from assembly.components.deform_parts import spring, install, edit_nominal, SPRING
from core.frames import Frame
from core.inspect_design import metrics, bodies
from core.model import Document


def body(state):
    (key,) = state.outputs
    return state.shapes[key]


class InstallationTests(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_two_spring_lengths_share_a_nominal_design_and_measure_what_is_shown(self):
        d = self.d
        before = d.state()
        change = spring(d, "Spring", SPRING, lengths=(30, 40, 30))
        self.assertEqual(d.state(), before)
        d.commit(change)
        a, b, c = d.active.poses
        model = d.model
        pid = model.owners[a]
        self.assertEqual(model.uses(pid), [a, b, c])
        self.assertIs(model.at(a), model.at(c))
        displayed = {e["path"]: e["shape"] for e in model.scene()}
        nominal = metrics(body(model.parts[pid]))
        self.assertAlmostEqual(nominal["extents"][2], 46, delta=1e-4)
        for path, length in [(a, 30), (b, 40), (c, 30)]:
            state = model.at(path)
            self.assertTrue(body(state).isValid())
            self.assertEqual(len(body(state).Solids), 1)
            self.assertEqual(state.installed_length, length)
            self.assertIs(displayed[path], body(state))
            measured = metrics(occurrence(d, path).shape)
            self.assertAlmostEqual(measured["extents"][2], length, delta=1e-4)
            self.assertAlmostEqual(measured["volume"], body(state).Volume, delta=1e-3)
            self.assertLess(measured["mass"], nominal["mass"])
        self.assertEqual(len(list(bodies(d))), 3)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_native_and_step_keep_installed_lengths_and_repeated_product(self):
        d = self.d
        d.commit(spring(d, "Spring", SPRING, lengths=(32, 40, 32)))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "springs.FCStd"
            d.save(path)
            copy = Document.open(path)
            self.addCleanup(copy.close)
            self.assertEqual(d.state(), copy.state())
            step = Path(tmp) / "springs.step"
            copy.export_step(step)
            exchanged, _ = Document.from_step(step)
            self.addCleanup(exchanged.close)
            self.assertEqual(len(exchanged.design), 3)
            by_x = {
                round(pose.o[0]): metrics(body(exchanged.model.at(cid)))["extents"][2]
                for cid, pose in exchanged.active.poses.items()
            }
            self.assertEqual({x: round(v, 3) for x, v in by_x.items()}, {0: 32, 30: 40, 60: 32})

    def test_set_reset_nominal_edit_invalid_and_movement(self):
        d = self.d
        d.parameter("Installed", "length", 30)
        a = d.commit(spring(d, "Spring", SPRING, lengths=("Installed", None)))
        pid = d.model.owners[a]
        b = next(key for key in d.active.poses if key != a)
        old = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Coils"):
            install(d, a, 5)
        self.assertEqual((d.state(), d.depth), old)
        d.parameter("Installed", "length", 35)
        d.commit(actions.move(d, a, Frame((10, 0, 16))))
        self.assertAlmostEqual(
            occurrence(d, a).shape.optimalBoundingBox(False).ZMax, 51, delta=1e-4
        )
        d.commit(edit_nominal(d, pid, {**SPRING, "length": "52 mm"}))
        self.assertAlmostEqual(
            body(d.model.at(b)).optimalBoundingBox(False).ZLength, 52, delta=1e-4
        )
        self.assertAlmostEqual(
            body(d.model.at(a)).optimalBoundingBox(False).ZLength, 35, delta=1e-4
        )
        d.commit(install(d, a))
        self.assertIs(d.model.at(a), d.model.at(b))

    def test_seat_mate_follows_installed_length(self):
        d = self.d
        spring_id = d.commit(spring(d, "Spring", SPRING, lengths=(30,), fixed=True))
        part = d.design[d.model.owners[spring_id]]
        top = part["spring"]["roles"]["result"] + ".UpperSeat"
        cap = d.commit(actions.add_component(d, "Cap"))
        d.commit(actions.constrain(d, "Align", cap, spring_id, "ABS.XY", top))
        self.assertAlmostEqual(d.active.poses[cap].o[2], 30)
        d.commit(install(d, spring_id, 38))
        self.assertAlmostEqual(d.active.poses[cap].o[2], 38)
        d.undo()
        self.assertAlmostEqual(d.active.poses[cap].o[2], 30)

    def test_make_unique_rekeys_installed_member_and_visible_scope_preserves_size(self):
        from exchange.scope import products

        d = self.d
        first = d.commit(spring(d, "Spring", SPRING, lengths=(32, 38)))
        second = next(cid for cid in d.active.poses if cid != first)
        nominal = d.model.owners[first]
        visible = {(first, fid) for fid in d.model.at(first).outputs}
        root, tree, _ = products(d, visible_only=True, visible=visible)
        (member,) = tree[root]["children"]
        height = tree[member["definition"]]["bodies"][0]["shape"].optimalBoundingBox(False).ZLength
        self.assertAlmostEqual(height, 32, delta=1e-4)
        d.commit(actions.make_unique(d, first, "Independent"))
        self.assertNotEqual(d.model.owners[first], nominal)
        self.assertEqual(d.model.owners[second], nominal)
        self.assertEqual(d.model.at(first).installed_length, 32)
        d.commit(install(d, first, 36))
        self.assertEqual(d.model.at(second).installed_length, 38)
