"""Shared bounds and coordinate conventions for the local GLB subset."""

from dataclasses import dataclass
from pathlib import Path
import stat

import numpy as np

from core.frames import Frame

MAX_BYTES = 64 * 1024**2
MAX_JSON = 8 * 1024**2
MAX_NODES = 10000
MAX_TRIANGLES = 500000
MAX_IMPORT = 50000
MAX_EXPANDED = 5000000
MAX_COORD = 1e8
MAX_DEPTH = 55
# CAD +Z becomes glTF +Y. The determinant is +1, so winding is retained.
BASIS = np.array(((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))


@dataclass(frozen=True)
class Summary:
    nodes: int
    meshes: int
    uses: int
    triangles: int
    expanded: int
    colors: int
    skipped: int = 0


def path_for(path, writing=False):
    path = Path(path)
    if ".." in path.parts:
        raise ValueError("Choose a local GLB path without traversal")
    path = path.absolute()
    if (
        path.suffix.lower() != ".glb"
        or str(path).startswith(("\\\\", "//"))
        or ":" in str(path)[len(path.drive) :]
    ):
        raise ValueError("Choose a local .glb file")
    for location in (*reversed(path.parents), path):
        try:
            info = location.lstat()
        except FileNotFoundError:
            if location == path and writing:
                return path
            raise ValueError("Missing GLB file or folder") from None
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISREG if location == path else stat.S_ISDIR)(info.st_mode)
        ):
            raise ValueError("Choose a regular local GLB file without redirected paths")
    return path


def number(value, name, *, minimum=0, maximum=MAX_BYTES):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("Invalid " + name)
    return value


def vector(value, size, role):
    if (
        not isinstance(value, list)
        or len(value) != size
        or any(type(n) not in (int, float) or abs(n) > 1e30 for n in value)
    ):
        raise ValueError("Invalid " + role)
    data = np.array(value, dtype=float)
    if not np.isfinite(data).all():
        raise ValueError("Non-finite " + role)
    return data


def matrix(frame):
    out = np.eye(4)
    out[:3, :3] = BASIS @ np.array([frame.x, frame.y, frame.z]).T @ BASIS.T
    out[:3, 3] = BASIS @ frame.o / 1000
    return out.flatten(order="F").tolist()


def decode_frame(node):
    if "matrix" in node:
        if {"translation", "rotation", "scale"} & node.keys():
            raise ValueError("Choose a matrix or translation and rotation, not both")
        mat = vector(node["matrix"], 16, "node matrix").reshape((4, 4), order="F")
        if not np.allclose(mat[3], (0, 0, 0, 1), atol=1e-9, rtol=0):
            raise ValueError("Invalid last row in GLB transform")
        r = mat[:3, :3]
        t = mat[:3, 3]
    else:
        t = vector(node.get("translation", [0] * 3), 3, "translation")
        if not np.allclose(vector(node.get("scale", [1] * 3), 3, "scale"), 1, atol=1e-7, rtol=0):
            raise ValueError("Apply node scaling before import. Use rigid placements.")
        q = vector(node.get("rotation", [0, 0, 0, 1]), 4, "quaternion")
        length = np.linalg.norm(q)
        if abs(length - 1) > 1e-5:
            raise ValueError("Expected a unit rotation quaternion")
        x, y, z, w = q / length
        r = np.array(
            (
                (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
                (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
                (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
            )
        )
    if not np.allclose(r.T @ r, np.eye(3), atol=1e-5, rtol=0) or np.linalg.det(r) <= 0:
        raise ValueError("Use a proper rigid placement without scale, reflection or shear")
    origin = BASIS.T @ t * 1000
    if abs(origin).max() > MAX_COORD:
        raise ValueError("GLB translation exceeds the supported range")
    # Repair float32 round-off only after the orthogonality and chirality tests.
    u, _, vh = np.linalg.svd(BASIS.T @ r @ BASIS)
    return Frame(tuple(origin.tolist()), *(tuple(v.tolist()) for v in (u @ vh).T))


def srgb_to_linear(color):
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in color]


def linear_to_srgb(color):
    return [float(12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055) for v in color]
