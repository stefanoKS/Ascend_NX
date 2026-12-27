"""Project for hit testing only. Every accepted location comes from the work model."""

from dataclasses import dataclass
from itertools import combinations
from math import hypot
from types import SimpleNamespace

import Part
from PySide6.QtCore import QPointF

from core.cad_values import point
from core.frames import ABS, dot, sub
from modeling.curve.snap_points import crossings, point_on, quadrants, reference
from ui.viewport.curve_grip import CurveGrip


@dataclass(frozen=True)
class Snap:
    uid: str
    kind: str
    xyz: tuple
    error: float
    fraction: float | int | None = None
    other: str = ""
    crossing: tuple = ()

    def link(self, panel):
        owner, _, subname = self.uid.partition(":")
        if self.kind == "point":
            return self.uid
        shape = panel.d.active.shapes[owner]
        if self.kind == "vertex":
            return dict(owner=owner, kind="vertex")
        link = reference(owner, shape, subname, self.kind, self.fraction)
        if self.kind == "intersection":
            key, _, name = self.other.partition(":")
            link["other"] = reference(key, panel.d.active.shapes[key], name, "intersection")
            link["crossing"] = list(self.crossing)
        return link


def _allowed(p, uid):
    w = p.window
    key = uid.partition(":")[0]
    row = w.scene_ids.get(key)
    if not row or row.get("preview") or row.get("context") or row.get("path") != p.d.work:
        return False
    if key not in p.eligible or key not in p.d.active.shapes or not row.get("pickable", True):
        return False
    if not w.view.visible(key):
        return False
    if w.view.pick_filter == "curve" and row["shape"].Faces:
        return False
    return w.selection.accepts(uid)


def _score(view, pos, uid, kind, xyz, fraction=None, *, limit=8):
    clip = view.clip
    if clip and dot(sub(xyz, clip.origin), clip.normal) > 1e-7:
        return None
    delta = view.project(xyz) - pos
    gap = hypot(delta.x(), delta.y())
    if gap <= limit:
        return Snap(uid, kind, tuple(xyz), gap, fraction)


def _centers(p, key):
    """Centers can be far from any visible segment. Cache exact conic locations only."""
    cache = p.grips.centers
    if key not in cache:
        shape = p.d.active.shapes[key]
        cache[key] = [(key + ":Edge" + str(i), tuple(point_on(edge, "center")))
                      for i, edge in enumerate(shape.Edges, 1)
                      if isinstance(edge.Curve, (Part.Circle, Part.Ellipse))]
    return cache[key]


def _intersections(p, pos, edges):
    """Both hits must be in the Work Part. A crossing in projection is insufficient."""
    cache = p.grips.crossings
    for a, b in combinations(sorted(edges), 2):
        if (a, b) not in cache:
            if len(cache) >= 128:
                cache.clear()
            cache[a, b] = crossings(edges[a], edges[b])
        for order, pt in cache[a, b]:
            hit = _score(p.window.view, pos, a, "intersection", tuple(pt))
            if hit:
                yield Snap(a, hit.kind, hit.xyz, hit.error, other=b, crossing=order)


def find(p, pos):
    """Return the best alternatives, keeping coincident supports for QuickPick."""
    w, view = p.window, p.window.view
    pos = QPointF(pos)
    mode = p.grips.bar.mode
    if mode == "free":
        return []
    discrete, interior = [], []
    if mode in ("infer", "point") and view.pick_filter in ("all", "point", "mixed"):
        choices = p.fields["link_point"]
        for i in range(1, choices.count()):
            uid = choices.itemData(i)
            frame = p.d.active.frames.get(uid)
            if frame and view.displayed(uid, "point") and w.selection.accepts(uid):
                hit = _score(view, pos, uid, "point", frame.o)
                if hit:
                    discrete.append(hit)
        for uid in view.scene.hits(view, pos, "point"):
            if _allowed(p, uid):
                shape = p.d.active.shapes[uid]
                if not shape.Edges and len(shape.Vertexes) == 1:
                    hit = _score(view, pos, uid, "vertex", tuple(point(shape.Vertexes[0])))
                    if hit:
                        discrete.append(hit)
    if view.pick_filter not in ("all", "curve", "edge", "feature", "mixed"):
        return _best(discrete)
    if mode in ("center", "infer"):
        for owner, row in w.scene_ids.items():
            if (owner not in p.eligible or owner not in p.d.active.shapes
                    or row.get("preview") or row.get("context")):
                continue
            frame = row.get("frame", ABS)
            for uid, local in _centers(p, owner):
                hit = _score(view, pos, uid, "center", frame.point(local))
                if hit and _allowed(p, uid):
                    discrete.append(hit)
    ambiguous = False
    nearby = {}
    edge_hits = view.scene.hits(view, pos, "edge")
    if mode == "infer" and any(
        key.partition(":")[0] in p.d.active.shapes and p.d.active.shapes[key.partition(":")[0]].Faces
        for key in edge_hits
    ):
        from ui.selection.inference import front_details

        front, _ = front_details(view, pos, p.d.active.shapes)
        # Retain shown profiles independently of a solid behind the sketch.
        edge_hits = [hit for hit in edge_hits if hit in front or (
            (owner := hit.partition(":")[0]) in p.d.active.shapes and not p.d.active.shapes[owner].Faces)]
    for uid in edge_hits:
        if not _allowed(p, uid):
            continue
        owner, _, name = uid.partition(":")
        edge = p.d.active.shapes[owner].getElement(name)
        frame = w.scene_ids[owner].get("frame", ABS)
        nearby[uid] = edge
        if mode == "center" and isinstance(edge.Curve, (Part.Circle, Part.Ellipse)):
            # Explicit Arc Center also accepts a click on the rim.
            xyz = frame.point(tuple(point_on(edge, "center")))
            if _score(view, view.project(xyz), uid, "center", xyz):
                discrete.append(Snap(uid, "center", xyz, 0.0))
        if mode in ("infer", "quadrant"):
            for n, vertex in quadrants(edge):
                hit = _score(view, pos, uid, "quadrant", frame.point(tuple(vertex)), n)
                if hit:
                    discrete.append(hit)
        if not edge.isClosed():
            for kind in ("start", "end", "mid"):
                if mode not in ("infer", "end" if kind == "start" else kind):
                    continue
                xyz = frame.point(tuple(point_on(edge, kind)))
                hit = _score(view, pos, uid, kind, xyz)
                if hit:
                    discrete.append(hit)
        if mode in ("infer", "curve") and not discrete:
            projector = SimpleNamespace(project=lambda point: view.project(frame.point(point)))
            try:
                t = CurveGrip.closest(edge, projector, pos)
            except ValueError:
                ambiguous = True
                continue
            low, high = edge.ParameterRange
            xyz = frame.point(tuple(edge.valueAt(t)))
            hit = _score(view, pos, uid, "curve", xyz, (t-low)/(high-low))
            if hit:
                interior.append(hit)
    if not discrete and mode in ("intersection", "infer") and len(nearby) > 1:
        # Avoid quadratic work on large edge stacks. QuickPick still separates them.
        if len(nearby) <= 8:
            discrete.extend(_intersections(p, pos, nearby))
        elif mode == "intersection":
            raise ValueError("Zoom in to separate the snap points.")
    if ambiguous and not discrete and not interior:
        raise ValueError("Turn the view to identify one position on this curve.")
    return _best(discrete or interior)


def _best(candidates):
    if not candidates:
        return []
    ordered = sorted(candidates, key=lambda item: (item.error, item.kind == "point"))
    selected = {}
    for item in ordered:
        if item.error - ordered[0].error > .75:
            break
        if (item.uid in selected and (selected[item.uid].xyz != item.xyz
                                      or selected[item.uid].other != item.other)):
            raise ValueError("Zoom in to separate the snap points.")
        selected[item.uid] = item
    return list(selected.values())
