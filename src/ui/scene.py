"""Disposable 3D display geometry, shared by the renderer and the quick-pick list."""

from dataclasses import dataclass, replace
from itertools import product
from math import isfinite
import warnings

import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QPen, QRadialGradient

from core.frames import ABS
from .rendering.section import clipped
from .viewport import see_thru


@dataclass
class Mesh:
    points: np.ndarray
    triangles: np.ndarray
    faces: np.ndarray
    normals: np.ndarray
    segments: np.ndarray
    edges: np.ndarray
    bounds: np.ndarray
    kind: str

    def placed(self, frame):
        if frame == ABS:
            return self
        axes = np.array((frame.x, frame.y, frame.z))
        return Mesh(
            self.points @ axes + frame.o,
            self.triangles,
            self.faces,
            self.normals @ axes,
            self.segments,
            self.edges,
            self.bounds @ axes + frame.o,
            self.kind,
        )


def _tessellate(shape):
    # Meshing can change OCCT's cached triangulation and bounds. Never mesh the source.
    copy = shape.copy(noElementMap=True)
    bb = copy.optimalBoundingBox(False)
    bounds = np.array(list(product((bb.XMin, bb.XMax), (bb.YMin, bb.YMax), (bb.ZMin, bb.ZMax))))
    tolerance = max(1e-6, bb.DiagonalLength / 5000)
    points, triangles, faces, segments, edges = [], [], [], [], []
    seams = set()
    from .commands.assembly.deform_mesh import coil_mesh
    surfaces = copy.Faces
    sampled = coil_mesh(copy, surfaces, tolerance)
    sculpted = not sampled and (len(surfaces) > 100 or any(
        type(f.Surface).__name__ in ("BSplineSurface", "BezierSurface") for f in surfaces))
    if not sampled and (sculpted or any(type(f.Surface).__name__ in ("Sphere","Toroid","Torus") for f in surfaces)):
        # The single-argument tessellator over-refines small blends and spline
        # trims. Mesh the whole copy once. Read its shared face caches in doubles
        # to retain the original subshape IDs and precision at remote coordinates.
        import MeshPart
        if sculpted:
            tolerance = max(1e-6, bb.DiagonalLength / 3000)
        MeshPart.meshFromShape(Shape=copy, LinearDeflection=tolerance,
                               AngularDeflection=.32 if sculpted else .18, Relative=False)
    for index, face in enumerate(surfaces, 1):
        seams.update(hash(e) for e in face.Edges if e.isSeam(face))
        nodes, cells = sampled[index] if sampled else face.tessellate(tolerance * (2 if sculpted else 1))
        if len(cells):
            triangles.append(np.asarray(cells) + len(points))
            faces.extend([index] * len(cells))
            points.extend(nodes)
    for index, edge in enumerate(copy.Edges, 1):
        if edge.Degenerated or hash(edge) in seams:
            continue
        nodes = edge.discretize(Angular=0.05, Curvature=tolerance)
        start = len(points)
        points.extend(nodes)
        segments.extend((i, i + 1) for i in range(start, len(points) - 1))
        edges.extend([index] * (len(nodes) - 1))
    if not points:
        points = [tuple(v.Point) for v in copy.Vertexes]
    if not points:
        raise ValueError("The shape has no displayable geometry")
    points = np.asarray(points, dtype=float)
    tris = np.concatenate(triangles) if triangles else np.empty((0, 3), dtype=int)
    lines = np.asarray(segments, dtype=int).reshape(-1, 2)
    # Share normals within a CAD face, never across a sharp boundary.
    normals = np.zeros_like(points)
    a, b, c = points[tris.T]
    vectors = np.cross(b - a, c - a)
    for idx in tris.T:
        np.add.at(normals, idx, vectors)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-30)
    kind = "solid" if copy.Solids else "sheet" if faces else "curve" if segments else "point"
    return Mesh(points, tris, np.asarray(faces), normals, lines, np.asarray(edges), bounds, kind)


@dataclass
class Item:
    uid: str
    mesh: Mesh
    color: tuple
    preview: bool
    context: bool
    pickable: bool
    opacity: float = 1.0
    emphasis: str = ""
    section_sketch: bool = False

    def active_edges(self,view):
        """In a shaded view only display picked, preselected and rule-preview edges."""
        keys = set()
        for ref in (view.hover,view.selected):
            owner,_,name = (ref or "").partition(":")
            if owner==self.uid and name.startswith("Edge") and name[4:].isdigit():
                keys.add(int(name[4:]))
        if not self.preview:
            for owner,_,_,edges in getattr(view,"selection_marks",()):
                if owner==self.uid:
                    keys.update(edges)
        return np.isin(self.mesh.edges,list(keys)) if keys else None

    def style(self, selected, hover, tint=None, marks=()):
        """RGB cell colors use transient face and edge numbers only for feedback."""
        rgb = np.asarray(tint if tint and self.mesh.kind in ("solid","sheet") else self.color)
        if self.emphasis:
            if self.emphasis == see_thru.ORIGINAL:
                rgb = np.asarray(self.color)
            elif self.emphasis == "Wireframe":
                rgb = 0.30 * rgb + 0.70 * np.array((0.62, 0.72, 0.80))
            else:
                rgb = np.array((0.56, 0.68, 0.77))
        elif self.context:
            rgb = 0.42 * rgb + 0.58 * np.array((0.74, 0.79, 0.84))
        if self.preview:
            rgb = np.array((0.12, 0.76, 0.71))
        curve = self.mesh.kind == "curve"
        edge = rgb if curve else rgb * 0.24 + (0.03, 0.06, 0.09)
        if self.emphasis == "Wireframe":
            edge = rgb
        body = np.tile(rgb, (len(self.mesh.faces), 1))
        line = np.tile(edge, (len(self.mesh.edges), 1))
        width = 2.6 if curve else 1.3
        marked = any(owner == self.uid for owner, *_ in marks)
        if marked and selected.partition(":")[0] == self.uid:
            selected = ""
        # Mark the exact cells belonging to each current source. A preview has
        # different topology and must never inherit the source's subnames.
        for owner, role, faces, edges in marks:
            if owner != self.uid or self.preview:
                continue
            fill, stroke = {
                "seed": ((1.0, 0.50, 0.08), (0.97, 0.32, 0.015)),
                "stop": ((0.71, 0.49, 0.96), (0.43, 0.19, 0.79)),
                "related": ((1.0, 0.78, 0.31), (0.94, 0.57, 0.03)),
                "candidate": ((0.33, 0.84, 0.95), (0.0, 0.59, 0.83)),
                "picked": ((1.0, 0.69, 0.19), (0.85, 0.35, 0.04)),
            }[role]
            if not faces and not edges:
                body[:] = .22 * rgb + .78 * np.array(fill)
                line[:] = stroke
                width = 3.1
            if faces:
                body[np.isin(self.mesh.faces, faces)] = fill
            if edges:
                line[np.isin(self.mesh.edges, edges)] = stroke
                width = 3.0
        for ref, fill, stroke in (
            (hover, (0.29, 0.84, 0.96), (0.01, 0.46, 0.69)),
            (selected, (1.0, 0.71, 0.25), (0.85, 0.35, 0.04)),
        ):
            if ref == self.uid:
                body[:] = 0.3 * rgb + 0.7 * np.array(fill)
                line[:] = stroke
                width = 3.6 if curve else 2.1
            elif ref and ref.startswith(self.uid + ":"):
                name = ref[len(self.uid) + 1 :]
                if name.startswith("Face") and name[4:].isdigit():
                    body[self.mesh.faces == int(name[4:])] = fill
                elif name.startswith("Edge") and name[4:].isdigit():
                    line[self.mesh.edges == int(name[4:])] = stroke
                    width = 2.6
        body[self.mesh.faces == 0] = (0.99, 0.67, 0.27)
        line[self.mesh.edges == 0] = (0.63, 0.25, 0.03)
        return (body * 255).astype("uint8"), (line * 255).astype("uint8"), width


def _face_hits(mesh, pts, px, py):
    a, b, c = pts[mesh.triangles.T]
    dx, dy = px - a[:, 0], py - a[:, 1]
    u, v = b - a, c - a
    det = u[:, 0] * v[:, 1] - v[:, 0] * u[:, 1]
    valid = np.abs(det) > 1e-12
    det[~valid] = 1
    s = (dx * v[:, 1] - dy * v[:, 0]) / det
    t = (dy * u[:, 0] - dx * u[:, 1]) / det
    visible = valid & (s >= -1e-9) & (t >= -1e-9) & (s + t <= 1 + 1e-9)
    z = a[:, 2] + s * u[:, 2] + t * v[:, 2]
    return zip(z[visible], mesh.faces[visible])


def _edge_hits(mesh, pts, px, py):
    a, b = pts[mesh.segments.T]
    v = b - a
    length2 = v[:, 0] ** 2 + v[:, 1] ** 2
    along = (px - a[:, 0]) * v[:, 0] + (py - a[:, 1]) * v[:, 1]
    # A segment viewed end-on is represented by its nearer endpoint.
    t = np.clip(
        np.divide(along, length2, out=(v[:, 2] > 0).astype(float), where=length2 > 1e-12), 0, 1
    )
    near = a + v * t[:, None]
    error = np.hypot(near[:, 0] - px, near[:, 1] - py)
    mask = error <= 5.0
    return zip(near[mask, 2], error[mask], mesh.edges[mask])


class Scene:
    def __init__(self):
        self.items = []
        self.revision = 0
        self._display = self.items
        self._clip = None
        self._packed = None
        self._corners = []
        self._cache = {}
        self._projection = None
        self._label_segments = None
        self._image = None
        self._renderer = None
        self._emphasis = ()
        self._drawing = self.items

    def close(self):
        if self._renderer is not None:
            self._renderer.close()
            self._renderer = None
        self.set_items([])

    def set_items(self, items):
        """Replace the visible occurrences atomically. Cache only live definitions."""
        live, entries, ids = {}, [], set()
        for entry in items:
            uid, shape = entry["id"], entry["shape"]
            if not isinstance(uid, str) or not uid or uid in ids:
                raise ValueError("Choose a unique display ID for each occurrence")
            ids.add(uid)
            if shape is None or shape.isNull():
                raise ValueError(f"{uid} has no geometry")
            rgb = tuple(entry.get("color", (0.5, 0.68, 0.82)))
            if len(rgb) != 3 or not all(isfinite(x) and 0 <= x <= 1 for x in rgb):
                raise ValueError("Use three color components between 0 and 1")
            opacity = float(entry.get("opacity", 1.0))
            if not 0 <= opacity <= 1:
                raise ValueError("Opacity must be between 0 and 1")
            key = (hash(shape), shape.Orientation)
            cached = live.get(key) or self._cache.get(key)
            if not cached or not cached[0].isEqual(shape):
                from .shell.loading import next_body
                next_body(len(entries)+1)
                cached = (shape, _tessellate(shape))
            live[key] = cached
            entries.append(
                Item(
                    uid,
                    cached[1].placed(entry.get("frame", ABS)),
                    rgb,
                    entry.get("preview", False),
                    entry.get("context", False),
                    entry.get("pickable", True),
                    opacity,
                    section_sketch=bool(entry.get("section_sketch") and "@" not in uid),
                )
            )
        self.items, self._cache = entries, live
        self.revision += 1
        self._label_segments = None
        self._pixels = []
        self._packed = None
        self._ranges = []
        self._display, self._clip = entries, None
        self._emphasis, self._drawing = (), entries
        self._projection = self._image = None
        self._corners = [tuple(map(float, p)) for item in entries for p in item.mesh.bounds]
        if self._renderer:
            self._renderer.clear()

    def points(self):
        return list(self._corners)

    def _project(self, view):
        clip = getattr(view, "clip", None)
        if clip != self._clip:
            self._display = (
                self.items
                if not clip
                else [
                    replace(item, mesh=part)
                    for item in self.items
                    if (part := clipped(item.mesh, clip)) is not None
                ]
            )
            self._clip = clip
            self._emphasis, self._drawing = (), self._display
            self._packed = None
            self._projection = self._image = None
            if self._renderer:
                self._renderer.clear()
        center = view.focus
        pixel = view.project(center)
        eye = getattr(view, "eye_distance", None)
        key = view.camera, view.scale, pixel.x(), pixel.y(), center, eye
        if key != self._projection:
            self._projection = key
            self._image = None
            self._label_segments = None
            axes = np.asarray((view.camera.x, view.camera.y, view.camera.z)).T
            projection = axes * (view.scale, -view.scale, 1)
            if not self._display:
                self._pixels=[]
                self._ranges=[]
                return self._pixels
            if self._packed is None:
                counts=[len(item.mesh.points) for item in self._display]
                self._packed=np.vstack([item.mesh.points for item in self._display])
                self._stops=np.cumsum(counts)
                self._starts=np.r_[0,self._stops[:-1]]
            coords=(self._packed-center)@projection
            if eye is not None:
                coords/=np.maximum(1.e-6,1-coords[:,2:3]/eye)
            coords[:,:2]+=(pixel.x(),pixel.y())
            self._pixels=[coords[first:last] for first,last in zip(self._starts,self._stops)]
            # A screen rectangle rejects unrelated occurrences before triangle picking.
            low=np.minimum.reduceat(coords[:,:2],self._starts,axis=0)
            high=np.maximum.reduceat(coords[:,:2],self._starts,axis=0)
            self._ranges=np.column_stack((low,high))
        return self._pixels

    def render_geometry(self, view):
        self._project(view)
        return tuple(self._display)

    def wire_label_test(self, view):
        """Check datum captions against displayed strokes, independent of picking."""
        pixels = self._project(view)
        if self._label_segments is None:
            spans = []
            for item, xy in zip(self._display, pixels):
                mesh = item.mesh
                if mesh.kind == "curve" and len(mesh.segments):
                    spans.append(xy[mesh.segments, :2])
                elif mesh.kind == "point":
                    spans.append(np.repeat(xy[:, None, :2], 2, axis=1))
            self._label_segments = ()
            if spans:
                segments = np.concatenate(spans)
                a, b = segments[:, 0], segments[:, 1]
                mid = (a + b) * .5
                half = (b - a) * .5
                self._label_segments = (*mid.T, *half.T, *np.abs(half).T)
        if not self._label_segments:
            return None
        x, y, dx, dy, ax, ay = self._label_segments

        def overlaps(box):
            # Separating axes of a rectangle and segment. Testing only the
            # ends misses a long line through the middle of the caption.
            center = box.center()
            u, v = x - center.x(), y - center.y()
            w, h = box.width() * .5 + 5, box.height() * .5 + 5
            return np.any((np.abs(u) <= w + ax) & (np.abs(v) <= h + ay)
                          & (np.abs(u * dy - v * dx) <= w * ay + h * ax))

        return overlaps

    def pick_geometry(self, view):
        pixels = self._project(view)
        return ((item, pts) for item, pts in zip(self._display, pixels)
                if item.pickable and not item.preview)

    def rotation_center(self, view, pos):
        """Frontmost point of the clipped display. Used for view rotation only."""
        from core.frames import add
        projected = self._project(view)
        if not self._display:
            return
        px, py = pos.x(), pos.y()
        xmin, ymin, xmax, ymax = self._ranges.T
        inside = np.flatnonzero((xmin <= px) & (px <= xmax) & (ymin <= py) & (py <= ymax))
        depths = []
        for slot in inside:
            item = self._display[slot]
            if item.pickable and len(item.mesh.triangles):
                depths.extend(float(z) for z, _ in _face_hits(item.mesh, projected[slot], px, py))
        if not depths:
            return
        z = max(depths)
        eye = view.eye_distance
        divisor = (1 + z / eye) if eye is not None else 1
        delta = pos - view.project(view.focus)
        u = delta.x() / view.scale
        v = -delta.y() / view.scale
        return add(view.focus,view.camera.vector((u/divisor, v/divisor, z/divisor)))

    def hits(self, view, pos, mode="Body", *, front_only=False):
        """Keep coincident candidates, with explicitly shown work sketches on top."""
        if not self.items:
            return []
        mode = mode.lower()
        found = []
        on_top = set()
        projected = self._project(view)
        if not projected:
            return []
        x,y=pos.x(),pos.y()
        xmin,ymin,xmax,ymax=self._ranges.T
        eligible=np.flatnonzero((xmin<=x+8)&(xmax>=x-8)&(ymin<=y+8)&(ymax>=y-8))
        for slot in eligible:
            item,pixels=self._display[slot],projected[slot]
            mesh = item.mesh
            if not item.pickable or (
                mode in ("solid", "sheet", "curve", "point") and mesh.kind != mode
            ):
                continue
            if mesh.kind == "point" and mode not in ("face", "edge"):
                for x, y, z in pixels:
                    error = (x - pos.x()) ** 2 + (y - pos.y()) ** 2
                    if error <= 49:
                        found.append((-z, error, item.uid))
            elif mode == "edge" or (mesh.kind == "curve" and mode != "face"):
                if item.section_sketch and mode in ("all","curve") and not front_only:
                    on_top.add(item.uid)
                for depth, error, index in _edge_hits(mesh, pixels, pos.x(), pos.y()):
                    if index == 0:
                        continue
                    suffix = f":Edge{index}" if mode == "edge" else ""
                    found.append((-depth, error, item.uid + suffix))
            elif mesh.kind != "curve":
                for depth, index in _face_hits(mesh, pixels, pos.x(), pos.y()):
                    if mode == "face" and index == 0:
                        continue
                    suffix = f":Face{index}" if mode == "face" else ""
                    found.append((-depth, 0, item.uid + suffix))
        ranked = sorted(found)
        if front_only and ranked:
            # Preserve all equally near surfaces for disambiguation. Depth is
            # a property of this view only, never stored as a CAD reference.
            depth = ranked[0][0]
            ranked = [item for item in ranked if abs(item[0]-depth) <= 1.e-7]
        candidates = list(dict.fromkeys(uid for _, _, uid in ranked))
        if on_top:
            # The overlaid curves are what the operator sees here. Keep the
            # solid in QuickPick and preserve depth order for explicit filters.
            candidates.sort(key=lambda uid:uid not in on_top)
        return candidates

    def _studio_shadow(self, paint):
        # Soft, camera-space grounding cue. Never enters the depth or pick buffers.
        bodies = [i for i, item in enumerate(self._display) if item.mesh.triangles.size]
        if not bodies:
            return
        bounds = self._ranges[bodies]
        left, top = bounds[:, :2].min(axis=0)
        right, base = bounds[:, 2:].max(axis=0)
        if right <= left or base <= top or not np.isfinite((left, top, right, base)).all():
            return
        paint.save()
        paint.translate((left + right) / 2, base - (base - top) * .035)
        paint.scale((right - left) * .65, max(2., (base - top) * .13))
        shadow = QRadialGradient(QPointF(), 1.)
        shadow.setColorAt(0, QColor(20, 31, 47, 78))
        shadow.setColorAt(1, QColor(20, 31, 47, 0))
        paint.fillRect(-1, -1, 2, 2, shadow)
        paint.restore()

    def draw(self, view):
        if not self.items:
            return
        pixels = self._project(view)
        if not self._display:
            return
        effect = see_thru.emphasis(view, self._display)
        if self._emphasis != effect:
            self._drawing = see_thru.display_items(self._display, effect)
            self._emphasis = effect
            if self._renderer:
                self._renderer.clear()
        key = (
            view.width(),
            view.height(),
            getattr(view, "display_style", "Shaded with Edges"),
            getattr(view, "lighting", None),
            view.selected,
            view.hover,
            getattr(view, "selection_marks", ()),
            view.p.device().devicePixelRatioF(),
            effect,
        )
        if not self._image or self._image[0] != key:
            if not self._renderer:
                try:
                    from .rendering.gpu import Renderer

                    self._renderer = Renderer()
                except (ImportError, RuntimeError, OSError) as exc:
                    warnings.warn(f"Using software display · {exc}", RuntimeWarning, stacklevel=2)
                    from .rendering.software import Renderer

                    self._renderer = Renderer()
            image = self._renderer.render(view, self._drawing, pixels)
            self._image = key, image
        if key[2] == "Studio":
            self._studio_shadow(view.p)
        view.p.drawImage(QPointF(), self._image[1])
        for item, pts in zip(self._drawing, pixels):
            if item.section_sketch and item.mesh.kind=="curve":
                from .viewport.section_display import draw_section
                draw_section(view,item,pts)
            if item.mesh.kind == "point":
                view.p.save()
                color = "#c7620a" if item.uid in (view.hover, view.selected) else "#116671"
                if item.emphasis and item.uid not in (view.hover, view.selected):
                    color = "#8298a9"
                view.p.setPen(QPen(QColor(color), 2))
                view.p.setBrush(QColor("#fbffff"))
                for x, y, z in pts:
                    view.p.drawEllipse(QPointF(x, y), 4, 4)
                view.p.restore()
