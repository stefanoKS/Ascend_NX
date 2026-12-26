"""Signed directions, feasible previews and explicit conflict repair."""

from math import cos, dist, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from assembly import actions
from assembly.solver import MateConflict
from core.frames import Frame
from core.model import Document
from ui.window import Window


class Angles(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_signed_angle_across_quadrants_and_saved_formula(self):
        d = self.d
        moving = d.commit(actions.add_component(d, "Handle"))
        ref = d.commit(
            actions.add_component(
                d, "Mount", frame=Frame((3, 2, 1)).offset((0, 0, 0), (0.1, 0.5, 0.3))
            )
        )
        d.parameter("Yaw", "angle", "20 deg")
        uid = d.commit(
            actions.constrain(d, "Angle", moving, ref, "ABS.X", "ABS.X", about="ABS.Z", angle="Yaw")
        )
        self.assertEqual(d.active.freedom[moving], 5)

        def verify(model, angle):
            a = model.world[moving].x
            b = model.world[ref]
            x, y, _ = b.local_vector(a)
            size = (x * x + y * y) ** 0.5
            self.assertLess(
                dist((x / size, y / size), (cos(radians(angle)), sin(radians(angle)))), 1e-7
            )

        for deg in (89, 143, 179, 181, 250, 359, -17, 470):
            d.parameter("Yaw", "angle", str(deg) + " deg")
            verify(d.model, deg)
        self.assertEqual(d.design["root"]["mates"][0]["id"], uid)
        with TemporaryDirectory() as folder:
            native = Path(folder, "Angles.FCStd")
            d.save(native)
            copy = Document.open(native)
            self.addCleanup(copy.close)
            verify(copy.model, 470)
            copy.parameter("Yaw", "angle", "-112 deg")
            verify(copy.model, -112)

    def test_invalid_projections_and_legacy_included_limit(self):
        d = self.d
        moving = d.commit(actions.add_component(d, "Arm"))
        before = d.state(), d.depth
        for local, remote, settings in (
            ("ABS.X", "ABS.Z", dict(angle=5, about="ABS.Z")),
            ("ABS.Z", "ABS.X", dict(angle=8, about="ABS.Z")),
            ("ABS.X", "ABS.X", dict(angle="10 mm", about="ABS.Z")),
            ("ABS.X", "ABS.X", dict(angle=-20)),
        ):
            with self.subTest(local=local, remote=remote), self.assertRaises(ValueError):
                actions.constrain(d, "Angle", moving, "", local, remote, **settings)
            self.assertEqual((d.state(), d.depth), before)

    def test_conflicts_report_small_set_and_redundancy_names(self):
        d = self.d
        moving = d.commit(actions.add_component(d, "Pin"))
        axis = d.commit(actions.constrain(d, "Coaxial", moving, name="Axis"))
        seat = d.commit(actions.constrain(d, "Distance", moving, distance=5, name="Seat"))
        before = d.state()
        with self.assertRaises(MateConflict) as raised:
            actions.constrain(d, "Distance", moving, distance=-5, name="Clash")
        self.assertIn(seat, raised.exception.relations)
        self.assertNotIn(axis, raised.exception.relations)
        self.assertEqual(d.state(), before)
        d.commit(actions.constrain(d, "Distance", moving, distance=5, name="Duplicate"))
        self.assertIn("Redundant relation Duplicate", d.active.diagnostics[moving])


class Panel(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def show(self, d):
        self.d = d
        self.w = Window(d)
        self.addCleanup(self.finish)
        self.w.show()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, command, selected="", **settings):
        self.w.select(selected)
        self.w.command(command)
        self.app.processEvents()
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for key, value in settings.items():
            self.assertTrue(p.set_value(key, value), key)
        self.app.processEvents()
        return p

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()


class Values(Panel):
    def setUp(self):
        d = Document()
        self.addCleanup(d.close)
        self.pin = d.commit(actions.add_component(d, "Pin"))
        d.make_work_part(self.pin)
        d.create("block", "Key", length=8, width=8, height=25)
        d.make_work_part("")
        self.show(d)

    def test_graphical_drag_live_typing_cancel_then_edit_existing(self):
        d = self.d
        before = d.state(), d.depth
        p = self.panel("constraint/Distance", self.pin, distance="4 mm")
        view = self.w.view
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(list(view.dimensions.segments), ["distance"])
        edit = view.dimensions.boxes["distance"][1]
        self.assertTrue(edit.isVisible())
        edit.setFocus()
        edit.selectAll()
        QTest.keyClicks(edit, "-6 mm")
        self.assertEqual(p.change.model.world[self.pin].o, (0, 0, -6))
        view.repaint()
        start = view.handle.knob.toPoint()
        end = start - QPoint(0, 22)
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view, end, 20)
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=end)
        self.app.processEvents()
        self.assertNotEqual(p.change.model.world[self.pin].o, (0, 0, -6))
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.cancel)
        self.assertIsNone(view.dimensions)
        self.assertIsNone(view.handle)
        p = self.panel("constraint/Distance", self.pin, distance="2 cm")
        self.click(p.ok)
        p = self.panel("related_constraints", self.pin)
        self.assertTrue(p.value_button.isVisible())
        self.click(p.value_button)
        p = self.w.editor
        self.assertEqual(p.kind, "constraint")
        view.dimensions.boxes["distance"][1].setText("7 mm")
        self.click(p.ok)
        self.assertEqual(d.model.world[self.pin].o, (0, 0, 7))
        self.assertEqual(len(d.design["root"]["mates"]), 1)
        d.undo()
        self.assertEqual(d.model.world[self.pin].o, (0, 0, 20))

    def test_repair_is_explicit_single_undo_and_named_expression_keeps_binding(self):
        d = self.d
        d.parameter("Gap", "length", "3 mm")
        saved = d.commit(
            actions.constrain(
                d,
                "Distance",
                self.pin,
                local="ABS.XY",
                remote="ABS.XY",
                distance="Gap",
                name="Main seat",
            )
        )
        self.w.sync()
        p = self.panel("edit", saved)
        self.assertIsNone(self.w.view.handle)
        self.assertEqual(self.w.view.dimensions.boxes["distance"][1].text(), "Gap")
        self.click(p.cancel)
        before = d.state(), d.depth
        p = self.panel("constraint/Distance", self.pin, name="New seat", distance="8 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Main seat", p.feedback.text())
        self.assertTrue(p.set_value("suppress_uid", saved))
        self.assertEqual(p.change.model.world[self.pin].o, (0, 0, 8))
        self.assertEqual((d.state(), d.depth), before)
        self.assertTrue(p.set_value("local", "ABS.YZ"))
        self.assertFalse(p.value("suppress_uid"))
        self.assertTrue(p.set_value("local", "ABS.XY"))
        self.assertTrue(p.set_value("suppress_uid", saved))
        self.click(p.ok)
        self.assertTrue(d.design["root"]["mates"][0]["suppressed"])
        d.undo()
        self.assertEqual((d.state(), d.depth), before)

    def test_directed_angle_panel(self):
        p = self.panel(
            "constraint/Angle",
            self.pin,
            local="ABS.X",
            remote="ABS.X",
            directed=True,
            about="ABS.Z",
            angle="210 deg",
        )
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(self.w.view.handle.kind, "rotate")
        self.w.view.dimensions.boxes["angle"][1].setText("-90 deg")
        self.assertLess(dist(p.change.model.world[self.pin].x, (0, -1, 0)), 1e-6)
        self.click(p.ok)
        self.assertEqual(self.d.design["root"]["mates"][0]["about"], "ABS.Z")

    def test_measure_signed_angle_reuse_suppress_resume_and_delete(self):
        d = self.d
        source = self.pin
        part = d.design["root"]["components"][0]["definition"]
        other = d.commit(actions.add_component(d, "Other", part))
        d.commit(actions.move(d, source, Frame().offset((0, 0, 0), (0, 0, radians(-40)))))
        self.w.sync()
        p = self.panel(
            "constraint/Angle",
            source,
            local="ABS.X",
            remote="ABS.X",
            directed=True,
            about="ABS.Z",
            angle="45 deg",
        )
        self.click(p.values.measure)
        self.assertEqual(p.value("angle"), "-40 deg")
        self.click(p.ok)
        uid = d.design["root"]["mates"][0]["id"]
        p = self.panel("reuse_constraints", source, destination=other)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.value("about" + uid), "ABS.Z")
        self.click(p.ok)
        self.assertLess(dist(d.model.world[other].x, d.model.world[source].x), 1e-6)
        for suppressed in (True, False):
            p = self.panel("related_constraints", other)
            self.assertIn("Angle axis", p.detail.text())
            p.open_action("suppress")
            self.assertEqual(d.design["root"]["mates"][-1]["suppressed"], suppressed)
        before = d.state()
        for answer, size in ((QMessageBox.No, 2), (QMessageBox.Yes, 1)):
            p = self.panel("related_constraints", other)
            with patch("ui.commands.history.history_tasks.QMessageBox.question", return_value=answer):
                p.open_action("remove")
            self.assertEqual(len(d.design["root"]["mates"]), size)
        d.undo()
        self.assertEqual(d.state(), before)
