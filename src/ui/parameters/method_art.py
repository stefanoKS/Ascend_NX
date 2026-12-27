"""Original reference-geometry plates. Draw the construction, not its position in a list."""
from functools import lru_cache

from ui.viewport.glyphs import (
    active, datum, face, glass, hot, line, metal, oval, points, wire,
)
from ui.tool_icons import svg_layers

PLANE = datum("M2 20 12 11H30L20 20Z")
LOW = glass("M2 27 12 18H30L20 27Z")
HIGH = datum("M2 13 12 4H30L20 13Z")
UP = line("M16 25V2m-4 5 4-5 4 5")
DIAGONAL = wire("M4 27 27 4m-8 1 8-1-1 8")
DERIVED = line("M4 27 27 4m-8 1 8-1-1 8","rose",2.4)
TRIAD = (wire("M12 20V3l-3 4m3-4 3 4"),
         line("M12 20 29 25l-3-4m3 4-6 2","red",2.3),
         line("M12 20 2 27l2-5m-2 5 5 1","green",2.3))
SHEET = glass("M4 4H28V22H4Z")
WIRE = wire("M2 25C5 3 23 29 30 6")
ROTATE = line("M9 8C21 3 30 13 21 21m-1-6 1 6 6-1","rim",2.4)
LOCK = (line("M21 21v-3a4 4 0 0 1 8 0v3"), hot("M19 21h12v9H19Z"))
ORIGIN = points((12,20))
FIXED = {"plane":(PLANE,), "point":(points((12,13),r=4),wire("M12 2v6m0 10v9M2 13h5m10 0h8")),
         "axis":(DERIVED,), "csys":TRIAD}
AXIS = line("M3 23H29l-5-4m5 4-5 4")
SIDE = datum("M12 4 21 10V29L12 23Z")
NORMAL = (PLANE,UP,points((16,16)))
TWO = points((6,25),(26,5))
TRIPLE = points((5,20),(13,11),(28,11))
FACE = metal("M2 20Q15 26 30 16L26 7Q15 17 5 9Z")
CURVE = (WIRE,points((15,16)))
PIN = points((16,16),r=3)


def _flat(items):
    for item in items:
        if hasattr(item,"path"):
            yield item
        else:
            yield from _flat(item)


PLATES = {
    "plane":{
        "inferred":(PLANE, hot("M23 1l2 5 5 2-5 2-2 5-2-5-5-2 5-2Z"),
                    line("M7 13 20 22H14L17 29 14 30 11 23 7 27Z","ink",2)),
        "principal":(PLANE,TRIAD),
        "offset":(LOW,HIGH,line("M16 9v14m-3-11 3-3 3 3m-6 8 3 3 3-3")),
        "mid":(LOW,glass("M2 10 12 2H30L20 10Z"),PLANE),
        "angle":(LOW,datum("M2 27 12 18 15 2 5 11Z"),line("M2 27 12 18"),ROTATE),
        "three":(PLANE,TRIPLE),
        "bisector":(glass("M3 27 10 22V2L3 7Z"),LOW,datum("M3 27 10 22 24 7 17 12Z")),
        "parallel":(LOW,HIGH,points((17,9),r=3)),
        "normal":NORMAL,
        "two":(PLANE,line("M16 3V29"),points((16,3),(16,29))),
        "axis_point":(PLANE,AXIS,points((23,12),r=3)),
        "axes":(PLANE,line("M2 20H29m-5-4 5 4-5 4"),wire("M4 11H30l-4-4m4 4-4 4")),
        "through":(LOW,SIDE,wire("M4 17 29 28")),
        "perpendicular":(PLANE,line("M12 30V3l-4 4m4-4 4 4"),points((22,16),r=3)),
        "coincident":(glass("M2 23 12 14H30L20 23Z"),PLANE,active("M5 6h14M8 2h14")),
        "coefficients":(datum("M4 28 16 3 28 28Z"),wire("M4 16h12M6 22h12"),points((22,16))),
        "work":(TRIAD,LOW,points((12,20))),
        "view":(SHEET,datum("M5 19 11 9H28L22 19Z"),line("M8 27h16m-8-5v5")),
        "series":(LOW,PLANE,HIGH,points((27,24))),
    },
    "axis":{
        "two":(DERIVED,TWO), "direction":(DERIVED,points((6,25),r=3),wire("M3 15 14 4")),
        "principal":(TRIAD,line("M12 26V2m-4 5 4-5 4 5","rose",2.5)),
        "work":(glass("M1 21 12 15H29L18 22Z"),TRIAD,DERIVED),
        "intersection":(LOW,SIDE,active("M5 27 29 16")),
        "normal":(LOW,UP,points((16,7))),
        "parallel":(DERIVED,wire("M12 30 30 12"),points((16,15))),
        "perpendicular":(AXIS,wire("M2 28 25 16"),line("M12 26V2l-4 4m4-4 4 4","rose",2.4)),
        "foot":(AXIS,line("M16 23V5M16 15h7v8","rose",2.2),points((16,5),r=3)),
        "rotate":(AXIS,DERIVED,ROTATE),
        "offset":(wire("M2 19 19 2"),line("M10 30 30 10","rose",2.6),active("M9 10 19 20")),
        "existing":(DERIVED,points((16,15),r=3)),
    },
    "point":{
        "xyz":(TRIAD,points((22,10),r=3),line("M12 10h10v12","ink",1.2)),
        "wcs":(LOW,TRIAD,points((26,14))),
        "mirror":(SIDE,wire("M3 16H29"),points((3,16),(28,16))),
        "existing":(line(oval(16,16,9),"blue"),PIN),
        "between":(wire("M2 26 29 5"),points((3,25),(28,6)),PIN),
        "offset":(wire("M5 25H25V5"),line("M5 25 25 5"),points((5,25),(25,5))),
        "vector":(DIAGONAL,points((4,27),(20,11))),
        "cylindrical":(glass("M5 9V24Q16 32 27 24V9Z"),face(oval(16,9,11,5)),points((26,16))),
        "spherical":(glass(oval(16,16,13)),line(oval(16,16,5,13)),line(oval(16,16,13,5)),points((22,9))),
        "rotate":(UP,ROTATE,points((9,8),(21,21))),
        "axis_plane":(PLANE,DERIVED,PIN),
        "axes":(DERIVED,wire("M5 5 27 27"),PIN),
        "planes":(LOW,SIDE,glass("M5 12 28 4V17L5 25Z"),PIN),
        "project":(LOW,line("M16 5V22m-4-4 4 4 4-4"),points((16,5),(16,22))),
        "closest":(DIAGONAL,line("M16 16 27 27"),PIN,points((27,27))),
        "on_axis":(AXIS,points((21,23),r=3),wire("M4 19V9H21V19")),
    },
    "csys":{
        "offset":(TRIAD,ORIGIN,ROTATE), "three":(TRIAD,points((12,20),(26,24),(3,26))),
        "directions":(TRIAD,active("M7 14V3M17 16 29 19")),
        "snapshot":(SHEET,TRIAD,ORIGIN),
        "rotate":(TRIAD,DIAGONAL,ROTATE),
        "origin_dirs":(TRIAD,points((12,20),r=4),active("M20 13 28 6M21 6H28V13")),
        "plane_dir":(PLANE,TRIAD,points((24,13))),
        "planes":(LOW,SIDE,TRIAD),
        "copy":(TRIAD,wire("M20 10 28 3m-6 0h6v6")),
        "view":(SHEET,TRIAD,line("M5 29H28M18 21V29","ink",2.4),hot(oval(23,10,3.5))),
        "at_point":(TRIAD,ORIGIN,wire("M14 18 25 9"),points((25,9))),
        "vector":(TRIAD,DIAGONAL,points((24,7))),
    },
    "wcs":{
        "move":(TRIAD,ROTATE), "align":(TRIAD,points((12,20),r=3)),
        "plane":(LOW,TRIAD), "reset":(TRIAD,active("M29 9H19m4-4-4 4 4 4")),
        "rotate":(TRIAD,UP,ROTATE),"origin":(TRIAD,points((12,20),(22,8)),line("M12 20 22 8")),
        "direction":(TRIAD,active("M12 20 27 6m-7 0h7v7")),
        "three":(glass("M12 20 26 24 3 26Z"),TRIAD,points((12,20),(26,24),(3,26),r=2.6)),
        "orient":(TRIAD,ORIGIN,wire("M4 11Q15 1 27 14M26 7 27 14 20 14")),
        "view":(SHEET,TRIAD),"local":(LOW,TRIAD,ROTATE),"vector":(TRIAD,DIAGONAL),
    },
}

for _family,_base in FIXED.items():
    PLATES[_family]["frozen"] = (_base, LOCK)

GEOMETRY = {
    "Normal to curve":(datum("M10 4 19 8 21 28 12 24Z"),CURVE,line("M4 15 28 17l-5-4m5 4-6 3")),
    "Along curve":(CURVE,points((2,25),(30,6)),active("M4 17Q8 10 15 12")),
    "Curve tangent":(CURVE,line("M1 12 30 20l-4-5m4 5-6 3")),
    "Planar face":(metal("M3 22 12 14H30L20 22Z"),PLANE),
    "Tangent to face":(FACE,HIGH,points((15,12))),
    "At angle along edge":(FACE,datum("M5 9 16 16 19 2 8 3Z"),ROTATE),
    "Two planes midway":(LOW,HIGH,PLANE,points((16,16))),
    "Two Lines":(PLANE,line("M2 20H29M11 11H31","blue",2.4),points((4,20),(28,11))),
    "Offset from datum":(glass("M2 21 10 15 29 23 21 29Z"),datum("M2 8 10 2 29 10 21 16Z"),
                         line("M10 9v13m-3-10 3-3 3 3m-6 7 3 3 3-3","ink",2)),
    "Face axis":(glass("M4 10v13q12 9 24 0V10Z"),metal(oval(16,10,12,5)),UP),
    "Linear edge":(LOW,DERIVED),"Circle axis":(glass(oval(16,17,13,7)),UP),
    "Intersection of planes":(LOW,SIDE,line("M4 19 28 30","rose",2.6)),
    "Endpoint":(WIRE,points((2,25),r=3)), "Midpoint":CURVE,
    "Arc center":(wire("M3 25A14 14 0 0 1 29 9"),points((16,19),r=3)),
    "Curve parameter":(CURVE,line("M5 15 9 21M20 14l3 6M27 7l4 3")),
    "Intersection":(CURVE,line("M6 4 24 28")),
    "On face":(FACE,PIN), "Body centroid":(metal("M4 8H27V25H4Z"),line("M4 8 27 25M4 25 27 8"),PIN),
    "Plane and direction":(PLANE,TRIAD,UP),
}


def plate(kind,method,light=False):
    layers = GEOMETRY[method] if method in GEOMETRY else PLATES[kind][method]
    if method in GEOMETRY and kind == "csys":
        layers = (layers,TRIAD)
    return svg_layers(_flat(layers),light)


@lru_cache(maxsize=240)
def artwork(kind,method,light=False):
    from ui.style import render_svg
    return render_svg(plate(kind,method,light),kind+"/"+method)
