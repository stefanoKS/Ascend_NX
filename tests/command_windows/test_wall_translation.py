"""U21 · Live Extrude and Studio Spline captions never rewrite part data."""

import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtTest import QTest

from core.templates import new_project
from tests.sketch_workflow import test_sketch_session
from ui.parameters.callout_controls import Caption

from .test_host import WindowCase


class WallTranslation(WindowCase):
    press = test_sketch_session.SketchSession.press

    def setUp(self):
        self.profile = TemporaryDirectory()
        self.addCleanup(self.profile.cleanup)
        home = patch.dict(os.environ, FREECAD_USER_HOME=self.profile.name)
        home.start()
        self.addCleanup(home.stop)
        super().setUp()
        screen = self.w.screen().availableGeometry()
        self.w.move(screen.topLeft())
        self.w.resize(min(1536, screen.width() - 12), min(940, screen.height() - 60))
        self.w.activateWindow()
        self.a = self.w.appearance
        self.a.apply("ja", "dark")
        self.pump()

    def wall(self, unit="mm"):
        self.d = d = new_project(name="Home", units=unit)
        frame, = d.nodes
        lines = [(0, 0, 12, 0), (12, 0, 12, 8)] if unit == "mm" else [(0, 0, 3, 0), (0, 3, 4, 3)]
        self.sketch = d.create("sketch", "Insert", plane=frame+".XY", elements=[
            dict(type="line", x=x, y=y, x2=u, y2=v) for x, y, u, v in lines
        ])
        self.w.replace(d)
        self.w.select(self.sketch)
        self.pump()
        self.before = d.state(), d.depth
        p = self.open("extrude")
        p.name.setText("Thickness")
        p.fields["end"].setText("5")
        self.pump()
        area = 100 if unit == "mm" else 35
        self.assertEqual(p.feedback.text(), f"シート   ·   {area}.00000 {unit}²")
        group = self.section(p, "Offset")
        p.scroll.ensureWidgetVisible(group)
        self.pump()
        self.press(group)
        box = p.fields["offset_mode"]
        p.scroll.ensureWidgetVisible(box)
        self.pump()
        self.assertEqual([box.itemText(i) for i in range(box.count())], [
            "なし / プロファイル移動", "片側", "両側", "対称", "全厚", "2 つのオフセット（旧方式）"
        ])
        self.press(box)
        item = box.model().index(box.findData("Symmetric"), 0)
        view = box.view()
        view.scrollTo(item)
        self.pump()
        self.press(view.viewport(), view.visualRect(item).center())
        p.fields["thickness"].setText("1")
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        return p

    def test_sheet_to_solid_and_invalid_thickness_keep_names_and_values(self):
        p = self.wall()
        preview = p.change
        shape = preview.model.parts[self.d.target].shapes[preview.uid]
        self.assertEqual(len(shape.Solids), 1)
        self.assertAlmostEqual(shape.Volume, 100)
        box, edit, _ = p.dimensions.boxes["thickness"]
        caption = box.findChild(Caption)
        output_enabled = p.fields["output"].isEnabled()
        self.assertTrue(caption.isVisible())
        for ja in (True, False, True):
            if (self.a.language == "ja") != ja:
                self.press(self.a.language_button)
            self.assertEqual(p.fields["offset_mode"].currentText(), "全厚" if ja else "Total thickness")
            self.assertEqual(caption.text(), "肉厚" if ja else "Thickness")
            self.assertEqual(p.value("offset_mode"), "Symmetric")
            self.assertEqual(p.value("section"), self.sketch)
            self.assertEqual(p.value("output"), "Inferred")
            self.assertEqual(p.fields["output"].isEnabled(), output_enabled)
            self.assertEqual(p.proposed["output"], "Solid")
            self.assertEqual(p.fields["output"].currentText(), "推定" if ja else "Inferred")
            self.assertEqual(p.name.text(), "Thickness")
            self.assertEqual(edit.text(), "1")
            self.assertIs(p.change, preview)
            self.assertIn("全厚" if ja else "total thickness", p.extent_note.text())
            count = "ソリッド 1 個" if ja else "1 solid"
            self.assertEqual(p.feedback.text(), count + "   ·   100.00000 mm³")
            self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.press(edit)
        edit.selectAll()
        QTest.keyClicks(edit, "0")
        self.pump()
        for message in ("肉厚には 0 より大きい値を入力してください。", "Enter a positive thickness"):
            self.assertEqual(p.feedback.text(), "Home · Thickness · " + message)
            self.assertFalse(p.change or p.ok.isEnabled())
            self.assertEqual((self.d.state(), self.d.depth), self.before)
            self.press(self.a.language_button)
        edit.selectAll()
        QTest.keyClicks(edit, "1")
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.feedback.text(), "ソリッド 1 個   ·   100.00000 mm³")
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_disjoint_walls_preserve_plural_and_cubic_inches(self):
        p = self.wall("in")
        preview = p.change
        shape = preview.model.parts[self.d.target].shapes[preview.uid]
        self.assertEqual(len(shape.Solids), 2)
        self.assertAlmostEqual(shape.Volume / 25.4**3, 35)
        self.assertEqual(p.feedback.text(), "ソリッド 2 個   ·   35.00000 in³")
        self.press(self.a.language_button)
        self.assertEqual(p.feedback.text(), "2 solids   ·   35.00000 in³")
        self.assertIs(p.change, preview)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        self.press(p.cancel)

    def test_studio_spline_closed_checkbox_keeps_its_state(self):
        p = self.open("studio_spline")
        box = p.fields["closed"]
        self.assertEqual(p.fields["method"].currentText(), "点を通過")
        self.assertEqual(box.text(), "閉じた状態")
        self.assertFalse(box.isChecked())
        self.press(self.a.language_button)
        self.assertEqual(box.text(), "Closed")
        self.assertFalse(box.isChecked())
        self.press(p.cancel)
