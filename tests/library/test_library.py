"""T002–T006 typed metadata, dependency graph, exact mass and real navigator picks."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from analysis_tools.properties import mass_properties
from analysis_tools.selection import occurrence
from assembly.actions import add_component
from core import library, organize
from core.guide import guide
from core.inspect_design import metrics
from core.library_graph import DependencyGraph, model_check
from core.model import Document
from ui.window import Window


def fixture():
    d = Document()
    solid = d.create("block", "Block", length=10, width=10, height=10)
    component = d.commit(add_component(d, "Insert", new_name="Insert part"))
    return d, solid, component


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.d, self.solid, self.component = fixture()
        self.addCleanup(self.d.close)

    def test_typed_attributes_search_undo_and_identity(self):
        d = self.d
        retained = d.active.shapes[self.solid]
        for uid, key, kind, value in [
            (d.target, "Notes", "Text", "Panel blue"),
            (self.solid, "Finish", "Integer", "42"),
            (self.component, "Score", "Real", "2.75"),
            (self.component, "Released", "Boolean", "yes"),
        ]:
            d.commit(library.attribute(d, uid, key, kind, value))
        self.assertEqual(len(library.search_attributes(d)), 4)
        self.assertEqual(library.search_attributes(d, "BLUE")[0]["id"], d.target)
        self.assertEqual(library.search_attributes(d, kind="Real")[0]["value"], 2.75)
        self.assertIs(library.search_attributes(d, "Released")[0]["value"], True)
        d.commit(organize.modify(d, self.solid, name="Housing", hidden=True))
        self.assertIs(d.active.shapes[self.solid], retained)
        self.assertTrue(d.active.outputs[self.solid]["hidden"])
        d.commit(library.attribute(d, self.solid, "Finish", "Integer", 99))
        d.commit(library.attribute(d, self.solid, "Finish", remove=True))
        self.assertEqual(library.search_attributes(d, "Finish"), [])
        d.undo()
        self.assertEqual(library.search_attributes(d, "Finish")[0]["value"], 99)
        d.undo()
        self.assertEqual(library.search_attributes(d, "Finish")[0]["value"], 42)
        before = d.depth, d.state()
        for kind, value in (
            ("Integer", "2.5"),
            ("Real", "NaN"),
            ("Boolean", "sometimes"),
            ("Address", "q"),
        ):
            with self.assertRaises(ValueError):
                library.attribute(d, self.component, "Status", kind, value)
        self.assertEqual((d.depth, d.state()), before)

    def test_material_assignment_propagation_and_mass(self):
        d = self.d
        d.commit(library.material(d, "Batch A", 2700, "kg/m³"))
        d.commit(library.assign_material(d, self.solid, "Batch A"))

        def verify(density):
            r = d.active.outputs[self.solid]
            self.assertAlmostEqual(
                metrics(d.active.shapes[self.solid], r["density"])["mass"], density
            )
            self.assertAlmostEqual(mass_properties(occurrence(d, "", True)).values["Mass"], density)

        verify(2.7)
        d.commit(library.material(d, "Batch A", 5.4))
        verify(5.4)
        d.undo()
        verify(2.7)
        with self.assertRaisesRegex(ValueError, "Clear"):
            library.material(d, "Batch A", remove=True)
        with self.assertRaisesRegex(ValueError, "positive"):
            library.material(d, "Batch A", -50)
        with self.assertRaisesRegex(ValueError, "material"):
            library.assign_material(d, self.solid, "Missing")
        corrupt = d.design
        corrupt[d.target]["features"][0]["density"] = 1
        with self.assertRaisesRegex(ValueError, "material"):
            d.plan_design(corrupt)
        d.commit(library.assign_material(d, self.solid, ""))
        d.commit(library.material(d, "Batch A", remove=True))
        self.assertNotIn("Batch A", library.catalog(d.design[d.target]))
        self.assertAlmostEqual(mass_properties(occurrence(d, "", True)).values["Mass"], 7.85)

    def test_native_stale_selection_repair_and_reopen(self):
        d = self.d
        datum = d.add("csys", "Frame")
        d.commit(library.attribute(d, self.component, "Tag", "Text", "Left"))
        d.commit(library.material(d, "Custom", 3200, "kg/m³"))
        d.commit(library.assign_material(d, self.solid, "Custom"))
        d.commit(library.selection_set(d, "Fixture", [datum, self.solid, self.component]))
        d.commit(organize.remove(d, datum))
        replacement = d.add("csys", "Frame")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.FCStd"
            d.save(path)
            loaded = Document.open(path)
            try:
                self.assertEqual(library.search_attributes(loaded, "Tag")[0]["value"], "Left")
                self.assertAlmostEqual(loaded.active.outputs[self.solid]["density"], 3.2)
                live, stale = library.recall(loaded, "Fixture")
                self.assertEqual(live, [self.solid, self.component])
                self.assertEqual(stale, [datum])
                self.assertEqual(model_check(loaded)[0]["category"], "Selection")
                loaded.commit(
                    library.selection_set(loaded, "Fixture", [*live, replacement], action="Update")
                )
                self.assertFalse(model_check(loaded))
                loaded.commit(library.selection_set(loaded, "Fixture", action="Delete"))
                with self.assertRaises(ValueError):
                    library.recall(loaded, "Fixture")
                loaded.undo()
                self.assertEqual(library.recall(loaded, "Fixture"), ([*live, replacement], []))
            finally:
                loaded.close()

    def test_dependencies_across_groups_expressions_mates_and_links(self):
        d = guide()
        self.addCleanup(d.close)
        d.parameter("Base", "length", "10 mm")
        d.parameter("HalfSpacing", "length", "Base + 25 mm")
        graph = DependencyGraph(d)
        self.assertFalse(graph.missing)
        downstream = graph.trace("=Base", "Downstream")
        labels = {row["name"] for row in downstream}
        self.assertTrue(
            {
                "Expression · HalfSpacing",
                "Plate / Left bore",
                "Plate / Locating holes",
                "Guide / Left axis",
                "Guide / Pin-L",
            }
            <= labels
        )
        pin = d.design[d.target]["components"][1]["id"]
        parents = graph.trace(pin, "Upstream", False)
        self.assertTrue(any(r["role"] == "Driving constraint" for r in parents))
        donor = next(r for p in d.design.values() for r in p["features"] if r["op"] == "linked")
        self.assertEqual(graph.upstream[donor["id"]][donor["args"]["feature"]], "Linked geometry")
        self.assertFalse(model_check(d))

    def test_check_filter_duplicate_geometry_and_missing_suppressed_reference(self):
        d = self.d
        duplicate = d.create("block", "Block")
        issues = model_check(d)
        self.assertEqual({r["id"] for r in issues}, {self.solid, duplicate})
        self.assertEqual(len(model_check(d, selection=[duplicate])), 1)
        self.assertFalse(model_check(d, names=False))
        with patch.dict(d.active.shapes, {self.solid: None}):
            issues = model_check(d, names=False)
            self.assertEqual(issues[0]["category"], "Geometry")
        d.commit(organize.rename(d, duplicate, "Second"))
        f = d.create("scale_body", "Size", target=duplicate, factor=2)
        d.commit(organize.modify(d, f, suppressed=True))
        d.commit(organize.remove(d, duplicate))
        self.assertEqual(model_check(d)[0]["category"], "Reference")
        with self.assertRaises(ValueError):
            model_check(d, names=False, geometry=False, references=False)

    def test_suppressed_reference_uses_the_exact_datum_support(self):
        d = self.d
        boss = d.create(
            "boss", "Cap", target=self.solid, plane=self.solid + ".Top", diameter=4, x=5, y=5
        )
        d.commit(organize.modify(d, boss, suppressed=True))
        d.revise(boss, plane=self.solid + ".Missing")
        issues = model_check(d)
        self.assertTrue(any(row["id"] == boss and "Missing" in row["message"] for row in issues))
        d.revise(boss, plane=self.solid + ".Top")
        self.assertFalse(model_check(d))


class LibraryUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d, self.solid, self.component = fixture()
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.show()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, kind, selected="", **values):
        self.w.select(selected)
        self.w.command(kind)
        self.app.processEvents()
        task = self.w.editor
        self.assertIsNotNone(task, self.w.prompt.text())
        for key, value in values.items():
            self.assertTrue(task.set_value(key, value), key)
        return task

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_pick_search_attribute_assign_grade_and_properties(self):
        task = self.panel("attributes", title="Size code", type="Integer", value="12")
        self.w.select(self.component)
        self.assertEqual(task.value("target"), self.component)
        self.click(task.ok)
        task = self.panel("attributes", query="size")
        self.assertEqual(task.results.count(), 1)
        QTest.mouseClick(
            task.results.viewport(),
            Qt.MouseButton.LeftButton,
            pos=task.results.visualItemRect(task.results.item(0)).center(),
        )
        self.assertEqual(task.value("title"), "Size code")
        task.set_value("value", "22")
        self.click(task.ok)
        self.assertEqual(library.search_attributes(self.d, "Size code")[0]["value"], 22)
        task = self.panel("materials", action="Save", name="Grade", unit="kg/m³", density="3500")
        self.click(task.ok)
        task = self.panel("materials", self.solid, material="Grade")
        self.assertIn("3.5 g", task.feedback.text())
        self.click(task.ok)
        task = self.panel("properties", self.solid, density=6)
        self.click(task.ok)
        self.assertFalse(self.d.active.outputs[self.solid]["material"])
        self.assertEqual(float(self.d.active.outputs[self.solid]["density"]), 6)

    def test_selection_recall_real_navigators_and_read_only_browsers(self):
        task = self.panel("selection_sets", self.solid, name="Multi")
        self.w.select(self.component)
        self.assertEqual(task.members[self.component].checkState(), Qt.Checked)
        self.click(task.ok)
        depth = self.d.depth
        self.click(self.panel("selection_sets", action="Recall", selection="Multi").ok)
        self.assertCountEqual(self.w.selected_ids(), [self.solid, self.component])
        task = self.panel("dependencies", self.solid, direction="Downstream")
        self.assertGreater(task.results.count(), 0)
        self.click(task.cancel)
        task = self.panel("model_check")
        self.assertIn("No issues", task.feedback.text())
        self.click(task.cancel)
        self.assertEqual(self.d.depth, depth)
