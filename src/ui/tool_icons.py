"""Original vector artwork for the desktop and offline gallery.

Pure Python, safe to import without FreeCAD, Qt or a display. The optional
light ink variant is intended for a dark background. No file or network I/O.
"""

from collections import defaultdict
from functools import lru_cache

from .viewport.glyphs import (ART, FAMILIES, NAVIGATOR, Layer, active, back, box, datum,
                              face, glass, hot, line, mark, metal, oval, points, wire)


# Contrast is carried by the contours as well as the semantic colors.
# 'paper' is the narrow separating stroke around overlapping operations.
NORMAL = dict(
    none="none", ink="#293846", paper="#ffffff",
    top="#f5f7fa", side="#c8d1db", shade="#8a99ab",
    orange="#ff9c25", rim="#af4800", blue="#006d96", cyan="#99e5f6",
    pink="#ffd4e6", rose="#ac3971", red="#bc3030", green="#097653",
)
LIGHT = dict(
    none="none", ink="#f7fcff", paper="#123f55",
    top="#31748b", side="#24536a", shade="#122e45",
    orange="#ff9c25", rim="#ffe29b", blue="#9bebff", cyan="#225677",
    pink="#814566", rose="#ffd5eb", red="#ffc3b4", green="#adffcf",
)

# View controls have no feature, navigator or ribbon IDs. Keep them outside
# the command gallery while using the same SVG and high-DPI rendering.
_LENS = (glass(oval(13, 13, 10)), line("M20 20L29 29", "ink", 4))
_VIEW_ART = {
    "full_screen": (
        line("M3 12V3H12M20 3H29V12M29 20V29H20M12 29H3V20", "ink", 2.8),
        wire("M12 12 4 4M20 12 28 4M12 20 4 28M20 20 28 28"),
    ),
    "window_zoom": (
        line("M3 11V3H11M17 3H25V9M3 16V23H9", "blue", 2.6),
        face(oval(18, 17, 7)), line("M23 22 30 29", "ink", 3.6),
        wire("M14 17h8M18 13v8"),
    ),
    "zoom_view": (*_LENS, line("M7 13H19M13 7V19", "blue", 2.8)),
    "rotate_view": (
        metal(oval(16, 16, 10)), line("M17 6Q9 15 17 26M17 6Q24 15 17 26", "ink", 1.4),
        wire("M6 11C-8 19 16 28 28 19Q33 14 24 11M27 7l-4 4 5 3"),
        hot("M4 9 2 16 9 12Z"),
    ),
    "pan_view": (
        Layer("M11 29 3 17Q2 13 6 14L10 18V6Q12 2 14 6V14 4Q16 0 18 4V14 6"
              "Q20 2 22 6V15 10Q25 6 27 10V19L23 29Z", "top", "ink", 2),
        line("M11 20Q15 19 17 24", "blue", 1.9),
    ),
    "Shaded with Edges": (
        face("M2 11 16 3 30 11 16 19Z"), metal("M2 11 16 19V30L2 22Z"),
        back("M16 19 30 11V22L16 30Z"), wire("M2 11 16 19 30 11M16 19V30"),
    ),
    "Shaded": (
        Layer("M2 11 16 3 30 11 16 19Z", "cyan", "blue", 1),
        Layer("M2 11 16 19V30L2 22Z", "side", "side", 1),
        Layer("M16 19 30 11V22L16 30Z", "shade", "shade", 1),
        line("M2 11 16 3 30 11V22L16 30 2 22Z","ink",1.8),
    ),
    "Wireframe": (
        line("M2 11 16 3 30 11V22L16 30 2 22ZM2 11 16 19 30 11M16 19V30", "ink", 2),
        line("M16 3V14L2 22M16 14 30 22", "blue", 1.6),
    ),
    "studio": (
        Layer(oval(15, 27, 14, 3), "shade", "none"),
        back(oval(13, 16, 11)), Layer(oval(11, 14, 8.5), "side", "none"),
        Layer(oval(9, 12, 4.5, 3.5), "paper", "none"),
        hot("M24 1 26 7 31 9 26 11 24 17 22 11 17 9 22 7Z"),
    ),
    "view_more": (line("M4 8 12 16 4 24M17 8 25 16 17 24", "blue", 3.3),),
}


# Top border bar, independent of ribbon IDs and viewport commands. A blue
# outline is the selection boundary. Orange marks the pick or affected object.
# At 16 px the crossing edge lands on a pixel center, so the blue stroke
# remains visible over the orange object instead of blending into it.
_WINDOW = line("M3 5H19V27H3Z", "blue", 2.5)
_POINTER = Layer("M4 2 24 17H15L21 27 16 30 10 19 4 25Z", "top", "ink", 2.3)
_FUNNEL = Layer("M2 4H29L19 16V25L12 29V16Z", "cyan", "blue", 2.1)
_SET = "M4 4H13V13H4ZM19 4H28V13H19ZM4 19H13V28H4ZM19 19H28V28H19Z"
_SELECTION_ART = {
    "select_rect": (
        wire("M3 7H29V25H3Z"), hot("M1 5H6V10H1ZM26 22H31V27H26Z"),
    ),
    "select_lasso": (
        wire("M11 21C-2 19 2 5 13 4S33 10 27 18Q23 23 12 21"),
        line("M11 21C22 22 22 30 13 29Q7 29 9 24", "ink", 2.5),
        hot(oval(11, 21, 3)),
    ),
    "select_circle": (
        wire(oval(16, 16, 13)), line("M16 16L25 7", "ink", 2), hot(oval(16, 16, 2.8)),
    ),
    "select_polygon": (
        wire("M4 9 20 4 28 17 15 28 4 22Z"),
        hot("".join(oval(x, y, 2.3) for x, y in ((4, 9), (20, 4), (28, 17), (15, 28), (4, 22)))),
    ),
    "select_box": (
        glass("M3 10 16 3 29 10 16 17Z"),
        wire("M3 10V22L16 29 29 22V10M16 17V29"),
        line("M16 4V15L3 22M16 15 29 22", "ink", 1.6),
        hot(oval(16, 17, 3)),
    ),
    "select_inside": (_WINDOW, hot("M7 11H15V21H7Z")),
    "select_crossing": (
        hot("M13 10H29V22H13Z"), _WINDOW,
    ),
    "select_outside": (
        line("M2 5H16V27H2Z", "blue", 2.5), hot("M21 11H30V21H21Z"),
    ),
    "select_invert": (
        hot("M2 11H12V21H2Z"), face("M20 11H30V21H20Z"),
        wire("M7 7Q16 0 25 7H19M25 7V2M25 25Q16 32 7 25H13M7 25V30"),
    ),
    "select_all": (hot(_SET),),
    "deselect_all": (
        line(_SET, "ink", 1.9), line("M3 29 29 3", "paper", 5), line("M3 29 29 3", "red", 3),
    ),
    "reset_filters": (
        Layer("M2 3H23L15 13V20L10 23V13Z", "cyan", "blue", 2),
        line("M16 18A8 8 0 1 1 14 25M16 12V18H22", "paper", 5),
        line("M16 18A8 8 0 1 1 14 25M16 12V18H22", "rim", 2.8),
    ),
    "select_filters": (_FUNNEL, line("M6 9H25", "blue", 2)),
    "select_name": (
        face("M2 7H30V25H2Z"), hot(oval(8, 16, 3)),
        line("M14 16H20M21 11H27M24 11V21M21 21H27", "blue", 2.2),
    ),
    "select_add": (
        _POINTER, line("M24 2V13M18 7.5H30", "paper", 5),
        line("M24 2V13M18 7.5H30", "green", 3.3),
    ),
    "select_pointer": (_POINTER,),
}


# Full action paths deliberately live outside the command gallery. A method
# shares its illustration between its search entry, menu and view toolbar.
_CORNERS = line("M3 11V3H11M21 3H29V11M3 21V29H11M21 29H29V21", "blue", 2.6)
_ORBIT = (wire("M5 9C-6 27 34 29 28 13M1 10 6 7 8 13"),)
_TREE = line("M4 4V26H11M4 15H11M4 5H11", "ink", 2.3)
_SLASH = mark("M4 28 28 4", "red", 3)
_EYE = (glass("M2 14Q16 -5 30 14Q16 33 2 14Z"), hot(oval(16,14,5)))
_SHELL = "M2 9 16 2 30 9V22L16 29 2 22ZM2 9 16 16 30 9M16 16V29"
_REFLECT = line("M16 2V30", "rose", 2.3)
_CIRCLES = line(oval(11,16,9)+oval(21,16,9), "ink", 1.8)
_VIEW_CUBE = (*box(16,16,12,11),)
_ACTION_ART = {
    "view_menu": (glass("M2 4H30V24H2Z"), *box(16,14,8,7,hot),
                  line("M16 25V29M8 29H24","ink",2.8)),
    "fit_all": (_CORNERS, *box(10,12,6,6), *box(22,20,6,6,hot)),
    "fit_selection": (_CORNERS, *box(16,16,8,8,hot)),
    "set_rotation_reference": (*_ORBIT, line("M16 3V29M5 14H27"), points((16,14),r=4)),
    "set_rotation_axis": (*_ORBIT, active("M16 29V3M11 8 16 3 21 8"), points((16,19),r=2.4)),
    "clear_rotation_reference": (*_ORBIT, points((16,14),r=4), *_SLASH),
    "lock_rotations": (*_ORBIT, line("M16 17V10A5 5 0 1 1 26 10V16","ink",3),
                       hot("M12 15H30V29H12Z"), line("M21 19V24","ink",2.6)),
    "navigator_assembly": (_TREE, *box(21,8,7,7,glass), *box(17,23,6,6,hot), *box(26,19,5,5)),
    "navigator_constraints": (_TREE, glass(oval(20,10,7)), hot(oval(20,10,3)),
                              active("M12 20H29M12 27H29")),
    "navigator_part": (_TREE, glass("M11 2H29V8H11Z"), wire("M12 15H27"), *box(20,24,8,6,hot)),
    "navigator_pin": (glass("M13 3 29 19 24 20 18 26 6 14 12 8Z"), active("M4 28 13 19")),
    "navigator_width": (metal("M2 3H11V29H2Z"), wire("M14 16H30M19 11 14 16 19 21M25 11 30 16 25 21")),
    "show_selected": (*_EYE, *box(24,24,6,6,hot)),
    "hide_selected": (*_EYE, *box(24,24,6,6,hot), *_SLASH),
    "one_pick_hide": (_POINTER, *mark("M19 4 30 15M19 15 30 4","red",2.8)),
    "show_all": (*_EYE, hot("M2 23H9V30H2ZM13 23H20V30H13ZM24 23H31V30H24Z")),
    "show_sketch": (*_EYE, *mark("M3 29 11 20 22 28 29 20","blue",2.5)),
    "isolate": (*box(9,10,7,6), *box(23,11,7,6), *box(16,22,9,8,hot)),
    "end_isolate": (*box(9,10,7,6), *box(23,11,7,6), *box(16,22,9,8,hot), *_SLASH),
    "see_thru": (glass(oval(16,16,9)), line(_SHELL,"ink",1.8), points((16,16),r=3)),
    "see_thru/all": (glass("M2 3H30V29H2Z"), line("M16 3V29M2 16H30"),
                     *box(16,16,8,8,hot)),
    "see_thru/preview": (line(_SHELL,"blue",1.9), *box(16,17,7,7,hot)),
    "see_thru/deemphasized": (*box(9,10,7,7,hot), *box(22,20,8,9,glass),
                              line("M3 28H12M20 4H29","blue",2.2)),
    "see_thru/Shell": (glass("M2 9 16 2 30 9V22L16 29 2 22Z"), line(_SHELL,"ink",1.9)),
    "see_thru/Original Color Shell": (*box(13,13,11,10,hot),
                                      Layer(oval(18,23,6), "cyan","blue",1.8),
                                      Layer(oval(26,23,5), "pink","rose",1.8)),
    "see_thru/Layers": (metal("M2 23 16 16 30 23 16 30Z"), hot("M2 16 16 9 30 16 16 23Z"),
                         glass("M2 9 16 2 30 9 16 16Z")),
    "refresh": (wire("M28 12A12 12 0 1 0 26 23M28 3V13H18"), points((16,16),r=3)),
    "restore_dialog": (face("M3 4H29V28H3Z"), glass("M3 4H29V11H3Z"),
                       active("M8 20H24M16 14V26")),
    "toggle_dialog": (face("M3 4H29V28H3Z"), glass("M3 4H29V11H3Z"),
                      active("M10 22 16 16 22 22")),
    "ribbon_minimize": (line("M4 22 16 10 28 22","ink",3.5),),
    "ribbon_expand": (line("M4 10 16 22 28 10","ink",3.5),),
    "recover_copy": (face("M4 2H17L25 10V30H4Z"),line("M17 2V10H25"),
                     *mark("M13 16A9 9 0 1 1 13 26M13 10V17H20","green",2.6)),
    "orient/Isometric": (*_VIEW_CUBE, *mark("M16 17V3M16 17 3 24M16 17 29 24","blue",2.2)),
    "orient/Trimetric": (metal("M2 9 20 13V29L2 24Z"),back("M20 13 30 6V22L20 29Z"),
                         glass("M2 9 12 2 30 6 20 13Z"), *mark("M20 13V29M2 9 20 13 30 6","blue")),
    "orient/Top": (*_VIEW_CUBE, hot("M4 11 16 5 28 11 16 17Z"), *mark("M16 1V11M12 7 16 11 20 7")),
    "orient/Bottom": (metal("M4 5 16 11V27L4 21Z"), back("M16 11 28 5V21L16 27Z"),
                      hot("M4 21 16 15 28 21 16 27Z"), *mark("M16 31V21M12 25 16 21 20 25")),
    "orient/Front": (*_VIEW_CUBE, hot("M4 11 16 17V28L4 22Z"), *mark("M1 29 11 19H5M11 19V25")),
    "orient/Back": (*_VIEW_CUBE, hot("M16 5 28 11V22L16 16Z"), *mark("M31 2 21 12H27M21 12V6")),
    "orient/Right": (*_VIEW_CUBE, hot("M16 17 28 11V22L16 28Z"), *mark("M31 29 21 19H27M21 19V25")),
    "orient/Left": (*_VIEW_CUBE, hot("M4 11 16 5V16L4 22Z"), *mark("M1 2 11 12H5M11 12V6")),
    "display/supports": (*box(16,18,11,9), datum("M2 21 13 4 30 9 19 26Z"),
                         wire("M6 28 26 3")),
    "display/triad": (line("M15 18 29 24","red",2.6),line("M15 18 3 27","green",2.6),
                       wire("M15 18V3M11 8 15 3 19 8"),points((15,18),r=3)),
    "display/axes": (line("M3 26 29 6M3 6 29 26M16 2V30","rose",2.6),points((16,16),r=3)),
    "display/planes": (datum("M5 3 22 11V29L5 21Z"),glass("M2 19 13 11 30 16 19 24Z")),
    "display/labels": (datum("M2 14 11 6 28 13 19 21Z"),face("M11 18H30V29H11Z"),
                       line("M15 22H26M15 25H22","blue",1.8)),
    "display/extents": (_CORNERS,datum("M7 18 14 9 25 14 18 23Z")),
    "sketch_snap_grid": (line("M3 8H29M3 16H29M3 24H29M8 3V29M16 3V29M24 3V29","blue",1.6),
                         *mark(oval(16,16,6),"rim",2.2),points((16,16),r=2)),
    "spline_place": (wire("M3 25C6 3 21 6 28 17"),points((3,25),(12,10),(28,17),r=2.6),
                     *mark("M16 24H28M22 18V30","green",2.8)),
    "spline_release": (wire("M3 28 12 19M20 11 29 2"),points((12,19),(20,11),r=3.2),
                       active("M6 11 3 8M12 6V2M21 26V30M26 21 29 24")),
    "spline_start": (wire("M4 24Q9 1 28 8"), points((4,24),r=4), line("M11 24H25M20 19 25 24 20 29")),
    "spline_end": (wire("M4 24Q9 1 28 8"), points((28,8),r=4), line("M11 24H25M20 19 25 24 20 29")),
    "spline_comb": (wire("M2 26C12 26 17 12 30 12"),
                    active("M2 26V12M8 24 4 11M13 21 8 9M19 16 14 6M24 13 21 4M30 12V2")),
    "spline_chord": (line("M2 25 8 9 24 13 30 4","blue",2.5),points((2,25),(8,9),(24,13),(30,4),r=2.9)),
    "spline_centripetal": (wire("M2 25Q8 2 16 16T30 4"),points((2,25),(6,15),(11,11),(22,19),(30,4),r=2.5)),
    "spline_uniform": (wire("M2 16H30"),points((2,16),(9,16),(16,16),(23,16),(30,16),r=2.5)),
    "confirm": (line("M3 16 12 25 29 6","green",4),),
    "apply": (face("M3 3H23V27H3Z"), *mark("M9 15 17 23 30 7","green",3.5)),
    "cancel": (line("M5 5 27 27M5 27 27 5","red",3.7),),
    "back_input": (wire("M29 24V16Q29 8 21 8H4M12 2 4 8 12 15"), hot(oval(6,25,4))),
    "unsuppress": (*box(), *mark("M12 21 18 27 30 12","green",3.3)),
    "edit/rollback": (line("M5 3V29M5 6H15M5 16H15M5 26H15","ink",2.4),
                      hot("M10 13H18V19H10Z"),wire("M21 26Q34 16 23 7M23 15V6H30")),
    "radial_dimension/Diameter": (glass(oval(16,16,11)), *mark("M3 29 29 3","ink",2.4),
                                  active("M7 19V25H13M19 7H25V13")),
    "angular_dimension/From reference": (wire("M2 26H30M2 26 24 4"),
                                        active("M14 14A17 17 0 0 1 19 26"),
                                        points((2,26),r=2.4), line("M2 26V3")),
    "extrude/Sheet": (glass("M3 12Q16 2 29 12V26Q16 16 3 26Z"),
                      active("M3 26Q16 16 29 26"), *mark("M16 20V2M12 6 16 2 20 6","ink")),
    "revolve/Sheet": (glass("M3 6Q10 15 24 9V27Q10 31 3 24Z"), active("M3 6V24"),
                      line("M16 2V30"),wire("M7 12Q22 22 29 9M24 10 29 9 30 15")),
    "mirror/Bodies": (_REFLECT, *box(7,16,6,10), *box(25,16,6,10,hot)),
    "mirror/Features": (_REFLECT, glass("M2 6H8V18H13V26H2Z"), hot("M30 6H24V18H19V26H30Z")),
    "mirror/Geometry": (_REFLECT, wire("M3 6Q20 16 3 26"), active("M29 6Q12 16 29 26"),
                        points((3,6),(29,6))),
    "move_body/Copy": (*box(9,21,7,7), *box(23,10,7,7,hot),
                       wire("M3 13 12 4M4 4H12V12"), *mark("M24 20V30M19 25H29","green",2.5)),
    "move_body/Dynamic": (*box(13,19,10,9,hot), *mark("M13 19V3M9 7 13 3 17 7","blue"),
                          *mark("M13 19 29 25M27 20 29 25 24 27","red")),
    "isolate_geometry/Separate": (*box(8,11,6,8,hot), *box(24,22,6,8),
                                  wire("M18 13 28 3M20 3H28V11M14 19 4 29M4 21V29H12")),
    "boolean/Unite": (hot("M16 8.52A9 9 0 1 0 16 23.48A9 9 0 1 0 16 8.52Z"),
                      line("M16 11V21M11 16H21","ink",2.5)),
    "boolean/Subtract": (hot("M16 8.52A9 9 0 1 0 16 23.48A9 9 0 0 1 16 8.52Z"),
                         line(oval(21,16,9)), wire("M17 16H26")),
    "boolean/Intersect": (_CIRCLES, hot("M16 8.52A9 9 0 0 0 16 23.48A9 9 0 0 0 16 8.52Z")),
}


def registered(key):
    """Include named UI actions without guessing an icon for an unknown ID."""
    return key in ART or key in _VIEW_ART or key in _SELECTION_ART or key in _ACTION_ART


@lru_cache(maxsize=1536)
def svg_for(key, light=False, *, muted=False):
    """Return a standalone SVG. Unregistered keys raise KeyError."""
    if key in _SELECTION_ART:
        layers = _SELECTION_ART[key]
    elif key in _VIEW_ART:
        layers = _VIEW_ART[key]
    elif key in _ACTION_ART:
        layers = _ACTION_ART[key]
    else:
        layers = ART[key]
    return svg_layers(layers, light, muted=muted)


def svg_layers(layers, light=False, *, muted=False):
    palette = LIGHT if light else NORMAL
    if muted:
        ink = "#97afbf" if light else "#657987"
        palette = {role:"none" if role=="none" else ink for role in palette}
    paths = "".join(
        f'<path d="{layer.path}" fill="{palette[layer.fill]}" '
        f'stroke="{palette[layer.stroke]}" stroke-width="{layer.width}"/>'
        for layer in layers
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" '
        'viewBox="0 0 32 32" stroke-linecap="round" stroke-linejoin="round">'
        f'{paths}</svg>'
    )


def selection_gallery_data():
    """Selection bar samples in gesture, region, action, filter and pick order."""
    labels = {
        "select_rect": "Rectangle", "select_box": "3D Box", "select_name": "Select by Name",
        "select_add": "Add to Selection", "select_pointer": "Single Pick",
        "select_filters": "Selection Filters", "select_invert": "Invert Selection",
        "select_all": "Select All",
    }
    return [
        dict(id=key, name=labels.get(key, key.removeprefix("select_").replace("_", " ").title()),
             family="Selection", svg=svg_for(key), svg_light=svg_for(key, True))
        for key in _SELECTION_ART
    ]


def gallery_data():
    """Return JSON-safe rows for active tools, ordered by drawing family.

    The caller can join on id for localized names and current ribbon placement.
    Diagnostics describe the actual vector definitions. Qt render coverage and
    the active window inventory are checked separately by tests.tool_icons.
    """
    groups = defaultdict(list)
    for key, layers in ART.items():
        groups[layers].append(key)

    rows = []
    for key, layers in ART.items():
        if key in NAVIGATOR:
            continue
        issues = []
        if not layers or any(not layer.path.strip() for layer in layers):
            issues.append("empty path")
        if len(groups[layers]) > 1:
            issues.append("duplicate artwork: " + ", ".join(groups[layers]))
        rows.append(dict(id=key, family=FAMILIES[key], svg=svg_for(key),
                         svg_light=svg_for(key, True), fallback=False, diagnostics=issues))
    return rows
