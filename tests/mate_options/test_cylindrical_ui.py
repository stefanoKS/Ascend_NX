"""Cylindrical dialog, graphics picks, assembly edits and preview ownership."""

from math import dist, pi

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from assembly import actions
from core.frames import ABS, Frame
from core.model import Document
from ui.commands.assembly.cylindrical_task import CylindricalTask
from .test_step_refs import geometry, key, product
from .test_values import Panel


class CylinderWindow(Panel):
    def setUp(self):
        d = Document()
        self.addCleanup(d.close)
        self.a = d.commit(actions.add_component(d, "Piston", frame=Frame((0, 0, 5))))
        d.make_work_part(self.a)
        self.body = d.create("cylinder", "Rod", diameter=10, height=14)
        d.make_work_part("")
        self.b = d.commit(actions.add_component(d, "Tube", d.model.owners[self.a],
                                                frame=Frame((29, 0, 0)), fixed=True))
        self.show(d)

    def choose(self, task, key, data):
        step = task.steps[key]
        self.click(step.more)
        dialog = step.options_dialog
        items = dialog.candidates
        item = next(items.item(i) for i in range(items.count()) if items.item(i).data(Qt.UserRole) == data)
        items.setCurrentItem(item)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))

    def pair(self, p):
        for cid in (self.a, self.b):
            for ref in ("ABS.Z", "ABS.O"):
                p.take(cid + "@" + ref)
        self.assertIsNotNone(p.change, p.feedback.text())

    def test_front_wall_and_rim_four_left_clicks_with_delay_and_cancel(self):
        w, d = self.w, self.d
        view = w.view
        view.orient(ABS.offset((0, 0, 0), (pi / 2, 0, 0)))
        view.fit()
        w.set_filter("component")
        before = d.state(), d.depth
        p = self.panel("constraint/Cylindrical")
        self.assertIsInstance(p, CylindricalTask)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(w.filter.currentData(), "all")
        self.assertIs(view.overlay, p.directions)
        for field, center in (
            ("local", (0, -5, 12)), ("local2", (0, -5, 19)),
            ("remote", (29, -5, 7)), ("remote2", (29, -5, 14)),
        ):
            self.assertEqual(p.active, field)
            point = view.project(center)
            self.assertTrue(view.candidates(point), field)
            QTest.mouseClick(view, Qt.LeftButton, pos=point.toPoint())
            self.app.processEvents()
            self.assertIn(field, p.selected, p.feedback.text())
        self.assertIn(".Rim axis ", p.selected["local2"][1])
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(len(p.directions.frames), 2)
        view.repaint()
        self.assertLess(dist(p.directions.frames["local"].o, (29, 0, 19)), 1e-7)
        p.set_value("delay", True)
        self.assertLess(dist(p.directions.frames["local"].o, (0, 0, 19)), 1e-7)
        self.assertLess(dist(p.change.model.world[self.a].o, (29, 0, 5)), 1e-7)
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.cancel)
        self.assertIsNone(view.overlay)
        self.assertEqual(w.filter.currentData(), "component")
        self.assertEqual((d.state(), d.depth), before)

    def test_pick_options_clear_drivers_stops_edit_undo_redo(self):
        d = self.d
        p = self.panel("constraint/Cylindrical")
        self.choose(p, "local", self.a + "@ABS.Z")
        self.choose(p, "local2", self.a + "@ABS.Z")
        self.assertFalse(p.accepts_pick(self.a + "@ABS.Z"))
        self.choose(p, "remote", self.b + "@ABS.Z")
        self.choose(p, "remote2", self.b + "@ABS.O")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertFalse(p.fields["distance"].isEnabled())
        self.assertFalse(p.fields["angle"].isEnabled())
        for name, value in (("distance", "12 mm"), ("angle", "45 deg"), ("distance_minimum", "3 mm"),
                            ("distance_maximum", "10 mm"), ("angle_minimum", "-90 deg"), ("angle_maximum", "90 deg")):
            p.set_value("use_" + name, True)
            p.set_value(name, value)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("outside", p.feedback.text())
        p.set_value("distance", "7 mm")
        self.assertEqual(p.change.model.parts["root"].freedom[self.a], 0)
        self.click(p.ok)
        record, = d.design["root"]["mates"]
        self.assertNotIn("local2", record)
        self.assertEqual(record["distance_maximum"], "10 mm")
        self.assertEqual(record["remote2"], "ABS.O")
        p = self.panel("edit", record["id"])
        self.assertIsInstance(p, CylindricalTask)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.value("distance"), "7 mm")
        p.set_value("use_distance", False)
        p.set_value("use_angle", False)
        self.click(p.ok)
        record, = d.design["root"]["mates"]
        self.assertNotIn("distance", record)
        self.assertNotIn("angle", record)
        self.assertEqual(d.active.freedom[self.a], 2)
        d.undo()
        self.assertEqual(d.active.freedom[self.a], 0)
        d.redo()
        self.assertEqual(d.active.freedom[self.a], 2)

    def test_wrong_component_point_right_click_and_apply_resets(self):
        p = self.panel("constraint/Cylindrical")
        p.take(self.a + "@ABS.Z")
        self.assertFalse(p.accepts_pick(self.b + "@ABS.O"))
        p.take(self.b + "@ABS.O")
        self.assertNotIn("local2", p.selected)
        self.assertFalse(p.ok.isEnabled())
        p.take(self.a + "@ABS.O")
        p.steps["local"].pick.customContextMenuRequested.emit(p.steps["local"].pick.rect().center())
        self.assertFalse(p.selected)
        self.assertEqual(p.active, "local")
        self.pair(p)
        self.click(p.apply)
        self.assertFalse(p.selected)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.active, "local")
        self.click(p.cancel)
        self.assertEqual(len(self.d.design["root"]["mates"]), 1)
        p = self.panel("constraint")
        self.assertEqual(p.fields["kind"].findData("Cylindrical"), -1)


class ImportedCylindrical(Panel):
    def test_imported_step_pair_attaches_rim_centers_and_reopens(self):
        d = product()
        self.addCleanup(d.close)
        self.show(d)
        p = self.panel("constraint/Cylindrical")
        first, second = geometry(d)
        for cid, fid, _, wall, rim in (first, second):
            p.take(key(cid, fid, wall))
            p.take(key(cid, fid, rim))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.set_value("use_distance", True)
        p.set_value("distance", "15 mm")
        self.click(p.ok)
        m, = d.design["root"]["mates"]
        self.assertIn(".Rim axis ", m["local2"])
        self.assertIn(".Rim axis ", m["remote2"])
        p = self.panel("edit", m["id"])
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.selected["local2"][1], m["local2"])
        self.assertIn("15 mm", p.feedback.text())
