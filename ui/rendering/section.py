"""A view-only half space in work-part coordinates."""

from dataclasses import dataclass, replace
from math import isfinite

import numpy as np

from core.frames import Frame, mul


@dataclass(frozen=True)
class Clip:
    frame: Frame
    offset: float = 0.0
    flip: bool = False
    contours: bool = True
    ref: str = ""

    def __post_init__(self):
        if not isinstance(self.frame, Frame) or not isfinite(self.offset):
            raise ValueError("Choose a plane and a finite offset")

    @property
    def origin(self):
        return self.frame.point((0, 0, self.offset))

    @property
    def normal(self):
        # Keep the negative half space. Flipping leaves the cutting plane fixed.
        return mul(self.frame.z, -1 if self.flip else 1)


def _cap(points, lines, normal):
    """Triangulate only closed loops. Inner loops retain their opposite winding."""
    if len(lines) < 3 or len(points) != len(lines):
        return None
    if any(len(np.unique(col)) != len(lines) for col in lines.T):
        return None
    try:
        from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkFiltersGeneral import vtkContourTriangulator
    except ImportError:
        # The section outline is still available without the optional VTK backend.
        return None
    vertices = vtkPoints()
    vertices.SetData(numpy_to_vtk(points, deep=True))
    cells = vtkCellArray()
    cells.SetData(2, numpy_to_vtk(lines.astype(np.int64).ravel(), deep=True))
    data = vtkPolyData()
    data.SetPoints(vertices)
    data.SetLines(cells)
    data.BuildCells()
    triangles = vtkCellArray()
    if vtkContourTriangulator.TriangulateContours(data, 0, len(lines), triangles, normal):
        return vtk_to_numpy(triangles.GetConnectivityArray()).copy().reshape(-1, 3)
    return None


def clipped(mesh, clip):
    """Clip in part coordinates once per plane change, before projection and picking."""
    normal = np.asarray(clip.normal)
    size = max(1e-9, np.max(np.ptp(mesh.bounds, axis=0)))
    eps = size * 1e-10
    bounds = (mesh.bounds - clip.origin) @ normal
    if bounds.max() <= eps:
        return mesh
    if bounds.min() > eps:
        return None
    distances = (mesh.points - clip.origin) @ normal
    distances[np.abs(distances) <= eps] = 0
    keep = distances <= 0
    if not keep.any() or (mesh.kind == "solid" and distances.min() >= 0):
        return None
    if keep.all():
        return mesh
    if mesh.kind == "point":
        return replace(mesh, points=mesh.points[keep], normals=mesh.normals[keep])

    points, normals = [mesh.points], [mesh.normals]
    count = len(mesh.points)

    def crossing(a, b):
        nonlocal count
        factor = (distances[a] / (distances[a] - distances[b]))[:, None]
        p = mesh.points[a] + (mesh.points[b] - mesh.points[a]) * factor
        n = mesh.normals[a] + (mesh.normals[b] - mesh.normals[a]) * factor
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
        points.append(p)
        normals.append(n)
        indices = np.arange(count, count + len(a))
        count += len(a)
        return indices, p

    # Retain original face and edge IDs even when one triangle becomes two.
    line_count = keep[mesh.segments].sum(axis=1)
    segments = [mesh.segments[line_count == 2]]
    edges = [mesh.edges[line_count == 2]]
    crossing_lines = mesh.segments[line_count == 1]
    if len(crossing_lines):
        a, b = crossing_lines.T
        cut, _ = crossing(a, b)
        segments.append(np.column_stack((np.where(keep[a], a, b), cut)))
        edges.append(mesh.edges[line_count == 1])

    tri_count = keep[mesh.triangles].sum(axis=1)
    triangles = [mesh.triangles[tri_count == 3]]
    faces = [mesh.faces[tri_count == 3]]
    boundary = []
    for number in (1, 2):
        mask = tri_count == number
        cells = mesh.triangles[mask]
        if not len(cells):
            continue
        # Rotate the exceptional vertex to the front, preserving winding.
        first = (keep[cells] == (number == 1)).argmax(axis=1)
        order = (first[:, None] + np.arange(3)) % 3
        a, b, c = np.take_along_axis(cells, order, axis=1).T
        ab, p = crossing(a, b)
        ac, q = crossing(a, c)
        indices = mesh.faces[mask]
        if number == 1:
            triangles.append(np.column_stack((a, ab, ac)))
            faces.append(indices)
            boundary.append(np.stack((q, p), axis=1))
        else:
            triangles.extend((np.column_stack((ab, b, c)), np.column_stack((ab, c, ac))))
            faces.extend((indices, indices))
            boundary.append(np.stack((p, q), axis=1))

    if clip.contours and boundary:
        # Face tessellations have separate vertex arrays. Weld just the section
        # endpoints locally. ID zero marks temporary display geometry.
        boundary = np.concatenate(boundary).reshape(-1, 3)
        center = boundary[0]
        local = boundary - center
        keys = np.rint(local / (eps * 10))
        _, idx, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
        vertices = local[idx]
        lines = inverse.reshape(-1, 2)
        lines = lines[lines[:, 0] != lines[:, 1]]
        if len(lines):
            points.append(vertices + center)
            normals.append(np.tile(normal, (len(vertices), 1)))
            segments.append(lines + count)
            edges.append(np.zeros(len(lines), dtype=int))
            if mesh.kind == "solid":
                caps = _cap(vertices, lines, normal)
                if caps is not None and len(caps):
                    triangles.append(caps + count)
                    faces.append(np.zeros(len(caps), dtype=int))
    if not any(len(a) for a in (*segments, *triangles)):
        return None
    return replace(
        mesh,
        points=np.concatenate(points),
        normals=np.concatenate(normals),
        triangles=np.concatenate(triangles),
        faces=np.concatenate(faces),
        segments=np.concatenate(segments),
        edges=np.concatenate(edges),
    )
