"""Replay a section edge rule from persistent seeds on one current source."""

import json
from math import isfinite

import Part
from FreeCAD import Vector

from core.geometry_datums import edge_by_token, edge_token
from core.selection_rules import resolve


GROW = ("Tangent", "Connected")
SIDE = "rectangle-side/1:"


def _rectangle(shape):
    """Four unique outward directions on one exact planar rectangular wire."""
    if shape.Faces or len(shape.Edges) != 4 or len(shape.Wires) != 1:
        return ()
    wire = shape.Wires[0]
    edges = wire.OrderedEdges
    if not wire.isClosed() or len(edges) != 4 or not all(
            isinstance(edge.Curve, Part.Line) and edge.Length > 1e-7 for edge in edges):
        return ()
    tangents = [e.tangentAt(e.FirstParameter) for e in edges]
    if (any(abs(t.dot(tangents[i - 1])) > 1e-9 for i, t in enumerate(tangents))
            or any(tangents[i].cross(tangents[i + 2]).Length > 1e-9 for i in (0, 1))):
        return ()
    center = sum((edge.firstVertex(True).Point for edge in edges), Vector()) / 4
    return tuple((edge, (edge.CenterOfMass - center).normalize()) for edge in edges)


def section_token(shape, name):
    """Use a moving side when unique. Otherwise retain an exact geometric witness."""
    target = shape.getElement(name)
    for edge, normal in _rectangle(shape):
        if edge.isSame(target):
            return SIDE + json.dumps(tuple(normal), separators=(",", ":"))
    try:
        return edge_token(shape, name, follow_rim=True)
    except ValueError:
        # An interior crossing can invalidate the usual midpoint probe. Accept
        # another witness only if the current B-rep resolves it uniquely.
        for ratio in (1 / 3, 2 / 3, 0.25, 0.75):
            from sketching.references import local_witness

            witness = local_witness(shape, target, ratio)
            token = json.dumps(witness, separators=(",", ":"))
            try:
                if edge_by_token(shape, token).isSame(target):
                    return token
            except ValueError:
                continue
        raise


def _edge(shape, key):
    if not isinstance(key, str) or not key.startswith(SIDE):
        return edge_by_token(shape, key)
    direction = json.loads(key[len(SIDE):])
    if (not isinstance(direction, list) or len(direction) != 3
            or not all(type(x) in (float, int) and isfinite(x) for x in direction)):
        raise ValueError("Invalid rectangle side")
    hits = [edge for edge, n in _rectangle(shape) if (n - Vector(*direction)).Length <= 1e-8]
    if len(hits) != 1:
        raise ValueError("The rectangular profile changed. Reselect its side")
    return hits[0]


def edge_names(shape, keys):
    edges = shape.Edges
    for key in keys:
        edge = _edge(shape, key)
        name = next((f"Edge{i}" for i, e in enumerate(edges, 1) if e.isSame(edge)), None)
        if not name:
            raise ValueError("Reselect the unresolved section edge")
        yield name


def expand(shape, rule, seeds, angle=None):
    """Independent seeds can belong to different islands on the same source."""
    if rule not in GROW:
        raise ValueError("Choose Connected or Tangent for section edge growth")
    found = {}
    for name in seeds:
        if name not in found:
            found.update(dict.fromkeys(resolve(shape, rule, name, angle_rad=angle).edges))
        if len(found) > 512:
            raise ValueError("Limit the section to 512 edges")
    return tuple(found)


def grown_edges(shape, args, q):
    seeds = tuple(edge_names(shape, args["section_keys"]))
    if len(set(seeds)) != len(seeds):
        raise ValueError("An edge occurs twice in the section")
    angle = None
    if args["section_rule"] == "Tangent":
        if q is None:
            raise ValueError("Provide the section's angle units")
        angle = q.read(args.get("angle", "0.5 deg"), "angle")
    return [shape.getElement(name) for name in expand(shape, args["section_rule"], seeds, angle)]
