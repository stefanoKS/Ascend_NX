"""Dimension-checked dependency resolution for datum features and their display."""

from dataclasses import dataclass

from . import grid
from .constructions import rotate_frame
from .frames import ABS, SUBTYPES, Frame, children, mul, triple
from .geometry import angle, construct, distance, position_wcs, translated
from .options import CHOICES, FIELDS, MODES, TITLES, WCS_MODES, captures, fields, key
from .units import Quantities

__all__ = ["FIELDS", "MODES", "TITLES", "fields", "key", "reference_type", "evaluate", "work_frame"]


def reference_type(nodes, ref):
    uid, sep, subref = ref.partition(".")
    kind = "csys" if uid == "ABS" else nodes.get(uid, {}).get("kind")
    if not sep:
        return kind
    return SUBTYPES.get(subref) if kind == "csys" else None


@dataclass
class Evaluation:
    frames: dict
    parents: dict
    patches: dict
    quantities: Quantities
    extents: dict
    centers: dict
    grids: dict
    motion_axes: dict


def read_field(field, value, q, getref):
    dtype, _, label = FIELDS[field]
    try:
        if dtype in MODES:
            return getref(value, dtype)
        if dtype == "vector" and isinstance(value, str):
            return getref(value, "axis").z
        if dtype in ("xyz", "angles", "vector", "coeff"):
            dim = {"xyz": "length", "angles": "angle"}.get(dtype)
            if not isinstance(value, (list, tuple)) or len(value) != 3:
                raise ValueError("Enter three components")
            return tuple(q.read(c, dim) for c in value)
        if dtype in ("length", "angle", "scalar", "integer"):
            return q.read(value, None if dtype in ("scalar", "integer") else dtype)
        if dtype == "bool" and type(value) is not bool:
            raise ValueError("Expected a switch")
        if dtype == "choice" and value not in CHOICES[field]:
            raise ValueError("Choose a listed option")
        return value
    except ValueError as exc:
        raise ValueError(f"{label} · {exc}") from exc


def work_frame(doc, mode, inputs, view=ABS, motions=None):
    nodes = doc.nodes

    def getref(ref, kind):
        if not isinstance(ref, str) or reference_type(nodes, ref) != kind:
            raise ValueError(f"Choose a {kind}")
        return doc.ref(ref)

    fs = WCS_MODES[mode][1].split()
    values = {
        f: read_field(f, inputs.get(f, FIELDS[f][1]), doc.result.quantities, getref) for f in fs
    }
    base = position_wcs(mode, values, doc.wcs, view)
    return apply_motions(base, motions or [], doc.result.quantities, getref, [])


def apply_motions(frame, motions, q, getref, axes):
    if not isinstance(motions, list) or len(motions) > 64:
        raise ValueError("Limit each datum to 64 positioning steps")
    for i, step in enumerate(motions, 1):
        try:
            kind = step["type"]
            if kind not in ("rotate", "translate"):
                raise ValueError("Choose rotate or translate")
            ref = step["axis"]
            if ref in ("self.X", "self.Y", "self.Z"):
                axis = children(frame)[ref[-1]]
            else:
                axis = getref(ref, "axis")
            axes.append(axis)
            keyname = "angle" if kind == "rotate" else "distance"
            flip = "flip_" + keyname
            if step.keys() - {"type", "axis", keyname, flip}:
                raise ValueError("Unexpected positioning field")
            values = {
                k: read_field(k, step.get(k, FIELDS[k][1]), q, getref) for k in (keyname, flip)
            }
            if keyname not in step:
                raise ValueError("Enter an angle or distance")
            if kind == "rotate":
                frame = rotate_frame(frame, axis, angle(values))
            else:
                frame = translated(frame, mul(axis.z, distance(values)))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Position step {i} · {exc}") from exc
    return frame


def evaluate(nodes, units, parameters):
    """Resolve forward and backward references without touching the active document."""
    q = Quantities(units, parameters)
    frames = {"ABS": ABS, **{"ABS." + k: v for k, v in children(ABS).items()}}
    parents, patches, centers, extents, grids = {}, {}, {}, {}, {}
    motion_axes = {}
    stack = set()

    def visit(uid):
        if uid in frames:
            return
        if uid in stack:
            raise ValueError(f"Circular reference to {nodes[uid]['name']}")
        stack.add(uid)
        n = nodes[uid]
        kind, mode = n["kind"], n["mode"]
        parents[uid] = []

        def getref(r, required):
            if not isinstance(r, str) or reference_type(nodes, r) != required:
                raise ValueError(f"Missing or incompatible {required} reference {r}")
            owner = r.split(".")[0]
            if owner != "ABS" and owner not in parents[uid]:
                parents[uid].append(owner)
            visit(owner)
            return frames[r]

        fs = fields(kind, mode)
        required = {"kind", "name", "mode", *(key(f) for f in fs)}
        capture = ABS
        if captures(kind, mode):
            required.add("capture")
            if len(n.get("capture", [])) != 4:
                raise ValueError("Incomplete captured placement")
            capture = Frame(*(triple(t) for t in n["capture"]))
        optional = {"motions"}
        if kind in ("csys", "plane"):
            optional.add("grid_options")
        if set(n) - optional != required:
            raise ValueError("Check input fields for " + mode)
        if not isinstance(n["name"], str) or not n["name"].strip() or len(n["name"]) > 100:
            raise ValueError("Use a name between 1 and 100 characters")
        v = {f: read_field(f, n[key(f)], q, getref) for f in fs}
        result = construct(kind, mode, v, capture)
        motion_axes[uid] = []
        result = apply_motions(result, n.get("motions", []), q, getref, motion_axes[uid])
        if v.get("reverse"):
            result = result.reversed()
        if kind in ("csys", "plane"):
            if v["grid"] < 0:
                raise ValueError("Grid spacing must be ≥ 0")
            grids[uid] = grid.validate(n.get("grid_options", {}), q)
        if kind == "csys":
            if v["scale"] <= 0:
                raise ValueError("Display scale must be positive")
            frames.update({uid + "." + k: f for k, f in children(result).items()})
            scale = v["scale"] / 1.25
            for axis in "XYZ":
                extents[uid + "." + axis] = (0, 38 * scale)
            for sub in ("XY", "YZ", "ZX"):
                spacing = v["grid"] if sub in grids[uid]["planes"] else 0
                patches[uid + "." + sub] = (46 * scale, 46 * scale, spacing)
        elif kind == "axis":
            if min(v["start"], v["extent"]) < 0 or v["start"] + v["extent"] <= 0:
                raise ValueError("Axis lengths must be nonnegative with positive total length")
            extents[uid] = (-v["start"], v["extent"])
        elif kind == "plane":
            if min(v["width"], v["height"]) <= 0:
                raise ValueError("Width and height must be positive")
            patches[uid] = v["width"], v["height"], v["grid"]
            centers[uid] = v["center_x"], v["center_y"]
        frames[uid] = result
        stack.remove(uid)

    for uid, node in nodes.items():
        try:
            visit(uid)
        except (ValueError, RecursionError, OverflowError) as exc:
            raise ValueError(f"{node['name']} · {exc}") from exc
    return Evaluation(frames, parents, patches, q, extents, centers, grids, motion_axes)
