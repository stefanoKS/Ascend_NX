"""Watertightness checks, explicit mesh conversion and shared definition placement."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from FreeCAD import Vector
import Part
import numpy as np

from core.design import component, feature, part, token
from core.frames import ABS
from core.model import Document
from core.rigid import compose
from neutral_io import facets, stl, three_mf
from neutral_io.transfer import export, plan_conversion, plan_import


class MeshTransfer(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.box = Part.makeBox(25.4, 12.7, 6.35, Vector())
        self.mesh = facets.tessellate(self.box, 0.1, 0.35)

    def document(self):
        d = Document()
        self.addCleanup(d.close)
        return d

    def test_stl_scale_and_native_provenance(self):
        path = self.path / "sample.stl"
        info = stl.write(path, self.mesh, "in")
        self.assertTrue(info["watertight"])
        self.assertEqual(info["triangles"], 12)
        (p, t), _ = stl.read(path, "mm")
        self.assertTrue(np.allclose(p.max(axis=0), [1, 0.5, 0.25]))
        with self.assertRaisesRegex(ValueError, "unit"):
            stl.read(path, None)
        d = self.document()
        old = d.state()
        plan, _ = plan_import(d, path, unit="in")
        self.assertEqual(old, d.state())
        mesh = d.commit(plan)
        self.assertTrue(d.active.outputs[mesh]["construction"])
        self.assertEqual(d.active.outputs[mesh]["args"]["units"], "in")
        self.assertEqual(d.active.shapes[mesh].Solids, [])
        self.assertIn(mesh, d.active.facets)
        with self.assertRaisesRegex(ValueError, "Convert Mesh"):
            d.create("extract_geometry", "Fake solid", target=mesh)
        with self.assertRaisesRegex(ValueError, "Convert"):
            export(d, self.path / "mesh.igs", mesh)
        change, report = plan_conversion(d, mesh)
        self.assertEqual(report["faces"], 6)
        converted = d.commit(change)
        self.assertAlmostEqual(d.active.shapes[converted].Volume, self.box.Volume)
        self.assertNotIn(mesh, d.active.outputs)
        d.undo()
        self.assertIn(mesh, d.active.outputs)
        d.redo()
        hole = d.create(
            "hole", "Pilot", target=converted, plane=converted + ".Top", x=8, y=5, diameter=2
        )
        saved = self.path / "history.FCStd"
        d.save(saved)
        loaded = Document.open(saved)
        self.addCleanup(loaded.close)
        self.assertIn(mesh, loaded.active.facets)
        self.assertEqual(loaded.active.parents[converted], [mesh])
        self.assertAlmostEqual(loaded.active.shapes[hole].Volume, (25.4 * 12.7 - pi) * 6.35)
        loaded.revise(hole, diameter=3)
        self.assertAlmostEqual(loaded.active.shapes[hole].Volume, (25.4 * 12.7 - 2.25 * pi) * 6.35)

    def test_ascii_open_mesh_requires_opt_in_and_never_converts(self):
        path = self.path / "open.stl"
        path.write_text(
            "solid plane\nfacet normal 0 0 1\nouter loop\n"
            "vertex 0 0 0\nvertex 4 0 0\nvertex 0 4 0\nendloop\nendfacet\nendsolid plane\n"
        )
        with self.assertRaisesRegex(ValueError, "Open mesh"):
            stl.read(path, "mm")
        d = self.document()
        plan, report = plan_import(d, path, unit="mm", closed=False)
        self.assertFalse(report["watertight"])
        self.assertEqual(report["boundary_edges"], 3)
        uid = d.commit(plan)
        old = d.state()
        with self.assertRaisesRegex(ValueError, "watertight"):
            plan_conversion(d, uid)
        self.assertEqual(old, d.state())

    def test_deflection_facet_count_and_orientation(self):
        source = Part.makeCylinder(12, 10)
        a = facets.metrics(facets.tessellate(source, 0.5, 0.6))
        b = facets.metrics(facets.tessellate(source, 0.01, 0.1))
        self.assertGreater(b["triangles"], a["triangles"])
        self.assertTrue(b["watertight"])
        self.assertLess(abs(b["volume_mm3"] - source.Volume), abs(a["volume_mm3"] - source.Volume))
        points, cells = self.mesh
        bad = cells.copy()
        bad[0] = bad[0, ::-1]
        with self.assertRaisesRegex(ValueError, "wound"):
            facets.encode((points, bad), "STL", "mm")
        with self.assertRaisesRegex(ValueError, "inward"):
            facets.encode((points, cells[:, ::-1]), "STL", "mm")
        with self.assertRaises(ValueError):
            facets.decode(dict(mesh="broken", units="mm", format="STL"))
        with self.assertRaises(ValueError):
            facets.validate(points, [[0, 1, len(points)]])
        with self.assertRaises(ValueError):
            facets.validate(points, [[0, 0, 1]])

    def test_3mf_structured_inch_nested_assembly_and_reopen(self):
        d = self.document()
        design = d.design
        bolt = token("P")
        arm = token("P")
        design[bolt] = part("Pin")
        design[bolt]["features"].append(
            feature("block", "Blank", dict(length=25.4, width=12.7, height=6.35))
        )
        design[arm] = part("Arm")
        offset = ABS.offset((0, 25.4, 0), (0.3, 0.1, 0.6))
        parent = ABS.offset((50.8, 0, 0), (0, 0, pi / 2))
        design[arm]["components"] = [component(bolt, "First"), component(bolt, "Second", offset)]
        design["root"]["components"] = [component(arm, "Arm", parent)]
        d.commit(d.plan_design(design))
        path = self.path / "assembly.3mf"
        report = export(d, path, "@work", unit="in")
        self.assertEqual(
            (report["definitions"], report["instances"], report["triangles"]), (3, 4, 12)
        )
        with ZipFile(path) as archive:
            raw = archive.read("3D/3dmodel.model")
            self.assertIn(b'unit="inch"', raw)
            self.assertEqual(raw.count(b"<mesh>"), 1)
        target = self.document()
        original = target.state()
        plan, _ = plan_import(target, path)
        self.assertEqual(target.state(), original)
        target.commit(plan)
        target.undo()
        self.assertEqual(target.state(), original)
        target.redo()
        saved = self.path / "assembly.FCStd"
        target.save(saved)
        loaded = Document.open(saved)
        self.addCleanup(loaded.close)
        occurrences = [p for p in loaded.model.world if "/" in p]
        self.assertEqual(len(occurrences), 2)
        self.assertEqual(len({loaded.model.owners[p] for p in occurrences}), 1)
        expected = compose(parent, offset)
        self.assertLess(dist(loaded.model.world[occurrences[1]].o, (25.4, 0, 0)), 1e-8)
        for axis in ("x", "y", "z"):
            self.assertLess(
                dist(getattr(loaded.model.world[occurrences[1]], axis), getattr(expected, axis)),
                1e-8,
            )
        definition = loaded.model.parts[loaded.model.owners[occurrences[0]]]
        mesh = next(iter(definition.facets))
        self.assertAlmostEqual(definition.shapes[mesh].BoundBox.XLength, 25.4)
        checked = export(loaded, self.path / "repeat.3mf", "@work")
        self.assertEqual(checked["definitions"], 3)

    def test_3mf_multiple_uses_rigid_matrix_and_invalid_inputs(self):
        source = self.path / "placed.3mf"
        defs = {1: three_mf.Resource("Mesh", mesh=self.mesh)}
        three_mf.write(source, defs, [(1, ABS), (1, ABS.offset((25.4, 0, 0), (0, 0, 0)))], "in")
        with ZipFile(source) as archive:
            data = {k: archive.read(k) for k in archive.namelist()}
        key = "3D/3dmodel.model"
        raw = data[key]
        # Independently supply a row-vector transform in inches.
        target = b'transform="1 0 0 0 1 0 0 0 1 1 0 0"'
        self.assertIn(target, raw)

        def changed(old, new):
            path = self.path / "changed.3mf"
            self.assertIn(old, raw)
            with ZipFile(path, "w") as file:
                for name, content in data.items():
                    file.writestr(name, raw.replace(old, new, 1) if name == key else content)
            return path

        path = changed(target, b'transform="0 1 0 -1 0 0 0 0 1 2 3 0"')
        _, roots, _ = three_mf.read(path)
        self.assertLess(dist(roots[1][1].point((1, 0, 0)), (50.8, 77.2, 0)), 1e-8)
        for old, new in (
            (target, b'transform="2 0 0 0 1 0 0 0 1 1 0 0"'),
            (b'objectid="1"', b'objectid="20"'),
            (b'unit="inch"', b'unit="unknown"'),
            (b"<model ", b'<model requiredextensions="unsupported" '),
        ):
            with self.subTest(changed=new), self.assertRaises(ValueError):
                three_mf.read(changed(old, new))

    def test_truncated_files_and_atomic_write_failure(self):
        path = self.path / "damaged.stl"
        stl.write(path, self.mesh, "mm")
        path.write_bytes(path.read_bytes()[:-3])
        with self.assertRaises(ValueError):
            stl.read(path, "mm")
        archive = path.with_suffix(".3mf")
        archive.write_bytes(b"prior")
        with self.assertRaises(ValueError):
            three_mf.read(archive)
        resources = {1: three_mf.Resource("Missing", children=((2, ABS),))}
        with self.assertRaises(ValueError):
            three_mf.write(archive, resources, [(1, ABS)], "mm")
        self.assertEqual(archive.read_bytes(), b"prior")
