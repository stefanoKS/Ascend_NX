"""Directed wall offsets for an open Extrude, including saved and legacy choices."""
import unittest
from math import dist, pi, sqrt

from FreeCAD import Vector
import Part

from core.cad_values import bounds, point
from core.design import index
from core.model import Document
from modeling.extents.limits_wall import offset_guide
from verification.actions import reopened, roundtrip, undo_redo


def chain(back=False, x=12, y=8):
    points = [[0, 0], [x, 0], [x, y]]
    return dict(type="polyline", closed=False, points=points[::-1] if back else points)


class OpenWallSide(unittest.TestCase):
    def setUp(self):
        self.d = Document("mm")
        self.addCleanup(self.d.close)
        self.plane = self.d.add("plane", "Raised", mode="offset", plane="ABS.XY", distance=5)

    def section(self, *elements, plane=None):
        return self.d.create("sketch", f"Path {self.d.depth}", plane=plane or self.plane,
                             elements=list(elements))

    def wall(self, path, **changes):
        args = dict(section=path, output="Inferred", end=5, offset_mode="Two-Sided",
                    first_offset=0, second_offset=1, offset_follows_vector=True)
        args.update(changes)
        return self.d.create("extrude", f"Wall {self.d.depth}", **args)

    def expect(self, uid, volume, area, extent=None, doc=None):
        shape = (doc or self.d).active.shapes[uid]
        shape.check(True)
        self.assertTrue(shape.isValid())
        self.assertAlmostEqual(shape.Volume, volume)
        self.assertAlmostEqual(shape.Area, area)
        if extent is not None:
            b = bounds(shape)
            actual = (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)
            self.assertLess(dist(actual, extent), 1e-6)
        return shape

    def guide(self, path, uid):
        d = self.d
        args = index(d.design[d.target]["features"])[uid]["args"]
        return offset_guide(d.active.shapes[path], d.active.frames[self.plane],
                            args=args, frames=d.active.frames)

    def reject(self, uid, reason, **changes):
        before = self.d.state(), self.d.depth
        with self.assertRaisesRegex(ValueError, reason):
            self.d.revise(uid, **changes)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_path_and_extrusion_reversal_are_independent(self):
        path = self.section(chain())
        uid = self.wall(path)
        for back, reverse, outer in ((False, False, True), (False, True, False),
                                     (True, False, False), (True, True, True)):
            with self.subTest(back=back, reverse=reverse):
                self.d.revise(path, elements=[chain(back)])
                self.d.revise(uid, reverse=reverse)
                bottom = 0 if reverse else 5
                if outer:
                    self.expect(uid, 105, 262, (0, -1, bottom, 13, 8, bottom+5))
                else:
                    self.expect(uid, 95, 238, (0, 0, bottom, 12, 8, bottom+5))
                anchor, normal = self.guide(path, uid)
                self.assertLess(dist(anchor, (6, 0, 5)), 1e-8)
                self.assertLess(dist(normal, (0, -1 if outer else 1, 0)), 1e-8)

    def test_negative_offsets_and_manual_reverse_do_not_change_the_guide(self):
        path = self.section(chain())
        uid = self.wall(path, first_offset=-1, second_offset=0)
        self.expect(uid, 95, 238)
        self.d.revise(uid, reverse_section=True)
        self.expect(uid, 105, 262)
        self.assertLess(dist(self.guide(path, uid)[1], (0, -1, 0)), 1e-8)
        self.d.revise(uid, offset_mode="Single-Sided", reverse_section=False, second_offset=1)
        self.expect(uid, 105, 262)
        self.d.revise(uid, second_offset=-1)
        self.expect(uid, 95, 238)
        self.reject(uid, "collapse", second_offset=-8)
        self.reject(uid, "switch", offset_follows_vector=1)
        self.reject(uid, "section plane", direction="ABS.X")
        self.expect(uid, 95, 238)

    def test_parent_edit_undo_and_native_reopen(self):
        path = self.section(chain())
        uid = self.wall(path)
        before = self.d.state()
        self.d.revise(path, elements=[chain(x=14, y=9)])
        self.expect(uid, 120, 298, (0, -1, 5, 15, 9, 10))
        undo_redo(self.d, before)
        self.reject(uid, "different", second_offset=0)
        with reopened(self.d) as doc:
            args = index(doc.design[doc.target]["features"])[uid]["args"]
            self.assertIs(args["offset_follows_vector"], True)
            self.assertEqual(args["output"], "Solid")
            self.expect(uid, 120, 298, doc=doc)
            doc.revise(path, elements=[chain(True)])
            self.expect(uid, 95, 238, doc=doc)
            before = doc.state(), doc.depth
            with self.assertRaisesRegex(ValueError, "collapse"):
                doc.revise(path, elements=[chain(True, x=.5)])
            self.assertEqual((doc.state(), doc.depth), before)
            self.expect(uid, 95, 238, doc=doc)

    def test_oblique_two_point_direction_keeps_one_mm_in_the_plane(self):
        start = self.d.add("point", "Tail", xyz=(0, 0, 0))
        end = self.d.add("point", "Tip", xyz=(3, 0, 4))
        path = self.section(chain())
        uid = self.wall(path, point_refs=[start, end])
        shape = self.expect(uid, 84, 236, (0, -1, 5, 16, 8, 9))
        base = [point(v) for v in shape.Vertexes if abs(point(v).z - 5) < 1e-7]
        for corner in ((0, 0, 5), (0, -1, 5), (13, -1, 5), (12, 0, 5)):
            self.assertLess(min(dist(p, corner) for p in base), 1e-7)
        self.assertLess(dist(self.guide(path, uid)[1], (0, -1, 0)), 1e-8)
        self.d.edit(end, xyz=(3, 0, -4))
        self.expect(uid, 76, 214, (0, 0, 1, 15, 8, 5))
        self.assertLess(dist(self.guide(path, uid)[1], (0, 1, 0)), 1e-8)
        roundtrip(self.d)

    def test_arc_width_reverses_at_the_section_not_the_guide(self):
        arc = dict(type="arc", x=0, y=0, radius=10, start=0, end=90)
        path = self.section(arc)
        uid = self.wall(path)
        frame = self.d.active.frames[self.plane]
        self.assertIsNone(offset_guide(self.d.active.shapes[path], frame))
        for clockwise in (False, True):
            element = dict(arc, start=90, end=0) if clockwise else arc
            self.d.revise(path, elements=[element])
            for manual in (False, True):
                self.d.revise(uid, reverse_section=manual)
                anchor, guide = self.guide(path, uid)
                self.assertLess(dist(anchor, (sqrt(50), sqrt(50), 5)), 1e-7)
                self.assertLess(dist(guide, (Vector(1, 1, 0).normalize()
                                             * (-1 if clockwise else 1))), 1e-7)
                small = 10 if clockwise == manual else 9
                band = pi * (2*small+1) / 4
                area = 2*band + 5 * (2 + pi*(2*small+1)/2)
                shape = self.expect(uid, 5*band, area)
                radii = {round(e.Curve.Radius, 7) for e in shape.Edges
                         if isinstance(e.Curve, Part.Circle)}
                self.assertEqual(radii, {small, small+1})

    def test_old_signed_records_and_other_offset_modes_keep_their_sides(self):
        path = self.section(chain())
        legacy = self.d.create("extrude", "Original", section=path, end=5,
                               offset_mode="Two-Sided", first_offset=0, second_offset=1)
        self.expect(legacy, 95, 238)
        self.d.revise(legacy, reverse=True)
        self.expect(legacy, 95, 238, (0, 0, 0, 12, 8, 5))
        self.assertNotIn("offset_follows_vector",
                         index(self.d.design[self.d.target]["features"])[legacy]["args"])
        frame = self.d.active.frames[self.plane]
        self.assertLess(dist(offset_guide(self.d.active.shapes[path], frame)[1], (0, 1, 0)), 1e-8)
        self.assertLess(dist(self.guide(path, legacy)[1], (0, 1, 0)), 1e-8)
        self.expect(self.wall(path, offset_mode="Two offsets"), 95, 238)
        self.expect(self.wall(path, offset_mode="Symmetric", thickness=1), 100, 250)
        self.expect(self.wall(path, offset_mode="Symmetric per side"), 200, 300)
        roundtrip(self.d)

    def test_closed_circle_in_mixed_section_and_revolve_keep_original_sense(self):
        circle = dict(type="circle", x=40, y=0, diameter=10)
        path = self.section(circle, chain())
        uid = self.wall(path)
        for reverse, leg in ((False, 105), (True, 95)):
            self.d.revise(uid, reverse=reverse)
            volumes = sorted(s.Volume for s in self.d.active.shapes[uid].Solids)
            self.assertLess(dist(volumes, (leg, 55*pi)), 1e-7)
        line = self.section(dict(type="line", x=10, y=0, x2=10, y2=8), plane="ABS.XY")
        turn = self.d.create("revolve", "Turn", section=line, axis="ABS.Y", end=90,
                             offset_mode="Two-Sided", first_offset=0, second_offset=1,
                             offset_follows_vector=True)
        self.assertAlmostEqual(self.d.active.shapes[turn].Volume, 38*pi)
        self.d.revise(turn, offset_follows_vector=False)
        self.assertAlmostEqual(self.d.active.shapes[turn].Volume, 38*pi)
