"""Original 32-unit technical drawings for the command catalog.

Each plate is painted back to front. The selected material is orange, reference
geometry is cyan or rose, and graphite outlines carry the shape in grayscale.
Geometry is in icon coordinates, independent of model state and UI placement.
"""

from typing import NamedTuple


class Layer(NamedTuple):
    path: str
    fill: str = "none"
    stroke: str = "ink"
    width: float = 1.35


ART = {}
FAMILIES = {}


def _layers(parts):
    for part in parts:
        if isinstance(part, Layer):
            yield part
        else:
            yield from _layers(part)


def register(family):
    def draw(key, *parts):
        if key in ART:
            raise ValueError(f"Duplicate icon definition for {key}")
        ART[key] = tuple(_layers(parts))
        FAMILIES[key] = family
    return draw


def line(d, color="ink", width=1.9):
    return Layer(d, "none", color, width)


def hot(d):
    return Layer(d, "orange", "rim")


def wire(d):
    return line(d, "blue", 2.3)


def active(d):
    return line(d, "rim", 2.6)


def face(d):
    return Layer(d, "top")


def metal(d):
    return Layer(d, "side")


def back(d):
    return Layer(d, "shade")


def glass(d):
    return Layer(d, "cyan", "blue")


def datum(d):
    return Layer(d, "pink", "rose")


def mark(d, color="ink", width=2.3):
    # A paper keyline keeps the operation legible over a dark edge.
    return line(d, "paper", width + 2.1), line(d, color, width)


def oval(x, y, rx, ry=None):
    if ry is None:
        ry = rx
    return f"M{x-rx} {y}a{rx} {ry} 0 1 0 {2*rx} 0a{rx} {ry} 0 1 0 {-2*rx} 0Z"


def points(*coords, r=2):
    return hot("".join(oval(x, y, r) for x, y in coords))


def box(x=16, y=16, r=13, h=12, top=face):
    """An axonometric prism about (x,y) with independently shaded faces."""
    a = x-r
    t = y-h//2
    s = (r+1)//2
    return (
        metal(f"M{a} {t}l{r} {s}v{h}l{-r} {-s}Z"),
        back(f"M{x} {t+s}l{r} {-s}v{h}l{-r} {s}Z"),
        top(f"M{a} {t}l{r} {-s} {r} {s} {-r} {s}Z"),
    )


def drum(x, y, r, h, top=hot):
    t = (r+1)//2
    return (
        metal(f"M{x-r} {y}v{h}a{r} {t} 0 0 0 {r*2} 0v{-h}Z"),
        Layer(f"M{x+r//3} {y}v{h+t-1}q{r-r//3} -1 {r-r//3} {-t+1}v{-h}Z", "shade", "none"),
        top(oval(x, y, r, t)),
    )


def prism(top=hot):
    return box(top=top)


def tile(x, y, r=5, paint=hot):
    t = (r+1)//2
    return paint(f"M{x-r} {y}l{r} {-t} {r} {t} {-r} {t}Z")


def triad(x, y, r=12):
    return (
        line(f"M{x} {y}l{r} {r//2}m-4 1 4-1-1-4", "red", 2.2),
        line(f"M{x} {y}l{-r} {r//2}m4 1-4-1 1-4", "green", 2.2),
        wire(f"M{x} {y}v{-r}m-3 4 3-4 3 4"),
    )


# Operation signs are reused only for the corresponding action.
MOVE = mark("M22 13v16m-3-3 3 3 3-3M19 16l3-3 3 3M14 21h16m-3-3 3 3-3 3M17 18l-3 3 3 3")
PLUS = mark("M23 15v14M16 22h14", "green", 3.1)
CROSS = mark("M17 17l12 12m0-12L17 29", "red", 3)
CHECK = mark("M13 22l5 6 12-14", "green", 3.2)
OUT = mark("M14 23h15l-6-6m6 6-6 6", "blue", 2.8)
IN = mark("M30 23H15l6-6m-6 6 6 6", "blue", 2.8)
SWAP = mark("M13 18h16l-4-4m4 10H13l4 4", "blue")
GROW = mark("M14 29 29 14h-7m7 0v7M14 22v7h7")
UP = mark("M23 18V2l-5 5m5-5 5 5", "blue", 2.6)
DOWN = mark("M22 2v15l-5-5m5 5 5-5", "blue", 2.6)
PEN = (hot("M11 29l2-7L25 10l5 5-12 12Z"), line("M13 22l5 5M22 13l5 5"))
LENS = (Layer(oval(20, 19, 6), "cyan", "ink", 2), line("M24 24l5 5", "ink", 3.7))
EYE = (face("M8 23Q19 10 30 23Q19 35 8 23Z"), Layer(oval(19, 23, 3), "blue"))
PIVOT = mark("M12 23a8 8 0 1 1 7 6M12 16v7h6", "blue")
PAGE = (face("M5 2h15l6 6v21H5Z"), metal("M20 2v7h6Z"))
CUBE = box(12, 12, 10, 9, hot)
PART = box(11, 16, 9, 10, hot)
BLOCK = box()
PLATE = box(16, 20, 14, 6)
PATCH = "M2 10C12 -2 18 17 30 6L25 23C15 34 10 14 2 27Z"
SHEET = glass(PATCH)
RAIL = "M3 24C12 -4 19 36 29 6"
SPLINE = wire(RAIL)
SEAM = line("M14 6l-2 19", "ink", 1.5)
MIRROR = datum("M14 6l5-4v24l-5 4Z")
FRAME = line("M2 10V3h7m14 0h7v7M2 22v7h7m14 0h7v-7")
GAUGE = mark("M3 25h26M7 22l-4 3 4 3m18-6 4 3-4 3", "blue", 1.8)
CHAIN = (line("M12 21l8-10", "blue", 3),
         line("M11 15l-6 6a5 5 0 0 0 7 7l6-6M14 10l6-6a5 5 0 0 1 7 7l-6 6", "ink", 3))
LINK = mark("M18 18l-5 5a4 4 0 0 0 6 5l4-4M20 17l4-4a4 4 0 0 1 5 6l-4 4M18 24l6-6", "blue", 2.1)

draw = register("Datum and coordinates")
draw("plane", Layer("M2 16 16 7 30 16 16 25Z", "pink", "rose", 2.1))
draw("point",
     line("M2 16h9m10 0h9M16 2v9m0 10v9", "ink", 2.3),
     datum(oval(16, 16, 6.5)),
     points((16, 16), r=2.6))
draw("axis", line("M3 29l6-6m3-3 2-2m3-3 6-6m3-3 3-3", "rose", 3.6),
     line("M2 21l9 9M21 2l9 9", "ink", 1.9))
draw("csys", datum("M4 19 15 13 26 19 15 25Z"), datum("M15 19V7l10 5v12Z"),
     glass("M15 19V7L5 13v12Z"), triad(15, 19, 14))
draw("wcs", triad(16, 18, 14), points((16, 18), r=2.8))
draw("align", PLATE, triad(16, 17, 11))
draw("reset", triad(15, 15, 8), line("M4 11a13 13 0 1 1 0 11M4 4v7h7", "blue", 2.5))
draw("savewcs", triad(13, 16, 11), face("M15 16h11l4 4v10H15Z"), metal("M19 16v5h6v-5ZM18 30v-6h9v6Z"))
draw("convert", triad(9, 22, 7), triad(23, 10, 7), line("M3 12V6h9l-3-3M29 20v6h-9l3 3"))
draw("offsetplane", datum("M2 21 15 14 30 21 17 28Z"), datum("M2 10 15 3 30 10 17 17Z"),
     mark("M17 23V8l-3 4m3-4 3 4", "blue", 2))
draw("angled", datum("M2 23h19l9-6H11Z"), glass("M2 23 11 17 12 2 3 8Z"),
     active("M10 19Q13 8 23 13m-2-5 2 5-5 1"))
draw("translate",
     datum("M2 17 15 10 29 17 16 24Z"),
     mark("M16 3v26M3 16h26M12 7l4-4 4 4M12 25l4 4 4-4M7 12l-4 4 4 4M25 12l4 4-4 4"))
draw("rotate", datum("M8 7l12-5v21L8 29Z"), mark("M7 11a13 6 0 1 0 13-1M20 5v5l4 4", "blue"))
draw("resize", datum("M2 20 19 10 30 16 13 26Z"), mark("M6 21 27 6h-7m7 0v7M6 14v7h7"))
draw("grid",
     datum("M2 16 16 6 30 16 16 26Z"),
     line("M7 13l14 10M12 9l14 10M7 19 21 9M12 23l14-10", "rose", 1.3))
draw("geometry_plane", box(16, 19, 10, 9), datum("M1 12 15 4 31 12 17 20Z"), points((8, 12), (19, 8), (19, 16)))
draw("geometry_axis",
     drum(16, 11, 10, 12, face),
     line(oval(16, 11, 5, 2.5)),
     mark("M16 2v13m0 4v3m0 4v4", "rose"))
draw("geometry_point", PLATE, mark("M15 2v20M6 11h18", "blue", 1.9), points((15, 11), r=3.6))
draw("geometry_csys", box(13, 17, 11, 11), triad(23, 12, 7), points((23, 12)))
draw("print_csys", PLATE, line("M6 17l14 7M11 14l14 7", "blue", 1.3), triad(9, 13, 7), UP)

draw = register("Sketch")
draw("sketch", face("M3 5h21v21H3Z"), wire("M7 20V9h6a6 6 0 0 1 0 12Z"), PEN)
draw("line", wire("M4 26 28 6"), points((4, 26), (28, 6), r=2.8))
draw("rectangle", glass("M4 7h24v18H4Z"), points((4, 7), (28, 25)))
draw("circle", wire(oval(16, 16, 12)), points((16, 16), (27, 11)))
draw("arc", wire("M4 24A14 14 0 0 1 28 10"), points((4, 24), (13, 6), (28, 10)))
draw("slot", glass("M3 16a7 7 0 0 1 7-7h12a7 7 0 0 1 0 14H10a7 7 0 0 1-7-7Z"),
     line("M2 16h28", "ink", 1.3), points((10, 16), (22, 16)))
draw("polyline", wire("M4 26 10 6 21 20 28 8"), points((4, 26), (10, 6), (21, 20), (28, 8)))
draw("sketch_profile", wire("M4 26V13A9 9 0 0 1 13 4H28"),
     line("M28 4V25H16", "ink", 2.2), points((4,26),(4,13),(13,4),(28,4),(16,25)))
draw("quick_trim", wire("M3 10H29M3 23H29"), line("M11 30 13 23M17 10 19 2","ink",2.6),
     line("M13 22 17 11","red",2.6), line("M20 14 28 21M20 21 28 14","red",2.2))
draw("quick_extend", wire("M3 6H29"), line("M5 28 13 18","ink",3.2),
     active("M13 18 23 6M16 7 23 6 24 13"), points((5,28),(13,18)))
draw("spline", SPLINE, points((3, 24), (10, 14), (21, 18), (29, 6)))
draw("sketch_point", wire("M6 6 26 26M6 26 26 6"), points((16, 16), r=3.5))
draw("sketch_ellipse",
     wire(oval(16, 16, 13, 8)),
     line("M16 4v24M3 16h26", "ink", 1.2),
     points((16, 8), (29, 16)))
draw("polygon", glass("M3 16 9 5H23L29 16 23 27H9Z"), line(oval(16, 16, 8), "blue", 1.2), points((16, 16)))
draw("pole_spline", line("M3 26 10 4 21 28 29 6", "ink", 1.4), wire("M3 26C10 4 21 28 29 6"),
     points((3, 26), (10, 4), (21, 28), (29, 6)))
draw("sketch_conic", line("M3 26 16 4 29 26", "ink", 1.3), wire("M3 26Q16 4 29 26"), points((16, 4), (16, 15)))
draw("finish_sketch", glass("M3 4h19v18H3Z"), line("M6 16l4-8 8 5"), CHECK)
draw("cancel_sketch", glass("M3 4h19v18H3Z"), line("M6 16l4-8 8 5"), CROSS)
draw("rapid_dimension", wire("M3 25 12 13 28 25"), line("M3 4v17M28 4v17M3 8h25m-21-3-4 3 4 3m17-6 4 3-4 3"),
     hot("M17 12h6l-6 8h5L11 30l3-8h-4Z"))
draw("sketch_navigator",
     face("M3 3h26v26H3Z"),
     line("M4 9h24M9 9v20M13 15h11M13 23h11"),
     wire("M5 19l4-6m-4 13q2-6 5-2"))
draw("sketch_axes", wire("M7 2v23h23M3 7l4-5 4 5m14 13 5 5-5 5"), points((7, 25)), line("M13 19 21 6 27 19Z"))
draw("sketch_grid", line("M2 6h28M2 16h28M2 26h28M6 2v28M16 2v28M26 2v28", "blue", 1.5),
     wire("M6 16V6h10"), points((6, 6), (16, 16), (26, 26)))
draw("sketch_constraints", wire("M4 5V27H29"), line("M6 17H15V26", "ink", 2.4),
     glass(oval(21, 10, 7)), hot(oval(21, 10, 3)), points((4, 27)))

draw = register("Modeling")
draw("block", box(16, 16, 14, 9))
draw("cylinder", drum(16, 8, 11, 16, face))
draw("cone", metal("M4 23 16 3 28 23A12 6 0 0 1 4 23Z"), back("M16 3 28 23Q27 28 19 29Z"),
     line("M4 23Q16 14 28 23", "ink", 1))
draw("sphere", Layer(oval(16, 16, 13), "shade", "ink", 2), Layer(oval(14, 14, 10.5), "side", "none"),
     Layer(oval(11, 10, 5, 4), "top", "none"))
draw("extrude",
     box(16, 19, 12, 10, glass),
     wire("M4 14v10l12 6 12-6V14"),
     mark("M16 16V2l-5 6m5-6 5 6", "blue", 2.5))
draw("revolve", metal("M5 8Q15 15 26 8V14Q20 17 20 22V26Q16 29 10 26V22Q10 16 5 14Z"),
     glass(oval(15.5, 8, 10.5, 4.5)), wire("M15 2v28"), mark("M7 19a12 5 0 1 0 17-1l1 4m-1-4 5-1", "rim", 2))
BORE = (back(oval(16, 10, 6.7, 3.8)), hot("M9.3 10a6.7 3.8 0 0 1 13.4 0Q16 7 9.3 11Z"))
draw("hole", BLOCK, BORE)
draw("threaded_hole", metal("M2 9H10V23L16 27 22 23V9H30V29H2Z"),
     hot("M10 9V23L16 27 22 23V9Z"), back(oval(16, 9, 6, 4)), line("M9 17 23 13M9 22 23 18M12 25l10-3"))
draw("thread", drum(16, 7, 10, 18, face), active("M6 12q7 8 20 1M6 17q7 8 20 1M6 22q7 8 20 1"))
draw("boolean", box(11, 12, 9, 10), drum(21, 15, 8, 10, hot), line("M13 15v4l7-4v-4", "rim"))
draw("trim", box(13, 16, 11, 11), glass("M12 8 23 2 23 24 12 30Z"), hot("M12 14 23 8v11l-11 6Z"),
     line("M25 9l5 3v10l-5 3", "shade", 1.5))
draw("split", box(9, 20, 7, 12, face), box(23, 11, 7, 12, face), datum("M11 10 21 15 21 29 11 24Z"))
draw("divide_face", box(16, 16, 14, 9), hot("M2 12 16 5 16 19Z"), wire("M16 3V22"))
# Tangent arc, bevel and two-surface transition have different outer contours.
ROUND_SIDE = metal("M2 8H9A12 12 0 0 1 21 20V29H2Z")
ROUND_TOP = face("M2 8 11 3H18L9 8Z")
ROUND_END = back("M21 20 30 15V24L21 29Z")
ROUND_BAND = hot("M9 8 18 3A12 12 0 0 1 30 15L21 20A12 12 0 0 0 9 8Z")
BEVEL_SIDE = metal("M2 11H10L20 21V27H2Z")
BEVEL_BAND = hot("M10 11 20 4 30 14 20 21Z")
ROUND = (ROUND_SIDE, ROUND_TOP, ROUND_END, ROUND_BAND)
BEVEL = (BEVEL_SIDE, face("M2 11 12 4H20L10 11Z"), back("M20 21 30 14V20L20 27Z"), BEVEL_BAND)
draw("fillet", ROUND)
draw("chamfer", BEVEL)
draw("face_blend", metal("M2 7 11 2V14L2 19Z"), metal("M14 28 23 23H30L21 28Z"),
     hot("M2 19 11 14Q11 23 23 23L14 28Q2 28 2 19Z"), line("M6 17Q6 25 18 26", "rim", 1.1))
draw("mirror", MIRROR, metal("M2 9 11 14V25L2 20Z"), hot("M30 9 21 14V25L30 20Z"))
draw("pattern", PLATE, drum(8, 17, 4, 4), drum(16, 13, 4, 4), drum(24, 17, 4, 4), drum(16, 21, 4, 4))
draw("sweep", metal("M3 22Q4 3 27 3L29 13Q16 12 14 27Z"), hot("M3 22 9 19 16 23 14 29 6 29Z"),
     wire("M10 24Q12 8 30 8"))
draw("tube", metal("M2 22Q4 3 26 3Q31 6 28 14Q17 12 15 24Z"), metal(oval(8.5, 23, 6.5, 6)),
     hot(oval(8.5, 23, 3, 3)))
draw("draft_body", metal("M3 22 8 8 16 5 24 8 29 22 16 29Z"), hot("M16 12 24 8 29 22 16 29Z"),
     face("M8 8 16 4 24 8 16 12Z"), line("M3 7v11M3 7h5", "blue", 1.4))
draw("draft", metal("M2 8 17 14 21 28 2 22Z"), face("M2 8 12 3 27 9 17 14Z"),
     hot("M17 14 27 9 30 23 21 28Z"), line("M17 14v16M17 24h5", "blue", 1.5))
draw("shell", box(16, 16, 11, 16), back("M8 8 16 4 24 8 16 12Z"), hot("M5 8 16 14V30L5 24ZM8 13V22L14 25V16Z"))
draw("thin_extrude", metal("M3 10 13 5V21L3 26Z"), back("M13 5 26 11V26L13 20Z"),
     hot("M3 10 13 5 29 12 26 14 13 8 6 12Z"), wire("M4 26 13 21 27 28"))
draw("rib", PLATE, metal("M5 17V6L17 2V14Z"), hot("M11 8 14 7 25 18 22 20Z"), metal("M11 8V16L22 20Z"))
draw("groove",
     drum(16, 20, 11, 4, face),
     drum(16, 14, 7, 6, face),
     hot("M9 13v7q7 6 14 0v-7Z"),
     drum(16, 7, 11, 6, face))
draw("emboss", PLATE, metal("M5 11 16 17V23L5 17Z"),
     back("M16 17 22 14V20L16 23ZM16 11 22 8V14L16 17Z"),
     hot("M5 11 16 5 22 8 16 11 22 14 16 17Z"))
draw("pocket", metal("M2 12 11 5H30V19L21 27H2Z"), face("M2 12 11 5H30L21 13H2Z"),
     back("M5 14 12 8H26L19 18H5Z"), hot("M5 18 12 12H23L18 18Z"), line("M21 20v7"))
draw("slot_cut",
     box(16, 18, 14, 7),
     back("M6 17 19 8Q26 7 26 12L12 20V26L6 23Z"),
     hot("M6 20 22 10Q26 9 26 12L12 23Z"))
draw("boss", PLATE, drum(16, 9, 8, 9), back(oval(16, 9, 3, 1.6)))
draw("offset_emboss", PLATE, tile(12, 10, 10, glass), tile(20, 5, 7), mark("M11 19 25 7h-6m6 0v6", "blue", 2.1))
draw("emboss_body", drum(16, 9, 12, 13, face), hot("M7 15q5 5 12 3v8q-8 1-12-3Z"), line("M19 18l3-2v7l-3 3"))
draw("move_body", box(12, 12, 10, 9), MOVE)
draw("body_pattern", box(9, 9, 7, 7), box(23, 9, 7, 7), box(9, 23, 7, 7, hot), box(23, 23, 7, 7))
draw("geometry_pattern", datum("M2 8 8 5 14 8 8 11ZM18 8 24 5 30 8 24 11Z"),
     wire("M3 22Q9 13 14 25M18 22Q24 13 29 25"), points((8, 18), (23, 18)))
draw("pattern_face", BLOCK, hot("M5 13l3 2v8l-3-2ZM10 16l3 2v8l-3-2ZM19 18l3-2v8l-3 2ZM24 15l3-2v8l-3 2Z"))
draw("scale_body",
     line("M2 9 16 2 30 9V23L16 30 2 23ZM2 9l14 7 14-7M16 16v14", "blue", 1.3),
     box(10, 19, 7, 6, hot),
     GROW)
draw("offset_body", box(14, 19, 10, 9, hot), line("M2 11 14 4 27 11V24L14 31 2 24Z", "blue", 1.6), UP)
draw("extract_geometry", box(13, 19, 11, 10), line("M5 14 12 8M21 15 28 9", "blue", 1.5),
     hot("M9 8 19 2 30 7 20 13Z"), mark("M19 21 29 12h-5m5 0v5", "blue", 2))
draw("isolate_geometry",
     box(16, 16, 8, 8, hot),
     line("M3 4l4 4M29 4l-4 4M3 28l4-4M29 28l-4-4M1 16h3M28 16h3M16 2v3M16 27v3", "blue", 2.3))
draw("delete_body", box(12, 12, 10, 9), CROSS)
draw("show_body", box(12, 12, 10, 9), EYE)
draw("imported", box(12, 12, 10, 9), DOWN)
draw("linked", box(12, 12, 10, 9), LINK)

draw = register("Direct editing")
draw("move_face", prism(), MOVE)
draw("offset_region", box(14, 18, 12, 10), hot("M3 13 8 10 16 14 11 17Z"), mark("M9 12V2L5 6M9 2l4 4", "blue"))
draw("replace_face", prism(), SWAP)
draw("delete_face", prism(), CROSS)
draw("resize_hole", metal("M2 4H30V28H2Z"), hot(oval(16, 16, 10)), back(oval(16, 17, 7)),
     mark("M6 23 26 9H20m6 0-1 6M7 17l-1 6h6", "blue", 2.4))
draw("resize_slot", metal("M2 17 18 6 30 13 14 24Z"), hot("M7 15 19 9Q26 8 24 14L13 20Q5 21 7 15Z"), GAUGE)
draw("resize_blend",
     ROUND_SIDE,
     active("M9 8A12 12 0 0 1 21 20"),
     mark("M8 21 26 3h-7m7 0v7", "blue"),
     points((8, 21)))
draw("resize_chamfer", BEVEL_SIDE, active("M10 11 20 21"), mark("M12 4 27 19m-15-9V4h6m3 15h6v-6", "blue"))
draw("replace_blend", ROUND_TOP, ROUND_BAND, ROUND_END, SWAP)
draw("reorder_blends", hot("M3 13V8Q3 2 10 2H18V6H10Q7 6 7 9V13ZM29 19v5q0 6-7 6h-8v-4h8q3 0 3-3v-4Z"),
     line("M11 21V10l-3 3M20 11v11l3-3", "blue", 2.5))
draw("resize_pattern",
     PLATE,
     points((6, 17), (16, 17), (26, 17), r=3),
     mark("M5 8h22l-3-3m3 3-3 3M8 5 5 8l3 3"))
draw("pull_face", PLATE, metal("M6 18V8l10-5 10 5v10l-10 5Z"), tile(16, 8, 10), UP)
draw("radiate_face", drum(13, 10, 10, 12, face), hot("M13 15q7 0 10-5v12q-3 5-10 5Z"),
     mark("M17 19h13l-4-4m4 4-4 4M19 13l8-8h-4m4 0v4"))
draw("edit_cross_section",
     metal("M2 12 18 3 29 9V21L13 30 2 24Z"),
     hot("M2 12 13 18V30L2 24ZM5 17v5l5 3v-5Z"),
     PEN)
draw("move_edge", metal("M4 15 23 4V17L4 28Z"), face("M4 15 23 4 30 8 11 19Z"),
     line("M4 15 23 4", "rim", 3.5), points((4, 15), (23, 4), r=3.1), MOVE)
draw("offset_edge", BLOCK, active("M3 10 16 17 29 10"), wire("M3 5 16 12 29 5"), DOWN)
draw("recognize_chamfers", BEVEL, LENS)
draw("recognize_notch_blends", metal("M2 5h7v8q0 6 6 6t6-6V5h8v23H2Z"), active("M9 13q0 6 6 6t6-6"), LENS)
draw("optimize_face", glass("M2 12 11 6 18 8 24 4 30 10 16 20Z"), line("M11 6 16 20 18 8 24 14"), CHECK)
draw("adaptive_shell", metal("M3 5h5v16q8 8 16 0V5h5v19Q16 35 3 24Z"), active("M8 10v11q8 8 16 0V10"),
     mark("M16 5v12l-3-4m3 4 3-4", "blue", 2))
draw("shell_faces", box(16, 16, 12, 15), hot("M16 15 28 9V24L16 30Z"), back("M19 17 25 14v8l-6 3Z"))
draw("copy_face", tile(12, 10, 10, face), tile(20, 21, 10), line("M2 11v8l6 3"))
draw("group_faces", FRAME, tile(11, 13, 8), tile(21, 19, 8, glass))
draw("mirror_face", MIRROR, face("M2 7l9 5v8l-9 5Z"), hot("M30 7l-9 5v8l9 5Z"))
draw("classic_pattern_face",
     tile(8, 16),
     tile(16, 10),
     tile(24, 16),
     tile(16, 22),
     line("M2 9l12-7M18 30l12-7"))
draw("cut_face",
     tile(16, 10, 14),
     line("M5 11 23 24M27 11 9 24", "ink", 2.2),
     face(oval(7, 25, 4)+oval(25, 25, 4)))
draw("paste_face", metal("M5 6h21v23H5Z"), face("M10 9V4h4V2h4v2h4v5Z"), tile(16, 19, 9))
draw("make_coplanar", line("M2 22H30", "blue"), metal("M3 13h10v8H3Z"), hot("M18 9h11v12H18Z"))
draw("make_coaxial", metal(oval(8, 16, 6, 10)), hot(oval(24, 16, 6, 10)), mark("M1 16h30", "blue", 1.9))
draw("make_tangent", metal(oval(14, 13, 10)), active("M2 28 30 19"))
draw("make_symmetric", line("M16 2v28", "blue"), hot("M2 24 12 6v18ZM30 24 20 6v18Z"))
draw("make_parallel", line("M3 27 15 5", "ink", 3.8), active("M17 27 29 5"))
draw("make_perpendicular", line("M4 4v23h25", "ink", 3), active("M4 18h9v9"))
draw("relate_offset", line("M2 15 22 4M10 28 30 17"), active("M13 10l7 13m-7-2 7 2 2-6M10 16l3-6 6 2"))

draw = register("Curve")
# Standalone curves have an oblique reference frame. Sketch primitives stay planar.
BASE = line("M2 20 12 28 30 18", "shade", 1.6)
XY = line("M4 3V27H29", "ink", 1.4)
draw("curve_line", BASE, wire("M4 18 27 3"), points((4, 18), (27, 3), r=2.5))
draw("curve_arc", BASE, wire("M3 15Q12 -6 29 12"), points((3, 15), (29, 12)))
draw("curve_circle", BASE, wire(oval(16, 12, 13, 8)), points((16, 12)))
draw("ellipse",
     wire("M5 14a14 8-31 1 0 22 4A14 8-31 1 0 5 14Z"),
     line("M3 24 29 8"),
     points((10, 20), (22, 12)))
draw("studio_spline",
     wire("M3 22C5 3 16 5 16 16S28 30 29 8"),
     line("M8 4 20 13M14 19 26 28"),
     points((3, 22), (16, 16), (29, 8)))
draw("helix",
     line("M16 1v30", "shade", 1.4),
     wire("M5 28c0-10 22-3 22-11S5 17 5 22 27 17 27 9 5 9 5 14 27 9 27 3"))
draw("point_set", points(*[(x, y) for x in (5, 16, 27) for y in (6, 16, 26)], r=2.3))
draw("text_curve", wire("M2 25Q15 11 30 24"), line("M4 8 15 4M9 6l4 11M18 6l11 4M24 8l-4 10", "ink", 2.6))
draw("law_curve", XY, wire("M4 15Q10-5 16 15T28 15"), points((10, 5), (22, 25)))
draw("parabola", XY, wire("M6 4Q16 46 28 4"), points((17, 17)))
draw("hyperbola", line("M2 16h28M16 2v28", "shade", 1.5), wire("M8 3Q20 16 8 29M24 3Q12 16 24 29"))
draw("conic", metal("M16 3 4 25Q16 32 28 25Z"), datum("M2 14 19 8 30 12 14 19Z"), active("M10 15Q16 10 22 14"))
draw("curve_point", SPLINE, points((16, 16), r=4))
draw("blend_curve", line("M4 29V4H29", "shade", 1.4), wire("M4 29V19M19 4H29"), active("M4 19Q4 4 19 4"))
draw("arc_length",
     wire("M4 23Q16 1 28 23"),
     line("M2 17Q16-7 30 17M2 12v5h5m18 0h5v-5"),
     points((4, 23), (28, 23)))
draw("extract_edge", box(14, 20, 11, 9), active("M3 16l11 6"), wire("M6 4l11 6"), line("M10 14l3-5m0 0-4 1"))
draw("iso_curve", SHEET, wire("M9 7 8 23M17 10 14 23M24 10 20 26"))
draw("section_curve",
     metal("M3 24Q5 7 16 6Q27 5 29 24Z"),
     datum("M2 16 16 10 30 16 16 23Z"),
     active(oval(16, 16, 9, 4)))
draw("curve_on_surface", SHEET, active("M3 21C13 26 12 2 27 15"), points((4, 21), (27, 15)))
draw("offset_in_face", SHEET, line("M3 13Q13 5 26 19"), active("M3 18Q13 10 26 24"))
draw("wrap_curve", drum(16, 8, 11, 15, face), wire("M3 14C14 31 29 12 27 14"), points((5, 16), (27, 14)))
draw("mirror_curve", MIRROR, wire("M2 6Q18 14 3 25"), active("M30 6Q14 14 29 25"))
draw("scale_curve", wire("M2 29Q2 4 29 3"), line("M3 29Q3 16 16 16"), GROW)
draw("offset_3d", BASE, wire("M3 14Q14 2 28 11"), active("M3 21Q14 9 28 18"), line("M10 9V3m-3 3 3-3 3 3"))
draw("bridge", line("M2 25 7 13M24 18 30 6"), wire("M7 13C13-3 17 35 24 18"), points((7, 13), (24, 18)))
draw("project_curve",
     PLATE,
     wire("M3 8Q14-2 25 7"),
     active("M3 18Q14 8 25 17"),
     line("M8 6v8m-3-3 3 3 3-3M22 6v9m-3-3 3 3 3-3"))
draw("intersection_curve", glass("M2 15 18 6 30 17 14 26Z"), datum("M7 2 25 9V30L7 22Z"), active("M7 12 25 20"))
draw("composite", wire("M2 24 10 8Q16 26 23 17L30 5"), points((10, 8), (23, 17), r=2.7))
draw("offset_curve", wire("M2 15Q12-1 30 9"), active("M2 25Q12 9 30 19"), line("M17 6V17l-3-3m3 3 3-3"))
draw("shadow_curve",
     metal("M2 20 15 13 30 21 17 29Z"),
     drum(15, 8, 7, 8, face),
     active("M12 23q12 4 15-3l-5-5"))
draw("combined_projection", datum("M2 5 16 11V28L2 22Z"), glass("M30 5 16 11V28L30 22Z"),
     line("M3 17Q8 7 16 21Q22 12 29 18"), active("M4 9Q16 24 28 9"))
draw("spine_curve",
     line(oval(7, 18, 4, 8)+oval(16, 11, 4, 8)+oval(25, 20, 4, 8), "blue", 1.5),
     active("M2 25Q16-5 30 28"))
draw("surface_fillet_curve", SHEET, line("M5 22 8 8 25 20"), active("M6 17Q8 9 16 15"))
draw("isocline_curve",
     metal("M2 27C8 27 6 4 18 4S26 23 30 23L23 29Z"),
     wire("M6 20 24 13"),
     line("M14 16 8 2M14 16V2"))
draw("revolve_outline",
     line("M16 2v28", "ink", 1.3),
     wire("M5 3Q22 14 3 28H29Q10 14 27 3Z"),
     active("M6 21q10 6 20 0"))
draw("virtual_curve",
     line("M2 26Q5 19 9 17M23 16Q27 14 30 5"),
     wire("M10 16l3-1m3 0 4 1"),
     points((9, 17), (23, 16)))
draw("trim_curve",
     line("M15 3v26"),
     wire("M2 26Q8 12 15 13"),
     line("M18 12l3-1m4-1 4-2", "red"),
     points((15, 13)))
draw("fit_curve", wire("M2 27Q11 2 30 9"), points((4, 25), (8, 13), (15, 12), (22, 5), (28, 10)))
draw("simplify_curve",
     line("M2 15 7 8 12 11 17 4 23 10 29 7"),
     wire("M2 27Q16 17 29 22"),
     points((2, 27), (29, 22)))
draw("divide_curve", wire("M2 21Q14 3 30 19"), line("M10 6l3 14M21 6l-2 14"), points((12, 12), (20, 12)))
draw("reverse_curve", SPLINE, mark("M23 7H4l5-4m-5 4 5 4", "rim"))
draw("extend_curve", line("M2 26Q8 13 16 12"), active("M16 12Q22 11 29 5m-6 0h6v6"), points((16, 12)))
draw("smooth_chain", line("M2 25 8 6 15 21 24 6 30 21", "shade"), wire("M2 25Q7 11 15 14T30 21"))
draw("smooth_spline", line("M3 12C6 3 11 17 14 8S22 14 29 4"), wire("M3 26Q14 14 29 21"))
draw("rebuild_spline", line("M3 26 10 4 21 27 29 6", "shade"), SPLINE, PIVOT)
draw("shape_template", metal("M2 4H30V24C16 31 10 8 2 24Z"), active("M2 29C11 13 16 36 30 29"))
draw("optimize_curve", wire("M2 25Q5 2 24 6"), CHECK)

draw = register("Surface")
# Families share sheet orientation. Boundaries, guide rails and cross-sections
# identify the surface construction, even with color removed.
RULINGS = line("M9 7 8 23M17 10 14 23M24 10 20 26", "blue", 1.4)
ROWS = line("M3 15C13 4 17 22 28 12M3 21C12 10 17 28 26 18", "blue", 1.4)
BOUND = active("M2 10C12-2 18 17 30 6M2 27C10 14 15 34 25 23")
draw("swept", glass("M3 29Q2 2 29 3L24 14Q12 12 15 23Z"), active("M3 29Q9 17 15 23M29 3Q20 6 24 14"),
     wire("M7 22Q7 9 23 8"))
draw("through_curves", SHEET, ROWS, BOUND)
draw("ruled",
     glass("M2 5 29 12 24 27Q17 14 4 27Z"),
     line("M8 7 9 23M16 9V21M24 11 22 25"),
     active("M2 5 29 12M4 27Q17 14 24 27"))
draw("curve_mesh", SHEET, ROWS, RULINGS, active("M2 10V27M30 6 25 23"))
draw("ribbon_surface", glass("M2 16Q6 4 16 11T30 7V16Q26 26 16 20T2 25Z"), active("M2 25Q6 13 16 20T30 16"))
draw("styled_sweep",
     glass("M2 28Q8 3 29 4L23 17Q18 13 13 21Z"),
     wire("M6 25Q12 5 27 8"),
     points((2, 28), (13, 21), (29, 4), (23, 17)))
draw("variational_sweep",
     glass("M3 12C12 10 20 4 28 2V29Q18 20 3 18Z"),
     line(oval(8, 15, 3, 5)+oval(24, 15, 5, 12)),
     active("M2 15H30"))
draw("section_surface",
     glass("M2 26Q3 5 11 10L24 3Q30 5 30 19L15 28Z"),
     line("M11 10Q15 12 15 28M6 24Q10 4 18 7T23 23"),
     active("M3 26Q8 19 15 28"))
draw("swept_volume", metal("M3 20Q9 3 29 4V15Q15 14 12 29Z"), box(9, 22, 7, 7, hot), wire("M9 18Q13 8 30 9"))
draw("studio_surface",
     glass("M2 8Q15 6 27 2L30 24Q15 30 6 21Z"),
     line("M2 8Q17 18 30 24M6 21 27 2M6 21 2 8 27 2", "blue", 1.4),
     points((3, 8), (27, 3), (29, 24), (6, 21), (16, 13)))
draw("advanced_face_blend",
     glass("M2 4H11Q8 19 29 17V27Q2 30 2 4Z"),
     hot("M2 12 11 9Q12 18 21 17L17 26Q4 27 2 12Z"),
     line("M6 11Q7 22 19 22"))
draw("styled_blend",
     glass("M2 6H10Q10 22 30 17V26C18 29 4 24 2 6Z"),
     active("M6 6C9 16 8 26 30 21"),
     points((6, 6), (18, 21), (29, 21)))
draw("styled_corner",
     glass("M3 10 15 3 29 10V22L15 29 3 22Z"),
     hot("M3 10Q15 12 29 10Q18 16 15 29Q14 15 3 10Z"),
     points((15, 15)))
draw("interactive_form", SHEET, ROWS, RULINGS, MOVE)
draw("edge_symmetry", MIRROR, glass("M2 3Q8 12 13 8V25Q8 29 2 20Z"), hot("M30 3Q24 12 19 8V25Q24 29 30 20Z"))
draw("overcrown",
     glass("M2 23Q14-13 30 23L23 28Q15 11 8 28Z"),
     line("M2 23H30"),
     mark("M16 16V2l-4 4m4-4 4 4", "rim"))
draw("global_deform",
     glass("M3 28Q15 6 29 3L26 17Q15 11 3 28Z"),
     wire("M3 28V9H29"),
     line("M7 23 7 9M15 15V9M23 11V9"),
     DOWN)
draw("flatten_form",
     glass("M2 10Q8 2 15 8T30 5V12Q23 18 15 14T2 16Z"),
     tile(16, 24, 12),
     mark("M16 11v10l-4-4m4 4 4-4"))
draw("bounded_plane", glass("M2 20 10 7H29L21 24H8Z"), active("M2 20 10 7H29L21 24H8Z"))
draw("fill", glass("M3 26Q8 17 5 5Q18 10 29 4Q26 19 21 28Z"), hot("M9 21 10 11 23 10 18 23Z"))
draw("through_points",
     SHEET,
     points((5, 10), (14, 10), (24, 10), (5, 17), (14, 17), (24, 17), (5, 24), (14, 24), (24, 24)))
draw("bridge_surface",
     metal("M2 6H8V24H2ZM24 9H30V27H24Z"),
     glass("M8 6C14-2 17 17 24 9V27C17 34 14 16 8 24Z"),
     active("M8 6V24M24 9V27"))
draw("mid_surface", tile(16, 23, 13, metal), tile(16, 16, 13, hot), tile(16, 9, 13, face))
draw("bisector_surface", face("M2 6 16 15 30 6V19L16 28 2 19Z"), datum("M12 10 20 4V23L12 29Z"))
draw("sheet_faces", box(13, 13, 10, 10), hot("M18 19 30 12V24L18 30Z"), line("M9 21l6 3m-2-5 2 5-5 1"))
draw("extend_sheet", SHEET, hot("M23 10 30 6 25 23 18 26Z"), OUT)
draw("patch_openings", SHEET, hot(oval(11, 14, 4)+oval(20, 20, 4)))
draw("untrim", SHEET, line("M8 9Q10 19 23 24"), PIVOT)
draw("delete_edge", SHEET, active("M2 10C12-2 18 17 30 6"), CROSS)
draw("surface_pole",
     SHEET,
     RULINGS,
     line("M2 15 16 4 28 12"),
     points((16, 4), r=3),
     mark("M15 16V6l-3 3m3-3 3 3"))
draw("change_uv", SHEET, mark("M6 22 9 6l-4 4m4-4 2 5", "rim"), mark("M6 22Q15 19 26 23l-3-5m3 5-5 1", "blue"))
draw("edit_boundary", SHEET, active(PATCH), PEN)
draw("change_edge", SHEET, active("M2 10C12-2 18 17 30 6"), SWAP)
draw("sew", SHEET, SEAM, active("M9 10l9 1M8 15l9 1M7 20l9 1"))
draw("combine_sheets",
     glass("M2 9l11-6 7 5-4 17-14-5Z"),
     hot("M20 8 30 11 26 29 16 25Z"),
     line("M3 14 12 9m-3-1 3 1-1 4M29 22l-9-3 4-1m-4 1 2 4"))
draw("thicken",
     back("M2 13C12 1 18 20 30 9L25 26C15 37 10 17 2 30Z"),
     glass("M2 7C12-5 18 14 30 3L25 20C15 31 10 11 2 24Z"),
     hot("M2 24C10 11 15 31 25 20V26C15 37 10 17 2 30Z"))
draw("offset_surface", glass("M2 19Q11 10 29 18L24 28Q8 20 2 28Z"), wire("M2 9Q11 0 29 8L24 18Q8 10 2 18Z"), UP)
draw("trim_sheet", SHEET, datum("M8 4 14 8V29L8 24Z"), active("M9 8 13 25"))
draw("snip_surface",
     glass("M2 6 29 9 24 26 16 15 8 27Z"),
     active("M8 27 16 15 24 26"),
     line(oval(12, 9, 4)+oval(21, 9, 4)))
draw("unsew",
     glass("M2 7Q8 4 13 7L10 23 2 26ZM20 9Q24 14 30 8L25 26 17 22Z"),
     active("M9 12l6 1m3 1 6 1M8 18l6 1m3 1 6 1"))
draw("quilt", SHEET, line("M3 15Q14 10 27 20M12 7 10 22M21 10 18 25"), hot("M12 7 21 10 20 16 11 14Z"))
draw("reverse_surface", SHEET, mark("M11 3v22l-4-5m4 5 4-5", "rim"), mark("M21 29V6l-4 5m4-5 4 5", "blue"))
draw("extend_surface", SHEET, hot("M2 10C12-2 18 17 30 6L30 2Q23 6 16 3Q7-1 2 4Z"), UP)
draw("trim_extend", glass("M2 11 20 4V21L2 28Z"), hot("M20 4 29 2V18L20 21Z"), line("M15 3v26"), OUT)
draw("match_edge",
     glass("M3 5 13 9V24L3 29ZM29 6 19 9V24L29 28Z"),
     active("M13 9V24M19 9V24"),
     line("M3 17h9l-4-4m4 4-4 4M29 17H20l4-4m-4 4 4 4"))
draw("heal_surface", SHEET, line("M15 9l-4 5 4 4-5 5"), CHECK)
draw("blend_corner", glass("M2 14 14 3 30 11 19 28 2 23Z"), hot("M2 14Q17 23 30 11Q27 21 19 28Z"))
draw("split_patches",
     glass("M2 9Q6 4 13 7L10 14 2 15ZM18 8Q25 12 30 6L28 14 16 16ZM2 18 10 17 9 25 2 28ZM15 19 28 17 26 25 13 27Z"),
     active("M16 5 11 27M2 16 29 15"))
draw("change_degree", SHEET, wire("M3 15Q14 6 27 18"), points((4, 15), (10, 12), (17, 13), (25, 17)), PLUS)
draw("surface_flange", SHEET, hot("M2 10C12-2 18 17 30 6V2C16 12 13-5 2 5Z"))
draw("law_extension", SHEET, hot("M2 10Q12-7 30 6C18 17 12-2 2 10Z"), wire("M2 24 7 14 13 20 21 14 26 21"))
draw("fit_surface", SHEET, points((4, 6), (15, 6), (24, 14), (6, 20), (17, 24), (27, 26)), CHECK)
draw("refit_face", prism(), points((7, 10), (16, 6), (22, 11)), PIVOT)
draw("regularize_poles",
     glass("M2 9Q15 2 30 9V24Q15 17 2 24Z"),
     line("M3 16Q15 10 29 16M8 7v15M16 6v15M24 7v15", "blue", 1.4),
     points((8, 8), (16, 6), (24, 8), (8, 15), (16, 13), (24, 15), (8, 22), (16, 20), (24, 22)))
draw("change_stiffness", SHEET, wire("M3 15 9 15 12 11 15 22 19 13 22 19 27 18"), points((3, 15), (27, 18)))
draw("variable_offset_surface", SHEET, active("M2 6Q13-2 30 3"), line("M6 6v3M16 3v7M24 2v7"))
draw("variable_offset_face",
     PLATE,
     hot("M2 10 16 2 30 5 16 14Z"),
     line("M3 11v6M16 14v9M29 6v11M12 19l4 4 4-4", "blue", 1.9))
draw("enlarge_surface", SHEET, GROW)
draw("untrim_extend", SHEET, line("M9 8Q8 18 21 25"), UP, OUT)

# Assemblies use a gray member with an orange cylindrical pin or second part.
PAIR = (box(10, 14, 8, 9), drum(19, 8, 6, 8))
STACK = (box(16, 8, 7, 6), box(9, 19, 7, 7, hot), box(23, 19, 7, 7))
BRANCH = (line("M16 8v7M7 22v-7h18v7"), face("M10 2h12v7H10Z"))
NODES = (BRANCH, hot("M2 21h10v8H2Z"), metal("M20 21h10v8H20Z"))
STUD = (PLATE, drum(16, 12, 6, 6))
TWIN = (box(8, 19, 6, 10), box(24, 13, 6, 10, hot))
TRACK = line("M5 24h22M4 28h24")
SCREEN = (face("M2 4h28v20H2Z"), line("M16 24v4m-7 0h14"))
WHEEL = (metal("M10 2h5v3l4 2 3-2 3 4-3 2v4l3 2-3 4-3-2-4 2v3h-5v-3l-4-2-2 2-3-4 3-2v-4L1 9l3-4 2 2 4-2Z"), hot(oval(13, 13, 5)))
SCOPE = mark("M22 12V16M22 26v4M13 21h4m10 0h4" + oval(22, 21, 5), "blue", 1.7)

draw = register("Assembly")
draw("assembly", STACK)
draw("new_assembly", box(9, 9, 7, 7), box(20, 10, 6, 7, hot), PLUS)
draw("add_component", PAIR, PLUS)
draw("move_component", PAIR, MOVE)
draw("mirror_component",
     MIRROR,
     box(7, 14, 5, 9),
     box(25, 14, 5, 9, hot),
     drum(6, 21, 4, 5),
     drum(26, 21, 4, 5))
draw("constraint",
     metal("M2 7h9v18H2Z"),
     hot("M21 7h9v18h-9Z"),
     mark("M3 16h10l-4-4m4 4-4 4M29 16H19l4-4m-4 4 4 4"),
     line("M16 4v24"))
draw("assembly_align",
     metal("M3 4h9v24H3Z"), hot("M20 9h9v14h-9Z"),
     line("M16 2v28", "blue", 1.8),
     mark("M5 9h6L8 6m3 3-3 3M22 15h6l-3-3m3 3-3 3", "ink", 1.7))
draw("fix", box(16, 11, 10, 8, hot), line("M2 20H30M3 27l6-7M10 27l6-7M17 27l6-7M24 27l6-7", "ink", 2.3))
draw("work_part", STACK, CHECK)
draw("parent_part", BRANCH, hot("M2 21h10v8H2Z"), mark("M25 26V7l-4 4m4-4 4 4", "blue"))
draw("display_part", BRANCH, mark("M16 28V5l-5 5m5-5 5 5", "blue", 3.1))
draw("make_displayed", SCREEN, box(16, 14, 8, 8, hot))
draw("display_back", SCREEN, mark("M24 21Q24 11 14 11H7l5-5m-5 5 5 5", "blue", 2.8))
draw("load_component", PART, DOWN)
draw("unload_component", PART, UP)
draw("component_pattern", box(7, 11, 5, 7, hot), box(17, 7, 5, 5), box(25, 15, 5, 7), box(15, 22, 5, 7),
     line("M3 18Q4 25 10 27l-3-4", "blue"))
draw("edit_pattern", box(8, 9, 6, 6, hot), box(22, 9, 6, 6), box(8, 22, 6, 6), PEN)
draw("make_unique",
     box(8, 9, 6, 6),
     box(20, 9, 6, 6),
     drum(23, 20, 6, 6),
     mark("M4 17v7h10l-4-4m4 4-4 4", "blue"))
draw("replace_component", PAIR, SWAP)
draw("subassembly", FRAME, box(15, 10, 7, 6, hot), box(9, 20, 6, 6), box(22, 20, 6, 6))
draw("reparent", metal("M2 3h10v8H2ZM20 3h10v8H20Z"), hot("M11 22h10v8H11Z"),
     line("M7 11v5h9v6"), mark("M17 18 25 10h-5m5 0v5", "blue"))
draw("remove_component", PAIR, CROSS)
draw("arrangements", box(7, 9, 5, 6, hot), box(17, 9, 5, 6), box(25, 20, 5, 6), box(15, 24, 5, 6, hot),
     line("M2 18 29 13", "blue"))
draw("suppression_rule", PAIR, mark("M3 28 29 3", "red"), line("M18 24h11m-11 4h11"))
draw("related_constraints", TWIN, LINK)
draw("show_component_constraints", box(12, 13, 10, 7),
     line("M12 21v6h14M24 11v7", "blue", 2.2),
     hot("M19 17h10v5H19ZM19 25h10v5H19Z"))
draw("reuse_constraints", line("M3 4v16h17V4M9 4v10h5V4"), hot("M3 4h6v10H3ZM14 4h6v10h-6Z"), PIVOT)
draw("fit_constraint",
     PLATE,
     back(oval(16, 17, 8, 4)),
     drum(16, 6, 5, 8),
     mark("M4 5v9l-3-3m3 3 3-3M28 5v9l-3-3m3 3 3-3", "blue", 1.7))
draw("relation_settings", TWIN, LENS)
draw("seat_components", PLATE, drum(9, 10, 4, 8), drum(21, 9, 4, 8), mark("M15 2v12l-3-3m3 3 3-3", "blue"))
draw("geometry_link", CUBE, LINK)
draw("interface_linker",
     glass("M2 6 12 10V28L2 23Z"),
     hot("M30 5 20 10V28L30 23Z"),
     mark("M9 12h14m-14 8h14", "ink"))
draw("product_interface",
     box(10, 13, 8, 9, hot),
     line("M10 22v5h12M18 10h6"),
     glass("M24 6h6v8h-6ZM22 23h7v7h-7Z"))
draw("associations", CHAIN, LENS)
draw("relink",
     line("M3 16V9a6 6 0 0 1 12 0v7M17 16v7a6 6 0 0 0 12 0v-7"),
     mark("M9 13v7h14v-7l-4 3m4-3 4 3", "blue"))
draw("synchronize", line("M3 13A13 13 0 0 1 27 9l-5-1m5 1V3M29 19A13 13 0 0 1 5 23l5 1m-5-1v6", "blue", 2.4),
     hot("M8 16l8-5 8 5-8 5Z"))
draw("load_links", CHAIN, DOWN)
draw("assembly_cut", TWIN, datum("M2 11 29 18V25L2 18Z"))
draw("promote_body", box(11, 20, 9, 9), tile(11, 7, 7), UP)
draw("restore_component", PAIR, PIVOT)
draw("simplify_assembly",
     box(7, 9, 5, 6),
     drum(8, 20, 5, 6),
     box(25, 16, 5, 12, hot),
     mark("M11 16h9l-4-4m4 4-4 4", "blue"))
draw("wrapped_envelope", PAIR, line("M2 8 19 2 28 7 30 20 12 29 2 24Z", "blue", 2.3))
draw("exterior_representation", metal("M2 13 7 7 14 6 16 2 26 6 30 17 25 25 8 29 2 23Z"),
     hot("M2 13 9 16 24 14 30 17 25 25 8 29 2 23Z"))
draw("component_outline",
     line("M2 11 11 6 15 8V5Q21-1 27 5V17L12 26 2 20Z", "blue", 2.3),
     line("M6 15l6 4 9-5"))
draw("manage_representations", STACK, EYE)
draw("work_context", FRAME, box(16, 16, 7, 7, hot), line("M4 17h5M23 17h5M16 8V3m0 22v4", "blue"))
draw("inspect_context", STACK, LENS)
draw("component_labels", PAIR, face("M14 21 19 16H30V27H19Z"), points((19, 21)), line("M22 21h5"))
draw("parts_library",
     metal("M3 4h26v25H3Z"),
     face("M6 7h20v9H6ZM6 19h20v7H6Z"),
     hot("M12 7h8v4h-8ZM12 19h8v3h-8Z"))
draw("part_family", BRANCH, box(8, 24, 6, 5), drum(24, 20, 5, 6))
draw("shape_component", drum(10, 9, 8, 11, face), hot("M15 26 22 10 30 26Q22 31 15 26Z"))
draw("placeholder_component", line("M3 9 16 2 29 9V22L16 29 3 22ZM3 9l13 7 13-7M16 16v13", "shade", 1.6), PLUS)
draw("insert_product", NODES, PLUS)
draw("deform_component", metal("M6 4h20v4H6ZM6 24h20v4H6Z"), active("M9 8 23 11 9 14 23 17 9 20 23 24"))
draw("exploded_view", line("M2 28 30 4M2 4 30 28", "blue", 1.3), box(7, 23, 5, 6, hot), box(25, 8, 5, 6),
     box(7, 7, 5, 6), box(25, 24, 5, 6, hot))
draw("assembly_sequence", box(8, 8, 6, 5), box(24, 23, 6, 5, hot), mark("M8 16v8h8l-4-4m4 4-4 4", "blue"))
draw("placement_rule", PAIR, SCOPE)
draw("joint_driver",
     line("M7 25 23 7", "ink", 7),
     points((7, 25), (23, 7), r=4),
     wire("M3 16Q5 5 15 4l-3 5m3-5-5-2"))
# Tool motion: a fixed plinth, two links, and a wrist approaching a target.
draw("inverse_kinematics",
     metal("M2 29 4 23H11L14 29Z"),
     line("M8 22 5 9 17 5 18 10", "ink", 5.6),
     line("M8 22 5 9 17 5 18 10", "side", 2.6),
     glass(oval(8, 22, 3.5) + oval(5, 9, 3.5) + oval(17, 5, 3)),
     line("M15 11 21 10M18 10 19 14", "ink", 2.2),
     wire("M24 4Q30 8 27 14L24 10M27 14 30 11"),
     line("M15 23H30M23 16V30", "rim", 2.3),
     hot(oval(23, 23, 4.6)), face(oval(23, 23, 1.5)))
draw("play_motion", hot("M6 3 26 16 6 29Z"), line("M25 6Q30 10 30 16T25 26", "blue"))
draw("gear_coupler", WHEEL, metal("M19 17h6v3l4-1 1 5-3 1 1 4-5 1-1-3-5 1-2-4 4-2Z"), points((23, 24)))
draw("rack_pinion", WHEEL, hot("M2 30V23H6V20H10V23H14V20H18V23H22V20H26V23H30V30Z"))
draw("screw_coupler",
     metal("M2 12h28v8H2Z"),
     line("M3 20l4-8M9 20l4-8M21 20l4-8M26 20l4-8"),
     hot("M13 7h7v18h-7Z"),
     line("M22 5h8l-3-3M10 27H2l3 3", "blue"))
draw("cable_coupler",
     metal(oval(9, 10, 6)),
     hot(oval(23, 22, 6)),
     line("M3 28V10a6 6 0 0 1 12 0v12a8 8 0 0 0 15 0V4", "blue", 2))
draw("clearance", box(12, 12, 10, 9), box(20, 19, 10, 9), Layer("M10 15 22 9V17L17 20 10 17Z", "red"))
draw("clearance_studies", TWIN, GAUGE)
draw("parts_list", PAGE, line("M5 12h21M5 18h21M5 24h21M12 12v17"), points((8, 15), (8, 21), (8, 26), r=1.6))
draw("freedom", box(13, 18, 8, 8), triad(17, 15, 13), wire("M3 12Q1 4 10 4l-3 4"))
draw("find_component", PAIR, LENS)
draw("reference_sets", tile(13, 21, 11, metal), tile(13, 15, 11, face), tile(13, 9, 11), EYE)
draw("assign_reference_set", tile(13, 21, 11, metal), tile(13, 15, 11, face), tile(13, 9, 11), CHECK)
draw("compare_assemblies", box(7, 10, 5, 5), drum(9, 18, 5, 6), box(25, 10, 5, 5, hot), box(23, 22, 5, 6),
     line("M16 2v28", "blue", 2))
draw("project_revisions", line("M8 4v23m0-7L23 7v18"), points((8, 5), (8, 19), (8, 27), (23, 7), (23, 23), r=3))

draw = register("Examples")
draw("ur10e",
     metal("M2 28V12H8L12 16H20V28Z"),
     line("M9 20 14 5 26 9 26 14", "ink", 5.6),
     line("M9 20 14 5 26 9 26 14", "side", 2.6),
     glass(oval(9, 19, 3.5) + oval(14, 5, 3.5) + oval(26, 9, 3.2)),
     line("M23 14H29", "ink", 2.2),
     hot("M2 29 7 19H30L25 29Z"))
draw("guide", PLATE, drum(8, 9, 4, 9), drum(24, 9, 4, 9), glass("M11 15 17 12 22 14 16 18Z"))
draw("four_bar",
     line("M6 25 10 6 26 10 24 25Z", "ink", 4),
     TRACK,
     points((6, 25), (10, 6), (26, 10), (24, 25), r=3))
draw("linear_stage", metal("M2 13h28v7H2Z"), box(16, 12, 7, 8, hot), TRACK, line("M2 7h6M24 7h6", "blue"))
draw("index_set", drum(16, 14, 13, 5, face), drum(16, 10, 5, 4), points((7, 13), (16, 19), (25, 13)))

draw = register("Sheet metal")
FOLD = (metal("M3 7 11 3V17L3 21Z"), face("M3 21 11 17 29 23 21 28Z"), active("M3 21 11 17"))
FLANGE = (PLATE, hot("M2 17V7L16 13V24Z"))
TABLE = (face("M3 5h26v23H3Z"), metal("M3 5h26v6H3Z"), line("M3 17h26M3 22h26M11 11v17M20 11v17", "ink", 1.3))
draw("sheet_preferences", FOLD, PEN)
draw("bend_table", TABLE, mark("M15 11v6q0 7 7 7h8", "rim", 2.8))
draw("sheet_tab", metal("M2 14 15 6 30 14V17L16 26 2 18Z"), tile(16, 14, 14, face))
draw("contour_flange",
     metal("M3 10 9 6 17 10 23 6 29 10V23L23 19 17 23 9 19 3 23Z"),
     active("M3 10 9 6 17 10 23 6 29 10"))
draw("sheet_convert", box(12, 12, 10, 8), tile(19, 23, 10), DOWN)
draw("sheet_flange", FLANGE)
draw("sheet_multi_flange", FLANGE, hot("M16 13 30 7V17L16 24Z"))
draw("variable_flange", metal("M2 18 10 14 30 21 23 26Z"), hot("M2 18V3L23 20V26Z"), line("M8 9v11M14 14v8"))
draw("sheet_corner", FOLD, hot("M11 3 29 9V23L11 17Z"), line("M11 3V17", "blue", 2.4))
draw("sheet_bend", FOLD, wire("M9 9Q21 7 21 20l-4-4m4 4 4-4"))
draw("sheet_jog", metal("M2 20 9 15H14V9L22 4H30V10L22 16V22L14 28H2Z"), active("M2 20H14V9H23L30 4"))
draw("sheet_hem", metal("M3 22 16 14H29L16 25H3Z"), hot("M3 22Q1 18 5 15L18 7H29L16 16H5Q2 18 5 19H16V22Z"))
draw("sheet_relief",
     metal("M2 21 9 16 30 23 22 28Z"),
     hot("M3 21V6L14 10V24ZM20 24V12L28 14V23Z"),
     line("M16 12V25H19V12", "red", 1.5))
draw("sheet_rip", metal("M2 6 12 12V26L2 20Z"), hot("M30 6 20 12V26L30 20Z"), wire("M16 4V28M13 7l3-3 3 3"))
draw("sheet_cutout", PLATE, back(oval(16, 17, 6, 3)), DOWN)
draw("sheet_form",
     metal("M2 16H7L12 5H20L25 16H30V20H22L17 9H15L10 20H2Z"),
     hot("M7 16L12 5H20L25 16H20L17 9H15L12 16Z"),
     wire("M16 30V18L11 23M16 18L21 23"))
draw("sheet_unbend",
     metal("M2 21 12 16 30 20 20 26Z"),
     hot("M2 21 12 16 9 10 2 14Z"),
     mark("M13 4Q28 4 27 15l-5-4m5 4 3-6", "blue"))
draw("sheet_rebend", FOLD, mark("M27 18Q27 5 16 5l5-3m-5 3 5 4", "blue"))
draw("flat_pattern", face("M2 10H10V3H22V10H30V22H22V29H10V22H2Z"), line("M10 10H22V22H10Z", "rim", 2))

draw = register("Manufacturing")
draw("aerospace_flange",
     metal("M2 13 28 4V16L2 25Z"),
     hot("M2 13 28 4 30 7 5 17Z"),
     points((9, 18), (17, 15), (25, 12), r=1.4))
draw("aerospace_rib", PLATE, hot("M4 18V10Q12 1 27 9V19Z"), face(oval(10, 13, 3)+oval(19, 12, 4)))
draw("aerospace_shelf", metal("M3 8 26 3V21L3 27Z"), hot("M3 17 26 11 30 16 9 23Z"))
draw("aerospace_step",
     metal("M2 12 17 4 30 11V22L16 29 2 23Z"),
     hot("M2 12 17 4 23 7 9 16V22L2 19Z"),
     line("M9 22 23 14V7M9 16 23 7"))
draw("blended_pocket", metal("M2 7h28v20H2Z"), hot("M6 16Q6 10 12 10H20Q26 10 26 16T20 22H12Q6 22 6 16Z"),
     line("M8 19q1-5 5-5h7q4 0 5 4"))
draw("tooling_box",
     line("M2 9 16 2 30 9V23L16 30 2 23ZM2 9l14 7 14-7M16 16v14", "blue", 1.5),
     drum(16, 11, 8, 9))
draw("mold_split", box(16, 22, 11, 5), hot(oval(16, 19, 6, 3)), drum(16, 10, 6, 4), box(16, 8, 11, 5))
draw("strip_layout",
     metal("M2 9H30V24H2Z"),
     back(oval(7, 16, 3)+oval(16, 16, 3)),
     hot("M22 13h6v6h-6Z"),
     line("M10 5h12l-3-3", "blue"))
draw("stock_plan", metal("M2 12H30V28H2Z"), hot("M2 6H30V12H2Z"),
     line("M4 12l5-6M11 12l5-6M18 12l5-6M25 12l4-5", "ink", 1.4), DOWN)
draw("laminate",
     tile(16, 22, 14, metal),
     tile(16, 17, 14, hot),
     tile(16, 12, 14, glass),
     line("M6 11 18 17M11 8 23 14M16 6 28 12", "blue", 1.3))
draw("ply_schedule", TABLE, tile(21, 23, 9, metal), tile(21, 18, 9))
draw("pcb_layout",
     Layer("M3 5H29V26H3Z", "green"),
     metal("M12 11h10v9H12Z"),
     line("M6 9h4v5h2M22 16h4v6M7 22h5v-4", "paper"),
     points((6, 9), (26, 22), (7, 22)))
draw("build_setup", PLATE, line("M2 17V8L16 2 30 8V17", "blue"), box(12, 14, 6, 6, hot), box(22, 18, 5, 6))
draw("build_support",
     PLATE,
     line("M6 19V10M11 20V11M16 22V13M21 20V11M26 19V10", "rim", 2.2),
     box(16, 9, 11, 4))
draw("tube_route",
     metal("M3 28V13Q3 3 13 3H29V11H15Q11 11 11 15V28Z"),
     hot(oval(7, 27, 4, 2)),
     active("M21 3v8M3 18h8"))
draw("harness_route",
     wire("M2 24H12Q17 24 17 18V10Q17 5 23 5H30"),
     active("M2 28H13Q21 28 21 17L30 15M2 20H9L13 9"),
     line("M6 17V30M25 2v6M25 13v6"))
draw("route_report", PAGE, wire("M9 23V14Q9 10 15 10H18M12 24L23 14"), points((9, 23), (18, 10), (23, 14)))
draw("frame_member",
     metal("M2 11 16 3H30V8L24 11V20L16 29H2Z"),
     hot("M2 11H16V15H11V25H16V29H2V25H7V15H2Z"),
     line("M16 11 30 3M16 15 30 8M16 25 24 17"))
draw("frame_trim",
     metal("M2 10 19 4H26V16L12 26H2Z"),
     face("M2 10H13V14H9V22H13V26H2V22H6V14H2Z"),
     datum("M18 2 26 7V28L18 22Z"))
draw("fillet_weld",
     metal("M3 3h5v21h21v5H3Z"),
     hot("M8 11Q12 22 21 24H8Z"),
     line("M17 10l3-6m0 10 7-5m-4 9 6-1", "rim"))
draw("spot_weld",
     metal("M2 10H20V16H2ZM11 16H30V22H11Z"),
     points((15, 16), r=4),
     line("M15 2v6m0 16v6", "blue"))
draw("cut_list", PAGE, line("M10 10h6M10 16h13M10 22h10"), active("M17 13v6M15 19v6"))
draw("implicit_geometry",
     glass("M4 15Q-1 1 12 4Q21 12 24 4Q34 12 26 20Q31 34 17 26Q3 35 4 22Q12 18 4 15Z"),
     line(oval(16, 16, 5)))
draw("facet_equation", glass("M2 22 10 5 23 4 30 21 16 29Z"), line("M2 22 23 4 16 29 10 5 30 21"), SPLINE)
draw("subdivision_shape",
     metal("M3 21Q1 4 15 3Q30 1 29 17Q28 29 16 29Q6 29 3 21Z"),
     line("M3 13Q16 20 29 11M11 4Q16 15 11 28M20 3Q25 15 20 28M3 20Q16 27 28 19", "blue", 1.4))
draw("lattice",
     line("M4 4H28V28H4ZM4 4 28 28M4 28 28 4M4 16 16 4 28 16 16 28Z"),
     points((4, 4), (28, 4), (16, 16), (4, 28), (28, 28)))
draw("point_cloud",
     points((5, 15), (8, 10), (9, 20), (15, 6), (15, 13), (15, 25), (23, 10), (21, 19), (26, 16), (24, 23), r=1.8))
MESH = (metal("M2 22 10 5 23 4 30 21 16 29Z"), line("M2 22 23 4 16 29 10 5 30 21", "ink", 1.4))
draw("mesh_repair", MESH, CHECK)
draw("reverse_engineering", MESH, mark("M4 18Q8 2 27 12l-3-5m3 5-6 1", "blue"))
draw("rapid_surface",
     SHEET,
     points((8, 4), (16, 4), (23, 6), (5, 27), (14, 26), (21, 29)),
     wire("M2 17Q13 10 29 17"))
draw("convert_mesh", MESH, OUT)

draw = register("Analysis")
RULER = (Layer("M2 21 21 2 30 11 11 30Z", "orange"), line("M7 16l4 4M11 12l2 2M15 8l5 5M19 4l2 2", "ink", 1.6))
draw("measure", RULER)
draw("measure_geometry", SPLINE, GAUGE)
draw("inspect_body", BLOCK, LENS)
draw("linear_dimension", line("M4 3v23M28 3v23M4 9h24m-20-3-4 3 4 3m16-6 4 3-4 3"), wire("M4 24 28 18"))
draw("angular_dimension", line("M16 3 3 26H30"), active("M11 12Q22 15 21 26l-4-4m4 4 3-5M11 12l5-2"))
draw("radial_dimension", wire(oval(14, 18, 11)), line("M14 18 25 5h5m-12 2 4 2 1 6"), points((14, 18)))
draw("dimension", line("M4 5v21M22 5v15M4 10h18l-4-4m4 4-4 4M8 6l-4 4 4 4"), PEN)
draw("minimum_distance",
     metal(oval(7, 15, 5, 10)),
     hot("M24 5 30 8 28 26 21 24Z"),
     mark("M11 16H23l-3-3m3 3-3 3M14 13l-3 3 3 3", "blue", 1.8))
draw("mass_properties", face("M4 25 9 11H23L28 25Z"), line(oval(16, 8, 5)), triad(16, 20, 7))
draw("examine_geometry", SPLINE, LENS)
draw("compare_bodies", box(11, 14, 9, 10), box(21, 18, 9, 10, glass), line("M16 3V29", "rim", 2.2))
draw("section_analysis", BLOCK, hot("M2 16 16 9 30 16 16 23Z"), line("M6 18 19 11M11 21 24 14", "ink", 1.3))
draw("plane_stress",
     glass("M3 6H27L30 26H3Z"),
     hot("M3 6H9L14 26H3Z"),
     line("M3 6 15 16 27 6M3 26 15 16 30 26M15 6V26M3 16H28", "ink", 1.3))
draw("material_layout", metal("M2 6h28v20H2Z"), hot("M5 9h9v4H9v10H5ZM17 9h10v14H17Z"), face(oval(22, 16, 3)))
draw("curve_comb",
     line("M3 25 3 15M7 17 4 7M12 13 10 2M17 13 17 5M22 16 25 8M27 22 30 16", "rim", 1.7),
     wire("M2 26Q14 0 30 26"))
draw("surface_curvature", SHEET, hot("M2 10Q9 4 15 9L11 22Q5 22 2 27Z"), ROWS)
draw("face_continuity", SHEET, SEAM, mark("M4 18Q13 12 27 19", "green", 2.2))
draw("draft_analysis",
     metal("M2 27 10 4H22L30 27Z"),
     hot("M2 27 10 4H16V27Z"),
     Layer("M16 4H22L30 27H16Z", "green"),
     line("M16 2V30"))
draw("deviation_analysis",
     XY,
     line("M4 14H29", "ink", 1.4),
     wire("M5 14Q10-3 16 14T28 14"),
     active("M10 6V14M22 14V22"))
draw("reflection_lines",
     SHEET,
     line("M6 9Q3 15 6 22M11 8Q7 15 11 22M16 10Q12 15 16 24M21 11Q17 17 21 25M26 10Q22 18 25 23", "ink", 2.3))
draw("wall_thickness",
     metal("M4 4h7v18H29V29H4Z"),
     mark("M2 10H11l-3 3m3-3-3-3M23 10H12l4 4m-4-4 4-4", "rim", 1.8))

draw = register("3D annotation")
CALLOUT = (line("M5 26 14 16"), points((5, 26)), face("M10 3h20v14H10Z"))
NOTE = line("M14 8h12M14 12h8", "blue", 1.6)
draw("annotation_note", CALLOUT, NOTE)
draw("annotation_dimension",
     box(12, 18, 9, 9),
     line("M12 5 29 14M16 3l-4 2 2 4M26 9l3 5-6 1M12 5v7M29 14v7", "blue", 1.8))
draw("inspection_datum", face("M9 3h14v12H9Z"), line("M16 15v8M3 28h26"), hot("M11 28 16 20 21 28Z"))
draw("feature_control",
     line("M3 28 9 17"),
     face("M2 5h28v12H2Z"),
     line("M12 5v12M21 5v12"+oval(7, 11, 3)+"M14 11h5M24 14l4-6", "ink", 1.5))
draw("surface_finish", line("M2 27H30M4 16 11 27 21 4H29", "ink", 2.4), active("M9 16H28"))
draw("linked_annotation", CALLOUT, NOTE, LINK)
draw("annotation_views", SCREEN, hot("M14 8H26V16H14Z"), line("M8 20 14 16"))
draw("annotation_rules", CALLOUT, NOTE, mark("M16 22H29M16 27H29", "blue"))
draw("manage_annotations", PAGE, NOTE, face("M10 14h20v10H10Z"), line("M5 29 10 24M15 19h10"))
draw("check_annotations", CALLOUT, NOTE, CHECK)

draw = register("View")
draw("fit", FRAME, line("M3 3l8 8m18-8-8 8M3 29l8-8m18 8-8-8", "blue", 2.3), face(oval(16, 16, 5)))
draw("standard", box(16, 16, 12, 13, glass), line("M5 9 16 15 28 9M16 15V29", "blue", 2.2))
draw("orient", datum("M2 22 11 13H30L21 22Z"), mark("M16 2V18l-4-5m4 5 4-5", "blue"), line("M8 27H24"))
draw("visibility", face("M2 16Q16-4 30 16Q16 36 2 16Z"), glass(oval(16, 16, 7)), Layer(oval(16, 16, 3), "ink"))
draw("snap_view", FRAME, wire(oval(16, 16, 8)+"M16 2V9M16 23v7M2 16h7m14 0h7"), points((16, 16)))
draw("sketch_view", face("M3 3h24v24H3Z"), wire("M7 21 12 11 20 21Z"), mark("M17 14 29 2h-7m7 0v7"))
draw("reset_view", box(16, 17, 8, 8), wire("M5 9A13 13 0 1 1 3 20M5 3v6h6"))
draw("prior_view", box(18, 19, 10, 8, glass), mark("M22 11Q19 5 5 7l5-4M5 7l5 5", "blue"))
draw("pointer_controls",
     face("M6 13a10 10 0 0 1 20 0v7a10 10 0 0 1-20 0Z"),
     line("M6 15h20M16 3v13"),
     hot("M14 8h4v8h-4Z"))
draw("clip_section", BLOCK, datum("M8 2 21 8V30L8 24Z"), line("M8 13 21 19M9 18l11 5", "rose", 1.4))
draw("clip_off", BLOCK, datum("M8 2 21 8V30L8 24Z"), CROSS)
draw("perspective",
     metal("M3 4 29 11V21L3 28Z"),
     face("M3 4H17V28H3Z"),
     line("M17 4 29 11M17 28 29 21M3 4 29 11M3 28 29 21", "blue", 1.5))
draw("orthographic", face("M2 3h12v11H2ZM2 18h12v11H2ZM18 18h12v11H18Z"), wire(oval(24, 9, 5)))
draw("immersive_review", metal("M2 10Q16 3 30 10V23H20L16 18 12 23H2Z"), glass(oval(9, 15, 4)+oval(23, 15, 4)))
draw("named_views", SCREEN, wire("M5 18 12 11 18 17 23 14 28 21"), PEN)
draw("capture_scene", metal("M2 9H9L12 5H20L23 9H30V27H2Z"), glass(oval(16, 18, 7)), points((26, 13)))
draw("layers", tile(16, 23, 13, back), tile(16, 16, 13, metal), tile(16, 9, 13, glass), wire("M3 9 16 16 29 9"))
draw("appearance",
     Layer(oval(15, 16, 13), "blue"),
     hot("M15 3A13 13 0 0 1 28 16H15Z"),
     face(oval(10, 11, 3)),
     PEN)
draw("lighting",
     hot(oval(16, 12, 8)),
     metal("M12 19H20V26L18 29H14L12 26Z"),
     line("M12 23h8M2 12h3M27 12h3M4 3l3 3M25 6l3-3"))
# Light rays and a polished sample inside a separate image window.
draw("render_studio",
     Layer("M2 4H30V28H2Z", "top", "ink", 2),
     Layer("M2 4H30V8H2Z", "blue", "blue"),
     hot(oval(21, 19, 7)),
     Layer(oval(19, 17, 3), "paper", "none"),
     wire("M4 11 12 15M5 17l5 2M5 23H11"))
draw("hide_in_view", CUBE, EYE, mark("M10 29 27 15", "red", 2.5))
draw("show_in_view", SCREEN, EYE)

draw = register("History")
FOLDER = (metal("M3 24V5h10l4 4h11v15Z"), hot("M3 26 7 13H30L26 26Z"))
LIST = line("M3 6h15M3 16h15M3 26h15", "ink", 2.8)
BARS = (metal("M3 3h6v26H3ZM23 3h6v26h-6Z"), line("M10 16H23"))
BACK = hot("M7 16 22 5V27Z")
FORWARD = hot("M25 16 10 5V27Z")
RENEW = mark("M5 10A13 13 0 0 1 28 9l-6-1m6 1V3M27 22A13 13 0 0 1 4 23l6 1m-6-1v6", "green", 2.1)
draw("group", FRAME, box(10, 14, 6, 6), drum(20, 15, 6, 7))
draw("ungroup", FOLDER, mark("M16 16V3m-5 5 5-5 5 5M9 20l-6 7m20-7 6 7"))
draw("earlier", LIST, UP)
draw("later", LIST, mark("M24 12V29l-5-5m5 5 5-5", "blue", 2.6))
draw("rollback", BACK, line("M4 24V8M27 4v24", "blue", 2.5))
draw("rollforward", FORWARD, line("M28 24V8M5 4v24", "blue", 2.5))
draw("suppress", STUD, mark("M3 28 29 3", "red", 3))
draw("replay_history", FORWARD, wire("M5 10A13 13 0 1 1 5 22M5 4v6h6"))
draw("show_hide",glass("M2 10Q13 0 26 10Q13 21 2 10Z"),hot(oval(14,10,4)),
     line("M6 23Q17 14 30 23Q17 32 6 23Z"),mark("M11 30L26 16","red",2.8))
draw("recent_history", metal("M4 3H18L24 9V27H4Z"), line("M18 3V10H24M8 9H13M8 14H14"),
     hot(oval(21,21,9)), line("M21 15V21L26 24","ink",2.2))
draw("command_help", glass(oval(16,16,13)), line("M10 11C10 4 23 4 22 12C22 16 16 15 16 20","ink",3),
     hot(oval(16,25,2)))
draw("replace_feature", STUD, SWAP)
draw("renew_feature", STUD, PIVOT)
draw("repair_references", CHAIN, CHECK)
draw("feature_rule", STUD, mark("M3 5h7M3 10h7M3 15h7", "blue"))
draw("remove_parameters", line("M3 7h25M3 16h25M3 25h25"), points((10, 7), (7, 16), (14, 25)), CROSS)
draw("independent_sketch", face("M2 3H22V22H2Z"), wire("M5 18 11 8 19 18Z"), OUT)
draw("first_feature", BACK, line("M3 4v24", "ink", 3.1))
draw("previous_feature", BACK)
draw("next_feature", FORWARD)
draw("last_feature", FORWARD, line("M29 4v24", "ink", 3.1))
draw("next_boolean", metal(oval(11, 13, 9)), hot(oval(20, 13, 9)), OUT)
draw("update_model", box(16, 16, 8, 7, hot), RENEW)
draw("edge_group", CUBE, active("M2 8 12 13 22 8M12 13v9"), PLUS)
draw("body_group", TWIN, PLUS)

draw = register("Tools")
STAR = "M16 2 20 11 30 12 23 19 25 29 16 24 7 29 9 19 2 12 12 11Z"
draw("expressions", line("M4 27Q10 30 12 17L14 8Q15 2 21 4M6 13H19", "ink", 2.8), wire("M19 18l8 9m-8 0 8-9"))
draw("edit", hot("M3 29 5 20 23 2 30 9 12 27Z"), line("M5 20l7 7M19 6l7 7"), back("M3 29l1-5 4 4Z"))
draw("rename", face("M2 8h28v16H2Z"), line("M6 16h10M18 4h8M22 4v24M18 28h8"))
draw("properties", PAGE, line("M9 11h7M9 16h12M9 21h12M9 26h7"))
draw("construction",
     datum("M3 11 16 4 29 11 16 18Z"),
     wire("M3 28 11 20m3-3 3-3m3-3 9-9"),
     points((11, 20), (20, 11)))
draw("remove", metal("M6 9H26L24 29H8Z"), line("M3 8H29M12 7V3H20V7M12 13v11M20 13v11", "red", 2.2))
draw("favorites", hot(STAR))
draw("customize", hot("M11 2 14 9 21 10 16 15 17 22 11 19 4 22 5 15 1 10 8 9Z"),
     line("M23 4v10M11 27h18"), points((23, 9), (25, 27), r=2.5))
draw("tolerance_browser", TABLE, mark("M6 12h8M10 8v8M6 21h8", "blue"), LENS)
draw("attributes", hot("M3 4H17L30 17 17 30 3 16Z"), face(oval(10, 11, 3)), line("M12 21l8-8M16 24l7-7"))
draw("materials", metal("M2 6h11v11H2Z"), glass(oval(23, 11, 6)), hot("M10 29 16 17 22 29Z"))
draw("dependencies", NODES)
draw("selection_sets", FRAME, points((8, 11), (16, 9), (9, 19)), mark("M15 13 29 21 23 23 21 29Z"))
draw("model_check", BLOCK, CHECK)
draw("feature_template", PAGE, box(15, 18, 8, 7, hot))
MODULE = (metal("M3 4H21V10H26V16H21V23H3V16H8V10H3Z"), hot("M13 4V10H18V4Z"))
draw("publish_module", MODULE, UP)
draw("insert_module", MODULE, IN)
draw("module_inputs", BARS, IN)
draw("module_outputs", BARS, OUT)
draw("update_modules", STACK, RENEW)
draw("algorithmic_modeling",
     line("M7 7h16v18H7V7L23 25"),
     hot(oval(7, 7, 4)+oval(23, 25, 4)),
     glass("M19 3h8v8h-8ZM3 21h8v8H3Z"))
draw("scripting_api", wire("M10 8 2 16 10 24M22 8 30 16 22 24"), line("M20 3 12 29"))
draw("record_commands", Layer(oval(16, 16, 11), "red"))
draw("stop_recording", Layer("M5 5H27V27H5Z", "red"))
draw("replay_commands", face("M3 5H29V27H3Z"), hot("M11 10 22 16 11 22Z"), line("M6 8v16M26 8v16"))
draw("batch_validate", metal("M3 23V3h9l4 4h9v16Z"), face("M6 11h16v16H6Z"), CHECK)

draw = register("File")
DISK = (metal("M4 3H23L28 8V29H4Z"), face("M10 3v9h11V3ZM9 29V17H23V29Z"), line("M17 5v5M12 21h8M12 25h8"))
draw("new", PAGE, PLUS)
draw("open", FOLDER)
draw("save", DISK)
draw("saveas", metal("M3 3H17L21 7V23H3Z"), face("M7 3v7h9V3ZM6 23V14H18V23Z"), PEN)
draw("undo", Layer("M2 13 14 3V9Q29 9 29 27Q25 16 14 17V23Z", "cyan", "blue", 2.1))
draw("redo", Layer("M30 13 18 3V9Q3 9 3 27Q7 16 18 17V23Z", "cyan", "blue", 2.1))
draw("package_project", box(16, 17, 12, 11), hot("M4 11 1 5 13 1 16 5ZM16 5 20 2 31 8 28 12Z"),
     hot("M4 12 16 18 12 22 1 16ZM16 18 28 12 31 16 20 22Z"))
draw("import_package", metal("M3 12 14 17 24 12V22L14 28 3 22Z"), back("M3 12 14 6 24 12 14 17Z"),
     hot("M3 12 1 7 12 2 14 6ZM14 6 18 2 29 7 24 12Z"), IN)
# File exchanges show the represented entity and flow across the boundary.
# STEP solid, IGES sheet, STL facets, 3MF build plate, GLB scene, DXF profile.
EXCHANGE = {
    "step": (box(12, 12, 10, 9),),
    "iges": (glass("M2 6Q8 1 13 6T24 5L20 18Q15 22 10 17T2 20Z"), wire("M3 12Q8 7 13 12T22 11")),
    "stl": (metal("M2 19 11 3 23 6 19 21Z"), line("M2 19 23 6 11 14 19 21M11 3V14")),
    "3mf": (box(12, 15, 10, 3), drum(12, 6, 5, 7)),
    "glb": (glass(oval(10, 11, 8)), hot("M12 19 18 5 25 19Z")),
    "dxf": (wire("M2 20V5H10Q12 17 23 11V20Z"), points((2, 5), (23, 11))),
}
for fmt, drawing in EXCHANGE.items():
    draw("import_" + fmt, drawing, IN)
    draw("export_" + fmt, drawing, OUT)

# These extra keys appear in the history tree, outside the command catalog.
NAVIGATOR = frozenset({"assembly", "linked", "imported", "body"})
draw = register("Navigator")
draw("body", box(16, 16, 12, 14))

# Preserve the old inventory API for tools that read two paths per glyph.
# Rendering uses the layers directly, including the shaded side of each part.
GLYPHS = {
    key: (layers[0].path, " ".join(layer.path for layer in layers[1:]))
    for key, layers in ART.items()
}
PATHS = {key: " ".join(parts).strip() for key, parts in GLYPHS.items()}
