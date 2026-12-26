"""Screen-space candidate tests. The results are references to the current exact model."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainterPath, QPolygonF

from core.features import reference_type

RULES = {
    "Inside": frozenset(("in",)),
    "Outside": frozenset(("out",)),
    "Crossing": frozenset(("cross",)),
    "Inside/Crossing": frozenset(("in","cross")),
    "Outside/Crossing": frozenset(("out","cross")),
}


def outline(mode, points):
    path = QPainterPath()
    if len(points) < 2:
        return path
    if mode == "select_circle":
        delta = points[-1] - points[0]
        radius = (delta.x()**2 + delta.y()**2)**.5
        if radius >= 3:
            path.addEllipse(points[0], radius, radius)
    elif mode in ("select_polygon","select_lasso"):
        if len(points) >= 3:
            path.addPolygon(QPolygonF(points))
            path.closeSubpath()
    else:
        rect = QRectF(points[0], points[-1]).normalized()
        if min(rect.width(),rect.height()) >= 3:
            path.addRect(rect)
    return path


@dataclass(frozen=True)
class Target:
    uid: str
    # Rows are projected points, line segments or filled triangles. Artificial cut
    # faces are excluded and each part of a clipped object keeps its source index.
    cells: np.ndarray

    def relation(self, path):
        xy = self.cells[:, :, :2]
        low = xy.min(axis=(0, 1))
        high = xy.max(axis=(0, 1))
        box = QRectF(QPointF(*low), QPointF(*high)).adjusted(-.001,-.001,.001,.001)
        if not path.boundingRect().intersects(box):
            return "out"
        if path.contains(box):
            return "in"
        if not path.intersects(box):
            return "out"
        # For a concave lasso, testing just the endpoints misses a line that
        # crosses the same boundary twice. Also handle a window inside a face.
        inside = outside = False
        for cell in xy:
            if len(cell) == 1:
                intersects = contained = path.contains(QPointF(*cell[0]))
            else:
                part = QPainterPath(QPointF(*cell[0]))
                for point in cell[1:]:
                    part.lineTo(QPointF(*point))
                if len(cell) > 2:
                    part.closeSubpath()
                if part.isEmpty():
                    intersects = contained = path.contains(QPointF(*cell[0]))
                else:
                    contained = path.contains(part)
                    intersects = contained or path.intersects(part)
            if intersects and not contained:
                return "cross"
            inside |= intersects
            outside |= not contained
            if inside and outside:
                return "cross"
        return "in" if inside else "out"


def _details(uid, pixels, indices, names, prefix):
    if not len(names):
        return
    # Group once. A large part can have thousands of faces in the same range.
    order = names.argsort(kind="stable")
    keys, starts = np.unique(names[order],return_index=True)
    for name, chunk in zip(keys,np.split(order,starts[1:])):
        if name > 0:
            yield Target(f"{uid}:{prefix}{int(name)}", pixels[indices[chunk]])


def _geometry(v, types, *, include_features):
    for item, pixels in v.scene.pick_geometry(v):
        mesh = item.mesh
        if "face" in types:
            yield from _details(item.uid,pixels,mesh.triangles,mesh.faces,"Face")
        if "edge" in types:
            yield from _details(item.uid,pixels,mesh.segments,mesh.edges,"Edge")
        if ("all" in types or "component" in types or mesh.kind in types
                or ("body" in types and mesh.kind in ("solid","sheet"))
                or (include_features and "feature" in types)):
            cells = mesh.triangles if mesh.triangles.size else mesh.segments
            yield Target(item.uid, pixels[cells] if cells.size else pixels[:,None,:])


def _references(v, types):
    by_id = defaultdict(list)
    for _, uid, primitive in v.hits:
        kind = reference_type(v.nodes, uid)
        if "all" not in types and kind not in types and not (kind=="axis" and "direction" in types):
            continue
        if isinstance(primitive, QPointF):
            a = b = primitive
            by_id[uid].append(((a.x(),a.y()),(b.x(),b.y())))
        else:
            points = list(primitive)
            if len(points)>2:
                points.append(points[0])
            for a,b in zip(points,points[1:]):
                by_id[uid].append(((a.x(),a.y()),(b.x(),b.y())))
    for uid, segments in by_id.items():
        yield Target(uid, np.asarray(segments))


def targets(window, *, include_features=False, geometry_only=False):
    """Visible items in this projection, before any selection is mutated."""
    types = set(window.filters.rules) or {"all"}
    v = window.view
    screen = QRectF(v.rect()).adjusted(-.1,-.1,.1,.1)
    def visible(target):
        if not window.selection.accepts(target.uid):
            return False
        xy = target.cells[:,:,:2]
        low, high = xy.min(axis=(0,1)), xy.max(axis=(0,1))
        return (np.isfinite((low,high)).all() and low[0]<=screen.right() and low[1]<=screen.bottom()
                and high[0]>=screen.left() and high[1]>=screen.top())
    groups = [_geometry(v,types,include_features=include_features)]
    if not geometry_only:
        groups.append(_references(v,types))
    return [entry for group in groups for entry in group if visible(entry)]


def pick_area(window, path, rule):
    if path.isEmpty():
        return ()
    allowed = RULES[rule]
    return tuple(t.uid for t in targets(window) if t.relation(path) in allowed)


def marks(window, selected, role="picked"):
    """Combine highlights by visible owner, retaining occurrence paths."""
    by_id = {}
    for uid in selected:
        key, _, sub = uid.partition(":")
        if not sub:
            if key in window.occ_items:
                for sid,item in window.scene_ids.items():
                    path = item.get("path", "")
                    if path == key or path.startswith(key + "/"):
                        by_id[sid] = None
            elif key in window.scene_ids:
                by_id[key] = None
        elif sub.startswith(("Face","Edge")) and sub[4:].isdigit():
            group = by_id.setdefault(key, ([], []))
            if group:
                group[int(sub.startswith("Edge"))].append(int(sub[4:]))
    return tuple((key,role,tuple(parts[0]),tuple(parts[1])) if parts else (key,role,(),())
                 for key,parts in by_id.items())
