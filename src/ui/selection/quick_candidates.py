"""Identify QuickPick candidates from the displayed B-rep, independent of the view mesh."""
from dataclasses import dataclass

from core.features import reference_type
from .filtering import CURVES, SURFACES, type_of_curve, type_of_surface
from .selection_art import filter_icon


CATEGORIES = (
    ("construction", "Construction Objects"), ("feature", "Features"),
    ("body", "Body Objects"), ("face", "Faces"), ("edge", "Edges"),
    ("component", "Components"), ("annotation", "Annotations"),
)
# A cylinder describes the surface here, not an assembly joint.
SURFACE_JA = dict(Plane="平面", Cylinder="円筒面", Cone="円すい面", Sphere="球面",
                  Torus="トーラス面", BSplineSurface="Bスプライン面", BezierSurface="ベジェ面",
                  SurfaceOfRevolution="回転面", SurfaceOfExtrusion="押し出し面",
                  OffsetSurface="オフセット面", Other="その他の面")
CURVE_JA = dict(Line="直線", Arc="円弧", Circle="円", Ellipse="楕円", Parabola="放物線",
                Hyperbola="双曲線", BSplineCurve="Bスプライン", BezierCurve="ベジェ曲線",
                OffsetCurve="オフセット曲線", Other="その他の曲線")


@dataclass(frozen=True)
class Detail:
    family: str
    key: str = ""
    title: str = ""
    geometry: str = ""

    def icon(self, dark):
        kind = "curve" if self.family == "construction" else self.family
        if self.key == "sketch":
            return filter_icon("feature", dark, subtype="sketch")
        if self.key in ("csys", "plane", "axis", "point"):
            return filter_icon(self.key, dark)
        return filter_icon(kind, dark, subtype=self.geometry or self.key)


def describe(w, uid, family):
    owner, _, item = uid.partition(":")
    row = w.scene_ids.get(owner)
    op = w.records.get(owner, {}).get("op", "")
    ja = w.appearance.language == "ja"
    if family == "feature":
        return Detail(family, geometry=op)
    if family == "construction":
        datum = reference_type(w.view.nodes, uid)
        if datum in ("csys", "plane", "axis", "point"):
            return Detail(family, datum, {"csys":"Datum CSYS", "plane":"Datum Plane",
                                        "axis":"Datum Axis", "point":"Point"}[datum])
        if op == "sketch":
            return Detail(family, "sketch", "Sketch")
    if row is not None:
        try:
            shape = row["shape"]
            if family == "face":
                key = type_of_surface(shape.getElement(item))
                return Detail(family, key, (SURFACE_JA if ja else dict(SURFACES))[key])
            if family == "edge":
                key = type_of_curve(shape.getElement(item))
                return Detail(family, key, (CURVE_JA if ja else dict(CURVES))[key])
            if family == "body":
                return Detail(family, "solid", "Solid Body") if shape.Solids else Detail(family, "sheet", "Sheet Body")
            if family == "construction":
                edges = shape.Edges
                if not edges:
                    return Detail(family, "point", "Point")
                curve = type_of_curve(edges[0]) if len(edges) == 1 else ""
                return Detail(family, "curve", "Curves", curve)
        except (IndexError, KeyError, AttributeError, RuntimeError, ValueError):
            # A pending collector may supply a virtual item. Keep its own
            # category and let its original callback validate the hit.
            pass
    return Detail(family)


def relative_age(w, details):
    """Only label an unambiguous pair in the current Work Part's feature order."""
    if len(details) != 2:
        return {}
    keys = set(details)
    sheets = all(v.family == "body" and v.key == "sheet" for v in details.values())
    free_pair = ({v.geometry for v in details.values()} in ({"Line", "Arc"}, {"Line", "BSplineCurve"})
                 and all(v.key == "curve" and w.records.get(k, {}).get("op") == "imported"
                         for k, v in details.items()))
    if not (sheets or free_pair):
        return {}
    order = [f["id"] for f in w.doc.design[w.doc.target]["features"] if f["id"] in keys]
    return {order[0]:"Older", order[1]:"Newer"} if len(order)==2 else {}


def populate_filters(box, details, dark):
    """Offer refinements only when they separate the current candidates."""
    box.addItem(filter_icon("all", dark), "All Objects", "")
    for key, caption in CATEGORIES:
        rows = [row for row in details if row.family == key]
        if not rows:
            continue
        box.addItem(Detail(key).icon(dark), caption, key)
        values = {v.key:v for v in rows}
        if len(values) > 1:
            for value in sorted(values):
                row = values[value]
                if row.title:
                    box.addItem(row.icon(dark), row.title, key + "/" + value)
