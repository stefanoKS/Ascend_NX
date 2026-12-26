"""One directed Law Extension base on a single exact curve or body.

The feature owns the source ID. Each collection stores a geometric seed and
the rule that grew it. Subshape numbers below exist only during evaluation.
"""

from dataclasses import dataclass
from math import isfinite

from FreeCAD import Vector

from core.geometry_datums import face_by_token, face_token
from core.selection_rules import resolve
from modeling.curve.path_selection import DEFAULT_TANGENT_ANGLE, ordered_picks, tangent_limit
from modeling.curves import chain, endpoint
from modeling.extents.limits_edges import edge_names, section_token
from modeling.picks import boundaries, side_token
from modeling.sections import TOL


RULES = ("Single", "Tangent", "Connected", "Feature", "Chain", "Loop", "Perimeter")


def name_of(shape, edge):
    return next((f"Edge{i}" for i, item in enumerate(shape.Edges, 1) if item.isSame(edge)), "")


def _witness(shape, name):
    resolve(shape, "Single", name)
    return side_token(shape, name) or section_token(shape, name)


def _name(shape, token):
    if token in ("U min", "U max", "V min", "V max"):
        edge, = boundaries(shape, [[token]], None)
        return name_of(shape, edge)
    return next(edge_names(shape, [token]))


def _heading(edge):
    delta = edge.lastVertex(True).Point - edge.firstVertex(True).Point
    return delta.normalize() if delta.Length > TOL else endpoint(edge)[1]


def collection(shape, rule, seed, *, end="", face="", reverse=False,
               tangent_angle=DEFAULT_TANGENT_ANGLE, boundary_only=False):
    """Capture the picked side and traversal, independently of ruling direction."""
    if rule == "Perimeter":
        face = seed
        seed = resolve(shape, rule, face).edges[0]
    row = {"rule": rule, "seed": _witness(shape, seed)}
    direction = _heading(shape.getElement(seed))
    row["heading"] = list(-direction if reverse else direction)
    if face:
        row["face"] = face_token(shape, face)
    if rule == "Chain":
        row["end"] = _witness(shape, end)
    if rule == "Tangent":
        row["angle_deg"] = tangent_angle
    if rule in ("Connected", "Tangent") and boundary_only:
        row["boundary_only"] = True
    return row


def _resolve(shape, row):
    if not isinstance(row, dict) or row.get("rule") not in RULES:
        raise ValueError("Choose a supported base curve rule")
    rule = row["rule"]
    required = {"rule", "seed", "heading"}
    if rule == "Chain":
        required.add("end")
    if rule == "Tangent":
        required.add("angle_deg")
    if rule == "Perimeter" or rule in ("Single", "Chain", "Loop") and "face" in row:
        required.add("face")
    if rule in ("Connected", "Tangent") and "boundary_only" in row:
        required.add("boundary_only")
    if (set(row) != required or not all(isinstance(row[key], str) and row[key]
                                        for key in ("seed", "face", "end") if key in row)):
        raise ValueError("Invalid base curve selection. Reselect its edges")
    heading = row["heading"]
    if (not isinstance(heading, (list, tuple)) or len(heading) != 3
            or any(type(x) not in (int, float) or not isfinite(x) for x in heading)
            or abs(Vector(*heading).Length - 1) > 1e-8):
        raise ValueError("Invalid base curve direction")
    angle = row.get("angle_deg", DEFAULT_TANGENT_ANGLE)
    tangent_limit(angle)
    seed = _name(shape, row["seed"])
    scope = face_by_token(shape, row["face"]) if "face" in row else shape

    def local(name):
        edge = shape.getElement(name)
        key = name_of(scope, edge) if scope is not shape else name
        if not key:
            raise ValueError("Pick an edge on the selected face")
        return key

    first = local(seed)
    sense = _heading(scope.getElement(first)).dot(Vector(*heading))
    if abs(sense) < 1e-8:
        raise ValueError("Ambiguous base curve direction. Reselect its seed")
    if rule == "Single":
        edge = scope.getElement(first)
        return seed, [(seed, edge.reversed() if sense < 0 else edge)]

    expected = None
    if rule == "Perimeter":
        expected = resolve(scope, rule, "Face1").edges
    elif rule == "Loop" and scope.Faces:
        expected = resolve(scope, rule, first).edges
    elif rule == "Feature":
        expected = resolve(scope, rule, first).edges
    last = "base:" + local(_name(shape, row["end"])) if "end" in row else ""
    path = ordered_picks({"base": scope}, "base:" + first,
                         rule if rule in ("Chain", "Tangent") else "Connected",
                         end=last, reverse=sense < 0, tangent_angle=angle,
                         boundary_only=row.get("boundary_only", False))
    pairs = []
    for key, backwards in path:
        name = key.partition(":")[2] or "Edge1"
        edge = scope.getElement(name)
        pairs.append((name_of(shape, edge) if scope is not shape else name,
                      edge.reversed() if backwards else edge))
    if expected is not None and {local(key) for key, _ in pairs} != set(expected):
        raise ValueError("Choose one connected boundary without holes or branches")
    if rule in ("Perimeter", "Loop") and not _touch(pairs[-1], pairs[0]):
        raise ValueError("Choose one closed edge loop")
    return seed, pairs


def _touch(a, b, *, reverse_a=False, reverse_b=False):
    start = a[1].firstVertex if reverse_a else a[1].lastVertex
    finish = b[1].lastVertex if reverse_b else b[1].firstVertex
    return (start(True).Point - finish(True).Point).Length <= TOL


def _opposite(pairs):
    return [(name, edge.reversed()) for name, edge in reversed(pairs)]


@dataclass(frozen=True)
class BasePath:
    names: tuple
    edges: tuple
    seeds: tuple
    groups: tuple


def resolve_base(shape, collections):
    """Join picks at either end, preserving the direction of the first pick."""
    if not isinstance(collections, (list, tuple)) or not 1 <= len(collections) <= 512:
        raise ValueError("Select a base curve or connected edges")
    selected, path, seeds, groups = set(), [], [], []
    for row in collections:
        seed, pairs = _resolve(shape, row)
        names = tuple(name for name, _ in pairs)
        if selected.intersection(names):
            raise ValueError("Already selected. Remove the overlapping pick first")
        if len(path) + len(pairs) > 512:
            raise ValueError("Choose at most 512 base edges")
        if path and (_touch(path[-1], path[0]) or _touch(pairs[-1], pairs[0])):
            raise ValueError("A closed base cannot grow. Remove an edge or clear the base")
        if not path or _touch(path[-1], pairs[0]):
            path.extend(pairs)
        elif _touch(path[-1], pairs[-1], reverse_b=True):
            path.extend(_opposite(pairs))
        elif _touch(pairs[-1], path[0]):
            path[:0] = pairs
        elif _touch(pairs[0], path[0], reverse_a=True):
            path[:0] = _opposite(pairs)
        else:
            raise ValueError("Choose an edge connected to an end of the base curve")
        selected.update(names)
        seeds.append(seed)
        groups.append(names)
    names, edges = zip(*path)
    if len(edges) > 1:
        chain(edges)
    return BasePath(names, edges, tuple(seeds), tuple(groups))
