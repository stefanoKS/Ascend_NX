"""Definition-local point samples and finite least-squares sheet fits."""

import csv
from pathlib import Path

from FreeCAD import Vector
import Part
import numpy as np
from scipy.optimize import least_squares
from scipy.interpolate import BSpline

from core.frames import along
from core.units import UNITS
from modeling.sections import TOL
from modeling.surfaces import _checked
from modeling.surface.surface_fit import _basis, _assemble


MAX_POINTS = 10000


def load_xyz(path):
    source = Path(path)
    if source.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Choose an XYZ or CSV file up to 8 MiB")
    with source.open(encoding="utf-8-sig") as stream:
        rows = []
        for i, line in enumerate(stream, 1):
            line = line.partition("#")[0].strip()
            if not line:
                continue
            try:
                fields = next(csv.reader([line], strict=True)) if "," in line else line.split()
            except csv.Error as exc:
                raise ValueError(f"Check the CSV formatting at line {i}") from exc
            if not rows and [s.strip().lower() for s in fields] == ["x", "y", "z"]:
                continue
            if len(fields) != 3:
                raise ValueError(f"Line {i} requires exactly three coordinates")
            try:
                rows.append([float(s) for s in fields])
            except ValueError as exc:
                raise ValueError(f"Line {i} needs three numeric coordinates") from exc
            if len(rows) > 100000:
                raise ValueError("Choose at most 100,000 measured points")
    if not rows:
        raise ValueError("No XYZ measurements were found")
    return rows


def _array(points):
    p = np.asarray(points, dtype=float)
    if p.ndim != 2 or p.shape[1] != 3 or not 1 <= len(p) <= 100000 or not np.isfinite(p).all():
        raise ValueError("Enter up to 100,000 finite XYZ rows")
    return p


def cloud(v, frame, plane):
    data = _array(v.raw["points"])
    unit = v.raw["units"]
    if unit not in ("mm", "in", "cm", "m"):
        raise ValueError("Choose a scan length unit")
    p = data * UNITS[unit][0] @ np.asarray([frame.x, frame.y, frame.z]) + frame.o
    if not np.isfinite(p).all() or np.abs(p).max() > 1e10:
        raise ValueError("Point coordinates exceed the supported modeling range")
    if v.flag("slice_cloud"):
        normal = np.asarray(plane.z)
        offset = v.number("offset")
        distances = (p - plane.o) @ normal - offset
        p = p[np.abs(distances) <= v.positive("width") / 2 + TOL]
        if not len(p):
            raise ValueError("No samples in the selected section band")
    available = len(p)
    p = p[:: v.count("stride", 1, 100000)]
    if len(p) > MAX_POINTS:
        raise ValueError("Increase stride or narrow the section for up to 10,000 displayed points")
    shape = Part.makeCompound([Part.Vertex(Vector(*point)) for point in p])
    return shape, dict(
        points=len(p),
        total=len(data),
        in_band=available,
        low=tuple(p.min(axis=0).tolist()),
        high=tuple(p.max(axis=0).tolist()),
    )


def _basis2(z, frame):
    x = np.asarray(frame.x)
    if abs(x @ z) > 1 - 1e-7:
        x = np.asarray(frame.y)
    y = np.cross(z, x)
    y /= np.linalg.norm(y)
    return np.array([np.cross(y, z), y, z])


def _plane(p, axes, center, frame, margin):
    normal = axes[2]
    signs = np.asarray([frame.z, frame.x, frame.y]) @ normal
    if next(x for x in signs if abs(x) > TOL) < 0:
        normal = -normal
    basis = _basis2(normal, frame)
    u, v, z = ((p - center) @ basis.T).T
    origin = center + basis[0] * (u.min() - margin) + basis[1] * (v.min() - margin)
    width = np.ptp(u) + 2 * margin
    height = np.ptp(v) + 2 * margin
    a = Vector(*origin)
    x = Vector(*basis[0]) * width
    y = Vector(*basis[1]) * height
    face = Part.Face(Part.makePolygon([a, a + x, a + x + y, a + y, a]))
    return face, np.abs(z), dict(normal=tuple(normal.tolist()), center=tuple(center.tolist()))


def _cylinder(points, axes, center, frame, margin):
    if len(points) < 8:
        raise ValueError("Use at least eight points at multiple axial stations")
    # Start on each principal axis. Resolve a free center and two independent
    # tilt components with a radius, minimizing radial rather than algebraic error.
    size = np.linalg.norm(np.ptp(points, axis=0))
    p = (points - center) / size
    candidates = []
    for direction in (np.asarray(frame.z), *axes):
        reference = along((0.0, 0.0, 0.0), tuple(direction.tolist()))
        basis = np.asarray((reference.x, reference.y, reference.z))
        local = p @ basis.T
        u, v = local[:, :2].T
        design = np.column_stack((2 * u, 2 * v, np.ones(len(p))))
        (a, b, c), _, rank, _ = np.linalg.lstsq(design, u * u + v * v, rcond=None)
        if rank < 3 or c + a * a + b * b <= 0:
            continue
        r = np.sqrt(c + a * a + b * b)

        def parameters(z):
            axis = np.array([z[2], z[3], 1.0])
            return np.array([z[0], z[1], 0]), axis / np.linalg.norm(axis)

        def residual(z):
            anchor, axis = parameters(z)
            return np.linalg.norm(np.cross(local - anchor, axis), axis=1) - z[4]

        limits = ([-40, -40, -3, -3, 1e-8], [40, 40, 3, 3, 40])
        guess = [a, b, 0.0, 0.0, r]
        if any(x <= lo or x >= hi for x, lo, hi in zip(guess, *limits)):
            continue
        solved = least_squares(residual, guess, bounds=limits, max_nfev=80, ftol=1e-12, gtol=1e-12)
        if not solved.success or np.any(solved.active_mask) or np.linalg.cond(solved.jac) > 1e6:
            continue
        anchor, axis = parameters(solved.x)
        candidates.append(
            (solved.cost, center + (anchor @ basis) * size, axis @ basis, solved.x[4] * size)
        )
    if not candidates:
        raise ValueError("Cannot determine a stable circular cylinder from these samples")
    score, origin, axis, radius = min(candidates, key=lambda x: x[0])
    if any(
        value <= score + 1e-12 and abs(axis @ other) < 1 - 1e-5 for value, _, other, _ in candidates
    ):
        raise ValueError("Ambiguous cylinder axis. Supply additional samples")
    if axis @ frame.z < 0:
        axis = -axis
    z = (points - origin) @ axis
    if np.ptp(z) < TOL:
        raise ValueError("Provide separated stations along the cylinder")
    residual = np.abs(np.linalg.norm(np.cross(points - origin, axis), axis=1) - radius)
    start = origin + axis * (z.min() - margin)
    body = Part.makeCylinder(radius, np.ptp(z) + 2 * margin, Vector(*start), Vector(*axis))
    wall = next(f for f in body.Faces if isinstance(f.Surface, Part.Cylinder))
    return (
        wall,
        residual,
        dict(radius=float(radius), axis=tuple(axis.tolist()), center=tuple(start.tolist())),
    )


def _patch(p, frame, v):
    axes = np.asarray([frame.x, frame.y, frame.z])
    data = (p - frame.o) @ axes.T
    minimum = data.min(axis=0)
    size = np.ptp(data, axis=0)
    if min(size[:2]) < TOL:
        raise ValueError("Choose a frame whose XY plane spans the scan")
    counts = [v.count(k, 2, 12) for k in ("u_poles", "v_poles")]
    if counts[0] * counts[1] > len(p):
        raise ValueError("Use at least one sample per pole")
    smoothing = v.number("smoothing", None)
    if not 0 <= smoothing <= 100:
        raise ValueError("Choose smoothing from zero to 100")
    bases = [_basis(count) for count in counts]
    design = []
    grid = []
    for i, (knots, d) in enumerate(bases):
        t = (data[:, i] - minimum[i]) / size[i]
        design.append(BSpline.design_matrix(t, knots, d).toarray())
        greville = [knots[j + 1 : j + d + 1].mean() for j in range(counts[i])]
        grid.append(minimum[i] + size[i] * np.asarray(greville))
    matrix = np.einsum("ij,ik->ijk", *design).reshape(len(p), -1)
    rhs = data[:, 2]
    if smoothing:
        first, second = (np.eye(count) for count in counts)
        penalty = np.vstack(
            (np.kron(np.diff(first, 2, axis=0), second), np.kron(first, np.diff(second, 2, axis=0)))
        )
        matrix = np.vstack((matrix, np.sqrt(smoothing) * penalty))
        rhs = np.r_[rhs, np.zeros(len(penalty))]
    heights, _, rank, sv = np.linalg.lstsq(matrix, rhs, rcond=None)
    if rank != len(heights) or sv[-1] < sv[0] * 1e-9:
        raise ValueError(
            "Scan coverage is insufficient. Reduce pole count or adjust the projection"
        )
    net = np.stack([*np.meshgrid(*grid, indexing="ij"), heights.reshape(counts)], axis=2)
    surface = _assemble(net @ axes + frame.o, bases)
    face = surface.toShape()
    residual = np.asarray([face.distToShape(Part.Vertex(Vector(*pt)))[0] for pt in p])
    return face, residual, dict(poles=counts)


def fit(op, source, frame, v):
    if source.Edges or not 3 <= len(source.Vertexes) <= MAX_POINTS:
        raise ValueError("Select a point cloud with at least three displayed samples")
    p = _array([tuple(k.Point) for k in source.Vertexes])
    center = p.mean(axis=0)
    _, s, axes = np.linalg.svd(p - center, full_matrices=False)
    if s[1] <= max(TOL, s[0] * 1e-8):
        raise ValueError("The samples are collinear")
    if op == "rapid_surface":
        shape, residual, report = _patch(p, frame, v)
    else:
        margin = v.number("margin")
        if margin < 0:
            raise ValueError("Specify a nonnegative margin")
        if v.raw["surface"] == "Plane":
            if s[1] - s[2] <= max(TOL, s[0] * 1e-9):
                raise ValueError("The samples do not determine a unique plane normal")
            shape, residual, report = _plane(p, axes, center, frame, margin)
        elif v.raw["surface"] == "Cylinder":
            if s[2] <= max(TOL, s[0] * 1e-8):
                raise ValueError("Use samples across multiple cylinder sections")
            shape, residual, report = _cylinder(p, axes, center, frame, margin)
        else:
            raise ValueError("Choose a plane or cylinder")
    maximum = float(residual.max())
    if maximum > v.positive("tolerance") + TOL:
        raise ValueError(f"Maximum measured error {maximum:.6g} mm exceeds the fit tolerance")
    report.update(
        points=len(p),
        maximum=maximum,
        rms=float(np.sqrt(np.mean(residual**2))),
        samples=p,
        residual=residual,
    )
    return _checked(shape), report
