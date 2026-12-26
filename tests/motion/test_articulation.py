"""Joint and expression sweeps use the real solver without writing intermediate poses."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component, constrain, move
from assembly.kinematics.articulation import Study
from assembly.kinematics.loops_example import four_bar
from assembly.motion import drive
from assembly.kinematics.stage_example import stage
from core.design import index
from core.frames import Frame
from core.model import Document
from ui.window import Window
from .test_motion import rig


class Solved(unittest.TestCase):
    def use(self, d):
        self.addCleanup(d.close)
        return d

    def test_direct_joint_span_units_limits_undo_and_reopen(self):
        d = self.use(Document("in"))
        ids, (h, _, s, _) = rig(d)
        d.commit(drive(d, h, value="0.5 rad", minimum="-1 rad", maximum="4 rad"))
        d.commit(drive(d, s, "Screw", source=h, pitch="0.2 in", starts=2))
        a = Study(d)
        key = "J/" + h
        self.assertEqual(a.selected(ids[2] + "@surface"), key)
        self.assertEqual(a.inputs[key].span(d), ("0.5 rad", "4 rad"))
        before = d.state()
        val, c = a.sample(key, "0 deg", "360 deg", 4, 2)
        self.assertAlmostEqual(val, math.pi)
        self.assertAlmostEqual(a.position(c, ids[2], ["0", "0", "1 in"])[2], 30.48)
        self.assertEqual(before, d.state())
        with self.assertRaisesRegex(ValueError, "Joint 1.*travel limit"):
            a.sample(key, 0, "360 deg", 4, 4)
        with self.assertRaisesRegex(ValueError, "angle"):
            a.sample(key, "2 mm", 0, 1, 1)
        for n, k in ((0, 0), (2, 3), (2, -1), (3.5, 2), (10001, 0)):
            with self.assertRaises(ValueError):
                a.sample(key, 0, 1, n, k)
        d.commit(c)
        formula = index(d.design[d.target]["mates"])[h]["motion"]
        self.assertEqual((formula["maximum"], formula["minimum"]), ("4 rad", "-1 rad"))
        self.assertTrue(formula["value"].endswith(" rad"))
        with self.assertRaisesRegex(ValueError, "changed"):
            a.sample(key, 0, 1, 4, 0)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Travel.FCStd"
            d.save(path)
            b = self.use(Document.open(path))
            self.assertAlmostEqual(b.active.motion_values[s], 5.08)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_free_hinge_and_slide_start_at_existing_pose(self):
        d = self.use(Document())
        ids, (h, _, s, _) = rig(d)
        d.commit(move(d, ids[0], Frame().offset((0, 0, 0), (0, 0, -0.72))))
        d.commit(move(d, ids[2], Frame((0, 0, 20))))
        study = Study(d)
        a = study.inputs[study.selected(h)]
        b = study.inputs[study.selected(ids[2])]
        self.assertTrue(a.new_drive and b.new_drive)
        self.assertAlmostEqual(a.value, -0.72)
        self.assertAlmostEqual(b.value, 20)
        for i, source in ((0, a), (2, b)):
            _, c = study.sample(source.key, *source.span(d), 9, 0)
            f, g = d.active.poses[ids[i]], c.model.parts[d.target].poses[ids[i]]
            self.assertLess(math.dist(f.x, g.x), 1e-9)
            self.assertLess(math.dist(f.o, g.o), 1e-9)
            self.assertEqual(d.active.freedom[ids[i]], 1)
            self.assertEqual(c.model.parts[d.target].freedom[ids[i]], 0)

    def test_nested_formula_and_connected_four_bar(self):
        d = self.use(four_bar())
        d.parameter("A", "angle", "10 deg")
        d.parameter("InputAngle", "angle", "4 * A")
        trial = Study(d)
        self.assertNotIn("P/InputAngle", trial.inputs)
        self.assertEqual(next(iter(trial.inputs)), "P/A")
        for k in range(3):
            _, c = trial.sample("P/A", "10 deg", "20 deg", 2, k)
            self.assertAlmostEqual(
                c.result.quantities.read("InputAngle", "angle"), math.radians(40 + 20 * k)
            )
            solved = c.model.parts[d.target]
            self.assertAlmostEqual(
                next(iter(solved.motion_values.values())), math.radians(40 + 20 * k)
            )
        self.assertEqual(d.meta["parameters"]["InputAngle"][1], "4 * A")

    def test_overlap_stops_only_penetration_at_samples(self):
        d = self.use(Document())
        d.create("block", "Top", length=8, width=8, height=3, z=10)
        slider = d.commit(add_component(d, "Shoe"))
        d.make_work_part(slider)
        d.create("block", "Foot", length=5, width=5, height=3)
        d.make_work_part("")
        mid = d.commit(constrain(d, "Slide", slider))
        study = Study(d)
        before = d.state()
        study.sample("J/" + mid, 0, 14, 14, 7, check_overlap=True)
        with self.assertRaisesRegex(ValueError, "Overlap.*Top.*Foot"):
            study.sample("J/" + mid, 0, 14, 14, 9, check_overlap=True)
        study.sample("J/" + mid, 0, 14, 14, 9)
        study.sample("J/" + mid, 0, 14, 14, 14, check_overlap=True)
        self.assertEqual(d.state(), before)

    def test_offset_trace_uses_local_axes_and_work_occurrence(self):
        d = self.use(Document())
        parent = d.commit(
            add_component(
                d, "Bench", frame=Frame((20, 10, 50)).offset((0, 0, 0), (math.pi / 2, 0, 0))
            )
        )
        d.make_work_part(parent)
        ids, (hinge, *_) = rig(d)
        d.commit(drive(d, hinge, value=0))
        a = Study(d)
        path = parent + "/" + ids[0]
        self.assertEqual(a.selected(path + "@cap"), "J/" + hinge)
        val, c = a.sample(a.selected(path), 0, 180, 2, 1)
        self.assertAlmostEqual(val, math.pi / 2)
        self.assertLess(math.dist(a.position(c, path, [10, 0, 0]), (0, 10, 0)), 1e-8)
        for invalid, xyz in (("missing", [0, 0, 0]), (path, [0, 0]), (path, [0, "3 deg", 0])):
            with self.assertRaises(ValueError):
                a.position(c, invalid, xyz)


class PlaybackUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def open(self, d):
        w = self.w = Window(d)
        w.resize(1420, 890)
        w.show()
        self.app.processEvents()
        w.view.fit()
        return w

    def tearDown(self):
        w = self.w
        w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        self.app.processEvents()

    def test_stage_scrub_limit_recover_formula_undo_cancel_and_reopen(self):
        w = self.open(stage())
        d = w.doc
        before = d.state()
        m = {r["name"]: r["id"] for r in d.design[d.target]["mates"]}
        path = next(k for k in d.model.owners if k and d.model.label(k) == "Saddle")
        w.select(m["Saddle travel"])
        w.search("animate joint")
        p = w.editor
        self.assertEqual((p.kind, p.value("source")), ("play_motion", "P/Turns"))
        p.set_value("trace", path)
        p.set_value("point", [0, 0, 19])
        p.set_value("first", "0")
        p.set_value("last", "10")
        p.count.setValue(10)
        for i in range(10):
            p.slider.setValue(i)
        w.view.grab()
        self.assertEqual(len(p.trace.points), 10)
        self.assertEqual(p.trace.points[9], (54, 0, 53))
        self.assertIn("54 mm", p.joints.text())
        p.last.click()
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("travel limit", p.feedback.text())
        self.assertEqual((p.last_step, p.trace.index), (9, 9))
        self.assertEqual(d.state(), before)
        p.recover.click()
        self.assertEqual(p.slider.value(), 9)
        QTest.mouseClick(p.ok, Qt.LeftButton)
        self.assertIsNone(w.view.motion_trace)
        self.assertEqual(d.meta["parameters"]["Turns"][1], "9")
        self.assertEqual(
            index(d.design[d.target]["mates"])[m["Handwheel"]]["motion"]["value"], "Turns * 360 deg"
        )
        with TemporaryDirectory() as tmp:
            path_file = Path(tmp) / "Driven.FCStd"
            d.save(path_file)
            other = Document.open(path_file)
            try:
                self.assertAlmostEqual(other.active.poses[path].o[0], 54)
            finally:
                other.close()
        w.command("undo")
        self.assertEqual(before, d.state())
        w.command("play_motion")
        p = w.editor
        p.set_value("source", "J/" + m["Handwheel"])
        p.last.click()
        self.assertIsNotNone(p.change)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Preview only", p.feedback.text())
        p.apply_now(True)
        self.assertIs(w.editor, p)
        p.cancel.click()
        self.assertEqual(before, d.state())

    def test_timer_play_pause_loop_retrace_and_close_no_commit(self):
        d = Document()
        _, (hinge, *_) = rig(d)
        d.commit(drive(d, hinge, value=0))
        w = self.open(d)
        before = d.state()
        w.command("play_motion")
        p = w.editor
        p.count.setValue(3)
        p.delay.setValue(0)
        p.run.click()
        for _ in range(50):
            if not p.playing:
                break
            QTest.qWait(20)
        self.assertFalse(p.playing)
        self.assertEqual(p.slider.value(), 3)
        p.delay.setValue(5000)
        p.set_value("mode", "Retrace")
        p.run.click()
        steps = []
        for _ in range(6):
            p.advance()
            steps.append(p.slider.value())
        self.assertEqual(steps, [2, 1, 0, 1, 2, 3])
        p.run.click()
        self.assertFalse(p.timer.isActive())
        p.set_value("mode", "Loop")
        p.run.click()
        for _ in range(4):
            p.advance()
        self.assertEqual(p.slider.value(), 0)
        w.cancel()
        self.assertFalse(p.playing)
        self.assertEqual(before, d.state())

    def test_empty_free_new_commit_and_stale_rejection(self):
        w = self.open(Document())
        w.command("play_motion")
        self.assertFalse(w.editor.run.isEnabled())
        w.cancel()
        d = w.doc
        _, (_, _, slide, _) = rig(d)
        w.sync()
        w.select(slide)
        w.command("play_motion")
        p = w.editor
        self.assertEqual(p.value("source"), "J/" + slide)
        self.assertEqual(p.ok.text(), "Add driver")
        p.set_value("last", "1 in")
        p.last.click()
        p.ok.click()
        self.assertEqual(d.active.motion_values[slide], 25.4)
        w.command("play_motion")
        p = w.editor
        d.parameter("Changed", "length", 1)
        p.last.click()
        self.assertIsNone(p.change)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Stale", p.feedback.text())
