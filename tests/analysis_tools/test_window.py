import os
from pathlib import Path
import unittest

from PySide6.QtCore import Qt, QPointF, QEvent, QCoreApplication
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from ui.commands.review.analysis_tasks import AnalysisTask, COMMANDS
from ui.window import Window


class AnalysisWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if not QFontDatabase.families():
            for font in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
                QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font))

    def setUp(self):
        self.w = Window()
        self.w.resize(1480, 840)
        self.v, self.d = self.w.view, self.w.doc
        self.w.show()
        self.pump()

    def tearDown(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def launch(self, k):
        self.w.command(k)
        self.pump()
        self.assertIsInstance(self.w.editor, AnalysisTask, self.w.prompt.text())
        self.assertIs(self.v.overlay, self.w.editor.overlay)
        return self.w.editor

    def click(self, b):
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.pump()

    def test_mouse_pick_small_curve_tab_continuity_and_close(self):
        uid = self.d.create(
            "sketch", "Axis", plane="ABS.XY", elements=[dict(type="line", x=-12, y=9, x2=12, y2=9)]
        )
        self.w.sync()
        self.v.camera = ABS
        self.v.scale = 8
        self.v.pan = QPointF()
        self.v.focus = ABS.o
        saved = self.d.state(), self.d.depth
        self.w.set_filter("body")
        p = self.launch("measure_geometry")
        self.assertEqual(self.v.pick_filter, "edge")
        here = self.v.project((0, 9, 0)).toPoint()
        QTest.mouseClick(self.v, Qt.MouseButton.LeftButton, pos=here)
        self.pump()
        self.assertEqual(p.selections[0], uid + ":Edge1", p.feedback.text())
        self.assertAlmostEqual(p.result.values["Length"], 24)
        self.assertIn("24 mm", p.report)
        for i in range(self.w.tabs.count()):
            self.w.tabs.setCurrentIndex(i)
            self.pump()
            self.assertIs(self.w.editor, p)
            self.assertEqual(self.v.camera, ABS)
            self.assertEqual(p.selections[0], uid + ":Edge1")
        self.click(p.cancel)
        self.assertEqual(self.v.pick_filter, "body")
        self.assertIsNone(self.v.overlay)
        self.assertEqual((self.d.state(), self.d.depth), saved)

    def test_two_picks_and_density_preview_leave_document_unchanged(self):
        first = self.d.create("block", "Base", length=12, width=4, height=8)
        second = self.d.create("block", "Compare", x=20, length=8, width=4, height=8)
        self.w.sync()
        self.w.select(first)
        saved = self.d.state(), self.d.depth
        p = self.launch("minimum_distance")
        self.assertEqual(p.slot, 1)
        self.w.select(second)
        self.pump()
        self.assertAlmostEqual(p.result.values["Minimum distance"], 8)
        self.assertEqual(len(p.result.markers), 2)
        self.click(p.swap)
        self.assertEqual(p.selections, [second, first])
        p.mode.setCurrentIndex(p.mode.findData("compare_bodies"))
        self.assertAlmostEqual(p.result.values["Net change"], 128)
        p.mode.setCurrentIndex(p.mode.findData("section_analysis"))
        p.set_value("offset", "4 mm")
        self.assertAlmostEqual(p.result.values["Section area"], 32)
        p.set_value("offset", "22 mm")
        self.assertIsNone(p.result)
        self.assertFalse(p.copy.isEnabled())
        p.mode.setCurrentIndex(p.mode.findData("mass_properties"))
        self.click(p.rollup)
        p.fields["override"].click()
        p.set_value("density", "10")
        self.assertAlmostEqual(p.result.values["Mass"], 6.4)
        self.assertLessEqual(p.scroll.widget().minimumSizeHint().width(), 307)
        self.click(p.cancel)
        self.assertEqual(self.v.selected, first)
        self.assertEqual((self.d.state(), self.d.depth), saved)

    def test_all_analysis_commands_reachable_and_read_only(self):
        uid = self.d.create("block", "Stock", length=8, width=9, height=10)
        self.w.sync()
        before = self.d.state()
        for kind in COMMANDS:
            with self.subTest(command=kind):
                self.w.select(uid)
                p = self.launch(kind)
                self.assertEqual(p.kind, kind)
                if kind in ("surface_curvature", "draft_analysis", "face_continuity"):
                    self.click(p.pick[0])
                    self.w.select(uid + ":Face1")
                    if kind == "face_continuity":
                        self.w.select(uid + ":Face3")
                if kind in ("curve_comb", "deviation_analysis"):
                    self.click(p.pick[0])
                    self.w.select(uid + ":Edge1")
                    if kind == "deviation_analysis":
                        self.w.select(uid + ":Edge2")
                self.pump()
                if kind not in ("minimum_distance", "compare_bodies"):
                    self.assertIsNotNone(p.result, p.feedback.text())
                self.click(p.cancel)
                self.assertEqual(before, self.d.state())
