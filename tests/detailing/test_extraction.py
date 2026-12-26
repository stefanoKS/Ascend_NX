"""Exact area, topology, associativity and transfer checks for Extract Geometry."""

from math import pi
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory

import Part
from FreeCAD import Vector
from core.design import index
from core.model import Document
from core.units import Quantities
from detailing.kernel import build


class Extract(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Tilt": ["angle", "0.1 deg"]})
        self.stock = Part.makeBox(30, 20, 10)
        self.bored = self.stock.cut(Part.makeCylinder(3, 10, Vector(5, 5, 0)))

    def result(self, rule, body=None, **values):
        return build(
            "extract_geometry",
            dict(target="S", extract=rule, **values),
            self.q,
            {},
            {"S": self.stock if body is None else body},
        )

    def test_bounded_region_one_ring_and_accepted_order(self):
        ring = self.result("Region", face=["Right"], boundary_faces=["Top", "Bottom"])
        self.assertEqual(ring.ShapeType, "Shell")
        self.assertEqual(len(ring.Faces), 4)
        self.assertAlmostEqual(ring.Area, 1000)
        sides = self.result("Adjacent faces", face=["Top"])
        self.assertAlmostEqual(sides.Area, 1600)
        self.assertEqual(len(sides.Faces), 5)
        chain = self.result("Face chain", face=["Front", "Right", "Back"])
        self.assertAlmostEqual(chain.Area, 800)
        self.assertEqual(len(chain.Faces), 3)
        for values in (
            dict(face=["Front", "Back"]),
            dict(face=["Left"]),
            dict(face=["Right", "Front", "Right"]),
        ):
            with self.assertRaises(ValueError):
                self.result("Face chain", **values)
        for values in (
            dict(face="Top"),
            dict(face=["Top", "Bottom"], boundary_faces=["Left"]),
            dict(face="Left", boundary_faces=["Left"]),
            dict(face="Left", boundary_faces=["bogus"]),
        ):
            with self.assertRaises(ValueError):
                self.result("Region", **values)
        # A boundary on another disconnected solid cannot delimit the requested region.
        shape = Part.makeCompound([self.stock, Part.makeSphere(3, Vector(80, 0, 0))])
        with self.assertRaisesRegex(ValueError, "boundary face"):
            self.result("Region", shape, face="Left", boundary_faces=["Unique Sphere"])

    def test_smooth_transition_angle_and_normals(self):
        stock = self.stock
        corner = stock.makeFillet(
            2, [e for e in stock.Edges if e.CenterOfMass.x < 1 and e.CenterOfMass.z > 9]
        )
        row = self.result("Tangent faces", corner, face="Top", angle_tolerance="Tilt")
        self.assertEqual(len(row.Faces), 3)
        self.assertAlmostEqual(row.Area, 20 * (28 + 8 + pi))
        self.assertEqual(len(self.result("Tangent faces", face="Top").Faces), 1)
        for error in ("-0.1 deg", "91 deg", "1 mm"):
            with self.assertRaises(ValueError):
                self.result("Tangent faces", face="Top", angle_tolerance=error)
        inv = self.result("All faces", reverse_faces=True)
        self.assertEqual(len(inv.Solids), 0)
        self.assertTrue(inv.isClosed())
        self.assertAlmostEqual(inv.Area, 2200)
        for f in self.stock.Faces:
            (flipped,) = [
                g for g in inv.Faces if (f.CenterOfMass - g.CenterOfMass).Length < 1e-6
            ]
            self.assertAlmostEqual(flipped.normalAt(0, 0).dot(f.normalAt(0, 0)), -1)
        panels = self.result("Faces", face=["Top", "Front"], join_faces=False)
        self.assertEqual((len(panels.Faces), len(panels.Shells)), (2, 0))

    def test_bore_traversal_removal_and_reversed_plane(self):
        outer = self.result("Adjacent faces", self.bored, face="Top", cross_inner=False)
        inner = self.result("Adjacent faces", self.bored, face="Top", cross_inner=True)
        self.assertEqual((len(outer.Faces), len(inner.Faces)), (5, 6))
        self.assertAlmostEqual(inner.Area - outer.Area, 60 * pi)
        for selected, sign in [("Top", 1), ("Bottom", -1)]:
            cap = self.result("Faces", self.bored, face=selected, fill_holes=True)
            self.assertAlmostEqual(cap.Area, 600)
            self.assertEqual(len(cap.Wires), 1)
            self.assertEqual(cap.normalAt(0, 0).z, sign)
        self.assertAlmostEqual(self.bored.Volume, 6000 - 90 * pi)
        with self.assertRaisesRegex(ValueError, "adjoining"):
            self.result("Adjacent faces", self.bored, face="Top", fill_holes=True)

    def test_spline_and_cubic_keep_hole_and_sense(self):
        for method in ("B-spline", "Polynomial cubic"):
            for plane, sign in (("Top", 1), ("Bottom", -1)):
                cap = self.result("Faces", self.bored, face=plane, surface_type=method)
                self.assertIsInstance(cap.Surface, Part.BSplineSurface)
                self.assertEqual(len(cap.Wires), 2)
                self.assertAlmostEqual(cap.Area, 600 - 9 * pi, delta=1e-6)
                self.assertEqual(cap.normalAt(0, 0).z, sign)
                cap.check(True)
                if method == "Polynomial cubic":
                    self.assertEqual((cap.Surface.UDegree, cap.Surface.VDegree), (3, 3))
                    self.assertFalse(
                        cap.Surface.isURational() or cap.Surface.isVRational()
                    )
        with self.assertRaisesRegex(ValueError, "planar"):
            self.result(
                "Faces",
                self.bored,
                face="Unique Cylinder",
                surface_type="Polynomial cubic",
            )
        with self.assertRaises(ValueError):
            self.result("Body", surface_type="B-spline")

    def test_associative_source_and_independent_snapshot_native_undo_and_step(self):
        d = Document()
        self.addCleanup(d.close)
        block = d.create("block", "Plate", length=30, width=20, height=10)
        wall = d.create(
            "extract_geometry",
            "Outside",
            target=block,
            extract="Region",
            face="Front",
            boundary_faces=["Top", "Bottom"],
            hide_original=True,
        )
        cap = d.create(
            "extract_geometry",
            "Independent",
            target=block,
            extract="Faces",
            face="Top",
            associative=False,
        )
        self.assertEqual(d.active.parents[wall], [block])
        self.assertEqual(d.active.parents[cap], [])
        self.assertEqual(set(d.active.outputs), {wall, cap})
        self.assertEqual(index(d.design[d.target]["features"])[cap]["op"], "imported")
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(wall, boundary_faces=["Front"])
        self.assertEqual((d.state(), d.depth), before)
        d.revise(block, length=36)
        self.assertAlmostEqual(d.active.shapes[wall].Area, 1120)
        self.assertAlmostEqual(d.active.shapes[cap].Area, 600)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[wall].Area, 1000)
        d.redo()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Wall.FCStd"
            step = path.with_suffix(".step")
            d.save(path)
            reopened = Document.open(path)
            try:
                reopened.revise(block, height=14)
                self.assertAlmostEqual(reopened.active.shapes[wall].Area, 1568)
                self.assertAlmostEqual(reopened.active.shapes[cap].Area, 600)
                reopened.export_step(step)
                copy, _ = Document.from_step(step)
                try:
                    sheets = [copy.active.shapes[k] for k in copy.active.outputs]
                    self.assertAlmostEqual(sum(s.Area for s in sheets), 2168)
                    self.assertEqual(sum(len(s.Faces) for s in sheets), 5)
                    self.assertFalse(any(s.Solids for s in sheets))
                finally:
                    copy.close()
            finally:
                reopened.close()

    def test_body_edge_and_invalid_mixed_options(self):
        body = self.result("Body")
        self.assertFalse(body.isSame(self.stock))
        self.assertAlmostEqual(body.Volume, 6000)
        self.assertAlmostEqual(self.result("Edges", edges=[[0, 10, 0]]).Length, 20)
        for rule, values in [
            ("Body", dict(face=["Top"])),
            ("Body", dict(edges=[[0, 10, 0]])),
            ("Faces", dict(face="Top", edges=[[0, 5, 0]])),
            ("Edges", {}),
            ("All faces", dict(join_faces="Yes")),
            ("Missing", {}),
        ]:
            with self.assertRaises(ValueError):
                self.result(rule, **values)
