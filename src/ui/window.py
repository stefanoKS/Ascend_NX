"""Shared workspace. Session state is independent of the ribbon page."""

import json
import os
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontDatabase, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QLayout,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.features import TITLES, reference_type
from core.frames import ABS, SUBTYPES
from core.model import Document
from core.product import NAME
from core.options import MODES, WCS_MODES
from core.units import UNITS

from .editor import Editor, combo, label, vector_text
from .command_window import CommandWindowHost
from .branding import app_icon
from .style import STYLE, icon
from .shell.workspace_skin import CHROME
from .view import VIEWS, View
from . import catalog
from .workspace import Workspace
from core.design import work_datums
from dataclasses import replace
from sketching.geometry import ELEMENTS

NAMES = {
    "recent_history":"History", "command_help":"Command Help", "show_hide":"Show and Hide",
    **TITLES,
    "wcs": "Move WCS",
    "reset": "Reset WCS",
    "align": "Align WCS",
    "convert": "Coordinates",
    "measure": "Measure",
    "expressions": "Expressions",
    "fit": "Fit",
    "standard": "Views",
    "orient": "Orient",
    "visibility": "Display",
    "edit": "Edit",
    "translate": "Move datum",
    "rotate": "Rotate datum",
    "resize": "Resize plane",
    "offsetplane": "Offset plane",
    "angled": "At angle",
    "grid": "Datum grid",
    "savewcs": "Save WCS",
    "new": "New part",
    "open": "Open",
    "save": "Save",
    "saveas": "Save As",
    "undo": "Undo",
    "redo": "Redo",
    "customize":"Customize Favorites",
    "favorites":"Favorites",
}
ALIASES = {
    "coordinate system": "csys",
    "datum coordinate system": "csys",
    "csys": "csys",
    "point": "point",
    "axis": "axis",
    "plane": "plane",
    "wcs": "wcs",
    "working coordinates": "wcs",
    "mirror point": "point",
    "parameters": "expressions",
    "distance": "measure",
    "angle": "angled",
    "rotate plane": "angled",
    "datum plane at distance": "offsetplane",
    "offset datum": "offsetplane",
    "rotate wcs": "wcs/rotate",
    "dynamic csys": "csys/offset",
    "automatic csys": "csys/offset",
    "dynamic wcs": "wcs/move",
    "wcs dynamics": "wcs/move",
    "units": "expressions",
}
NAMES.update(catalog.NAMES)
NAMES["show_component_constraints"]="Show Constraints of Component"
NAMES["assembly_align"]="Align"
ALIASES.update(catalog.ALIASES)
NAMES.update({k:k.replace("_"," ").capitalize() for k in ELEMENTS})
NAMES.update(finish_sketch="Finish Sketch",cancel_sketch="Cancel Sketch")
SKETCH_OPTIONS={"rapid_dimension":"Rapid Dimension","sketch_navigator":"Sketch Navigator","sketch_axes":"Sketch Axes"}
SKETCH_OPTIONS.update(sketch_profile="Profile",quick_trim="Quick Trim",quick_extend="Quick Extend")
SKETCH_OPTIONS.update(sketch_constraints="Constraints",sketch_grid="Sketch Grid")
NAMES.update(SKETCH_OPTIONS)
COMMAND_BY_TITLE = {title:key for key,title in NAMES.items()}
TABS={name:list(groups) for name,groups in catalog.TABS.items()}
TABS["Assembly"][0]+=" assembly_align show_component_constraints"
TABS["Sketch"]=["line rectangle circle arc slot polyline spline"," ".join(key for key in ("sketch_point","sketch_ellipse","polygon","pole_spline","sketch_conic") if key in ELEMENTS),"finish_sketch cancel_sketch","fit standard"]
TABS["Curve"].insert(3,"line rectangle circle arc slot polyline spline")
TABS["Sketch"].insert(2," ".join(SKETCH_OPTIONS))
HUMAN = {
    "O": "Origin",
    "X": "X axis",
    "Y": "Y axis",
    "Z": "Z axis",
    "XY": "XY plane",
    "YZ": "YZ plane",
    "ZX": "ZX plane",
}


def bar(name, margins=(8, 4, 8, 4)):
    w = QFrame()
    w.setObjectName(name)
    layout = QHBoxLayout(w)
    layout.setContentsMargins(*margins)
    layout.setSpacing(5)
    return w, layout


def menu_item(menu, title, fn, *, art=None, dark=False):
    act = menu.addAction(title)
    if title in COMMAND_BY_TITLE:
        key = COMMAND_BY_TITLE[title]
        act.setData(key)
    glyph = art or COMMAND_BY_TITLE.get(title)
    if glyph:
        act.setIcon(icon(glyph, dark))
        act.setProperty("artKey", glyph)
    act.triggered.connect(lambda: fn())
    return act


def tool(title, name=None, light=False):
    b = QToolButton()
    if name:
        b.setIcon(icon(name, light))
        b.setIconSize(QSize(19, 19) if light else QSize(27, 27))
        if not light:
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    b.setText(title)
    b.setToolTip(title)
    return b


def dropdown(b, menu):
    b.setMenu(menu)
    b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)


class WorkTarget(QLabel):
    def paintEvent(self,event):
        if self.fontMetrics().horizontalAdvance(self.text()) <= self.width():
            return super().paintEvent(event)
        text = self.fontMetrics().elidedText(self.text(),Qt.ElideRight,self.width())
        p = QPainter(self)
        p.setPen(self.palette().windowText().color())
        p.drawText(self.rect(), self.alignment(), text)
        p.end()


class CommandFinder(QLineEdit):
    def event(self, event):
        # The active top-level widget can still be the floating command. Return
        # addressed to the finder must never confirm a different editor.
        if event.type() == QEvent.Type.ShortcutOverride and not event.modifiers() and event.key() in (
            Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape
        ):
            event.accept()
            return True
        if event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self.clear()
            self.window().view.setFocus()
            return True
        return super().event(event)


class Window(Workspace,QMainWindow):
    def __init__(self, doc=None):
        super().__init__()
        if not QFontDatabase.families() and "WINDIR" in os.environ:
            # The offscreen platform can start without a system font database.
            for font in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf", "seguisym.ttf"):
                QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font))
        self.doc = doc or Document()
        self.editor = None
        self.full_screen = False
        self.studio = None
        self.setStyleSheet(STYLE + CHROME)
        self.setWindowIcon(app_icon())
        available = self.screen().availableGeometry()
        self.resize(min(1420, available.width() - 24), min(890, available.height() - 60))
        self.setMinimumSize(810, 560)
        self.items = {}
        shell = QWidget()
        shell.setObjectName("shell")
        self.setCentralWidget(shell)
        layout = QVBoxLayout(shell)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        top, h = bar("top", (8, 2, 9, 2))
        h.setSpacing(2)
        mark = QLabel()
        mark.setPixmap(self.windowIcon().pixmap(QSize(23,23),self.devicePixelRatioF()))
        mark.setAccessibleName(NAME)
        h.addWidget(mark)
        brand = QLabel(NAME)
        brand.setObjectName("brand")
        h.addWidget(brand)
        self.file_button = file_button = tool("File")
        menu = QMenu(file_button)
        for key in ("new","new_assembly","open","save","saveas","guide","four_bar","linear_stage","ur10e","index_set","import_step","export_step","package_project","import_package","project_revisions","import_glb","export_glb"):
            menu_item(menu, NAMES[key], lambda k=key: self.command(k))
        menu.addSeparator()
        for action,caption in (("import_","Import other formats"),("export_","Export other formats")):
            sub=menu.addMenu(icon(action+"step"), caption)
            sub.menuAction().setProperty("artKey", action+"step")
            for key,title in catalog.NEUTRAL_COMMANDS.items():
                if key.startswith(action):
                    menu_item(sub,title,lambda k=key:self.command(k))
        menu.addSeparator()
        menu_item(menu, "Open recovery copy", self.recover, art="recover_copy")
        dropdown(file_button, menu)
        self.quick = {}
        for k in ("new", "open", "save", "undo", "redo"):
            b = tool(NAMES[k], k, True)
            b.clicked.connect(lambda _, k=k: self.command(k))
            h.addWidget(b)
            self.quick[k] = b
        self.favorites_button=tool("Favorites","favorites",True)
        self.favorites_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        h.addWidget(self.favorites_button)
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h.addWidget(self.title, 1)
        self.finder = CommandFinder()
        self.finder.setObjectName("finder")
        self.finder.setPlaceholderText("Find a command     Ctrl+Space")
        self.finder.setAccessibleName("Command Finder")
        self.finder.setToolTip("Find a command (Ctrl+Space or Ctrl+K)")
        self.finder.setClearButtonEnabled(True)
        self.finder.setFixedWidth(239)
        self.lookup = {**{v.lower(): k for k, v in NAMES.items()}, **ALIASES}
        methods = {
            f"{NAMES[k]} / {titles[0]}": k + "/" + mode
            for k, options in {**MODES, "wcs": WCS_MODES}.items()
            for mode, titles in options.items()
        }
        # Include the visible creation labels and keep the earlier edit
        # names as aliases. Inferred is a route, never a saved datum method.
        from .parameters.datum_methods import frame_modes
        for mode, title in frame_modes("plane"):
            methods[f"{NAMES['plane']} / {title}"] = "plane/" + mode
        methods.update({s:s for s in ("Shaded","Wireframe","Shaded with Edges")})
        # Preserve the existing "Extract Face" alias for Extract Geometry.
        # The Surface panel must still be reachable by its full ribbon path.
        methods["Surface / Extract Face"] = "sheet_faces"
        from core.geometry_datums import METHODS as SUPPORT_METHODS
        for kind, options in SUPPORT_METHODS.items():
            for method in options:
                methods[f"{NAMES[kind.removeprefix('geometry_')]} / {method}"] = kind + "/" + method
        from .viewport.see_thru import TOGGLES, STYLES as SEE_THRU_STYLES
        methods.update({caption:"see_thru/"+key for key,caption,_ in TOGGLES})
        methods.update({"See-Thru / "+style:"see_thru/"+style for style in SEE_THRU_STYLES})
        from assembly.solver import KINDS
        for relation in KINDS:
            methods["Assembly Constraints / "+relation]="constraint/"+relation
        methods.update({"Align/Lock":"constraint/Align/Lock","Cylindrical Joint":"constraint/Cylindrical"})
        methods.update({"Full Screen":"full_screen", "Rotate View":"rotate_view",
                        "Fit View to Selection":"fit_selection", "Fit Selection":"fit_selection",
                        "Fit All Views":"fit", "Fit All":"fit",
                        "Immediate Hide":"one_pick_hide", "Hide Selected":"hide_selected",
                        "Show Selected":"show_selected", "Show All":"show_all",
                        "Set Rotation Reference":"set_rotation_reference","Set Rotation Axis":"set_rotation_axis",
                        "Clear Rotation Reference":"clear_rotation_reference",
                        "Zoom Window":"window_zoom", "Pan":"pan_view", "Zoom":"zoom_view",
                        "Studio":"studio", "Render Studio":"studio", "Render":"render_studio",
                        "Ray Tracing":"render_studio",
                        "Part Navigator":"navigator_part","Assembly Navigator":"navigator_assembly",
                        "Constraint Navigator":"navigator_constraints"})
        from .viewport.gestures import COMMANDS, Gestures
        methods.update(COMMANDS)
        self.lookup.update({name.lower(): route for name, route in methods.items()})
        from .shell import discovery
        discovery.attach(self, NAMES, ALIASES, methods, TABS)
        layout.addWidget(top)
        tabline, tabs = bar("tabline", (0, 0, 4, 0))
        # Reserve the taller Japanese font metrics in both languages. A change
        # in viewport height would otherwise reapply Fit during a preview.
        tabline.setMinimumHeight(33)
        tabs.setSpacing(0)
        tabs.addWidget(file_button)
        from .shell.appearance import WorkTabs
        self.tabs = WorkTabs()
        self.tabs.setObjectName("workTabs")
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setDrawBase(False)
        for name in TABS:
            if name!="Sketch":
                self.tabs.addTab(name)
        tabs.addWidget(self.tabs, 1)
        tabs.addWidget(self.finder)
        self.full_button = tool("")
        self.full_button.setAccessibleName("Full Screen")
        self.full_button.setToolTip("Full Screen (Alt+Enter)")
        self.full_button.setCheckable(True)
        self.full_button.clicked.connect(lambda: self.command("full_screen"))
        tabs.addWidget(self.full_button)
        self.minimize_ribbon = tool("")
        self.minimize_ribbon.setAccessibleName("Minimize or show ribbon")
        self.minimize_ribbon.clicked.connect(lambda: self.ribbon_options.toggle())
        tabs.addWidget(self.minimize_ribbon)
        layout.addWidget(tabline)
        self.ribbon = QFrame()
        self.ribbon.setObjectName("ribbon")
        self.ribbon.setFixedHeight(94)
        self.tools = QHBoxLayout(self.ribbon)
        self.tools.setSizeConstraint(QLayout.SetNoConstraint)
        self.tools.setContentsMargins(6, 2, 26, 2)
        self.tools.setSpacing(0)
        from .shell.ribbon_options import RibbonOptions
        self.ribbon_options = RibbonOptions(self, TABS, NAMES, file_button)
        self.ribbon.installEventFilter(self)
        self.tabs.currentChanged.connect(self.render_tab)
        layout.addWidget(self.ribbon)
        self.render_tab()
        stripe, h = bar("stripe", (5, 3, 10, 3))
        stripe.setMinimumHeight(33)
        self.selection_bar = h
        self.menu_button = tool("☰  Menu  ▾")
        self.menu_button.setAccessibleName("Menu")
        commands = QMenu(self.menu_button)
        commands.aboutToShow.connect(lambda: discovery.menu_contents(commands, self, NAMES, TABS))
        dropdown(self.menu_button, commands)
        h.addWidget(self.menu_button)
        self.work = WorkTarget()
        self.prompt = QLabel("Select a reference")
        self.filter = combo(
            [
                ("all", "No Selection Filter"),
                ("body", "Bodies"),
                ("solid", "Solid Bodies"),
                ("sheet", "Sheet Bodies"),
                ("feature", "Features"),
                ("component","Components"),
                ("face","Faces"),
                ("edge","Edges"),
                ("curve","Curves"),
                ("csys", "Coordinate frames"),
                ("point", "Points"),
                ("direction", "Directions"),
                ("axis", "Axes"),
                ("plane", "Planes"),
                ("annotation","3D annotations"),
            ]
        )
        self.filter.setFixedWidth(159)
        self.filter.setAccessibleName("Type Filter")
        self.filter.currentIndexChanged.connect(self.update_filter)
        h.addWidget(self.filter)
        self.work.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.work.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(self.work, 1)
        layout.addWidget(stripe)
        stage, self.body = bar("stage", (0, 0, 0, 0))
        self.body.setSpacing(0)
        layout.addWidget(stage, 1)
        nav = QFrame()
        nav.setObjectName("nav")
        left = QVBoxLayout(nav)
        left.setContentsMargins(4, 4, 4, 6)
        left.setSpacing(3)
        from .shell.navigator_options import NavigatorPreferences
        self.nav_settings = NavigatorPreferences(self)
        self.init_design()
        left.addWidget(label("Part Navigator", "heading"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setIndentation(15)
        self.tree.setIconSize(QSize(17, 17))
        self.tree.setMouseTracking(True)
        self.tree.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.tree_context)
        self.tree.currentItemChanged.connect(self.tree_current)
        self.tree.itemEntered.connect(lambda i, _: self.view.set_hover(i.data(0, Qt.UserRole) or ""))
        left.addWidget(self.tree, 1)
        from .shell.part_navigator import PartNavigator
        self.part_nav = PartNavigator(self)
        left.addWidget(self.part_nav)
        left.addWidget(label("COORDINATE READOUT"))
        self.report = combo([("ABS", "Absolute")])
        self.report.currentIndexChanged.connect(self.inspect)
        left.addWidget(self.report)
        self.info = label("", "feedback")
        left.addWidget(self.info)
        self.view = View()
        from .selection.picking import SelectionControls
        self.selection = SelectionControls(self)
        from .selection.filtering import FilterPanel, Resources
        self.filters = FilterPanel(self, NAMES)
        self.resources = Resources(self, nav, self.filters)
        self.body.addWidget(self.resources)
        self.body.addWidget(self.resources.stack)
        self.view_frame = QFrame()
        self.view_layout = QVBoxLayout(self.view_frame)
        self.view_layout.setContentsMargins(0,0,0,0)
        self.view_layout.setSpacing(0)
        self.view_layout.addWidget(self.view, 1)
        self.body.addWidget(self.view_frame, 1)
        self.filter_toggle = tool("Filters…")
        self.filter_toggle.setAccessibleName("Selection Filters")
        self.filter_toggle.setToolTip("Selection Filters · Types, Layers, Display Attributes and Scope")
        self.filter_toggle.clicked.connect(lambda: self.resources.show_page("selection"))
        self.selection_bar.insertWidget(3, self.filter_toggle)
        self._opening = None
        self._opening_types = None
        self.command_host = CommandWindowHost(self, on_cancel=self.cancel)
        from .selection.intent_bar import IntentBar
        self.intent = IntentBar(self)
        from .selection.active_selection import ActiveSelection
        self.active_selection = ActiveSelection(self)
        self.view.picked.connect(self.pick)
        self.view.activated.connect(self.activation)
        self.view.options.connect(lambda pos:self.context(pos,at_pointer=True))
        self.view.resized.connect(lambda *dims: self.editor and self.editor.resize_patch(*dims))
        self.view.adjusted.connect(lambda n: self.editor and self.editor.adjust(n))
        self.view.confirm.connect(self.confirm)
        self.view.hovered.connect(self.hovered)
        status, h = bar("status", (10, 3, 10, 3))
        status.setMinimumHeight(25)
        layout.addWidget(status)
        self.prompt.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.prompt.setObjectName("cue")
        h.addWidget(self.prompt, 5)
        self.detail_level=QLabel()
        self.detail_level.setStyleSheet("color: #994209; font-weight: 600")
        h.addWidget(self.detail_level)
        self.hint = QLabel()
        self.hint.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.hint.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(self.hint, 4)
        status.setToolTip("Drag middle button to orbit · Shift + middle to pan · Wheel to zoom · F to fit")
        self.shortcuts = []
        help_key = QShortcut(QKeySequence("F1"),self)
        help_key.activated.connect(self.resources.help_for)
        self.shortcuts.append(help_key)
        for seq, k in {
            "F2":"rename","Ctrl+G":"group","Ctrl+E":"extrude",
            "Ctrl+Z": "undo",
            "Ctrl+Y": "redo",
            "Ctrl+Shift+Z": "redo",
            "Ctrl+O": "open",
            "Ctrl+S": "save",
            "Ctrl+Shift+S": "saveas",
            "Ctrl+N": "new",
            "F": "fit",
            "F8": "snap_view","Shift+F8":"sketch_view","Ctrl+F8":"reset_view",
            "Ctrl+K": "search",
            "Ctrl+Space": "search",
            "Ctrl+F1": "minimize_ribbon",
            "Alt+Return": "full_screen",
            "Alt+Enter": "full_screen",
            "F3": "toggle_dialog",
            "Ctrl+F3": "recover_dialog",
            "Esc": "cancel",
            "Return": "confirm",
            "Enter": "confirm",
        }.items():
            s = QShortcut(QKeySequence(seq), self)
            s.activated.connect(lambda k=k: self.command(k))
            self.shortcuts.append(s)
        from .shell.favorites import QuickCommands
        self.favorites=QuickCommands(self,self.favorites_button,NAMES,set(ELEMENTS)|set(SKETCH_OPTIONS)|{"finish_sketch","cancel_sketch","favorites","customize"})
        from .viewport.navigation import Navigation
        self.navigation=Navigation(self,NAMES)
        from .shell.view_toolbar import ViewToolbar
        from .shell.full_view import FullView
        self.view_toolbar = ViewToolbar(self)
        self.view_layout.insertWidget(0, self.view_toolbar)
        self.gestures = Gestures(self)
        from .style import _render_icon
        self.full_button.setIcon(_render_icon("full_screen", True))
        self.full_view = FullView(self, layout, top, tabline, stripe, status)
        self.view.changed.connect(self.view_toolbar.sync)
        fit_control=QShortcut(QKeySequence("Ctrl+F"),self.view)
        fit_control.setContext(Qt.ShortcutContext.WidgetShortcut)
        fit_control.activated.connect(lambda:self.command("fit"))
        self.shortcuts.append(fit_control)
        self.recovery_timer = QTimer(self)
        self.recovery_timer.timeout.connect(self.backup)
        self.recovery_timer.start(120000)
        from .shell.appearance import Appearance
        self.appearance = Appearance(self, top)
        self.sync()
        QTimer.singleShot(0, self.view.fit)

    def part_name(self):
        return self.doc.path.stem if self.doc.path else self.doc.design["root"]["name"]

    def eventFilter(self, obj, event):
        if obj is self.ribbon and event.type() == QEvent.Type.Resize:
            self.ribbon_options.position()
            self.fit_ribbon()
        return super().eventFilter(obj, event)

    def render_tab(self):
        from .shell.ribbon import render
        self.update_finder_context()
        render(self, TABS, NAMES)

    def update_finder_context(self):
        if not hasattr(self,"lookup") or not hasattr(self,"tabs"):
            return
        sketch = getattr(getattr(self,"editor",None),"kind",None)=="sketch"
        spatial = self.tabs.key(self.tabs.currentIndex())=="Curve" and not sketch
        for title,curve in (("line","curve_line"),("circle","curve_circle"),("arc","curve_arc"),
                            ("spline","studio_spline")):
            self.lookup[title] = curve if spatial else title
        self.lookup["ellipse"] = "sketch_ellipse" if sketch else "ellipse"

    def fit_ribbon(self):
        from .shell.ribbon import resize
        resize(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_ribbon()
        if hasattr(self, "selection"):
            self.selection.fit()

    def view_menu(self, menu, key):
        menu.clear()
        v = self.view
        if key == "standard":
            for name, frame in VIEWS.items():
                menu_item(menu, name, lambda f=frame: self.navigation.orient(f),
                          art="orient/"+name, dark=self.tabs.dark)
            return
        from core.display import STYLES
        for style in STYLES:
            act=menu_item(menu,style,lambda s=style:self.set_style(s),
                          art="studio" if style=="Studio" else style,dark=self.tabs.dark)
            act.setCheckable(True)
            act.setChecked(v.display_style==style)
        from .viewport.see_thru import add_menu
        add_menu(self, menu)
        menu.addSeparator()
        for name in ("perspective","orthographic","clip_section","clip_off"):
            act=menu_item(menu,NAMES[name],lambda key=name:self.command(key),dark=self.tabs.dark)
            if name in ("perspective","orthographic"):
                act.setCheckable(True)
                act.setChecked(v.perspective==(name=="perspective"))
        menu.addSeparator()
        act=menu_item(menu,"Datums with bodies",self.toggle_supports,art="display/supports",dark=self.tabs.dark)
        act.setCheckable(True)
        act.setChecked(v.show_supports)
        for key in v.flags:
            act = menu_item(
                menu, "WCS" if key == "wcs" else key.capitalize(), lambda k=key: self.toggle(k),
                art="wcs" if key=="wcs" else "display/"+key, dark=self.tabs.dark
            )
            act.setCheckable(True)
            act.setChecked(v.flags[key])
        menu.addSeparator()
        menu_item(menu,NAMES["show_hide"],lambda:self.command("show_hide"),dark=self.tabs.dark)
        from .viewport.visibility import selection
        current = selection(self)
        for title,key in (("Immediate Hide","one_pick_hide"),("Hide Selected","hide_selected"),
                          ("Show Selected","show_selected")):
            action = menu_item(menu,title,lambda key=key:self.command(key),art=key,dark=self.tabs.dark)
            action.setEnabled(not self.editor and (key=="one_pick_hide" or bool(current)))
        for title, mode in [
            ("Show / hide", "toggle"),
            ("Isolate", "isolate"),
            ("End isolate", "restore"),
            ("Show all", "all"),
        ]:
            art = {"toggle":"visibility","isolate":"isolate","restore":"end_isolate","all":"show_all"}[mode]
            menu_item(menu, title, lambda mode=mode: self.visibility(mode),art=art,dark=self.tabs.dark)

    def set_style(self,style):
        self.view.display_style=style
        self.view_toolbar.sync()
        self.view.update()

    def toggle_supports(self):
        self.view.show_supports=not self.view.show_supports
        if not self.view.show_supports:
            self.view.shown_datums.clear()
        self.refresh_datum_eyes()
        self.view.update()

    def toggle(self, key):
        self.view.flags[key] = not self.view.flags[key]
        self.refresh_datum_eyes()
        self.view.update()

    def visibility(self, mode, *, targets=None):
        v = self.view
        selected=v.selected.partition(":")[0]
        if "@" in selected and selected.split("@")[0]:
            selected=selected.split("@")[0]
        if mode in ("show","hide","toggle"):
            from .viewport.visibility import change,selection
            change(self,mode,selection(self) if targets is None else targets)
        elif mode == "isolate" and selected:
            v.isolation = selected
        elif mode == "restore":
            v.isolation = None
        elif mode == "all":
            v.isolation = None
            v.hidden.clear()
        for uid, item in self.items.items():
            rec=self.records.get(uid,{})
            muted=rec.get("suppressed") or rec.get("hidden") or not v.visible(uid) or self.doc.work+"@"+uid in v.hidden
            if uid in v.feature_groups and v.feature_groups[uid]:
                muted=muted or all(key in v.hidden or self.doc.work+"@"+key in v.hidden for key in v.feature_groups[uid])
            linked=self.part_nav.links.get(uid,set())-{uid}
            if linked:
                muted=muted or all(self.doc.work+"@"+k in v.hidden for k in linked)
            self.part_nav.muted(uid,muted)
        from PySide6.QtGui import QIcon
        for path,rec in self.assembly_records.items():
            item=self.occ_items[path]
            available=path in self.doc.model.world and path not in self.doc.model.unloaded
            off=rec.get("hidden") or any(path==h or path.startswith(h+"/") for h in v.hidden)
            item.setIcon(1,icon("visibility",self.tabs.dark) if available and not off else QIcon())
            item.setText(1,"–" if available and off else "")
            item.setTextAlignment(1,Qt.AlignCenter)
        self.refresh_scene(getattr(self.editor,"change",None) if self.editor and hasattr(getattr(self.editor,"change",None),"model") else None)
        v.update()

    def options_for(self, kind, exclude=None):
        nodes = self.doc.local_nodes
        return [
            (r, self.title_for(r))
            for r in self.doc.result.frames
            if reference_type(nodes, r) == kind and r.split(".")[0] != exclude
        ]

    def title_for(self, r, *, caption=None):
        if r in self.doc.model.annotations:
            return self.doc.model.annotations[r]["name"]
        from core.topology import display_name
        uid, _, suffix = r.partition(".")
        if "@" in uid or uid in self.doc.model.occurrences:
            path=uid.partition("@")[0]
            if path in self.doc.model.world:
                return self.doc.model.label(path)+("  ·  "+uid.split(":")[-1] if ":" in uid else "")
        owner,_,sub=uid.partition(":")
        title = self.names.get(owner, owner)
        if caption and owner == "ABS":
            title = caption(title)
        if suffix:
            child = HUMAN.get(suffix, display_name(suffix))
            title += "  ·  " + (caption(child) if caption and suffix in HUMAN else child)
        return title + ("  ·  " + sub if sub else "")

    def refresh_csys_captions(self):
        """Only fixed CSYS labels change. Leave the navigator rows and their IDs in place."""
        for uid, item in self.items.items():
            owner, _, suffix = uid.partition(".")
            if uid == "ABS" or suffix in HUMAN:
                title = self.title_for(uid, caption=self.tabs.caption)
                short = suffix in HUMAN and owner not in self.records
                item.setText(0, self.tabs.caption(HUMAN[suffix]) if short else title)
                item.setToolTip(0, title + "\n" + uid)

    def display(self, preview=None):
        v = self.view
        source=preview.result if preview else self.doc.result
        nodes=json.loads(preview.data) if preview else self.doc.nodes
        design=json.loads(preview.design) if preview else self.doc.design
        built=(preview.model if preview else self.doc.model).parts[self.doc.target]
        v.resolve_clip(built.frames)
        v.nodes={**work_datums(design,nodes,self.doc.target),**built.geometry_datums}
        v.result=replace(source,frames={k:f for k,f in built.frames.items() if k.partition(".")[0]=="ABS" or k.partition(".")[0] in v.nodes})
        v.drawing_datums=self.editor is not None and self.editor.kind in (*MODES,"wcs","measure","convert")
        self.refresh_scene(preview)
        v.wcs = self.doc.wcs
        v.highlight = {
            ref.split(".")[0]
            for ref, f in v.result.frames.items()
            if f != self.doc.active.frames.get(ref)
        }
        if not preview:
            v.resize_uid = None
            v.handle = None
            v.triad = None
        if preview and preview.uid:
            v.highlight.add(preview.uid)
        v.update()
        self.inspect()

    def sync(self):
        d, v = self.doc, self.view
        self.maintain_camera()
        nodes = d.local_nodes
        name = self.part_name()
        dirty = "  *" if d.dirty else ""
        self.setWindowTitle(name + dirty + "  —  " + NAME)
        self.title.setText(name[:38] + dirty)
        self.sync_assembly()
        self.selection.fit()
        from assembly.components.representation import display_note
        from assembly.components.loading import notice
        self.detail_level.setText("   ·   ".join(filter(None,(display_note(d.model),notice(d.model)))))
        self.detail_level.setVisible(bool(self.detail_level.text()))
        self.names = {"ABS": "Absolute CSYS"}
        for uid, n in nodes.items():
            text = n["name"]
            self.names[uid] = text if text not in self.names.values() else f"{text} · {uid[1:7]}"
        expanded = {uid for uid, item in self.items.items() if item.isExpanded()}
        collapsed={uid for uid,item in self.items.items() if uid.startswith("G") and not item.isExpanded()}
        self.tree.clear()
        self.items = {}
        for uid, text in self.names.items():
            kind = "csys" if uid == "ABS" else nodes[uid]["kind"]
            item = QTreeWidgetItem(self.tree, [text])
            self.items[uid] = item
            item.setIcon(0, icon(kind, self.tabs.dark))
            if kind == "csys":
                for sub, subtype in SUBTYPES.items():
                    child = QTreeWidgetItem(item, [HUMAN[sub]])
                    child.setIcon(0, icon(subtype, self.tabs.dark))
                    self.items[uid + "." + sub] = child
                item.setExpanded(
                    uid in expanded or uid == v.selected or (not nodes and uid == "ABS" and not d.active.shapes and not d.model.occurrences)
                )
        self.fill_history()
        self.part_nav.reload()
        for uid in collapsed.intersection(self.items):
            self.items[uid].setExpanded(False)
        for uid, item in self.items.items():
            item.setData(0, Qt.UserRole, uid)
            item.setToolTip(0, self.title_for(uid) + "\n" + uid)
        if self.tabs.language == "ja":
            self.refresh_csys_captions()
        if v.selected not in self.items and v.selected not in self.occ_items:
            path=(d.work+"/" if d.work else "")+v.selected
            v.selected=path if path in self.occ_items else ""
        if v.isolation not in self.items and v.isolation not in self.occ_items:
            v.isolation = None
        if v.selected in self.items:
            self.tree.setCurrentItem(self.items[v.selected])
        self.resources.constraints.reload()
        self.visibility("refresh")
        previous = self.report.currentData()
        self.report.blockSignals(True)
        self.report.clear()
        for r, title in self.options_for("csys"):
            self.report.addItem(title, r)
        self.report.addItem("Work coordinates", "WCS")
        self.report.setCurrentIndex(max(0, self.report.findData(previous)))
        self.report.blockSignals(False)
        self.quick["undo"].setEnabled(d.depth > 0)
        self.quick["redo"].setEnabled(d.host.RedoCount > 0)
        self.display()
        self.filters.refresh()
        self.gestures.picks.stamp()
        self.view_toolbar.sync()

    def inspect(self):
        v, d = self.view, self.doc
        if not v.result:
            return
        self.part_nav.focus()
        self.show_mates.setEnabled(not self.editor and v.selected.partition("@")[0] in self.assembly_records)
        scale = UNITS[d.units][0]

        def fmt(vec):
            return vector_text(t / scale for t in vec)

        p = v.result.frames.get(v.selected, ABS).o
        frame = (
            v.wcs
            if self.report.currentData() == "WCS"
            else v.result.frames.get(self.report.currentData(), ABS)
        )
        caption = self.tabs.caption
        info = (
            f"{self.title_for(v.selected or 'ABS', caption=caption)}   ·   {d.units}\n"
            f"XYZ   {fmt(frame.local_point(p))}\nWCS   {fmt(v.wcs.local_point(p))}\nABS   {fmt(p)}"
        )
        kind = reference_type(v.nodes, v.selected)
        if kind in ("plane", "axis"):
            title = caption("Normal" if kind == "plane" else "Direction")
            info += f"\n{title}   {vector_text(frame.local_vector(v.result.frames[v.selected].z))}"
        key=v.selected.partition(":")[0]
        if key in d.active.shapes:
            shape=d.active.shapes[key]
            if shape.Solids:
                info = (f"{self.title_for(key)}\n{caption('Volume')}   "
                        f"{sum(s.Volume for s in shape.Solids)/scale**3:,.4g} {d.units}³"
                        f"\n{caption('Area')}   {shape.Area/scale**2:,.4g} {d.units}²")
            elif shape.Faces:
                info = (f"{self.title_for(key)}\n{caption('Sheet area')}   "
                        f"{shape.Area/scale**2:,.7g} {d.units}²"
                        f"\n{caption('Edge length')}   {shape.Length/scale:,.5g} {d.units}")
            else:
                info = f"{self.title_for(key)}\n{caption('Length')}   {shape.Length/scale:,.5g} {d.units}"
        if key in d.model.occurrences or "@" in key:
            path=key.partition("@")[0]
            if path in d.model.world:
                info=d.model.label(path)+"\nXYZ   "+fmt(d.model.world[path].o)
        self.info.setText(info)
        count = len(d.reference_nodes)
        amount = caption(f"{count} datum" + ("s" if count != 1 else ""))
        self.hint.setText(f"{caption('WCS origin')}   {fmt(v.wcs.o)}  {d.units}      ·      {amount}")

    def hovered(self, uid):
        if uid in self.items:
            self.hint.setText(self.title_for(uid, caption=self.tabs.caption))
        elif uid and uid.partition(":")[0] in self.scene_ids:
            key,_,sub=uid.partition(":")
            if key in getattr(getattr(self.editor,"region_list",None),"ids",{}):
                self.hint.setText(key+"  ·  Click to toggle region")
                return
            entry=self.scene_ids[key]
            model=self.doc.model
            path=entry["path"]
            from .viewport.section_display import displayed_record
            rec=displayed_record(model,path,entry["feature"])
            label = model.label(path) if path and path in model.owners else ""
            name = rec.get("name", self.tabs.caption("Preview"))
            self.hint.setText("   /   ".join(t for t in (label, name, sub) if t))
        else:
            self.inspect()

    def update_filter(self):
        self.filters.from_bar()

    def tree_current(self, item, previous=None):
        # Moving the keyboard focus changes the edit target. Only a click
        # consumes a construction pick, so moving through rows is safe.
        if item is not None and item.data(0, Qt.UserRole) in self.items:
            self.gestures.picks.clear()
            previous_occurrence = self.view.selected in self.assembly_records
            self.view.selected = item.data(0, Qt.UserRole)
            if not self.editor and (previous_occurrence or self.view.selected in self.view.feature_groups or (previous and previous.data(0,Qt.UserRole) in self.view.feature_groups)):
                self.refresh_scene()
            self.view.update()
            self.inspect()

    def tree_context(self, pos):
        item = self.tree.itemAt(pos)
        point = self.tree.viewport().mapToGlobal(pos)
        if item and item is self.constraint_folder:
            menu = self.popup = QMenu(self.tree)
            menu.addAction(icon("navigator_constraints",self.tabs.dark),"Constraint Navigator",self.resources.constraints.show_all)
            menu.addAction(icon("related_constraints",self.tabs.dark),"Related Constraints",lambda:self.command("related_constraints"))
            menu.popup(point)
            return
        if not item or not item.data(0,Qt.UserRole):
            self.part_nav.columns.popup(self.tree.header().mapFromGlobal(point))
            return
        if not item.isSelected():
            self.tree.setCurrentItem(item)
        self.tree_current(item)
        self.context(point,graphics=False)

    def select(self,uid):
        uid=uid or ""
        key=uid.partition(":")[0]
        if key and key not in self.items and key not in self.scene_ids and key not in self.occ_items and key not in self.doc.model.annotations:
            return
        self.gestures.picks.clear()
        if not key:
            # Empty space clears both navigators, even when the displayed root has key "".
            for navigator in (self.tree,self.assembly):
                navigator.clearSelection()
                navigator.setCurrentItem(None)
        elif key in self.items:
            self.assembly.clearSelection()
            if self.tree.currentItem() is not self.items[key]:
                self.tree.setCurrentItem(self.items[key])
        elif "@" in key or key in self.occ_items:
            path=key.partition("@")[0]
            if path in self.occ_items:
                self.assembly.setCurrentItem(self.occ_items[path])
                if self.filter.currentData()=="component":
                    uid=path
        else:
            self.tree.clearSelection()
        self.view.selected=uid
        if uid and self.editor:
            self.editor.take(uid)
        self.view.update()
        self.inspect()

    def pick(self, hits, pos, local=None):
        # A sketch stroke can use Shift for the same axis lock as its hover.
        # Selection collectors retain Shift-click to remove a member.
        remove = bool(self.view.pick_modifiers & Qt.ShiftModifier) and not getattr(
            self.editor, "shift_places_point", False
        )
        self.selection.cursor_point = None
        cursor = self.view.mapFromGlobal(pos)
        if not remove and self.editor:
            # A fractional display can shift the pick across a snap threshold
            # if a viewport position is reconstructed from an integer menu pixel.
            precise = local is not None and getattr(self.editor, "kind", None) in ("sketch", "studio_spline")
            if self.editor.place_from_view(local if precise else cursor):
                return
        self.selection.cursor_point = cursor
        hits=[h for h in hits if self.selection.accepts(h) and (
            h in self.items or h in self.doc.model.annotations or h.partition(":")[0] in self.scene_ids)]
        if len(hits) <= 1:
            if hits or not remove:
                self.selection.choose(hits[0] if hits else "", remove)
            return
        self.selection.quick_pick(hits, remove)

    def context(self, pos,graphics=True,*,at_pointer=False):
        if graphics and hasattr(self.editor, "grip_menu") and self.editor.grip_menu(pos):
            return
        from .shell.context_actions import open_context
        open_context(self,pos,graphics,at_pointer=at_pointer)

    def search(self, term=None):
        text = (term or self.finder.text()).strip().lower()
        if not text:
            return
        self.update_finder_context()
        k = self.lookup.get(text)
        if k is None:
            self.prompt.setText("Choose a command from the list")
            return
        self.finder.completer().popup().hide()
        self.finder.clear()
        self.activateWindow()
        self.view.setFocus()
        was_idle = self.editor is None
        self.command(k)
        if not was_idle or not self.editor:
            # Window activation posts a second focus-restoration event for
            # QCompleter. Wait for both events before releasing an empty finder.
            QTimer.singleShot(0, self, lambda: QTimer.singleShot(0, self, self._finish_search))
        if was_idle and text == "mirror point" and self.editor and self.editor.kind == "point":
            self.editor.mode.setCurrentIndex(self.editor.mode.findData("mirror"))

    def _finish_search(self):
        if self.finder.hasFocus() and not self.finder.text():
            self.view.setFocus()

    def command(self, k):
        if k == "full_screen":
            return self.full_view.toggle()
        if self.full_screen and k in ("search", "minimize_ribbon", "favorites"):
            self.full_view.reveal(True)
        if k == "minimize_ribbon":
            return self.ribbon_options.toggle()
        if k == "recover_dialog":
            return self.command_host.recover()
        if k == "toggle_dialog":
            if self.editor:
                self.command_host.set_collapsed(self.editor.isVisible())
            return
        if self.editor:
            return self._dispatch(k)
        previous = self._opening
        old_types = self._opening_types
        self._opening_types = self.filters.snapshot()
        self._opening = (k, self.view.selected, self.doc.owner, self.doc.work,
                         tuple(self.selected_ids()))
        try:
            return self._dispatch(k)
        finally:
            self._opening = previous
            self._opening_types = old_types

    def _dispatch(self, k):
        if k == "assembly_align":
            k = "constraint/Align"
        if k.startswith("see_thru/"):
            from .viewport.see_thru import settings
            action = settings(self.view).actions.get(k.partition("/")[2])
            if action is not None:
                action.trigger()
            return
        if self.gestures.command(k):
            return
        if k=="confirm" and self.gestures.confirm():
            return
        if k=="cancel" and self.gestures.stop():
            return
        if k in ("rotate_view","pan_view","window_zoom","zoom_view"):
            self.gestures.stop()
        if hasattr(self,"navigation"):
            if k=="cancel" and self.navigation.abort():
                return
            if self.navigation.wheel.isVisible():
                self.navigation.wheel.reset()
            if self.navigation.command(k):
                return
            if self.navigation.tool:
                self.navigation.abort()
        if k == "cancel" and getattr(getattr(self.editor,"region_picker",None),"running",False):
            from .commands.extents.extent_options import cancel_region
            cancel_region(self.editor)
            return
        if k=="customize":
            return self.favorites.edit()
        if k=="command_help":
            return self.resources.help_for()
        if k=="recent_history":
            return self.resources.show_page("history")
        if k=="show_hide":
            return self.resources.show_page("visibility")
        if k in ("navigator_part","navigator_assembly","navigator_constraints"):
            return self.resources.show_page(k.partition("_")[2])
        if k=="show_component_constraints":
            return self.component_constraints()
        if k=="suppress" and not self.editor and "moving" in self.records.get(self.selected_id(),{}):
            from .shell.constraint_navigator import toggle_constraint
            return toggle_constraint(self,self.selected_id())
        if k=="favorites":
            return self.favorites.menu.popup(self.favorites_button.mapToGlobal(self.favorites_button.rect().bottomLeft()))
        v = self.view
        if k in ("perspective","orthographic"):
            if self.editor and self.editor.kind!="clip_section" and k=="perspective":
                self.prompt.setText("Finish the edit before using perspective inspection")
                return
            if v.perspective != (k=="perspective"):
                self.navigation.remember()
            return v.set_perspective(k=="perspective")
        if k=="clip_off" and not self.editor:
            return v.set_clip()
        if k == "studio":
            return self.set_style("Studio")
        if k == "render_studio":
            if self.studio is None:
                from .commands.review.render_studio import RenderStudio
                self.studio = RenderStudio(self)
            return self.studio.show_studio()
        if k in ("Shaded","Wireframe","Shaded with Edges","Studio"):
            return self.set_style(k)
        if k == "fit":
            return v.fit()
        if k == "search":
            self.activateWindow()
            self.finder.setFocus(Qt.ShortcutFocusReason)
            return self.finder.selectAll()
        if k == "cancel":
            if self.full_screen and not self.editor:
                return self.full_view.toggle()
            return self.cancel()
        if k == "confirm":
            return self.confirm()
        if k in ("standard", "visibility"):
            self.popup = QMenu(self)
            self.view_menu(self.popup, k)
            return self.popup.popup(v.mapToGlobal(v.rect().topLeft()))
        if k == "orient":
            if reference_type(self.doc.reference_nodes, v.selected) in ("csys", "plane"):
                return self.navigation.orient(self.doc.ref(v.selected))
            self.prompt.setText("Select a plane or coordinate system")
            return
        if k in ("cancel_sketch","finish_sketch") and self.editor and self.editor.kind=="sketch":
            return self.cancel() if k=="cancel_sketch" else self.confirm()
        if k in ELEMENTS or k in SKETCH_OPTIONS:
            if self.editor and self.editor.kind!="sketch" and getattr(self.editor,"begin_section",None):
                self.editor.start_section()
            if self.editor and self.editor.kind=="sketch":
                return self.editor.tool(k)
            k="sketch/"+k
        if self.editor:
            if k=="sketch" and getattr(self.editor,"begin_section",None):
                return self.editor.start_section()
            self.prompt.setText("Finish or cancel the active command first")
            return
        if k=="expressions":
            from .parameters.expressions import Expressions
            return self.install(Expressions(self))
        if k=="clip_section":
            from .commands.review.view_tasks import ClipTask
            return self.install(ClipTask(self))
        # Sketch owns a temporary orthographic camera and restores the incoming projection.
        sketch_entry = (k.partition("/")[0] == "sketch" or
                        k in ("edit", "dimension") and self.records.get(self.selected_id(), {}).get("op") == "sketch")
        if v.perspective and not sketch_entry and k not in ("capture_scene","named_views","guide","four_bar","linear_stage","ur10e","index_set","open","save","saveas","export_step"):
            v.set_perspective(False)
            self.prompt.setText("Orthographic view for precise editing")
        if k in ("undo", "redo"):
            getattr(self.doc, k)()
            return self.sync()
        if k in ("new","open","save","saveas","import_step","export_step","new_assembly","guide","four_bar","linear_stage","ur10e","index_set"):
            return self.file_command(k)
        if k in ("plane","axis","point","csys") and ":" in v.selected and v.selected.partition(":")[0] in self.doc.active.shapes:
            k="geometry_"+k
        if k == "plane" and v.selected in self.doc.active.shapes:
            selected_shape = self.doc.active.shapes[v.selected]
            if not selected_shape.Faces and len(selected_shape.Edges) == 1:
                k = "geometry_plane"
        if (k in ("plane", "offsetplane")
                and v.selected.partition(".")[0] in self.doc.active.geometry_datums
                and reference_type(self.doc.reference_nodes, v.selected) == "plane"):
            k = "geometry_plane/Offset from datum"
        command,_,preset=k.partition("/")
        if command in catalog.NAMES or command=="edit":
            try:
                if self.design_command(command,preset):
                    return
            except (ValueError,RuntimeError,OSError) as exc:
                self.prompt.setText(str(exc))
                return
        if k in ("reset", "align"):
            try:
                if k == "reset":
                    self.doc.reset_wcs()
                else:
                    self.doc.align(v.selected)
                self.prompt.setText("Select a reference")
                self.display()
            except ValueError as exc:
                self.prompt.setText(str(exc))
            return
        uid = None
        route = {
            "offsetplane": "plane/offset",
            "angled": "plane/angle",
            "savewcs": "csys/snapshot",
        }.get(k, k)
        k, _, desired = route.partition("/")
        action = k
        if k in ("edit", "translate", "rotate", "resize", "grid"):
            uid = v.selected.split(".")[0]
            if uid not in self.doc.nodes:
                self.prompt.setText("Select an editable datum")
                return
            k = self.doc.nodes[uid]["kind"]
            if (action == "resize" and k != "plane") or (
                action == "grid" and k not in ("plane", "csys")
            ):
                self.prompt.setText(
                    "Select an editable plane" if action == "resize" else "Select a plane or CSYS"
                )
                return
        self.present_editor(Editor(self, k, uid))
        if desired:
            self.editor.mode.setCurrentIndex(self.editor.mode.findData(desired))
        if action in ("translate", "rotate"):
            if self.editor.placement:
                self.editor.placement.automatic.setChecked(False)
            self.editor.add_motion(action)
        if action == "grid":
            self.editor.grid_panel.toggle.setChecked(True)
            self.editor.fields["grid"].setFocus()
            QTimer.singleShot(0, self.editor.scroll_end)
        if action == "resize":
            self.editor.fields["width"].setFocus()
            self.editor.fields["width"].selectAll()
            QTimer.singleShot(0, self.editor.scroll_end)

    def confirm(self):
        if self.finder.hasFocus():
            return self.search()
        if self.advance_selection():
            return
        if self.editor and self.editor.ok.isEnabled():
            self.editor.apply_now(True)

    def advance_selection(self):
        if self.gestures.confirm():
            return True
        if self.command_host.is_collapsed():
            self.command_host.set_collapsed(False)
            self.prompt.setText("Review the command before confirming")
            return True
        advance = getattr(self.editor, "advance_selection", None)
        return bool(advance and advance())

    def cancel(self):
        if self.caller:
            return self.finish_sketch(None)
        if self.editor:
            self.hide_sketch_tab()
            self.dispose_editor()
        elif self.view.selected:
            self.select("")
        self.prompt.setText("Select a reference")
        self.view.setFocus()

    def replace(self, doc):
        self.cancel()
        if self.studio:
            self.studio.close()
        old, self.doc = self.doc, doc
        self.display_root=""
        self.displays.clear()
        self.datum_shows.clear()
        self.view.hidden_layers.clear()
        self.view.set_perspective(False)
        self.view.set_clip()
        old.close()
        self._work_pose=None
        v = self.view
        v.selected = v.hover = ""
        v.hidden.clear()
        v.isolation = None
        self.sync()
        v.orient(VIEWS["Isometric"])

    def allow_replace(self):
        if not self.doc.dirty:
            return True
        options = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            "Save changes before continuing?",
            options.Save | options.Discard | options.Cancel,
            options.Save,
        )
        if answer == options.Save:
            return self.file_command("save")
        return answer == options.Discard

    def file_command(self, k):
        mask = NAME + " project (*.FCStd)"
        try:
            if k=="ur10e":
                from .robot_example import open_ur10e
                return open_ur10e(self)
            if k=="index_set":
                if self.allow_replace():
                    from detailing.index_example import index_set
                    self.replace(index_set())
                    self.prompt.setText("Edit Index set to change the copies. Station and Twist are in Expressions.")
                return
            if k=="linear_stage":
                if self.allow_replace():
                    from assembly.kinematics.stage_example import stage
                    self.replace(stage())
                    self.prompt.setText("Change Turns in Expressions to rotate the handwheel and move the saddle")
                return
            if k=="four_bar":
                if self.allow_replace():
                    from assembly.kinematics.loops_example import four_bar
                    self.replace(four_bar())
                    self.prompt.setText("Edit InputAngle in Expressions to move the four-bar linkage")
                return
            if k=="guide":
                if self.allow_replace():
                    from core.guide import guide
                    self.replace(guide())
                return
            if k in ("import_step","export_step"):
                from .transfer import transfer
                return transfer(self,k)
            if k in ("new","new_assembly"):
                from .shell.new_part import present
                return present(self,"Assembly" if k=="new_assembly" else "Model")
            if k == "open":
                path,_=QFileDialog.getOpenFileName(self,"Open design","",mask+";;STEP (*.stp *.step)")
                if path and Path(path).suffix.lower() in (".step",".stp"):
                    from .transfer import transfer
                    return transfer(self,"import_step",path)
                if path and self.allow_replace():
                    self.replace(Document.open(path))
                    self.resources.history.remember(path)
                return
            path = self.doc.path
            if not path or k == "saveas":
                filename, _ = QFileDialog.getSaveFileName(
                    self, "Save design", str(path or "Part.FCStd"), mask
                )
                if not filename:
                    return False
                path = Path(filename)
                if path.suffix.lower() != ".fcstd":
                    path = Path(filename + ".FCStd")
                    if (
                        path.exists()
                        and QMessageBox.question(self, "Overwrite?", str(path)) != QMessageBox.Yes
                    ):
                        return False
            self.doc.save(path)
            self.resources.history.remember(path)
            self.sync()
            return True
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Document operation failed", str(exc))
            return False

    @property
    def recovery(self):
        return Path(os.environ["FREECAD_USER_HOME"]) / "Recovery.FCStd"

    def backup(self):
        if self.doc.dirty:
            try:
                self.doc.save(self.recovery, recovery=True)
            except (OSError, RuntimeError, ValueError) as exc:
                self.hint.setText("Recovery copy failed · " + str(exc))

    def recover(self):
        if self.editor or not self.allow_replace():
            return
        try:
            d = Document.open(self.recovery)
            d.path = None
            d.saved = None
            self.replace(d)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Cannot recover", str(exc))

    def closeEvent(self, event):
        if self.editor and self.editor.kind not in ("measure", "convert"):
            self.prompt.setText("Finish or cancel the active command before closing")
            event.ignore()
            return
        if not self.allow_replace():
            event.ignore()
            return
        self.recovery_timer.stop()
        if self.studio:
            self.studio.shutdown()
        self.view.scene.close()
        self.doc.close()
        event.accept()
