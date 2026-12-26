"""Exact section limits on an ordered path. Only B-rep contacts can stop a walk."""

from collections import defaultdict
from math import isfinite
from typing import NamedTuple

import Part

from core.curve_station import _point_parameter, length_to
from modeling.curves import _piece
from modeling.sections import TOL


def _station(edge, point, project=False):
    t = _point_parameter(edge, tuple(point), project)
    length = length_to(edge, t)
    return edge.Length - length if edge.Orientation == "Reversed" else length


def fraction(edge, point):
    """Store a position inside the picked span, independent of the current units."""
    try:
        xyz = tuple(point)
        if len(xyz) != 3 or not all(type(x) in (float, int) and isfinite(x) for x in xyz):
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValueError("Pick a position between the intersections") from exc
    return max(0.0, min(1.0, _station(edge, xyz, True) / edge.Length))


def _overlap(a, b):
    return all(left <= right + TOL for left, right in (
        (a.XMin, b.XMax), (a.YMin, b.YMax), (a.ZMin, b.ZMax),
        (b.XMin, a.XMax), (b.YMin, a.YMax), (b.ZMin, a.ZMax),
    ))


class Boundary(NamedTuple):
    """One of possibly several contacts with the same cutting edge."""
    source: str
    edge: str
    crossing: int
    count: int


class Intersections:
    """Cut each side at the nearest real crossing, never at a screen projection."""

    def __init__(self, shapes, scope, position):
        self.position = position
        self.limits = {}
        # Transient owner and edge pairs. The saved selection uses support
        # tokens, never these edge numbers, to identify the stopping curves.
        self.boundaries = [set(), set()]
        self.hits = {}
        self.candidates = []
        self.closed = None
        for owner in scope:
            shape = shapes[owner]
            for index, edge in enumerate(shape.Edges, 1):
                if not edge.Degenerated and edge.Length > TOL:
                    self.candidates.append(((owner, f"Edge{index}"), edge, edge.BoundBox))

    def _contacts(self, edge):
        box = edge.BoundBox
        points = defaultdict(list)
        tips = defaultdict(list)
        for ref, other, bounds in self.candidates:
            if not _overlap(box, bounds) or edge.isSame(other):
                continue
            hit = edge.section(other)
            if hit.Edges:
                raise ValueError("Overlapping edges cannot define an intersection stop")
            for vertex in hit.Vertexes:
                s = _station(edge, vertex.Point)
                if TOL < s < edge.Length - TOL:
                    points[ref].append(s)
                    continue
                # A joint between exactly two endpoints is not a crossing.
                at_tip = not other.isClosed() and any(
                    (v.Point - vertex.Point).Length <= TOL for v in other.Vertexes
                )
                tips[int(s > edge.Length / 2)].append((ref, at_tip))
        for side, paths in tips.items():
            if edge.isClosed() or len(paths) > 1 or any(not joint for _, joint in paths):
                for ref, _ in paths:
                    points[ref].append(side * edge.Length)
        # Rank the contacts before copying a closed curve around its seam.
        # A shifted spline can offer a different span of exactly the same length.
        return sorted((s, Boundary(*ref, rank, len(values)))
                      for ref, values in points.items()
                      for rank, s in enumerate(sorted(values)))

    def start(self, graph, seed):
        self.seed = seed
        edge = graph.edges[seed]
        self.station = self.position * edge.Length
        contacts = self.hits[seed] = self._contacts(edge)
        if any(abs(s - self.station) <= TOL for s, _ in contacts):
            raise ValueError("Pick a span between intersections, away from a boundary")
        if not edge.isClosed() or not contacts:
            return
        # A full circle or periodic spline has no physical cut at the parameter seam.
        period = edge.Length
        around = sorted((s + delta, ref) for s, ref in contacts
                        for delta in (-period, 0, period))
        if any(abs(s - self.station) <= TOL for s, _ in around):
            raise ValueError("Pick a span between intersections, away from a boundary")
        start = max(s for s, _ in around if s < self.station)
        finish = min(s for s, _ in around if s > self.station)
        if finish - start >= period - TOL:
            raise ValueError("A closed curve needs two distinct intersection stops")
        for side, stop in enumerate((start, finish)):
            self.boundaries[side].update(ref for s, ref in around if abs(s - stop) <= TOL)
        if start < 0:
            start, finish = start + period, finish + period
        self.closed = (start, finish)

    def blocks(self, key, side, choices, graph, departure):
        edge = graph.edges[key]
        if key not in self.hits:
            self.hits[key] = self._contacts(edge)
        contacts = self.hits[key]
        if not contacts:
            return False
        origin = self.station if key == self.seed else (0 if side else edge.Length)
        eligible = [s for s, _ in contacts if (s > origin + TOL if side else s < origin - TOL)]
        if not eligible:
            return False
        stop = min(eligible) if side else max(eligible)
        if graph.follow_fillet and abs(stop - side * edge.Length) <= TOL:
            arcs = [k for k, entry in choices
                    if (isinstance(edge.Curve, Part.Circle)
                        or isinstance(graph.edges[k].Curve, Part.Circle))
                    and graph.smooth(key, side, k, entry)]
            if len(arcs) > 1:
                raise ValueError("Multiple tangent fillets meet this intersection")
            if arcs:
                return False
        self.boundaries[departure].update(ref for s, ref in contacts if abs(s - stop) <= TOL)
        self.limits[key, side] = stop
        return True

    def check_return(self, key):
        # The far side of a cut edge cannot also be represented by its first trim.
        # Never discard the short return portion of an interrupted closed path.
        if (key, 0) in self.limits or (key, 1) in self.limits:
            raise ValueError("This span uses both ends of a cut edge. Pick between the cuts or trim first")

    def trim(self, key, edge):
        if self.closed:
            a, b = self.closed
            if b > edge.Length + TOL:
                return [_piece(edge, a, edge.Length), _piece(edge, 0, b - edge.Length)]
            return [_piece(edge, a, min(b, edge.Length))]
        start = self.limits.get((key, 0), 0.0)
        end = self.limits.get((key, 1), edge.Length)
        if end - start <= TOL:
            raise ValueError("These intersections leave no usable curve")
        return [_piece(edge, start, end)]
