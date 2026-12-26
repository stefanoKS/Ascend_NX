"""Expose unconnected external STEP paths without inventing missing geometry."""

from collections import defaultdict
import itertools
from math import dist, floor

import Part

from core.cad_values import point

# Strictly a grouping tolerance. The OCCT edges and their coordinates are immutable.
_TOL = 1e-7
_NEIGHBORS = tuple(itertools.product((-1, 0, 1), repeat=3))


def chains(edges):
    """Group by endpoint incidence. Never guess a path through a branch."""
    cells = defaultdict(list)
    points = []
    incidence = defaultdict(list)
    attached = defaultdict(list)
    for i, edge in enumerate(edges):
        terminals = edge.Vertexes
        if len(terminals) != 2 or edge.isClosed():
            continue
        for vertex in terminals:
            xyz = tuple(point(vertex))
            x, y, z = cell = tuple(floor(v / _TOL) for v in xyz)
            nearby = [
                p
                for a, b, c in _NEIGHBORS
                for p in cells.get((x + a, y + b, z + c), ())
                if dist(points[p], xyz) <= _TOL
            ]
            if len(nearby) > 1:
                # Multiple close endpoints make the whole set ambiguous.
                return [[e] for e in edges]
            if not nearby:
                p = len(points)
                points.append(xyz)
                cells[cell].append(p)
            else:
                p = nearby[0]
            attached[i].append(p)
            incidence[p].append(i)
    groups = []
    seen = set()
    for start in range(len(edges)):
        if start in seen:
            continue
        pending = [start]
        indexes = []
        while pending:
            i = pending.pop()
            if i in seen:
                continue
            seen.add(i)
            indexes.append(i)
            for v in attached[i]:
                connected = incidence[v]
                if len(connected) == 2:
                    pending.extend(connected)
        groups.append([edges[i] for i in sorted(indexes)])
    return groups


def separate(products, warnings):
    """An external system may collect a complete part's curves into a single set."""
    changed = False
    for product in products.values():
        bodies = []
        for row in product["bodies"]:
            s = row["shape"]
            if s.Faces or s.ShapeType != "Compound" or len(s.Edges) < 2:
                bodies.append(row)
                continue
            groups = chains(s.Edges)
            if len(groups) == 1:
                bodies.append(row)
                continue
            changed = True
            title = (
                row["name"]
                if row["name"].strip().casefold() not in ("none", "unnamed")
                else product["name"]
            )
            for i, items in enumerate(groups, 1):
                name = title[:78] + " · Curve " + str(i)
                shape = items[0] if len(items) == 1 else Part.makeCompound(items)
                bodies.append({**row, "name": name, "shape": shape})
        product["bodies"] = bodies
    if changed:
        warnings.append(
            "Separated loose model curves into paths at disconnected or branched endpoints. Original curve grouping is unknown."
        )
