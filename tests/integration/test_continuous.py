"""Build Guide in one visible-to-Qt session through commands, including W0 through W6."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QDialog
from core.model import Document
from ui.window import Window
from ui.commands.review.inspect_design import report
from . import workflow_checks as checkpoints


class Continuous(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.w.show()
        self.d = self.w.doc
        self.pump()

    def pump(self):
        self.app.processEvents()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def click(self, b):
        self.assertTrue(
            b.isEnabled(), self.w.editor.feedback.text() if self.w.editor else self.w.prompt.text()
        )
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.pump()

    def start(self, k, **values):
        self.w.command(k)
        self.pump()
        e = self.w.editor
        self.assertIsNotNone(e, k + " " + self.w.prompt.text())
        for key, value in values.items():
            self.assertTrue(e.set_value(key, value), key + " = " + str(value))
        return e

    def finish(self, p):
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def action(self, k, **values):
        return self.finish(self.start(k, **values))

    def mark(self, stage):
        self.pump()
        self.assertIsNone(self.w.editor, stage)
        self.assertFalse(self.w.display_root, stage)
        self.w.view.grab()

    def test_continuous_guide(self):
        self.mark("Start")
        w, d = self.w, self.d
        self.action("rename", name="Guide")
        plate = self.action(
            "add_component", name="Plate-1", new_name="Plate", fixed=True, new_work=True
        )
        self.assertEqual(d.work, plate)
        expr = self.start("expressions")
        expr.fields["name"].setText("HalfSpacing")
        expr.fields["formula"].setText("35 mm")
        self.click(expr.ok)
        csys = self.start("csys")
        csys.name.setText("Plate CSYS")
        a = self.finish(csys)
        w.select(a + ".XY")
        dp = self.start("offsetplane")
        dp.fields["distance"].setText("10 mm")
        top = self.finish(dp)
        self.assertAlmostEqual(d.ref(top).o[2], 10)
        checkpoints.wcs(self, a, top)
        self.mark("W0")
        w.select(a + ".XY")
        for tab in (2, 3, 1):
            w.tabs.setCurrentIndex(tab)
            self.pump()
            self.assertEqual(w.view.selected, a + ".XY")
        depth = d.depth
        e = self.start("extrude", end="10 mm")
        self.click(e.begin_section)
        sk = w.editor
        self.assertEqual(sk.value("plane"), a + ".XY")
        sk.set_value("horizontal", a + ".X")
        sk.set_element("rectangle", x=-60, y=-30, width=120, height=64)
        self.click(sk.ok)
        self.assertIs(e, w.editor)
        self.assertEqual(e.value("end"), "10 mm")
        self.assertEqual(d.depth, depth)
        blank = self.finish(e)
        self.assertEqual(d.depth, depth + 1)
        self.assertAlmostEqual(d.active.shapes[blank].Volume, 76800)
        self.mark("W1")
        w.select(a + ".XY")
        sk = self.start("sketch")
        sk.set_element("line", x=-62, y=30, x2=62, y2=30)
        line = self.finish(sk)
        self.assertEqual(w.view.selected, line)
        sheet = self.action("extrude", output="Sheet", start=-2, end=12)
        self.assertEqual(len(d.active.shapes[sheet].Solids), 0)
        trim = self.action("trim", target=blank, tool=sheet, keep="Origin")
        self.assertAlmostEqual(d.active.shapes[trim].Volume, 72000)
        w.select(sheet)
        w.command("construction")
        w.select(trim)
        face = next(
            i for i, f in enumerate(d.active.shapes[trim].Faces, 1) if f.normalAt(0, 0).z > 0.999
        )
        w.select(trim + ":Face" + str(face))
        hole = self.action("hole", target=trim, x="-HalfSpacing", diameter=10)
        mirror = self.action("mirror", target=hole, base=trim, plane=a + ".YZ")
        self.assertAlmostEqual(d.active.shapes[mirror].Volume, 72000 - 500 * math.pi)
        w.command("display_part")
        pin = self.action("add_component", name="Pin-L", new_name="Pin", new_work=True)
        self.assertEqual(d.work, pin)
        section = self.start("sketch", plane="ABS.ZX")
        section.set_element(
            "polyline", points=[[-10, 0], [-10, 5], [0, 5], [0, 8], [4, 8], [4, 0]], closed=True
        )
        self.finish(section)
        rev = self.action("revolve", axis="ABS.Z")
        self.assertAlmostEqual(d.active.shapes[rev].Volume, 506 * math.pi)
        self.mark("W2")
        w.command("parent_part")
        w.select(pin)
        self.action("move_component", x=-28, y=6, z=18)
        w.select(pin)
        axis = self.action("constraint", reference=plate, remote=hole + ".Axis")
        self.assertEqual(d.active.freedom[pin], 2)
        w.select(pin)
        seat = self.action("constraint", kind="Touch", reference=plate, remote=top)
        self.assertEqual(d.active.freedom[pin], 1)
        checkpoints.seated(self, pin, plate, axis, seat, top)
        self.mark("W3")
        w.select(pin)
        pair = self.start("mirror_component", name="Pin-R", remap=True)
        pair.set_value("map_" + axis, mirror + ".Axis")
        right = self.finish(pair)
        self.assertEqual(d.model.world[right].o, (35, 0, 10))
        self.assertEqual(d.model.owners[pin], d.model.owners[right])
        w.switch_work(plate)
        e = self.start("expressions")
        e.mode.setCurrentIndex(e.mode.findData("HalfSpacing"))
        e.fields["formula"].setText("90 mm")
        self.assertFalse(e.ok.isEnabled())
        self.assertEqual(d.model.world[pin].o, (-35, 0, 10))
        e.fields["formula"].setText("40 mm")
        self.click(e.ok)
        self.assertEqual(d.model.world[pin].o, (-40, 0, 10))
        self.assertEqual(d.model.world[right].o, (40, 0, 10))
        w.command("undo")
        self.assertEqual(d.model.world[right].o, (35, 0, 10))
        self.assertEqual(len(w.view.scene.items), 3)
        self.assertEqual(report(d, "clearance")[2].split()[0], "0")
        checkpoints.shared_head(self, plate, pin, right)
        self.mark("W4")
        with tempfile.TemporaryDirectory() as folder:
            native = Path(folder) / "Guide.FCStd"
            step = native.with_suffix(".step")
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(native), "")):
                w.command("save")
            self.assertTrue(native.is_file())
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(native), "")):
                w.command("open")
            self.assertEqual(w.doc.model.world[pin].o, (-35, 0, 10))
            checkpoints.native_edit(self, plate, pin, right)
            with (
                patch.object(QDialog, "exec", return_value=QDialog.Accepted),
                patch.object(QFileDialog, "getSaveFileName", return_value=(str(step), "")),
                patch("ui.transfer.show_report", return_value=True),
            ):
                w.command("export_step")
            self.assertTrue(step.is_file())
            with (
                patch.object(QFileDialog, "getOpenFileName", return_value=(str(step), "")),
                patch("ui.transfer.show_report", return_value=True),
            ):
                w.command("import_step")
            self.assertEqual(len(w.doc.model.world), 4)
            self.assertEqual(len(w.doc.design), 3)
            self.assertAlmostEqual(
                sum(i["shape"].Volume for i in w.doc.model.scene()), 72000 + 512 * math.pi, places=5
            )
            self.mark("W5")
            checkpoints.edit_return(self, Path(folder) / "Revised.FCStd")
            self.mark("W6")

    def test_dimensions_groups_and_cancel(self):
        d, w = self.d, self.w
        e = self.start("block")
        w.view.fit()
        self.pump()
        box = e.dimensions.boxes["length"][1]
        box.selectAll()
        QTest.keyClicks(box, "3 in")
        self.assertAlmostEqual(
            e.change.model.parts["root"].shapes[e.change.uid].Volume, 76.2 * 60 * 10
        )
        block = self.finish(e)
        w.select(block)
        self.action("rename", name="Fixture base")
        w.select(block)
        g = self.action("group", name="Setup")
        self.assertIs(w.items[block].parent(), w.items[g])
        state = d.state()
        w.select(block)
        e = self.start("edit", height=0)
        self.assertFalse(e.ok.isEnabled())
        self.click(e.cancel)
        self.assertEqual(d.state(), state)
        w.select(g)
        w.command("ungroup")
        self.assertIsNone(w.items[block].parent())
        w.command("undo")
        self.assertIs(w.items[block].parent(), w.items[g])
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "Grouped.FCStd"
            d.save(file)
            copy = Document.open(file)
            self.addCleanup(copy.close)
            self.assertEqual(d.design, copy.design)

    def test_sketch_return_cancel_and_atomic_undo(self):
        w, d = self.w, self.d
        e = self.start("extrude", end="24 mm")
        self.click(e.begin_section)
        self.click(w.editor.cancel)
        self.assertIs(w.editor, e)
        self.assertEqual(e.value("end"), "24 mm")
        self.click(e.begin_section)
        w.editor.set_element("rectangle", x=1, y=2, width=6, height=4)
        self.click(w.editor.ok)
        self.assertIsNotNone(e.change)
        self.click(e.cancel)
        self.assertFalse(d.active.shapes)
        self.assertEqual(d.depth, 0)
        e = self.start("extrude", end=4)
        self.click(e.begin_section)
        w.editor.set_element("circle", x=1, y=2, diameter=5)
        self.click(w.editor.ok)
        self.finish(e)
        self.assertEqual(len(d.active.shapes), 2)
        w.command("undo")
        self.assertFalse(d.active.shapes)
        w.command("redo")
        self.assertEqual(len(d.active.shapes), 2)
