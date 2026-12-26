"""Isolated controls only. No Window, document, renderer or licensed CAD session."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLineEdit, QWidget

from ui.shell.view_toolbar import ViewToolbar, gallery_data
from ui.tool_icons import gallery_data as command_gallery
from ui.style import STYLE, icon
from ui.shell.workspace_skin import CHROME


class Owner:
    def __init__(self):
        self.full_screen = False
        self.navigation = SimpleNamespace(tool="")
        self.view = SimpleNamespace(display_style="Shaded with Edges", perspective=False, clip=None)
        self.calls = []
        self.menu_requests = []

    def command(self, key):
        self.calls.append(key)

    def view_menu(self, menu, key):
        self.menu_requests.append(key)
        menu.clear()
        menu.addAction("Top", lambda: self.command("test_top"))


def choices(menu):
    return {action.data(): action for action in menu.actions() if action.data()}


class ViewControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.owner = Owner()
        self.strip = QWidget()
        self.strip.setStyleSheet(STYLE + CHROME)
        layout = QHBoxLayout(self.strip)
        layout.setContentsMargins(0, 0, 0, 0)
        self.bar = ViewToolbar(self.owner)
        layout.addWidget(self.bar)
        self.strip.resize(self.bar.sizeHint())
        self.strip.show()
        self.app.processEvents()
        self.addCleanup(self.strip.close)

    def resize(self, width):
        self.strip.resize(width, self.bar.height())
        self.app.processEvents()
        self.assertEqual(self.bar.width(), width)

    def test_direct_commands_and_tooltips(self):
        keys = ("full_screen fit zoom_view window_zoom rotate_view pan_view standard snap_view "
                "prior_view reset_view visibility perspective orthographic clip_section clip_off "
                "lighting materials appearance named_views capture_scene studio render_studio").split()
        self.assertCountEqual(keys, self.bar.buttons)
        self.assertFalse(self.bar.more.isVisible())
        self.assertIn(self.bar.height(), range(28, 31))
        for key in keys:
            button = self.bar.buttons[key]
            self.assertTrue(button.isVisible(), key)
            self.assertTrue(button.accessibleName() and button.toolTip(), key)
            self.assertIn(button.iconSize().width(), range(18, 22))
            self.assertFalse(button.icon().isNull())
            QTest.mouseClick(button, Qt.LeftButton)
            self.assertEqual(self.owner.calls, [key])
            self.owner.calls.clear()

    def test_external_sync_and_rejected_change(self):
        for tool, selected in (("zoom", "zoom_view"), ("pan", "pan_view"),
                               ("rotate", "rotate_view"), ("window_zoom", "window_zoom"), ("", None)):
            self.owner.navigation.tool = tool
            self.bar.sync()
            for key in ("pan_view", "rotate_view", "zoom_view", "window_zoom"):
                self.assertEqual(self.bar.buttons[key].isChecked(), key == selected)
        self.owner.full_screen = True
        self.owner.view.clip = object()
        self.owner.view.display_style = "Studio"
        self.bar.sync()
        self.assertFalse(self.owner.calls)
        for key in ("full_screen", "clip_section", "studio", "orthographic"):
            self.assertTrue(self.bar.buttons[key].isChecked())
        QTest.mouseClick(self.bar.buttons["perspective"], Qt.LeftButton)
        self.assertFalse(self.bar.buttons["perspective"].isChecked())
        self.assertTrue(self.bar.buttons["orthographic"].isChecked())
        self.owner.view.perspective = True
        self.owner.view.clip = None
        self.owner.full_screen = False
        self.bar.sync()
        self.assertTrue(self.bar.buttons["perspective"].isChecked())
        for key in ("full_screen", "clip_section", "orthographic"):
            self.assertFalse(self.bar.buttons[key].isChecked())

    def click_menu(self, button, menu, select):
        # Real split-arrow clicks can enter a nested Qt menu event loop.
        opened = []

        def choose():
            opened.append(menu.isVisible())
            if menu.isVisible():
                action = select(menu)
                QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
            menu.close()

        QTimer.singleShot(30, choose)
        QTest.mouseClick(button, Qt.LeftButton, pos=QPoint(button.width()-5, button.height()//2))
        QTest.qWait(45)
        self.assertEqual(opened, [True])

    def test_display_styles_and_material_routes(self):
        button = self.bar.buttons["visibility"]
        menu = button.menu()
        self.assertEqual(list(choices(menu)), ["Shaded with Edges", "Shaded", "Wireframe", "studio",
                                              "render_studio", "materials", "appearance", "lighting"])
        icons = set()
        visibility_icon = button.icon().cacheKey()
        for key, item in choices(menu).items():
            self.assertFalse(item.icon().isNull())
            if key in self.bar.style_actions:
                self.owner.view.display_style = key
                self.bar.sync()
                self.assertEqual([k for k,a in self.bar.style_actions.items() if a.isChecked()], [key])
                icons.add(item.icon().cacheKey())
                self.assertEqual(button.icon().cacheKey(), visibility_icon)
                self.assertNotEqual(button.icon().cacheKey(), self.bar.buttons["studio"].icon().cacheKey())
                self.assertIn(item.text(), button.toolTip())
            self.click_menu(button, menu, lambda m: choices(m)[key])
            self.assertEqual(self.owner.calls, [key])
            self.owner.calls.clear()
        self.assertEqual(len(icons), 4)

    def test_ray_traced_window_preserves_interactive_studio(self):
        self.owner.view.display_style = "Studio"
        self.bar.sync()
        studio = self.bar.buttons["studio"]
        render = self.bar.buttons["render_studio"]
        self.assertEqual(render.accessibleName(), "Ray Traced Studio")
        self.assertEqual(render.icon().cacheKey(), icon("render_studio").cacheKey())
        self.assertEqual(choices(self.bar.style_menu)["render_studio"].icon().cacheKey(),
                         render.icon().cacheKey())
        for light in (False, True):
            for size in (16, 19, 32, 38):
                pix = icon("render_studio", light).pixmap(size, size)
                self.assertFalse(pix.isNull())
                self.assertNotEqual(pix.toImage(), studio.icon().pixmap(size, size).toImage())
        self.assertIn("interactive", studio.toolTip())
        self.assertIn("separate window", render.toolTip())
        self.assertLess(studio.x(), render.x())
        self.assertLess(render.x(), self.bar.buttons["materials"].x())
        self.assertFalse(render.isCheckable())
        self.assertNotIn("render_studio", self.bar.style_actions)
        self.assertFalse(choices(self.bar.style_menu)["render_studio"].isCheckable())
        QTest.mouseClick(render, Qt.LeftButton)
        self.assertEqual(self.owner.calls, ["render_studio"])
        self.assertTrue(studio.isChecked())
        self.assertTrue(self.bar.style_actions["studio"].isChecked())
        self.resize(280)
        self.click_menu(self.bar.more, self.bar.overflow_menu, lambda m: choices(m)["render_studio"])
        self.assertEqual(self.owner.calls, ["render_studio", "render_studio"])
        self.assertTrue(studio.isChecked())

    def test_orientation_reuses_owner_menu(self):
        b = self.bar.buttons["standard"]
        self.click_menu(b, b.menu(), lambda menu: menu.actions()[0])
        self.assertEqual(self.owner.calls, ["test_top"])
        self.assertEqual(self.owner.menu_requests, ["standard"])

    def test_narrow_and_restored_layout(self):
        for width in (420, 320, 180, 60, 420, 800):
            self.resize(width)
            visible = {key for key,b in self.bar.buttons.items() if b.isVisible()}
            more = choices(self.bar.overflow_menu)
            self.assertEqual(set(more), self.bar.buttons.keys() - visible)
            self.assertEqual(self.bar.more.isVisible(), bool(more))
            buttons = [b for b in (*self.bar.buttons.values(), self.bar.more) if b.isVisible()]
            for idx, button in enumerate(buttons):
                self.assertTrue(self.bar.rect().contains(button.geometry()))
                for other in buttons[:idx]:
                    self.assertFalse(other.geometry().intersects(button.geometry()))
            if width == 420:
                primary = ("full_screen fit zoom_view window_zoom rotate_view pan_view standard "
                           "visibility studio render_studio materials lighting appearance")
                self.assertFalse(set(primary.split()) - visible)
                self.click_menu(self.bar.more, self.bar.overflow_menu, lambda m: choices(m)["capture_scene"])
                self.assertEqual(self.owner.calls.pop(), "capture_scene")
            if "visibility" in more:
                self.assertIn(self.bar.style_menu, [a.menu() for a in self.bar.overflow_menu.actions()])
            if "orthographic" in more:
                self.assertTrue(more["orthographic"].isChecked())
        self.click_menu(self.bar.buttons["visibility"], self.bar.style_menu, lambda m: choices(m)["studio"])
        self.assertEqual(self.owner.calls, ["studio"])

    def test_keyboard_and_field_focus(self):
        field = QLineEdit(self.strip)
        field.setGeometry(0, 0, 1, 1)
        field.show()
        field.setFocus()
        self.app.processEvents()
        self.assertTrue(field.hasFocus())
        QTest.mouseClick(self.bar.buttons["fit"], Qt.LeftButton)
        self.assertTrue(field.hasFocus())
        self.bar.buttons["full_screen"].setFocus()
        QTest.keyClick(self.bar.buttons["full_screen"], Qt.Key_Space)
        self.assertEqual(self.owner.calls, ["fit", "full_screen"])

    def test_sampler_and_command_gallery_stay_separate(self):
        rows = gallery_data()
        ids = {r["id"] for r in rows}
        self.assertEqual(ids, set(self.bar.buttons) | set(self.bar.style_actions) | {"view_more"})
        self.assertEqual(len(rows), len(ids))
        for field in ("svg", "svg_light"):
            self.assertEqual(len({r[field] for r in rows}), len(ids))
            self.assertTrue(all("<path" in r[field] for r in rows))
        commands = {r["id"] for r in command_gallery()}
        self.assertIn("render_studio", commands)
        self.assertFalse(commands.intersection(("studio", "full_screen", "zoom_view", "pan_view",
                                                "rotate_view", "window_zoom", "view_more")))
        for size in (16, 19, 38):
            images = []
            for key, button in self.bar.buttons.items():
                current = button.icon().pixmap(size, size).toImage()
                self.assertFalse(current.isNull(), key)
                data = bytes(current.constBits())
                self.assertTrue(any(data), key)
                self.assertNotIn(data, images, key)
                images.append(data)

    def test_strip_render(self):
        for width, style in ((640, "Shaded with Edges"), (420, "Studio"), (280, "Wireframe")):
            self.resize(width)
            self.owner.view.display_style = style
            self.owner.navigation.tool = "pan" if width == 420 else ""
            self.bar.sync()
            image = self.bar.grab()
            # 29 logical pixels at 150% occupy 44 whole image pixels.
            self.assertEqual(self.bar.height(), 29)
            self.assertEqual(image.height(), int(29 * image.devicePixelRatio() + .5))
            if os.getenv("GPT_NX_U3_TOOLBAR_SAMPLE") == "1":
                target = Path(".runtime/ux-20261225")
                target.mkdir(exist_ok=True, parents=True)
                self.assertTrue(image.save(str(target / f"u3-view-{width}.png")))
