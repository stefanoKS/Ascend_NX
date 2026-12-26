"""Selection, display, camera and profile checks through the desktop command controller."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component
from core import display
from core.frames import ABS, Frame
from ui.commands.review.display_tasks import capture_scene, snapshot
from ui.window import Window
from verification.actions import record, roundtrip, undo_redo


class Session(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.profile = self.folder / "favorites.json"
        target = patch("ui.shell.favorites.profile_path", return_value=self.profile)
        target.start()
        self.addCleanup(target.stop)
        self.w = self.window()
        self.d, self.v = self.w.doc, self.w.view
        self.plate = self.d.create("block", "Plate", length=40, width=24, height=10)
        self.sync()

    def window(self):
        w = Window()
        w.resize(1440, 840)
        w.show()
        self.app.processEvents()

        def finish():
            w.cancel()
            w.doc.saved = w.doc.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()

        self.addCleanup(finish)
        return w

    def sync(self):
        self.w.sync()
        self.v.fit()
        self.app.processEvents()

    def start(self, command, selected="", **values):
        w = self.w
        w.select(selected)
        w.command(command)
        self.app.processEvents()
        task = w.editor
        self.assertIsNotNone(task)
        for key, value in values.items():
            self.assertTrue(task.set_value(key, value))
        self.app.processEvents()
        return task

    def accept(self, t):
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        QTest.mouseClick(t.ok, Qt.LeftButton)
        self.app.processEvents()
        self.assertIsNone(self.w.editor)

    def test_saved_shortcuts_and_context_action(self):
        d, w = self.d, self.w
        before = d.state(), d.depth
        w.favorites.assign([("extrude", "Ctrl+Alt+E"), ("block", "")])
        saved = self.profile.read_bytes()
        with self.assertRaises(ValueError):
            w.favorites.assign([("extrude", "Ctrl+S")])
        self.assertEqual(saved, self.profile.read_bytes())
        second = self.window()
        self.assertEqual(before, (d.state(), d.depth))
        record(
            "H012",
            "Save two favorites and restore their order and keyboard assignment in a fresh window.",
            [["extrude", "Ctrl+Alt+E"], ["block", ""]],
            second.favorites.rows,
            "Rejected a reserved shortcut and verified the prior file was unchanged.",
            "Favorites left the model and undo depth unchanged.",
            "Reopened with the same isolated user profile.",
        )
        w.activateWindow()
        self.app.processEvents()

        def launch():
            QTest.keyClick(w, Qt.Key_E, Qt.ControlModifier | Qt.AltModifier)
            self.app.processEvents()
            return w.editor

        self.assertFalse(launch().ok.isEnabled())
        w.cancel()
        circle = d.create("curve_circle", "Section", radius=5)
        self.sync()
        w.select(circle)
        before = d.state()
        task = launch()
        self.assertEqual(task.kind, "extrude")
        self.assertEqual(task.value("section"), circle)
        task.set_value("end", 8)
        body = task.change.uid
        self.accept(task)
        undo_redo(d, before)
        roundtrip(d)
        record(
            "H011",
            "Start Extrude with the assigned keyboard shortcut on a preselected radius 5 mm circle and extrude 8 mm.",
            [True, 200 * pi],
            [circle in d.active.parents[body], d.active.shapes[body].Volume],
            "Canceled the missing-section command and relaunched it with the circle selected.",
            "Undid and redid the extrusion.",
            "Reopened the native parent link and solid.",
        )

    def test_nested_assembly_navigator(self):
        w, d = self.w, self.d
        a = d.commit(add_component(d, "Group", new_name="Set", fixed=True))
        d.make_work_part(a)
        b = d.commit(add_component(d, "Leaf", new_name="Pin", fixed=True))
        path = a + "/" + b
        d.make_work_part(path)
        d.create("cylinder", "Stem", diameter=5, height=15)
        d.make_work_part("")
        self.sync()
        state = d.state(), d.depth
        item = w.occ_items[path]
        tree = w.assembly
        tree.scrollToItem(item)
        self.app.processEvents()
        QTest.mouseClick(tree.viewport(), Qt.LeftButton, pos=tree.visualItemRect(item).center())
        self.app.processEvents()
        selected = w.view.selected == path
        w.command("block")
        w.switch_work(path)
        self.assertEqual(d.work, "")
        w.cancel()
        w.switch_work(path)
        self.app.processEvents()
        actual = [
            selected,
            d.work == path,
            w.occ_items[path].font(0).bold(),
            w.occ_items[a].font(0).bold(),
            w.display_root == "",
        ]
        self.assertEqual(state, (d.state(), d.depth))
        roundtrip(d, lambda fresh: self.assertIn(path, fresh.model.world))
        record(
            "H010",
            "Click a nested occurrence, make it the Work Part and check the bold leaf, ordinary parent and displayed root.",
            [True, True, True, False, True],
            actual,
            "An open command prevented switching. Canceled it before switching.",
            "Selection and Work Part changes left history untouched.",
            "The complete occurrence path survived native reopen.",
        )

    def test_display_styles_and_projection_switch(self):
        d, w, v = self.d, self.w, self.v
        state = d.state(), d.depth

        def image(style):
            w.command(style)
            self.app.processEvents()
            self.assertEqual(v.display_style, style)
            return v.grab().toImage()

        a = image("Wireframe")
        b = image("Shaded")
        c = image("Shaded with Edges")
        restored = image("Wireframe")
        self.assertEqual(state, (d.state(), d.depth))
        record(
            "V006",
            "Render a block in wireframe, shaded and shaded with edges. Compare the three images and restore wireframe.",
            [True, True, True, True],
            [a != b, b != c, a != c, a == restored],
            "Switched back to the first style and recovered its image.",
            "Display changes left state and undo depth unchanged.",
            "Temporary style switches do not create a saved view.",
        )
        v.camera = ABS
        v.focus = (12, 9, 4)
        v.pan = QPointF(5, 3)
        original = v.project(v.focus)
        other = (25, 10, 10)
        parallel = v.project(other)
        w.command("perspective")
        target_error = (v.project(v.focus) - original).manhattanLength()
        changed = (v.project(other) - parallel).manhattanLength() > 1e-6
        w.command("orthographic")
        error = (v.project(other) - parallel).manhattanLength()
        w.command("block")
        w.command("perspective")
        protected = not v.perspective
        w.cancel()
        self.assertEqual(state, (d.state(), d.depth))
        record(
            "V011",
            "Toggle projection about an off-center focus. Check target drift and restored off-plane point error in pixels.",
            [0, True, 0, True],
            [target_error, changed, error, protected],
            "An active solid edit refused perspective. Canceled the edit.",
            "Projection and canceled edit did not change history.",
            "Projection switching alone is transient.",
        )

    def test_clip_offset_drag_reverse_cancel(self):
        d, w, v = self.d, self.w, self.v
        before = d.state(), d.depth
        t = self.start("clip_section")
        old = v.clip.offset
        grip = v.handle.grip.toPoint()
        finish = grip + QPoint(0, -25)
        QTest.mousePress(v, Qt.LeftButton, pos=grip)
        QTest.mouseMove(v, finish)
        QTest.mouseRelease(v, Qt.LeftButton, pos=finish)
        changed = abs(v.clip.offset - old) > 1e-6
        t.set_value("offset", "5 deg")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("offset", "0.25 in")
        t.set_value("flip", True)
        self.accept(t)
        flip, offset = v.clip.flip, v.clip.offset
        w.command("clip_off")
        self.assertEqual(before, (d.state(), d.depth))
        roundtrip(d)
        record(
            "V007",
            "Drag a section grip, enter a quarter inch, flip and remove the clip. Check offset in mm and uncut volume.",
            [True, 6.35, True, True, 9600],
            [changed, offset, flip, v.clip is None, d.active.shapes[self.plate].Volume],
            "Corrected the rejected angle to a length and disabled clipping.",
            "The clip did not change undo depth or model state.",
            "Reopened the unchanged solid. Clipping is transient.",
        )

    def test_named_view_and_per_view_layers(self):
        d, w, v = self.d, self.w, self.v
        t = self.start("layers", action="Work", layer=303)
        self.assertFalse(t.ok.isEnabled())
        t.set_value("layer", 13)
        before = d.state()
        self.accept(t)
        undo_redo(d, before)
        extra = d.create("block", "Fixture", x=50, length=8, width=5, height=8)
        self.sync()
        self.accept(self.start("layers", action="Category", layer=13, category="Hold"))
        self.accept(self.start("layers", action="Hide category", category="Hold"))
        hidden = extra not in w.scene_ids and self.plate in w.scene_ids
        v.camera = ABS
        v.focus = (14, 8, 3)
        v.pan = QPointF(13, -11)
        v.scale = 5.5
        w.command("perspective")
        before = d.state()
        self.accept(self.start("named_views", name="Fixture off"))
        undo_redo(d, before)
        saved = display.saved_view(d, "Fixture off")
        self.accept(self.start("layers", action="Show", layer=13))
        shown = extra in w.scene_ids
        w.command("orthographic")
        v.focus = (20, 10, 1)
        v.scale = 2
        w.command("named_views")
        self.app.processEvents()
        w.cancel()
        self.assertEqual(v.focus, (20, 10, 1))
        self.assertFalse(v.perspective)
        self.assertFalse(v.hidden_layers)
        self.accept(self.start("named_views", entry="Fixture off"))

        def verify(doc):
            entry = display.saved_view(doc, "Fixture off")
            self.assertEqual(entry["hidden_layers"], [13])
            self.assertEqual(doc.active.outputs[extra]["layer"], 13)
            self.assertEqual(entry["projection"], "Perspective")

        roundtrip(d, verify)
        record(
            "V009",
            "Set work layer 13, add a fixture, group the layer, hide it, show it and recall the hidden state.",
            [13, True, True, [13], True],
            [
                d.active.outputs[extra]["layer"],
                hidden,
                shown,
                saved["hidden_layers"],
                extra not in w.scene_ids,
            ],
            "Corrected out-of-range layer 303 to 13.",
            "Undid and redid the work-layer change.",
            "Verified the fixture layer and saved visibility after reopen.",
        )
        record(
            "V008",
            "Recall perspective, focus, pan, scale and layer visibility from a named view.",
            [True, [14, 8, 3], [13, -11], 5.5, [13]],
            [v.perspective, v.focus, v.pan.toTuple(), v.scale, sorted(v.hidden_layers)],
            "Canceled the first recall and recovered the previous orthographic camera.",
            "Undid and redid the named view save.",
            "Verified projection and hidden layers on native reopen.",
        )

    def test_occurrence_color_opacity_and_pick_owner(self):
        d, w = self.d, self.w
        a = d.commit(add_component(d, "Left", new_name="Pin", frame=Frame((0, 50, 0)), fixed=True))
        definition = d.model.owners[a]
        d.make_work_part(a)
        uid = d.create("cylinder", "Pin", diameter=8, height=14)
        d.make_work_part("")
        b = d.commit(
            add_component(d, "Right", definition=definition, frame=Frame((30, 50, 0)), fixed=True)
        )
        self.sync()
        t = self.start("appearance", b, transparency=110)
        self.assertFalse(t.ok.isEnabled())
        t.set_value("color", "#3366CC")
        t.set_value("transparency", "25")
        before = d.state()
        self.accept(t)
        undo_redo(d, before)
        self.sync()
        sid = b + "@" + uid
        other = a + "@" + uid
        item = w.scene_ids[sid]
        w.select(sid)
        self.assertEqual(d.model.owners[a], d.model.owners[b])
        roundtrip(
            d,
            lambda fresh: self.assertAlmostEqual(
                next(x["opacity"] for x in fresh.model.scene() if x["id"] == sid), 0.75
            ),
        )
        record(
            "V010",
            "Set a blue 25% transparent override on just one of two shared pins. Check RGB, both opacities and selection owner.",
            [[0.2, 0.4, 0.8], 0.75, 1, True],
            [
                item["color"],
                item["opacity"],
                w.scene_ids[other].get("opacity", 1),
                w.selected_id() == b,
            ],
            "Corrected 110% transparency to 25%.",
            "Undid and redid the override.",
            "Verified the selected occurrence opacity on native reopen.",
            atol=1e-5,
        )

    def test_capture_resolution_annotation_and_preservation(self):
        w, d = self.w, self.d
        before = d.state(), d.depth, snapshot(w)
        a = self.folder / "View.png"
        b = self.folder / "Clean.png"
        capture_scene(w, a, 900, 600, "Sample plate")
        image = QImage(str(a))
        capture_scene(w, b, 900, 600)
        clean = QImage(str(b))
        w.command("perspective")
        capture_scene(w, b, 900, 600)
        perspective = QImage(str(b))
        self.assertNotEqual(clean.copy(125, 100, 650, 400), perspective.copy(125, 100, 650, 400))
        self.v.set_clip(ABS, 5)
        capture_scene(w, b, 900, 600)
        clipped = QImage(str(b))
        self.assertNotEqual(perspective.copy(125, 100, 650, 400), clipped.copy(125, 100, 650, 400))
        self.v.set_clip()
        w.command("orthographic")
        contents = a.read_bytes()
        with self.assertRaises(ValueError):
            capture_scene(w, a, 0, 600)
        self.assertEqual(contents, a.read_bytes())
        self.assertEqual((d.state(), d.depth, snapshot(w)), before)
        record(
            "V012",
            "Render annotated and plain PNG files and inspect dimensions and the caption background.",
            [900, 600, "#19374b", True, True, True],
            [
                image.width(),
                image.height(),
                image.pixelColor(42, 570).name(),
                image != clean,
                perspective != clean,
                clipped != perspective,
            ],
            "Refused a zero-width capture without replacing the first PNG.",
            "Capture preserved state, camera and undo depth.",
            "Reloaded both PNG files and compared pixels.",
        )
