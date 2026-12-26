"""Move Component path construction and temporary measurement witnesses."""

from math import dist

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen

from assembly.kinematics import travel
from core.frames import ABS
from core.rigid import inverse, pose
from core.units import UNITS


PATH_RULES = ("Report path", "Stop before")
COLORS = ("#007e76", "#da4f16")


def route(task, cid, goal):
    d = task.d
    first = d.active.poses[cid]
    v = task.inputs()
    if v["motion"] != "Dynamic":
        return [travel.between(first, goal)]
    q = d.result.quantities
    delta = tuple(q.read(v[k], "length") for k in "xyz")
    angles = tuple(q.read(v["r" + k], "angle") for k in "xyz")
    spaces = {"Parent": ABS, "Local": first, "Absolute": inverse(d.model.world[d.work])}
    pivot = d.active.frames[v["pivot"]].o if v["pivot"] else None
    groups = [*task.placement.history, task.placement._pending()]
    items = travel.dynamic(first, delta, angles, spaces[v["space"]], pivot, groups, q)
    if any(dist(a, b) > 1e-7 for a, b in zip(pose(goal), pose(items[-1].at(1)))):
        raise ValueError("Cannot reconstruct this grip move. Check one movement at a time.")
    return items


class Witness:
    """Label both occurrence paths, even if a measured component is hidden."""

    def __init__(self, task, model, row, caption):
        self.caption = caption
        self.paths = [row[k] for k in ("a", "b")]
        self.names = [model.label(path) for path in self.paths]
        if self.names[0] == self.names[1]:
            self.names = [name + " · " + path[-6:] for path, name in zip(self.paths, self.names)]
        self.points = [model.world[task.d.work].local_point(p) for p in row["points_mm"]]
        self.drawn = False
        task.path_colors = {
            path: QColor(rgb).getRgbF()[:3] for path, rgb in zip(self.paths, COLORS)
        }

    def move(self, view, pos):
        pass

    def paint(self, view):
        p = view.p
        p.save()
        try:
            a, b = [view.project(q) for q in self.points]
            p.setPen(QPen(QColor("#ffffff"), 4))
            p.drawLine(a, b)
            p.setPen(QPen(QColor("#303844"), 1.5))
            p.drawLine(a, b)
            for n, pt in enumerate((a, b)):
                p.setPen(QPen(QColor("#ffffff"), 2))
                p.setBrush(QColor(COLORS[n]))
                p.drawEllipse(pt, 10 - n * 5, 10 - n * 5)
            metrics = p.fontMetrics()
            text = [self.caption, *self.names]
            width = max(
                24, min(view.width() - 24, max(metrics.horizontalAdvance(s) for s in text) + 35)
            )
            height = metrics.height() + 3
            box = QRectF(12, 35, width, 3 * height + 10)
            p.setPen(QPen(QColor("#889aaa"), 1))
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawRoundedRect(box, 5, 5)
            for n, line in enumerate(text):
                y = box.y() + 5 + n * height
                if n:
                    p.setBrush(QColor(COLORS[n - 1]))
                    p.setPen(Qt.NoPen)
                    p.drawEllipse(QPointF(25, y + height / 2), 5, 5)
                p.setPen(QColor("#243346"))
                p.drawText(
                    QRectF(34, y, width - 26, height),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    metrics.elidedText(line, Qt.ElideMiddle, max(1, int(width - 27))),
                )
            self.drawn = True
        finally:
            p.restore()


def inspect(controls, cid, goal, requested, solve):
    task = controls.task
    doc = task.d
    segments = route(task, cid, goal)
    info = travel.check(
        doc,
        requested,
        segments,
        solve,
        minimum=task.value("minimum"),
        step=task.value("path_step"),
        stop=task.value("contact_rule") == "Stop before",
    )
    controls.path = info
    scale = UNITS[doc.units][0]
    measurement = info.row
    if not measurement:
        controls.note += "\nNo solid pairs changed relative position."
        return requested
    fraction = f"move {info.segment}/{len(segments)} · {100 * info.fraction:.3g}%"
    if info.stopped:
        label = "Stopped · " + fraction if info.change else "Blocked at the start"
    elif measurement["blocked"]:
        label = "Path violation · " + fraction
    else:
        label = "Closest sample"
    mark = controls.highlight(requested.model, measurement, label)
    names = " ↔ ".join(mark.names)
    if not info.change:
        raise ValueError(
            "No accepted movement before the violation · "
            + names
            + ". Check the starting gap or reduce the minimum."
        )
    stats = f"{info.poses} poses · {info.tests} exact checks"
    if info.stopped:
        task.ok.setText("Accept stop")
        task.apply.setText("Apply stop")
        p = info.change.model.parts[doc.target].poses[cid]
        xyz = ", ".join(f"{x / scale:.6g}" for x in p.o)
        gap = (
            f"{info.safe_gap / scale:.6g} {doc.units} gap"
            if info.safe_gap is not None
            else "Last accepted pose"
        )
        detail = f"{gap} · XYZ ({xyz}) {doc.units}"
    elif measurement["blocked"]:
        violation = (
            f"{measurement['volume_mm3'] / scale**3:.5g} {doc.units}³ overlap"
            if measurement["kind"] == "Penetration"
            else f"{measurement['gap_mm'] / scale:.6g} {doc.units} gap"
        )
        detail = violation + " · OK uses the requested endpoint"
    else:
        detail = f"{measurement['gap_mm'] / scale:.6g} {doc.units} gap · No violation sampled"
    controls.note += f"\n{label} · {names}\n{detail}\n{stats}"
    return info.change
