import unittest
from core.units import Quantities
from sketching.modify import modify


class Edits(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Pitch": ("length", "1 in")})
        self.line = dict(type="line", x=0, y=0, x2=10, y2=0)
        self.rect = dict(type="rectangle", x=-2, y=1, width=8, height=5)

    def test_transform_mirror_and_independent_copies(self):
        rotated = modify(self.rect, self.q, "rotate", angle="45 deg")[0]
        self.assertEqual(rotated["type"], "polyline")
        self.assertTrue(rotated["closed"])
        mirror = modify(self.rect, self.q, "mirror", mirror="Y")[0]
        self.assertEqual(mirror["x"], -6)
        copies = modify(self.line, self.q, "linear", dx="Pitch", dy=0, count=3)
        self.assertAlmostEqual(copies[-1]["x2"], 86.2)
        ring = modify(self.line, self.q, "circular", angle="90 deg", count=3)
        self.assertAlmostEqual(ring[-1]["y2"], -10)
        self.assertEqual(self.line["x2"], 10)
        with self.assertRaisesRegex(ValueError, "overlap"):
            modify(self.line, self.q, "circular", angle=90, count=4)

    def test_offset_collapse_and_extension_boundary(self):
        wider = modify(self.rect, self.q, "offset", offset=2)[0]
        self.assertEqual((wider["width"], wider["height"]), (12, 9))
        with self.assertRaisesRegex(ValueError, "collapse"):
            modify(self.rect, self.q, "offset", offset=-3)
        boundary = dict(type="line", x=18, y=-2, x2=18, y2=2)
        result = modify(self.line, self.q, "extend", boundary=boundary)
        self.assertEqual(result[0]["x2"], 18)
        with self.assertRaisesRegex(ValueError, "misses"):
            modify(self.line, self.q, "extend", boundary=dict(boundary, y=1))
