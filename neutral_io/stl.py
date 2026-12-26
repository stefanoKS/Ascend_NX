"""Single-object binary and ASCII STL, always with user-assigned units."""

import struct

import numpy as np

from . import factor, input_path, staging
from .facets import MAX_TRIANGLES, check, indexed


_FACET = np.dtype([("normal", "<f4", 3), ("points", "<f4", (3, 3)), ("attribute", "<u2")])


def _ascii(blob):
    rows = iter(line.split() for line in blob.decode("ascii").splitlines() if line.strip())
    cells = []
    try:
        if next(rows)[0].lower() != "solid":
            raise ValueError
        while True:
            header = next(rows)
            if header[0].lower() == "endsolid":
                if next(rows, None) is not None:
                    raise ValueError("Choose a single STL object")
                return cells
            if [word.lower() for word in header[:2]] != ["facet", "normal"] or len(header) != 5:
                raise ValueError
            if not np.isfinite(list(map(float, header[2:]))).all():
                raise ValueError
            if [s.lower() for s in next(rows)] != ["outer", "loop"]:
                raise ValueError
            vertices = []
            for _ in range(3):
                vertex = next(rows)
                if vertex[0].lower() != "vertex" or len(vertex) != 4:
                    raise ValueError
                vertices.append(list(map(float, vertex[1:])))
            if next(rows)[0].lower() != "endloop" or next(rows)[0].lower() != "endfacet":
                raise ValueError
            cells.append(vertices)
            if len(cells) > MAX_TRIANGLES:
                raise ValueError
    except (StopIteration, ValueError) as exc:
        raise ValueError("Expected one complete ASCII STL mesh") from exc


def read(path, unit, closed=True):
    scale = factor(unit)
    blob = input_path(path).read_bytes()
    count = struct.unpack_from("<I", blob, 80)[0] if len(blob) >= 84 else -1
    warnings = ["STL has no unit declaration. Coordinates interpreted as " + unit + "."]
    if 0 < count <= MAX_TRIANGLES and len(blob) == 84 + 50 * count:
        facets = np.frombuffer(blob, offset=84, dtype=_FACET)
        xyz = facets["points"].astype(float)
        if facets["attribute"].any():
            warnings.append("STL facet attributes and colors omitted.")
    elif blob.lstrip()[:5].lower() == b"solid":
        xyz = np.asarray(_ascii(blob), dtype=float)
    else:
        raise ValueError("Invalid, truncated or oversized STL file")
    data = indexed(xyz * scale)
    result = check(data, closed)
    return data, dict(format="STL", units=unit, warnings=warnings, **result)


def write(path, data, unit, closed=True):
    from .facets import validate

    scale = factor(unit)
    points, cells = validate(*data)
    source = check((points, cells), closed)
    facets = np.zeros(len(cells), dtype=_FACET)
    facets["points"] = points[cells] / scale
    a, b, c = facets["points"].astype(float).transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
    lengths = np.linalg.norm(normals, axis=1)
    if (lengths == 0).any() or not np.isfinite(lengths).all():
        raise ValueError("STL precision collapses triangles at these coordinates")
    facets["normal"] = normals / lengths[:, None]
    with staging(path, ".stl") as stage:
        with stage.open("wb") as file:
            file.write(b"Ascend NX triangle mesh".ljust(80))
            file.write(struct.pack("<I", len(cells)))
            file.write(facets.tobytes())
        (p, t), report = read(stage, unit, closed)
        if source["boundary_edges"] != report["boundary_edges"] or not np.allclose(
            points[cells], p[t], atol=1e-7, rtol=1e-7
        ):
            raise ValueError("STL verification failed for triangle coordinates or edges")
    return report
