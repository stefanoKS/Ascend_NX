"""Original selection diagrams keyed by model identifiers, independent of captions.

A blue boundary gives context. Orange indicates the selected portion and the
seed, an open ring a second pick. Geometry stays recognizable in monochrome.
"""
from functools import lru_cache

from PySide6.QtCore import QSignalBlocker, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton

from ui.style import icon, render_svg
from ui.tool_icons import svg_layers
from ui.viewport.glyphs import (
    Layer, active, back, box, datum, drum, face, glass, hot, line, mark, metal,
    oval, points, wire,
)


# Paths use the tool library's 32-unit square, without fonts or bitmap assets.
def _ring(x, y, r=3):
    return Layer(oval(x, y, r), "paper", "blue", 2.2)


def _trace(path):
    return Layer(path, "none", "rim", 3.6)


def _band(path):
    return Layer(path, "cyan", "blue", 1.8)


def _stack(layers):
    for item in layers:
        if isinstance(item, Layer):
            yield item
        else:
            yield from _stack(item)


_OUTER = "M2 5H30V27H2Z"
_FOLD = "M3 12 14 5 29 10 18 17Z"
_AXIS = line("M16 2V30", "ink", 1.7)
_GRID = line("M2 11H30M2 21H30M11 2V30M21 2V30", "ink", 1.5)
_CENTER = "M11 11H21V21H11Z"
_NEIGHBORS = "M11 2H21V11H30V21H21V30H11V21H2V11H11Z"
_POINTER = Layer("M4 3 24 17 16 18 21 28 16 30 11 20 4 26Z", "top", "ink", 2.2)
_NODE = "M2 4H12V11H2ZM20 4H30V11H20ZM2 21H12V28H2ZM20 21H30V28H20Z"
_NODES = (line("M7 8H25V25H7ZM7 8 25 25", "ink", 1.6), glass(_NODE))
_CUBE_EDGES = "M2 10 16 3 30 10V22L16 29 2 22ZM2 10 16 17 30 10M16 17V29"
_SHEET = "M3 9C14 0 18 13 29 5V24C18 32 14 19 3 28Z"
_BRACKET = line("M8 3H2V29H8M24 3H30V29H24", "ink", 2.2)
_SNAP = (line("M16 2V10M16 22V30M2 16H10M22 16H30", "ink", 2.3), wire(oval(16,16,10)))
_SPLINE = "M3 23C14 -6 18 38 29 9"
_STAR = "M23 2 25 8 31 10 25 12 23 18 21 12 15 10 21 8Z"

RULES = {
    # Ordered curves, sections and edge collections.
    "Infer": (_POINTER, hot(_STAR)),
    "Single": (_trace("M3 25Q8 6 29 7"), points((3,25),(29,7),r=2.6)),
    "Connected": (wire("M3 24 10 8 21 22 29 6"), points((10,8),(21,22),r=3.2)),
    "Tangent": (line("M2 16H30", "ink", 1.9), _trace("M3 28Q3 16 16 16"),
                line("M16 16Q29 16 29 4", "blue", 3.2), points((16,16),r=3.8)),
    "Chain": (line("M2 23H7M25 8H30"), _trace("M7 23H16V8H25"),
              points((7,23),r=3.5), _ring(25,8,3.4)),
    "Feature": (datum("M2 23 7 6H30L25 23Z"), wire("M5 27 11 9H21L16 27Z"),
                points((5,27),(21,9),r=2.6)),
    "Group": (_BRACKET, wire("M8 19Q8 8 22 8"), active("M9 24H23V15")),
    "Loop": (active("M3 14 13 4 28 10 26 25 9 28Z"), hot("M1 8 8 13 1 17Z")),
    "Face edges": (metal(_OUTER), _trace(_OUTER),
                   Layer(oval(10,16,4)+oval(22,16,4),"paper","rim",2.7)),
    "Perimeter": (glass("M2 16 9 5H23L30 16 23 27H9Z"), _ring(16,16,5),
                  _trace("M2 16 9 5H23L30 16 23 27H9Z")),
    "Outer edges of faces": (metal("M2 4H19V14H30V28H2Z"), line("M2 14H19V28", "ink", 1.9),
                             _trace("M2 4H19V14H30V28H2Z")),
    "Sheet edges": (glass(_SHEET), line("M3 19Q9 14 17 18T29 15"), active(_SHEET)),
    "Body edges": (wire("M16 3V15L2 22M16 15 30 22"), active(_CUBE_EDGES)),
    "Feature edges": (box(16,22,13,5), drum(16,8,7,9,face),
                      active(oval(16,8,7,4)+"M9 8V17Q16 25 23 17V8")),
    "Vertex edges": (wire(_CUBE_EDGES), _trace("M2 10 16 17 30 10M16 17V29"),
                     points((16,17),r=3.7)),
    "Vertex tangent edges": (wire("M3 27 15 16 27 27M15 16Q17 4 30 4"),
                             active("M15 16Q17 4 30 4"), points((15,16),r=3.7)),
    # Highlight just the bounded cell. The untrimmed curves extend past it.
    "Region Boundary": (wire("M2 6H30M26 2 22 30M7 2V30M2 26H30"),
                        Layer("M7 6H25.43L22.57 26H7Z", "orange", "rim", 2.4),
                        _ring(15.5,16,5.7)),
    "section": (_band("M3 9H16L26 18 19 28H3Z"), active("M3 9H16L26 18 19 28H3Z"),
                line("M4 17 12 9M4 25 18 11M10 28 23 15","blue",1.6)),
    "section_face": (Layer("M2 27 10 13H30L22 27Z", "orange", "rim", 2.4),
                     mark("M16 20V3M10 9 16 3 22 9","blue",3.2)),
    "region_toggle": (_band("M2 6H30V26H2Z"), hot("M2 6H16V26H2Z"),
                      mark("M5 16H13M9 12V20M20 16H26","ink",2.8)),
    "region_remove": (wire("M2 4H10V28H2"), hot("M10 4H30V28H10Z"),
                      mark("M14 16H26","ink",4)),
    "Sketch": (datum("M2 24 8 6H30L24 24Z"), wire("M6 27 14 10 20 18 28 7"),
               points((14,10),(20,18),r=2.4)),

    # Faces. The center square distinguishes the two adjacency choices.
    "Faces": (box(16,16,13,12,hot),),
    "Tangent faces": (metal("M3 28V13Q3 4 12 4H29V20H16Q12 20 12 24V28Z"),
                      hot("M3 13Q3 4 12 4H19V20H16Q12 20 12 24H3Z"),
                      line("M3 13H12V4M12 13 19 20","ink",1.6)),
    "Connected faces": (metal("M2 9 12 3 22 9 12 15Z"),
                        hot("M2 9 12 15V26L2 20ZM12 15 22 9V20L12 26Z"),
                        glass("M22 9 30 14V25L22 20Z"), points((12,15),r=2.4)),
    "Region": (face("M2 4H30V28H2Z"), hot("M9 4H23V28H9Z"),
               wire("M9 3V29M23 3V29"), _ring(16,16)),
    "Tangent region": (glass("M2 21Q16 -6 30 21V28Q16 10 2 28Z"),
                       hot("M9 11Q16 4 23 11V22Q16 17 9 22Z"),
                       line("M9 10V24M23 10V24","ink",2)),
    "Adjacent only": (hot(_NEIGHBORS), _GRID, face(_CENTER), line("M13 19 19 13","ink",2.2)),
    "Adjacent faces": (hot(_NEIGHBORS), _GRID, glass(oval(16,16,7)), points((16,16),r=3.5)),
    "Face chain": (hot("M2 7H11V17H2ZM11 7H21V17H11ZM21 7H30V17H21ZM21 17H30V27H21Z"),
                   _ring(6,12,2.7), _ring(25.5,22,2.7)),
    "All faces": (Layer(_CUBE_EDGES,"orange","ink",2), line("M16 17 30 10V22L16 29Z","rim")),
    "Coaxial faces": (drum(16,7,12,5,glass),drum(16,20,8,5),mark("M16 1V31","rim",2.2)),
    "Coplanar faces": (line("M2 25 30 7"), hot("M2 19 10 14 17 18 9 23Z"),
                       glass("M15 12 23 7 30 11 22 16Z")),
    "Parallel faces": (hot("M3 22 12 15 29 20 20 27Z"),glass(_FOLD),
                       line("M9 9V20M24 9V23","ink",1.7)),
    "Equal radius": (wire(oval(8,16,6)+oval(24,16,6)),mark("M11 13H21M11 19H21","rim",2.4)),
    "Same surface type": (drum(10,9,8,13,glass),drum(24,19,5,7)),
    "Region boundary faces": (glass("M2 8H30V27H2Z"), hot("M6 23Q13 4 25 14L21 23Z"),
                              points((15,18),r=2.5)),
    "Feature faces": (box(16,22,13,5),hot("M8 8 16 4 24 8V17L16 21 8 17Z"),
                      line("M8 8 16 12 24 8M16 12V21")),
    "Body": (box(), points((10,17),r=3.5)),
    "Feature bodies": (box(9,10,7,8),box(23,21,7,8,hot),wire("M10 23H5V18M23 10H28V15")),
    "Bodies in group": (_BRACKET, box(13,10,6,6), box(19,22,6,6,hot)),
}

OPTIONS = {
    "target": (*_SNAP, points((16,16),r=3.2)),
    "selection_options": (line("M3 8H29M3 16H29M3 24H29","ink",2),
                          points((10,8),(23,16),(13,24),r=3)),
    "tangent_angle": (wire("M3 25 26 4M3 25H30"), active("M15 14A16 16 0 0 1 20 25"),
                      points((3,25),r=2.4)),
    "follow_fillet": (line("M3 28V5H29","ink",1.8), _trace("M3 28V20Q3 5 18 5H29"),
                      hot("M22 1 30 5 22 10Z")),
    "within_feature": (line(_OUTER,"blue",1.9), active("M6 22 12 11 20 21 26 11"),
                       points((6,22),(26,11),r=2.6)),
    "boundary_only": (glass("M2 8H30V26H2Z"), line("M16 8V26"),
                      _trace("M2 26V8H30"), points((2,26),(30,8),r=2.6)),
    "stop_at_intersection": (wire("M2 16H30M19 3V29"), _trace("M2 16H19"),
                             hot("M15 12H23V20H15Z")),
    "chain_between": (line("M2 21H6M26 11H30"), _trace("M6 21C6 6 26 26 26 11"),
                      points((6,21),r=3.3), _ring(26,11,3.5)),
    "reverse": (wire("M3 10H29L22 3"), active("M29 22H3L10 29")),
    "remove_last": (wire("M2 26 12 12 23 22"), points((2,26),(12,12),r=2.5),
                    mark("M18 17 28 27M18 27 28 17","red",3)),
    "clear": (wire("M3 19 9 8 21 25 29 11"),mark("M5 28 27 4","red",3)),
    "preview": (glass("M2 16Q16 -6 30 16Q16 38 2 16Z"),hot(oval(16,16,6))),
    "input": (wire(_SPLINE),points((4,21),(16,16),(28,11),r=3),line("M4 21 16 16 28 11","ink",1.4)),
    "more": (face(oval(6,16,3)),hot(oval(16,16,3)),face(oval(26,16,3))),
    "filters": (glass("M3 4H29L19 16V24L13 28V16Z"), line("M6 9H26","ink",1.8)),
    "complete": (line("M3 16 12 25 29 5","green",4),),
    "required": (line("M16 4V28M5.5 10 26.5 22M5.5 22 26.5 10","rim",3.6),),
}

_RULE_ALIAS = {
    "edge":"Single", "curve":"Feature",
    "Infer Curves": "Infer", "Single Curve":"Single", "Single Edge":"Single",
    "Connected Curves":"Connected", "Connected Edges":"Connected",
    "Tangent Curves":"Tangent", "Tangent Edges":"Tangent", "Chain Between":"Chain",
    "Feature Curves":"Feature", "Curves in Group":"Group", "Edge Loop":"Loop",
    "Outer Loop of Face":"Perimeter", "Region Boundary Curves":"Region Boundary",
    "Region boundary":"Region Boundary", "region_pick":"Region Boundary",
    "region":"Region Boundary", "Complete Section":"section", "Planar Face":"section_face",
    "Add or Remove Region":"region_toggle", "Single Face":"Faces", "Region Faces":"Region",
    "Adjacent Faces":"Adjacent only", "Face and Adjacent Faces":"Adjacent faces",
    "Body Faces":"All faces", "Tangent Region Faces":"Tangent region",
    "Single Body":"Body",
}
_OPTION_ALIAS = {
    "options":"selection_options", "back":"remove_last", "result":"preview",
    "show_result":"preview", "select_input":"input", "clear_path":"clear",
    "reverse_direction":"reverse",
}


def rule_key(rule, family="curve"):
    """Resolve stable data before labels. Edge Feature is a feature's edges."""
    if not isinstance(rule,str):
        return ""
    if rule == "Feature" and family in ("edge","edges","explicit","extract","surface"):
        return "Feature edges"
    if family in ("face","faces") and rule in ("Single","Tangent","Connected","Feature"):
        return "Faces" if rule == "Single" else rule + " faces"
    if rule in _RULE_ALIAS:
        return _RULE_ALIAS[rule]
    if rule in RULES:
        return rule
    return _TITLE_KEYS.get(rule.casefold(), "")


_TITLE_KEYS = {key.casefold():key for key in RULES}
_TITLE_KEYS.update({key.casefold():value for key,value in _RULE_ALIAS.items()
                    if key.casefold() not in _TITLE_KEYS})


@lru_cache(maxsize=320)
def _art(collection, key, dark):
    layers = {"rule":RULES, "option":OPTIONS, "type":TYPES, "scope":SCOPE,
              "surface":SURFACES, "curve":CURVES, "solid":SOLIDS,
              "shortcut":SHORTCUTS}[collection][key]
    return render_svg(svg_layers(_stack(layers), dark), f"{collection}/{key}")


def rule_icon(rule, dark=False, *, family="curve"):
    if family == "extract":
        if rule == "Edges":
            return filter_icon("edge",dark)
        if rule == "mirror/Bodies":
            return icon(rule,dark)
    key = rule_key(rule, family)
    return QIcon(_art("rule",key,bool(dark))) if key else QIcon()


def option_icon(key, dark=False):
    key = _OPTION_ALIAS.get(key,key)
    return QIcon(_art("option",key,bool(dark))) if key in OPTIONS else QIcon()


# Top filter and corresponding menu / QuickPick categories. A body symbol has
# no plus sign and a component symbol has no insert arrow: picking is passive.
TYPES = {
    "all": (line("M3 4H29L19 16V24L13 28V16Z"),mark("M3 28 29 3","rim",2.4)),
    "mixed": (glass("M2 6H16V20H2Z"),hot(oval(21,21,9)),line("M3 29 29 3","ink",2.4)),
    "body": (box(),),
    "solid": (metal("M3 8 12 3 29 8 18 14Z"),back("M18 14 29 8V23L18 29Z"),
              hot("M3 8 18 14V29L3 23Z"),line("M4 13 8 10M4 19 13 12M7 25 17 17M13 27 17 23","ink",1.4)),
    "sheet": (_band(_SHEET),wire("M3 18C14 9 18 22 29 14")),
    "feature": (box(16,21,13,6), drum(16,9,7,9)),
    "component": (box(16,8,7,6,hot),box(8,21,6,7),box(24,21,6,7)),
    "face": (box(16,16,13,12,glass),_trace("M3 10 16 3 29 10 16 17Z")),
    "edge": (line(_CUBE_EDGES,"blue",1.8),_trace("M2 10 16 17"),points((3,10),(16,17),r=3.1)),
    "curve": (wire(_SPLINE),points((3,23),(29,9),r=2.7)),
    "csys": (line("M16 16V3M16 16 3 26","blue",2.7),active("M16 16 29 24"),
             line("M12 8 16 3 20 8M4 19 3 26 10 27M27 17 29 24 22 25","ink",2.1)),
    "point": (wire("M3 16H29M16 3V29"),points((16,16),r=5)),
    "axis": (line("M5 27 10 22M13 19 19 13M22 10 27 5","rose",2.7),datum("M17 3 29 3 29 15Z")),
    "plane": (datum("M2 22 13 5 30 11 19 28Z"),line("M4 10 28 22","rose",1.9)),
    "direction": (wire("M4 27 28 4M16 4H28V16"),points((4,27),r=2.6)),
    "annotation": (line("M4 28 13 16"),glass("M9 4H30V20H9Z"),
                   line("M13 10H25M13 14H20"),points((4,28),r=2.7)),
    "auto": (_POINTER, wire("M24 6H30M24 12H28M24 18H26")),
}
SCOPE = {
    "all": (_NODES, points((7,7),(25,7),(7,25),(25,25),r=2.6)),
    "work": (box(), _ring(16,15,7), points((16,15),r=3.5)),
    "children": (wire("M16 10V17M7 24V17H25V24"),hot("M10 2H22V11H10Z"),
                 glass("M2 21H12V30H2ZM20 21H30V30H20Z")),
}

# A filter's subtype identifies a geometric class, not a creation command.
SURFACES = {
    "Plane": (_band("M2 22 12 6 30 10 20 26Z"), line("M7 14 25 18M11 24 21 8","blue",1.6)),
    "Cylinder": (drum(16,8,11,16,glass), line("M10 14V28M22 14V28","ink",1.5)),
    "Cone": (_band("M16 3 3 23Q16 34 29 23Z"),line(oval(16,23,13,5)),active("M16 3V23")),
    "Sphere": (glass(oval(16,16,13)),wire(oval(16,16,6,13)+oval(16,16,13,5))),
    "Torus": (Layer(oval(16,16,14,10),"cyan","blue",2),Layer(oval(16,15,7,4),"paper","ink",1.8),
              line("M7 8Q2 16 11 25M25 8Q30 16 21 25","blue",1.5)),
    "BSplineSurface": (glass(_SHEET),wire("M11 5Q7 17 11 24M21 8Q25 20 21 27M3 18C14 9 18 22 29 14")),
    "BezierSurface": (glass(_SHEET),line("M3 9 13 4 19 11 29 5M3 28 13 23 19 30 29 24"),
                      points((3,9),(13,4),(19,11),(29,5),r=2.6)),
    "SurfaceOfRevolution": (glass("M6 6Q16 19 4 25Q16 31 28 25Q16 19 26 6Z"),
                            _AXIS,active("M5 10A11 4 0 1 1 27 10L23 6")),
    "SurfaceOfExtrusion": (glass("M3 24Q9 15 18 26L29 13Q19 3 14 11Z"),active("M3 24Q9 15 18 26"),
                           wire("M16 18 27 3H20M27 3V10")),
    "OffsetSurface": (metal("M2 19Q12 10 30 20V26Q12 16 2 25Z"),
                      glass("M2 9Q12 0 30 10V16Q12 6 2 15Z"),mark("M16 23V5M12 10 16 5 20 10","rim",2)),
    "Other": (glass("M3 3Q9 10 17 5T29 9V25Q15 18 3 26Z"),points((8,14),(16,14),(24,14),r=2.7)),
}
CURVES = {
    "Line": (wire("M4 27 28 5"),points((4,27),(28,5),r=2.8)),
    "Arc": (wire("M3 24A17 17 0 0 1 29 10"),points((3,24),(29,10),r=2.6)),
    "Circle": (wire(oval(16,16,12)),points((16,16),r=2.6)),
    "Ellipse": (wire(oval(16,16,14,9)),points((8,16),(24,16),r=2.4)),
    "Parabola": (wire("M3 4Q16 52 29 4"),points((16,28),r=2.5)),
    "Hyperbola": (wire("M3 4Q23 16 3 28M29 4Q9 16 29 28"),points((13,16),(19,16),r=2.1)),
    "BSplineCurve": (wire(_SPLINE),points((4,21),(16,16),(28,11),r=2.8)),
    "BezierCurve": (line("M3 25 9 5H23L29 25"),wire("M3 25C9 5 23 5 29 25"),
                    hot("M6 2H12V8H6ZM20 2H26V8H20Z")),
    "OffsetCurve": (wire("M3 28Q5 6 27 5"),active("M12 29Q14 15 28 14")),
    "Other": (wire("M3 23Q11 7 17 16T29 6"),points((9,26),(16,26),(23,26),r=2.1)),
}
SOLIDS = {
    "single": (box(16,16,13,13,glass),),
    "multiple": (box(10,11,8,9),box(21,21,8,9,hot)),
}
for _key, _geometry in SURFACES.items():
    SOLIDS["contains:"+_key] = (_geometry, box(24,23,6,6,hot))


# Standalone pick buttons can ask for different elements of the same support.
# Show the element in context, including the direction of a plane or edge.
SHORTCUTS = {
    "corner": (wire("M5 4V26H29M5 26 21 10"), points((5,26), r=4)),
    "face_point": (_band("M2 24 10 6 30 9 22 27Z"), points((16,16), r=4.5)),
    "x_plane": (datum("M3 3 16 9V29L3 23Z"), active("M6 19H29L23 13M29 19 23 25")),
    "y_plane": (datum("M3 5H29V17H3Z"), active("M16 28V3L10 9M16 3 22 9")),
    "normal": (_band("M2 22 13 15 30 21 19 29Z"), active("M16 22V3L10 9M16 3 22 9"),
               points((16,22),r=2.7)),
    "opening": (box(), Layer(oval(16,10,7,3.8),"paper","rim",2.7)),
    "wall": (metal("M3 10 16 3 29 10 16 17Z"), glass("M3 10 16 17V29L3 22Z"),
             hot("M16 17 29 10V22L16 29Z")),
    "local_wall": (glass("M4 11 25 3V21L4 29Z"), hot("M13 14 23 10V20L13 24Z"),
                   points((18,17),r=2.5)),
    "tool_sheet": (metal("M3 17 13 12 29 16 19 21Z"), hot("M8 15V4L23 8V19Z"),
                   line("M8 15 23 19","rim",2.8)),
    "cutter": (_band(_SHEET), _trace("M10 2 18 29"), points((12,8),(16,24),r=2.7)),
    "fixed_face": (glass("M3 21H29V29H3Z"), _trace("M3 20H29"),
                   hot("M16 19 6 4H26Z"), line("M2 3H30")),
    "start": (wire(_SPLINE), points((5,20),r=4.2), _ring(28,10,2.6)),
    "end": (wire(_SPLINE), _ring(5,20,2.6), points((27,11),r=4.2)),
    "start_edge": (glass(_OUTER), _trace("M3 5V27"),points((3,16),r=3)),
    "end_edge": (glass(_OUTER), _trace("M29 5V27"),points((29,16),r=3)),
    "guide": (wire("M3 25 11 12M13 21 21 8M21 19 29 6"),_trace("M3 25Q14 18 21 19"),
              points((3,25),(21,19),r=2.6)),
    # Keep the construction lines subordinate even in monochrome.
    "primary": (wire("M10 4V28M22 4V28"), _trace("M2 10H30M2 22H30"),
                points((3,10),(3,22),r=2.5)),
    "cross": (wire("M4 10H28M4 22H28"), _trace("M10 2V30M22 2V30"),
              points((10,29),(22,29),r=2.5)),
    # Insert the current menu choice. The adjacent new-station command uses +.
    "station_add": (wire("M3 6H16M3 14H12M3 23H8"),
                    _trace("M28 5V23H14M20 17L14 23L20 29")),
    "station_new": (_band("M2 24L8 4H15C25 4 21 16 13 21Q9 24 2 24Z"),
                    line("M23 15V29M16 22H30","rim",3.8)),
}

# Legacy shortcuts have no command ID. Match only exact source captions, never
# the translated text, user labels or partial matches such as "Pick ...".
_SHORTCUT_GROUPS = {
    ("shortcut","corner"): ("Pick corner","Pick far corner"),
    ("shortcut","face_point"): ("Pick center on a face","Pick location on a face",
                                "Pick point on stationary plane","Pick point on target face"),
    ("shortcut","x_plane"): ("Pick X plane",),
    ("shortcut","y_plane"): ("Pick Y plane",),
    ("shortcut","normal"): ("Pick normal",),
    ("shortcut","opening"): ("Pick opening",),
    ("shortcut","wall"): ("Pick wall",),
    ("shortcut","local_wall"): ("Pick local wall",),
    ("shortcut","tool_sheet"): ("Pick tools",),
    ("shortcut","cutter"): ("Pick more cutters",),
    ("shortcut","fixed_face"): ("Pick stationary face","Pick station face"),
    ("shortcut","start"): ("Pick start / center","Pick start"),
    ("shortcut","end"): ("Pick end",),
    ("shortcut","start_edge"): ("Pick start edge",),
    ("shortcut","end_edge"): ("Pick end edge",),
    ("shortcut","guide"): ("Pick guide","Pick guides","Pick spine edge"),
    ("shortcut","primary"): ("Pick primary edges",),
    ("shortcut","cross"): ("Pick cross edges",),
    ("surface","Cylinder"): ("Pick shaft or bore wall",),
    ("surface","Plane"): ("Pick support face","Pick reference face","Pick fixed plane or face",
                          "Pick parting face","Pick flat face","Pick seat plane","Pick stop face"),
    ("curve","Circle"): ("Pick circular edge",),
    ("curve","Arc"): ("Pick last arc",),
    ("type","point"): ("Pick point","Pick reference point","Pick new location",
                       "Pick XY in view at current Z"),
    ("type","axis"): ("Pick axis",),
    ("type","plane"): ("Pick plane or face","Pick second plane","Pick end plane","Pick start plane"),
    ("type","sheet"): ("Pick sheet","Pick blank","Pick stock"),
    ("type","face"): ("Pick face","Pick a face","Pick face in view","Pick tool face","Select Face",
                      "Pick first face","Pick second face","Pick support"),
    ("type","feature"): ("Pick seed","Pick product","Pick source"),
    ("type","edge"): ("Pick edge","Pick an edge","Pick source edge","Pick seam"),
    ("type","curve"): ("Select Curve","Pick second path"),
    ("type","solid"): ("Pick target solid","Pick before solid"),
    ("type","body"): ("Pick body","Select Body","Pick object","Pick receiver"),
    ("type","component"): ("Pick part","Pick member"),
    ("type","mixed"): ("Select Object","Pick geometry","Select context"),
    ("solid","multiple"): ("Pick more bodies","Pick bodies in order","Pick targets"),
    ("rule","Faces"): ("Pick faces","Pick additional details"),
    ("rule","Feature"): ("Pick earlier features","Pick sections","Pick section"),
    ("rule","section_face"): ("Pick section face",),
    ("rule","Outer edges of faces"): ("Pick outer loop of a face",),
    ("rule","Single"): ("Pick edges","Pick section edges"),
    ("rule","Region"): ("Pick region","Pick Inside Region"),
    ("rule","Region Boundary"): ("Pick boundary","Select Boundary","Select Boundary Curves"),
    ("rule","Group"): ("Pick destinations",),
    ("option","target"): ("Pick again","Pick center","Pick Form Centre","Pick branch to keep"),
    ("option","more"): ("Pick more","Select More"),
    ("option","input"): ("Pick datum points","Pick multiple centres","Pick points to project"),
    ("option","clear"): ("Clear edges", "Clear chain", "Cancel chain", "Clear faces"),
    ("option","preview"): ("Review faces", "Inspect gashes", "Show failure data"),
    ("option","chain_between"): ("Add chain",),
}
_SHORTCUT_ART = {label: route for route, captions in _SHORTCUT_GROUPS.items() for label in captions}


def decorate_shortcut(button, family, key, dark=False):
    """Keep a role attached when the visible caption shortens or changes language."""
    button.setProperty("selectionFamily", family)
    button.setProperty("artKey", key)
    button.setProperty("selectionArtwork", "shortcut")
    refresh_artwork(button, dark)


def decorate_shortcuts(panel, dark=False):
    """Supply missing pick artwork without replacing explicit command actions."""
    from .selections import ObjectList
    from .station_art import decorate_controls
    for box in panel.findChildren(ObjectList):
        # Use the same insertion and order symbols for sheet, reference and
        # path lists. Leave specialized button actions and station state alone.
        if (box.add_button.text() == "+" and box.add_button.icon().isNull()
                and all(btn.icon().isNull() for btn in box.order_buttons)):
            decorate_controls(box, dark)
        remove = box.order_buttons[-1]
        if remove.icon().isNull() and remove.text() == "Remove":
            remove.setProperty("selectionFamily", "option")
            remove.setProperty("artKey", "remove_last")
            remove.setProperty("selectionArtwork", "shortcut")
            refresh_artwork(remove, dark)
    for button in panel.findChildren(QPushButton):
        if (not button.icon().isNull() or button.property("selectionArtwork")
                or button.property("command") or button.property("userLabel")):
            continue
        route = _SHORTCUT_ART.get(button.property("sourceCaption") or button.text())
        if route:
            decorate_shortcut(button, *route, dark)


def filter_icon(kind, dark=False, *, subtype=""):
    """Use exact category or subtype, or the source feature's real command."""
    if subtype:
        if kind == "feature":
            feature = icon(subtype, dark)
            if not feature.isNull():
                return feature
        if kind == "body" and subtype in ("solid","sheet"):
            return filter_icon(subtype,dark)
        if kind in ("face","sheet") and subtype in SURFACES:
            return QIcon(_art("surface",subtype,bool(dark)))
        if kind in ("curve","edge") and subtype in CURVES:
            return QIcon(_art("curve",subtype,bool(dark)))
        if kind == "solid" and subtype in SOLIDS:
            return QIcon(_art("solid",subtype,bool(dark)))
    return QIcon(_art("type",kind,bool(dark))) if kind in TYPES else QIcon()


_SPLINE_ENDS = {"Free":"free", "Position":"coincident", "Tangent":"smooth",
                "Curvature":"curvature", "Curvature derivative":"curvature_rate"}
_SPLINE_CHOICES = {"Through points":"spline", "By poles":"pole_spline",
                   "Chord":"spline_chord", "Centripetal":"spline_centripetal", "Uniform":"spline_uniform"}


def spline_icon(key, dark=False):
    """Use the sketch's same G0–G3 symbols on corresponding model splines."""
    if key == "Direction":
        return filter_icon("direction", dark)
    if key in _SPLINE_ENDS:
        from ui.sketch_tools.menus import method_icon
        return QIcon(method_icon(_SPLINE_ENDS[key], dark))
    return icon(_SPLINE_CHOICES.get(key,""), dark)


def _decorate(box, display, family, dark):
    """Install icons only; never emit a pick or alter the combo's data."""
    with QSignalBlocker(box):
        for row in range(box.count()):
            key = box.itemData(row)
            if display == "rule":
                plate = rule_icon(key,dark,family=family)
            elif display == "spline":
                plate = spline_icon(key,dark)
            elif display == "actions":
                choices = box.property("artKeys")
                plate = icon(choices[row],dark) if row < len(choices) else QIcon()
            elif display == "scope":
                plate = QIcon(_art("scope",key,bool(dark))) if key in SCOPE else QIcon()
            elif display == "subtype":
                plate = filter_icon(family,dark,subtype=key) if key is not None else filter_icon("mixed",dark)
            else:
                plate = filter_icon(key,dark)
            if not plate.isNull() and box.itemIcon(row).cacheKey() != plate.cacheKey():
                box.setItemIcon(row,plate)


def decorate_rules(box, dark=False, *, family="curve"):
    box.setProperty("selectionArtwork","rule")
    box.setProperty("selectionFamily",family)
    box.setIconSize(QSize(19,19))
    _decorate(box,"rule",family,dark)


def decorate_spline(box, dark=False):
    box.setProperty("selectionArtwork","spline")
    box.setIconSize(QSize(19,19))
    _decorate(box,"spline","",dark)


def decorate_button(button, key, dark=False):
    button.setProperty("selectionArtwork","button")
    button.setProperty("artKey",key)
    button.setIcon(icon(key,dark))


def decorate_rule_button(button, key, dark=False, *, family="curve"):
    """Legacy pick shortcuts use the same geometry as the selection menu."""
    if family == "section" and key in ("region_toggle", "region_remove"):
        # Both actions share one line in the narrow floating command window.
        button.setStyleSheet("QPushButton {padding:4px 2px; font-size:12px;}")
    button.setProperty("selectionArtwork","ruleButton")
    button.setProperty("artKey",key)
    button.setProperty("selectionFamily",family)
    refresh_artwork(button, dark)


def decorate_station(button, key, dark=False):
    """Assign a station role directly, independent of the current growth rule."""
    button.setProperty("selectionArtwork", "stationButton")
    button.setProperty("artKey", key)
    refresh_artwork(button, dark)


def decorate_actions(box, keys, dark=False):
    """Add art to fixed-order menus whose currentIndex() carries the choice."""
    box.setProperty("selectionArtwork","actions")
    box.setProperty("artKeys",list(keys))
    _decorate(box,"actions","",dark)


def decorate_filters(box, dark=False, *, subtype_of="", scope=False):
    mode = "subtype" if subtype_of else "scope" if scope else "filter"
    box.setProperty("selectionArtwork",mode)
    box.setProperty("selectionFamily",subtype_of)
    box.setIconSize(QSize(16,16))
    _decorate(box,mode,subtype_of,dark)


def refresh_artwork(widget, dark):
    mode = widget.property("selectionArtwork")
    # The active collector keeps its yellow background in both themes.
    # Region actions retain the two-tone plate used by the matching toolbar.
    if (mode in ("stationButton", "shortcut", "ruleButton") and widget.property("keepContrast")
            and widget.property("artKey") not in ("region_pick", "region_toggle")):
        dark = False
    if mode == "panel":
        widget.refresh_artwork(dark)
    elif mode == "stationList":
        widget.station_art.refresh(dark)
    elif mode == "stationButton":
        plate = _art("shortcut", widget.property("artKey"), bool(dark))
        if widget.icon().cacheKey() != plate.cacheKey():
            widget.setIcon(QIcon(plate))
    elif mode == "shortcut":
        plate = _art(widget.property("selectionFamily"),widget.property("artKey"),bool(dark))
        if widget.icon().cacheKey() != plate.cacheKey():
            widget.setIcon(QIcon(plate))
    elif mode in ("button","ruleButton"):
        key = widget.property("artKey")
        plate = (rule_icon(key,dark,family=widget.property("selectionFamily"))
                 if mode=="ruleButton" else icon(key,dark))
        if widget.icon().cacheKey() != plate.cacheKey():
            widget.setIcon(plate)
    elif mode:
        _decorate(widget,mode,widget.property("selectionFamily"),dark)
