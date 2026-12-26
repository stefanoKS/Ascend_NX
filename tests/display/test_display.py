"""Exact geometry separation, restored camera state and offscreen Qt workflows."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component, move, make_unique
from core import display, library, organize
from core.frames import ABS, Frame
from core.inspect_design import bodies
from core.model import Document
from exchange.step import read_step
from ui.commands.review.display_tasks import capture_scene, snapshot
from ui.window import Window


def fixture():
    doc = Document()
    a = doc.commit(add_component(doc, "Pin L", new_name="Turning", frame=Frame((-25, 0, 0))))
    key = doc.model.owners[a]
    doc.make_work_part(a)
    lower = doc.create("block", "Foot", length=10, width=10, height=10)
    upper = doc.create("block", "Head", length=6, width=6, height=5, z=12)
    doc.commit(display.reference_set(doc, "Light", [upper]))
    doc.make_work_part("")
    b = doc.commit(
        add_component(doc, "Pin R", key, frame=Frame((25, 0, 0)).offset((0, 0, 0), (0, 0, pi / 2)))
    )
    return doc, a, b, lower, upper


class DisplayState(unittest.TestCase):
    def setUp(self):
        self.d, self.a, self.b, self.lower, self.upper = fixture()
        self.addCleanup(self.d.close)

    def test_reference_set_changes_one_occurrence_and_no_exchange_geometry(self):
        d = self.d
        before = d.state(), d.depth
        change = display.assign_reference_set(d, self.a, "Light")
        self.assertEqual((d.state(), d.depth), before)
        self.assertEqual(len(list(change.model.scene())), 3)
        d.commit(change)
        entries = {(item["path"], item["feature"]) for item in d.model.scene()}
        self.assertEqual(
            entries, {(self.a, self.upper), (self.b, self.upper), (self.b, self.lower)}
        )
        self.assertEqual(d.model.owners[self.a], d.model.owners[self.b])
        self.assertEqual(len(list(bodies(d))), 4)
        d.undo()
        self.assertEqual(len(list(d.model.scene())), 4)
        d.redo()
        d.commit(display.appearance(d, self.a, [0.2, 0.4, 0.6], 40))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "views.FCStd"
            d.save(path)
            opened = Document.open(path)
            try:
                values = list(opened.model.scene())
                self.assertEqual(len(values), 3)
                self.assertEqual([item.get("opacity", 1) for item in values], [0.6, 1, 1])
                out = path.with_suffix(".step")
                report = opened.export_step(out)
                self.assertEqual(
                    (report["definitions"], report["occurrences"], report["solids"]), (2, 2, 4)
                )
                self.assertAlmostEqual(report["volume_mm3"], 2360)
                root, products, _ = read_step(out)
                left, right = products[root]["children"]
                self.assertEqual(left["definition"], right["definition"])
                self.assertEqual(len(products[left["definition"]]["bodies"]), 2)
            finally:
                opened.close()

    def test_assembly_subset_nested_search_and_comparison(self):
        d = self.d
        sub = d.commit(add_component(d, "Carrier L", new_name="Carrier"))
        owner = d.model.owners[sub]
        d.make_work_part(sub)
        child = d.commit(add_component(d, "Inner", d.model.owners[self.a]))
        spare = d.commit(add_component(d, "Spare", d.model.owners[self.a], frame=Frame((0, 50, 0))))
        d.commit(display.reference_set(d, "Driving", [child]))
        d.commit(library.attribute(d, child, "Finish", "Text", "Blue"))
        d.make_work_part("")
        other = d.commit(add_component(d, "Carrier R", owner, frame=Frame((10, 30, 40))))
        self.assertFalse(display.compare_assemblies(d, sub, other))
        self.assertEqual(len(display.find_components(d, "Finish=blue", "Attribute")), 2)
        self.assertEqual(
            display.find_components(d, "Carrier R/Inner", "Path")[0]["path"], other + "/" + child
        )
        d.commit(display.assign_reference_set(d, sub, "Driving"))
        paths = {item["path"] for item in d.model.scene()}
        self.assertNotIn(sub + "/" + spare, paths)
        self.assertIn(other + "/" + spare, paths)
        d.commit(make_unique(d, other, "Alternate"))
        d.make_work_part(other)
        inner, peer = d.design[d.target]["components"]
        d.commit(move(d, inner["id"], Frame((0, 60, 0))))
        d.commit(organize.remove(d, peer["id"]))
        d.commit(add_component(d, "Backup", d.model.owners[self.a]))
        changes = display.compare_assemblies(d, sub, other)
        self.assertCountEqual([item[0] for item in changes], ["Added", "Repositioned", "Removed"])

    def test_missing_path_warning_and_rejected_inputs(self):
        d = self.d
        d.commit(display.appearance(d, self.a, [0.2, 0.4, 0.6], 70))
        d.commit(display.assign_reference_set(d, self.a, "Light"))
        d.make_work_part(self.a)
        with self.assertRaisesRegex(ValueError, "assigned"):
            display.reference_set(d, "Light", action="Delete")
        d.make_work_part("")
        before = d.state(), d.depth
        for fn in [
            lambda: display.layer(d, 0, action="Work"),
            lambda: display.layer(d, 257, action="Work"),
            lambda: display.assign_reference_set(d, self.b, "wrong"),
            lambda: display.appearance(d, self.b, [0, 0.1, 1], 101),
            lambda: display.reference_set(d, "Foreign", [self.upper]),
        ]:
            with self.assertRaises(ValueError):
                fn()
            self.assertEqual((d.state(), d.depth), before)
        d.commit(organize.remove(d, self.a))
        self.assertEqual(len(display.display_issues(d)), 2)
        d.commit(display.clear_unavailable(d))
        self.assertFalse(display.display_issues(d))


class DisplayUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d, self.a, self.b, self.lower, self.upper = fixture()
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.show()
        self.app.processEvents()
        self.w.view.fit()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, kind, uid="", **values):
        self.w.select(uid)
        self.w.command(kind)
        self.app.processEvents()
        t = self.w.editor
        self.assertIsNotNone(t, self.w.prompt.text())
        for k, v in values.items():
            self.assertTrue(t.set_value(k, v), k)
        return t

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_world_camera_named_hide_show_work_and_display_switches(self):
        w = self.w
        v = w.view
        v.focus = (3, 4, 2)
        v.camera = ABS
        v.scale = 3.5
        v.pan = QPointF(9, 11)
        v.display_style = "Wireframe"
        v.hidden_layers = {4}
        self.click(self.panel("named_views", name="Plan").ok)
        self.click(self.panel("hide_in_view", self.a).ok)
        self.assertEqual(len(w.scene_ids), 2)
        self.click(self.panel("named_views", action="Save", name="Right only").ok)
        self.click(self.panel("show_in_view", self.a).ok)
        self.assertEqual(len(w.scene_ids), 4)
        before = self.d.depth
        task = self.panel("named_views", entry="Right only")
        self.assertEqual(len(w.scene_ids), 2)
        self.click(task.cancel)
        self.assertEqual(len(w.scene_ids), 4)
        self.assertEqual(self.d.depth, before)
        w.switch_work(self.b)
        v.focus = (55, 0, 0)
        v.scale = 1
        v.display_style = "Shaded"
        self.click(self.panel("named_views", entry="Right only").ok)
        self.assertLess(dist(self.d.model.world[self.b].point(v.focus), (3, 4, 2)), 1e-7)
        self.assertLess(dist(self.d.model.world[self.b].vector(v.camera.x), (1, 0, 0)), 1e-7)
        self.assertEqual((v.scale, v.pan, v.display_style), (3.5, QPointF(9, 11), "Wireframe"))
        self.assertEqual(v.hidden, {self.a})
        self.assertEqual(v.hidden_layers, {4})
        w.select(self.b)
        w.change_display()
        self.assertEqual(w.display_root, self.b)
        v.hidden_layers.clear()
        v.pan = QPointF()
        w.change_display(back=True)
        self.assertEqual((w.display_root, self.d.work), ("", self.b))
        self.assertEqual((v.pan, v.hidden_layers, v.hidden), (QPointF(9, 11), {4}, {self.a}))
        self.click(self.panel("named_views", entry="Plan").ok)
        self.assertFalse(v.hidden)
        self.assertEqual(len(w.scene_ids), 4)

    def test_layers_categories_appearance_and_isolation(self):
        self.click(self.panel("layers", self.a, layer=7).ok)
        self.click(self.panel("layers", action="Category", layer=7, category="Hardware").ok)
        self.click(self.panel("layers", action="Hide category", category="Hardware").ok)
        self.assertEqual(self.w.view.hidden_layers, {7})
        self.assertEqual(len(self.w.scene_ids), 2)
        self.click(self.panel("layers", action="Show", layer=7).ok)
        self.click(self.panel("appearance", self.b, color="#CC6633", transparency=55).ok)
        for record in self.w.scene_ids.values():
            if record["path"] == self.b:
                self.assertAlmostEqual(record["opacity"], 0.45)
                self.assertLess(dist(record["color"], (0.8, 0.4, 0.2)), 1e-4)
            else:
                self.assertNotIn("opacity", record)
        self.click(self.panel("layers", action="Work", layer=9).ok)
        new = self.d.create("block", "Local", length=5, width=6, height=7)
        self.w.sync()
        self.assertEqual(self.d.active.outputs[new]["layer"], 9)
        self.click(self.panel("layers", action="Hide", layer=9).ok)
        self.assertNotIn(new, self.w.scene_ids)
        self.w.select(self.a)
        self.w.visibility("isolate")
        self.assertEqual(len(self.w.scene_ids), 2)
        self.w.visibility("restore")
        self.assertEqual(len(self.w.scene_ids), 4)
        self.assertNotIn(new, self.w.scene_ids)

    def test_native_independent_views_hide_show_without_camera_mutation(self):
        self.w.view.pan = QPointF(17, 22)
        self.w.view.hidden_layers = {7, 22}
        self.click(self.panel("named_views", name="Front").ok)
        self.click(self.panel("named_views", action="Save", name="Service").ok)
        self.click(self.panel("hide_in_view", self.b, view_name="Service").ok)
        self.assertEqual(len(self.w.scene_ids), 4)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "named.FCStd"
            self.d.save(path)
            loaded = Document.open(path)
            try:
                front = display.saved_view(loaded, "Front")
                service = display.saved_view(loaded, "Service")
                self.assertEqual(front["hidden"], [])
                self.assertEqual(service["hidden"], [self.b])
                self.assertEqual(service["hidden_layers"], [7, 22])
                self.assertEqual(service["pan"], [17, 22])
                self.assertEqual(service["projection"], "Orthographic")
                loaded.commit(display.set_hidden(loaded, "Service", self.b, False))
                self.assertFalse(display.saved_view(loaded, "Service")["hidden"])
                loaded.undo()
                self.assertEqual(display.saved_view(loaded, "Service"), service)
            finally:
                loaded.close()

    def test_reference_set_from_real_pick_and_selection_search(self):
        self.w.switch_work(self.a)
        task = self.panel("reference_sets", action="Save", name="Base")
        self.w.select(self.lower)
        self.click(task.ok)
        self.w.switch_work("")
        self.click(self.panel("assign_reference_set", self.a, subset="Base").ok)
        self.assertEqual(len(self.w.scene_ids), 3)
        self.assertNotIn(self.a + "@" + self.upper, self.w.scene_ids)
        task = self.panel("find_component", query="Pin R")
        self.assertEqual(task.results.count(), 1)
        QTest.mouseClick(
            task.results.viewport(),
            Qt.MouseButton.LeftButton,
            pos=task.results.visualItemRect(task.results.item(0)).center(),
        )
        self.assertEqual(self.w.view.selected, self.b)
        self.click(task.cancel)

    def test_high_resolution_capture_repaints_without_camera_change(self):
        d, w = self.d, self.w
        before = snapshot(w), d.depth, d.state()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "assembly.png"
            task = self.panel(
                "capture_scene", width=1920, height=1080, path=str(path), annotation="Assembly view"
            )
            self.click(task.ok)
            image = QImage(str(path))
            self.assertEqual((image.width(), image.height()), (1920, 1080))
            self.assertEqual(image.pixelColor(100, 1030).name(), "#19374b")
            self.assertGreater(path.stat().st_size, 5000)
            content = path.read_bytes()
            with self.assertRaises(ValueError):
                capture_scene(w, path, 0, 64)
            self.assertEqual(path.read_bytes(), content)
        self.assertEqual((snapshot(w), d.depth, d.state()), before)
