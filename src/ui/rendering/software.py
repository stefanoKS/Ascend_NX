"""Projected z-buffer fallback for machines without an OpenGL context."""

from math import ceil, hypot

import numpy as np
from PySide6.QtCore import QLineF
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from .lighting import DEFAULT, for_view
from ..viewport.see_thru import LAYERS, ORIGINAL, SHELL


def _shade(image, depth, mesh, pixels, rgb, camera, lighting=DEFAULT, *, alpha=255, ceiling=None):
    h, w = depth.shape
    a, b, c = pixels[mesh.triangles.T]
    u, v = b - a, c - a
    det = u[:, 0] * v[:, 1] - v[:, 0] * u[:, 1]
    _,ambient,diffuse,specular,power=lighting.surface
    basis=np.asarray((camera.x,camera.y,camera.z))
    normals = mesh.normals[mesh.triangles].mean(axis=1)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
    normals[normals @ basis[2]<0]*=-1
    illumination=np.full(len(normals),ambient)
    shine=np.zeros(len(normals))
    for direction,intensity in lighting.sources():
        source=np.asarray(direction) @ basis
        source/=np.linalg.norm(source)
        half=source+basis[2]
        half/=np.linalg.norm(half)
        projection=(normals @ source).clip(0,1)
        illumination+=diffuse*intensity*projection
        shine+=specular*intensity*(normals @ half).clip(0,1)**power*(projection>0)
    color = (rgb * illumination[:,None]+255*shine[:,None]).clip(0,255).astype(np.uint8)
    for i in np.flatnonzero(np.abs(det) > 1e-12):
        x, y, z = a[i]
        left = max(0, int(min(x, b[i, 0], c[i, 0])))
        right = min(w, ceil(max(x, b[i, 0], c[i, 0])))
        top = max(0, int(min(y, b[i, 1], c[i, 1])))
        bottom = min(h, ceil(max(y, b[i, 1], c[i, 1])))
        if right <= left or bottom <= top:
            continue
        dx = np.arange(left, right) + 0.5 - x
        # Keep temporary buffers bounded for large, zoomed-in triangles.
        for row in range(top, bottom, 96):
            stop = min(bottom, row + 96)
            dy = np.arange(row, stop)[:, None] + 0.5 - y
            s = (dx * v[i, 1] - dy * v[i, 0]) / det[i]
            t = (dy * u[i, 0] - dx * u[i, 1]) / det[i]
            cell = depth[row:stop, left:right]
            values = z + s * u[i, 2] + t * v[i, 2]
            mask = (s >= -1e-10) & (t >= -1e-10) & (s + t <= 1 + 1e-10) & (values > cell)
            if ceiling is not None:
                mask &= values < ceiling[row:stop, left:right] - 1e-9
            cell[mask] = values[mask]
            image[row:stop, left:right][mask] = (*color[i], alpha)


def _dimmed(view, bodies, depth, lighting):
    """Peel a shared depth buffer so a hidden body cannot bleed through a shell."""
    h, w = depth.shape
    raw = np.zeros((h, w, 4), dtype=np.uint8)
    image = QImage(w, h, QImage.Format.Format_RGBA8888_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    first, ceiling = depth, None
    try:
        painter.setCompositionMode(QPainter.CompositionMode_DestinationOver)
        # Bound the cost of deep assemblies in the fallback renderer.
        for level in range(8 if bodies[0][0].emphasis == LAYERS else 1):
            current = depth.copy()
            raw.fill(0)
            for item, points, fill, opacity in bodies:
                _shade(raw, current, item.mesh, points, fill, view.camera, lighting,
                       alpha=round(255 * opacity), ceiling=ceiling)
            if not raw[:, :, 3].any():
                break
            if level == 0:
                first = current
            painter.drawImage(0, 0, QImage(raw.data, w, h, 4 * w, QImage.Format.Format_RGBA8888))
            ceiling = current
    finally:
        painter.end()
    return image, first


def _strokes(painter, depth, segments, colors, width, tolerance):
    """Clip each projected edge to the viewport and stroke only visible runs."""
    h, w = depth.shape
    for (start, end), color in zip(segments, colors):
        delta = end - start
        lower, upper = 0.0, 1.0
        for axis, extent in enumerate((w, h)):
            if delta[axis]:
                near, far = sorted(
                    (-start[axis] / delta[axis], (extent - start[axis]) / delta[axis])
                )
                lower, upper = max(lower, near), min(upper, far)
            elif not 0 <= start[axis] <= extent:
                upper = -1
        if upper <= lower:
            continue
        count = 2 + ceil((upper - lower) * hypot(*delta[:2]))
        points = start + np.linspace(lower, upper, count)[:, None] * delta
        x = points[:, 0].astype(int).clip(0, w - 1)
        y = points[:, 1].astype(int).clip(0, h - 1)
        shown = points[:, 2] >= depth[y, x] - tolerance
        ends = np.flatnonzero(np.diff(shown, prepend=False, append=False))
        painter.setPen(QPen(QColor(*color.tolist()), width))
        for first, stop in ends.reshape(-1, 2):
            painter.drawLine(QLineF(*points[first, :2], *points[stop - 1, :2]))


class Renderer:
    def clear(self):
        pass

    def close(self):
        pass

    def render(self, view, items, pixels):
        w, h = view.width(), view.height()
        raw = np.zeros((h, w, 4), dtype=np.uint8)
        depth = np.full((h, w), -np.inf)
        strokes = []
        translucent = []
        dimmed = []
        lighting = for_view(view)
        for item, pts in zip(items, pixels):
            if item.opacity <= 0:
                continue
            fill, lines, width = item.style(view.selected, view.hover, lighting.surface[0],
                                            getattr(view, "selection_marks", ()))
            style = getattr(view, "display_style", "Shaded with Edges")
            if item.mesh.triangles.size and style != "Wireframe":
                opacity = item.opacity * (0.65 if item.mesh.kind == "sheet" else 1.0)
                if item.emphasis:
                    dimmed.append((item, pts, fill, opacity))
                elif opacity < 1:
                    translucent.append((float(np.mean(pts[:, 2])), item, pts, fill, opacity))
                else:
                    _shade(raw, depth, item.mesh, pts, fill, view.camera,lighting)
            if style not in ("Shaded", "Studio") or not item.mesh.triangles.size:
                strokes.append((pts[item.mesh.segments], lines, width, item.opacity,
                                item.emphasis in (SHELL, ORIGINAL)))
            else:
                mask = item.active_edges(view)
                if mask is not None and mask.any():
                    strokes.append((pts[item.mesh.segments[mask]],lines[mask],max(width,2.6),1.0,False))
        image = QImage(raw.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for _, item, pts, fill, opacity in sorted(translucent, key=lambda t: t[0]):
                raw.fill(0)
                _shade(raw, depth.copy(), item.mesh, pts, fill, view.camera,lighting)
                painter.setOpacity(opacity)
                painter.drawImage(
                    0, 0, QImage(raw.data, w, h, w * 4, QImage.Format.Format_RGBA8888)
                )
            shell_depth = depth
            if dimmed:
                surface, shell_depth = _dimmed(view, dimmed, depth, lighting)
                painter.setOpacity(1.0)
                painter.drawImage(0, 0, surface)
            for segments, colors, width, opacity, shell in strokes:
                painter.setOpacity(opacity)
                _strokes(painter, shell_depth if shell else depth, segments, colors, width, 1 / view.scale)
        finally:
            painter.end()
        return image
