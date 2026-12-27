"""Sketch task menus shared by the ribbon, in-view controls and command window."""

from functools import lru_cache

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QMenu

from sketching.constraints import DIMENSIONS, RELATIONS
from ui.style import icon, render_svg
from ui.tool_icons import svg_layers
from ui.viewport.glyphs import hot, line, oval, points, wire
from .rules import title


ARC_METHODS = (
    ("ends", "Three points · start, end, on arc"),
    ("center", "Center and endpoints · CCW"),
    ("clockwise", "Center and endpoints · CW"),
    ("three", "Three points · start, through, end"),
    ("radius", "Two endpoints and radius"),
    ("tangent", "Tangent to previous line"),
)
CIRCLE_METHODS = (
    ("circle_center", "Center and diameter or radius"),
    ("circle_three", "Three points on the circle"),
)
RECTANGLE_METHODS = (
    ("corners", "Opposite corners"),
    ("center", "Center and corner"),
    ("oriented", "Angled · three points"),
)
METHODS = {"arc": ARC_METHODS, "circle": CIRCLE_METHODS, "rectangle": RECTANGLE_METHODS}
SHORT_METHODS = {
    "arc": ("Three points", "Center · CCW", "Center · CW", "Through second", "Ends + radius", "Tangent"),
    "circle": ("Center + size", "Three points"),
    "rectangle": ("Two corners", "From center", "Three points"),
}


def symbol(kind, method):
    if kind == "arc" and method in ("radius","tangent"):
        return "arc_" + method
    return "rect_center" if (kind, method) == ("rectangle", "center") else method

# These diagrams are local construction choices, outside the command inventory.
_SYMBOLS = {
    "circle_center": (wire(oval(16, 16, 12)), line("M16 16 25 8M20 8H25V13"),
                      points((16, 16), r=3)),
    "circle_three": (wire(oval(16, 16, 12)), points((16, 4), (5, 21), (27, 21), r=3)),
    "corners": (wire("M4 7H28V25H4Z"), line("M4 25 28 7"), points((4, 25), (28, 7), r=3)),
    "rect_center": (wire("M4 7H28V25H4Z"), line("M16 16 28 7M12 16H20M16 12V20"),
                    points((16, 16), (28, 7), r=3)),
    "oriented": (wire("M2 14 23 4 30 18 9 28Z"), points((2, 14), (23, 4), (30, 18), r=3)),
    "center": (line("M4 5V27H26"), wire("M26 27A22 22 0 0 0 4 5"),
               hot("M10 1 3 5 9 10Z"), points((4, 27), (26, 27), r=3)),
    "clockwise": (line("M4 5V27H26"), wire("M4 5A22 22 0 0 1 26 27"),
                  hot("M21 21 26 29 30 21Z"), points((4, 27), (4, 5), r=3)),
    "three": (wire("M4 24A12 17 0 0 1 28 24"), points((4, 24), (16, 7), (28, 24), r=3)),
    "ends": (line("M4 24H28"), wire("M4 24A12 17 0 0 1 28 24"),
             points((4, 24), (28, 24), r=3), hot("M16 2 21 7 16 12 11 7Z")),
    "arc_radius": (line("M4 22H28M16 22V10M12 14 16 10 20 14"),
               wire("M4 22A12 12 0 0 1 28 22"), points((4, 22), (28, 22), (16, 22), r=2.7)),
    "arc_tangent": (line("M2 27H13"), wire("M13 27A15 15 0 0 0 28 12V5"),
                points((13, 27), (28, 5), r=3)),
    "radius": (wire("M4 26A17 17 0 0 1 26 4"), line("M22 20 10 8M10 15V8H17","rim",2.5),
               points((22,20),r=3)),
    "tangent": (wire(oval(16,14,10)), line("M2 24H30","ink",2.8), points((16,24),r=3)),
    "free": (wire("M4 25Q13 2 27 9"), points((4,25),(27,9),r=2.6)),
    "horizontal": (line("M4 16H28","blue",3.2), points((4, 16), (28, 16), r=3.2)),
    "vertical": (line("M16 4V28","blue",3.2), points((16, 4), (16, 28), r=3.2)),
    "coincident": (wire("M6 5 16 16 3 27"), line("M26 4 16 16 28 23"), points((16, 16), r=4)),
    "point_on_curve": (wire("M3 26Q5 5 29 5"), points((10, 11), r=4)),
    "fix": (wire("M9 14V9A7 7 0 0 1 23 9V14"), hot("M5 14H27V28H5Z"), line("M16 19V23")),
    "parallel": (wire("M3 26 15 4M16 26 28 4"),),
    "perpendicular": (wire("M4 26H29M16 26V4"), line("M16 17H25V26", "rim", 2.6)),
    "equal": (wire("M3 11H29M3 22H29"), line("M19 6 13 16M19 17 13 27", "rim", 2.7)),
    "collinear": (wire("M3 27 11 19M20 10 28 2"), line("M14 16 17 13", "rim", 3)),
    "concentric": (wire(oval(16, 16, 13)), line(oval(16, 16, 7)), points((16, 16), r=2.5)),
    "smooth": (wire("M3 27C12 27 11 5 29 5"), line("M8 24 23 7"), points((15, 16), r=3)),
    "curvature": (wire("M3 26C16 26 11 7 29 7"),
                  line("M3 26V18M8 24 4 15M13 19 7 12M18 12 13 6M24 8 20 3", "rim", 1.8)),
    "curvature_rate": (wire("M3 26C16 26 11 7 29 7"),
                       line("M3 19C11 19 8 3 24 3M3 26V19M13 19 8 12M24 8V3", "rim", 2)),
    "midpoint": (wire("M3 26 29 6"), points((3, 26), (29, 6)), points((16, 16), r=4)),
    "symmetric": (line("M16 2V30"), wire("M3 5 11 16 3 27M29 5 21 16 29 27"),
                  points((11, 16), (21, 16), r=2.7)),
    "length": (wire("M6 27 28 5"), line("M3 20 20 3M3 13V20H10M13 3H20V10")),
    "distance": (line("M5 21 27 11M8 14 5 21 13 23M19 9 27 11 24 18"),
                 points((5, 21), (27, 11), r=2.5)),
    "distance_x": (line("M4 23V8M28 18V8"), wire("M4 12H28M9 8 4 12 9 16M23 8 28 12 23 16"),
                   points((4, 23), (28, 18), r=2.5)),
    "distance_y": (line("M23 4H8M18 28H8"), wire("M12 4V28M8 9 12 4 16 9M8 23 12 28 16 23"),
                   points((23, 4), (18, 28), r=2.5)),
    "normal_distance": (wire("M4 29 29 17"), line("M20 21 12 5M15 23 13 18 18 16"),
                        points((12, 5), r=3)),
    "angle": (wire("M4 4V28H28"), line("M4 11A17 17 0 0 1 21 28M16 24 21 28 26 22", "rim")),
    "sweep": (wire("M3 14 16 16 28 24"), line("M3 14A13 13 0 1 1 28 24M22 20 28 24 30 17", "rim"),
              points((16, 16), r=2.3)),
    "diameter": (wire(oval(16, 16, 11)), line("M4 28 28 4M7 18 8 24 14 25M18 7 24 8 25 14")),
    "width": (wire("M4 16H28V28H4Z"), line("M4 9H28M10 5 4 9 10 13M22 5 28 9 22 13")),
    "height": (wire("M16 4H28V28H16Z"), line("M9 4V28M5 10 9 4 13 10M5 22 9 28 13 22")),
}


@lru_cache(maxsize=96)
def method_icon(key, light=False):
    return render_svg(svg_layers(_SYMBOLS[key],light),"sketch/" + key)


def dark(window):
    return getattr(getattr(window, "appearance", None), "theme", "") == "dark"


class MethodPalette(QObject):
    """Switch the construction diagrams along with the parent window's theme."""

    def __init__(self, window, control):
        super().__init__(control)
        self.window = window
        control.installEventFilter(self)
        self.refresh(control)

    def refresh(self, control):
        light = dark(self.window)
        for i in range(control.count()):
            key = symbol(control.property("methodKind"), control.itemData(i))
            if key == "" and control.property("continuityChoice"):
                key = "free"
            if key in _SYMBOLS and not control.itemIcon(i).isNull():
                control.setItemIcon(i, method_icon(key, light))

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self.refresh(obj)
        return False


def _menu_palette(menu, window):
    def refresh():
        for action in menu.actions():
            key = symbol(menu.property("methodKind"), action.data())
            if key in _SYMBOLS:
                action.setIcon(method_icon(key, dark(window)))

    menu.aboutToShow.connect(refresh)


def _sketch(window):
    panel = window.editor
    return panel if getattr(panel, "kind", "") == "sketch" else None


def _placement_menu(window, button, kind):
    menu = QMenu(title(kind), button)
    menu.setIcon(icon(kind, dark(window)))
    menu.setObjectName("sketch" + title(kind) + "Methods")
    menu.setProperty("methodKind", kind)
    _menu_palette(menu, window)

    def select(key):
        window.command(kind)
        panel = _sketch(window)
        if panel and panel.element_type == kind:
            panel.method.setCurrentIndex(panel.method.findData(key))
            panel.focus_canvas()

    for key, text in METHODS[kind]:
        action = menu.addAction(method_icon(symbol(kind, key), dark(window)), text)
        action.setData(key)
        action.triggered.connect(lambda checked=False, k=key: select(k))
    return menu


def arc_menu(window, button):
    return _placement_menu(window, button, "arc")


def circle_menu(window, button):
    return _placement_menu(window, button, "circle")


def rectangle_menu(window, button):
    return _placement_menu(window, button, "rectangle")


def constraints_menu(window, button):
    menu = QMenu("Constraints", button)
    menu.setIcon(icon("sketch_constraints", dark(window)))
    menu.setObjectName("sketchConstraints")
    _menu_palette(menu, window)

    def select(kind=None):
        panel = _sketch(window)
        if panel:
            panel.begin_constraint(kind)

    for kind in RELATIONS:
        item = menu.addAction(method_icon(kind, dark(window)), title(kind))
        item.setData(kind)
        item.triggered.connect(lambda checked=False, k=kind: select(k))
    menu.addSeparator()
    sizes = menu.addMenu(icon("rapid_dimension", dark(window)), "Dimensions")
    _menu_palette(sizes, window)
    for kind in DIMENSIONS:
        item = sizes.addAction(method_icon(kind, dark(window)), title(kind))
        item.setData(kind)
        item.triggered.connect(lambda checked=False, k=kind: select(k))
    menu.addAction(icon("sketch_navigator",dark(window)), "Manage constraints…", lambda: select())
    return menu


def sketch_context_menu(window, menu, pos):
    """Use the same commands in the sketch shortcut menu and the ribbon."""
    from ui.selection.selection_art import option_icon, rule_icon
    t = _sketch(window)
    if t is None:
        return
    night = dark(window)
    local = window.view.mapFromGlobal(pos)
    hit = None
    if not t.drawing and not t.pending_pick() and not t.pick_role and not t.quick.mode:
        try:
            hit = t.hit_element(local)
        except ValueError:
            # A coincident stack needs an explicit choice in the navigator.
            pass
    if hit is not None:
        def edit_geometry():
            t.select(hit)
            t.show_parameters()
            t.scroll.ensureWidgetVisible(t.selection)

        name = title(t.elements[hit]["type"])
        menu.addAction(icon("edit",night), f"Edit {name} {hit + 1}…", edit_geometry)
        menu.addAction(icon("rapid_dimension",night), "Dimension here", lambda: t.rapid.direct(local))
    if t.rapid.active:
        menu.addAction(option_icon("complete",night), "Done dimensioning", t.rapid.end)
    elif t.quick.mode:
        menu.addAction(option_icon("complete",night), "End quick edit", t.quick.end)
    elif t.drawing:
        if t.element_type == "line":
            chain = menu.addAction(rule_icon("Connected",night), "Chain curves")
            chain.setCheckable(True)
            chain.setChecked(t.chain.enabled.isChecked() or t.chain.profile)
            def change_chain(on):
                if t.chain.profile and not on:
                    t.chain.stop()
                t.chain.enabled.setChecked(on)

            chain.toggled.connect(change_chain)
        if t.element_type in ("spline", "pole_spline", "polyline"):
            menu.addAction(icon("spline_end",night), "End open", t.open_path.click).setEnabled(t.open_path.isEnabled())
            if t.element_type != "pole_spline":
                menu.addAction(rule_icon("Loop",night), "Close loop", t.close_path.click).setEnabled(t.close_path.isEnabled())
        if t.clicks:
            menu.addAction(option_icon("remove_last",night), "Back one point", t.back_point)
        else:
            for factory in (arc_menu, circle_menu, rectangle_menu):
                menu.addMenu(factory(window, menu))
    menu.addAction(icon("sketch",night), "Sketch parameters…", t.show_parameters)
    menu.addMenu(constraints_menu(window, menu))
    menu.addAction(icon("sketch_navigator",night), "Sketch Navigator", lambda: t.tool("sketch_navigator"))
    menu.addAction(icon("sketch_view",night), "Look at sketch plane", t.orient)
    for key, label, visible in (
        ("sketch_grid", "Sketch grid", t.show_grid),
        ("sketch_axes", "Sketch axes", t.show_axes),
    ):
        item = menu.addAction(icon(key,night), label)
        item.setCheckable(True)
        item.setChecked(visible)
        item.triggered.connect(lambda checked=False, k=key: t.tool(k))
    for control, picture in ((t.snap, icon("snap_view", night)), (t.infer, rule_icon("Infer", night))):
        toggle = menu.addAction(picture, control.text())
        toggle.setCheckable(True)
        toggle.setChecked(control.isChecked())
        toggle.toggled.connect(control.setChecked)
    snap = menu.addAction(icon("sketch_snap_grid",night), "Snap to sketch grid")
    snap.setCheckable(True)
    snap.setChecked(t.snap_grid)
    snap.setEnabled(t.show_grid and t.snap.isChecked())
    snap.toggled.connect(lambda on: setattr(t, "snap_grid", on))
    menu.addAction(icon("finish_sketch",night), "Finish Sketch", t.ok.click).setEnabled(t.ok.isEnabled())
    menu.addAction(icon("cancel_sketch",night), "Cancel Sketch", t.cancel.click)
    menu.addSeparator()
