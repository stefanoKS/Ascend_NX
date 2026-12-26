"""Board-local manufacturing geometry and native associativity."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import Part
from FreeCAD import Vector

from core.frames import ABS
from core.model import Document
from core.units import Quantities
from modeling.sections import placed
from pcb.kernel import build


class BoardGeometry(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Gauge": ["length", "0.05 in"]})
        self.f = ABS.offset((40, -12, 18), (pi / 2, 0, pi / 3))
        self.shapes = {}

    def board(self, **args):
        s, report, lines = build("pcb_layout", args, self.q, {"plane": self.f}, self.shapes)
        self.assertTrue(s.isValid())
        for body in s.Solids:
            body.check(True)
            self.assertTrue(body.isClosed())
        return s, report, lines

    def test_drilled_substrate_and_top_and_bottom_standoff(self):
        components = [dict(offset=0.3), dict(side="BOTTOM", ref="U2", offset=0.5)]
        holes = [{}, dict(ref="U1", use="PIN", x=20, y=20, diameter=1, plating="PTH")]
        shape, r, guides = self.board(thickness="Gauge", components=components, holes=holes)
        self.assertIsNone(guides)
        self.assertEqual(len(shape.Solids), 3)
        pcb, top, bottom = shape.Solids
        self.assertAlmostEqual(r["board_volume"], (80 * 50 - pi * 2.5) * 1.27)
        self.assertAlmostEqual(pcb.Volume, r["board_volume"])
        self.assertFalse(pcb.isInside(Vector(5, 5, 0.5), 1e-7, False))
        self.assertTrue(pcb.isInside(Vector(7, 5, 0.5), 1e-7, False))
        self.assertAlmostEqual(top.BoundBox.ZMin, 1.57)
        self.assertAlmostEqual(bottom.BoundBox.ZMax, -0.5)
        self.assertAlmostEqual(top.Volume, 240)
        self.assertAlmostEqual(bottom.Volume, 240)
        self.assertEqual(r["layout"]["holes"][1]["ref"], "U1")

    def test_keepout_side_height_and_clearance_on_true_footprints(self):
        opts = dict(components=[dict(offset=0.3)])
        _, r, g = self.board(
            **opts, keepouts=[dict(x=20, side="TOP", height=3.3), dict(x=20, side="BOTTOM")]
        )
        self.assertEqual(r["issues"], [])
        self.assertEqual(len(g.Wires), 3)
        with self.assertRaisesRegex(ValueError, "exceeds"):
            self.board(**opts, keepouts=[dict(x=20, height=3.25)])
        _, r, _ = self.board(**opts, keepouts=[dict(x=20, height=3.25)], strict=False)
        self.assertIn("U1", r["issues"][0])
        self.board(components=[{}, dict(ref="U2", x=31)], clearance=1)
        with self.assertRaisesRegex(ValueError, "clearance"):
            self.board(components=[{}, dict(ref="U2", x=31)], clearance=1.1)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            self.board(components=[{}, dict(ref="U2", x=29)])
        self.board(components=[{}, dict(ref="U2", offset=4)], clearance=0.9)
        # These parallel envelopes have overlapping bounding boxes and separated interiors.
        self.board(components=[dict(angle=45), dict(ref="U2", x=13, y=27, angle=45)], clearance=1)

    def test_oblique_support_local_profile_and_placement(self):
        self.shapes["path"] = placed(Part.makePlane(50, 30).OuterWire, self.f)
        shape, r, g = self.board(
            mode="Sketch",
            section="path",
            plane="plane",
            x=5,
            y=-8,
            angle=30,
            offset=3,
            keepouts=[{}],
        )
        expected = self.f.offset((5, -8, 3), (0, 0, pi / 6))
        self.assertEqual(r["frame"], expected)
        self.assertAlmostEqual(shape.Volume, 50 * 30 * 1.6)
        self.assertTrue(shape.isInside(Vector(*expected.point((15, 10, 1))), 1e-7, False))
        self.assertEqual(len(g.Wires), 2)
        self.assertEqual(set(r["dimensions"]), {"thickness"})
        for point, expected_z in zip(r["dimensions"]["thickness"], (0, 1.6)):
            self.assertAlmostEqual(expected.local_point(point)[2], expected_z)
        with self.assertRaisesRegex(ValueError, "board plane"):
            self.board(mode="Sketch", section="path")

    def test_hole_intersections_ambiguous_references_and_bounds(self):
        for args in [
            dict(holes=[dict(x=1)]),
            dict(holes=[dict(x=1.5)]),
            dict(holes=[dict(x=100)]),
            dict(holes=[{}, dict(x=8)]),
            dict(holes=[dict(ref="U4")]),
            dict(holes=[dict(diameter=0)]),
            dict(holes=[{}] * 501),
            dict(components=[dict(ref="NOREFDES")]),
            dict(components=[{}, dict(ref="u1")]),
            dict(components=[{}, dict(ref="U2", x=50, height=1)]),
            dict(components=[dict(offset=-1)]),
            dict(components=[dict(x=2)]),
            dict(components=[dict(status="UNPLACED")]),
            dict(components=[dict(properties=[1])]),
            dict(keepouts=[dict(height=-1)]),
            dict(keepouts=[dict(side="LEFT")]),
            dict(clearance=-1),
            dict(plane="gone"),
            dict(thickness=0),
            dict(mode="Outline", outline=[[[0, 0, 0], [1, 5, 0], [3, 4, 0]]]),
            dict(mode="Outline", outline=[[[0, 0, 0], [4, 0, 360]], [[20, 0, 0], [21, 0, 360]]]),
        ]:
            with self.subTest(case=str(args)[:90]), self.assertRaises(ValueError):
                self.board(**args)

    def test_sketch_cutouts_edit_rollback_saved_state_and_step_solids(self):
        d = Document()
        self.addCleanup(d.close)

        def elements(width):
            return [
                dict(type="rectangle", width=width, height=40),
                dict(type="circle", x=7, y=6, diameter=6),
            ]

        source = d.create("sketch", "Boundary", elements=elements(60))
        uid = d.create(
            "pcb_layout",
            "Controller",
            mode="Sketch",
            section=source,
            components=[{}, dict(ref="U2", x=40, side="BOTTOM", offset=1)],
            holes=[dict(x=22)],
            keepouts=[dict(x=52, height=1)],
        )
        self.assertEqual(d.active.parents[uid], [source])
        self.assertEqual(set(d.active.outputs), {uid})
        self.assertIn(uid, d.active.decorations)
        before = d.state(), d.depth
        for change in (dict(holes=[dict(x=7)]), dict(components=[dict(x=8, y=8)])):
            with self.assertRaises(ValueError):
                d.revise(uid, **change)
            self.assertEqual((d.state(), d.depth), before)
        d.revise(source, elements=elements(75))
        self.assertAlmostEqual(d.active.boards[uid]["board_volume"], (75 * 40 - 11.25 * pi) * 1.6)
        d.undo()
        self.assertEqual(before[0], d.state())
        d.revise(uid, thickness=2.1)
        with TemporaryDirectory() as tmp:
            native = Path(tmp, "Controller.FCStd")
            d.save(native)
            fresh = Document.open(native)
            self.addCleanup(fresh.close)
            self.assertEqual(fresh.active.boards[uid]["layout"], d.active.boards[uid]["layout"])
            fresh.revise(source, elements=elements(70))
            self.assertAlmostEqual(fresh.active.boards[uid]["size"][0], 70)
            step = Path(tmp, "Controller.step")
            fresh.export_step(step)
            check, _ = Document.from_step(step)
            self.addCleanup(check.close)
            pieces = sorted(s.Volume for item in check.model.scene() for s in item["shape"].Solids)
            self.assertEqual(len(pieces), 3)
            self.assertAlmostEqual(pieces[2], (70 * 40 - 11.25 * pi) * 2.1, places=4)
            self.assertAlmostEqual(pieces[0], 240, places=5)
            self.assertAlmostEqual(pieces[1], 240, places=5)
