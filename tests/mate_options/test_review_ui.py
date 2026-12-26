"""Interact with related constraints by row, render directions and commit a single edit."""

from math import dist, pi

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton, QTableWidget

from assembly import actions as a
from assembly.configuration import arrangement
from assembly.constraints.constraint_refs import picked
from core.design import index
from core.frames import ABS
from tests.accept_assembly.trial import Trial
from verification.actions import roundtrip, undo_redo
from .test_review import coupled
from .test_step_refs import geometry, product
from .test_values import Panel


def coverage(view):
    image = view.grab().toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    data = np.frombuffer(image.bits(), dtype=np.uint8).reshape(image.height(), image.bytesPerLine())
    pixels = data[:, : image.width() * 4].reshape(-1, 4)[:, :3].astype(int)
    return tuple(
        int(np.count_nonzero((abs(pixels - color) <= 10).all(axis=1)))
        for color in ((20, 104, 180), (172, 54, 131))
    )


class Browser(Trial, Panel):
    def test_report_opens_nested_parent_reports_shared_edit_and_rejects_stale(self):
        d = self.d
        pair = self.add("Socket")
        d.make_work_part(pair)
        d.create("block", "Seat", length=24, width=8, height=2)
        pin = self.stock("Pin")
        cap = self.stock("Cap", (16, 0, 0))
        d.commit(a.constrain(d, "Distance", pin, local="ABS.XY", remote="ABS.XY", distance=8))
        d.make_work_part("")
        spare = self.add("Second", (0, 0, 20), d.model.owners[pair])
        self.show(d)
        path = spare + "/" + pin
        w = self.w
        w.select(path)
        w.command("freedom")
        self.app.processEvents()
        table = w.inspection.findChild(QTableWidget)
        self.assertEqual(table.item(table.currentRow(), 0).text(), "Second / Pin")
        button = w.inspection.findChild(QPushButton, "review_mates")
        self.assertIn("Work Part", button.text())
        before = d.state()
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertEqual(d.work, spare)
        self.assertEqual(w.display_root, "")
        p = w.editor
        self.assertEqual(p.value("member"), pin)
        self.assertIn("Shared by", p.target.text())
        self.enter(p, "distance", "5 mm")
        colors = {r["path"]: r["color"] for r in w.scene_ids.values()}
        self.assertEqual(colors[spare], p.path_colors[spare])
        self.assertEqual(colors[path], p.path_colors[path])
        self.assertNotEqual(colors[path], colors[spare])
        self.assertNotIn(colors[spare + "/" + cap], p.path_colors.values())
        self.assertNotIn(colors[pair + "/" + pin], p.path_colors.values())
        self.assertAlmostEqual(p.change.model.world[pair + "/" + pin].o[2], 5)
        self.assertAlmostEqual(p.change.model.world[path].o[2], 25)
        self.click(p.cancel)
        self.assertEqual(d.state(), before)
        w.command("freedom")
        self.app.processEvents()
        button = w.inspection.findChild(QPushButton, "review_mates")
        d.parameter("Stroke", "length", 4)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertFalse(button.isEnabled())
        self.assertIsNone(w.editor)
        w.inspection.close()

    def choose(self, p, mid):
        i = [m["id"] for m in p.refs].index(mid)
        item = p.where.item(i)
        p.where.scrollToItem(item)
        self.app.processEvents()
        pos = p.where.visualItemRect(item).center()
        QTest.mouseClick(p.where.viewport(), Qt.MouseButton.LeftButton, pos=pos)
        self.app.processEvents()
        self.assertEqual(p.selected, mid)

    def enter(self, p, key, value):
        box = p.fields[key]
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, value)
        self.app.processEvents()

    def test_duplicate_rows_conflict_repair_filter_apply_and_revert(self):
        d = self.d
        shoe = self.stock()
        first, second = [
            d.commit(
                a.constrain(
                    d, "Distance", shoe, local="ABS.XY", remote="ABS.XY", distance=3, name="Gauge"
                )
            )
            for _ in range(2)
        ]
        before = d.state()
        self.show(d)
        p = self.panel("related_constraints", shoe)
        self.assertEqual(len(p.refs), 2)
        self.assertIn("Solved", p.where.item(0).text())
        self.assertIn("Redundant", p.where.item(1).text())
        p.set_value("which", "Redundant")
        self.assertEqual([m["id"] for m in p.refs], [second])
        for _ in range(2):
            p.set_value("which", "All")
            self.choose(p, first)
            self.enter(p, "distance", "7 mm")
            self.assertFalse(p.ok.isEnabled())
            self.assertTrue(p.value_button.isHidden())
            for i in range(2):
                self.assertIn("Conflict", p.where.item(i).text())
            self.choose(p, second)
            self.enter(p, "distance", "7 mm")
            self.assertTrue(p.change, p.feedback.text())
            self.assertAlmostEqual(p.change.model.world[shoe].o[2], 7)
            self.assertEqual(set(p.edits), {first, second})
            self.assertEqual(d.state(), before)
            p.set_value("which", "Changed")
            if _ == 0:
                self.click(p.revert)
                self.assertFalse(p.ok.isEnabled())
                self.assertEqual(p.selected, first)
                self.click(p.discard_all)
                self.assertFalse(p.edits)
                self.assertEqual(d.state(), before)
        self.click(p.apply)
        self.assertIs(self.w.editor, p)
        self.assertFalse(p.edits)
        self.assertEqual(len(p.refs), 0)
        p.set_value("which", "All")
        self.assertEqual(p.value("distance"), "7 mm")
        self.assertTrue(p.ok.isHidden())
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.poses[shoe].o[2], 7)
        undo_redo(d, before)
        roundtrip(d, lambda other: self.assertAlmostEqual(other.active.poses[shoe].o[2], 7))

    def test_chain_driver_loopback_approvals_and_cancel(self):
        d = self.d
        cs, joints = coupled(d)
        d.commit(arrangement(d, "Stored"))
        self.show(d)
        before = d.state()
        for submit in [False, True]:
            p = self.panel("related_constraints", cs[-1], scope="Drivers")
            self.assertEqual(len(p.refs), 4)
            self.choose(p, joints[0])
            self.enter(p, "driver", "90 deg")
            self.assertTrue(p.change, p.feedback.text())
            self.assertAlmostEqual(p.change.model.world[cs[2]].o[2], -5 * pi)
            for trial in range(2):
                p.set_value("state", "Delete")
                self.assertFalse(p.ok.isEnabled())
                self.assertIn("Stored", p.effects.text())
                self.assertIn("Joint 4", p.effects.text())
                self.assertFalse(p.value("disconnect"))
                p.set_value("update_arrangements", True)
                p.set_value("disconnect", True)
                self.assertTrue(p.change, p.feedback.text())
                self.assertEqual(p.change.model.parts[d.target].freedom[cs[0]], 6)
                if trial == 0:
                    p.set_value("state", "Active")
            self.assertEqual(d.state(), before)
            self.click(p.ok if submit else p.cancel)
            if not submit:
                self.assertEqual(d.state(), before)
        part = d.design[d.target]
        self.assertNotIn(joints[0], index(part["mates"]))
        self.assertNotIn(joints[0], index(part["arrangements"][0]["mates"]))
        self.assertFalse(any(m.get("motion") for m in part["mates"]))
        undo_redo(d, before)
        roundtrip(d)

    def test_driven_member_finds_input_and_keeps_the_other_joint_values_editable(self):
        d = self.d
        cs, joints = coupled(d)
        self.show(d)
        before = d.state()
        p = self.panel("related_constraints", cs[-1])
        self.assertIn("Joint value", p.detail.text())
        self.assertEqual(p.selected, joints[-1])
        self.assertTrue(p.fields["driver"].isHidden())
        self.enter(p, "angle", "60 deg")
        self.click(p.drive_button)
        self.assertEqual(p.selected, joints[0])
        self.assertEqual(p.value("scope"), "Drivers")
        self.assertEqual(p.value("member"), cs[-1])
        self.enter(p, "distance", "4 mm")
        self.enter(p, "driver", "75 deg")
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("75 deg", p.detail.text())
        self.assertEqual(len(p.edits), 2)
        self.assertEqual(d.state(), before)
        self.click(p.ok)
        self.assertAlmostEqual(d.active.poses[cs[0]].o[2], 4)
        self.assertAlmostEqual(d.active.poses[cs[-1]].o[2], 20 * pi * 75 / 180)
        self.assertAlmostEqual(d.active.poses[cs[-1]].x[0], 0.5)
        undo_redo(d, before)
        roundtrip(d)

    def test_imported_pin_rendered_end_on_and_oblique_suppress_preview(self):
        d = product()
        self.addCleanup(d.close)
        (pin, fid, _, cyl, _), (plate, ref, _, bore, _) = geometry(d)
        local = picked(d.model.at(pin), fid, cyl, "Coaxial")
        remote = picked(d.model.at(plate), ref, bore, "Coaxial")
        d.commit(a.constrain(d, "Coaxial", pin, plate, local, remote))
        before = d.state()
        self.show(d)
        p = self.panel("related_constraints", pin)
        self.assertIn("Coaxial", p.detail.text())
        self.assertEqual([a.kind for a in p.axes], ["Slide", "Turn"])
        self.assertLess(dist(p.axes[1].origin[:2], (4, 2)), 1e-6)
        view = self.w.view
        for camera in (ABS, ABS.offset((0, 0, 0), (0.5, 0.25, 0))):
            view.orient(camera)
            view.fit()
            self.app.processEvents()
            shown = coverage(view)
            p.set_value("directions", False)
            self.app.processEvents()
            self.assertFalse(p.axes)
            hidden = coverage(view)
            self.assertGreater(shown[0] - hidden[0], 8, (shown, hidden))
            self.assertGreater(shown[1] - hidden[1], 8, (shown, hidden))
            p.set_value("directions", True)
        p.set_value("state", "Suppressed")
        self.assertEqual(len(p.axes), 6)
        self.assertIn("6 remaining", p.directions.text())
        p.set_value("state", "Active")
        self.assertEqual(len(p.axes), 2)
        self.click(p.cancel)
        self.assertEqual(d.state(), before)

    def test_stale_editor_cannot_reopen_or_apply_old_mate(self):
        d = self.d
        body = self.stock()
        d.commit(a.constrain(d, "Distance", body, local="ABS.XY", remote="ABS.XY", distance=3))
        self.show(d)
        p = self.panel("related_constraints", body, distance="4")
        self.assertTrue(p.change)
        d.parameter("Width", "length", 5)
        before = d.state()
        p.open_action("edit")
        self.assertIs(self.w.editor, p)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Stale", p.feedback.text())
        self.click(p.cancel)
        self.assertEqual(d.state(), before)
