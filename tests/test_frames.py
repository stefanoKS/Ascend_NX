import unittest
from math import pi

from core.frames import ABS, Frame, basis, between
from core.units import Quantities


class BasisChecks(unittest.TestCase):
    def test_composition(self):
        f = ABS.offset((100, 20, 5), (0, 0, pi / 2))
        for a, b in zip(f.point((10, 4, 2)), (96, 30, 7)):
            self.assertAlmostEqual(a, b)
        self.assertAlmostEqual(f.local_vector((0, 1, 0))[0], 1)
        self.assertAlmostEqual(f.local_point((96, 30, 7))[1], 4)
        self.assertEqual(ABS, Frame())
        self.assertEqual(f.offset((1, 0, 0), (0, 0, 0)).o, (100, 21, 5))

    def test_bad_basis(self):
        with self.assertRaises(ValueError):
            basis((0, 0, 0), (1, 0, 0), (1, 1e-11, 0))
        with self.assertRaises(ValueError):
            between((1e9, 0, 0), (1e9, 1e-4, 0), "Small delta")
        with self.assertRaises(ValueError):
            Frame(z=(0, 0, -1))

    def test_quantities(self):
        q = Quantities("in", {"span": ("length", "1 in + 2 mm"), "tilt": ("angle", "90°")})
        self.assertAlmostEqual(q.read("span/2", "length"), 13.7)
        self.assertAlmostEqual(q.read("2*tilt", "angle"), pi)
        for bad in ("span+tilt", "span*span", "1 ft", "open('x')", "1/0", "1e164"):
            with self.assertRaises(ValueError):
                q.read(bad, "length")
        with self.assertRaises(ValueError):
            Quantities("mm", {"l": ("length", "h"), "h": ("length", "l")})
