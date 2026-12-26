"""Surface task label edits, live grips, units and cancellation."""

from math import radians
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QPoint,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.cad_values import bounds
from core.frames import ABS
from core.model import Document
from ui.window import Window


class Handles(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = Window()
        self.w.resize(1440,880)
        self.w.show()
        self.d = self.w.doc
        self.v = self.w.view
        self.v.orient(ABS)
        self.pump()

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def tearDown(self):
        if self.w.editor:
            self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def start(self,cmd,uid):
        self.w.sync()
        self.w.select(uid)
        self.w.command(cmd)
        self.v.fit()
        self.pump()
        self.p = self.w.editor
        self.assertTrue(self.p.ok.isEnabled(),self.p.feedback.text())
        return self.p

    def focus(self,key):
        e = self.p.dimensions.boxes[key][1]
        self.w.activateWindow()
        QTest.mouseClick(e,Qt.LeftButton)
        self.pump()
        self.assertEqual(self.p.surface_grip.focused,key)
        return e

    def drag(self,dx,dy):
        self.v.repaint()
        grip = self.v.handle
        a = grip.knob.toPoint()
        b = a+QPoint(dx,dy)
        QTest.mousePress(self.v,Qt.LeftButton,pos=a)
        QTest.mouseMove(self.v,b,20)
        QTest.mouseRelease(self.v,Qt.LeftButton,pos=b)
        self.pump()

    def extension(self):
        line = self.d.create("curve_line","Path",x=2,y=0,z=0,x2=38,y2=0,z2=0)
        return self.start("law_extension",line)

    def wall(self):
        block = self.d.create("block","Solid",length=30,width=20,height=10)
        sheet = self.d.create("extract_geometry","Top panel",target=block,face="Top")
        return self.start("thicken",sheet)

    def test_length_grip_and_angle_dial_follow_focus(self):
        p = self.extension()
        before = self.d.state(),self.d.depth
        p.set_value("angle_law","Linear")
        p.set_value("side","Asymmetric")
        self.assertEqual(p.dimensions.segments["distance"][:2],((2,0,0),(2,0,3)))
        self.assertEqual(p.dimensions.segments["end_distance"][:2],((38,0,0),(38,0,8)))
        self.focus("end_distance")
        self.drag(0,-28)
        self.assertGreater(float(p.value("end_distance")),8)
        self.assertEqual(float(p.value("distance")),3)
        self.focus("end_angle")
        self.assertEqual(self.v.handle.kind,"rotate")
        p.adjust(radians(25))
        self.assertEqual(float(p.value("end_angle")),25)
        self.assertEqual(float(p.value("angle")),0)
        e = self.focus("opposite")
        e.setText("Gap = 0.4 cm")
        p.adjust(5)
        self.assertEqual(p.value("opposite"),"Gap = 0.5 cm")
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertAlmostEqual(p.dimensions.segments["opposite"][1][2],-5)
        p.show_dims.setChecked(False)
        self.assertIsNone(self.v.handle)
        p.show_dims.setChecked(True)
        self.assertIsNotNone(self.v.handle)
        p.cancel.click()
        self.assertEqual((self.d.state(),self.d.depth),before)
        self.assertIsNone(self.v.handle)

    def test_lock_survives_edit_and_unlocked_value_is_retained(self):
        p = self.extension()
        self.focus("end_distance").setText("13 mm")
        p.set_value("lock_ends",True)
        self.assertNotIn("end_distance",p.dimensions.segments)
        uid = p.change.uid
        p.ok.click()
        self.assertAlmostEqual(self.d.active.shapes[uid].Area,108)
        p = self.start("edit",uid)
        self.assertTrue(p.value("lock_ends"))
        p.set_value("lock_ends",False)
        self.assertEqual(p.value("end_distance"),"13 mm")
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[uid].Area,288)

    def test_offsets_and_reverse_preview_independent_cancel(self):
        p = self.wall()
        p.set_value("distance",4)
        self.focus("second_offset")
        self.drag(0,-24)
        self.assertGreater(float(p.value("second_offset")),0)
        self.assertEqual(float(p.value("distance")),4)
        p.set_value("second_offset",1)
        p.set_value("reverse",True)
        self.assertEqual(p.dimensions.segments["second_offset"][1][2],9)
        self.assertEqual(p.dimensions.segments["distance"][1][2],6)
        p.set_value("second_offset",4)
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(self.v.handle)
        p.set_value("second_offset",2)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertIsNotNone(self.v.handle)

    def test_symmetric_grip_edits_total_thickness_and_reopens(self):
        p = self.wall()
        p.set_value("symmetric",True)
        self.focus("distance")
        p.adjust(3.5)
        self.assertAlmostEqual(float(p.value("distance")),7)
        self.assertEqual(p.dimensions.segments["distance"][:2],((15,10,6.5),(15,10,13.5)))
        self.assertNotIn("second_offset",p.dimensions.segments)
        uid = p.change.uid
        p.ok.click()
        with TemporaryDirectory() as folder:
            path = Path(folder)/"Wall.FCStd"
            self.d.save(path)
            doc = Document.open(path)
            try:
                body = doc.active.shapes[uid]
                self.assertAlmostEqual(body.Volume,4200)
                self.assertAlmostEqual(bounds(body).ZMin,6.5,places=5)
                self.assertAlmostEqual(bounds(body).ZMax,13.5,places=5)
            finally:
                doc.close()

    def test_expression_drag_never_detaches_an_existing_link(self):
        self.d.parameter("Dist","length","5 mm")
        p = self.extension()
        self.focus("distance").setText("Dist")
        p.adjust(6)
        self.assertEqual(p.value("distance"),"Dist")
        self.assertIn("preserve",self.w.prompt.text())
        self.assertEqual(self.d.result.quantities.read("Dist","length"),5)

    def test_pick_location_name_edit_drag_and_reopen(self):
        p = self.extension()
        before = self.d.state()
        p.set_value("direction","ABS.Y")
        p.set_value("length_law","Multi-transition")
        grid = p.fields["length_stations"]
        grid.pick.click()
        QTest.mouseClick(self.v,Qt.LeftButton,pos=self.v.project((11,6,0)).toPoint())
        self.assertIn("12 pixels",self.w.prompt.text())
        self.assertEqual(len(grid.value()),2)
        QTest.mouseClick(self.v,Qt.LeftButton,pos=self.v.project((11,0,0)).toPoint())
        self.pump()
        self.assertEqual(len(grid.value()),3)
        self.assertAlmostEqual(float(grid.value()[1][0]),25,delta=.2)
        self.assertEqual(p.surface_grip.focused,"length_node")
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Area,198)
        grid.grid.item(1,0).setText("Station = 25")
        edit = self.focus("length_node")
        edit.setText("Rib = 1.2 cm")
        p.adjust(14)
        self.assertEqual(grid.value()[1][1],"Rib = 1.4 cm")
        self.assertEqual(p.proposed["length_stations"][1][:2],["Station","Rib"])
        self.assertTrue(p.change,p.feedback.text())
        self.assertAlmostEqual(p.dimensions.segments["length_node"][1][0],11,6)
        self.assertEqual(self.d.state(),before)
        uid = p.change.uid
        p.ok.click()
        # Two trapezoids with lengths 9 and 27.
        for n in range(2):
            self.assertAlmostEqual(self.d.active.shapes[uid].Area,373.5)
            if not n:
                self.d.undo()
                self.assertEqual(self.d.state(),before)
                self.d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder)/"locations.FCStd"
            self.d.save(path)
            doc = Document.open(path)
            try:
                self.assertAlmostEqual(doc.active.shapes[uid].Area,373.5)
                self.assertEqual(doc.result.quantities.read("Rib","length"),14)
            finally:
                doc.close()

    def test_selected_node_angle_reverse_and_cancel(self):
        p = self.extension()
        before = self.d.state()
        p.set_value("side","Asymmetric")
        for prefix in ("angle","opposite"):
            p.set_value(prefix+"_law","Multi-transition")
            p.set_value(prefix+"_stations",[[0,1,"Linear"],[60,8,"Blend"],[100,4]])
            grid = p.fields[prefix+"_stations"]
            grid.grid.setCurrentCell(1,1)
            self.pump()
            self.assertTrue(p.change,p.feedback.text())
            self.focus(prefix+"_node")
            p.adjust(radians(12) if prefix=="angle" else 12)
            self.assertEqual(float(grid.value()[1][1]),12)
            grid.grid.item(1,0).setText("150")
            self.assertFalse(p.ok.isEnabled())
            grid.grid.item(1,0).setText("60")
            self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.w.cancel()
        self.assertEqual(self.d.state(),before)
