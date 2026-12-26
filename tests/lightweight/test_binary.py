"""Real CAD tessellation, independent reading and self-contained GLB checks."""

import json
from math import dist, pi, sqrt
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions
from core.display import appearance
from core.frames import ABS, Frame
from core.model import Document
from core.organize import modify
from lightweight import reader, transfer, writer
from neutral_io import facets


def fixture(d):
    a = d.commit(
        actions.add_component(d, "Bracket A", frame=ABS.offset((40, 10, 5), (0, 0, pi / 2)))
    )
    d.make_work_part(a)
    child = d.commit(actions.add_component(d, "Bolt α", frame=Frame((5, 3, 2))))
    d.make_work_part(a + "/" + child)
    key = d.create("block", "Head", length=12, width=8, height=3)
    d.commit(modify(d, key, color=[0.32, 0.5, 0.79]))
    d.make_work_part(a)
    second = d.commit(
        actions.add_component(d, "Bolt β", d.model.owners[a + "/" + child], frame=Frame((35, 3, 2)))
    )
    d.make_work_part("")
    b = d.commit(
        actions.add_component(d, "Bracket B", d.model.owners[a], frame=Frame((-70, 10, 5)))
    )
    return a, b, child, second


def labels(d):
    return {d.model.label(k): k for k in d.model.occurrences}


def external():
    # Build a foreign, interleaved position + normal stream and one unindexed triangle.
    blob = b"".join(pack("<6f", *point, 0, 1, 0) for point in ((0, 0, 0), (1, 0, 0), (0, 0, -0.5)))
    meta = dict(
        asset=dict(version="2.0"),
        scenes=[dict(nodes=[0])],
        nodes=[
            dict(
                name="Foreign",
                mesh=0,
                translation=[2, 3, -1],
                rotation=[0, sqrt(0.5), 0, sqrt(0.5)],
            )
        ],
        meshes=[
            dict(name="Panel", primitives=[dict(attributes=dict(POSITION=0, NORMAL=1), material=0)])
        ],
        materials=[dict(pbrMetallicRoughness=dict(baseColorFactor=[0.25, 1, 0, 1]))],
        buffers=[dict(byteLength=len(blob))],
        bufferViews=[dict(buffer=0, byteLength=len(blob), byteStride=24)],
        accessors=[
            dict(
                bufferView=0,
                componentType=5126,
                type="VEC3",
                count=3,
                min=[0, 0, -0.5],
                max=[1, 0, 0],
            ),
            dict(bufferView=0, componentType=5126, type="VEC3", count=3, byteOffset=12),
        ],
    )
    return meta, blob


def encode(meta, blob):
    raw = json.dumps(meta).encode()
    raw += b" " * (-len(raw) % 4)
    return (
        pack("<4sIIII", b"glTF", 2, 28 + len(raw) + len(blob), len(raw), 0x4E4F534A)
        + raw
        + pack("<II", len(blob), 0x004E4942)
        + blob
    )


class Binary(TestCase):
    def doc(self, units="mm"):
        d = Document(units)
        self.addCleanup(d.close)
        return d

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "Preview.glb"

    def test_shared_mesh_occurrences_hierarchy_colors_native_persistence_and_undo(self):
        source = self.doc()
        a, b, c, g = fixture(source)
        before = source.state(), source.depth, source.path
        report = writer.export(source, self.file)
        self.assertEqual(
            (report.meshes, report.uses, report.nodes, report.triangles, report.expanded),
            (1, 4, 7, 12, 48),
        )
        self.assertEqual((source.state(), source.depth, source.path), before)
        self.assertEqual(len(next(iter(source.model.at(a + "/" + c).shapes.values())).Solids), 1)
        d = self.doc()
        old = d.state(), d.depth
        change, imported = transfer.plan_import(d, self.file)
        self.assertEqual((d.state(), d.depth), old)
        self.assertEqual(report, imported)
        root = d.commit(change)
        paths = labels(d)
        arms = [paths["Untitled / " + name] for name in ("Bracket A", "Bracket B")]
        self.assertEqual(len({d.model.owners[k] for k in arms}), 1)
        leaves = [k for k in d.model.occurrences if d.model.at(k).outputs]
        self.assertEqual(len({d.model.owners[k] for k in leaves}), 1)
        for label, key in labels(source).items():
            here = paths["Untitled / " + label]
            self.assertLess(dist(d.model.world[here].o, source.model.world[key].o), 1e-6)
            self.assertLess(dist(d.model.world[here].x, source.model.world[key].x), 1e-7)
        state = d.model.at(leaves[0])
        (uid,) = state.outputs
        self.assertIn(uid, state.facets)
        self.assertFalse(state.shapes[uid].Solids)
        self.assertEqual(len(state.shapes[uid].Faces), 12)
        self.assertTrue(state.outputs[uid]["construction"])
        self.assertLess(dist(state.outputs[uid]["color"], (0.32, 0.5, 0.79)), 1e-7)
        args = state.outputs[uid]["args"]
        self.assertEqual((args["format"], args["units"]), ("GLB", "m"))
        with self.assertRaisesRegex(ValueError, "metres"):
            facets.decode(dict(args, units="mm"))
        native = self.file.with_suffix(".FCStd")
        d.save(native)
        reopened = Document.open(native)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.state(), d.state())
        self.assertEqual(writer.prepare(reopened, root)[1].expanded, 48)
        d.undo()
        self.assertEqual((d.state(), d.depth), old)

    def test_occurrence_material_overrides_keep_geometry_shared(self):
        d = self.doc()
        a, b, c, g = fixture(d)
        d.commit(appearance(d, b + "/" + c, [0.8, 0.4, 0.2], 25))
        result = writer.export(d, self.file)
        self.assertEqual((result.meshes, result.colors, result.triangles), (2, 2, 12))
        target = self.doc()
        target.commit(transfer.plan_import(target, self.file)[0])
        items = list(target.model.scene())
        self.assertEqual(len(items), 4)
        self.assertEqual(len({target.model.owners[e["path"]] for e in items}), 1)
        (special,) = [e for e in items if e.get("opacity") == 0.75]
        self.assertTrue(target.model.label(special["path"]).endswith("Bracket B / Bolt α"))
        self.assertLess(dist(special["color"], (0.8, 0.4, 0.2)), 1e-6)

    def test_sheet_and_curved_guide_tessellation_preserve_exact_source(self):
        from core.guide import guide

        d = guide()
        self.addCleanup(d.close)
        line = d.create(
            "sketch", "Edge", plane="ABS.XY", elements=[dict(type="line", x=0, y=0, x2=10, y2=0)]
        )
        d.create("extrude", "Screen", section=line, plane="ABS.XY", output="Sheet", end=12)
        original = d.state(), d.depth
        report = writer.export(d, self.file)
        self.assertGreater(report.triangles, 100)
        target = self.doc()
        target.commit(transfer.plan_import(target, self.file)[0])
        self.assertEqual(len(target.model.occurrences), report.nodes)
        self.assertEqual((d.state(), d.depth), original)
        self.assertTrue(any(name.endswith("Pin-L") for name in labels(target)))
        self.assertFalse(
            any(s.Solids for p in target.model.world for s in target.model.at(p).shapes.values())
        )

    def test_independent_vtk_glb_reader_measures_metres_and_world_axis(self):
        from vtkmodules.vtkIOGeometry import vtkGLTFReader

        d = self.doc()
        fixture(d)
        writer.export(d, self.file)
        vtk = vtkGLTFReader()
        vtk.SetFileName(str(self.file))
        vtk.Update()
        self.assertEqual(vtk.GetErrorCode(), 0)
        root = vtk.GetOutput()
        it = root.NewIterator()
        it.VisitOnlyLeavesOn()
        it.InitTraversal()
        bounds = []
        while not it.IsDoneWithTraversal():
            obj = it.GetCurrentDataObject()
            if obj and obj.GetNumberOfCells():
                self.assertEqual(obj.GetNumberOfCells(), 12)
                bounds.append(tuple(obj.GetBounds()))
            it.GoToNextItem()
        self.assertEqual(len(bounds), 4)
        self.assertLess(
            min(dist(box, (0.029, 0.037, 0.007, 0.010, -0.027, -0.015)) for box in bounds),
            1e-6,
            bounds,
        )

    def test_foreign_interleaved_y_up_metres_and_quaternion_in_inch_project(self):
        self.file.write_bytes(encode(*external()))
        d = self.doc("in")
        uid = d.commit(transfer.plan_import(d, self.file)[0])
        frame = d.active.poses[uid]
        self.assertEqual(frame.o, (2000, 1000, 3000))
        self.assertLess(dist(frame.x, (0, 1, 0)), 1e-7)
        state = d.model.at(uid)
        (rec,) = state.outputs.values()
        self.assertAlmostEqual(next(iter(state.shapes.values())).Area, 250000, places=5)
        self.assertAlmostEqual(rec["color"][0], 0.53709873)
        self.assertEqual(d.units, "in")

    def test_external_resources_cycles_bounds_shear_and_truncation_are_rejected(self):
        d = self.doc()
        before = d.state(), d.depth
        original = encode(*external())
        for case in (original[:-1], b"bad", b"glTF" + original[4:50]):
            with self.assertRaises(ValueError):
                reader.decode(case)
        for edit in (
            lambda m: m["buffers"][0].update(uri="outside.bin"),
            lambda m: m.update(images=[dict(uri="https://example.invalid/no-file")]),
            lambda m: m["nodes"][0].update(children=[0]),
            lambda m: m["nodes"][0].update(scale=[-1, 1, 1]),
            lambda m: m["nodes"].__setitem__(
                0, dict(mesh=0, matrix=[1, 0.5, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
            ),
            lambda m: m["accessors"][0].update(count=300000000),
            lambda m: m["accessors"][0].update(byteOffset=24),
            lambda m: m["bufferViews"][0].update(byteLength=1),
            lambda m: m["meshes"][0]["primitives"][0].update(mode=1),
        ):
            meta, blob = external()
            edit(meta)
            self.file.write_bytes(encode(meta, blob))
            with self.assertRaises(ValueError):
                transfer.plan_import(d, self.file)
            self.assertEqual((d.state(), d.depth), before)
        unchanged = self.file.read_bytes()
        with self.assertRaises(ValueError):
            writer.export(d, self.file)
        self.assertEqual(self.file.read_bytes(), unchanged)
