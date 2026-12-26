"""Turn exact, ordered curve picks into a single path without resolving forks by chance."""

from collections import defaultdict
from itertools import product
from math import acos, degrees, floor, radians

import Part

from core.selection_rules import resolve
from modeling.curves import endpoint, wire
from modeling.sections import TOL


DEFAULT_TANGENT_ANGLE = degrees(acos(1 - 1e-8))


def tangent_limit(degrees_value):
    """Use the same inclusive angle range as the shared edge resolver."""
    if type(degrees_value) not in (int, float) or not 0 <= degrees_value <= 90:
        raise ValueError("Choose a tangent tolerance between 0 and 90 degrees")
    return radians(degrees_value)


def _cell(point):
    return tuple(floor(x / TOL) for x in point)


class _Path:
    """Equality of B-rep vertices on a body, coincidence for independent curves."""

    def __init__(self, topology, tangent, limit, follow_fillet, stops=None):
        self.topology = topology
        self.tangent = tangent
        self.limit = limit
        self.follow_fillet = follow_fillet
        self.stops = stops
        self.edges = {}
        self.ends = {}
        self.index = defaultdict(list)

    def add(self, key, edge):
        if edge.Length <= TOL:
            return
        self.edges[key] = edge
        for side, vertex in enumerate((edge.firstVertex(True), edge.lastVertex(True))):
            self.ends[key, side] = vertex
            bucket = vertex.hashCode() if self.topology else _cell(vertex.Point)
            self.index[bucket].append((key, side))

    def smooth(self, key, side, item, entry):
        incoming = endpoint(self.edges[key], side)[1] * (1 if side else -1)
        outgoing = endpoint(self.edges[item], entry)[1] * (-1 if entry else 1)
        return incoming.getAngle(outgoing) <= self.limit + 1e-12

    def neighbors(self, key, side):
        vertex = self.ends[key, side]
        if self.topology:
            buckets = (vertex.hashCode(),)
        else:
            # A coincident point may be on the other side of a grid boundary.
            buckets = product(*(range(n - 1, n + 2) for n in _cell(vertex.Point)))
        for bucket in buckets:
            for item, entry in self.index.get(bucket, ()):
                if item == key:
                    continue
                other = self.ends[item, entry]
                if self.topology:
                    if not vertex.isSame(other):
                        continue
                elif (vertex.Point - other.Point).Length > TOL:
                    continue
                if self.tangent and not self.smooth(key, side, item, entry):
                    continue
                yield item, entry

    def walk(self, seed, side, used, end=None):
        path = []
        departure = side
        key = seed
        while key != end and not self.edges[key].isClosed():
            choices = list(self.neighbors(key, side))
            if self.stops and self.stops.blocks(key, side, choices, self, departure):
                break
            if len(choices) > 1 and self.follow_fillet:
                # A preference cannot disambiguate two tangential fillets.
                leaving = isinstance(self.edges[key].Curve, Part.Circle)
                choices = [(item, entry) for item, entry in choices
                           if (leaving or isinstance(self.edges[item].Curve, Part.Circle))
                           and self.smooth(key, side, item, entry)]
                if len(choices) != 1:
                    raise ValueError("Branch in the path. Choose a unique tangent arc or individual curves")
            if len(choices) > 1:
                # The end pick can resolve one direct fork in a Chain Between.
                choices = [p for p in choices if p[0] == end]
                if len(choices) != 1:
                    raise ValueError("Branch in the path. Select a shorter chain or individual curves")
            if not choices or choices[0][0] in used:
                if choices and self.stops:
                    self.stops.check_return(choices[0][0])
                break
            key, entry = choices[0]
            path.append((key, bool(entry)))
            used.add(key)
            side = 1 - entry
        if end is not None and key != end:
            raise ValueError("End curve is unreachable. Reverse direction or choose another end")
        return path

    def ordered(self, seed, end, reverse):
        if seed not in self.edges or end and end not in self.edges:
            raise ValueError("Select non-degenerate curves on one support")
        if seed == end:
            raise ValueError("Select a different end curve")
        used = {seed}
        after = self.walk(seed, int(not reverse), used, end)
        before = [] if end else self.walk(seed, int(reverse), used)
        return ([(k, not rev) for k, rev in reversed(before)] + [(seed, reverse)] + after)


def _key(uid, shape, detail):
    if not shape.Faces and len(shape.Edges) == 1:
        if detail not in ("", "Edge1"):
            raise ValueError("Select the curve or its edge")
        return uid
    if not detail.startswith("Edge") or not detail[4:].isdecimal():
        raise ValueError("Pick a single edge or choose Feature Curves")
    return uid + ":" + detail


def _boundary(shape, names, seed):
    """Filter before walking so an internal edge can never bridge two rims."""
    if shape.ancestorsOfType(shape.getElement(seed), Part.Solid):
        raise ValueError("Choose a boundary edge of a sheet body")
    allowed = []
    for name in names:
        edge = shape.getElement(name)
        if len(shape.ancestorsOfType(edge, Part.Face)) == 1:
            allowed.append(name)
    if seed not in allowed:
        raise ValueError("Choose a boundary edge of a sheet body")
    return allowed


def ordered_picks(shapes, selection, rule, *, visible=(), group=(), end="", reverse=False,
                  tangent_angle=DEFAULT_TANGENT_ANGLE, within_feature=False,
                  boundary_only=False, follow_fillet=False, stops=None):
    """Return transient (selection id, reverse) pairs for exact reference encoding.

    A free-curve chain may cross visible curve features in the Work Part.
    A sheet or solid chain stays on that exact support. A group or a face must
    resolve in full so the operation never silently discards an island or hole.
    """
    uid, _, detail = selection.partition(":")
    if uid not in shapes:
        raise ValueError("Choose a curve or edge in the Work Part")
    shape = shapes[uid]
    if any(type(flag) is not bool for flag in (within_feature, boundary_only, follow_fillet)):
        raise ValueError("Use true or false for curve selection options")
    limit = tangent_limit(tangent_angle)
    if rule != "Tangent" and tangent_angle != DEFAULT_TANGENT_ANGLE:
        raise ValueError("Angle tolerance requires Tangent Curves")
    if (within_feature or boundary_only or follow_fillet) and rule not in ("Tangent", "Connected"):
        raise ValueError("These options require Connected Curves or Tangent Curves")
    if boundary_only and not shape.Faces:
        raise ValueError("Choose a boundary edge of a sheet body")
    if rule == "Feature":
        wire(shape, "Feature")
        return [(uid, False)]
    if rule == "Single":
        return [(_key(uid, shape, detail), False)]
    if rule not in ("Connected", "Tangent", "Chain", "Group", "Face edges", "Perimeter"):
        raise ValueError("Choose a supported curve rule")
    face = rule in ("Face edges", "Perimeter")
    if face and not detail.startswith("Face"):
        raise ValueError("Choose a face to collect its boundary")
    if rule == "Chain" and not end:
        raise ValueError("Choose a start and end curve")
    if rule == "Group" and (not group or uid not in group or shape.Faces):
        raise ValueError("Pick a curve in a feature group")
    graph = _Path(bool(shape.Faces), rule == "Tangent", limit, follow_fillet, stops)
    if graph.topology:
        source_rule = rule if face else "Body edges" if boundary_only else "Feature"
        sub = resolve(shape, source_rule, (detail,)).edges
        if boundary_only:
            sub = _boundary(shape, sub, detail)
        for name in sub:
            graph.add(uid + ":" + name, shape.getElement(name))
        seed = uid + ":" + sub[0] if face else _key(uid, shape, detail)
    else:
        if face:
            raise ValueError("Pick a face on a sheet or solid")
        members = group if rule == "Group" else () if within_feature else visible
        for owner in dict.fromkeys((uid, *members)):
            candidate = shapes.get(owner)
            if candidate is None or candidate.Faces:
                continue
            edges = candidate.Edges
            for i, item in enumerate(edges, 1):
                graph.add(owner if len(edges) == 1 else f"{owner}:Edge{i}", item)
        seed = _key(uid, shape, detail)
    if end:
        owner, _, sub = end.partition(":")
        if owner not in shapes:
            raise ValueError("Select an existing end curve")
        end = _key(owner, shapes[owner], sub)
    if stops:
        stops.start(graph, seed)
    selected = graph.ordered(seed, end or None, reverse)
    if (face or rule == "Group") and len(selected) != len(graph.edges):
        raise ValueError("Multiple paths. Choose an outer loop or a connected chain")
    return selected
