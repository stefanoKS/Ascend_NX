"""Indexed triangles are the native source. The shape is only a display carrier."""

import base64
from math import isclose, isfinite, pi
import struct
import zlib

import numpy as np

from . import factor


MAX_TRIANGLES = 500000
DISPLAY_LIMIT = 20000


def validate(points, cells):
    p = np.asarray(points, dtype=float)
    t = np.asarray(cells)
    if (
        p.ndim != 2
        or p.shape[1] != 3
        or not 3 <= len(p) <= 3 * MAX_TRIANGLES
        or not np.isfinite(p).all()
    ):
        raise ValueError("Expected finite XYZ mesh coordinates")
    if (
        t.ndim != 2
        or t.shape[1] != 3
        or t.dtype.kind not in "iu"
        or not 1 <= len(t) <= MAX_TRIANGLES
        or t.min() < 0
        or t.max() >= len(p)
    ):
        raise ValueError("Check triangle indices and mesh size")
    t = t.astype(np.int64, copy=False)
    a, b, c = p[t.T]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if not np.isfinite(area).all() or area.min() <= 1e-14:
        raise ValueError("A mesh triangle has collapsed")
    if len(np.unique(np.sort(t, axis=1), axis=0)) != len(t):
        raise ValueError("Duplicated triangles are not supported")
    return p, t


def indexed(triangles):
    """STL has no indices. Share equal positions only, without a weld tolerance."""
    points, cells = np.unique(
        np.asarray(triangles, dtype=float).reshape(-1, 3), axis=0, return_inverse=True
    )
    return validate(points, cells.reshape(-1, 3))


def metrics(data):
    p, t = data
    edges = np.concatenate([t[:, [a, b]] for a, b in ((0, 1), (1, 2), (2, 0))])
    _, idx, counts = np.unique(
        np.sort(edges, axis=1), axis=0, return_inverse=True, return_counts=True
    )
    orientation = np.bincount(idx.ravel(), weights=np.where(edges[:, 0] < edges[:, 1], 1, -1))
    boundary = int(np.sum(counts == 1))
    nonmanifold = int(np.sum(counts > 2))
    reversed_edges = int(np.sum((counts == 2) & (orientation != 0)))
    centered = p - p.mean(axis=0)
    a, b, c = centered[t.T]
    volume = np.einsum("ij,ij->", a, np.cross(b, c)) / 6
    return dict(
        triangles=len(t),
        vertices=len(p),
        boundary_edges=boundary,
        nonmanifold=nonmanifold,
        orientation_errors=reversed_edges,
        watertight=not (boundary or nonmanifold or reversed_edges),
        volume_mm3=float(volume)
        if not boundary and not nonmanifold and not reversed_edges
        else None,
    )


def check(data, closed):
    report = metrics(data)
    if report["nonmanifold"] or report["orientation_errors"]:
        raise ValueError("Nonmanifold or inconsistently wound mesh edges. Repair before transfer")
    if closed and not report["watertight"]:
        raise ValueError(
            f"Open mesh with {report['boundary_edges']} boundary edges. Choose a closed body"
        )
    if report["watertight"] and report["volume_mm3"] <= 0:
        raise ValueError("The mesh has inward winding or no enclosed material")
    return report


def tessellate(shape, deflection, angle):
    """Mesh an isolated copy around a local origin to protect float precision."""
    from FreeCAD import Vector
    import MeshPart

    if not shape.Faces or not isfinite(deflection) or deflection <= 1e-7 or not 0 < angle < pi:
        raise ValueError(
            "Choose a solid or sheet, a positive deflection and an angle between 0° and 180°"
        )
    local = shape.copy(noElementMap=True)
    center = local.optimalBoundingBox(False, False).Center
    local.translate(-Vector(center))
    mesh = MeshPart.meshFromShape(
        Shape=local, LinearDeflection=deflection, AngularDeflection=angle, Relative=False
    )
    if mesh.CountFacets > MAX_TRIANGLES:
        raise ValueError("Use a coarser deflection or larger angle for at most 500,000 triangles")
    # MeshPart configures the angular and linear limits on OCCT's cached
    # triangulation. Read those positions as doubles before the Mesh object's
    # float32 conversion rounds exact CAD vertices.
    points, cells = local.tessellate(deflection)
    if len(cells) != mesh.CountFacets:
        points, cells = mesh.Topology
    return validate(np.array(points, dtype=float) + tuple(center), cells)


def encode(data, kind, unit):
    factor(unit)
    # Vertices always use model millimetres. This records the original file units.
    if kind == "GLB" and unit != "m":
        raise ValueError("GLB source coordinates use metres")
    p, t = validate(*data)
    if len(t) > DISPLAY_LIMIT:
        raise ValueError(
            f"Import supports at most {DISPLAY_LIMIT:,} triangles per mesh. Choose a coarser mesh"
        )
    check((p, t), kind == "3MF")
    blob = (
        struct.pack("<II", len(p), len(t)) + p.astype("<f8").tobytes() + t.astype("<u4").tobytes()
    )
    return dict(mesh=base64.b64encode(zlib.compress(blob)).decode("ascii"), format=kind, units=unit)


def decode(args):
    factor(args.get("units"))
    if args.get("format") not in ("3MF", "STL", "GLB"):
        raise ValueError("Unknown source mesh format")
    if args["format"] == "GLB" and args["units"] != "m":
        raise ValueError("GLB source coordinates use metres")
    codec = zlib.decompressobj()
    try:
        blob = codec.decompress(
            base64.b64decode(args["mesh"], validate=True), 8 + 84 * DISPLAY_LIMIT
        )
        if not codec.eof or codec.unused_data or len(blob) < 8:
            raise ValueError
        n, m = struct.unpack_from("<II", blob)
        if not 1 <= m <= DISPLAY_LIMIT or n > 3 * DISPLAY_LIMIT or len(blob) != 8 + 24 * n + 12 * m:
            raise ValueError
        p = np.frombuffer(blob, dtype="<f8", count=3 * n, offset=8).reshape(n, 3)
        t = np.frombuffer(blob, dtype="<u4", count=3 * m, offset=8 + 24 * n).reshape(m, 3)
    except (ValueError, TypeError, zlib.error, KeyError) as exc:
        raise ValueError("Incomplete or invalid mesh data") from exc
    data = validate(p, t)
    check(data, args["format"] == "3MF")
    return data


def restore(args):
    from FreeCAD import Vector
    import Part

    p, t = decode(args)
    shape = Part.Shape()
    shape.makeShapeFromMesh(([Vector(*a) for a in p], list(map(tuple, t.tolist()))), 1e-7)
    if shape.isNull() or shape.Solids or len(shape.Faces) != len(t) or not shape.isValid():
        raise ValueError("Cannot represent every mesh triangle. Check size and edge spacing")
    # Do not let topological sewing silently close a gap or merge distinct
    # stations that only happen to be near one another.
    if (
        len(shape.Vertexes) != len(np.unique(t))
        or 2 * len(shape.Edges) - 3 * len(t) != metrics((p, t))["boundary_edges"]
    ):
        raise ValueError(
            "Mesh topology changes at the modeling tolerance. Check coincident vertices"
        )
    return shape


def convert(shape):
    """Only an explicit, successful closed-shell check yields a modeling solid."""
    import Part

    if (
        len(shape.Shells) != 1
        or not shape.isClosed()
        or len(shape.Shells[0].Faces) != len(shape.Faces)
    ):
        raise ValueError("Select one continuous watertight mesh without open edges")
    try:
        shell = shape.Shells[0]
        shell.check(True)
        source = Part.makeSolid(shell)
        if not source.isValid() or source.Volume <= 0:
            raise ValueError
        source.check(True)
        result = source.removeSplitter()
        if (
            not result.isValid()
            or not result.isClosed()
            or len(result.Solids) != 1
            or not isclose(result.Volume, source.Volume, rel_tol=1e-8, abs_tol=1e-6)
        ):
            raise ValueError
        result.check(True)
        return result.Solids[0]
    except (Part.OCCError, RuntimeError, ValueError) as exc:
        raise ValueError("The mesh does not enclose a valid nonintersecting solid") from exc
