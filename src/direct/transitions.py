"""Geometric recognition, verified healing and reconstruction of straight transitions."""

from itertools import combinations
from math import pi

import Part

from core.cad_values import point, center_of_mass, axis as read_axis, center as read_center

from modeling.sections import TOL
from .details import _near, _wall, _sides
from .reuse import check_volume
from .seeds import cylinder_kind, face_seed
from .planes import normal


def _shared(a, b):
    return any(e.isSame(f) for e in a.Edges for f in b.Edges)


def _order(side):
    # A stable order follows the dominant wall axes X, Y, Z.
    n = tuple(normal(side))
    return tuple(-abs(round(v, 8)) for v in n) + tuple(round(v, 8) for v in n)


def _sharp_edge(body, sides):
    hits = [
        e
        for e in body.Edges
        if isinstance(e.Curve, Part.Line)
        and all(
            abs(normal(side).dot(point(v) - center_of_mass(side))) < 1e-6
            for side in sides
            for v in e.Vertexes
        )
    ]
    if len(hits) != 1:
        raise ValueError("Expected a single recovered straight edge between the supports")
    return hits[0]


def _chamfer(body, face):
    """Find a narrow, constant-width exterior bevel across two orthogonal supports."""
    n = normal(face)
    if (
        len(face.Edges) != 4
        or len(face.Wires) != 1
        or not all(isinstance(e.Curve, Part.Line) for e in face.Edges)
    ):
        raise ValueError("Select a straight four-sided bevel")
    sides = []
    for edge in face.Edges:
        nearby = [f for f in body.ancestorsOfType(edge, Part.Face) if not f.isSame(face)]
        if len(nearby) != 1:
            raise ValueError("Check the adjacent walls of the bevel")
        side = nearby[0]
        dot = normal(side).dot(n)
        if dot > TOL:
            sides.append((side, edge))
        elif dot < -TOL:
            raise ValueError("Choose a convex bevel")
    if len(sides) != 2:
        raise ValueError("Expected two sloping shoulders")
    sides.sort(key=lambda item: _order(item[0]))
    (a, ea), (b, eb) = sides
    if (
        abs(normal(a).dot(normal(b))) > TOL
        or not _near(ea.Length, eb.Length)
        or ea.tangentAt(0).cross(eb.tangentAt(0)).Length > TOL
    ):
        raise ValueError("Choose a constant bevel between perpendicular walls")
    widths = []
    for side, edge, other in ((a, ea, b), (b, eb, a)):
        width = normal(other).dot(center_of_mass(other) - center_of_mass(edge))
        depth = max(normal(other).dot(center_of_mass(other) - point(v)) for v in side.Vertexes)
        if width <= TOL or width >= depth / 2 - TOL:
            raise ValueError("The slope is too large to classify as a local chamfer")
        widths.append(width)
    if not _near(face.Area, ea.Length * sum(v * v for v in widths) ** 0.5):
        raise ValueError("A tapered or clipped bevel is not supported")
    return [a, b], widths, ea.Length


def transition(body, face, op, values):
    if op == "resize_chamfer":
        sides, widths, length = _chamfer(body, face)
        volume = length * widths[0] * widths[1] / 2
        sign = 1
    else:
        length, _ = _wall(face)
        if cylinder_kind(face) not in ("Round", "InsideRound"):
            raise ValueError("Select a straight quarter-round")
        sides = sorted(_sides(body, face, length), key=_order)
        sign = 1 if cylinder_kind(face) == "Round" else -1
        volume = length * (1 - pi / 4) * face.Surface.Radius**2
    first, second = (values.positive(k) for k in ("setback", "setback2"))
    if op == "resize_chamfer" and _near(first, widths[0]) and _near(second, widths[1]):
        raise ValueError("Choose a different setback")
    healed = check_volume(body.defeaturing([face]), body.Volume + sign * volume, volume)
    edge = _sharp_edge(healed, sides)
    if not _near(edge.Length, length):
        raise ValueError("Healing changed the original transition length")
    # The kernel selects its first adjacent wall by topology order. Check the result
    # against the geometric wall order, then swap input distances if necessary.
    for d1, d2 in ((first, second), (second, first)):
        result = healed.makeChamfer(d1, d2, [edge])
        made = [
            f
            for f in result.Faces
            if isinstance(f.Surface, Part.Plane)
            and _near(f.Area, length * (first**2 + second**2) ** 0.5)
            and all(abs(normal(f).dot(normal(s))) > TOL for s in sides)
            and all(
                any(abs(normal(s).dot(point(v) - center_of_mass(s))) < TOL for v in f.Vertexes)
                for s in sides
            )
        ]
        if len(made) != 1:
            continue
        checks = []
        for s in reversed(sides):
            gap = max(abs(normal(s).dot(point(v) - center_of_mass(s))) for v in made[0].Vertexes)
            checks.append(gap)
        if _near(checks[0], first) and _near(checks[1], second):
            change = length * first * second / 2
            return check_volume(result, healed.Volume - sign * change, change)
    raise ValueError("Cannot verify the new bevel on the selected supports")


def _side_title(face):
    n = normal(face)
    for name, value in zip("XYZ", n):
        if abs(value) > 1 - TOL:
            return ("+" if value > 0 else "−") + name
    return "(" + ", ".join(f"{x:.3g}" for x in n) + ")"


def candidates(body, op):
    if len(body.Solids) != 1:
        return []
    result = []
    for i, f in enumerate(body.Faces, 1):
        try:
            if op == "recognize_notch_blends":
                if not isinstance(f.Surface, Part.Cylinder) or cylinder_kind(f) != "InsideRound":
                    continue
                length, _ = _wall(f)
                a, b = _sides(body, f, length)
                if abs(normal(a).dot(normal(b))) > TOL:
                    continue
                label = f"Inside blend R{f.Surface.Radius:.6g} mm"
            else:
                (a, b), (u, v), length = _chamfer(body, f)
                label = f"Bevel {u:.6g} × {v:.6g} mm"
            seed = face_seed(body, f"Face{i}")
            result.append(
                (seed, f"{label} · {_side_title(a)}, {_side_title(b)} · length {length:.6g} mm")
            )
        except (ValueError, Part.OCCError, RuntimeError):
            continue
    return result


def _blend_walls(body, face):
    if not isinstance(face.Surface, Part.Cylinder) or cylinder_kind(face) != "Round":
        raise ValueError("Select three convex quarter-rounds at one corner")
    s = face.Surface
    sides = [
        f
        for f in body.Faces
        if isinstance(f.Surface, Part.Plane)
        and _shared(f, face)
        and abs(normal(f).dot(read_axis(s))) < TOL
        and _near(normal(f).dot(center_of_mass(f) - read_center(s)), s.Radius)
    ]
    if len(sides) != 2 or abs(normal(sides[0]).dot(normal(sides[1]))) > TOL:
        raise ValueError("Each round must be tangent to two perpendicular planes")
    return sides


def reorder(body, faces, values):
    if len(faces) != 3:
        raise ValueError("Choose exactly three junction rounds")
    supports = [_blend_walls(body, f) for f in faces]
    radii = [f.Surface.Radius for f in faces]
    pair = [p for p in combinations(range(3), 2) if _near(radii[p[0]], radii[p[1]])]
    if len(pair) != 1:
        raise ValueError("Choose two matching radii and one different radius")
    paired = list(pair[0])
    third = list(set(range(3)) - set(paired))
    junction = [
        f
        for f in body.Faces
        if not isinstance(f.Surface, Part.Plane) and all(_shared(f, face) for face in faces)
    ]
    if len(junction) != 1:
        raise ValueError("Select the three rounds incident to one corner patch")
    healed = body.defeaturing([*faces, *junction])
    edges = [_sharp_edge(healed, s) for s in supports]
    if not any(
        all(any(v.isSame(w) for w in edge.Vertexes) for edge in edges[1:])
        for v in edges[0].Vertexes
    ):
        raise ValueError("The recovered edges do not meet at a common corner")
    groups = [paired, third] if values.flag("pair_first") else [third, paired]
    result = healed
    for group in groups:
        result = result.makeFillet(
            radii[group[0]], [_sharp_edge(result, supports[i]) for i in group]
        )
    for sides, radius in zip(supports, radii):
        matches = []
        for f in result.Faces:
            if isinstance(f.Surface, Part.Cylinder) and _near(f.Surface.Radius, radius):
                if all(
                    _near(normal(s).dot(center_of_mass(s) - read_center(f.Surface)), radius)
                    and abs(normal(s).dot(read_axis(f.Surface))) < TOL
                    for s in sides
                ):
                    matches.append(f)
        if len(matches) != 1:
            raise ValueError("The requested blend order changed a wall or radius")
    if abs(result.Volume - body.Volume) < 1e-8:
        raise ValueError("No measurable change. Try the opposite rolling order")
    return result
