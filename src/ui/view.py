"""Shared 3D construction and inspection view."""

from dataclasses import replace
from math import dist, hypot

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from core.features import reference_type
from core.frames import ABS, ZERO, Frame, X, Y, Z, add, basis, dot, mul, rotate, sub
from core.rigid import compose

from .viewport.grid import draw_grid
from .rendering.lighting import DEFAULT as DEFAULT_LIGHTING
from .rendering.section import Clip
from .scene import Scene
from .viewport.triad import length as length2d

ISO = basis(ZERO, (1, 1, 0), (-1, 1, 2))
VIEWS = {
    "Isometric": ISO,
    "Top": ABS,
    "Front": Frame(ZERO, X, Z, mul(Y, -1)),
    "Right": Frame(ZERO, Y, Z, X),
    "Left": Frame(ZERO, mul(Y, -1), Z, mul(X, -1)),
    "Back": Frame(ZERO, mul(X, -1), Z, Y),
    "Bottom": Frame(ZERO, X, mul(Y, -1), mul(Z, -1)),
    "Trimetric": basis(ZERO, (2, 1, 0), (-1, 2, 4)),
}
AXIS_COLORS = ("#ce4c43", "#17855f", "#2b6ac7")
TEAL = "#007878"
GOLD = "#bc5700"


def tint(ink, opacity):
    c = QColor(ink)
    c.setAlpha(opacity)
    return c


def distance(p, a, b):
    v = b - a
    t = QPointF.dotProduct(p - a, v) / max(1e-12, QPointF.dotProduct(v, v))
    d = p - (a + v * max(0.0, min(1.0, t)))
    return hypot(d.x(), d.y())


class View(QWidget):
    # Hits, desktop menu position, and the unrounded position used for geometry.
    picked = Signal(object, object, QPointF)
    hovered = Signal(str)
    confirm = Signal()
    options = Signal(object)
    changed = Signal()
    activated = Signal(str)
    resized = Signal(float, float, float, float)
    adjusted = Signal(float)

    @property
    def selection_marks(self):
        return (self._selection_marks + self.group_marks + self.group_preview
                + self.navigator_marks + self.intent_preview)

    @selection_marks.setter
    def selection_marks(self, groups):
        self._selection_marks = groups

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(280, 260)
        self.camera = ISO
        self.focus = ZERO
        self.pan = QPointF()
        self.scale = 4.0
        self.perspective = False
        self.clip = None
        self._distance_cache = None
        self.nodes = {}
        self.result = None
        self.wcs = ABS
        self.selected = self.hover = ""
        self.highlight = set()
        self.hidden = set()
        self.hidden_layers = set()
        self.isolation = None
        self.feature_groups = {}
        self.flags = dict(triad=True, axes=True, planes=True, labels=True, extents=True, wcs=True)
        self.pick_filter = "all"
        self.mixed_types = ()
        self.candidate_order = None
        self.pick_modifiers = Qt.NoModifier
        self.selection_marks = ()
        self.navigator_marks = ()
        self.intent_preview = ()
        self.group_picks = self.group_marks = self.group_preview = ()
        self.display_style = "Shaded with Edges"
        self.lighting=DEFAULT_LIGHTING
        self.drawing_datums = False
        self.show_supports = False
        self.shown_datums = set()
        self.blocked_datums = set()
        self.scene = Scene()
        self.overlay = None
        self.motion_trace = None
        self.dimensions = None
        self.hits = []
        self.resize_uid = None
        self.handles = []
        self.sizing = None
        self.symmetric = True
        self.handle = None
        self.quick_delay = None
        self.triad = None
        self.placing = None
        self.moving = None
        self.drag = None
        self.rotated = False

    @property
    def eye_distance(self):
        """Keep the eye outside the full scene during orbit, pan and section edits."""
        if not self.perspective:
            return None
        key = self.focus, self.scene.revision, id(self.result), self.show_supports
        if not self._distance_cache or self._distance_cache[0] != key:
            positions = self._fit_positions() if self.result else self.scene.points()
            radius = max((dist(p, self.focus) for p in positions), default=60.0)
            self._distance_cache = key, max(1.0, 2.5 * radius)
        return self._distance_cache[1]

    def set_perspective(self, enabled=True):
        if self.perspective != bool(enabled):
            self.perspective = bool(enabled)
            self._distance_cache = None
            self.update()
            self.changed.emit()

    def set_clip(self, frame=None, offset=0.0, flip=False, contours=True, ref=""):
        clip = Clip(frame, offset, flip, contours, ref) if frame is not None else None
        if clip != self.clip:
            self.clip = clip
            self.update()
            self.changed.emit()

    def rebase_clip(self, transform):
        if self.clip:
            self.clip = replace(self.clip, frame=compose(transform, self.clip.frame), ref="")
            self.update()

    def resolve_clip(self, frames):
        if self.clip and self.clip.ref:
            frame = frames.get(self.clip.ref)
            if frame is not None and frame != self.clip.frame:
                self.clip = replace(self.clip, frame=frame)
                self.update()

    def project(self, p):
        v = sub(p, self.focus)
        scale = self.scale
        if self.perspective:
            scale /= max(1e-6, 1 - dot(self.camera.z, v) / self.eye_distance)
        return (
            QPointF(self.width() / 2, self.height() / 2)
            + self.pan
            + QPointF(dot(self.camera.x, v), -dot(self.camera.y, v)) * scale
        )

    def pivot(self):
        return (
            self.result.frames[self.selected].o
            if self.selected in self.result.frames
            else self.focus
        )

    def orbit(self, pivot, dx, dy):
        old = self.project(pivot)
        x = rotate(self.camera.x, self.camera.y, -dx * 0.009)
        y = rotate(self.camera.y, x, -dy * 0.009)
        self.camera = basis(ZERO, x, y)
        self.pan += old - self.project(pivot)
        self.update()
        self.changed.emit()

    def orient(self, frame):
        self.camera = Frame(ZERO, frame.x, frame.y, frame.z)
        self.fit()

    def visible(self, uid):
        owner = uid.split(".")[0]
        if self.isolation:
            return self.isolation in (owner, uid) or owner in self.feature_groups.get(self.isolation, ())
        return not ({uid, owner} & self.hidden)

    @property
    def supports_visible(self):
        return self.drawing_datums or self.supports_enabled

    @property
    def supports_enabled(self):
        """'Datums with bodies' applies to solids and sheets, not a wire sketch."""
        if self.show_supports:
            return True
        if getattr(self, "_supports_revision", None) != self.scene.revision:
            self._supports_revision = self.scene.revision
            self._wire_view = not any(i.mesh.kind in ("solid", "sheet") for i in self.scene.items)
        return self._wire_view

    def datum_enabled(self, uid):
        return (self.supports_enabled or uid in self.shown_datums
                or uid.partition(".")[0] in self.shown_datums)

    def displayed(self, uid, kind, *, persistent=False):
        if not self.visible(uid) or uid.partition(".")[0] in self.blocked_datums:
            return False
        if not self.datum_enabled(uid):
            # Hover, a collector or a filter may briefly expose supports. They
            # never change the meaning of the next click in the Show column.
            if persistent or not (
                self.drawing_datums or self.pick_filter not in (
                    "all", "body", "component", "curve", "face", "edge", "feature", "solid", "sheet"
                ) or uid in (self.selected, self.hover) or uid.partition(".")[0] in self.highlight
            ):
                return False
        if kind == "axis":
            return self.flags["axes"] and (self.flags["triad"] or "." not in uid)
        if kind == "plane":
            return self.flags["planes"]
        if kind == "csys":
            return self.flags["triad"]
        return True

    def patch(self, uid, f):
        w, h, spacing = self.result.patches.get(uid, (46.0, 46.0, 0.0))
        x, y = self.result.centers.get(uid, (0.0, 0.0))
        return [
            f.point((x + i * w / 2, y + j * h / 2, 0))
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]

    def _fit_positions(self):
        positions = self.scene.points()
        for uid, f in self.result.frames.items():
            kind = reference_type(self.nodes, uid)
            if not self.displayed(uid, kind):
                continue
            if kind == "plane":
                positions.extend(self.patch(uid, f))
                if "." not in uid:
                    positions.append(f.point((0, 0, 15)))
            elif kind == "axis":
                positions += [add(f.o, mul(f.z, t)) for t in self.result.extents.get(uid, (0, 38))]
            else:
                positions.append(f.o)
        if self.flags["wcs"]:
            positions.append(self.wcs.o)
        return positions or [ZERO]

    def fit(self, *, positions=None):
        if not self.result:
            return
        selected = positions is not None
        positions = list(positions) if selected else self._fit_positions()
        if not positions:
            return
        coords = [self.camera.local_vector(o) for o in positions]
        limits = [(min(v), max(v)) for v in zip(*coords)]
        self.focus = self.camera.vector(tuple((a + b) / 2 for a, b in limits))
        if self.perspective:
            eye = self.eye_distance
            local = [self.camera.local_vector(sub(p, self.focus)) for p in positions]
            limits = [
                (0, 2 * max(abs(p[i]) / max(1e-6, 1 - p[2] / eye) for p in local)) for i in (0, 1)
            ]
        minimum = 1e-6 if selected and any(b-a>1e-6 for a,b in limits[:2]) else 32.0
        self._fit_extents=tuple(max(minimum,b-a) for a,b in limits[:2])
        self._apply_fit_scale()
        self.pan = QPointF()
        self.update()
        self.changed.emit()

    def candidates(self, pos):
        from annotations3d.overlay import hit
        pos = QPointF(pos)
        modes = self.mixed_types if self.pick_filter == "mixed" else (self.pick_filter,)
        annotation=hit(self,pos)
        if annotation and ("annotation" in modes or "all" in modes):
            return [annotation]
        out = []
        for rank, uid, primitive in self.hits:
            kind = reference_type(self.nodes, uid)
            if "all" not in modes and kind not in modes and not (
                "direction" in modes and kind == "axis"
            ):
                continue
            if isinstance(primitive, QPointF):
                delta = primitive - pos
                d = hypot(delta.x(), delta.y())
            elif isinstance(primitive, tuple):
                d = distance(pos, *primitive)
            else:
                d = 0.0 if primitive.containsPoint(pos, Qt.FillRule.OddEvenFill) else 100.0
            if d <= 7.0:
                out.append((rank, d, uid))
        geometry = []
        for mode in modes:
            if mode in ("all", "feature", "body", "solid", "sheet", "component", "face", "edge", "curve", "point"):
                geometry.extend(self.scene.hits(self, pos, "all" if mode=="feature" else mode))
        candidates = list(dict.fromkeys(geometry + [uid for _, _, uid in sorted(out)]))
        return self.candidate_order(candidates, pos) if self.candidate_order else candidates

    def handle_at(self, p):
        for position, i, j in self.handles:
            if (p - position).manhattanLength() < 10:
                return i, j
        return None

    def resize_drag(self, p):
        f, w, h, cx, cy, i, j = self.sizing
        origin = self.project(f.o)
        x = self.project(f.point((1, 0, 0))) - origin
        y = self.project(f.point((0, 1, 0))) - origin
        det = x.x() * y.y() - x.y() * y.x()
        if abs(det) < 1e-8 * self.scale**2:
            return
        d = p - self.drag
        dx = (d.x() * y.y() - d.y() * y.x()) / det
        dy = (x.x() * d.y() - x.y() * d.x()) / det
        factor = 2 if self.symmetric else 1
        new_w = max(1.0e-6, w + factor * i * dx)
        new_h = max(1.0e-6, h + factor * j * dy)
        if not self.symmetric:
            cx += (new_w - w) * i / 2
            cy += (new_h - h) * j / 2
        self.resized.emit(new_w, new_h, cx, cy)

    def mousePressEvent(self, event):
        self.drag = event.position()
        self.rotated = False
        self.panning = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if event.button() == Qt.MouseButton.RightButton:
            self.options.emit(event.globalPosition().toPoint())
        elif event.button() == Qt.MouseButton.LeftButton:
            if self.triad:
                key = self.triad.hit(self.drag)
                if key:
                    self.placing = self.triad
                    self.placing.begin(self, key, self.drag)
                    return
            if self.handle and self.handle.hit(self.drag):
                self.moving = self.handle
                self.moving.begin(self.drag)
                return
            grip = self.handle_at(self.drag)
            if grip and self.resize_uid in self.result.centers:
                uid = self.resize_uid
                self.sizing = (
                    self.result.frames[uid],
                    *self.result.patches[uid][:2],
                    *self.result.centers[uid],
                    *grip,
                )
                return
            self.pick_modifiers = event.modifiers()
            try:
                hits=self.candidates(event.position())
                if self.quick_delay and self.quick_delay.press(event,hits):
                    return
                self.picked.emit(hits, event.globalPosition().toPoint(), event.position())
            finally:
                self.pick_modifiers = Qt.NoModifier

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.overlay:
            hits = self.candidates(event.position())
            if hits:
                self.activated.emit(hits[0])

    def _apply_fit_scale(self):
        self.scale=min(max(1,size-105)/extent for size,extent in zip((self.width(),self.height()),self._fit_extents))
        self._fitted=(self.focus,self.camera,self.scale,self.perspective)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Retain the crop chosen by Fit when a task panel opens or closes.
        # Reuse its original extents, so a changing preview cannot move the camera.
        if getattr(self,"_fitted",None)==(self.focus,self.camera,self.scale,self.perspective) and self.pan.isNull():
            self._apply_fit_scale()
        if self.dimensions:
            self.dimensions.position()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.quick_delay:
            self.quick_delay.release(event)
        if self.placing and event.button() == Qt.MouseButton.LeftButton:
            if self.drag is not None and (event.position() - self.drag).manhattanLength() > 2:
                self.placing.move(self, event.position(), event.modifiers())
            self.placing.end()
            self.placing = None
            self.update()
        self.sizing = None
        self.moving = None
        if event.button() == Qt.MouseButton.MiddleButton and not self.rotated:
            self.confirm.emit()
        self.drag = None

    def mouseMoveEvent(self, event):
        p = event.position()
        if event.buttons() & Qt.MouseButton.LeftButton:
            if self.placing:
                self.placing.move(self, p, event.modifiers())
                return
            if self.moving:
                self.adjusted.emit(self.moving.move(p))
                return
            if self.sizing:
                self.resize_drag(p)
                return
        if self.overlay and not event.buttons():
            self.overlay.move(self, p)
            cursor = self.overlay.hover_cursor() if hasattr(self.overlay, "hover_cursor") else None
            if cursor is not None:
                self.set_hover("")
                self.setCursor(cursor)
                return
        can_drag = self.handle_at(p) or (self.handle and self.handle.hit(p))
        if self.triad:
            key = self.triad.hit(p)
            if key != self.triad.hover:
                self.triad.hover = key
                self.update()
            if key and not event.buttons():
                self.set_hover("")
                self.setCursor(Qt.CursorShape.OpenHandCursor)
                return
        self.setCursor(Qt.CursorShape.OpenHandCursor if can_drag else Qt.CursorShape.ArrowCursor)
        if self.drag is not None and event.buttons() & Qt.MouseButton.MiddleButton:
            diff = p - self.drag
            if diff.manhattanLength() < 2 and not self.rotated:
                return
            self.rotated = True
            self.drag = p
            if self.panning or event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.pan += diff
                self.update()
                self.changed.emit()
            else:
                self.orbit(self.pivot(), diff.x(), diff.y())
        else:
            hits = self.candidates(p)
            self.set_hover(hits[0] if hits else "")
            if self.quick_delay and not event.buttons():
                self.quick_delay.hover(p,hits)

    def set_hover(self, uid):
        if uid != self.hover:
            self.hover = uid
            self.hovered.emit(uid)
            self.update()

    def leaveEvent(self, event):
        if self.quick_delay:
            self.quick_delay.stop()
        if self.overlay and hasattr(self.overlay, "clear_hover"):
            self.overlay.clear_hover()
            self.update()
        if self.triad:
            self.triad.hover = None
            self.update()
        self.set_hover("")

    def zoom(self, factor, anchor):
        before = self.scale
        self.scale = min(1e6, max(1e-12, self.scale * factor))
        self.pan += (anchor - self.project(self.focus)) * (1 - self.scale / before)
        self.update()
        self.changed.emit()

    def wheelEvent(self, e):
        self.zoom(1.16 ** (e.angleDelta().y() / 120), e.position())

    def pen(self, color, width=1.0, dashed=False):
        pen = QPen(QColor(color), width)
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        self.p.setPen(pen)
        self.p.setBrush(Qt.BrushStyle.NoBrush)

    def arrow(self, a, b, color, width=2, dashed=False):
        self.pen(color, width, dashed)
        self.p.drawLine(a, b)
        v = b - a
        length = hypot(v.x(), v.y())
        if length > 10:
            v /= length
            t = QPointF(-v.y(), v.x())
            self.p.setBrush(QColor(color))
            self.p.drawPolygon(QPolygonF([b, b - v * 7 + t * 2.6, b - v * 7 - t * 2.6]))

    def draw_wcs(self, labels):
        w = self.wcs
        c = self.project(w.o)
        for v in (w.x, w.y, w.z):
            self.arrow(c, self.project(add(w.o, mul(v, 43 / self.scale))), "#008785", 1.7)
        if self.flags["labels"]:
            labels.append((c + QPointF(0, 23), "WCS", TEAL))

    def tag_position(self, pos, size, crosses_wire):
        # Stack coincident origins. With visible curves, try both sides of
        # the anchor and keep the entire text clear of selectable strokes.
        rows = (0, 22, -22, 44, -44, 66, -66) if crosses_wire else range(0, 176, 22)
        sides = (7, -size - 7) if crosses_wire else (7,)
        for dy in rows:
            for dx in sides:
                box = QRectF(pos.x() + dx, pos.y() - 21 + dy, size, 20)
                if any(b.intersects(box) for b in self.tags):
                    continue
                if crosses_wire and (not self.rect().contains(box.toAlignedRect()) or crosses_wire(box)):
                    continue
                return box

    def tag(self, pos, text, ink, *, crosses_wire=None):
        if not self.rect().adjusted(-70, -60, 40, 40).contains(pos.toPoint()):
            return
        size = self.p.fontMetrics().horizontalAdvance(text) + 12
        box = self.tag_position(pos, size, crosses_wire)
        if box is None:
            return
        self.tags.append(box)
        self.p.setPen(Qt.PenStyle.NoPen)
        self.p.setBrush(tint("#ffffff", 214))
        self.p.drawRoundedRect(box, 4, 4)
        self.pen(ink)
        self.p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def status_baseline(self, x, width, height, baseline=25):
        """Keep the camera and preview labels clear of the selection strip."""
        strip = getattr(self.window(), "intent", None)
        if strip is None:
            return baseline
        editor = getattr(self.window(), "editor", None)
        snaps = getattr(getattr(editor, "grips", None), "bar", None)
        for control in (strip, strip.pointer, snaps):
            if control is None or control.parentWidget() is not self or not control.isVisibleTo(self):
                continue
            text = QRectF(x, baseline-height, width, height+4)
            if text.intersects(QRectF(control.geometry())):
                baseline = control.geometry().bottom() + height + 3
        return baseline

    def paintEvent(self, event):
        self.p = QPainter(self)
        try:
            self.draw()
        finally:
            self.p.end()

    def draw(self):
        p = self.p
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, 0, self.height())
        if self.display_style == "Studio":
            gradient.setColorAt(0, QColor("#828e9c"))
            gradient.setColorAt(.59, QColor("#e1e5e9"))
            gradient.setColorAt(1, QColor("#bbc2ca"))
        else:
            gradient.setColorAt(0, QColor("#e2ebf3"))
            gradient.setColorAt(1, QColor("#f9fbfd"))
        p.fillRect(self.rect(), gradient)
        self.hits = []
        self.tags = []
        self.handles = []
        on_top = []
        preview_planes = []
        if not self.result:
            return
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        labels = []
        axis_tags = {}
        # Sketch paints its own grid and axes. Keep the original hit map so
        # Reattach and Project can use the next click without a stale frame.
        task = getattr(self.overlay, "task", None)
        sketch = (getattr(task, "kind", None) == "sketch" and self.overlay is task.overlay
                  and not task.pick_role)
        support = task.value("plane") if sketch else None
        frames = self.result.frames
        for kind in ("plane", "axis", "csys", "point"):
            for uid, f in frames.items():
                if reference_type(self.nodes, uid) != kind or not self.displayed(uid, kind):
                    continue
                owner, _, suffix = uid.partition(".")
                name = self.nodes.get(owner, {}).get("name", "ABS")
                active = uid in (self.selected, self.hover) or uid in self.group_picks
                parent_active = owner in (self.selected, self.hover)
                preview = owner in self.highlight
                center = self.project(f.o)
                co_located = self.triad and length2d(center - self.project(self.triad.frame.o)) < 2
                if co_located and (owner == self.triad.owner or owner == "ABS") and kind != "plane":
                    # Draw the manipulable triad instead of duplicate decorative axes.
                    if owner == "ABS":
                        if kind == "axis":
                            self.hits.append((2, uid, (center, self.project(f.point((0, 0, 38))))))
                        else:
                            self.hits.append((0, uid, center))
                    continue
                ink = "#008b91" if preview else "#597991"
                if active or parent_active:
                    ink = GOLD
                width = 2.7 if active else 1.7 if preview or parent_active else 1.1
                if kind == "plane":
                    poly = QPolygonF([self.project(o) for o in self.patch(uid, f)])
                    self.hits.append((3, uid, poly))
                    for i in range(4):
                        self.hits.append((1, uid, (poly[i], poly[(i + 1) % 4])))
                    if sketch:
                        if uid == support:
                            self.pen(tint("#497d96", 132), 1, True)
                            p.setBrush(tint("#2384a1", 6))
                            p.drawPolygon(poly)
                        continue
                    if not active and not parent_active and not preview:
                        ink = {"XY": "#4075ae", "ZX": "#16826d", "YZ": "#ad5354"}.get(
                            suffix, "#3275aa"
                        )
                    self.pen(tint(ink, 205 if active or not suffix else 128), width, bool(suffix))
                    p.setBrush(tint(ink, 62 if active else 39 if not suffix else 17))
                    p.drawPolygon(poly)
                    if preview and not suffix and self.scene.items:
                        preview_planes.append((poly, ink))
                    if uid in self.result.patches:
                        w, h, step = self.result.patches[uid]
                        if step:
                            options = self.result.grids[owner]
                            args = (f, w, h, step, options, ink)
                            center_xy = self.result.centers.get(uid, (0.0, 0.0))
                            if options["on_top"]:
                                on_top.append((args, center_xy))
                            else:
                                draw_grid(self, *args, center_xy=center_xy)
                    if not suffix:
                        self.arrow(center, self.project(f.point((0, 0, 15))), ink, 1.6)
                    if self.flags["labels"] and (not suffix or active):
                        labels.append((poly[2], name + (" · " + suffix if suffix else ""), ink))
                    if self.flags["extents"] and uid == self.resize_uid and preview:
                        for index, (i, j) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
                            self.handles.append((poly[index], i, j))
                            edge = (poly[index] + poly[(index + 1) % 4]) / 2
                            self.handles.append(
                                (edge, i if index % 2 else 0, 0 if index % 2 else j)
                            )
                elif kind == "axis":
                    start, end = self.result.extents.get(uid, (0, 38))
                    a = self.project(f.point((0, 0, start)))
                    b = self.project(f.point((0, 0, end)))
                    self.hits.append((2, uid, (a, b)))
                    if sketch:
                        continue
                    if suffix and not active and not parent_active:
                        ink = AXIS_COLORS["XYZ".index(suffix)]
                    self.arrow(a, b, ink, max(width, 2.2), not suffix)
                    if self.flags["labels"]:
                        # One glyph per physically coincident CSYS axis, even
                        # though QuickPick must retain both underlying IDs.
                        tag = (suffix, f.o, f.z, start, end)
                        if suffix and tag in axis_tags:
                            if active or parent_active or preview:
                                labels[axis_tags[tag]] = (b, suffix, ink)
                        else:
                            axis_tags[tag] = len(labels)
                            labels.append((b, suffix or name, ink))
                else:
                    self.hits.append((0, uid, center))
                    if sketch and (kind == "csys" or suffix):
                        continue
                    radius = 8 if kind == "csys" else 4
                    self.pen(ink, 2.0)
                    if kind == "point":
                        p.setBrush(QColor("#ffffff"))
                    p.drawEllipse(center, radius, radius)
                    if not sketch and not suffix and self.flags["labels"]:
                        labels.append((center, name, ink if preview or active else "#203e56"))
        # Draw the WCS behind exposed sketches, as with other datum axes.
        # Keep the overlay in front when a shaded body obscures its origin.
        show_wcs = (
            not sketch and self.flags["wcs"]
            and (self.supports_visible or self.wcs != ABS)
            and not (
                self.triad
                and length2d(self.project(self.wcs.o) - self.project(self.triad.frame.o)) < 2
            )
        )
        under_wires = show_wcs and not any(
            item.mesh.kind in ("solid", "sheet") for item in self.scene.items
        )
        if under_wires:
            self.draw_wcs(labels)
        self.scene.draw(self)
        # A temporary plane can pass behind the body that defined it. Trace its
        # outline over the shading without adding a hit target or hiding the body.
        for poly, ink in preview_planes:
            p.save()
            p.setBrush(Qt.NoBrush)
            self.pen(tint("#ffffff", 166), 2.4, True)
            p.drawPolygon(poly)
            self.pen(tint(ink, 231), 1.5, True)
            p.drawPolygon(poly)
            p.restore()
        if show_wcs and not under_wires:
            self.draw_wcs(labels)
        for args, center_xy in on_top:
            draw_grid(self, *args, center_xy=center_xy)
        for pt, _, _ in self.handles:
            self.pen(TEAL, 1.6)
            p.setBrush(QColor("#ffffff"))
            p.drawRect(QRectF(pt.x() - 4, pt.y() - 4, 8, 8))
        crosses_wire = self.scene.wire_label_test(self) if labels else None
        for label in labels:
            self.tag(*label, crosses_wire=crosses_wire)
        from annotations3d.overlay import paint as paint_annotations
        paint_annotations(self)
        if self.motion_trace:
            self.motion_trace.paint(self)
        if not self.overlay and getattr(self, "constraint_painter", None):
            self.constraint_painter.paint(self)
        if self.overlay:
            self.overlay.paint(self)
        if self.dimensions:
            self.dimensions.paint()
        if self.handle:
            self.handle.draw(self)
        if self.triad:
            self.triad.draw(self)
        base = QPointF(53, self.height() - 52)
        for v, color, axis in zip((X, Y, Z), AXIS_COLORS, "XYZ"):
            diff = QPointF(dot(self.camera.x, v), -dot(self.camera.y, v))
            self.arrow(base, base + diff * 32, color, 1.7)
            p.drawText(base + diff * 43 + QPointF(-4, 4), axis)
        self.pen("#546d81")
        p.setFont(QFont("Segoe UI", 9))
        mode = "PERSPECTIVE" if self.perspective else "ORTHOGRAPHIC"
        # A standalone image renderer has no ribbon or language selector.
        caption = getattr(getattr(self.window(), "tabs", None), "caption", str)
        camera = caption(mode) + ("   ·   " + caption("SECTION") if self.clip else "")
        metrics = p.fontMetrics()
        height = metrics.height()
        left = self.status_baseline(16, metrics.horizontalAdvance(camera), height)
        p.drawText(16, left, camera)
        if self.highlight:
            self.pen(TEAL)
            message = "●   " + caption("Preview")
            x = max(16, self.width()-106)
            top = left + height + 3 if x < 26 + metrics.horizontalAdvance(camera) else 25
            p.drawText(x, self.status_baseline(x, metrics.horizontalAdvance(message), height, top), message)
