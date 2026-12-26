"""Exact imported STEP solids with internal voids. All geometry is synthetic."""
import base64
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import zlib

import Part
from FreeCAD import Vector

from core.design import packed_shape
from core.frames import ABS, Frame
from core.model import Document
from core.organize import rename
from exchange._precision import _unpack
from exchange.step import read_step, write_step, _report


class RetainedGeometry(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.source = self.folder/"cavity.step"
        self.target = self.folder/"edited.step"
        a = Part.makeBox(16, 16, 12)
        b = Part.makeBox(10, 10, 6, Vector(3, 3, 3))
        self.shape = a.cut(b).Solids[0]
        self.shape.exportStep(str(self.source))

    def test_reopen_and_reexport_solid_with_interior_shell(self):
        doc, _ = Document.from_step(self.source)
        self.addCleanup(doc.close)
        uid = next(iter(doc.active.shapes))
        doc.commit(rename(doc, uid, "Cavity #43 · test"))
        file = self.folder/"named.FCStd"
        doc.save(file)
        self.source.unlink()
        new = Document.open(file)
        self.addCleanup(new.close)
        for schema in ("AP214", "AP242"):
            report = new.export_step(self.target, schema=schema)
            self.assertEqual(report["retained_step_solids"], 1)
            root, products, _ = read_step(self.target)
            body = products[root]["bodies"][0]
            self.assertEqual(body["name"], "Cavity #43 · test")
            self.assertEqual(len(body["shape"].Shells), 2)
            self.assertAlmostEqual(body["shape"].Volume, 2472)
            self.assertIn(b"Ascend NX", self.target.read_bytes())
        converted = new.export_step(self.target, units="in")
        self.assertNotIn("retained_step_solids", converted)
        self.assertAlmostEqual(converted["volume_mm3"], 2472)

    def test_changed_geometry_does_not_reuse_original(self):
        doc, _ = Document.from_step(self.source)
        self.addCleanup(doc.close)
        uid = next(iter(doc.active.shapes))
        doc.revise(uid, brep=packed_shape(Part.makeBox(6, 5, 4)))
        report = doc.export_step(self.target)
        self.assertNotIn("retained_step_solids", report)
        self.assertAlmostEqual(report["volume_mm3"], 120)
        root, products, _ = read_step(self.source)
        products[root]["bodies"][0]["shape"] = Part.makeBox(2, 8, 1)
        report = write_step(self.target, root, products)
        self.assertNotIn("retained_step_solids", report)
        self.assertAlmostEqual(report["volume_mm3"], 16)

    def test_distinct_product_uncertainties_and_untouched_assembly(self):
        from exchange._p21 import Table
        from exchange._precision import _measure, _TOL
        children = []
        data = {"root": dict(name="Pair", bodies=[], children=children)}
        for i, value in enumerate((3.e-6, 6.e-5)):
            src, records, _ = read_step(self.source)
            name = f"Cavity{i}"
            data[name] = dict(records[src], name=name)
            data[name]["bodies"][0]["step_solid"]["precision"] = value
            children.append(dict(name=name, definition=name, frame=Frame((30*i, 0, 0))))
        report = write_step(self.target, "root", data, schema="AP242")
        self.assertEqual(report["retained_step_solids"], 2)
        root, products, _ = read_step(self.target)
        self.assertEqual({p["name"]: p["bodies"][0]["step_solid"]["precision"]
                          for k, p in products.items() if k != root},
                         {"Cavity0": 3.e-6, "Cavity1": 6.e-5})
        t = Table(self.target)
        keys = set(t.kinds["UNCERTAINTY_MEASURE_WITH_UNIT"])
        seen = {float(_TOL.search(t.rows[_measure(t, refs[-1], keys)])[2])
                for _, refs in t.representations()}
        self.assertEqual(len(seen), 3)

    def test_two_occurrences_keep_definition_and_transform_mass_properties(self):
        uid, data, _ = read_step(self.source)
        other = Frame((100, 0, 10)).offset((0, 0, 0), (0, 0, pi/2))
        data["owner"] = dict(name="Assembly", bodies=[], children=[
            dict(name="Fixed", definition=uid, frame=ABS),
            dict(name="Rotated", definition=uid, frame=other)])
        result = write_step(self.target, "owner", data)
        self.assertEqual(result["retained_step_solids"], 1)
        self.assertEqual(result["occurrences"], 2)
        self.assertAlmostEqual(result["volume_mm3"], 4944)
        for value, expected in zip(result["solid_centroid_mm"], (50, 8, 11)):
            self.assertAlmostEqual(value, expected)
        invalid = Part.Shape()
        data[uid]["bodies"][0]["shape"] = invalid
        with self.assertRaises(ValueError):
            _report("owner", data)

    def test_reject_invalid_fragment_before_file_replacement(self):
        root, data, _ = read_step(self.source)
        packet = data[root]["bodies"][0]["step_solid"]
        self.target.write_bytes(b"before")
        for raw in (b"MANIFOLD_SOLID_BREP('',#2)",
                    b"MANIFOLD_SOLID_BREP('',#1)\nCLOSED_SHELL('',(#1))",
                    b"MANIFOLD_SOLID_BREP('',#1)\nCLOSED_SHELL('',())\nDIRECTION('',(1,0,0))",
                    b"MANIFOLD_SOLID_BREP('',#1)\nDOCUMENT_FILE('','','','')",
                    b"BREP_WITH_VOIDS('',#1,());#42=F()\nCLOSED_SHELL('',())"):
            packet["payload"] = base64.b64encode(zlib.compress(raw)).decode()
            with self.assertRaisesRegex(ValueError, "retained STEP"):
                _unpack(packet)
        with self.assertRaisesRegex(ValueError, "retained STEP"):
            write_step(self.target, root, data)
        self.assertEqual(self.target.read_bytes(), b"before")
