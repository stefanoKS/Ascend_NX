"""Resolve a picked edge using its pair of neighbouring surfaces."""

import re

from FreeCAD import Vector
import Part

from core.picks import edges as related
from core.topology import all_planes, line_frame, line_key
from direct.seeds import cylinder_kind
from modeling.picks import picked_edges
from modeling.sections import TOL

_LITERAL = re.compile(r"^\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?\s*(?:mm|cm|m|in)?\s*$", re.I)


def midpoint(edge):
    return edge.valueAt(edge.getParameterByLength(edge.Length / 2))


def describe(body, edge, planes):
    names = []
    for face in body.ancestorsOfType(edge, Part.Face):
        if isinstance(face.Surface, Part.Plane):
            key = next((key for key, _, f in planes if face.isSame(f)), None)
            if not key:
                return None
        elif isinstance(face.Surface, Part.Cylinder):
            # Radius and height may change while the bore line stays fixed.
            key = line_key(cylinder_kind(face), line_frame(face.Surface))
        else:
            return None
        names.append(key)
    if len(set(names)) != 2:
        return None
    return [edge.Curve.TypeId, *sorted(names)]


def _match(body, edge, planes):
    return describe(body, edge, planes) if not edge.Degenerated else None


def _resolve(body, rows, prior, q):
    planes = list(all_planes(body))
    existing = {}
    if not isinstance(prior, list):
        raise ValueError("Invalid edge history")
    for record in prior:
        if not isinstance(record, dict) or not isinstance(record.get("seed"), list):
            raise ValueError("Invalid edge reference")
        pair = record.get("supports")
        if (
            not isinstance(pair, list)
            or len(pair) != 3
            or not all(isinstance(k, str) for k in pair)
        ):
            raise ValueError("Invalid support names")
        existing[tuple(record["seed"])] = pair
    all_edges = body.Edges
    by_support = {}
    for e in all_edges:
        key = _match(body, e, planes)
        if key:
            by_support.setdefault(tuple(key), []).append(e)
    selected = []
    bound = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            raise ValueError("Enter the X, Y and Z coordinates of an interior point on each edge")
        known = existing.get(tuple(row))
        if known:
            matches = by_support.get(tuple(known), [])
            if len(matches) != 1:
                raise ValueError(
                    "The selected edge was split or lost one of its supports. Reselect it."
                )
            edge = matches[0]
        else:
            point = Vector(*(q.read(n, "length") for n in row))
            edge = picked_edges(body, [point])[0]
            if all(_LITERAL.fullmatch(str(n)) for n in row):
                pair = _match(body, edge, planes)
                if pair and len(by_support[tuple(pair)]) == 1:
                    known = pair
        if known:
            bound.append({"seed": list(row), "supports": known})
        if any(edge.isSame(other) for other in selected):
            raise ValueError("The same edge was selected twice")
        selected.append(edge)
    return selected, bound


def seed_names(body, rows, prior, quantities):
    """Reconstruct current pick names using the same support checks as regeneration."""
    if not rows:
        return ()
    selected, _ = _resolve(body, rows, prior, quantities)
    edges = body.Edges
    return tuple(
        "Edge" + str(next(i for i, item in enumerate(edges, 1) if item.isSame(edge)))
        for edge in selected
    )


def bind(op, args, shapes, q, record):
    """Refresh disposable positions. Retain reference names alongside the original point rows."""
    if op == "face_blend":
        return
    rows = args.get("edges", [])
    if not isinstance(rows, (list, tuple)):
        raise ValueError("Use one coordinate row per edge")
    prior = args.pop("edge_refs", [])
    if not rows:
        record.pop("edge_refs", None)
        return
    body = shapes.get(args.get("target"))
    if body is None:
        raise ValueError("Choose a target first")
    seeds, bound = _resolve(body, rows, prior, q)
    if bound:
        record["edge_refs"] = bound
    else:
        record.pop("edge_refs", None)
    rule = args.get("edge_rule", "Single")
    selected = []
    for seed in seeds:
        index = next(i for i, e in enumerate(body.Edges, 1) if e.isSame(seed))
        for edge in related(body, f"Edge{index}", rule):
            if edge.Length <= TOL or edge.Degenerated:
                raise ValueError("Choose a non-degenerate edge")
            if not any(edge.isSame(item) for item in selected):
                selected.append(edge)
    args["edges"] = [[f"{n:.16g} mm" for n in midpoint(e)] for e in selected]
