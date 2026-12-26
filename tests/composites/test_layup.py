"""Cross-check layup definitions against analytic area, direction and volume."""

from math import dist, pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from FreeCAD import Vector
import Part

from assembly.actions import add_component
from composites.guides import traces
from composites.layup import starter
from core.cad_values import point
from core.design import packed_shape
from core.frames import Frame
from core.model import Document
from direct.seeds import face_seed
from exchange.step import read_step


def ply(angle=0, **fields):
    return dict(dict(material="UD", thickness=0.25, angle=angle, offset=0), **fields)


class Laminate(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def tool(self, s):
        return self.d.create("imported", "Form " + str(self.d.depth), brep=packed_shape(s))

    def layout(self, tool, face="Top", plies=None, **kw):
        return self.d.create(
            "laminate",
            "Stack " + str(self.d.depth),
            target=tool,
            face=face,
            plies=starter() if plies is None else plies,
            **kw,
        )

    def report(self, uid):
        result = self.d.active.laminates[uid]
        self.assertEqual(len(self.d.active.shapes[uid].Solids), len(result["plies"]))
        for layer in result["plies"]:
            layer["shape"].check(True)
            self.assertTrue(layer["shape"].isValid())
            self.assertAlmostEqual(layer["shape"].Volume, layer["area"] * layer["thickness"], 6)
        return result

    def reject(self, uid, **fields):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **fields)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_hole_boundary_end_trims_direction_and_reopen(self):
        d = self.d
        d.parameter("Tape", "length", ".25 mm")
        base = d.create("block", "Mold", length=60, width=30, height=6)
        region = [
            dict(type="rectangle", x=10, y=5, width=40, height=20),
            dict(type="circle", x=30, y=15, diameter=6),
        ]
        sketch = d.create("sketch", "Boundary", plane=base + ".Top", elements=region)
        rows = [ply(0, thickness="Tape"), ply(45, offset=3), ply(-45, offset=3)]
        before = d.state(), d.depth
        args = dict(target=base, face="Top", profile=sketch, plies=rows, check_balance=True)
        trial = d.plan_feature("laminate", "Overlay", args)
        self.assertEqual((d.state(), d.depth), before)
        uid = d.commit(trial)
        self.assertEqual(set(d.active.outputs), {uid})
        report = self.report(uid)
        self.assertFalse(report["symmetric"])
        self.assertTrue(report["balanced"])
        self.assertAlmostEqual(report["volume"], (800 + 2 * 680 - 27 * pi) / 4, 6)
        self.assertLess(dist(report["plies"][1]["direction"], (sqrt(0.5), sqrt(0.5), 0)), 1e-8)
        self.assertFalse(d.active.shapes[uid].isInside(Vector(30, 15, 6.3), 1e-7, False))
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        d.revise(base, height=8)
        self.assertAlmostEqual(self.report(uid)["plies"][0]["start"][2], 8)
        d.parameter("Tape", "length", ".5 mm")
        self.assertAlmostEqual(self.report(uid)["thickness"], 1)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "plies.FCStd"
            d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            self.assertAlmostEqual(
                fresh.active.laminates[uid]["volume"], (800 + 680 - 18 * pi) / 2, 5
            )
            fresh.revise(uid, axis="ABS.Y", rotation=90, keep_original=True)
            self.assertLess(
                dist(fresh.active.laminates[uid]["plies"][0]["direction"], (-1, 0, 0)), 1e-8
            )
            self.assertIn(base, fresh.active.outputs)
        self.reject(uid, plies=[ply(offset=2), ply()])
        self.reject(uid, plies=[ply(offset=20)])
        self.reject(uid, axis="ABS.Z")
        self.reject(uid, reverse=True)

    def test_cylinder_developed_length_geodesics_and_sector(self):
        form = self.tool(Part.makeCylinder(12, 40, Vector(10, 8, 3), Vector(0, 1, 0), 150))
        uid = self.layout(
            form,
            "Unique Cylinder",
            [ply(), ply(45), ply(-45), ply(90)],
            sector=True,
            start_angle=30,
            sweep_angle=90,
        )
        report = self.report(uid)
        self.assertAlmostEqual(report["volume"], pi * (13**2 - 12**2) * 40 / 4, 5)
        for i, row in enumerate(report["plies"]):
            self.assertAlmostEqual(row["width"], (12 + i / 4 + 0.125) * pi / 2, 6)
            self.assertAlmostEqual(row["length"], 40)
            axis = Vector(0, 1, 0)
            radial = Vector(*row["normal"])
            direction = Vector(*row["direction"])
            self.assertAlmostEqual(direction.dot(radial), 0)
            self.assertAlmostEqual(direction.dot(axis), [1, sqrt(0.5), sqrt(0.5), 0][i])
            self.assertAlmostEqual(
                direction.dot(radial.cross(axis)), [0, sqrt(0.5), -sqrt(0.5), 1][i]
            )
            paths = traces(row)
            self.assertEqual(len(paths.Edges), 7)
            for edge in paths.Edges:
                for p in [point(v) for v in edge.Vertexes]:
                    self.assertAlmostEqual(
                        (p - Vector(10, 8, 3)).cross(axis).Length, 12 + (i + 1) * 0.25, 5
                    )
        self.reject(uid, sweep_angle=140)
        self.reject(uid, axis="ABS.Z")
        self.reject(uid, plies=[ply(0, offset=22)])

    def test_bore_inward_stack_and_sheet_reverse(self):
        ring = Part.makeCylinder(15, 12).cut(Part.makeCylinder(10, 12))
        bore = next(
            i
            for i, f in enumerate(ring.Faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius == 10
        )
        uid = self.layout(self.tool(ring), face_seed(ring, "Face" + str(bore)))
        self.assertAlmostEqual(self.report(uid)["volume"], pi * 12 * (100 - 81), 5)
        self.reject(uid, plies=[ply(thickness=11)])
        sheet = self.tool(Part.makePlane(14, 12))
        lay = self.layout(sheet, reverse=True)
        self.assertEqual(self.report(lay)["plies"][0]["normal"], (0, 0, -1))
        self.assertAlmostEqual(self.d.active.shapes[lay].optimalBoundingBox(False).ZMin, -1)

    def test_repetition_balance_symmetry_and_invalid_stack(self):
        base = self.d.create("block", "Mold", length=20, width=20, height=3)
        f = self.layout(
            base,
            plies=[ply(45), ply(-45)],
            count=2,
            mirror=True,
            check_balance=True,
            check_symmetry=True,
        )
        report = self.report(f)
        self.assertAlmostEqual(report["thickness"], 2)
        self.assertEqual([p["angle"] for p in report["plies"]], [45, -45] * 2 + [-45, 45] * 2)
        for fields in [
            dict(plies=[]),
            dict(plies=[ply(45), ply(-45, material="Other")]),
            dict(plies=[ply(thickness=0)]),
            dict(plies=[ply(material="   ")]),
            dict(plies=[ply(45), ply(-45, thickness=0.3)]),
            dict(count=20),
            dict(height=1.9),
            dict(face="Bottom", mirror=False),
            dict(mirror="yes"),
            dict(plies=[["UD", 0.25, 10]]),
            dict(face="Face2"),
            dict(rotation="3 mm"),
        ]:
            with self.subTest(fields=fields):
                self.reject(f, **fields)
        self.d.revise(f, plies=[ply(45), ply(135)])
        self.assertTrue(self.report(f)["balanced"])

    def test_step_retains_plies_and_shared_installed_poses(self):
        d = self.d
        a = d.commit(add_component(d, "Tube A", new_name="Sleeve"))
        d.make_work_part(a)
        stock = d.create("cylinder", "Mandrel", diameter=12, height=20)
        uid = self.layout(stock, "Unique Cylinder")
        d.revise(stock, diameter=16)
        self.assertAlmostEqual(self.report(uid)["volume"], pi * (81 - 64) * 20, 5)
        definition = d.target
        d.make_work_part("")
        d.commit(add_component(d, "Tube B", definition, frame=Frame((30, 0, 0))))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "paired.step"
            d.export_step(path)
            root, parts, _ = read_step(path)
            children = parts[root]["children"]
            self.assertEqual(len(children), 2)
            self.assertEqual(len({c["definition"] for c in children}), 1)
            self.assertEqual(sorted(c["frame"].o[0] for c in children), [0, 30])
            bodies = parts[children[0]["definition"]]["bodies"]
            solids = [s for body in bodies for s in body["shape"].Solids]
            self.assertEqual(len(solids), 4)
            for i, s in enumerate(sorted(solids, key=lambda s: s.Volume)):
                self.assertAlmostEqual(
                    s.Volume, pi * ((8 + (i + 1) / 4) ** 2 - (8 + i / 4) ** 2) * 20, 5
                )
