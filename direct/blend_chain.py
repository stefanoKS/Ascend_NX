"""Equal-radius convex chains between perpendicular planar supports."""

import Part

from core.cad_values import center_of_mass
from modeling.sections import TOL
from .details import _near
from .seeds import _same, cylinder_kind, face_seed, key
from .transitions import _blend_walls, _sharp_edge


def _round(face, radius):
    return (
        isinstance(face.Surface, Part.Cylinder)
        and cylinder_kind(face) == "Round"
        and _near(face.Surface.Radius, radius)
    )


def _contains(collection, face):
    return any(item.isSame(face) for item in collection)


def connected(solid, seed):
    """Traverse shared miters and minor arcs, never across a side wall."""
    if not isinstance(seed.Surface, Part.Cylinder) or cylinder_kind(seed) != "Round":
        raise ValueError("Choose a convex quarter-round to follow a connected chain")
    radius = seed.Surface.Radius
    queue = [seed]
    rounds = []
    patches = []
    while queue:
        face = queue.pop()
        if _contains(rounds, face) or _contains(patches, face):
            continue
        patch = isinstance(face.Surface, Part.Toroid)
        if patch:
            patches.append(face)
        else:
            _blend_walls(solid, face)
            rounds.append(face)
        for edge in face.Edges:
            curve = edge.Curve
            miter = isinstance(curve, Part.Ellipse)
            arc = isinstance(curve, Part.Circle) and _near(curve.Radius, radius)
            if not (miter or arc):
                continue
            adjacent = [f for f in solid.ancestorsOfType(edge, Part.Face) if not f.isSame(face)]
            if len(adjacent) != 1:
                raise ValueError("Ambiguous blend junction. Select an uninterrupted chain.")
            other = adjacent[0]
            if _round(other, radius) and (miter or patch):
                queue.append(other)
            elif (
                arc
                and not patch
                and isinstance(other.Surface, Part.Toroid)
                and _near(other.Surface.MinorRadius, radius)
            ):
                queue.append(other)
    if len(rounds) < 2:
        raise ValueError("No connected rounds of this radius. Try Selected for a single round.")
    for patch in patches:
        ends = [
            face
            for face in rounds
            if any(edge.isSame(e) for edge in patch.Edges for e in face.Edges)
        ]
        if len(ends) != 2:
            raise ValueError("A toroidal corner must connect two equal-radius straight rounds")
    return rounds, patches


def companions(body, seed):
    rounds, _ = connected(body, seed)
    return sorted(
        face_seed(body, f"Face{i}")
        for i, face in enumerate(body.Faces, 1)
        if not face.isSame(seed) and _contains(rounds, face)
    )


def _check_neighbors(original, rebuilt):
    others = list(rebuilt)
    if len(original) != len(others):
        raise ValueError("The blend would add or remove a neighboring face")
    for face in original:
        sig = key(face)
        for i, other in enumerate(others):
            if len(face.Wires) != len(other.Wires):
                continue
            if sig[0]:
                if not _same(sig, key(other)):
                    continue
            elif (
                face.Surface.TypeId != other.Surface.TypeId
                or not _near(face.Area, other.Area)
                or (center_of_mass(face) - center_of_mass(other)).Length > TOL
            ):
                continue
            others.pop(i)
            break
        else:
            raise ValueError("The blend would change another support or opening")


def resize(solid, faces, radius):
    """Heal one chain, reproduce it at the old radius and re-roll the same edges."""
    rounds, patches = connected(solid, faces[0])
    if len(faces) != len(rounds) or not all(_contains(rounds, f) for f in faces):
        raise ValueError("The selected blend chain changed. Review the selection.")
    old = rounds[0].Surface.Radius
    if _near(old, radius):
        raise ValueError("Choose a different blend radius")
    neighbors = [f for f in solid.Faces if not _contains(rounds + patches, f)]
    healed = solid.defeaturing(rounds + patches)
    if healed.isNull() or not healed.isValid() or len(healed.Solids) != 1:
        raise ValueError("Unable to recover the complete sharp chain")
    _check_neighbors(neighbors, healed.Faces)
    supports = [_blend_walls(solid, f) for f in rounds]
    edges = [_sharp_edge(healed, sides) for sides in supports]
    control = healed.makeFillet(old, edges)
    if (
        control.isNull()
        or not _near(control.Volume, solid.Volume)
        or not _near(control.Area, solid.Area)
    ):
        raise ValueError("The recovered edge chain cannot reproduce the original blend")
    result = healed.makeFillet(radius, edges)
    if result.isNull() or (result.Volume - solid.Volume) * (old - radius) <= 0:
        raise ValueError("Unable to resize this chain at the requested radius")
    candidates = []
    for face in result.Faces:
        if _round(face, radius):
            try:
                sides = _blend_walls(result, face)
            except ValueError:
                continue
            candidates.append((face, [key(side) for side in sides]))
    replacements = []
    for pair in supports:
        matches = []
        expected = [key(side) for side in pair]
        for face, walls in candidates:
            if all(any(_same(wanted, w) for w in walls) for wanted in expected):
                matches.append(face)
        if len(matches) != 1:
            raise ValueError("The new blend must remain tangent to the original pair of walls")
        replacements.append(matches[0])
    new_rounds, new_patches = connected(result, replacements[0])
    if (
        len(new_rounds) != len(rounds)
        or len(new_patches) != len(patches)
        or not all(_contains(new_rounds, f) for f in replacements)
    ):
        raise ValueError("The new radius would break or extend the chain")
    _check_neighbors(
        neighbors, [f for f in result.Faces if not _contains(new_rounds + new_patches, f)]
    )
    return result
