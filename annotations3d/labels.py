"""Project occurrence-local witnesses in the visible scene. Text always reads upright."""

from math import hypot

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPolygonF

from core.frames import dot
from core.rigid import compose, relative, unpack

_COLORS = {
    "Workshop": ("#153e65", "#f7fcff", 13),
    "Inspection": ("#00584b", "#f0fffa", 14),
    "Compact": ("#473465", "#faf8ff", 11),
}


def positions(model, work, scene, preview):
    frames = {
        i["path"] + "@" + i["feature"]: i["frame"]
        for i in scene.values()
        if i.get("pickable", True) and not i.get("representation")
    }
    cameras = {
        v["name"]: relative(model.world[work], unpack(v["camera"]))
        for v in model.display.get("views", [])
    }
    items = []
    for row in model.annotations.values():
        if row["hidden"] or row["errors"] or not row["points"]:
            continue
        if any(key not in frames for key, _ in row["points"]):
            continue
        camera = cameras.get(row["view"])
        if row["view"] and not camera:
            continue
        pts = [frames[key].point(pt) for key, pt in row["points"]]
        plane = compose(frames[row["target"]], row["axes"]) if row["axes"] else None
        items.append(
            dict(row=row, points=pts, plane=plane, camera=camera, preview=row["id"] == preview)
        )
    return items


def _dir(p, fallback):
    length = hypot(p.x(), p.y())
    return p / length if length > 1e-5 else fallback


def _frame(view, item):
    ortho = item["plane"]
    x = QPointF(1, 0)
    y = QPointF(0, -1)
    if ortho:
        p = view.project(ortho.o)
        x = _dir(view.project(ortho.point((1, 0, 0))) - p, x)
        y = _dir(view.project(ortho.point((0, 1, 0))) - p, y)
        if abs(x.x() * y.y() - x.y() * y.x()) < 0.12:
            y = QPointF(x.y(), -x.x())
    return (-x, -y) if item["row"]["flip"] else (x, y)


def _box(view, center, w, h, hits):
    x = max(6, min(center.x() - w / 2, view.width() - w - 6))
    y = max(6, min(center.y() - h / 2, view.height() - h - 6))
    initial = QRectF(x, y, w, h)
    for i in range(1 + min(32, 2 * len(hits))):
        delta = (i + 1) // 2 * (h + 5) * (-1 if i % 2 == 0 else 1)
        rect = initial.translated(0, delta)
        if rect.top() < 4 or rect.bottom() > view.height() - 4:
            continue
        if all(not rect.intersects(b) for b in hits.values()):
            return rect
    return initial


def _leader(v, points, box, ink, kind):
    p = v.p
    center = box.center()
    q = points[0]
    if len(points) == 2:
        a, b = points
        line = b - a
        size = hypot(line.x(), line.y())
        if size > 12:
            u = line / size
            n = QPointF(-u.y(), u.x())
            d = QPointF.dotProduct(center - a, n)
            h = n * (d * 0.64)
            v.pen(ink, 0.95)
            p.drawLine(a, a + h)
            p.drawLine(b, b + h)
            q = (a + b) / 2 + h
            v.arrow(q, a + h, ink, 1.25)
            v.arrow(q, b + h, ink, 1.25)
        else:
            q = (a + b) / 2
    side = box.left() if q.x() < center.x() else box.right()
    tail = QPointF(side, center.y())
    bend = tail + QPointF(-10 if q.x() < center.x() else 10, 0)
    v.pen(ink, 1.3)
    p.drawLine(bend, tail)
    if kind == "inspection_datum":
        v.pen(ink, 1.3)
        p.drawLine(q, bend)
        u = _dir(bend - q, QPointF(0, -1))
        n = QPointF(-u.y(), u.x())
        p.setBrush(QColor(ink))
        p.drawPolygon(QPolygonF([q - n * 4, q + n * 4, q + u * 7]))
    else:
        v.arrow(bend, q, ink, 1.25)


def labels(view):
    p = view.p
    p.save()
    try:
        for item in view.annotation_items:
            row = item["row"]
            uid = row["id"]
            cam = item["camera"]
            if (
                cam
                and not item["preview"]
                and (dot(cam.x, view.camera.x) < 0.99999 or dot(cam.y, view.camera.y) < 0.99999)
            ):
                continue
            pts = [view.project(pt) for pt in item["points"]]
            if not any(QRectF(view.rect()).contains(z) for z in pts):
                continue
            selected = uid in (view.selected, view.hover)
            ink, bg, px = _COLORS[row["appearance"]]
            if item["preview"]:
                ink, bg = "#006b8f", "#dff6ff"
            elif selected:
                ink, bg = "#924713", "#fff0d6"
            font = QFont("Segoe UI")
            font.setPixelSize(px)
            font.setWeight(QFont.Weight.DemiBold)
            p.setFont(font)
            metrics = QFontMetricsF(font)
            h = metrics.height() + 9
            text = row["text"]
            if row["kind"] == "surface_finish":
                text = "Finish · " + text
            cells = row.get("cells")
            w = (
                sum(metrics.horizontalAdvance(c) + 16 for c in cells)
                if cells
                else metrics.horizontalAdvance(text) + 18
            )
            limit = max(50, view.width() - 16)
            if w > limit:
                cells = None
                text = metrics.elidedText(text, Qt.ElideRight, limit - 18)
                w = limit
            first = sum(pts, QPointF()) / len(pts)
            x, y = _frame(view, item)
            box = _box(view, first + x * row["dx"] + y * row["dy"], w, h, view.annotation_hits)
            _leader(view, pts, box, ink, row["kind"])
            view.pen(ink, 1.7 if selected or item["preview"] else 1.15)
            p.setBrush(QColor(bg))
            if cells or row["kind"] == "inspection_datum":
                p.drawRect(box)
            else:
                p.drawRoundedRect(box, 4, 4)
            if cells:
                left = box.left()
                for i, c in enumerate(cells):
                    if i:
                        p.drawLine(QPointF(left, box.top()), QPointF(left, box.bottom()))
                    width = metrics.horizontalAdvance(c) + 16
                    p.drawText(QRectF(left, box.top(), width, h), Qt.AlignCenter, c)
                    left += width
            else:
                p.drawText(box, Qt.AlignCenter, text)
            view.annotation_hits[uid] = box
    finally:
        p.restore()
