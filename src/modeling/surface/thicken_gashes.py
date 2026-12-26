"""Conservative free-edge pairing and explicit, local straight-seam closure."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from math import floor, hypot

import Part
from core.cad_values import axis, location, point
from modeling.sections import TOL
from modeling.surfaces import _sew


@dataclass(frozen=True)
class Gash:
    left: int
    right: int
    first: object
    second: object
    gap: float
    reason: str


def _ends(edge):
    return edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)


def _paired(a, b):
    first, second = _ends(a), _ends(b)
    if (first[0] - second[0]).Length > (first[0] - second[1]).Length:
        second = second[::-1]
    return tuple(zip(first, second))


def _ring(edge):
    return isinstance(edge.Curve, Part.Circle) and edge.isClosed()


def _ring_gap(a, b):
    # For full coaxial circles the separation is constant at every station,
    # independent of the arbitrary start parameter of the periodic edge.
    a, b = a.Curve, b.Curve
    z = axis(a)
    delta = location(b) - location(a)
    if z.cross(axis(b)).Length > 1e-10 or delta.cross(z).Length > TOL:
        return None
    return hypot(delta.dot(z), a.Radius - b.Radius)


def _reason(a, b, pairs):
    if not all(isinstance(f.Surface, Part.Plane) and len(f.Wires) == 1
               and all(isinstance(e.Curve, Part.Line) for e in f.Edges) for f in (a, b)):
        return "Use simple planar polygons for extended repair"
    n = a.normalAt(0, 0)
    if n.dot(b.normalAt(0, 0)) < 1 - 1e-10 or any(abs((x-y).dot(n)) > TOL for x, y in pairs):
        return "Face planes or normal directions differ"
    x, y = pairs[0]
    d = pairs[1][0] - x
    other = pairs[1][1] - y
    if (d.cross(other).Length > TOL * d.Length
            or any(abs(d.dot(u-v)) > TOL * d.Length for u, v in pairs)):
        return "The two sides must be aligned over their full lengths"
    if (x-y).Length <= TOL:
        return ""
    # The space between the two edges must be empty, with the two interiors
    # extending away from it. Overlapping sheets are not missing material.
    mid = (x + pairs[1][0]) * 0.5
    delta = y - x
    if (a.isInside(mid + delta * .5, TOL, False) or b.isInside(mid + delta * .5, TOL, False)
            or not a.isInside(mid - delta * .5, TOL, False)
            or not b.isInside(mid + delta * 1.5, TOL, False)):
        return "The faces overlap or have insufficient material beside the seam"
    return ""


def scan(faces, distance):
    """Find matching full-length straight free edges and coaxial circular rims.

    Shared edges, face seams, points, partial-edge contacts and short slivers
    are excluded. Pairing uses exact endpoints, never the viewport mesh.
    """
    if len(faces) < 2:
        return []
    occurrences = defaultdict(list)
    for i, face in enumerate(faces):
        for edge in face.Edges:
            if (edge.Length > TOL and not edge.isSeam(face)
                    and (isinstance(edge.Curve, Part.Line) or _ring(edge))):
                occurrences[hash(edge)].append((i, edge))
    # Account for rounding in subtraction at the inclusive budget boundary.
    distance += min(1e-10, distance * 1e-9)
    cells = defaultdict(list)
    result = []
    for group in occurrences.values():
        for i, edge in group:
            if sum(other.isSame(edge) for _, other in group) != 1:
                continue
            ring = _ring(edge)
            if ring:
                middle = location(edge.Curve)
            else:
                a, b = _ends(edge)
                middle = (a + b) * .5
            key = tuple(floor(c / distance) for c in middle)
            for cell in product(*(range(k - 1, k + 2) for k in key)):
                for j, other in cells.get(cell, ()):
                    if i == j or edge.isSame(other) or ring != _ring(other):
                        continue
                    if ring:
                        gap = _ring_gap(edge, other)
                        if gap is None or gap > distance:
                            continue
                        why = "Repair curved rims separately before extending the tolerance"
                    else:
                        pairs = _paired(edge, other)
                        gap = max((x-y).Length for x, y in pairs)
                        if gap > distance:
                            continue
                        why = _reason(faces[i], faces[j], pairs)
                    if min(edge.Length, other.Length) <= 2 * gap:
                        continue
                    result.append(Gash(i, j, edge, other, gap, why))
            cells[key].append((i, edge))
    return result


def _rebuild(face, changes, budget):
    ring = []
    for vertex in face.OuterWire.OrderedVertexes:
        original = point(vertex)
        hits = [to for start, to in changes if (original-start).Length <= TOL]
        if len(hits) > 1:
            raise ValueError("Adjacent gashes share a moving corner. Repair separately")
        moved = hits[0] if hits else original
        if (moved-original).Length > budget:
            raise ValueError("The edge move exceeds the repair limit")
        ring.append(moved)
    result = Part.Face(Part.makePolygon(ring + ring[:1]))
    if result.normalAt(0, 0).dot(face.normalAt(0, 0)) < 0:
        result.reverse()
    if (not result.isValid() or result.Area < face.Area - TOL
            or result.Area - face.Area > face.Length * budget + TOL):
        raise ValueError("Gash repair would damage this face")
    result.check(True)
    return result


def extended(patches, tolerance):
    """Snap unambiguous open edges to their midline on copies only.

    This optional step does not increase the tolerance of offsets, Boolean
    operations or unrelated edges. Standard healing remains a separate pass.
    """
    budget = 10 * tolerance
    faces = [f for f, _ in patches]
    pairs = scan(faces, budget)
    counts = Counter(hash(e) for g in pairs for e in (g.first, g.second))
    changes = defaultdict(list)
    moved = []
    for g in pairs:
        if g.gap <= tolerance:
            continue
        if counts[hash(g.first)] != 1 or counts[hash(g.second)] != 1:
            raise ValueError("Ambiguous gash. More than one free edge is within the repair limit")
        if g.reason:
            raise ValueError("Gash cannot be repaired. " + g.reason)
        if patches[g.left][1] != patches[g.right][1]:
            raise ValueError("Use the same offset pair on both sides of the gash")
        if g.gap >= patches[g.left][1][1] - patches[g.left][1][0]:
            raise ValueError("A gash must be narrower than the wall thickness")
        for a, b in _paired(g.first, g.second):
            for index, p in ((g.left, a), (g.right, b)):
                if any(j != index and face.distToShape(Part.Vertex(p))[0] <= TOL
                       for j, face in enumerate(faces)):
                    raise ValueError("A gash endpoint is attached to another face. Repair separately")
                changes[index].append((p, (a + b) * .5))
        moved.append(g)
    for i, vertices in changes.items():
        faces[i] = _rebuild(faces[i], vertices, budget)
    for g in moved:
        _sew([faces[g.left], faces[g.right]], tolerance=TOL)
    return [(face, pair) for face, (_, pair) in zip(faces, patches)]
