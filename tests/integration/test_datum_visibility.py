"""U21 · The Show column and the durable datum hit map agree after an extrusion."""

from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from assembly.actions import add_component
from core.display import layer
from core.frames import ABS
from core.model import Document
from core.templates import new_project
from tests.command_windows.test_host import WindowCase


class DatumVisibility(WindowCase):
    def setUp(self):
        super().setUp()
        w = self.w
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1560, screen.width() - 10), min(920, screen.height() - 60))
        w.replace(new_project())
        self.d, self.v = w.doc, w.view
        self.csys, = self.d.nodes
        self.plane = self.d.add("plane", "Raised", mode="offset", plane=self.csys + ".XY", distance=5)
        w.sync()
        w.activateWindow()
        self.pump()

    def press(self, widget, pos):
        self.assertTrue(widget.rect().contains(pos))
        QTest.mouseMove(widget, pos)
        self.pump()
        at = widget.mapToGlobal(pos)
        self.assertTrue(widget.screen().availableGeometry().contains(at))
        self.assertIs(self.app.widgetAt(at), widget)
        QTest.mousePress(widget, Qt.LeftButton, pos=pos)
        QTest.mouseRelease(widget, Qt.LeftButton, pos=pos)
        self.pump()

    def cell(self, uid, column=1):
        tree = self.w.tree
        index = tree.indexFromItem(self.w.items[uid], column)
        tree.scrollTo(index)
        self.pump()
        pos = tree.visualRect(index).center()
        self.assertIs(tree.itemAt(pos), self.w.items[uid])
        self.press(tree.viewport(), pos)

    def away(self):
        self.press(self.v, QPoint(self.v.width()-35, self.v.height()-32))
        self.assertEqual(self.v.selected, "")

    def check(self, uid, shown):
        self.pump()
        self.v.grab()
        self.assertEqual(not self.w.items[uid].icon(1).isNull(), shown, self.w.title_for(uid))
        self.assertEqual(uid in {key for _,key,_ in self.v.hits}, shown, self.w.title_for(uid))

    def test_origin_captions_leave_both_legs_of_a_short_profile_visible(self):
        w, v, d = self.w, self.v, self.d
        from ui.view import ISO
        from ui.shell.new_part import show_origin

        show_origin(w)
        uid = d.create("sketch", "Elbow", plane=self.csys + ".XY", elements=[
            dict(type="polyline", points=[[0, 0], [12, 0], [12, 8]], closed=False)])
        w.sync()
        w.select("")
        v.camera, v.focus, v.scale = ISO, (0, 0, 0), 7.0
        before = d.state(), d.depth
        start = v.project((0, 0, 0))
        sample = [(i / 2, 0, 0) for i in range(25)] + [(12, i / 2, 0) for i in range(17)]
        for perspective in (False, True):
            v.set_perspective(perspective)
            v.grab()
            self.assertTrue(v.tags)
            for xyz in sample:
                pt = v.project(xyz)
                self.assertFalse(any(tag.adjusted(-2, -2, 2, 2).contains(pt) for tag in v.tags), xyz)
        v.set_perspective(False)
        v.grab()
        # The two captions still exist, one of them on the other side of the origin.
        self.assertGreaterEqual(sum((box.center() - start).manhattanLength() < 106
                                    for box in v.tags), 2)
        w.command("extrude")
        self.pump()
        mark = v.project((6, 0, 0)).toPoint()
        QTest.mouseMove(v, mark)
        self.pump()
        self.assertEqual(v.hover.partition(":")[0], uid)
        self.assertFalse(any(box.contains(mark) for box in v.tags))
        self.press(v, mark)
        p = w.editor
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["output"], "Sheet")
        sheet = p.change.model.parts[d.target].shapes[p.change.uid]
        self.assertAlmostEqual(sheet.Area, 500)
        self.assertEqual((len(sheet.Faces), len(sheet.Solids)), (2, 0))
        w.cancel()
        self.assertEqual((d.state(), d.depth), before)

    def test_individual_eye_show_selected_and_real_pick_on_sheet(self):
        self.check_extrude("Sheet")

    def test_individual_eye_show_selected_and_real_pick_on_solid(self):
        self.check_extrude("Solid")

    def check_extrude(self, output):
        d, w, v = self.d, self.w, self.v
        line = dict(type="line", x=-10, y=-20, x2=10, y2=-20)
        rect = dict(type="rectangle", x=1, y=1, width=20, height=8)
        sketch = d.create("sketch", "Section", plane=self.plane,
                          elements=[line if output == "Sheet" else rect])
        w.sync()
        self.check(self.plane, True)
        result = d.create("extrude", "Result", section=sketch, output=output, end=5)
        w.sync()
        v.camera, v.focus = ABS, (0, 0, 5)
        v.scale = min(v.width()/105, v.height()/91)
        self.away()
        self.assertEqual(bool(d.active.shapes[result].Solids), output == "Solid")
        before = d.state(), d.depth
        self.check(self.plane, False)
        self.cell(self.plane)
        self.away()
        self.check(self.plane, True)
        self.check(self.csys + ".XY", False)
        self.assertFalse(v.show_supports)
        pos = v.project((-14, 13, 5)).toPoint()
        self.assertEqual(v.candidates(pos), [self.plane])
        self.press(v, pos)
        self.assertEqual(v.selected, self.plane)
        self.cell(self.plane)
        self.away()
        self.check(self.plane, False)
        self.cell(self.plane, 0)
        menu = w.view_toolbar.show_hide
        menu.popup(v.mapToGlobal(QPoint(12, 24)))
        self.pump()
        action = w.view_toolbar.visibility_actions["show_selected"]
        self.press(menu, menu.actionGeometry(action).center())
        self.away()
        self.check(self.plane, True)
        self.assertEqual((d.state(), d.depth), before)

    def test_child_eyes_respect_flags_and_isolation_without_revealing_siblings(self):
        d, w, v = self.d, self.w, self.v
        body = d.create("block", "Body", length=12, width=16, height=3)
        w.sync()
        w.items[self.csys].setExpanded(True)
        child = self.csys + ".XY"
        self.cell(child)
        self.away()
        self.check(child, True)
        self.check(self.csys + ".YZ", False)
        self.check("ABS.XY", False)
        w.resources.visibility.refresh()
        self.assertTrue(w.resources.visibility.counts["planes"].text().startswith("1/"))
        w.set_filter("plane")
        self.pump()
        self.assertTrue(v.displayed(self.plane, "plane"))
        self.assertTrue(w.items[self.plane].icon(1).isNull())
        w.set_filter("all")
        w.toggle("planes")
        self.check(child, False)
        w.toggle("planes")
        self.check(child, True)
        w.select(body)
        w.visibility("isolate")
        self.check(child, False)
        w.visibility("hide", targets=(child,))
        w.visibility("restore")
        self.check(child, True)
        w.toggle_supports()
        self.check(self.plane, True)
        w.toggle_supports()
        self.check(self.plane, False)
        self.check(child, False)

    def test_system_eye_shows_only_its_unhidden_members(self):
        d, w = self.d, self.w
        d.create("block", "Body", length=12, width=16, height=3)
        w.sync()
        w.items[self.csys].setExpanded(True)
        w.visibility("hide", targets=(self.csys + ".YZ",))
        self.cell(self.csys)
        self.away()
        self.check(self.csys, True)
        self.check(self.csys + ".XY", True)
        self.check(self.csys + ".X", True)
        self.check(self.csys + ".YZ", False)
        self.check("ABS", False)
        self.check(self.plane, False)
        self.cell(self.csys + ".X")
        self.away()
        self.check(self.csys + ".X", False)
        self.check(self.csys + ".Y", True)

    def test_layer_preview_cancel_and_work_part_scope(self):
        d, w, v = self.d, self.w, self.v
        solid = d.create("block", "Body", length=20, width=16, height=8)
        upper = d.create("geometry_plane", "Seat", method="Planar face", source=solid, face="Top", offset=2)
        d.commit(layer(d, 8, target=upper))
        other = d.commit(add_component(d, "Other"))
        w.sync()
        before = d.state(), d.depth
        w.visibility("show", targets=(upper, "ABS.XY"))
        self.check(upper, True)
        self.check("ABS.XY", True)
        p = self.open("layers")
        p.set_value("layer", "8")
        p.set_value("action", "Hide")
        self.assertIn(8, v.hidden_layers)
        self.check(upper, False)
        w.visibility("hide", targets=(upper,))
        self.press(p.cancel, p.cancel.rect().center())
        self.check(upper, True)
        w.switch_work(other)
        self.check("ABS.XY", False)
        w.switch_work("")
        self.check("ABS.XY", True)
        self.assertEqual((d.state(), d.depth), before)

    def test_capture_scene_matches_individual_plane_hidden_eye_and_masked_layer(self):
        from PySide6.QtGui import QImage

        d, w, v = self.d, self.w, self.v
        solid = d.create("block", "Body", length=20, width=16, height=8)
        seat = d.create("geometry_plane", "Seat", method="Planar face", source=solid, face="Top", offset=2)
        d.commit(layer(d, 8, target=seat))
        w.sync()
        v.camera, v.focus = ABS, (0, 0, 5)
        v.scale = min(v.width()/105, v.height()/91)
        self.away()
        before = d.state(), d.depth

        def export(name):
            point = v.project((-14, 13, 5))
            live = v.grab().toImage()
            pixel = live.pixelColor((point * live.devicePixelRatio()).toPoint())
            path = Path(folder) / (name + ".png")
            task = self.open("capture_scene")
            task.set_value("width", str(v.width()))
            task.set_value("height", str(v.height()))
            task.set_value("path", str(path))
            self.assertTrue(task.ok.isEnabled(), task.feedback.text())
            self.press(task.ok, task.ok.rect().center())
            image = QImage(str(path))
            self.assertEqual(image.size(), v.size())
            self.assertLessEqual(abs(image.pixelColor(point.toPoint()).lightness() - pixel.lightness()), 2)
            return image

        with TemporaryDirectory() as folder:
            baseline = export("body")
            self.cell(self.plane)
            self.away()
            self.assertNotEqual(export("shown"), baseline)
            self.cell(self.plane)
            self.away()
            self.assertEqual(export("hidden"), baseline)
            w.visibility("show", targets=(seat,))
            self.assertNotEqual(export("seat"), baseline)
            v.hidden_layers.add(8)
            w.visibility("refresh")
            self.assertEqual(export("masked"), baseline)
        self.assertEqual((d.state(), d.depth), before)

    def test_cancel_parent_edit_and_reopen_reset_only_the_session_display(self):
        d, w, v = self.d, self.w, self.v
        d.create("block", "Body", length=12, width=16, height=3)
        w.sync()
        self.cell(self.plane)
        self.away()
        before = d.state(), d.depth
        p = self.open("plane")
        self.press(p.cancel, p.cancel.rect().center())
        self.check(self.plane, True)
        self.check(self.csys + ".YZ", False)
        self.assertEqual((d.state(), d.depth), before)
        d.edit(self.csys, offset=(1, 2, 4))
        w.sync()
        self.assertEqual(v.result.frames[self.plane].o, (1, 2, 9))
        self.check(self.plane, True)
        d.undo()
        w.sync()
        self.check(self.plane, True)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Visible.FCStd"
            d.save(path)
            w.replace(Document.open(path))
            self.d = w.doc
            self.check(self.plane, False)
            self.cell(self.plane)
            self.away()
            self.check(self.plane, True)
            self.assertEqual(self.d.depth, 0)
