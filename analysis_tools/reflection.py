"""Depth-tested orthographic reflection of a striped environment on display triangles."""

from math import ceil, cos, sin
import numpy as np


def _raster(depth, field, pixels, triangles, normals, selected):
    """Record interpolated normals only at the nearest visible fragment."""
    height, width = depth.shape
    a, b, c = pixels[triangles.T]
    u, v = b - a, c - a
    den = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    lower = np.minimum(np.minimum(a, b), c)
    upper = np.maximum(np.maximum(a, b), c)
    visible = (
        (abs(den) > 1e-12)
        & (upper[:, 0] >= 0)
        & (upper[:, 1] >= 0)
        & (lower[:, 0] < width)
        & (lower[:, 1] < height)
    )
    for i in np.flatnonzero(visible):
        left = max(0, int(lower[i, 0]))
        right = min(width, ceil(upper[i, 0]))
        top = max(0, int(lower[i, 1]))
        bottom = min(height, ceil(upper[i, 1]))
        dx = np.arange(left, right) + 0.5 - a[i, 0]
        for row in range(top, bottom, 80):
            stop = min(row + 80, bottom)
            dy = np.arange(row, stop)[:, None] + 0.5 - a[i, 1]
            s = (dx * v[i, 1] - dy * v[i, 0]) / den[i]
            t = (dy * u[i, 0] - dx * u[i, 1]) / den[i]
            z = a[i, 2] + u[i, 2] * s + v[i, 2] * t
            tile = depth[row:stop, left:right]
            hit = (s >= -1e-9) & (t >= -1e-9) & (s + t <= 1 + 1e-9) & (z > tile)
            if not hit.any():
                continue
            tile[hit] = z[hit]
            dest = field[row:stop, left:right]
            if selected is None or not selected[i]:
                dest[hit] = 0
                continue
            p, q, r = normals[triangles[i]]
            dest[hit] = p + s[hit, None] * (q - p) + t[hit, None] * (r - p)


def stripes(layers, width, height, basis, scale, center, radius, bands, angle):
    """Trace reflected parallel view rays onto a finite camera-aligned sphere.

    layers carries projected triangles, their work-frame normals and a mask of
    selected faces. Occluding and temporary section faces share the depth pass.
    """
    depth = np.full((height, width), -np.inf)
    field = np.zeros((height, width, 3), dtype=np.float32)
    for layer in layers:
        _raster(depth, field, *layer)
    image = np.zeros((height, width, 4), dtype=np.uint8)
    rows, cols = np.nonzero(np.any(field, axis=2))
    if not len(rows):
        return image
    normals = field[rows, cols] @ np.asarray(basis).T
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-15)
    reflected = 2 * normals[:, 2:] * normals
    reflected[:, 2] -= 1
    points = (
        np.column_stack(
            (
                (cols + 0.5 - center[0]) / scale,
                (center[1] - rows - 0.5) / scale,
                depth[rows, cols] - center[2],
            )
        )
        / radius
    )
    projection = (points * reflected).sum(axis=1)
    travel = np.sqrt(np.maximum(0, 1 - (points * points).sum(axis=1) + projection**2)) - projection
    environment = points + travel[:, None] * reflected
    # A narrow smooth transition avoids pixel staircases on curved bands.
    phase = environment[:, 0] * cos(angle) + environment[:, 1] * sin(angle)
    intensity = 0.5 + 0.5 * np.tanh(6 * np.cos(2 * np.pi * bands * phase))
    image[rows, cols, :3] = (np.array([15, 35, 53]) + intensity[:, None] * [226, 211, 195]).astype(
        np.uint8
    )
    image[rows, cols, 3] = 235
    return image
