"""Compact view controls. Command state and view operations belong to Window."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QMenu, QSizePolicy, QToolButton, QWidget

from ui.style import _render_icon, icon
from ui.tool_icons import svg_for


# Reading order is independent of which commands move to overflow first.
_GROUPS = (
    ("full_screen",),
    ("fit", "window_zoom", "zoom_view", "rotate_view", "pan_view"),
    ("standard", "snap_view", "prior_view", "reset_view"),
    ("perspective", "orthographic", "clip_section", "clip_off"),
    ("visibility", "studio", "render_studio", "materials", "appearance", "lighting"),
    ("named_views", "capture_scene"),
)
_PRIORITY = (
    "full_screen", "fit", "zoom_view", "rotate_view", "pan_view", "standard",
    "visibility", "window_zoom", "studio", "render_studio", "materials", "lighting", "appearance",
    "snap_view", "prior_view", "reset_view", "perspective", "orthographic",
    "clip_section", "clip_off", "named_views", "capture_scene",
)
_TOOLS = {"rotate_view": "rotate", "pan_view": "pan", "zoom_view": "zoom", "window_zoom": "window_zoom"}
_STYLES = ("Shaded with Edges", "Shaded", "Wireframe", "studio")
_NAMES = {
    "full_screen": "Full Screen",
    "fit": "Fit",
    "zoom_view": "Zoom",
    "window_zoom": "Zoom Window",
    "rotate_view": "Rotate View",
    "pan_view": "Pan",
    "standard": "Standard Views",
    "snap_view": "Orient View",
    "prior_view": "Previous View",
    "reset_view": "Reset Orientation",
    "visibility": "Display Style and Visibility",
    "perspective": "Perspective",
    "orthographic": "Orthographic",
    "clip_section": "Clip Section",
    "clip_off": "Remove Clip",
    "lighting": "Material and Lighting",
    "materials": "Assign Material",
    "appearance": "Appearance and Color",
    "named_views": "Named Views",
    "capture_scene": "Capture Scene",
    "studio": "Studio",
    "render_studio": "Ray Traced Studio",
    "view_more": "More View Commands",
    **{key: key for key in _STYLES[:-1]},
}
_HINTS = {
    "fit": "Fit all displayed geometry or fit the selection.",
    "zoom_view": "Drag in the view to change magnification.",
    "window_zoom": "Drag a rectangle around the area to enlarge.",
    "rotate_view": "Drag in the view to rotate the model.",
    "pan_view": "Drag to move the view.",
    "standard": "Choose an orientation.",
    "snap_view": "Orient to the selection (F8).",
    "reset_view": "Restore trimetric orientation (Ctrl+F8).",
    "materials": "Assign a physical material to the part.",
    "appearance": "Change the saved part color.",
    "lighting": "Adjust the displayed finish and light direction.",
    "studio": "Use interactive Studio shading in the current view.",
    "render_studio": "Open a separate window to render the scene with ray tracing.",
}

_QSS = """
QWidget#viewToolbar { background:#fafbfc; }
QWidget#viewToolbar QFrame#viewDivider { background:#cbd4d9; border:0; }
QWidget#viewToolbar QToolButton {
    color:#17394e; padding:0; margin:0; border:1px solid transparent;
    border-radius:2px; background:transparent;
}
QWidget#viewToolbar QToolButton:hover { background:#e2f1f7; border-color:#98bdcf; }
QWidget#viewToolbar QToolButton:checked { background:#c6e7f4; border-color:#4486a6; }
QWidget#viewToolbar QToolButton:pressed { background:#b6daed; border-color:#4384a1; }
QWidget#viewToolbar QToolButton:focus { border-color:#00678d; }
QWidget#viewToolbar QToolButton[split="true"] { padding-right:10px; }
QWidget#viewToolbar QToolButton::menu-button {
    width:10px; border:0; subcontrol-origin:padding; subcontrol-position:right center;
}
QWidget#viewToolbar QToolButton::menu-button:hover { background:#c5e1ed; }
QWidget#viewToolbar QToolButton::menu-indicator { image:none; }
"""


def _icon(key):
    # Use the same cached physical pixel grids as ribbon actions. The extra
    # view operations have no entry in the ribbon inventory.
    return QIcon(_render_icon(key, False))


def gallery_data():
    """Toolbar samples in reading order, including the individual display modes."""
    keys = [key for group in _GROUPS for key in group] + list(_STYLES[:-1]) + ["view_more"]
    return [dict(id=key, name=_NAMES[key], family="View toolbar", svg=svg_for(key),
                 svg_light=svg_for(key, True)) for key in keys]


class ViewToolbar(QWidget):
    """A single 29-pixel strip with native split buttons and keyboard menus."""

    def __init__(self, window):
        super().__init__(window if isinstance(window, QWidget) else None)
        self.owner = window
        self._night = False
        self.setObjectName("viewToolbar")
        self.setAccessibleName("View controls")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setFixedHeight(29)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setStyleSheet(_QSS)
        self.buttons = {key: self._button(key) for group in _GROUPS for key in group}
        self._dividers = [QFrame(self) for _ in _GROUPS[:-1]]
        for divider in self._dividers:
            divider.setObjectName("viewDivider")
        if callable(getattr(window, "view_menu", None)):
            menu = self._split("standard")
            menu.aboutToShow.connect(lambda: window.view_menu(menu, "standard"))
        self.fit_menu = self._split("fit")
        self.fit_menu.setTitle("Fit")
        self.fit_menu.setIcon(_icon("fit"))
        self.fit_all = self.fit_menu.addAction(_icon("fit"),"Fit All Views",lambda:self._dispatch("fit"))
        self.fit_selected = self.fit_menu.addAction(
            _icon("fit_selection"),"Fit View to Selection",lambda:self._dispatch("fit_selection"))
        self.fit_menu.aboutToShow.connect(self.selection_options)
        if hasattr(window,"navigation"):
            self.rotate_menu = self._split("rotate_view")
            self.rotate_menu.setTitle("Rotation Reference")
            self.rotate_menu.setIcon(_icon("rotate_view"))
            self.rotate_menu.aboutToShow.connect(self.rotation_options)
        self.style_menu = self._split("visibility")
        self.style_menu.setTitle("Display Styles")
        self.style_menu.setIcon(_icon("visibility"))
        self.style_actions = {k: self._action(self.style_menu, k) for k in _STYLES}
        if isinstance(getattr(window,"view",None), QWidget):
            from ui.viewport.see_thru import add_menu
            self.see_thru = add_menu(window, self.style_menu)
        self.style_menu.addSeparator()
        for key in ("render_studio", "materials", "appearance", "lighting"):
            self._action(self.style_menu, key)
        self.style_menu.addSeparator()
        self.show_hide = self.style_menu.addMenu(_icon("show_hide"),"Show and Hide")
        self.visibility_actions = {}
        for key,title in (("show_hide","Show and Hide"), ("one_pick_hide","Immediate Hide"),
                          ("hide_selected","Hide Selected"), ("show_selected","Show Selected"),
                          ("show_all","Show All")):
            self.visibility_actions[key] = self.show_hide.addAction(
                _icon(key),title,lambda checked=False,key=key:self._dispatch(key))
        self.show_hide.aboutToShow.connect(self.selection_options)
        self.style_menu.aboutToShow.connect(self.sync)

        self.more = self._button("view_more")
        self.overflow_menu = QMenu(self.more)
        self.more.setMenu(self.overflow_menu)
        self.more.setPopupMode(QToolButton.InstantPopup)
        self.overflow_menu.aboutToShow.connect(self.sync)
        self._overflow = {}
        self._arrange()
        self.sync()

    def theme(self, dark):
        if self._night == dark:
            return
        self._night = dark
        for k,button in (*self.buttons.items(),("view_more",self.more)):
            button.setIcon(QIcon(_render_icon(k,dark)))
        for key, item in (*self.visibility_actions.items(), ("fit", self.fit_all),
                          ("fit", self.fit_menu), ("fit_selection", self.fit_selected),
                          ("show_hide", self.show_hide), ("visibility", self.style_menu)):
            item.setIcon(icon(key, dark))
        if hasattr(self, "rotate_menu"):
            self.rotate_menu.setIcon(icon("rotate_view", dark))
        if hasattr(self, "see_thru"):
            from ui.viewport.see_thru import menu_theme
            menu_theme(self.owner, self.see_thru, dark)
        for menu in (self.style_menu,self.overflow_menu):
            for item in menu.actions():
                k=item.data()
                if k in _NAMES:
                    item.setIcon(QIcon(_render_icon(k,dark)))

    def rotation_options(self):
        self.rotate_menu.clear()
        self.owner.navigation.rotation.menu(self.rotate_menu)
        locked=self.rotate_menu.addAction(icon("lock_rotations",self._night),"Lock Rotations",
                                          self.owner.navigation.toggle_rotation_lock)
        locked.setCheckable(True)
        locked.setChecked(self.owner.navigation.lock_rotations)

    def selection_options(self):
        selected = bool(getattr(self.owner.view,"selected",""))
        active = getattr(self.owner,"editor",None)
        self.fit_selected.setEnabled(selected)
        for key,action in self.visibility_actions.items():
            if key=="one_pick_hide":
                action.setCheckable(True)
                action.setChecked(self.owner.navigation.tool=="hide")
            if key!="show_hide":
                action.setEnabled(not active and (selected or key in ("one_pick_hide","show_all")))

    def _button(self, key):
        button = QToolButton(self)
        button.setObjectName("view_" + key)
        button.setProperty("command", key)
        button.setAccessibleName(_NAMES[key])
        button.setText(_NAMES[key])
        button.setToolTip((_NAMES[key] + "\n" + _HINTS.get(key, "")).rstrip())
        button.setToolButtonStyle(Qt.ToolButtonIconOnly)
        button.setIcon(_icon(key))
        button.setIconSize(QSize(19, 19))
        button.setFocusPolicy(Qt.TabFocus)
        button.setFixedSize(25, 26)
        if key != "view_more":
            button.clicked.connect(lambda checked=False: self._dispatch(key))
        return button

    def _split(self, key):
        button = self.buttons[key]
        button.setFixedWidth(35)
        button.setProperty("split", True)
        button.setPopupMode(QToolButton.MenuButtonPopup)
        menu = QMenu(button)
        button.setMenu(menu)
        return menu

    def _action(self, menu, key):
        action = menu.addAction(QIcon(_render_icon(key,self._night)), _NAMES[key])
        action.setData(key)
        action.setToolTip(_HINTS.get(key, _NAMES[key]))
        action.triggered.connect(lambda checked=False: self._dispatch(key))
        return action

    def _dispatch(self, key):
        try:
            self.owner.command(key)
        finally:
            self.sync()

    def sync(self):
        """Read owner state only, including commands declined by the current editor."""
        view = getattr(self.owner, "view", None)
        navigation = getattr(self.owner, "navigation", None)
        tool = getattr(navigation, "tool", "")
        style = getattr(view, "display_style", "")
        if str(style).lower() == "studio" or getattr(view, "studio", False):
            style = "studio"
        perspective = getattr(view, "perspective", None)
        states = {
            "full_screen": bool(getattr(self.owner, "full_screen", False)),
            "perspective": perspective is True,
            "orthographic": perspective is False,
            "clip_section": bool(getattr(view, "clip", None)),
            **{key: tool == mode for key, mode in _TOOLS.items()},
            **{key: style == key for key in _STYLES},
        }
        for key, checked in states.items():
            for item in (self.buttons.get(key), self._overflow.get(key), self.style_actions.get(key)):
                if item is not None:
                    item.setCheckable(True)
                    item.setChecked(checked)
        name = _NAMES[style] if style in _STYLES else ""
        button = self.buttons["visibility"]
        # Keep the eye recognizable beside the orientation cube and Studio
        # sphere. The checked menu item and accessible text report the mode.
        button.setToolTip("\n".join(filter(None, (_NAMES["visibility"], name))))
        button.setAccessibleDescription(name)

    def sizeHint(self):
        return QSize(sum(b.width() for b in self.buttons.values()) + 6 * (len(_GROUPS)-1) + 4, 29)

    def minimumSizeHint(self):
        return QSize(30, 29)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self):
        available = self.width() - 4
        visible = set(self.buttons)
        if available < self.sizeHint().width() - 4:
            available -= self.more.width()
            visible.clear()
            for key in _PRIORITY:
                width = self.buttons[key].width()
                if visible and not any(key in group and visible.intersection(group) for group in _GROUPS):
                    width += 6
                if available < width:
                    break
                available -= width
                visible.add(key)
        x, separators = 2, 0
        for group in _GROUPS:
            if x > 2 and visible.intersection(group):
                divider = self._dividers[separators]
                divider.setGeometry(x + 2, 5, 1, 19)
                divider.show()
                separators += 1
                x += 6
            for key in group:
                b = self.buttons[key]
                b.setVisible(key in visible)
                if key in visible:
                    b.move(x, 1)
                    x += b.width()
        for divider in self._dividers[separators:]:
            divider.hide()
        hidden = self.buttons.keys() - visible
        self.more.setVisible(bool(hidden))
        self.more.move(x, 1)
        if hidden != self._overflow.keys():
            self.overflow_menu.clear()
            self._overflow.clear()
            for group in _GROUPS:
                if self._overflow and hidden.intersection(group):
                    self.overflow_menu.addSeparator()
                for key in group:
                    if key in hidden:
                        self._overflow[key] = self._action(self.overflow_menu, key)
                        if key == "visibility":
                            self.overflow_menu.addMenu(self.style_menu)
                        elif key == "fit":
                            self.overflow_menu.addMenu(self.fit_menu)
                        elif key == "rotate_view" and hasattr(self,"rotate_menu"):
                            self.overflow_menu.addMenu(self.rotate_menu)
            self.sync()
