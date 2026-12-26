"""IGES trimmed sheets and DXF modeling curves with explicit length units."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import ABS
from core.model import Document
from modeling.sections import placed
from neutral_io import dxf, iges
from neutral_io.transfer import plan_import


class GeometryIO(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)

    def test_iges_trim_and_free_boundaries(self):
        sheet = Part.makePlane(20, 12).cut(Part.makeCylinder(2, 5, Vector(7, 6, -1)))
        path = self.path / "window.iges"
        report = iges.write(path, sheet)
        self.assertEqual(report["faces"], 1)
        self.assertEqual(report["boundary_edges"], 5)
        self.assertAlmostEqual(report["open_length_mm"], 64 + 4 * pi)
        result, report = iges.read(path)
        self.assertEqual(len(result.Wires), 2)
        self.assertAlmostEqual(result.Area, 240 - 4 * pi)
        self.assertFalse(result.Faces[0].isInside(Vector(7, 6, 0), 1e-7, True))
        self.assertEqual(report["units"], "mm")

    def test_iges_join_is_explicit_and_inch_header_applied_once(self):
        path = self.path / "test.igs"
        iges.write(path, Part.makeBox(1, 2, 3))
        sheet, report = iges.read(path)
        self.assertEqual(sheet.Solids, [])
        self.assertEqual(report["boundary_edges"], 24)
        data = path.read_bytes()
        self.assertIn(b",2,2HMM,", data)
        path.write_bytes(data.replace(b",2,2HMM,", b",1,2HIN,"))
        solid, report = iges.read(path, join=True)
        self.assertAlmostEqual(solid.Volume, 6 * 25.4**3)
        self.assertEqual(report["boundary_edges"], 0)
        self.assertEqual(report["units"], "in")
        path.write_bytes(data.replace(b",2,2HMM,", b",1,2HMM,"))
        with self.assertRaisesRegex(ValueError, "conflicting"):
            iges.read(path)
        path.write_bytes(data[:-100])
        with self.assertRaises(ValueError):
            iges.read(path)

    def test_dxf_negative_normal_wrapped_arc_and_pose(self):
        frame = ABS.offset((30, -20, 5), (0.3, 0.4, 0.2))
        path = self.path / "arc.dxf"
        for direction, a, b in ((1, 300, 420), (-1, 15, 270)):
            curve = Part.makeCircle(25.4, Vector(4, 3, 0), Vector(0, 0, direction), a, b)
            posed = placed(curve, frame)
            report = dxf.write(path, posed, "in", frame)
            self.assertEqual(report["units"], "in")
            local, report = dxf.read(path)
            self.assertAlmostEqual(local.Edges[0].Curve.Radius, 25.4)
            self.assertAlmostEqual(local.Length, 25.4 * pi * (b - a) / 180)
            back, _ = dxf.read(path, frame=frame)
            for t in posed.ParameterRange:
                self.assertLess(back.distToShape(Part.Vertex(posed.valueAt(t)))[0], 1e-7)
        with self.assertRaisesRegex(ValueError, "plane"):
            dxf.write(path, posed, "mm")
        with self.assertRaisesRegex(ValueError, "conflicts"):
            dxf.read(path, "mm")

    def test_dxf_manual_units_polyline_bulge_and_rejection_of_annotations(self):
        path = self.path / "unitless.dxf"
        header = "0\nSECTION\n2\nENTITIES\n"
        tail = "0\nENDSEC\n0\nEOF\n"
        row = "0\nLWPOLYLINE\n90\n2\n70\n1\n10\n0\n20\n0\n42\n1\n10\n2\n20\n0\n"
        path.write_text(header + row + tail)
        with self.assertRaisesRegex(ValueError, "no declared units"):
            dxf.read(path)
        result, report = dxf.read(path, "in")
        self.assertEqual(report["closed"], 1)
        self.assertAlmostEqual(result.Length, (2 + pi) * 25.4)
        self.assertAlmostEqual(result.BoundBox.YMin, -25.4)
        self.assertAlmostEqual(Part.Face(result).Area, pi * 25.4**2 / 2)
        path.write_text(header + row + "0\nTEXT\n1\nIgnore\n" + tail)
        with self.assertRaisesRegex(ValueError, "Unsupported DXF entity"):
            dxf.read(path, "mm")

    def test_dxf_profile_drives_extrusion_and_native_reopen(self):
        path = self.path / "loop.dxf"
        profile = Part.makePlane(20, 10).OuterWire
        dxf.write(path, profile, "in")
        d = Document()
        self.addCleanup(d.close)
        original = d.state()
        plan, _ = plan_import(d, path)
        self.assertEqual(d.state(), original)
        uid = d.commit(plan)
        d.undo()
        self.assertEqual(d.state(), original)
        d.redo()
        body = d.create("extrude", "Blank", section=uid, plane="ABS.XY", end=4)
        self.assertAlmostEqual(d.active.shapes[body].Volume, 800)
        saved = path.with_suffix(".FCStd")
        d.save(saved)
        loaded = Document.open(saved)
        self.addCleanup(loaded.close)
        loaded.revise(body, end=7)
        self.assertAlmostEqual(loaded.active.shapes[body].Volume, 1400)

    def test_failed_output_does_not_replace_prior_file(self):
        path = self.path / "original.dxf"
        path.write_bytes(b"prior")
        with self.assertRaises(ValueError):
            dxf.write(path, Part.makeBox(1, 1, 1), "mm")
        self.assertEqual(path.read_bytes(), b"prior")
        path = path.with_suffix(".igs")
        path.write_bytes(b"prior")
        with self.assertRaises(ValueError):
            iges.write(path, Part.makeCircle(1))
        self.assertEqual(path.read_bytes(), b"prior")
