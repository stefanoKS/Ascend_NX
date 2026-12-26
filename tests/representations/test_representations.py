"""Verify display-only geometry, exact containment, source changes and transfer scope."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import FreeCAD as App
import Part

from assembly.actions import add_component
from assembly.components import representation as rep
from assembly.components.representation_geometry import wrapped
from core import display, organize
from core.design import packed_shape
from core.frames import ABS, Frame
from core.inspect_design import bodies
from core.model import Document
from exchange.step import read_step


def fixture(d):
    a = d.commit(add_component(d, "Left plate", new_name="Carrier"))
    d.make_work_part(a)
    base = d.create("block", "Blank", length=20, width=20, height=10)
    hole = d.create(
        "hole", "Bore", target=base, plane=base + ".Top", diameter=4, x=10, y=10, through=True
    )
    owner = d.target
    d.make_work_part("")
    b = d.commit(add_component(d, "Right plate", owner, frame=Frame((20, 0, 0))))
    return a, b, base, hole


def items(model):
    return {e["path"]: e for e in model.scene()}


class Representations(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def reopen(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "representation.FCStd"
            self.d.save(path)
            copy = Document.open(path)
            self.addCleanup(copy.close)
            return copy

    def test_shared_simplification_conserves_mass_and_default_step_roundtrip(self):
        d = self.d
        a, b, _, hole = fixture(d)
        original = 4000 - 40 * pi
        revision = d.revision
        state = d.state(), d.depth
        proposal = rep.save_representation(d, "No drill", "Before detail", [a + "@" + hole])
        self.assertEqual((d.state(), d.depth), state)
        self.assertAlmostEqual(items(proposal.model)[a]["shape"].Volume, 4000)
        d.commit(proposal)
        view = items(d.model)
        self.assertAlmostEqual(view[b]["shape"].Volume, original)
        self.assertFalse(view[a]["pickable"])
        self.assertEqual(d.model.owners[a], d.model.owners[b])
        self.assertEqual(d.model.representations["no drill"]["revision"], revision)
        self.assertAlmostEqual(sum(s.Volume for _, _, s, _ in bodies(d)), original * 2)
        d.commit(rep.save_representation(d, "One", "Omit", [b]))
        self.assertEqual(set(items(d.model)), {a})
        with TemporaryDirectory() as folder:
            path = Path(folder) / "visible.step"
            d.export_step(path)
            root, products, _ = read_step(path)
            uses = products[root]["children"]
            self.assertEqual(len(uses), 2)
            self.assertEqual(uses[0]["definition"], uses[1]["definition"])
            self.assertAlmostEqual(
                products[uses[0]["definition"]]["bodies"][0]["shape"].Volume, original
            )
        copy = self.reopen()
        self.assertEqual(set(items(copy.model)), {a})
        copy.commit(rep.manage(copy, "No drill"))
        self.assertAlmostEqual(items(copy.model)[a]["shape"].Volume, 4000)
        copy.commit(rep.manage(copy, action="Full"))
        self.assertAlmostEqual(items(copy.model)[a]["shape"].Volume, original)
        copy.undo()
        self.assertEqual(copy.model.display["active_representation"], "No drill")

    def test_change_falls_back_to_exact_geometry_and_refreshes_against_new_revision(self):
        d = self.d
        a, b, _, hole = fixture(d)
        d.commit(rep.save_representation(d, "Outline", "Outline", [a, b]))
        self.assertFalse(items(d.model)[a]["shape"].Faces)
        self.assertEqual(len(items(d.model)[a]["shape"].Edges), 12)
        self.assertIs(items(d.model)[a]["shape"], items(d.model)[b]["shape"])
        d.make_work_part(a)
        d.revise(hole, diameter=6)
        self.assertFalse(d.model.proxy)
        self.assertIn("Source changed", rep.display_note(d.model))
        self.assertTrue(display.display_issues(d))
        self.assertAlmostEqual(items(d.model)[b]["shape"].Volume, 4000 - 90 * pi)
        d.make_work_part("")
        d.commit(rep.manage(d, "Outline", "Refresh"))
        self.assertFalse(display.display_issues(d))
        self.assertEqual(len(d.model.proxy), 2)
        d.commit(rep.manage(d, "Outline", "Delete"))
        self.assertFalse(d.model.proxy)

    def test_convex_envelope_contains_sphere_and_rotated_compound_with_clearance(self):
        sphere = Part.makeSphere(12)
        cylinder = Part.makeCylinder(5, 22, App.Vector(10, 3, 8), App.Vector(1, 1, 1))
        compound = Part.makeCompound([cylinder, Part.makeBox(3, 6, 9)])
        for body, gap in ((sphere, 0), (cylinder, 0.4), (compound, 1)):
            hull = wrapped(body, gap)
            self.assertTrue(hull.isValid())
            self.assertTrue(hull.OuterShell.isClosed())
            self.assertGreater(hull.Volume, body.Volume)
            self.assertAlmostEqual(sum(s.Volume for s in body.cut(hull).Solids), 0, places=8)
            self.assertGreaterEqual(
                hull.optimalBoundingBox(False).XMax,
                body.optimalBoundingBox(False).XMax + gap - 1e-6,
            )
            if body is sphere:
                self.assertGreater(len(hull.Faces), 6)
                self.assertLess(hull.Volume, 24**3)

    def test_exterior_removes_cavity_insert_and_contacts_preserving_outer_faces(self):
        d = self.d
        outer = d.commit(add_component(d, "Housing", new_name="Casing"))
        d.make_work_part(outer)
        shell = Part.makeBox(20, 20, 20).cut(Part.makeBox(10, 10, 10, App.Vector(5, 5, 5)))
        d.create("imported", "Cavity", brep=packed_shape(shell))
        d.make_work_part("")
        pin = d.commit(add_component(d, "Pin", frame=Frame((7, 7, 7))))
        d.make_work_part(pin)
        d.create("block", "Pin", length=5, width=5, height=5)
        owner = d.target
        d.make_work_part("")
        top = d.commit(add_component(d, "Foot", owner, frame=Frame((0, 0, 20))))
        d.commit(rep.save_representation(d, "Exterior", "Exterior", [outer, pin, top]))
        view = items(d.model)
        self.assertEqual(set(view), {outer, top})
        self.assertAlmostEqual(view[outer]["shape"].Area, 6 * 400 - 25)
        self.assertAlmostEqual(view[top]["shape"].Area, 5 * 25)
        self.assertFalse(view[top]["shape"].Solids)
        self.assertEqual(len(list(bodies(d))), 3)
        copy = self.reopen()
        self.assertEqual(set(items(copy.model)), {outer, top})

    def test_saved_context_neighbor_and_missing_path_report(self):
        d = self.d
        a, b, _, _ = fixture(d)
        state = display.camera_state(
            d, ABS, (4, 6, 1), (8, 2), 3, "Wireframe", set(), {2}, {}, False
        )
        d.commit(rep.work_context(d, "Together", [a], state))
        self.assertEqual(set(items(d.model)), {a})
        ids = rep.neighbors(d, [a], 0)
        self.assertEqual(ids, [b])
        d.commit(rep.work_context(d, "Together", ids, action="Add"))
        copy = self.reopen()
        self.assertEqual(set(copy.model.context_paths), {a, b})
        self.assertEqual(copy.model.contexts["together"]["state"], state)
        copy.commit(organize.remove(copy, b))
        self.assertFalse(copy.model.context_paths)
        self.assertIn("Missing context", str(display.display_issues(copy)))
        with self.assertRaisesRegex(ValueError, "Missing context"):
            rep.work_context(copy, "Together", action="Restore")

    def test_native_validation_unknown_sources_and_invalid_edits(self):
        d = self.d
        a, b, _, _ = fixture(d)
        d.commit(rep.save_representation(d, "Wrap", "Envelope", [a], ".5 mm"))
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            rep.save_representation(d, "All", "Omit", [a, b])
        with self.assertRaises(ValueError):
            rep.save_representation(d, "Missing", "Outline", ["C" + "1" * 32])
        for bad in (
            dict(signature="bad"),
            dict(revision=-1),
            dict(members=["F1"]),
            dict(kind="Mesh"),
            dict(clearance_mm=-1),
        ):
            graph = d.design
            graph["root"]["display"]["representations"][0].update(bad)
            with self.assertRaises(ValueError):
                d.plan_design(graph)
        self.assertEqual((d.state(), d.depth), before)
