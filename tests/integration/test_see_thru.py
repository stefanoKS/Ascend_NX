"""Exercise See-Thru against real depth buffers, picks and active command previews."""

from unittest import TestCase

import FreeCAD as App
import Part
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from assembly import actions
from core import display
from core.frames import ABS, Frame
from core.model import Document
from tests.mate_options.test_values import Panel
from ui.commands.review.render_studio import snapshot
from ui.rendering.software import Renderer as Software
from ui.view import View
from ui.viewport.see_thru import LAYERS, ORIGINAL, SHELL, settings


class Pixels(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.view = v = View()
        self.addCleanup(v.close)
        self.addCleanup(v.scene.close)
        v.resize(360, 280)
        v.camera = ABS
        v.scale = 8
        v.display_style = "Shaded"
        self.state = settings(v)
        self.front = dict(id="A", shape=Part.makeBox(16, 16, 1, App.Vector(-8, -8, 5)),
                          color=(0.92, 0.06, 0.03))
        self.rear = dict(id="B", shape=Part.makeBox(12, 12, 1, App.Vector(-6, -6, 0)),
                         color=(0.03, 0.12, 0.89))

    def draw(self):
        v = self.view
        image = QImage(v.size(), QImage.Format.Format_ARGB32)
        image.fill(0)
        v.p = QPainter(image)
        try:
            v.scene.draw(v)
        finally:
            v.p.end()
        return image

    def color(self, x=0, y=0):
        return self.draw().pixelColor(self.view.project((x, y, 0)).toPoint())

    def check_depth(self):
        v = self.view
        scene = v.scene
        scene.set_items([self.front])
        base = self.color()
        self.assertEqual(base.alpha(), 255)
        self.assertGreater(base.red(), base.blue())
        self.state.actions["all"].trigger()
        first = self.color()
        self.assertGreater(first.alpha(), 58, first.getRgb())
        self.assertLess(first.alpha(), 90, first.getRgb())
        self.assertGreater(first.blue(), first.red())
        self.state.actions[ORIGINAL].trigger()
        red = self.color()
        self.assertGreater(red.red(), 2 * red.blue(), red.getRgb())
        scene.set_items([self.rear, self.front])
        self.assertEqual(self.color().getRgb(), red.getRgb())
        scene.set_items([self.front, self.rear])
        self.assertEqual(self.color().getRgb(), red.getRgb())
        # A second shell is invisible. Layers show each intersected surface.
        self.state.actions[LAYERS].trigger()
        layers = self.color()
        self.assertGreater(layers.alpha(), red.alpha() + 16, layers.getRgb())
        self.assertLess(layers.alpha(), 205, layers.getRgb())
        self.assertGreater(layers.blue(), layers.red())
        self.state.actions[SHELL].trigger()
        self.assertEqual(self.color(), first)
        self.state.actions["all"].trigger()
        self.assertEqual(self.color().alpha(), 255)
        self.assertEqual(self.color().red(), base.red())
        self.assertEqual(scene._emphasis, ())

    def check_hidden_edges(self):
        v = self.view
        v.display_style = "Shaded with Edges"
        self.state.actions["all"].trigger()
        self.state.actions[ORIGINAL].trigger()
        v.scene.set_items([self.front])
        first = self.draw()
        v.scene.set_items([self.rear, self.front])
        # Compare the area around the hidden rear edge, away from outlines.
        p = v.project((6, 0, 0)).toPoint()
        region = (p.x() - 5, p.y() - 20, 10, 40)
        self.assertEqual(first.copy(*region), self.draw().copy(*region))
        v.selected = "B"
        self.assertNotEqual(first.copy(*region), self.draw().copy(*region))

    def check_focus(self):
        v = self.view
        scene = v.scene
        scene.set_items([self.front, self.rear | {"preview": True}])
        self.state.actions["preview"].trigger()
        shown = self.color()
        self.assertEqual(shown.alpha(), 255, shown.getRgb())
        self.assertGreater(shown.green(), shown.red(), shown.getRgb())
        # The dimmed front panel may cover the preview, but never the reverse.
        scene.set_items([self.rear, self.front | {"preview": True}])
        focused = self.color()
        scene.set_items([self.front | {"preview": True}])
        alone = self.color()
        self.assertEqual(focused.alpha(), 255)
        self.assertLess(max(abs(a-b) for a, b in zip(focused.getRgb(), alone.getRgb())), 6)
        scene.set_items([self.front, self.rear])
        self.assertEqual(self.color().alpha(), 255)
        self.assertEqual(scene._emphasis, ())
        self.state.actions["all"].trigger()
        v.selected = "B"
        self.assertEqual(self.color().alpha(), 255)
        self.assertEqual(scene._emphasis[1], frozenset(("A",)))
        self.assertEqual(scene.hits(v, v.project((0, 0, 0)), "body"), ["A", "B"])
        v.selected = "A"
        self.assertEqual(self.color().alpha(), 255)
        self.assertEqual(scene._emphasis[1], frozenset(("B",)))
        v.selected = ""
        self.assertLess(self.color().alpha(), 95)
        self.assertTrue(all(item.opacity == 1 and not item.emphasis for item in scene.items))
        self.assertTrue(all(item.opacity == 1 for item in scene.render_geometry(v)))

    def gpu(self):
        try:
            from ui.rendering.gpu import Renderer
            self.view.scene._renderer = Renderer()
        except (ImportError, RuntimeError, OSError) as exc:
            self.skipTest(str(exc))

    def test_gpu_shared_depth_and_distinct_layers(self):
        self.gpu()
        self.check_depth()

    def test_software_shared_depth_and_distinct_layers(self):
        self.view.scene._renderer = Software()
        self.check_depth()

    def test_gpu_shell_discards_buried_edges(self):
        self.gpu()
        self.check_hidden_edges()

    def test_software_shell_discards_buried_edges(self):
        self.view.scene._renderer = Software()
        self.check_hidden_edges()

    def test_gpu_foreground_and_preview_picking(self):
        self.gpu()
        self.check_focus()

    def test_software_foreground_and_preview_picking(self):
        self.view.scene._renderer = Software()
        self.check_focus()

    def check_mixed(self):
        v = self.view
        scene = v.scene
        scene.set_items([
            self.front | {"opacity": 0.10},
            self.rear | {"frame": Frame((8, 0, 0))},
        ])
        self.state.actions["all"].trigger()
        self.state.actions[ORIGINAL].trigger()
        for style in ("Shaded", "Shaded with Edges", "Studio"):
            v.display_style = style
            image = self.draw()
            front = image.pixelColor(v.project((0, 0, 0)).toPoint())
            overlap = image.pixelColor(v.project((5, 0, 0)).toPoint())
            rear = image.pixelColor(v.project((10, 0, 0)).toPoint())
            self.assertAlmostEqual(front.alpha(), 26, delta=2)
            self.assertEqual(front, overlap)
            self.assertAlmostEqual(rear.alpha(), 76, delta=2)
            self.assertGreater(front.red(), front.blue())
            self.assertGreater(rear.blue(), rear.red())
        self.assertEqual([item.opacity for item in scene.render_geometry(v)], [0.1, 1.0])
        v.display_style = "Wireframe"
        self.assertEqual(self.color().alpha(), 0)
        self.assertTrue(all(item.emphasis == "Wireframe" for item in scene._drawing))
        v.display_style = "Shaded"
        v.set_clip(Frame((0, 0, 3)))
        self.draw()
        self.assertLess(len(scene._drawing), 2)
        v.set_clip()
        self.assertAlmostEqual(self.color().alpha(), 26, delta=2)
        self.assertEqual(len(scene._drawing), 2)

    def test_gpu_mixed_original_transparency_and_clip(self):
        self.gpu()
        self.check_mixed()

    def test_software_mixed_original_transparency_and_clip(self):
        self.view.scene._renderer = Software()
        self.check_mixed()

    def test_context_occurrence_paths_and_cached_images(self):
        v = self.view
        scene = v.scene
        scene._renderer = Software()
        scene.set_items([
            self.front | {"id": "work"},
            self.rear | {"id": "left/case@body", "context": True},
            self.rear | {"id": "left2/case@body", "context": True},
        ])
        self.state.actions["deemphasized"].trigger()
        self.draw()
        self.assertEqual(scene._emphasis, (SHELL, {"left/case@body", "left2/case@body"}))
        image = scene._image
        packed = scene._packed
        self.draw()
        self.assertIs(image, scene._image)
        v.selected = "left"
        self.draw()
        self.assertEqual(scene._emphasis, (SHELL, {"left2/case@body"}))
        drawings = scene._drawing
        v.hover = "left2/case@body:Face3"
        self.draw()
        self.assertIs(scene._drawing, drawings)
        v.selection_marks = (("left2/case@body", "seed", (3,), ()),)
        self.draw()
        self.assertFalse(scene._emphasis)
        self.assertIs(packed, scene._packed)
        self.assertEqual([x.uid for x in scene.items], ["work", "left/case@body", "left2/case@body"])

    def test_gpu_hover_and_orbit_reuse_batched_geometry_in_a_repeated_assembly(self):
        self.gpu()
        v, scene = self.view, self.view.scene
        scene.set_items([
            self.front | {"id": f"part{i}@wall", "frame": Frame(((i % 8 - 3) * 20, (i // 8 - 2) * 20, 0))}
            for i in range(48)
        ])
        v.scale = 1.6
        v.selected = "part15"
        self.state.actions["all"].trigger()
        self.draw()
        self.assertEqual(len(scene._renderer.actors), 2)
        actors, mesh = scene._renderer.actors, scene._packed
        v.hover = "part16@wall:Face1"
        self.draw()
        self.assertIs(actors, scene._renderer.actors)
        v.orbit((0, 0, 0), 22, 17)
        v.set_perspective(True)
        self.draw()
        self.assertIs(actors, scene._renderer.actors)
        self.assertIs(mesh, scene._packed)
        self.assertEqual(len(scene._emphasis[1]), 47)
        self.assertEqual(len(scene._cache), 1)


class Menu(Panel):
    def setUp(self):
        d = Document()
        self.addCleanup(d.close)
        self.stock = d.create("block", "Plate", length=16, width=12, height=6)
        self.shaft = d.create("cylinder", "Shaft", x=30, y=8, diameter=9, height=15)
        self.show(d)
        self.view = self.w.view
        self.settings = settings(self.view)
        self.w.select("")
        self.view.fit()
        self.app.processEvents()

    def paint(self):
        self.app.processEvents()
        self.view.repaint()
        return self.view.scene._emphasis

    def test_shared_menus_finder_language_and_isolated_session(self):
        w = self.w
        menu = w.view_toolbar.see_thru
        self.assertFalse(menu.icon().isNull())
        extra = QMenu(w)
        w.view_menu(extra, "visibility")
        other = next(a.menu() for a in extra.actions() if a.menu() and a.menu().objectName()=="see_thru")
        self.assertIsNot(other, menu)
        self.assertIs(menu.actions()[0], other.actions()[0])
        self.assertEqual(self.settings.style, SHELL)
        self.assertFalse(self.paint())
        before = self.d.state(), self.d.depth, self.view.camera
        menu.popup(self.view.mapToGlobal(self.view.rect().center()))
        self.app.processEvents()
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(menu.actions()[0]).center())
        self.assertEqual(self.paint(), (SHELL, {self.stock, self.shaft}))
        self.assertTrue(other.actions()[0].isChecked())
        w.search("See-Thru Preview")
        self.assertTrue(self.settings.enabled("preview"))
        w.search("See-Thru / Layers")
        self.assertEqual(self.settings.style, LAYERS)
        self.assertEqual(self.paint(), (LAYERS, {self.stock, self.shaft}))
        w.appearance.apply("ja", "dark")
        self.app.processEvents()
        self.assertEqual(menu.title(), "シースルー")
        self.assertEqual(self.settings.actions["all"].text(), "すべてシースルー")
        self.assertEqual(self.settings.style, LAYERS)
        self.settings.actions[ORIGINAL].trigger()
        w.appearance.apply("en", "light")
        self.assertEqual(self.settings.style, ORIGINAL)
        other.actions()[0].trigger()
        self.assertFalse(self.paint())
        self.assertEqual((self.d.state(), self.d.depth, self.view.camera), before)
        other_view = View()
        self.addCleanup(other_view.close)
        self.assertFalse(settings(other_view).enabled("preview"))
        self.assertEqual(settings(other_view).style, SHELL)

    def test_preview_is_disposable_and_does_not_change_filters_or_studio(self):
        d, w = self.d, self.w
        d.commit(display.appearance(d, "@" + self.shaft, [.1, .55, .81], 55))
        w.sync()
        w.select("")
        self.settings.actions["preview"].trigger()
        self.assertFalse(self.paint())
        before = d.state(), d.depth
        p = self.panel("block", length="10 mm", x="45 mm")
        self.assertTrue(p.change)
        pending = p.change
        self.assertEqual(self.paint(), (SHELL, {self.stock, self.shaft}))
        self.assertTrue(any(i.preview and not i.emphasis for i in self.view.scene._drawing))
        w.command("see_thru/Original Color Shell")
        self.assertEqual(self.paint(), (ORIGINAL, {self.stock, self.shaft}))
        self.assertIs(p.change, pending)
        self.assertIs(w.editor, p)
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.cancel)
        self.assertFalse(self.paint())
        self.assertEqual((d.state(), d.depth), before)
        self.settings.actions["all"].trigger()
        self.paint()
        w.filters.opacity.setCurrentIndex(w.filters.opacity.findData("opaque"))
        self.assertTrue(w.filters.allows(self.stock))
        self.assertFalse(w.filters.allows(self.shaft))
        actual = snapshot(w, 320, "Draft", "Model colors", 1)
        self.assertEqual(sorted(round(row["opacity"], 2) for row in actual.items), [0.45, 1.0])
        self.assertEqual((d.state(), d.depth), before)

    def test_component_and_selected_constraint_preserve_correct_occurrences(self):
        d, w = self.d, self.w
        first = d.commit(actions.add_component(d, "First"))
        d.make_work_part(first)
        body = d.create("block", "Member", length=8, width=8, height=6)
        d.make_work_part("")
        pid = d.model.owners[first]
        second = d.commit(actions.add_component(d, "Second", pid, frame=Frame((24, 0, 0))))
        third = d.commit(actions.add_component(d, "Third", pid, frame=Frame((48, 0, 0))))
        relation = d.commit(actions.constrain(d, "Bond", first, second))
        w.sync()
        self.settings.actions["all"].trigger()
        w.component_constraints(first)
        self.assertEqual(self.paint()[1], {self.stock, self.shaft, second + "@" + body, third + "@" + body})
        w.select(relation)
        self.assertEqual(self.paint()[1], {self.stock, self.shaft, third + "@" + body})
        self.settings.actions["all"].trigger()
        w.switch_work(first)
        w.select("")
        self.settings.actions["deemphasized"].trigger()
        self.assertTrue(self.paint())
        self.assertFalse(next(i for i in self.view.scene._drawing if i.uid == body).emphasis)
        self.assertIn(second + "@" + body, self.paint()[1])
        self.assertIn(third + "@" + body, self.paint()[1])

    def test_joint_preview_focus_delay_and_return_to_the_parent(self):
        d, w = self.d, self.w
        first = d.commit(actions.add_component(d, "Bearing"))
        d.make_work_part(first)
        d.create("cylinder", "Ring", diameter=8, height=16)
        d.make_work_part("")
        second = d.commit(actions.add_component(d, "Pin", d.model.owners[first], frame=Frame((31, 0, 0))))
        w.sync()
        self.settings.actions["preview"].trigger()
        before = d.state(), d.depth
        p = self.panel("constraint/Cylindrical")
        self.assertFalse(self.paint())
        for cid in (first, second):
            p.take(cid + "@ABS.Z")
            p.take(cid + "@ABS.O")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(self.paint()[1], {self.stock, self.shaft})
        p.set_value("delay", True)
        self.assertFalse(self.paint())
        p.set_value("delay", False)
        self.assertEqual(self.paint()[1], {self.stock, self.shaft})
        self.click(p.cancel)
        self.assertFalse(self.paint())
        self.assertEqual((d.state(), d.depth), before)

    def test_parent_support_remains_visible_and_generic_delay_is_respected(self):
        d, w = self.d, self.w
        cid = d.commit(actions.add_component(d, "Post"))
        d.make_work_part(cid)
        d.create("cylinder", "Post", diameter=5, height=7)
        d.make_work_part("")
        w.sync()
        self.settings.actions["preview"].trigger()
        p = self.panel("constraint/Distance", cid, local="ABS.XY", remote=self.stock + ".Top")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(self.paint()[1], {self.shaft})
        p.set_value("delay_position", True)
        self.assertFalse(self.paint())
        self.click(p.cancel)

    def test_all_respects_hidden_objects_and_does_not_reset_isolate(self):
        self.settings.actions["all"].trigger()
        self.view.hidden.add(self.shaft)
        self.w.refresh_scene()
        self.assertEqual(self.paint()[1], {self.stock})
        self.view.hidden.clear()
        self.view.isolation = self.shaft
        self.w.refresh_scene()
        self.assertEqual(self.paint()[1], {self.shaft})
        self.settings.actions["all"].trigger()
        self.assertFalse(self.paint())
        self.assertEqual(self.view.isolation, self.shaft)
