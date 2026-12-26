"""A remote line parameter can consume a few ulps in a planar trim on reload."""

import base64
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import zlib

from FreeCAD import Vector
import Part

from core import design
from core.model import Document
from exchange import native_storage


def square():
    vertices = [Vector(x, y, 0) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))]
    edges = [Part.makeLine(a, b) for a, b in zip(vertices, vertices[1:])]
    line = Part.Line(Vector(420000, 0, 0), Vector(420001, 0, 0))
    edges[0] = line.toShape(-420000, -419999)
    face = Part.Face(Part.Plane(Vector(0, 0, 2e-6), Vector(0, 0, 1)), Part.Wire(edges))
    for edge in face.Edges:
        Part.ShapeFix.Edge().fixSameParameter(edge, face)
    return face


def roundoff(shape, difference=3e-11):
    copy = shape.copy()
    edge = copy.Edges[0]
    edge.fixTolerance(edge.getTolerance(1, Part.Edge) - difference, Part.Edge)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"box.bin"
        copy.exportBinary(str(path))
        return base64.b64encode(zlib.compress(path.read_bytes())).decode("ascii")


class NativeStorage(TestCase):
    def setUp(self):
        self.face = square()
        self.assertTrue(self.face.isValid())
        self.products = {"p": dict(name="Coupon", children=[], bodies=[
            dict(name="Small pad", shape=self.face)
        ])}
        self.doc = Document()
        self.addCleanup(self.doc.close)

    def test_fresh_step_only_and_native_round_trip(self):
        raw = roundoff(self.face)
        with self.assertRaises(design.InvalidStoredShape):
            design.unpacked_shape(raw)
        report = {"repairs": []}
        initial = self.doc.state()
        with patch.object(design, "packed_shape", return_value=raw):
            plan = native_storage.import_plan(self.doc, "p", self.products, report)
        self.assertEqual(self.doc.state(), initial)
        self.assertEqual(len(report["repairs"]), 1)
        self.assertIn("3e-11 mm", report["repairs"][0])
        self.assertIn("Small pad", report["repairs"][0])
        self.doc.commit(plan)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"coupon.FCStd"
            self.doc.save(path)
            again = Document.open(path)
            try:
                self.assertEqual(again.state(), self.doc.state())
                face = next(iter(again.active.shapes.values()))
                self.assertTrue(face.isValid())
                self.assertAlmostEqual(face.Area, 1.)
                self.assertEqual(len(face.Edges), 4)
                self.assertEqual(face.Edges[0].ParameterRange, (-420000., -419999.))
            finally:
                again.close()
        self.doc.undo()
        self.assertEqual(self.doc.state(), initial)
        with self.assertRaises(design.InvalidStoredShape):
            design.unpacked_shape(raw)

    def test_large_gap_and_corrupt_packet_are_never_accepted(self):
        initial = self.doc.state()
        for raw in (roundoff(self.face, 3e-8), "not a valid shape"):
            report = {"repairs": []}
            with patch.object(design, "packed_shape", return_value=raw), self.assertRaises(ValueError):
                native_storage.import_plan(self.doc, "p", self.products, report)
            self.assertEqual(report["repairs"], [])
            self.assertEqual(self.doc.state(), initial)

    def test_original_model_is_never_repaired(self):
        face = self.face
        edge = face.Edges[0]
        edge.fixTolerance(edge.getTolerance(1, Part.Edge)-3e-11, Part.Edge)
        self.assertFalse(face.isValid())
        with self.assertRaisesRegex(ValueError, "invalid shape"):
            native_storage.import_plan(self.doc, "p", self.products, {})
        self.assertFalse(face.isValid())

    def test_binary_guard_rejects_unrelated_changes_and_insertions(self):
        before, after = pack("<d", 1.), pack("<d", 2.)
        single = native_storage._single_change
        self.assertTrue(single(before+b"a"+before, before+b"a"+after, 1., 2.))
        self.assertFalse(single(before+b"a", after+b"b", 1., 2.))
        self.assertFalse(single(before, after+b"a", 1., 2.))
        self.assertFalse(single(before*2, after*2, 1., 2.))
