"""One creation menu for frame-based and topology-based datums.

Changing construction method replaces only the uncommitted input panel. An
edit keeps its original graph node type so existing references stay valid.
"""
from PySide6.QtCore import Qt, QSize, QSignalBlocker
from PySide6.QtWidgets import QListView

from core.geometry_datums import METHODS
from core.options import MODES, TITLES
from .method_art import artwork

CURVE_METHOD = {"axis":"Curve tangent","plane":"Normal to curve",
                "point":"Along curve","csys":"Normal to curve"}
LINK = "support/"
FRAME = "frame/"


def next_name(document, family):
    names = {v["name"] for v in document.nodes.values()}
    names.update(v["name"] for v in document.active.geometry_datums.values())
    i = 1
    while f"{TITLES[family]} {i}" in names:
        i += 1
    return f"{TITLES[family]} {i}"


def frame_modes(family, editing=False):
    """Inferred is a creation route. Only resolved methods belong in the model."""
    modes = MODES[family]
    if family != "plane" or editing:
        return [(key, label) for key, (label, _) in modes.items()]
    labels = {"offset": "At Distance", "angle": "At Angle"}
    return [("inferred", "Inferred")] + [
        (key, labels.get(key, label)) for key, (label, _) in modes.items()
    ]


def _plane_order(box):
    """Leave the methods in the same places when a pick changes panel type."""
    common = ("inferred", "offset", "angle", "bisector", "three", "Two Lines",
              "Tangent to face", "coincident", "normal", "Normal to curve",
              "principal", "work", "view", "coefficients")
    current = box.currentData()
    items = {}
    for i in range(box.count()):
        route = box.itemData(i)
        items[route.removeprefix(LINK).removeprefix(FRAME)] = (box.itemText(i), route)
    with QSignalBlocker(box):
        box.clear()
        for key in dict.fromkeys((*common, *MODES["plane"], *METHODS["geometry_plane"])):
            box.addItem(*items[key])
        box.setCurrentIndex(box.findData(current))


def decorate(box, family, dark=False):
    box.setProperty("constructionFamily", family)
    for i in range(box.count()):
        method = box.itemData(i)
        if isinstance(method,(list,tuple)):
            method = method[0]
        if not isinstance(method,str):
            continue
        name = method.removeprefix(LINK).removeprefix(FRAME)
        sign = artwork(family,name,dark)
        if box.itemIcon(i).cacheKey() != sign.cacheKey():
            box.setItemIcon(i,sign)


def setup(panel, box, *, geometry=False):
    family = panel.kind.removeprefix("geometry_")
    if not panel.uid and family in MODES:
        if geometry:
            for key,label in frame_modes(family):
                box.addItem(label,FRAME+key)
        else:
            for method in METHODS["geometry_"+family]:
                box.addItem(method,LINK+method)
        if family == "plane":
            _plane_order(box)
    box.setAccessibleName("Plane Type" if family == "plane" else "Construction method")
    box.setIconSize(QSize(23,23))
    box.setMaxVisibleItems(17)
    view = QListView()
    view.setTextElideMode(Qt.ElideRight)
    view.setMinimumWidth(280)
    view.setUniformItemSizes(True)
    box.setView(view)
    decorate(box,family,getattr(panel.window.tabs, "dark", False))


def change(panel, method, pick=""):
    if not isinstance(method,str) or not method.startswith((LINK,FRAME)):
        return False
    w = panel.window
    if panel.uid or w.editor is not panel:
        return False
    family = panel.kind.removeprefix("geometry_")
    title = panel.name.text() if panel.kind in MODES else panel.fields["name"].text()
    route = ("geometry_"+family+"/"+method[len(LINK):] if method.startswith(LINK)
             else family+"/"+method[len(FRAME):])
    # Hand the current selection to the new panel before it builds its preview.
    w.dispose_editor()
    w.command(route)
    new = w.editor
    if new is not None:
        edit = new.name if new.kind in MODES else new.fields["name"]
        edit.setText(title)
        # Geometry tasks consume a preselected subobject during construction.
        # Replaying it would put the same edge in both slots of Two Lines.
        if pick and method.startswith(LINK) and not (":" in pick and w.view.selected == pick):
            new.take(pick)
    return True


def on_curve(panel, uid):
    if panel.uid or panel.kind not in CURVE_METHOD or not uid:
        return False
    obj,sep,sub = uid.partition(":")
    shape = panel.d.active.shapes.get(obj)
    if shape is None or (sep and not sub.startswith("Edge")) or (not sep and (shape.Faces or not shape.Edges)):
        return False
    return change(panel, LINK+CURVE_METHOD[panel.kind],uid)
