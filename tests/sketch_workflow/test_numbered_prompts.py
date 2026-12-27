"""U21 · The live sketch prompt follows numbered picks across a language switch."""
import os
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session
from tests.sketch_workflow.placement import enter_sketch
from ui.shell.language import japanese


PICK = ". Pick or type a value. Tab advances, Enter places the point."
PICK_JA = "を指定するか、値を入力します。Tab で次の欄に移り、Enter で点を配置します。"
F6 = " F6 changes input mode."
F6_JA = " F6 で入力モードを変更します。"


class NumberedPrompts(WindowCase):
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon

    def setUp(self):
        profile = TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        home = patch.dict(os.environ, FREECAD_USER_HOME=profile.name)
        home.start()
        self.addCleanup(home.stop)
        super().setUp()
        w = self.w
        w.appearance.apply("ja", "dark")
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1276, screen.width() - 12), min(716, screen.height() - 60))
        w.activateWindow()
        self.pump()
        self.ribbon("sketch")
        self.task = enter_sketch(self)
        self.v = w.view
        self.pump()

    def test_polyline_status_while_typing_and_switching_language(self):
        w, task = self.w, self.task
        self.ribbon("polyline")
        self.assertTrue(w.prompt.isVisible())
        self.assertEqual(w.prompt.text(), "ポリライン · 点 1" + PICK_JA)
        self.press(self.v, self.v.project(task.frame().o).toPoint())
        for mode in ("endpoint", "delta", "polar"):
            QTest.keyClick(self.v, Qt.Key_F6)
            self.pump()
            self.assertEqual(task.live.mode.currentData(), mode)
            self.assertEqual(w.prompt.text(), "ポリライン · 点 2" + PICK_JA + F6_JA)
        for length, angle in (("12", "0"), ("8", "90")):
            self.assertIs(self.app.focusWidget(), self.v)
            for digit in length:
                QTest.keyClicks(self.app.focusWidget(), digit)
            QTest.keyClick(self.app.focusWidget(), Qt.Key_Tab)
            field = task.live.edits["angle"]
            self.assertIs(self.app.focusWidget(), field)
            QTest.keyClicks(field, angle)
            self.pump()
            if angle == "90":
                original = "ポリライン · 点 3" + PICK_JA + F6_JA
                self.assertEqual(w.prompt.text(), original)
                self.press(w.appearance.language_button)
                self.assertEqual(w.prompt.text(), "Polyline · Point 3" + PICK + F6)
                self.press(w.appearance.language_button)
                self.assertEqual(w.prompt.text(), original)
                self.assertEqual(task.live.locked(), {"length": "8", "angle": "90"})
            self.assertIs(self.app.focusWidget(), field)
            QTest.keyClick(field, Qt.Key_Return)
            self.pump()
        self.assertEqual(task.clicks, [(0, 0), (12, 0), (12, 8)])
        self.assertEqual(w.prompt.text(), "ポリライン · 点 4" + PICK_JA + F6_JA)

    def test_splines_use_numbered_points_and_poles_without_a_mode_switch(self):
        for command, label in (
            ("spline", "スプライン · 点 "),
            ("pole_spline", "制御点によるスプライン · 制御点 "),
        ):
            self.w.command(command)
            self.pump()
            self.assertEqual(self.w.prompt.text(), label + "1" + PICK_JA)
            self.press(self.v, self.v.project(self.task.frame().o).toPoint())
            self.assertEqual(self.w.prompt.text(), label + "2" + PICK_JA)


class NumberedPhrases(TestCase):
    def test_only_complete_numbered_instructions_are_ui_text(self):
        self.assertEqual(japanese("Pole 23" + PICK + F6), "制御点 23" + PICK_JA + F6_JA)
        for value in ("Pole 23" + F6, "Point 3", "Point 3" + PICK + " Rev. A", "Point 0" + PICK + F6):
            self.assertEqual(japanese(value), value)
