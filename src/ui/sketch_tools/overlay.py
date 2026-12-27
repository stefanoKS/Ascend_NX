"""Temporary sketch feedback and planar snaps. No picking by transient mesh vertices."""

from dataclasses import dataclass
from math import cos, dist, hypot, sin

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import QApplication

from core.units import UNITS
from core.features import reference_type
from sketching.constraints import contact as tangent_point
from sketching.geometry import point as local_point, refs, resolved, segment
from sketching.inference import Rim, Tangency, circle_hit, projections, tangent_line
from sketching.extras import members, cut_corners
from .geometry import from_picks, geometry, intersect
from .mode import grid_pitch, paint_grid


@dataclass(frozen=True)
class Pick:
    point: tuple
    relation: str = ""
    rim: Rim | None = None
    tangent: Tangency | None = None


class Overlay:
    def __init__(self, task):
        self.task = task
        self.cursor = self.pointer = None
        self.pending = self.local = None
        self.accepted = []
        self.points = []
        self.paths = []
        self.issues = []
        self.scale = UNITS[task.d.units][0]
        self.hover = self.hover_ref = None
        self.preview_key = self.preview_stroke = None
        self.marker_active = False

    def update_geometry(self):
        t = self.task
        self.pending = self.local = None
        self.marker_active = False
        self.paths = []
        self.hover = self.hover_ref = None
        self.preview_key = self.preview_stroke = None
        self.points = [((0, 0), "Origin")]
        try:
            frame = t.frame()
        except ValueError:
            return
        local = t.d.local_nodes
        for key, ref in t.d.active.frames.items():
            if reference_type(local, key) == "point" and t.window.view.visible(key):
                x, y, z = frame.local_point(ref.o)
                if abs(z) <= 1e-7:
                    self.points.append(((x, y), "Datum"))
        try:
            evaluated = cut_corners(t.solved, t.preview_q)
        except (ValueError, KeyError, IndexError):
            evaluated = t.solved
        for i, el in enumerate(evaluated):
            if el["type"] == "corner":
                continue
            try:
                for item in members(evaluated, i, t.preview_q):
                    self.add_element(i, item)
            except (ValueError, RuntimeError, KeyError, IndexError):
                continue

    def add_element(self, i, el):
        from modeling.sections import sketch
        from core.frames import ABS

        q = self.task.preview_q
        values = resolved(el, q)
        points, path, _ = geometry(el["type"], values)
        construction = el.get("construction", False)
        if el["type"] == "circle":
            self.points.append((points[0], "Point"))
            self.points.extend((p, "Quadrant") for p in points[1:])
        else:
            self.points.extend((p, "Point") for p in points)
        if el["type"] in ("line", "polyline", "rectangle"):
            for a, b in zip(path, path[1:]):
                self.points.append((((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), "Midpoint"))
        if el["type"] in ("spline", "sketch_conic", "pole_spline", "trace"):
            wire = sketch([{**el, "construction": False}], ABS, q)
            for edge in wire.Edges:
                path = [(v.x, v.y) for v in edge.discretize(Number=100)]
                if el["type"] == "trace":
                    points = [path[0], path[-1]]
                    self.points.extend((p, "Trace endpoint") for p in points)
                self.paths.append((i, points, path, construction))
        else:
            self.paths.append((i, points, path, construction))

    @property
    def tangent(self):
        return self.pending.tangent if self.pending else None

    def clicks(self, point):
        """Use the same sliding contact in the preview, readout and final line."""
        t = self.task
        line = self.tangent
        if (
            line and line.first and line.end == point
            and t.snap.isChecked() and not t.live.locked()
        ):
            return [line.start]
        return t.clicks

    def remember(self, point, hint):
        """Keep cues from the click, not from a previous hover or a typed override."""
        t = self.task
        pick = self.pending
        if not hint or not pick or pick.point != point or not t.snap.isChecked() or t.live.locked():
            pick = Pick(point)
        self.accepted[len(t.clicks):] = [pick]

    def proposed(self, records, local):
        """A coincidental alignment or a bypassed pick must not become a constraint."""
        anchors = [p.point for p in self.accepted if p.relation in ("point", "tangent")]
        anchors.extend(p.tangent.start for p in self.accepted if p.tangent and p.tangent.first)
        for record in records:
            kind = record["type"]
            key = record["refs"][0]
            if kind in ("horizontal", "vertical", "parallel", "perpendicular", "tangent"):
                # Polyline segment s1 ends at click index 1. Single lines
                # and each Profile continuation use the last accepted click.
                i = int(key.split(".s")[1]) if ".s" in key else -1
                if not self.accepted or i >= len(self.accepted):
                    continue
                picked = self.accepted[i]
                if picked.relation != kind:
                    continue
                pair = picked.tangent
                if not pair or record["refs"][1] in (pair.first, pair.last):
                    yield record
            elif any(dist(p, local_point(local, key)) < 1e-8 for p in anchors):
                yield record

    def elements(self):
        # Only re-read numeric expressions when the sketch itself changes.
        if self.local is None:
            self.local = self.task.rules.local()
        return self.local

    def circular_pick(self, point, fixed, pixels):
        t = self.task
        local = self.elements()
        # Preserve a point, midpoint or arc endpoint ahead of a nearby rim.
        rim = circle_hit(local, point, pixels) if not fixed or fixed[1] == "Quadrant" else None
        first = None
        if len(t.clicks) == 1 and self.accepted and t.chain.first is None:
            first = self.accepted[0].rim
        if t.clicks and (rim or first):
            end = fixed[0] if fixed else point
            line = tangent_line(local, t.clicks[-1], end, first, rim, pixels)
            if line:
                self.pending = Pick(line.end, "tangent", tangent=line)
                keys = (line.first, line.last)
                return line.end, "Tangent " + " + ".join(k for k in keys if k)
        if rim:
            if not t.clicks and rim.side > 0:
                self.pending = Pick(rim.point, "point", rim)
                return rim.point, "Tangent " + rim.key
            xy, label = fixed or (rim.point, "On " + rim.key)
            self.pending = Pick(xy, "point", rim)
            return xy, label

    def point(self, view, pos, modifiers=None):
        self.pending = None
        self.pointer = pos = QPointF(pos)
        t = self.task
        frame = t.frame()
        point = intersect(view, frame, pos)
        mods = QApplication.keyboardModifiers() if modifiers is None else modifiers
        if not t.snap.isChecked() or mods & Qt.KeyboardModifier.AltModifier:
            return point, ""

        def distance(p):
            diff = view.project(frame.point((*p, 0))) - pos
            return hypot(diff.x(), diff.y())

        candidates = list(self.points)
        if t.clicks and t.element_type in ("polyline", "spline", "pole_spline"):
            candidates.insert(0, (t.clicks[0], "Start"))
        best, kind = min(candidates, key=lambda pair: distance(pair[0]))
        fixed = (best, kind) if distance(best) <= 7 else None
        circular = (
            t.element_type in ("line", "polyline")
            and t.current is None
            and bool(t.elements)
            and not t.live.locked()
            and not mods & Qt.KeyboardModifier.ShiftModifier
        )
        if circular:
            def pixels(a, b):
                diff = view.project(frame.point((*a, 0))) - view.project(frame.point((*b, 0)))
                return hypot(diff.x(), diff.y())

            if hit := self.circular_pick(point, fixed, pixels):
                return hit
        if fixed:
            self.pending = Pick(best, "point")
            return fixed
        # If the support has a displayed grid its pattern uses the plane basis,
        # independently of the direction chosen for the sketch's horizontal axis.
        d = t.d
        ref = t.value("plane")
        pitch = d.result.patches.get(ref, (0, 0, 0))[2]
        if pitch:
            plane = d.active.frames[ref]
            values = d.result.grids[ref.split(".")[0]]
            ox, oy = values["origin_x"], values["origin_y"]
            c, s = cos(values["rotation"]), sin(values["rotation"])
            x, y, _ = plane.local_point(frame.point((*point, 0)))
            x, y = x - ox, y - oy
            step = pitch / values["subdivisions"]
            if step * view.scale >= 8:
                u = round((x * c + y * s) / step) * step
                v = round((y * c - x * s) / step) * step
                grid = plane.point((ox + u * c - v * s, oy + u * s + v * c, 0))
                hit = frame.local_point(grid)[:2]
                if distance(hit) <= 5:
                    return hit, "Grid"
        elif t.show_grid and t.snap_grid:
            step = grid_pitch(view.scale, self.scale)
            grid = tuple(round(n / step) * step for n in point)
            if distance(grid) <= 7:
                return grid, "Grid"
        if t.clicks and t.element_type in ("line", "polyline", "slot", "spline"):
            x, y = t.clicks[-1]
            h = (point[0], y)
            v = (x, point[1])
            target, kind = (h, "horizontal") if distance(h) <= distance(v) else (v, "vertical")
            if distance(target) <= 4 or mods & Qt.KeyboardModifier.ShiftModifier:
                self.pending = Pick(target, kind)
                return target, kind.capitalize()
        if t.infer.isChecked() and t.elements and t.current is None:
            start = (
                t.clicks[-1]
                if t.clicks and t.element_type in ("line", "slot", "polyline")
                else None
            )
            options = sorted(
                (distance(p), p, kind, key)
                for p, kind, key in projections(self.elements(), point, start, circles=not circular)
            )
            if (
                options
                and options[0][0] <= 4
                and (len(options) == 1 or options[1][0] - options[0][0] > 0.5)
            ):
                _, xy, kind, key = options[0]
                on = kind == "point_on_curve"
                self.pending = Pick(xy, "point" if on else kind)
                return xy, ("On" if on else kind.capitalize()) + " " + key
        return point, ""

    def pick_index(self, view, pos):
        from ui.view import distance

        frame = self.task.frame()
        point = QPointF(pos)
        hits = []
        for index, _, stroke, _ in self.paths:
            screen = [view.project(frame.point((*xy, 0))) for xy in stroke]
            gap = min(
                (distance(point, a, b) for a, b in zip(screen, screen[1:])), default=float("inf")
            )
            if gap <= 6:
                hits.append((gap, index))
        hits.sort()
        if any(hit[1] != hits[0][1] and abs(hit[0] - hits[0][0]) < 0.5 for hit in hits[1:]):
            raise ValueError("Overlapping elements. Choose the element by number in the panel.")
        return hits[0][1] if hits else None

    def arc_markers(self, view):
        """Cross either small circle to exchange the roles of picks two and three."""
        t = self.task
        if (
            not t.drawing or t.element_type != "arc" or t.pick_role or t.rules.target is not None
            or t.method.currentData() not in ("ends", "three")
            or len(t.clicks) != 2 or t.live.locked()
        ):
            return ()
        frame = t.frame()
        a, b = (view.project(frame.point((*xy, 0))) for xy in t.clicks)
        delta = b - a
        length = hypot(delta.x(), delta.y())
        if length < 1:
            return ()
        offset = QPointF(-delta.y(), delta.x()) * (26 / length)
        return b + offset, b - offset

    def move(self, view, pos):
        from .grips import pick

        t = self.task
        self.hover = self.hover_ref = None
        if self.task.quick.mode:
            self.task.quick.hover(pos)
            view.update()
            return
        try:
            if t.rapid.active:
                t.rapid.cursor = QPointF(pos)
                hits = t.rapid.at(pos)
                if len(hits) == 1:
                    self.hover_ref = hits[0]
            elif not t.pick_role:
                if t.rules.target is not None:
                    self.hover_ref = pick(t, pos)
                elif t.drawing:
                    over = any(
                        hypot(p.x() - pos.x(), p.y() - pos.y()) <= 7 for p in self.arc_markers(view)
                    )
                    if over and not self.marker_active:
                        t.switch_arc_order()
                    self.marker_active = over
                    self.cursor = t.live.cursor(*self.point(view, pos))
                elif t.change:
                    self.hover = t.hit_element(pos)
        except (KeyError, IndexError, ValueError):
            self.cursor = None
        view.update()

    def hover_cursor(self):
        if self.task.pick_role:
            return None
        if self.hover is not None or self.hover_ref is not None:
            return Qt.CursorShape.PointingHandCursor
        if self.task.drawing or self.task.rules.target is not None or self.task.rapid.active:
            return Qt.CursorShape.CrossCursor
        return Qt.CursorShape.ArrowCursor

    def clear_hover(self):
        self.hover = self.hover_ref = None

    def spline_preview(self, picks):
        """Draw a disposable kernel curve through the picks or its control poles."""
        import Part

        from core.frames import ABS
        from modeling.sections import sketch

        t = self.task
        key = (t.element_type, tuple(map(tuple, picks)))
        if key != self.preview_key:
            self.preview_key = key
            self.preview_stroke = []
            try:
                raw = from_picks(t.element_type, picks, t.d.units)
                curve = sketch([raw], ABS, t.preview_q)
                self.preview_stroke = [
                    (v.x, v.y) for v in curve.Edges[0].discretize(Number=100)
                ]
            except (Part.OCCError, RuntimeError, ValueError, IndexError):
                # A coincident cursor can temporarily leave no valid spline.
                pass
        return self.preview_stroke

    def active_tangents(self):
        """Keep accepted line contacts visible while their geometry is active."""
        t = self.task
        owners = {str(i + 1) for i in (self.hover, t.current) if i is not None}
        if not owners or not t.change or t.quick.mode or t.rapid.active:
            return
        roles = None
        for relation in t.relations:
            if relation["type"] != "tangent" or relation.get("suppressed"):
                continue
            a, b = relation["refs"]
            if not owners.intersection((a.partition(".")[0], b.partition(".")[0])):
                continue
            local = self.elements()
            if roles is None:
                roles = refs(local)
            line = next((k for k in (a, b) if "segment" in roles[k]), None)
            if line:
                yield tangent_point(local, a, b, roles), *segment(local, line)

    def paint(self, view):
        t = self.task
        try:
            frame = t.frame()
        except ValueError:
            return
        painter = view.p

        def project(p):
            return view.project(frame.point((*p, 0)))

        def path(points, color, style=Qt.PenStyle.SolidLine):
            if len(points) > 1:
                painter.setPen(QPen(QColor(color), 1.9, style))
                painter.drawPolyline(QPolygonF([project(p) for p in points]))

        def mark_tangent(contact, a, b):
            axis = (b - a) / max(1.0, hypot(b.x() - a.x(), b.y() - a.y()))
            side = QPointF(-axis.y(), axis.x())
            painter.setPen(QPen(QColor("#c95b04"), 2.0))
            painter.drawEllipse(contact, 4, 4)
            symbol = contact + side * 13
            painter.drawEllipse(symbol + side * 4, 4, 4)
            painter.drawLine(symbol - axis * 7, symbol + axis * 7)

        painter.save()
        try:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if t.show_grid:
                paint_grid(view, frame, t)
            if t.show_axes:
                center = project((0, 0))
                for axis, name, color in (((1, 0), "X", "#b64537"), ((0, 1), "Y", "#248449")):
                    direction = project(axis) - center
                    length = hypot(direction.x(), direction.y())
                    if length < 0.01:
                        continue
                    direction /= length
                    painter.setPen(QPen(QColor(color), 1.2, Qt.PenStyle.DashLine))
                    painter.drawLine(center - direction * 15, center + direction * 56)
                    painter.drawText(center + direction * 65 + QPointF(-3, 4), name)
            for i, points, stroke, construction in self.paths:
                if construction:
                    path(stroke, "#55789b", Qt.PenStyle.DashLine)
                elif i == t.current:
                    path(stroke, "#09787e")
                elif t.change:
                    path(stroke, "#85411d" if i + 1 in t.navigator.mobile else "#181818")
                if i in t.navigator.failed:
                    path(stroke, "#bf4329")
                if i in t.navigator.marked:
                    path(stroke, "#dd7f13")
                if t.quick.mode and i in t.quick.selected:
                    path(stroke, "#4969bf")
                    if len(stroke) == 1:
                        painter.setPen(QPen(QColor("#4969bf"), 2))
                        painter.drawEllipse(project(stroke[0]), 6, 6)
                if i == t.current or len(stroke) == 1 or t.rules.target is not None:
                    painter.setPen(QPen(QColor("#04666d"), 1.3))
                    painter.setBrush(QColor("#f1fffd"))
                    for p in points:
                        painter.drawEllipse(project(p), 3.7, 3.7)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                if i == self.hover:
                    path(stroke, "#db6500")
                    if len(stroke) == 1:
                        painter.setPen(QPen(QColor("#db6500"), 2))
                        painter.drawEllipse(project(stroke[0]), 6, 6)
            for contact, a, b in self.active_tangents():
                mark_tangent(project(contact), project(a), project(b))
            if t.quick.mode:
                path(t.quick.highlight, "#ca3827" if t.quick.mode == "quick_trim" else "#008b90")
                return
            if self.issues:
                painter.setPen(QPen(QColor("#bd391e"), 2.4))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                for issue in self.issues:
                    painter.drawEllipse(project(issue), 7, 7)
                if len(self.issues) == 2:
                    path(self.issues, "#bd391e", Qt.PenStyle.DashLine)
            candidate = t.suggestions.currentData()
            marks = ([self.hover_ref] if self.hover_ref else
                     candidate["refs"] if candidate and not t.drawing and not t.rapid.active else [])
            if marks:
                from sketching.geometry import point, refs, segment

                try:
                    local = t.rules.local()
                    roles = refs(local)
                    painter.setPen(QPen(QColor("#bd671a"), 2.2))
                    for name in marks:
                        if "point" in roles[name]:
                            painter.drawEllipse(project(point(local, name)), 6, 6)
                        elif "segment" in roles[name]:
                            painter.drawLine(*(project(p) for p in segment(local, name)))
                        else:
                            for index, _, stroke, _ in self.paths:
                                if str(index + 1) == name:
                                    path(stroke, "#bd671a")
                except (ValueError, KeyError, IndexError):
                    pass
            if t.rapid.active:
                t.rapid.paint(view)
                return
            if not t.drawing or t.pick_role or t.rules.target is not None:
                return
            origin = project((0, 0))
            painter.setPen(QPen(QColor("#637d89"), 1.4))
            for axis in (QPointF(7, 0), QPointF(0, 7)):
                painter.drawLine(origin - axis, origin + axis)
            spline = t.element_type in ("spline", "pole_spline")
            if spline:
                if t.element_type == "pole_spline":
                    path(t.clicks, "#607b8d", Qt.PenStyle.DotLine)
                painter.setPen(QPen(QColor("#09787e"), 1.7))
                for chosen in t.clicks:
                    painter.drawEllipse(project(chosen), 3.5, 3.5)
            else:
                path(t.clicks, "#008b90")
            for marker in self.arc_markers(view):
                painter.setBrush(QColor("#ffe0a2" if self.marker_active else "#f6fffd"))
                painter.setPen(QPen(QColor("#985b09" if self.marker_active else "#086977"), 1.6))
                painter.drawEllipse(marker, 6, 6)
                painter.drawLine(marker - QPointF(3, 0), marker + QPointF(3, 0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
            if self.cursor is None:
                if spline and len(t.clicks) >= 2:
                    path(self.spline_preview(t.clicks), "#008b90", Qt.PenStyle.DashLine)
                return
            pt, hint = self.cursor
            picks = self.clicks(pt) + [pt]
            draft = picks
            if spline and len(picks) >= 2:
                draft = self.spline_preview(picks)
                if t.element_type == "pole_spline":
                    path(picks[-2:], "#607b8d", Qt.PenStyle.DotLine)
            if t.method.currentData() == "tangent":
                try:
                    raw = t.continuation(pt)
                    _, draft, _ = geometry("arc", resolved(raw, t.preview_q))
                except ValueError:
                    pass
            if t.element_type not in ("polyline", "spline", "pole_spline") and len(picks) >= 2:
                three = (
                    t.element_type in ("arc", "slot", "sketch_ellipse", "sketch_conic")
                    or t.method.currentData() in ("oriented", "circle_three")
                )
                if not three or len(picks) == 3:
                    try:
                        raw = from_picks(
                            t.element_type,
                            picks,
                            t.d.units,
                            t.method.currentData(),
                            sides=t.value("sides"),
                        )
                        _, draft, _ = geometry(raw["type"], resolved(raw, t.preview_q))
                    except ValueError:
                        pass
            path(draft, "#008b90", Qt.PenStyle.DashLine)
            tangent = self.tangent if t.snap.isChecked() and not t.live.locked() else None
            if tangent:
                # Mark the exact contact(s), independently of the pointer end.
                a, b = project(tangent.start), project(tangent.end)
                for k, contact in ((tangent.first, a), (tangent.last, b)):
                    if k:
                        mark_tangent(contact, a, b)
            center = project(pt)
            painter.setPen(QPen(QColor("#c95b04" if hint else "#137b84"), 2.0))
            painter.drawEllipse(center, 5, 5)
            try:
                text = t.live.readout(pt)
            except (ValueError, IndexError):
                text = f"{pt[0] / self.scale:.5g}, {pt[1] / self.scale:.5g} {t.d.units}"
            if hint and hint != "Locked":
                if t.window.tabs.language == "ja":
                    from ui.shell.language import japanese

                    label, space, source = hint.partition(" ")
                    hint = japanese("On curve" if label == "On" else label) + space + source
                text = hint + "   " + text
            box = painter.fontMetrics().boundingRect(text).adjusted(-6, -4, 6, 4)
            dx, dy = 11, 12
            if tangent:
                # Keep the line and its contact symbols clear of the readout.
                dx = 16 if b.x() >= a.x() else -box.width() - 16
                dy = 24 if b.y() >= a.y() else -box.height() - 24
            box.moveTo(
                max(3, min(view.width() - box.width() - 3, round(center.x()) + dx)),
                max(3, min(view.height() - box.height() - 3, round(center.y()) + dy)),
            )
            night = t.window.tabs.dark
            painter.fillRect(box, QColor("#123a45" if night else "#f5fffe"))
            painter.setPen(QColor("#ecfdfc" if night else "#125764"))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        finally:
            painter.restore()
