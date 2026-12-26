"""Association for picked planar regions, in the section's local frame.

The partition owns exact shared edges. Across each oriented boundary record
which side is material and how many cells are reachable without crossing back
through the pick or its straight divider. An exterior edge has zero. This also
distinguishes successive parallel strips and nested rings of equal area.

No topology handles, dimensions or global coordinates are serialized. A
topology change in a connected partition may require a new pick. Separate
islands and unbounded extensions of the source curves do not participate.
"""

from collections import defaultdict
from math import hypot, isfinite

import Part
from FreeCAD import Vector

from core.cad_values import axis, center, point
from modeling.sections import TOL


class _Partition:
    """Transient adjacency, using OCCT identity even on a hash collision."""

    def __init__(self, profile):
        self.links = defaultdict(list)
        self.edges = defaultdict(list)
        self.lines = defaultdict(list)
        for face in profile.cells:
            for edge in face.Edges:
                bucket = self.edges[edge.hashCode()]
                for original, owners in bucket:
                    if original.isSame(edge):
                        break
                else:
                    original = edge
                    owners = set()
                    bucket.append((original, owners))
                for other in owners:
                    self.links[other].append((id(face), id(original)))
                    self.links[id(face)].append((other, id(original)))
                    if isinstance(original.Curve, Part.Line):
                        for v in original.Vertexes:
                            self.lines[v.hashCode()].append((v, original))
                owners.add(id(face))

    def _divider(self, edge):
        # A crossing splits a straight divider into several OCCT edges.
        # Blocking only one piece lets a walk go around it via the next row.
        blocked = {id(edge)}
        if isinstance(edge.Curve, Part.Line):
            direction = edge.tangentAt(edge.FirstParameter)
            ends = list(edge.Vertexes)
            while ends:
                end = ends.pop()
                for v, other in self.lines[end.hashCode()]:
                    if id(other) not in blocked and end.isSame(v) and (
                            direction.cross(other.tangentAt(other.FirstParameter)).Length <= 1e-9):
                        blocked.add(id(other))
                        ends.extend(other.Vertexes)
        return blocked

    def adjacent(self, cell, edge):
        for original, owners in self.edges[edge.hashCode()]:
            if original.isSame(edge) and id(cell) in owners and len(owners) <= 2:
                others = owners - {id(cell)}
                if not others:
                    return None, 0
                other = others.pop()
                blocked = self._divider(original)
                seen = {id(cell), other}
                pending = [other]
                while pending:
                    for neighbor, key in self.links[pending.pop()]:
                        if neighbor not in seen and key not in blocked:
                            pending.append(neighbor)
                            seen.add(neighbor)
                return other, len(seen) - 1
        raise ValueError("Choose a region with unambiguous boundary edges")


def _wire(wire, normal, plane, partition, cell):
    pieces = []
    for edge in wire.OrderedEdges:
        curve = edge.Curve
        kind = curve.TypeId
        neighbor, count = partition.adjacent(cell, edge)
        arc = None
        if isinstance(curve, Part.Circle):
            # Distinguish concave and convex circular arcs, including a
            # complete circle whose endpoints give no direction.
            forward = edge.Orientation == "Forward"
            kind += "+" if (axis(curve).dot(normal) > 0) == forward else "-"
            arc = (kind, neighbor, tuple(center(curve)), curve.Radius)
        # A periodic seam can fall within an arc after a minor dimension
        # change. Join only co-circular pieces facing the very same neighbor.
        last = edge.lastVertex(True)
        if arc and pieces and arc == pieces[-1][0]:
            pieces[-1][-1] = last
        else:
            pieces.append([arc, kind, count, edge.firstVertex(True), last])
    if len(pieces) > 1 and pieces[0][0] and pieces[0][0] == pieces[-1][0]:
        pieces[0][3] = pieces.pop()[3]
    rows = []
    for _, kind, count, first, last in pieces:
        if first.isSame(last):
            x = y = 0.0
        else:
            # The face normal and the oriented edge both reverse when OCCT
            # reverses the face. Their cross product stays on the same side.
            chord = point(last) - point(first)
            x, y, _ = plane.local_vector(tuple(normal.cross(chord)))
            size = hypot(x, y)
            if size <= TOL or not isfinite(size):
                raise ValueError("Choose a region with distinct boundary vertices")
            x, y = x / size, y / size
        rows.append([kind, count, x, y])
    if not rows:
        raise ValueError("Choose a region with a closed boundary")
    # A different first input can reverse the plane found by OCCT. Traverse
    # both the saved and the rebuilt perimeter relative to the support's +Z.
    if normal.dot(Vector(*plane.z)) < 0:
        rows.reverse()
    return rows


def capture(profile, plane, cell):
    """Return one JSON-safe guard for a confirmed Inside point click.

    Use the exact Face returned by profile.pick and the section support Frame.
    A parallel offset along its normal has no effect. Preserve each dictionary
    with its original row. Never recapture while replaying a saved selection.
    """
    if plane is None or not any(f is cell for f in profile.cells):
        raise ValueError("Pick a current region on the section plane")
    try:
        normal = cell.normalAt(0, 0)
        if normal.cross(Vector(*plane.z)).Length > TOL:
            raise ValueError("Choose a section plane parallel to the region")
        if not hasattr(profile, "_region_partition"):
            profile._region_partition = _Partition(profile)
        partition = profile._region_partition
        outer = cell.OuterWire
        return dict(version=1, outer=_wire(outer, normal, plane, partition, cell),
                    holes=[_wire(w, normal, plane, partition, cell)
                           for w in cell.Wires if not w.isSame(outer)])
    except (Part.OCCError, RuntimeError, ArithmeticError) as exc:
        raise ValueError("Cannot identify the region boundary. Pick the region again") from exc


def _matches(saved, current):
    if not isinstance(saved, list) or len(saved) != len(current):
        return False
    for row in saved:
        if not isinstance(row, list) or len(row) != 4:
            return False
        kind, count, x, y = row
        if (not isinstance(kind, str) or type(count) is not int or count < 0
                or any(type(n) not in (int, float) or not -1 <= n <= 1 for n in (x, y))
                or ((x or y) and abs(hypot(x, y) - 1) > 1e-9)):
            return False

    def same(a, b):
        if a[:2] != b[:2]:
            return False
        if not any(a[2:]) or not any(b[2:]):
            return a[2:] == b[2:]
        # Allow an oblique cutter to move. Never accept a perpendicular
        # or opposite material side as an orientation-preserving change.
        return a[2] * b[2] + a[3] * b[3] > 1e-9

    # The starting edge of a wire and the order of holes are arbitrary.
    return any(all(same(a, current[(i + shift) % len(current)]) for i, a in enumerate(saved))
               for shift in range(len(current)))


def validate(profile, plane, cell, guard):
    """Check one saved row before union. None is an explicit coordinate row."""
    if guard is None:
        return
    if (not isinstance(guard, dict) or set(guard) != {"version", "outer", "holes"}
            or type(guard["version"]) is not int or guard["version"] != 1
            or not isinstance(guard["holes"], list)):
        raise ValueError("Invalid region reference. Pick the region again")
    current = capture(profile, plane, cell)
    holes = current["holes"]
    if len(holes) == len(guard["holes"]) and _matches(guard["outer"], current["outer"]):
        for saved in guard["holes"]:
            found = next((i for i, wire in enumerate(holes) if _matches(saved, wire)), None)
            if found is None:
                break
            holes.pop(found)
        else:
            return
    raise ValueError("The region boundary or material side changed. Pick the region again")
