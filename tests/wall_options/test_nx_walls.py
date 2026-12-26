"""P05 B0. Measure new wall settings in synthetic solids and native histories."""

from math import asin, atan, isclose, pi, radians, sin, tan
import os
from pathlib import Path
from uuid import uuid4

import Part
from FreeCAD import Vector

from core.cad_values import bounds, center_of_mass
from core.frames import along
from core.geometry_datums import edge_token
from core.model import Document
from core.units import Quantities
from detailing.wall_kernel import build
from detailing.wall_shell_lips import lips
from tests.accept_curves.actions import NativeCase
from verification.actions import undo_redo


def reopen(case, doc, check):
    path = Path(os.environ["FREECAD_USER_HOME"]) / ("walls-" + uuid4().hex + ".FCStd")
    before = doc.state()
    try:
        doc.host.saveCopy(str(path))
        other = Document.open(path)
        try:
            case.assertEqual(other.state(), before)
            check(other)
        finally:
            other.close()
    finally:
        path.unlink(missing_ok=True)
    case.assertEqual(doc.state(), before)


def rounded(radius=3):
    box = Part.makeBox(40, 30, 10)
    edge = next(e for e in box.Edges if center_of_mass(e).x == 40 and center_of_mass(e).z == 10)
    return box.makeFillet(radius, [edge])


def at(shape, xyz):
    i = next(i for i, e in enumerate(shape.Edges, 1)
             if (center_of_mass(e) - Vector(*xyz)).Length < 1e-7)
    return edge_token(shape, f"Edge{i}")


def inside(shape, x, y, z):
    return shape.isInside(Vector(x, y, z), 1e-7, False)


def slope(degrees):
    return tan(radians(degrees))


class WallOptions(NativeCase):
    def rejected(self, action, message):
        state = self.d.state(), self.d.depth
        with self.assertRaisesRegex(ValueError, message):
            action()
        self.assertEqual((self.d.state(), self.d.depth), state)

    def stock(self):
        return self.new("block", length=40, width=30, height=10)

    def test_tangent_lip_shelf_flush_and_edit(self):
        b = self.fixture(rounded())
        m = self.new("shell", target=b, face=["Top"], thickness=2, tolerance=".001 mm",
                     tangent_edges="Extend shelf face")
        undo_redo(self.d, self.before)
        expected = 12000 - 3**2 * 30 * (1 - pi / 4) - (36 * 6 - (1 - pi / 4)) * 26 - 35 * 2 * 26
        self.assertAlmostEqual(self.shape(m).Volume, expected)
        self.assertTrue(inside(self.shape(m), 37.5, 16, 9))
        self.assertFalse(inside(self.shape(m), 36.9, 16, 9))
        self.rejected(lambda: self.d.revise(m, tangent_edges="Extend tangent face"), "outward")
        self.change(m, outward=True)
        self.assertAlmostEqual(bounds(self.shape(m)).ZMax, 12)
        shelf = self.shape(m).Volume
        self.change(m, tangent_edges="Extend tangent face")
        self.assertAlmostEqual(bounds(self.shape(m)).ZMax, 10)
        self.assertLess(self.shape(m).Volume, shelf)
        self.assertTrue(self.shape(m).isClosed())
        reopen(self, self.d, lambda other: self.assertAlmostEqual(
            other.active.shapes[m].Volume, self.shape(m).Volume))

    def test_patch_retains_exterior_round_and_opens_cavity(self):
        b = self.fixture(rounded(1))
        m = self.new("shell", target=b, face=["Top"], thickness=2, patches=True)
        self.assertAlmostEqual(self.shape(m).Volume, self.shape(b).Volume - 36 * 26 * 8)
        self.assertEqual(len([f for f in self.shape(m).Faces if isinstance(f.Surface, Part.Cylinder)]), 1)
        self.rejected(lambda: self.d.revise(m, patches=False), "round")
        self.change(m, face=[], closed=True)
        self.assertAlmostEqual(self.shape(m).Volume, self.shape(b).Volume - 36 * 26 * 6)
        self.assertEqual(len(self.shape(m).Shells), 2)
        self.rejected(lambda: self.d.revise(m, tolerance=2), "tolerance")
        self.rejected(lambda: self.d.revise(m, thickness=7), "Wall|wall|solid|cavity|offset")

    def test_taper_tangent_to_fillet_preserves_radius(self):
        b = self.fixture(rounded())
        m = self.new("draft", target=b, face=["Right", "Unique Cylinder", "Top"],
                     angle=6, reference="Tangent to Face")
        shape = self.shape(m)
        self.assertLess(shape.Volume, self.shape(b).Volume)
        side = next(f for f in shape.Faces if isinstance(f.Surface, Part.Plane)
                    and f.normalAt(0, 0).x > .9)
        self.assertAlmostEqual(asin(side.normalAt(0, 0).z), radians(6))
        fillet, = lips(shape, side)
        self.assertAlmostEqual(fillet.Surface.Radius, 3)
        self.assertEqual(len(shape.Faces), 7)
        self.change(m, angle=-3)
        self.assertGreater(self.shape(m).Volume, self.shape(b).Volume)
        self.rejected(lambda: self.d.revise(m, face=["Left"]), "quarter-round")
        reopen(self, self.d, lambda other: other.active.shapes[m].check(True))

    def test_independent_edges_hold_different_heights(self):
        b = self.stock()
        first = at(self.shape(b), (40, 15, 0))
        second = at(self.shape(b), (0, 15, 10))
        m = self.new("draft", target=b, reference="Edge", direction="ABS.Z", angle=4,
                     face=["Right", "Left"], edge_seed=first, more_edges=[second],
                     overrides=[dict(face="Left", angle=6)])
        self.assertAlmostEqual(self.shape(m).Volume, 12000 + 1500 * (slope(6) - slope(4)))
        self.assertAlmostEqual(bounds(self.shape(m)).XMin, -10 * slope(6))
        self.rejected(lambda: self.d.revise(m, more_edges=[first]), "distinct")
        self.change(b, height=14)
        self.assertAlmostEqual(bounds(self.shape(m)).XMin, -14 * slope(6))
        reopen(self, self.d, lambda other: self.assertAlmostEqual(
            bounds(other.active.shapes[m]).XMin, -14 * slope(6)))

    def test_station_law_percent_length_point_and_association(self):
        b = self.stock()
        p = self.d.add("point", "Gate", xyz=(40, 15, 0))
        stations = [dict(mode="Percent", location=25, angle=4),
                    dict(mode="Point", location=p, angle=8),
                    dict(mode="Arc length", location="22.5 mm", angle=4)]
        m = self.new("draft", target=b, face=["Right"], reference="Edge",
                     direction="ABS.Z", angle=2, edge_seed=at(self.shape(b), (40, 15, 0)),
                     stations=stations, point_refs=[p])
        undo_redo(self.d, self.before)
        expected = 12000 - 375 * (slope(2) + 2 * slope(4) + slope(8))
        self.assertAlmostEqual(self.shape(m).Volume, expected, places=5)
        for y, degrees in ((7.5, 4), (15, 8), (22.5, 4)):
            x = 40 - 9 * slope(degrees)
            self.assertTrue(inside(self.shape(m), x - .01, y, 9))
            self.assertFalse(inside(self.shape(m), x + .01, y, 9))
        self.change(p, xyz=(40, 10, 0))
        self.assertFalse(inside(self.shape(m), 38.9, 10, 9))
        self.assertTrue(inside(self.shape(m), 38.9, 15, 9))
        self.rejected(lambda: self.d.edit(p, xyz=(40, 7.5, 0)), "coincide")
        self.rejected(lambda: self.d.edit(p, xyz=(41, 10, 0)), "off the stationary")
        self.rejected(lambda: self.d.revise(m, stations=[dict(mode="Percent", location=102,
                                                              angle=4)]), "outside")
        reopen(self, self.d, lambda other: self.assertTrue(inside(other.active.shapes[m], 38.9, 15, 9)))

    def test_split_side_ledge_and_parting_plane(self):
        b = self.stock()
        m = self.new("draft", target=b, angle=5, face=["Right"], reference="Parting Face",
                     plane="ABS.XY", offset=5)
        self.assertAlmostEqual(self.shape(m).Volume, 12000 - 375 * slope(5))
        self.change(m, parting=True, symmetric=False, opposite_angle=2)
        self.assertAlmostEqual(self.shape(m).Volume, 12000 - 375 * (slope(5) + slope(2)))
        self.change(m, reference="Stationary and Parting", end_plane=b + ".Top",
                    parting_offset=-5, offset=0, parting=False)
        self.assertAlmostEqual(self.shape(m).Volume, 12000 - 1125 * slope(5))
        self.assertTrue(inside(self.shape(m), 39.9, 15, 4.9))
        self.assertFalse(inside(self.shape(m), 39.9, 15, 5.1))
        self.change(m, reverse_side=True)
        self.assertAlmostEqual(self.shape(m).Volume, 12000 + 375 * slope(5))
        self.rejected(lambda: self.d.revise(m, parting_offset=2), "split")
        self.rejected(lambda: self.d.revise(m, end_plane="ABS.YZ"), "parallel")
        self.change(b, height=12)
        self.assertAlmostEqual(self.shape(m).Volume, 14400 + 735 * slope(5))

    def test_parting_edge_and_reverse_side(self):
        shape = Part.makeBox(40, 30, 10).fuse(
            Part.makeBox(5, 30, 5, Vector(-5, 0, 0))).removeSplitter()
        b = self.fixture(shape)
        m = self.new("draft", target=b, reference="Parting Edge", angle=3, face=["Right"],
                     edge_seed=at(self.shape(b), (-5, 15, 5)), plane="ABS.XY")
        self.assertAlmostEqual(self.shape(m).Volume, 12750 - 1125 * slope(3))
        p = self.d.add("point", "Fixed section", xyz=(0, 0, 2))
        self.change(m, origin=p, direction="ABS.Z", plane="")
        self.assertAlmostEqual(self.shape(m).Volume, 12750 - 825 * slope(3))
        self.change(p, xyz=(0, 0, 0))
        self.change(m, reverse_side=True)
        self.assertAlmostEqual(self.shape(m).Volume, 12750 + 375 * slope(3))
        reopen(self, self.d, lambda other: self.assertEqual(len(other.active.shapes[m].Solids), 1))

    def test_inclined_edge_keeps_both_endpoints(self):
        section = Part.makePolygon([Vector(0, 0, 0), Vector(0, 30, 3), Vector(0, 30, 12),
                                    Vector(0, 0, 12), Vector(0, 0, 0)])
        b = self.fixture(Part.Face(section).extrude(Vector(40, 0, 0)))
        m = self.new("draft", target=b, face=["Right"], reference="Edge", direction="ABS.Z",
                     edge_seed=at(self.shape(b), (40, 15, 1.5)), angle=8, draft_method="True Draft")
        shape = self.shape(m)
        for p in ((40, 0, 0), (40, 30, 3)):
            self.assertLess(shape.distToShape(Part.Vertex(Vector(*p)))[0], 1e-7)
        # Integrate the triangular wedge from height 12 to height 9.
        self.assertAlmostEqual(shape.Volume, 12600 - 5 * (144 + 108 + 81) * slope(8))
        self.change(m, draft_method="Isocline")
        self.assertLess(self.shape(m).Volume, shape.Volume - .01)
        self.rejected(lambda: self.d.revise(m, draft_method="Other"), "Isocline")

    def test_true_ruling_and_isocline_normal(self):
        body = Part.makeBox(40, 30, 10)
        for method in ("Isocline", "True Draft"):
            result = build("draft", dict(target="stock", face="Right", draft_method=method,
                                         plane="tilted", direction="ABS.Z", angle=15),
                           Quantities("mm", {}), {"tilted": along((0, 15, 5), (0, .3, 1))},
                           {"stock": body})
            face = next(f for f in result.Faces if f.normalAt(0, 0).x > .9)
            n = face.normalAt(0, 0)
            if method == "Isocline":
                self.assertAlmostEqual(n.z, sin(radians(15)))
            else:
                self.assertAlmostEqual(atan(n.z / n.x), radians(15))
                self.assertFalse(isclose(n.z, sin(radians(15))))
            self.assertAlmostEqual(n.dot(center_of_mass(face) - Vector(40, 15, 5)), 0)
        b = self.stock()
        m = self.new("draft", target=b, angle=2)
        self.rejected(lambda: self.d.revise(m, angle_tolerance=3), "angle tolerance")
        self.rejected(lambda: self.d.revise(m, tolerance=11), "distance tolerance")
