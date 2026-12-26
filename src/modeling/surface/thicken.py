"""Thicken exact sheet patches or persistent face selections in the work part.

A region reference is [source slot, face token]. Slots address the ordered
feature inputs, never a kernel face index. An empty token means that entire
selection. Both signed limits are measured from the original support.
"""

from collections import defaultdict

from FreeCAD import Vector
import Part

from core.cad_values import point
from .thicken_selection import boundary_refs, chain_shape, selection, support
from modeling.curves import wire
from modeling.sections import Inputs, TOL
from modeling.surfaces import _checked, _offset, _sew


class BoundaryFailure(ValueError):
    """Carry the failed boundary slot through the diagnostic replay."""

    def __init__(self, index, message):
        self.index = index
        super().__init__(f"Region boundary {index + 1} – {message}")


def sources(args):
    owners = [args.get("target", ""), *args.get("tools", [])]
    keys = args.get("face_keys", [""] * len(owners))
    if not isinstance(keys, (list, tuple)) or len(keys) != len(owners):
        raise ValueError("Match each sheet or face with one source")
    return list(zip(owners, keys))


def consumed(args):
    hidden = {uid for uid, token in sources(args) if uid and not token}
    if args.get("boolean", "New") != "New" and args.get("tool"):
        hidden.add(args["tool"])
    return hidden


def _source(shapes, owner, token):
    shape = shapes.get(owner)
    if shape is None or not shape.Faces:
        raise ValueError("Select a sheet or a supported face")
    if not isinstance(token, str):
        raise ValueError("Reselect the missing face reference")
    if token:
        return [support(shape, token)]
    if shape.Solids:
        raise ValueError("Select individual faces on a solid, or choose a sheet")
    return shape.Faces


def _limits(v, sign):
    a = v.number("first_offset" if "first_offset" in v.raw else "distance")
    b = v.number("second_offset") if "second_offset" in v.raw else 0
    if v.flag("symmetric"):
        if b:
            raise ValueError("Symmetric uses total thickness only. Clear offset 2")
        a, b = a / 2, -a / 2
    if abs(a - b) <= TOL:
        raise ValueError("Enter distinct offsets for a nonzero wall")
    return tuple(sorted((a * sign, b * sign)))


def _split_loop(faces, curve, tol):
    """Return one region bounded exclusively by the supplied support curve."""
    loop = wire(curve, "Region boundary")
    if not loop.isClosed():
        raise ValueError("Close the region boundary before selecting it")
    loop.check(True)
    hits = []
    for i, face in enumerate(faces):
        if face.distToShape(loop)[0] > tol:
            continue
        if any(edge.distToShape(loop)[0] <= tol for edge in face.Edges if not edge.isSeam(face)):
            raise ValueError("Keep the region boundary clear of sheet edges and other regions")
        _, mapping = face.generalFuse(loop.Edges, tol)
        pieces = mapping[0]
        if len(pieces) != 2 or any(f.ShapeType != "Face" for f in pieces):
            continue
        rim = [e for row in mapping[1:] for e in row if e.ShapeType == "Edge"]
        for j, piece in enumerate(pieces):
            edges = piece.OuterWire.Edges
            if (abs(piece.OuterWire.Length - loop.Length) <= tol
                    and all(any(e.isSame(k) for k in rim) for e in edges)):
                hits.append((i, pieces[1-j], piece))
    if len(hits) != 1:
        raise ValueError("Place one closed region boundary inside exactly one selected face")
    return hits[0]


def _regions(args, q, shapes, tolerance, *, origin_ids=None):
    refs = sources(args)
    picked = selection(args, q, shapes)
    selected = [f for _, _, _, f in picked]
    owners = [i for i, *_ in picked]
    names = [f"{uid}:Face{index}" for _, uid, index, _ in picked]
    v = Inputs(args, q)
    sign = -1 if v.flag("reverse") else 1
    limits = [_limits(v, sign)] * len(selected)
    used = set()
    boundaries = boundary_refs(args)
    loops = {}

    def assign(items, pair):
        if not isinstance(items, (list, tuple)) or not items:
            raise ValueError("Select faces for the offset set")
        for item in items:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise ValueError("Choose a source and a face for each region")
            slot, token = item
            if slot == "boundary":
                if type(token) is not int or not 0 <= token < len(boundaries):
                    raise ValueError("Missing region boundary")
                if token in loops:
                    raise ValueError("A region boundary can only have one treatment")
                loops[token] = pair
                continue
            if type(slot) is not int or not 0 <= slot < len(refs) or not isinstance(token, str):
                raise ValueError("Missing source for a region. Reselect its face")
            face = support(shapes[refs[slot][0]], token) if token else None
            hits = [j for j, f in enumerate(selected) if owners[j] == slot
                    and (face is None or f.isSame(face))]
            if not hits:
                raise ValueError("A region lies outside the selected faces")
            for j in hits:
                if j in used:
                    raise ValueError("Piercing and variable offset sets cannot overlap")
                used.add(j)
                limits[j] = pair

    if args.get("pierce"):
        assign(args["pierce"], None)
    for i, region in enumerate(args.get("regions", []), 1):
        if not isinstance(region, dict):
            raise ValueError(f"Invalid variable offset set {i}")
        try:
            settings = Inputs(region, q)
            assign(region.get("faces"), _limits(settings, -sign if settings.flag("reverse") else sign))
        except ValueError as exc:
            raise ValueError(f"Offset set {i}: {exc}") from exc
    if len(loops) != len(boundaries):
        raise ValueError("Assign each boundary to a single piercing or offset set")
    additions = []
    added_names = []
    for index, pair in loops.items():
        try:
            curve = (chain_shape(boundaries[index], shapes) if "boundary_chains" in args
                     else shapes.get(boundaries[index][0][0]))
            if curve is None:
                raise ValueError("Missing region boundary curve")
            i, outer, inner = _split_loop(selected, curve, tolerance)
            if i in used:
                raise ValueError("A boundary cannot overlap a whole-face treatment")
        except (ValueError, Part.OCCError, RuntimeError) as exc:
            raise BoundaryFailure(index, str(exc)) from exc
        selected[i] = outer
        if pair is not None:
            additions.append((inner, pair))
            added_names.append(names[i])
    if origin_ids is not None:
        origin_ids.extend(name for name, pair in zip(names, limits) if pair is not None)
        origin_ids.extend(added_names)
    pairs = [(f, pair) for f, pair in zip(selected, limits) if pair is not None] + additions
    if not pairs:
        raise ValueError("Piercing must leave at least one face to thicken")
    return pairs


def _connected(faces, tolerance):
    # Separate islands before sewing. Only full matching boundaries are
    # candidates for moving a gap. Point contacts cannot make a shell.
    def adjacent(a, b):
        if a.distToShape(b)[0] > tolerance:
            return False
        for e in a.Edges:
            for f in b.Edges:
                if e.isSame(f):
                    return True
                if abs(e.Length - f.Length) > 2 * tolerance:
                    continue
                p, r = e.discretize(Number=7), f.discretize(Number=7)
                if any(all((u - v).Length <= tolerance for u, v in zip(p, seq))
                       for seq in (r, r[::-1])):
                    return True
        return False

    remaining = list(faces)
    while remaining:
        group = [remaining.pop(0)]
        for face in group:
            for other in remaining[:]:
                if adjacent(face, other):
                    group.append(other)
                    remaining.remove(other)
        yield group


def _joined(group, v):
    if len(group) == 1:
        return group[0].copy()
    if v.flag("heal_gaps"):
        from .surface_regions import sew

        return sew(group, Inputs(dict(output="Sheet", repair_gaps=True,
                                      tolerance=v.raw["tolerance"]), v.q))
    return _sew(group, tolerance=TOL)


def _miters(group, limits):
    """Intersect adjacent offset planes at each polygon vertex.

    On a two-plane edge, the free coordinate along the edge stays fixed.
    A third plane fixes that coordinate at corners. Faces with different
    offsets meet on this same miter instead of leaving a line contact.
    """
    if not all(isinstance(f.Surface, Part.Plane) and len(f.Wires) == 1
               and all(isinstance(e.Curve, Part.Line) for e in f.Edges) for f in group):
        return None
    normals = [f.normalAt(0, 0) for f in group]
    if all(n.cross(normals[0]).Length <= TOL for n in normals):
        return None
    rings = [[point(v) for v in f.OuterWire.OrderedVertexes] for f in group]

    def displaced(vertex, side):
        shift = Vector()
        axes = []
        for ring, n, pair in zip(rings, normals, limits):
            if not any((q - vertex).Length <= TOL for q in ring):
                continue
            free = Vector(n)
            for axis in axes:
                free = free - axis * axis.dot(n)
            gap = pair[side] - n.dot(shift)
            if free.Length > TOL:
                free.normalize()
                shift = shift + free * (gap / free.dot(n))
                axes.append(free)
            elif abs(gap) > TOL:
                raise ValueError("Incompatible offsets at a shared corner. Split the wall there")
        return vertex + shift

    skins = []
    for ring in rings:
        a, b = [[displaced(v, side) for v in ring] for side in (0, 1)]
        for loop in (a, b):
            for i in range(len(loop)):
                if (loop[i] - loop[i-1]).dot(ring[i] - ring[i-1]) <= 0:
                    raise ValueError("Offset collapses a corner. Reduce the offset")
        faces = [Part.Face(Part.makePolygon(loop + [loop[0]])) for loop in (a, b)]
        for i in range(len(a)):
            faces.append(Part.makeRuledSurface(Part.makeLine(a[i-1], a[i]),
                                               Part.makeLine(b[i-1], b[i])))
        skins.append(_sew(faces, True, TOL))
    solid = _checked(skins[0].fuse(skins[1:]).removeSplitter(), True)
    if len(solid.Solids) != 1:
        raise ValueError("The offset faces did not meet along their shared miter")
    return solid


def _wall(sheet, pair, tolerance):
    low, high = pair
    for face in sheet.Faces:
        s = face.Surface
        if isinstance(s, (Part.Cylinder, Part.Sphere)):
            radius = s.Radius
            if radius + (-high if face.Orientation == "Reversed" else low) <= TOL:
                raise ValueError("Inward offset reaches the axis or center. Reduce the offset")
    if sheet.ShapeType == "Shell" and sheet.isClosed():
        solid = Part.makeSolid(sheet)
        if solid.Volume < 0:
            solid.reverse()
            low, high = -high, -low
        def side(d):
            return solid.makeOffsetShape(d, tolerance, join=2) if d else solid
        return _checked(side(high).cut(side(low)), True)
    # Start on the original face whenever possible to avoid a second
    # approximation for curved surfaces. A miter closes non-tangent seams.
    if high == 0:
        low, high = high, low
    start = sheet.makeOffsetShape(low, tolerance, join=2) if low else sheet
    return _checked(start.makeOffsetShape(high - low, tolerance, join=2, fill=True), True)


def build(args, q, frames, shapes):
    v = Inputs(args, q)
    if not args.keys() - {"target", "distance", "symmetric"}:
        sheet = shapes.get(args.get("target"))
        if sheet is None or sheet.Solids or not sheet.Faces:
            raise ValueError("Choose a sheet as the target")
        try:
            return _offset(sheet, v, True)
        except (Part.OCCError, RuntimeError):
            # The legacy single-sheet offset can fail at a sharp seam after
            # a tangent join. Reuse the exact signed, mitered face solver.
            if len(sheet.Faces) == 1:
                raise

    tolerance = v.positive("tolerance") if "tolerance" in args else 1e-6
    heal = v.flag("heal_gaps")
    if heal and "tolerance" not in args:
        raise ValueError("Set a tolerance for healing gaps")
    if v.flag("extend_repair") and not heal:
        raise ValueError("Enable healing before extending the gash repair limit")
    patches = _regions(args, q, shapes, tolerance)
    for face, pair in patches:
        if tolerance >= pair[1] - pair[0]:
            raise ValueError("Use a tolerance smaller than the wall thickness")

    result = _walls(patches, v, tolerance)
    mode = args.get("boolean", "New")
    if mode == "New":
        if args.get("tool"):
            raise ValueError("Clear the Boolean target for a new body")
        return result
    from modeling.kernel import _boolean

    receiver = shapes.get(args.get("tool"))
    if receiver is None or not receiver.Solids:
        raise ValueError("Select a solid Boolean target independently of the source faces")
    return _checked(_boolean(receiver, result, mode), True)


def _walls(patches, v, tolerance):
    heal = v.flag("heal_gaps")
    if v.flag("extend_repair"):
        from .thicken_gashes import extended

        patches = extended(patches, tolerance)
    limits = {id(f): pair for f, pair in patches}
    walls = []
    for i, group in enumerate(_connected([f for f, _ in patches], tolerance if heal else TOL), 1):
        sets = defaultdict(list)
        for face in group:
            sets[limits[id(face)]].append(face)
        try:
            if len(sets) > 1:
                miter = _miters(group, [limits[id(f)] for f in group])
                if miter is not None:
                    walls.append(miter)
                    continue
            for pair, faces in sets.items():
                parts = [faces] if len(sets) == 1 else _connected(faces, tolerance if heal else TOL)
                for part in parts:
                    try:
                        wall = _wall(_joined(part, v), pair, tolerance)
                    except (Part.OCCError, RuntimeError, ValueError):
                        wall = _miters(part, [pair] * len(part))
                        if wall is None:
                            raise
                    walls.append(wall)
        except (Part.OCCError, RuntimeError, ValueError) as exc:
            raise ValueError(f"Thicken failed on patch {i}. Check seams and offset limits. {exc}") from exc
    result = walls[0]
    if len(walls) > 1:
        result = _checked(result.fuse(walls[1:]).removeSplitter(), True)
    return result


def diagnose(args, q, shapes):
    """Resolve individual offset failures first, then failing connected patches."""
    v = Inputs(args, q)
    tolerance = v.positive("tolerance") if "tolerance" in args else 1e-6
    names = []
    patches = _regions(args, q, shapes, tolerance, origin_ids=names)
    failures = []
    for name, (face, pair) in zip(names, patches):
        try:
            if tolerance >= pair[1] - pair[0]:
                raise ValueError("Use a tolerance smaller than this wall thickness")
            _wall(face.copy(), pair, tolerance)
        except (Part.OCCError, RuntimeError, ValueError) as exc:
            failures.append((name, str(exc)))
    if failures:
        return failures
    by_face = {id(face): i for i, (face, _) in enumerate(patches)}
    gap = (10 if v.flag("extend_repair") else 1) * tolerance if v.flag("heal_gaps") else TOL
    for group in _connected([face for face, _ in patches], gap):
        if len(group) == 1:
            continue
        indices = [by_face[id(f)] for f in group]
        try:
            _walls([patches[i] for i in indices], v, tolerance)
        except (Part.OCCError, RuntimeError, ValueError) as exc:
            failures.extend((names[i], str(exc)) for i in indices)
    return failures
