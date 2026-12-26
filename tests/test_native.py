"""Check the installed host's reader independently of our versioned data loader."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import FreeCAD as App

from core.model import Document


class NativeContract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "reference.FCStd"
        self.d = Document()
        self.addCleanup(self.d.close)
        self.a = self.d.add("csys", "A", offset=(100, 20, 5), angles=(0, 0, 90))
        self.p = self.d.add("point", "P", parent=self.a, xyz=(10, 4, 12))
        self.z = self.d.add("plane", "Top", mode="offset", plane=self.a + ".XY", distance=12)
        self.ax = self.d.add(
            "axis", "Normal", mode="direction", first=self.p, direction=self.a + ".X"
        )
        self.d.save(self.path)

    def test_open_with_freecad(self):
        doc = App.openDocument(str(self.path))
        try:
            p = doc.getObject(self.p)
            self.assertEqual(p.TypeId, "App::Point")
            self.assertAlmostEqual(math.dist(tuple(p.Placement.Base), (96, 30, 17)), 0)
            self.assertEqual([obj.Name for obj in p.DatumParents], [self.a])
            self.assertAlmostEqual(doc.getObject(self.z).Placement.Base.z, 17)
            direction = doc.getObject(self.ax).Placement.Rotation.multVec(App.Vector(0, 0, 1))
            self.assertLess(math.dist(tuple(direction), (0, 1, 0)), 1e-9)
            self.assertTrue(all(obj.isValid() for obj in doc.Objects))
        finally:
            App.closeDocument(doc.Name)

    def test_abort_after_native_write_and_retry(self):
        original = self.d._write

        def injected(*args):
            original(*args)
            raise RuntimeError("Injected failure")

        depth = self.d.depth
        with patch.object(self.d, "_write", side_effect=injected):
            with self.assertRaises(RuntimeError):
                self.d.edit(self.a, offset=(200, 20, 5))
        self.assertEqual(self.d.depth, depth)
        self.assertFalse(self.d.dirty)
        self.assertAlmostEqual(self.d.host.getObject(self.p).Placement.Base.x, 96)
        self.assertAlmostEqual(self.d.ref(self.p).o[0], 96)
        self.d.edit(self.a, offset=(200, 20, 5))
        self.assertAlmostEqual(self.d.ref(self.p).o[0], 196)

    def test_corrupt_or_foreign_input_rejected(self):
        with ZipFile(self.path) as ar:
            contents = ar.read("Document.xml")
        for prop, attribute, value in [
            ("DatumProject", "value", '{"schema":"future"}'),
            ("Placement", "Px", "123456"),
            ("Placement", "Q0", "nan"),
            ("DatumInputs", "value", "{}"),
        ]:
            root = ET.fromstring(contents)
            el = root.find(f"./ObjectData/Object/Properties/Property[@name='{prop}']/*")
            el.set(attribute, value)
            with ZipFile(self.path, "w") as ar:
                ar.writestr("Document.xml", ET.tostring(root))
            with self.assertRaises(ValueError):
                Document.open(self.path)
            self.assertFalse(self.d.dirty)

    def test_unchanged_save_and_dependent_rollback(self):
        # A parent edit that collapses a downstream axis must leave everything intact.
        pt = self.d.add("point", "Fixed", xyz=(121, 30, 17))
        self.d.add("axis", "Span", first=self.p, second=pt)
        before = self.d.state()
        with self.assertRaisesRegex(ValueError, "coincident"):
            self.d.edit(self.a, offset=(125, 20, 5))
        self.assertEqual(self.d.state(), before)
        self.d.save(self.path)
        self.d.save(self.path)
        self.assertFalse(self.d.dirty)
        reopened = Document.open(self.path)
        try:
            self.assertEqual(self.d.state(), reopened.state())
        finally:
            reopened.close()
