"""Pick geometry freshly read from STEP, including an oblique assembly placement."""

from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory

import Part

from assembly import actions
from assembly.constraints import fit, fit_search
from assembly.constraints.constraint_refs import picked, resolve
from core.frames import ABS, Frame, dot
from core.model import Document
from core.rigid import compose
from .test_values import Panel


def product():
    d = Document()
    try:
        plate = d.commit(actions.add_component(d, "Housing"))
        shaft = d.commit(actions.add_component(d, "Stem", frame=Frame((34, 0, 0))))
        d.make_work_part(plate)
        stock = d.create("block", "Blank", x=-20, y=-15, length=40, width=30, height=10)
        d.create("hole", "Bore", target=stock, x=4, y=2, diameter=8)
        d.make_work_part(shaft)
        d.create("cylinder", "Bar", diameter=8, height=20)
        d.make_work_part("")
        with TemporaryDirectory() as folder:
            path = Path(folder, "Part.step")
            d.export_step(path)
            imported, _ = Document.from_step(path)
            return imported
    finally:
        d.close()


def geometry(d):
    results = []
    for path in d.model.occurrences:
        state = d.model.at(path)
        (fid,) = state.outputs
        shape = state.shapes[fid]
        cylinder = next(
            f"Face{i}" for i, f in enumerate(shape.Faces, 1) if isinstance(f.Surface, Part.Cylinder)
        )
        rim = next(
            f"Edge{i}" for i, e in enumerate(shape.Edges, 1) if isinstance(e.Curve, Part.Circle)
        )
        results.append((len(shape.Faces), path, fid, shape, cylinder, rim))
    return [r[1:] for r in sorted(results)]


def key(path, fid, ref):
    return path + "@" + fid + ":" + ref


class Imported(Panel):
    def setUp(self):
        d = product()
        self.addCleanup(d.close)
        self.shaft, self.plate = geometry(d)
        self.show(d)

    def test_face_hit_and_cylindrical_normal_constraints(self):
        a, ia, _, ca, _ = self.shaft
        b, ib, _, cb, _ = self.plate
        d = self.d
        self.w.set_filter("face")
        view = self.w.view
        view.orient(ABS.offset((0, 0, 0), (1.5707963267948966, 0, 0)))
        view.fit()
        self.app.processEvents()
        view.repaint()
        expected = key(a, ia, ca)
        hits = view.candidates(view.project(d.model.world[a].point((0, -4, 10))))
        self.assertIn(expected, hits)
        axis = picked(d.model.at(a), ia, ca, "Parallel")
        self.assertIn(".Axis ", axis)
        for kind, target in (("Parallel", 1), ("Perpendicular", 0), ("Angle", 0.5)):
            p = self.panel("constraint/" + kind)
            p.take(expected)
            p.take(key(b, ib, cb))
            if kind == "Angle":
                p.set_value("angle", "60 deg")
            self.assertTrue(p.change, p.feedback.text())
            self.assertEqual(p.value("local"), axis)
            self.assertIn(".Axis ", p.value("remote"))
            aa = compose(p.change.model.world[a], d.model.at(a).frames[p.value("local")])
            bb = compose(p.change.model.world[b], d.model.at(b).frames[p.value("remote")])
            self.assertAlmostEqual(dot(aa.z, bb.z), target)
            self.click(p.cancel)

    def test_fit_and_coaxial_by_actual_rim_after_oblique_move(self):
        d = self.d
        a, ia, _, _, ra = self.shaft
        b, ib, _, _, rb = self.plate
        frame = ABS.offset((25, 30, 37), (0.3, 0.4, 0.2))
        d.commit(actions.move(d, b, frame))
        self.w.sync()
        local = fit.picked_axis(d.model.at(a), ia, ra)
        remote = fit.picked_axis(d.model.at(b), ib, rb)
        for command in ("fit_constraint", "constraint/Coaxial"):
            p = self.panel(command)
            p.take(key(a, ia, ra))
            p.take(key(b, ib, rb))
            self.assertTrue(p.change, p.feedback.text())
            self.assertEqual(p.value("local"), local)
            self.assertEqual(p.value("remote"), remote)
            actual = p.change.model.world[a]
            x, y, _ = frame.local_point(actual.o)
            self.assertLess(dist((x, y), (4, 2)), 1e-6)
            self.assertAlmostEqual(dot(actual.z, frame.z), 1)
            self.click(p.cancel)

    def test_straight_edge_to_plane_and_rim_center_reopen(self):
        d = self.d
        a, ia, _, _, ra = self.shaft
        b, ib, shape, _, rb = self.plate
        straight = next(
            f"Edge{i}" for i, e in enumerate(shape.Edges, 1) if isinstance(e.Curve, Part.Line)
        )
        p = self.panel("constraint/Parallel")
        p.take(key(b, ib, straight))
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("Line direction", p.value("local"))
        self.click(p.ok)
        p = self.panel("constraint/Concentric")
        p.take(key(a, ia, ra))
        p.take(key(b, ib, rb))
        self.assertTrue(p.change, p.feedback.text())
        local, remote = p.value("local"), p.value("remote")
        self.assertIn("Rim axis", local)
        self.click(p.ok)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Rims.FCStd")
            d.save(path)
            other = Document.open(path)
            self.addCleanup(other.close)
            u = compose(other.model.world[a], resolve(other.model.at(a), local))
            v = compose(other.model.world[b], resolve(other.model.at(b), remote))
            self.assertLess(dist(u.o, v.o), 1e-6)
            self.assertLess(dist(u.z, v.z), 1e-6)
        before = d.state()
        graph = d.design
        graph["root"]["mates"][0]["local"] = ib + ".Line direction 0,0,0,3,4,5"
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            d.plan_design(graph)
        self.assertEqual(d.state(), before)

    def test_tolerance_filter_and_preserved_signed_offset(self):
        d = self.d
        a, ia, _, _, _ = self.shaft
        b, ib, _, _, _ = self.plate
        d.commit(actions.move(d, a, Frame((16, 0, 10.05))))
        opts = dict(
            kinds=["Parallel", "Perpendicular", "Distance"], linear="0.1 mm", angular="0.5 deg"
        )
        rows = fit_search.search(d, a, b, opts)
        self.assertEqual({r.kind for r in rows}, set(opts["kinds"]))
        distance = next(r for r in rows if r.kind == "Distance")
        self.assertAlmostEqual(abs(distance.offset), 0.05)
        self.assertFalse(fit_search.search(d, a, b, dict(opts, linear="0.02 mm")))
        d.commit(fit_search.plan(d, opts, moving=a, reference=b, selected=distance))
        self.assertLess(dist(d.model.world[a].o, (16, 0, 10.05)), 1e-7)
        self.assertEqual(d.active.freedom[a], 3)

    def test_capture_current_offset_between_opposed_step_planes(self):
        d = self.d
        a, ia, shaft, _, _ = self.shaft
        b, ib, plate, _, _ = self.plate
        d.commit(actions.move(d, a, Frame((16, 0, 12))))
        before = d.state(), d.depth
        self.w.sync()
        p = self.panel("constraint/Distance")

        def cap(shape, z):
            return next(
                f"Face{i}"
                for i, f in enumerate(shape.Faces, 1)
                if isinstance(f.Surface, Part.Plane) and abs(f.CenterOfMass.z - z) < 1e-7
            )

        p.take(key(a, ia, cap(shaft, 0)))
        p.take(key(b, ib, cap(plate, 10)))
        self.click(p.values.measure)
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(abs(d.result.quantities.read(p.value("distance"), "length")), 2)
        self.assertLess(dist(p.change.model.world[a].o, (16, 0, 12)), 1e-7)
        self.assertLess(dist(p.change.model.world[a].z, (0, 0, 1)), 1e-7)
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.ok)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
