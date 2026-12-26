"""Original vector artwork for the desktop and offline gallery.

Pure Python, safe to import without FreeCAD, Qt or a display. The optional
light ink variant is intended for a dark background. No file or network I/O.
"""

from collections import defaultdict
from functools import lru_cache

from .viewport.glyphs import ART, FAMILIES, NAVIGATOR, Layer, back, face, glass, hot, line, metal, oval, wire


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


@lru_cache(maxsize=1024)
def svg_for(key, light=False):
    """Return a standalone SVG. Unregistered keys raise KeyError."""
    if key in _SELECTION_ART:
        layers = _SELECTION_ART[key]
    elif key in _VIEW_ART:
        layers = _VIEW_ART[key]
    else:
        layers = ART[key]
    return svg_layers(layers, light)


def svg_layers(layers, light=False):
    palette = LIGHT if light else NORMAL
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
