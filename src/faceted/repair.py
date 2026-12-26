"""Bounded STL inspection, winding repair and planar boundary patching."""

from collections import defaultdict
import struct
from FreeCAD import Vector
import Part
import numpy as np
from scipy.spatial import cKDTree

from neutral_io import factor, input_path, facets, stl
from .triangles import closed, MAX_FACES


def load_stl(path, unit):
    """Keep source triangles in native history, independent of the original file."""
    factor(unit)
    path = input_path(path)
    if path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("Use a small STL for repair")
    blob = path.read_bytes()
    m = struct.unpack_from("<I", blob, 80)[0] if len(blob) >= 84 else -1
    if m > 0 and len(blob) == 84 + 50 * m:
        triangles = (
            np.frombuffer(blob, dtype=stl._FACET, offset=84)["points"].astype(float).tolist()
        )
    elif blob.lstrip()[:5].lower() == b"solid":
        triangles = stl._ascii(blob)
    else:
        raise ValueError("Incomplete or invalid STL file")
    if len(triangles) > MAX_FACES:
        raise ValueError(f"Choose an STL with up to {MAX_FACES:,} triangles")
    return dict(units=unit, triangles=triangles)


def _input(shape, raw):
    if shape is not None:
        if raw or shape.Solids or not 1 <= len(shape.Faces) <= MAX_FACES:
            raise ValueError("Choose only one small reference mesh")
        points, triangles = shape.copy().tessellate(0.1)
        if len(triangles) != len(shape.Faces) or any(
            not isinstance(f.Surface, Part.Plane) or len(f.Edges) != 3 for f in shape.Faces
        ):
            raise ValueError("Select a triangular mesh for repair")
        return np.asarray(points, dtype=float)[np.asarray(triangles)]
    if not isinstance(raw, dict):
        raise ValueError("Choose a mesh or load a single STL object")
    original = np.asarray(raw["triangles"], dtype=float) * factor(raw["units"])
    if (
        original.shape[1:] != (3, 3)
        or not 1 <= len(original) <= MAX_FACES
        or not np.isfinite(original).all()
    ):
        raise ValueError("Invalid repair input")
    return original


def _weld(raw, tolerance):
    vertices, index = np.unique(raw.reshape(-1, 3), axis=0, return_inverse=True)
    tree = cKDTree(vertices)
    ids = np.full(len(vertices), -1, dtype=int)
    for i, point in enumerate(vertices):
        if ids[i] == -1:
            near = np.asarray(tree.query_ball_point(point, tolerance))
            ids[near[ids[near] == -1]] = i
    triangles = ids[index.reshape(-1, 3)]
    unique, first = np.unique(np.sort(triangles, axis=1), axis=0, return_index=True)
    keep = first[np.all(np.diff(unique, axis=1) > 0, axis=1)]
    used, indices = np.unique(triangles[keep], return_inverse=True)
    return facets.validate(vertices[used], indices.reshape(-1, 3)), len(vertices) - len(used)


def _oriented(t):
    edges = defaultdict(list)
    for i, (a, b, c) in enumerate(t):
        for x, y in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted((x, y)))].append((i, x, y))
    bad = sum(len(neighbors) > 2 for neighbors in edges.values())
    if bad:
        raise ValueError(
            f"Detected {bad} nonmanifold edges. Separate intersecting sheets before patching"
        )
    neighbors = defaultdict(list)
    for links in edges.values():
        if len(links) == 2:
            (i, x, _), (j, y, _) = links
            neighbors[i].append((j, x == y))
            neighbors[j].append((i, x == y))
    flip = {0: False}
    queue = [0]
    while queue:
        i = queue.pop()
        for j, same in neighbors[i]:
            state = bool(flip[i] ^ same)
            if j in flip:
                if flip[j] != state:
                    raise ValueError("Triangle orientation cannot be made consistent")
            else:
                flip[j] = state
                queue.append(j)
    if len(flip) != len(t):
        raise ValueError("Choose one connected mesh")
    reverse = [i for i in flip if flip[i]]
    oriented = t.copy()
    oriented[reverse] = t[reverse, ::-1]
    ends = {}
    for links in edges.values():
        if len(links) == 1:
            i, a, b = links[0]
            if flip[i]:
                a, b = b, a
            if a in ends:
                raise ValueError("Nonmanifold vertex at a branching open boundary")
            ends[a] = b
    if set(ends) != set(ends.values()):
        raise ValueError("Incomplete open boundary")
    loops = []
    while ends:
        start = next(iter(ends))
        loop = [start]
        nxt = ends.pop(start)
        while nxt != start:
            loop.append(nxt)
            nxt = ends.pop(nxt)
        loops.append(loop)
    return oriented, loops, len(reverse)


def _patch(points, loop, gap):
    coords = points[loop]
    if len(coords) > 512 or len(coords) < 3:
        raise ValueError("Patch supports simple planar loops of 3 to 512 edges")
    if np.max(np.linalg.norm(coords[:, None, :] - coords[None, :, :], axis=2)) > gap + 1e-7:
        raise ValueError("The hole span exceeds the specified maximum")
    if np.linalg.svd(coords - coords.mean(axis=0), compute_uv=False)[-1] > 1e-7:
        raise ValueError("The gap is not planar")
    vertices = [Vector(*a) for a in coords]
    face = Part.Face(Part.makePolygon(vertices + vertices[:1]))
    face.check(True)
    samples, cells = face.tessellate(0.1)
    distances, indices = cKDTree(coords).query(np.asarray(samples, dtype=float))
    if distances.max() > 1e-7:
        raise ValueError("The planar patch changed its boundary")
    return np.asarray(loop)[indices[np.asarray(cells)]]


def repair(shape, v):
    original = _input(shape, v.raw["raw_mesh"])
    tolerance = v.number("weld")
    if tolerance < 0:
        raise ValueError("Choose nonnegative weld tolerance")
    (p, t), welded = _weld(original, tolerance)
    removed = len(original) - len(t)
    triangles, loops, flipped = _oriented(t)
    if loops:
        if not v.flag("fill_holes"):
            raise ValueError(f"Found {len(loops)} open loops. Enable planar patching")
        gap = v.positive("max_gap")
        triangles = np.vstack([triangles, *[_patch(p, loop, gap) for loop in loops]])
        triangles, openings, _ = _oriented(triangles)
        if openings:
            raise ValueError("The repair left open boundaries")
    if facets.metrics((p, triangles))["volume_mm3"] < 0:
        triangles = triangles[:, ::-1]
        flipped = len(t) - flipped
    result, report = closed(p, triangles)
    # Measure on the solid's boundary, including original interior samples.
    # Solid membership alone would hide any inward displacement.
    shell = result.Shells[0]
    samples = np.vstack([np.unique(original.reshape(-1, 3), axis=0), original.mean(axis=1)])
    if len(samples) > 192:
        samples = samples[np.linspace(0, len(samples) - 1, 192, dtype=int)]
    errors = np.asarray([shell.distToShape(Part.Vertex(Vector(*pt)))[0] for pt in samples])
    report.update(
        removed=removed,
        welded=welded,
        flipped=flipped,
        holes=len(loops),
        sampled=len(errors),
        maximum=float(errors.max()),
        rms=float(np.sqrt(np.mean(errors**2))),
    )
    return result, report
