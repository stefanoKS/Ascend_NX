"""Controlled binocular geometry including the finite zero-disparity plane."""

from math import dist
import unittest
from PySide6.QtGui import QImage, QColor

from core.frames import ABS
from immersive.stereo import Rig, anaglyph


class Optics(unittest.TestCase):
    def test_zero_depth_and_signed_disparity(self):
        rig = Rig(focus=(10, 20, 30), radius=100, scale=2, separation=0.1, distance=3)
        a, b = rig.eye(-1, 600, 400), rig.eye(1, 600, 400)
        for point in ((10, 20, 30), (30, 12, 30), (3, 20, 30)):
            self.assertLess(dist(a.project(point).toTuple(), b.project(point).toTuple()), 1e-9)
        # With a 10 mm baseline and 300 mm eye distance, +60 mm produces
        # crossed disparity of 2 * 10 * (300/240 - 1) = 5 pixels.
        for z, expected in [(60, 5), (-75, -4)]:
            p = (8, 6, 30 + z)
            self.assertAlmostEqual(a.project(p).x() - b.project(p).x(), expected)
            self.assertAlmostEqual(a.project(p).y(), b.project(p).y())
        rig.convergence = 0.6
        a, b = rig.eye(-1, 600, 400), rig.eye(1, 600, 400)
        self.assertAlmostEqual(a.project((8, 6, 90)).x(), b.project((8, 6, 90)).x())

    def test_fit_orbit_zoom_and_invalid_camera(self):
        points = [(x, y, z) for x in (-100, 100) for y in (50, 60) for z in (22, 44)]
        rig = Rig()
        rig.orbit(36, 63)
        rig.turn(-20)
        self.assertNotEqual(rig.camera, ABS)
        rig.fit(points, 500, 360)
        for side in (-1, 1):
            view = rig.eye(side, 500, 360)
            for pt in points:
                x, y = view.project(pt).toTuple()
                self.assertTrue(0 < x < 500 and 0 < y < 360)
        before = rig.eye(-1, 500, 360).project(points[5])
        rig.zoom(2, (before.x() - 250, before.y() - 180))
        self.assertLess(
            dist(before.toTuple(), rig.eye(-1, 500, 360).project(points[5]).toTuple()), 1e-8
        )
        rig.separation = 0
        self.assertEqual(rig.eye(-1, 500, 360).focus, rig.eye(1, 500, 360).focus)
        rig.distance = 0.2
        with self.assertRaises(ValueError):
            rig.eye(-1, 500, 360)

    def test_red_cyan_channels(self):
        a = QImage(4, 5, QImage.Format_RGBA8888)
        b = a.copy()
        a.fill(QColor(210, 210, 210))
        b.fill(QColor(20, 20, 20))
        self.assertEqual(anaglyph(a, b).pixelColor(1, 1).getRgb(), (210, 20, 20, 255))
        self.assertEqual(anaglyph(b, a).pixelColor(1, 1).getRgb(), (20, 210, 210, 255))
        with self.assertRaises(ValueError):
            anaglyph(a, QImage())
