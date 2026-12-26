"""Screw coupling, multi-turn travel and the integrated linear stage."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtWidgets import QApplication

from assembly.motion import drive
from assembly.kinematics.stage_example import stage
from core.design import index
from core.inspect_design import interference, bodies
from core.model import Document
from ui.window import Window
from .test_motion import rig


class Screw(unittest.TestCase):
    def setUp(self):
        self.d = d = Document()
        self.addCleanup(d.close)
        self.ids, (self.hinge, self.gear, self.slide, self.other) = rig(d)
        d.parameter("Turn", "angle", "900 deg")
        d.commit(drive(d, self.hinge, value="Turn"))

    def test_lead_limits_reverse_rigid_pose_and_undo(self):
        d = self.d
        before = d.state()
        c = drive(
            d,
            self.slide,
            "Screw",
            source=self.hinge,
            pitch="0.25 in",
            starts=2,
            phase="4 mm",
            minimum=-50,
            maximum=40,
        )
        self.assertEqual(d.state(), before)
        self.assertAlmostEqual(c.model.parts[d.target].poses[self.ids[2]].o[2], 35.75)
        d.commit(c)
        self.assertEqual(d.active.freedom[self.ids[2]], 0)
        saved = d.state()
        for invalid in (
            dict(starts=1.5),
            dict(starts=-1),
            dict(pitch=0),
            dict(pitch="1 deg"),
            dict(pitch=3, maximum=7),
        ):
            with self.assertRaises(ValueError):
                drive(d, self.slide, "Screw", source=self.hinge, **invalid)
            self.assertEqual(d.state(), saved)
        with self.assertRaisesRegex(ValueError, "travel limit"):
            d.parameter("Turn", "angle", "1080 deg")
        d.commit(drive(d, self.slide, "Screw", source=self.hinge, pitch=3, reverse=True))
        self.assertAlmostEqual(d.active.motion_values[self.slide], -7.5)
        d.undo()
        self.assertEqual(d.state(), saved)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_angle_table_interpolation_endpoint_chain_and_reopen(self):
        d = self.d
        profile = [["-360 deg", "-1 cm"], [0, 0], [720, "1 in"], [1080, "30 mm"]]
        d.commit(drive(d, self.slide, "Screw", source=self.hinge, profile=profile, phase=2))
        self.assertAlmostEqual(d.active.motion_values[self.slide], 29.7)
        d.commit(drive(d, self.other, "Cable", source=self.slide, ratio=2, phase=60))
        self.assertAlmostEqual(d.active.motion_values[self.other], 0.6)
        saved = d.state()
        for bad in (
            [],
            [[0, 0]],
            [[0, 1], [720, 2]],
            [[0, 1], [0, 2]],
            [[0, 1], [1080]],
            [[0, 1], ["2 cm", 2]],
        ):
            with self.assertRaises(ValueError):
                drive(d, self.slide, "Screw", source=self.hinge, profile=bad)
            self.assertEqual(d.state(), saved)
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "screw.FCStd"
            d.save(target)
            loaded = Document.open(target)
            self.addCleanup(loaded.close)
            self.assertEqual(loaded.state(), d.state())
            for a, x in ((-360, -8), (0, 2), (360, 14.7), (1080, 32)):
                loaded.parameter("Turn", "angle", a)
                self.assertAlmostEqual(loaded.active.motion_values[self.slide], x)
            with self.assertRaisesRegex(ValueError, "outside"):
                loaded.parameter("Turn", "angle", 1080.1)
            self.assertAlmostEqual(loaded.active.motion_values[self.slide], 32)

    def test_stage_stroke_shared_geometry_and_transfer(self):
        d = stage()
        self.addCleanup(d.close)
        parts = {d.model.label(p): p for p in d.model.owners if p}
        self.assertEqual(len(parts), 7)
        self.assertEqual(len(d.model.parts), 6)
        for left, right in (("Support L", "Support R"), ("Front rail", "Rear rail")):
            self.assertEqual(d.model.owners[parts[left]], d.model.owners[parts[right]])
        self.assertAlmostEqual(d.active.poses[parts["Saddle"]].o[0], 25.5)
        self.assertEqual(d.depth, 0)
        for turns in (0, -9.5, 9.5, 2.125):
            d.parameter("Turns", "scalar", turns)
            self.assertAlmostEqual(d.active.poses[parts["Saddle"]].o[0], turns * 6)
            self.assertAlmostEqual(d.active.poses[parts["Drive"]].x[2], math.sin(math.tau * turns))
            self.assertEqual({a[2] for a in interference(d)}, {"Contact"})
        with self.assertRaisesRegex(ValueError, "travel limit"):
            d.parameter("Turns", "scalar", 10)
        d.parameter("RailDia", "length", "13 mm")
        for name in ("Front rail", "Rear rail"):
            ((_, _, bar, _),) = [r for r in bodies(d) if r[1].startswith(name)]
            self.assertAlmostEqual(bar.Volume, 198 * math.pi * 6.5**2, 6)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "linear.FCStd"
            d.save(path)
            loaded = Document.open(path)
            self.addCleanup(loaded.close)
            self.assertEqual(loaded.state(), d.state())
            loaded.parameter("Turns", "scalar", -3.5)
            self.assertAlmostEqual(loaded.active.poses[parts["Saddle"]].o[0], -21)
            target = path.with_suffix(".step")
            loaded.export_step(target, schema="AP242", units="in")
            imported, info = Document.from_step(target)
            self.addCleanup(imported.close)
            self.assertEqual(
                (len(imported.model.parts), len(imported.model.occurrences), info["solids"]),
                (6, 7, 8),
            )
            self.assertEqual(imported.design[imported.target]["mates"], [])
            self.assertTrue(
                any(math.dist(f.o, (-21, 0, 34)) < 1e-6 for f in imported.model.world.values())
            )


class DriveUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        d = self.d = Document()
        self.ids, (self.hinge, _, self.slide, _) = rig(d)
        self.w = Window(d)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def test_named_inputs_and_reedit(self):
        w, d = self.w, self.d
        w.select(self.hinge)
        w.command("joint_driver")
        p = w.editor
        p.set_value("value", "Input = 450 deg")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.ok.click()
        before = d.state()
        w.select(self.slide)
        w.search("screw joint")
        p = w.editor
        self.assertEqual(p.kind, "screw_coupler")
        p.set_value("source", self.hinge)
        p.set_value("pitch", "P = 3 mm")
        p.set_value("starts", "Flutes = 2")
        p.set_value("maximum", "7 mm")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("maximum", "MaxTravel = 10 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[d.target].motion_values[self.slide], 7.5)
        self.assertEqual(d.state(), before)
        w.cancel()
        self.assertEqual(d.state(), before)
        w.select(self.slide)
        w.command("screw_coupler")
        p = w.editor
        p.set_value("source", self.hinge)
        p.set_value("method", "Displacement table")
        p.set_value("pitch", "Ignore = 6 mm")
        p.set_value("profile", [[0, 0], [360, 5], [720, "Stroke = 9 mm"]])
        self.assertAlmostEqual(p.change.model.parts[d.target].motion_values[self.slide], 6)
        p.ok.click()
        self.assertEqual(set(d.meta["parameters"]), {"Input", "Stroke"})
        self.assertNotIn("pitch", index(d.design[d.target]["mates"])[self.slide]["motion"])
        w.select(self.slide)
        w.command("screw_coupler")
        p = w.editor
        self.assertEqual(p.value("method"), "Displacement table")
        self.assertEqual(p.value("profile")[-1], ["720", "Stroke"])
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        w.cancel()
        w.command("undo")
        self.assertEqual(d.state(), before)

    def test_file_menu_and_selected_driver(self):
        self.d.saved = self.d.state()
        self.w.command("linear_stage")
        d = self.w.doc
        self.assertEqual(len(d.model.parts), 6)
        self.assertIn("Turns", self.w.prompt.text())
        slide = next(m["id"] for m in d.design[d.target]["mates"] if m["kind"] == "Slide")
        self.w.select(slide)
        self.w.command("screw_coupler")
        p = self.w.editor
        self.assertEqual(p.value("pitch"), "Pitch")
        self.assertIn("25.5", p.feedback.text())
        p.set_value("reverse", True)
        self.assertAlmostEqual(p.change.model.parts[d.target].motion_values[slide], -25.5)
        p.ok.click()
        self.assertAlmostEqual(d.active.motion_values[slide], -25.5)
        self.w.command("undo")
        self.assertAlmostEqual(d.active.motion_values[slide], 25.5)
