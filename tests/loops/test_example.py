"""The menu example is a native assembly with measured bores, pins and a real drive."""

from math import pi, radians, cos, sin
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from assembly.kinematics import studies
from assembly.kinematics.loops_example import four_bar
from assembly.motion import drive
from core.model import Document


class Example(unittest.TestCase):
    def test_edit_shared_lengths_holes_pins_angle_and_reopen(self):
        d = four_bar()
        self.addCleanup(d.close)
        ids = {item["name"]: uid for uid, item in d.model.occurrences.items()}
        self.assertEqual(d.depth, 0)
        self.assertEqual(d.state(), d.saved)
        self.assertEqual(len(ids), 8)
        self.assertEqual(d.model.owners[ids["Crank"]], d.model.owners[ids["Rocker"]])
        pin = ids["Right upper pin"]
        self.assertEqual(len(d.model.uses(d.model.owners[pin])), 4)
        self.assertEqual(len(studies.options(d)), 8)
        blank = studies.placed_body(d.model, ids["Base"])
        self.assertAlmostEqual(blank.Volume, (110 * 22 + pi * (11**2 - 2 * 5.1**2)) * 5)
        for name in ("Crank", "Rocker", "Coupler"):
            self.assertEqual(d.active.freedom[ids[name]], 0)
        d.parameter("InputAngle", "angle", 65)
        d.parameter("ArmLength", "length", 70)
        d.parameter("Thickness", "length", 6)
        d.parameter("Span", "length", 120)
        self.assertAlmostEqual(d.model.world[pin].o[0], 120 + 70 * cos(radians(65)))
        self.assertAlmostEqual(d.model.world[pin].o[1], 70 * sin(radians(65)))
        self.assertAlmostEqual(d.model.world[pin].o[2], 6)
        self.assertAlmostEqual(d.model.world[ids["Coupler"]].o[2], 12)
        self.assertAlmostEqual(studies.placed_body(d.model, pin).BoundBox.ZLength, 12)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Linkage.FCStd")
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            self.assertAlmostEqual(opened.model.world[pin].o[0], 120 + 70 * cos(radians(65)))
            hinge = next(m for m in opened.design[opened.target]["mates"] if m["name"] == "Input")
            opened.commit(drive(opened, hinge["id"], remove=True))
            self.assertEqual(opened.active.freedom[ids["Crank"]], 1)
