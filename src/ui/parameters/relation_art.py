"""Original motion and contact drawings for the position controls."""
from functools import lru_cache
from ui.tool_icons import svg_layers
from ui.viewport.glyphs import active, datum, drum, glass, hot, line, mark, metal, oval, points, wire, _layers

FACES=(metal("M3 5h7v22H3Z"),hot("M22 5h7v22h-7Z"))
JOIN=(metal("M3 6h13v20H3Z"),hot("M16 6h13v20H16Z"))
PIN=(drum(16,10,8,12),line("M16 2v28","blue",1.9))
LOCK=(glass("M17 18h13v12H17Z"),line("M20 18v-3a3.5 3.5 0 0 1 7 0v3"),line("M23.5 22v4"))
ANGLES=(wire("M3 27 25 4M3 27h26"),active("M13 17q5 4 5 10"))
SPIN=mark("M3 10A14 6 0 1 1 15 16l4-4m-4 4 5 3","rim",2)
SLIDE=mark("M24 3v25m-4-5 4 5 4-5M20 8l4-5 4 5","blue",2)
ART={
    "Align": (FACES,wire("M15 3v26"),mark("M4 10h8l-3-3m3 3-3 3M20 20h8l-3-3m3 3-3 3")),
    "Align/Lock": (FACES,wire("M16 3v26"),mark("M5 11h7l-3-3m3 3-3 3M20 11h7l-3-3m3 3-3 3"),LOCK),
    "Touch": (JOIN,mark("M3 16h10l-4-4m4 4-4 4M29 16H19l4-4m-4 4 4 4")),
    "Distance": (FACES,line("M11 16h10M14 12l-4 4 4 4M18 12l4 4-4 4","blue")),
    "Coaxial": (glass(oval(16,8,12,5)),hot(oval(16,24,12,5)),mark("M16 2v28","blue",3.2)),
    "Angle": (ANGLES,hot("M8 24l6-6 2 6Z")),
    "Parallel": (wire("M3 27 18 4"),active("M14 27 29 4"),line("M6 12l4 5 6-1M17 12l4 5 6-1")),
    "Perpendicular": (wire("M6 4v22h22"),active("M6 16h10v10")),
    "Concentric": (glass(oval(16,16,13)),hot(oval(16,16,7)),line("M11 16h10M16 11v10")),
    "Coincident": (wire("M4 28 27 4"),active("M4 5l23 22"),points((16,16),r=4)),
    "Lock rotation": (PIN,LOCK),
    "Rigid": (JOIN,mark("M4 10h24M4 22h24"),points((8,10),(23,22))),
    "Slide": (metal("M3 3h14v26H3Z"),hot("M6 12h9v8H6Z"),SLIDE),
    "Hinge": (glass("M2 8 15 4v20L2 29Z"),hot("M15 4l14 6v19l-14-5Z"),drum(15,9,3,16),SPIN),
    "Cylindrical": (drum(12,10,7,15),mark("M12 3v27","blue",1.5),SPIN,SLIDE),
    "Ball": (hot(oval(16,13,9)),glass("M3 13a13 13 0 0 0 26 0l-5 1a8 8 0 0 1-16 0Z"),wire("M10 29h12")),
    "Planar": (datum("M2 23 13 13 30 19 19 29Z"),glass("M2 13 13 3 30 9 19 19Z"),line("M16 7v16")),
    "Bond": (JOIN,mark("M4 19l8-8 8 8 8-8","blue",2.7)),
    "Center": (FACES,line("M16 2v28","blue"),points((16,16),r=3)),
    "Auto Align": (FACES,wire("M2 16h28"),mark("M13 3l-3 8h6l-2 8 8-12h-6l2-4Z","rim",2)),
    "Fit": (glass(oval(16,17,13,10)),hot(oval(16,17,8,6)),mark("M16 2V17M11 12 16 17 21 12","ink")),
}


@lru_cache(maxsize=60)
def artwork(kind,dark=False):
    from ui.style import icon, render_svg
    if kind not in ART:
        return icon("constraint",dark)
    return render_svg(svg_layers(_layers(ART[kind]),dark),"relation_"+kind)


def decorate(box,dark=False):
    from PySide6.QtCore import QSize
    box.setProperty("relationMethods",True)
    box.setIconSize(QSize(21,21))
    for i in range(box.count()):
        plate=artwork(box.itemData(i),dark)
        if box.itemIcon(i).cacheKey()!=plate.cacheKey():
            box.setItemIcon(i,plate)
