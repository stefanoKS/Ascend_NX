"""Switch languages in active sketch and curve commands through actual Qt events."""
import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QToolButton

from tests.command_windows.test_host import WindowCase
from ui.shell.language import japanese
from ui.sketch import PROMPTS
from ui.sketch_tools.menus import METHODS


LEFT, RIGHT = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
from tests.sketch_workflow.placement import enter_sketch


class SketchAppearance(WindowCase):
    def setUp(self):
        profile = TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        home = patch.dict(os.environ, FREECAD_USER_HOME=profile.name)
        home.start()
        self.addCleanup(home.stop)
        super().setUp()
        self.w.resize(1630, 920)
        self.w.activateWindow()
        self.v = self.w.view
        self.pump()

    def tearDown(self):
        if self.app.activePopupWidget():
            self.app.activePopupWidget().close()
        super().tearDown()

    def command_button(self, command):
        return next(b for b in self.w.findChildren(QToolButton, "tool_" + command) if b.isVisible())

    def invoke(self, command):
        self.click(self.command_button(command))
        if command == "sketch":
            return enter_sketch(self)
        return self.w.editor

    def toggle(self):
        self.click(self.w.appearance.language_button)
        self.click(self.w.appearance.theme_button)

    def at(self, widget, pos, button=LEFT):
        QTest.mouseMove(widget, pos)
        QTest.mouseClick(widget, button, pos=pos)
        self.pump()

    def enter_text(self, field, text):
        self.click(field)
        QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(field, text)
        self.pump()

    def start_curve(self, command):
        tabs = self.w.tabs
        index = next(i for i in range(tabs.count()) if tabs.key(i) == "Curve")
        self.at(tabs, tabs.tabRect(index).center())
        return self.invoke(command)

    def test_mid_pick_named_dimension_survives_both_switches(self):
        t = self.invoke("sketch")
        if self.host.isVisible():
            self.click(t.mode_bar.panel)
        self.invoke("line")
        if self.v.camera.z != t.frame().z:
            QTest.keyClick(self.v, Qt.Key_F8, Qt.ShiftModifier)
            self.pump()
        self.at(self.v, self.v.project(t.frame().point((-9, -6, 0))).toPoint())
        anchor = list(t.clicks)
        self.assertEqual(len(anchor), 1)
        live = t.live
        value = "Trace = 24 mm"
        self.enter_text(live.edits["length"], value)
        original = self.w.prompt.text()
        self.toggle()
        self.assertEqual(t.clicks, anchor)
        self.assertEqual(live.edits["length"].text(), value)
        self.assertEqual(live.edits["length"].placeholderText(), "入力して固定")
        self.assertEqual((live.mode.currentText(), live.mode.currentData()), ("長さ ∠", "polar"))
        self.assertIn("終点を指定", self.w.prompt.text())
        self.assertIn("Enter", self.w.prompt.text())
        self.assertEqual(self.w.appearance.theme, "dark")
        self.assertFalse(t.elements)
        self.toggle()
        self.assertEqual(live.mode.currentText(), "Length ∠")
        self.assertEqual(self.w.prompt.text(), original)
        self.assertEqual(live.edits["length"].text(), value)
        self.enter_text(live.edits["angle"], "20")
        self.assertFalse(t.elements)
        QTest.keyClick(live.edits["angle"], Qt.Key_Return)
        self.pump()
        self.assertEqual(len(t.elements), 1)
        self.assertEqual([item["value"] for item in t.dimensions], [value, "20"])

    def test_ja_sketch_menu_choices_and_prompts_keep_command_ids(self):
        self.toggle()
        t = self.invoke("sketch")
        self.invoke("spline")
        self.assertIn("点 1を指定", self.w.prompt.text())
        self.assertEqual(t.live.orders[0].itemData(4), "curvature_rate")
        self.assertIn("曲率変化率", t.live.orders[0].itemText(4))
        for kind, methods in METHODS.items():
            button = self.command_button(kind)
            menu = button.menu()
            menu.popup(button.mapToGlobal(QPoint(0, button.height())))
            self.pump()
            self.assertEqual([a.data() for a in menu.actions()], [key for key, _ in methods])
            for action, (_, title) in zip(menu.actions(), methods):
                self.assertEqual(action.text(), japanese(title))
                self.assertNotEqual(action.text(), title)
                self.assertFalse(action.icon().isNull())
            QTest.keyClick(menu, Qt.Key_Escape)
            self.pump()
        self.assertFalse(t.clicks or t.elements)
        for roles in PROMPTS.values():
            for role in roles:
                hint = role + ". Pick or type a value. Tab advances, Enter places the point."
                self.assertIn("点を配置", japanese(hint))
        self.assertEqual(japanese("Parallel · Pick B (segment)."), "平行 · B（線分）を選択してください。")
        self.assertEqual(japanese("Pole 23. Pick or type a value. Tab advances, Enter places the point."),
                         "制御点 23を指定するか、値を入力します。Tab で次の欄に移り、Enter で点を配置します。")
        for value in ("Point 23", "Pole 23", "Trace = 24 mm", "Edit Point 2 rev. 3", "Link 2/4"):
            self.assertEqual(japanese(value), value)

    def test_ja_arc_next_pick_reuses_translated_placeholder(self):
        self.toggle()
        t = self.invoke("sketch")
        if self.host.isVisible():
            self.click(t.mode_bar.panel)
        self.invoke("line")
        if self.v.camera.z != t.frame().z:
            QTest.keyClick(self.v, Qt.Key_F8, Qt.ShiftModifier)
            self.pump()
        for x, y in ((-8, 4), (14, 9)):
            self.at(self.v, self.v.project(t.frame().point((x, y, 0))).toPoint())
        self.assertEqual(len(t.elements), 1)
        self.invoke("arc")
        for x in (-12, 8):
            self.at(self.v, self.v.project(t.frame().point((x, -7, 0))).toPoint())
        self.assertEqual(t.live.keys, ("radius",))
        self.assertEqual(t.live.edits["radius"].placeholderText(), "入力して固定")
        self.assertIn("円弧上の点または半径", self.w.prompt.text())
        self.assertIn("丸いマーカー", self.w.prompt.text())
        self.click(t.mode_bar.panel)
        self.assertTrue(t.feedback.isVisible())
        self.assertIn("この要素を完成", t.feedback.text())
        self.toggle()
        self.assertEqual(t.live.edits["radius"].placeholderText(), "Type to lock")
        self.assertIn("Complete this element", t.feedback.text())

    def test_ja_studio_menu_removes_only_selected_point(self):
        p = self.start_curve("studio_spline")
        self.assertFalse(p.grips.xyz)
        points = [(2, -8, 0), (14, 10, 0), (24, 3, 0)]
        for xyz in points:
            self.at(self.v, self.v.project(xyz).toPoint())
        original = list(p.grips.xyz)
        self.assertEqual(len(original), 3)
        self.toggle()
        self.assertEqual(p.grips.xyz, original)
        self.assertIn("点を追加しました", self.w.prompt.text())
        self.assertEqual(p.point_step.count.text(), "(3)")
        self.assertIn("次数 5", p.feedback.text())
        self.assertIn("制御点 6", p.feedback.text())
        self.at(self.v, self.v.project(original[1]).toPoint(), RIGHT)
        menu = self.app.activePopupWidget()
        self.assertIsNotNone(menu)
        delete = next(a for a in menu.actions() if a.objectName() == "spline_delete")
        self.assertEqual(delete.text(), "点 2 を削除")
        self.at(menu, menu.actionGeometry(delete).center())
        self.assertEqual(p.grips.xyz, original[::2])
        self.toggle()
        self.assertEqual(p.point_step.count.text(), "(2)")
        self.assertIn("Degree 5", p.feedback.text())
        self.assertIn("6 poles", p.feedback.text())

    def test_ja_composite_connected_selection_and_shortcut(self):
        first = self.d.create("curve_line", "Lead", x=-12, y=-2, z=0, x2=4, y2=-2, z2=0)
        second = self.d.create("curve_line", "Turn", x=4, y=-2, z=0, x2=4, y2=9, z2=0)
        self.w.sync()
        self.pump()
        p = self.start_curve("composite")
        box = self.w.intent.rule
        self.at(box, QPoint(box.width() - 8, box.height() // 2))
        choices = box.view()
        item = box.model().index(box.findData("Connected"), 0)
        self.at(choices.viewport(), choices.visualRect(item).center())
        self.at(self.v, self.v.project((-4, -2, 0)).toPoint())
        self.assertEqual(p.value("sections"), [first, second])
        self.toggle()
        self.assertEqual((box.currentText(), box.currentData()), ("連結曲線", "Connected"))
        self.assertEqual(p.value("sections"), [first, second])
        self.assertIn("Shift＋クリック", self.w.prompt.text())
        self.assertIn("開いた曲線", p.feedback.text())
        self.assertEqual(japanese("Open"), "開く")
        self.at(self.v, self.v.project((-4, -2, 0)).toPoint(), RIGHT)
        menu = self.app.activePopupWidget()
        self.assertIsNotNone(menu)
        undo = next(a for a in menu.actions() if a.objectName() == "curve_undo")
        self.assertEqual(undo.text(), "最後の選択を解除")
        self.at(menu, menu.actionGeometry(undo).center())
        self.assertFalse(p.value("sections"))
        self.assertFalse(self.v.selection_marks)
