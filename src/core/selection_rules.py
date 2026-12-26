"""U2 selection contract. All positions are in Work Part coordinates, in mm.

resolve(shape, rule, seeds, *, stops=(), face=None, end=None, reverse=False,
        cross_inner=True, angle_rad=None) -> SelectionResult
    Pass the current source shape and tuples of local subnames, e.g. ("Face1",).
    result.faces and result.edges are ordered tuples of current subnames only.
    The caller owns the target, occurrence, revision and persistent references.
    Never store a display index as a persistent reference.

    "Region": one face seed, excluded stop faces. "Tangent faces" also accepts
    stops reached by smooth propagation. cross_inner=False does not cross an
    inner trim. "Adjacent only" excludes seeds, "Adjacent faces" includes them.
    "Region boundary" / "Outer edges of faces": pass the resolved face set
    as seeds. "Face edges" includes interior edges. "Perimeter": one face.
    "Loop": edge seed and optional face="FaceN" to disambiguate its wire.
    "Chain": one edge seed, optional common face and inclusive end="EdgeN".
    Travel leaves via the high parameter endpoint (low if reverse=True).
    An end on "Connected" or "Tangent" also requests a directional chain.
    "Body edges": one edge seed. "Feature" retains whole-output semantics.
    With angle_rad=None, faces use 0.5 degrees and edges keep the original
    1 - 1e-8 cosine threshold. Tolerances supplied explicitly are in radians.

region_boundary_curves(shape, point, *, tolerance=1e-7) -> Part.Face
    Pass ONE shape containing exactly the candidate planar curves and edges
    (a sketch, wire, face, or Part.makeCompound of the eligible geometry).
    point is an (x, y, z) tuple or FreeCAD.Vector ON that plane, inside the
    intended cell. Returns a disposable exact planar face with any holes.
    Use result.Wires for a section, result.Edges for highlight. Intersections
    can split edges, so results are NOT source subnames. Re-evaluate from the
    source references and point on rebuild. This is independent of selection
    of a whole face region or the edges surrounding a set of faces.

Both functions raise ValueError for invalid, unresolved or ambiguous inputs.
"""

import re
from collections import defaultdict, deque
from dataclasses import dataclass
from math import acos, isfinite, pi, radians

import Part
from FreeCAD import Vector
from modeling.sections import TOL
from .cad_values import bounds


@dataclass(frozen=True, slots=True)
class SelectionResult:
    faces: tuple[str, ...] = ()
    edges: tuple[str, ...] = ()


MATCH_FACE_RULES = ("Coaxial faces","Coplanar faces","Parallel faces","Equal radius","Same surface type")
FACE_RULES = (
    "Faces", "Adjacent faces", "Adjacent only", "Tangent faces",
    "Connected faces", "Face chain", "Region", "All faces", *MATCH_FACE_RULES,
)
FACE_EDGE_RULES = (
    "Region boundary", "Perimeter", "Face edges", "Outer edges of faces",
)
EDGE_RULES = ("Single", "Tangent", "Connected", "Feature", "Body edges", "Loop", "Chain")
_Names = tuple[str, ...] | list[str] | str


def _index(name, kind, size):
    if not isinstance(name, str) or not re.fullmatch(kind + r"[1-9][0-9]*", name):
        raise ValueError(f"Select a current {kind.lower()} on this source")
    index = int(name[len(kind):]) - 1
    if index >= size:
        raise ValueError(f"{name} no longer exists. Reselect on the current source")
    return index


def _indices(names, kind, size):
    if isinstance(names, str):
        names = (names,)
    if not isinstance(names, (list, tuple)):
        raise ValueError(f"Select a list of {kind.lower()} references")
    ids = [_index(name, kind, size) for name in names]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Choose each {kind.lower()} only once")
    return ids


def _angle(value, default):
    if value is None:
        return default
    if type(value) not in (int, float) or not 0 <= value <= pi / 2:
        raise ValueError("Choose a tangent tolerance between 0 and 90 degrees")
    return value


def neighbors(faces, inner):
    """Undirected face adjacency, retaining every shared edge for tangency."""
    table = defaultdict(list)
    groups = [{} for _ in faces]
    for i, face in enumerate(faces):
        for edge in face.Edges if inner else face.OuterWire.Edges:
            if edge.Length <= TOL:
                continue
            bucket = table[edge.hashCode()]
            for j, other in bucket:
                if j == i or not other.isSame(edge):
                    continue
                groups[i].setdefault(j, []).append(edge)
                groups[j].setdefault(i, []).append(other)
            bucket.append((i, edge))
    return groups


def tangent(left, right, edges, limit):
    """Keep the extraction model's five normal checks on each exact join."""
    for edge in edges:
        a, b = edge.ParameterRange
        for t in (0.03, 0.25, 0.5, 0.75, 0.97):
            p = edge.valueAt(a + (b - a) * t)
            n = left.normalAt(*left.Surface.parameter(p))
            m = right.normalAt(*right.Surface.parameter(p))
            if min(n.Length, m.Length) < TOL or n.getAngle(m) > limit + 1e-8:
                return False
    return True


def _match_faces(faces,rule,seeds):
    """Analytic support tests on the exact body. No mesh normals or face-order keys."""
    from .cad_values import axis,center,center_of_mass
    surfaces = [f.Surface for f in faces]
    selected = set()
    for i in seeds:
        base = surfaces[i]
        if rule=="Same surface type":
            selected.update(j for j,s in enumerate(surfaces) if type(s) is type(base))
        elif rule=="Equal radius":
            if not isinstance(base,(Part.Cylinder,Part.Sphere)):
                raise ValueError("Choose a cylindrical or spherical face for Equal Radius")
            selected.update(j for j,s in enumerate(surfaces)
                            if type(s) is type(base) and abs(s.Radius-base.Radius)<=TOL)
        elif rule=="Coaxial faces":
            allowed = (Part.Cylinder,Part.Cone,Part.Toroid)
            if not isinstance(base,allowed):
                raise ValueError("Choose a cylindrical, conical or toroidal face for Coaxial Faces")
            n,p = axis(base),center(base)
            for j,s in enumerate(surfaces):
                if (isinstance(s,allowed) and n.cross(axis(s)).Length<1e-8
                        and n.cross(center(s)-p).Length<=TOL):
                    selected.add(j)
        else:
            if not isinstance(base,Part.Plane):
                raise ValueError("Select a planar face")
            n,p = faces[i].normalAt(0,0),center_of_mass(faces[i])
            for j,s in enumerate(surfaces):
                if isinstance(s,Part.Plane) and n.cross(faces[j].normalAt(0,0)).Length<1e-8:
                    if rule=="Parallel faces" or abs(n.dot(center_of_mass(faces[j])-p))<=TOL:
                        selected.add(j)
    return sorted(selected)


def face_indices(faces, rule, seeds, stops, cross_inner, angle_rad):
    """Shared zero-based resolver for persisted extraction tokens and live picks."""
    if rule not in FACE_RULES:
        raise ValueError("Choose a supported face rule")
    if not faces:
        raise ValueError("The selected source has no faces")
    if rule == "All faces":
        if seeds or stops:
            raise ValueError("Clear the face selection to extract all faces")
        return list(range(len(faces)))
    if not seeds:
        raise ValueError("Select a source face")
    if stops and rule not in ("Region", "Tangent faces"):
        raise ValueError("Boundary faces require a region or tangent faces")
    if rule == "Faces":
        return seeds
    if rule in MATCH_FACE_RULES:
        return _match_faces(faces,rule,seeds)
    stop = set(stops)
    if (rule == "Region" and not stops) or (
        stops and (len(seeds) != 1 or stop.intersection(seeds))
    ):
        raise ValueError("A region needs one seed and separate boundary faces")
    graph = neighbors(faces, cross_inner)
    if rule == "Face chain":
        if len(seeds) < 2 or any(b not in graph[a] for a, b in zip(seeds, seeds[1:])):
            raise ValueError("Pick an ordered chain of at least two faces sharing edges")
        return seeds
    limit = _angle(angle_rad, radians(0.5))
    reached = set()
    initial = seeds[:1] if rule == "Connected faces" else seeds
    queue = deque(initial)
    selected = dict.fromkeys(initial)
    while queue:
        root = queue.popleft()
        for node, edges in graph[root].items():
            if node in selected:
                continue
            if rule == "Tangent faces" and not tangent(
                faces[root], faces[node], edges, limit
            ):
                continue
            if node in stop:
                reached.add(node)
                continue
            selected[node] = None
            if rule not in ("Adjacent faces", "Adjacent only"):
                queue.append(node)
    if reached != stop and rule == "Tangent faces":
        raise ValueError("Every boundary face must be reachable across a tangent join")
    if reached != stop:
        raise ValueError("Every boundary face must touch the selected region")
    if rule == "Connected faces" and any(i not in selected for i in seeds):
        raise ValueError("Choose seed faces on one connected component")
    if rule == "Adjacent only":
        for seed in seeds:
            del selected[seed]
        if not selected:
            raise ValueError("No adjacent faces share an eligible edge with the selection")
    return list(selected)


class _Edges:
    """A short-lived index of the original B-rep. Hash collisions use isSame."""

    def __init__(self, shape):
        self.shape = shape
        self.items = shape.Edges
        self.by_hash = defaultdict(list)
        for i, edge in enumerate(self.items):
            self.by_hash[edge.hashCode()].append(i)
        self.usable = {
            i for i, e in enumerate(self.items) if not e.Degenerated and e.Length > TOL
        }
        for f in shape.Faces:
            for e in f.Edges:
                if e.isSeam(f):
                    self.usable.discard(self.index(e))

    def index(self, edge):
        for i in self.by_hash[edge.hashCode()]:
            if edge.isSame(self.items[i]):
                return i
        raise ValueError("Edge no longer belongs to this source")

    def on(self, owner):
        return [self.index(e) for e in owner.Edges]

    def body(self, seed):
        for kind in (Part.Solid, Part.Shell, Part.Face):
            owners = self.shape.ancestorsOfType(self.items[seed], kind)
            if len(owners) > 1:
                raise ValueError("Choose an edge on just one body")
            if owners:
                return [i for i in self.on(owners[0]) if i in self.usable]
        raise ValueError("Choose an edge on a solid or sheet body")

    def wire(self, wire):
        ids = [self.index(e) for e in wire.OrderedEdges]
        if (
            not wire.isClosed() or not wire.isValid() or not ids
            or len(ids) != len(wire.Edges) or len(set(ids)) != len(ids)
            or not self.usable.issuperset(ids)
        ):
            raise ValueError("Choose a closed loop without seams or degenerate edges")
        return ids

    def loop(self, seed, face, reverse):
        owner = face if face is not None else self.shape
        wires = [w for w in owner.Wires if seed in self.on(w)]
        if not wires and self.items[seed].isClosed() and face is None:
            return [seed]
        if len(wires) != 1:
            raise ValueError("Choose one supporting face to identify the edge loop")
        ids = self.wire(wires[0])
        if reverse:
            ids.reverse()
        first = ids.index(seed)
        return ids[first:] + ids[:first]

    def from_faces(self, faces, rule):
        if not faces:
            raise ValueError("Select one or more faces to collect edges")
        if rule == "Perimeter":
            if len(faces) != 1:
                raise ValueError("Choose one face for its outer perimeter")
            return self.wire(faces[0].OuterWire)
        counts = defaultdict(int)
        for f in faces:
            for i in self.on(f):
                if i in self.usable:
                    counts[i] += 1
        if rule == "Face edges":
            return list(counts)
        return [i for i, count in counts.items() if count == 1]


class _Walk:
    """Use shared vertices, never distances between coincident but separate bodies."""

    def __init__(self, edges, allowed, angle):
        self.edges = edges
        self.angle = angle
        self.incident = defaultdict(list)
        self.vertices = {}
        for i in sorted(allowed):
            edge = edges[i]
            ends = edge.firstVertex(False), edge.lastVertex(False)
            self.vertices[i] = ends
            for side, vertex in enumerate(ends):
                self.incident[vertex.hashCode()].append((i, side))

    def into_edge(self, i, side):
        edge = self.edges[i]
        t = edge.tangentAt(edge.ParameterRange[side])
        if t.Length < TOL:
            raise ValueError(f"Cannot determine the tangent of Edge{i+1}")
        return -t if side else t

    def choices(self, i, side):
        vertex = self.vertices[i][side]
        candidates = []
        for j, other in self.incident[vertex.hashCode()]:
            if i == j or not vertex.isSame(self.vertices[j][other]):
                continue
            if self.angle is not None:
                incoming = -self.into_edge(i, side)
                outgoing = self.into_edge(j, other)
                if incoming.getAngle(outgoing) > self.angle + 1e-12:
                    continue
            candidates.append((j, other))
        return candidates

    def grow(self, seeds):
        # Connected is a set operation. It intentionally collects every branch.
        initial = seeds[:1] if self.angle is None else seeds
        queue = deque(initial)
        found = dict.fromkeys(initial)
        while queue:
            i = queue.popleft()
            next_edges = set()
            for side in (0, 1):
                options = self.choices(i, side)
                if self.angle is not None and len(options) > 1:
                    raise ValueError(
                        f"Ambiguous tangent branch at Edge{i+1}. Choose a face or end edge"
                    )
                next_edges.update(j for j, _ in options)
            # Match historic breadth-first display order on unambiguous bodies.
            for j in sorted(next_edges):
                if j not in found:
                    found[j] = None
                    queue.append(j)
        if any(i not in found for i in seeds):
            raise ValueError("Choose seed edges on one connected component")
        return list(found)

    def chain(self, seed, end, reverse):
        if end == seed:
            raise ValueError("Choose a different end edge or select a loop")
        i, side = seed, int(not reverse)
        ordered = {i: None}
        while i != end:
            options = self.choices(i, side)
            if not options:
                break
            if len(options) > 1:
                finish = [option for option in options if option[0] == end]
                if len(finish) != 1:
                    raise ValueError(
                        f"Ambiguous branch at Edge{i+1}. Choose a supporting face or nearer end"
                    )
                options = finish
            i, entry = options[0]
            if i in ordered:
                break
            ordered[i] = None
            side = 1 - entry
        if end is not None and end not in ordered:
            raise ValueError("End edge is unreachable. Reverse direction or change the selection")
        return list(ordered)


def _edge_ids(topology, rule, seeds, face, end, reverse, angle_rad):
    ids = _indices(seeds, "Edge", len(topology.items))
    if not ids:
        raise ValueError("Select an edge")
    if end is not None:
        end = _index(end, "Edge", len(topology.items))
    allowed = topology.usable
    if face is not None:
        allowed = allowed.intersection(topology.on(face))
    if not allowed.issuperset(ids) or (end is not None and end not in allowed):
        raise ValueError("Choose usable non-seam edges on the same support")
    if rule == "Single":
        return ids
    if rule == "Feature":
        return sorted(allowed)
    if rule == "Body edges":
        if len(ids) != 1:
            raise ValueError("Choose one edge to identify its body")
        return topology.body(ids[0])
    if rule == "Loop":
        if len(ids) != 1:
            raise ValueError("Choose one edge to identify its loop")
        return topology.loop(ids[0], face, reverse)
    angle = _angle(angle_rad, acos(1 - 1e-8)) if rule == "Tangent" else None
    walk = _Walk(topology.items, allowed, angle)
    if rule == "Chain" or end is not None:
        if len(ids) != 1:
            raise ValueError("Select a single starting edge for a chain")
        return walk.chain(ids[0], end, reverse)
    return walk.grow(ids)


def resolve(
    shape: Part.Shape,
    rule: str,
    seeds: _Names,
    *,
    stops: _Names = (),
    face: str | None = None,
    end: str | None = None,
    reverse: bool = False,
    cross_inner: bool = True,
    angle_rad: float | None = None,
) -> SelectionResult:
    """Resolve one rule against one current source, without modifying the model."""
    if rule not in FACE_RULES + FACE_EDGE_RULES + EDGE_RULES:
        raise ValueError("Choose a supported selection rule")
    if not isinstance(shape, Part.Shape) or shape.isNull():
        raise ValueError("Select a current source shape in the Work Part")
    if type(reverse) is not bool or type(cross_inner) is not bool:
        raise ValueError("Use true or false for the direction and interior options")
    if face is not None and rule not in ("Chain", "Loop", "Connected", "Tangent"):
        raise ValueError("A supporting face requires an edge chain or loop")
    if end is not None and rule not in ("Chain", "Connected", "Tangent"):
        raise ValueError("Choose an edge chain to use an end edge")
    if reverse and rule not in ("Chain", "Loop") and end is None:
        raise ValueError("Choose a directional chain or loop before reversing")
    if angle_rad is not None and rule not in ("Tangent faces", "Tangent"):
        raise ValueError("Angle tolerance requires a tangent rule")
    try:
        faces = shape.Faces
        limits = _indices(stops, "Face", len(faces))
        if rule in FACE_RULES or rule in FACE_EDGE_RULES:
            ids = _indices(seeds, "Face", len(faces))
            if rule in FACE_RULES:
                selected = face_indices(faces, rule, ids, limits, cross_inner, angle_rad)
                return SelectionResult(faces=tuple(f"Face{i+1}" for i in selected))
            if limits:
                if rule != "Region boundary":
                    raise ValueError("Only a region can use stopping faces here")
                ids = face_indices(faces, "Region", ids, limits, cross_inner, None)
            result = _Edges(shape).from_faces([faces[i] for i in ids], rule)
        else:
            if limits:
                raise ValueError("Use an end edge instead of stopping faces for a chain")
            support = None if face is None else faces[_index(face, "Face", len(faces))]
            result = _edge_ids(_Edges(shape), rule, seeds, support, end, reverse, angle_rad)
        if not result:
            raise ValueError("The selection has no usable boundary edges")
        return SelectionResult(edges=tuple(f"Edge{i+1}" for i in result))
    except (Part.OCCError, RuntimeError, IndexError) as exc:
        raise ValueError("Cannot resolve this selection. Reselect on valid geometry") from exc


def _partition(shape):
    # Extend a private plane for OCCT's partition. A cell which uses even
    # one construction edge is outside the bounded profile.
    plane = shape.findPlane(TOL)
    if plane is None:
        raise ValueError("Select coplanar curves that enclose an area")
    box = bounds(shape)
    u, v = plane.parameter(box.Center)
    span = 2 * box.DiagonalLength + 1.0
    frame = plane.toShape(u - span, u + span, v - span, v + span)
    edges = shape.Edges
    if any(e.Degenerated or e.Length <= TOL or not e.isValid() for e in edges):
        raise ValueError("Remove invalid or degenerate profile edges")

    # Split all edges together, including crossings and lines that continue
    # past a loop. Verify shared pieces by OCCT identity, not sampled points.
    partition, history = frame.generalFuse(edges)
    sources = defaultdict(list)
    for original, group in zip(edges, history[1:], strict=True):
        for part in group or [original]:
            if part.ShapeType != "Edge":
                raise ValueError("Cannot identify the split profile edges")
            bucket = sources[part.hashCode()]
            if any(part.isSame(other) for other in bucket):
                raise ValueError("Remove coincident or overlapping profile edges")
            bucket.append(part)

    cells = tuple(
        cell for cell in partition.Faces
        if all(any(e.isSame(piece) for piece in sources[e.hashCode()]) for e in cell.Edges)
    )
    if not cells:
        raise ValueError("The selected curves do not enclose a closed profile")
    return plane, Part.makeCompound(edges), cells


class PlanarRegions:
    """Partition one disposable source for repeated hover and click queries.

    Recreate after any change of source, placement or revision. The returned
    cached faces are read-only and include all the trims belonging to a cell.
    """

    def __init__(self, shape: Part.Shape):
        if not isinstance(shape, Part.Shape) or shape.isNull() or not shape.Edges:
            raise ValueError("Choose a profile with planar edges")
        try:
            self.plane, self.boundary, self.cells = _partition(shape.copy())
        except (Part.OCCError, RuntimeError, IndexError) as exc:
            raise ValueError("Cannot form a closed planar profile from these edges") from exc
        self._checked = set()

    def project(self, point):
        """Project a Work Part vector along the profile plane normal."""
        return self.plane.value(*self.plane.parameter(point))

    def pick(self, point, *, tolerance=TOL):
        if type(tolerance) not in (float, int) or not isfinite(tolerance) or tolerance < TOL:
            raise ValueError("Use a finite pick tolerance of at least 1e-7 mm")
        if isinstance(point, Vector):
            point = tuple(point)
        if not isinstance(point, (tuple, list)) or len(point) != 3 or not all(
            type(x) in (float, int) and isfinite(x) for x in point
        ):
            raise ValueError("Choose a finite XYZ point in Work Part coordinates")
        try:
            p = Vector(*point)
            if (p - self.project(p)).Length > TOL:
                raise ValueError("Select a point on the profile plane")
            if self.boundary.distToShape(Part.Vertex(p))[0] <= tolerance:
                raise ValueError("Pick inside a region, away from the boundary")
            # Never enlarge a cell for a coarse viewport pick.
            hits = [i for i, f in enumerate(self.cells) if f.isInside(p, TOL, True)]
            if not hits:
                raise ValueError("The point lies outside all closed profiles")
            if len(hits) != 1:
                raise ValueError("Pick one unambiguous enclosed profile")
            index = hits[0]
            cell = self.cells[index]
            if index not in self._checked:
                if (
                    not cell.isValid() or cell.Area <= TOL * TOL
                    or any(not wire.isClosed() for wire in cell.Wires)
                ):
                    raise ValueError("The picked region has an invalid or open boundary")
                cell.check(True)
                self._checked.add(index)
            return cell
        except (Part.OCCError, RuntimeError, IndexError) as exc:
            raise ValueError("Cannot resolve a closed planar region at this point") from exc


def region_boundary_curves(shape: Part.Shape, point, *, tolerance: float = TOL) -> Part.Face:
    """Return the exact enclosed planar cell containing a Work Part point.

    The caller supplies the eligible curves. The tolerance in mm controls
    pick rejection near a boundary, never healing, projection or gap closure.
    """
    return PlanarRegions(shape).pick(point, tolerance=tolerance)
