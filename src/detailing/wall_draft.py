"""Stationary section and two-sided draft of planar walls and circular bores."""

from math import asin, atan, cos, pi, sin, tan

import Part
from FreeCAD import Vector

from core.cad_values import (
    axis as read_axis,
    center as read_center,
    bounds,
    location,
    center_of_mass,
    point,
)
from .wall_draft_edges import hinge, section_edge, split_draft, tangent_wall, variable
from direct.seeds import key, _same
from modeling.sections import TOL
from .solids import panel, solid, volume


def reference(body, v, frames):
    """Orient the normal toward the pull while preserving the stationary plane."""

    def axis(name):
        frame = frames.get(v.raw[name])
        if frame is None:
            raise ValueError("Choose a valid " + name + " reference")
        return frame

    kind = v.raw["reference"]
    pull = Vector(*axis("direction").z) if v.raw["direction"] else None
    if kind == "Parting Edge" and v.raw.get("origin"):
        if pull is None:
            raise ValueError("Choose the draw direction for the plane through the point")
        n = Vector(pull)
        o = Vector(*axis("origin").o)
    elif kind in ("Plane", "Parting Face", "Tangent to Face", "Stationary and Parting", "Parting Edge"):
        base = axis("plane")
        n = Vector(*base.z)
        o = Vector(*base.o)
        if pull is None:
            pull = Vector(n)
    elif kind == "Edge":
        if pull is None:
            raise ValueError("Select a pull axis for a stationary edge")
        edge, n = hinge(body, v.raw["edge_seed"], pull)
        o = Vector(center_of_mass(edge))
    else:
        raise ValueError("Choose a stationary plane or edge")
    if v.flag("reverse"):
        pull = -pull
    if n.dot(pull) < 0:
        n = -n
    if n.dot(pull) < 1e-6:
        raise ValueError("The pull direction must cross the stationary plane")
    return o + pull * v.number("offset"), n, pull


def _round(face, pull):
    if (
        not isinstance(face.Surface, Part.Cylinder)
        or read_axis(face.Surface).cross(pull).Length > TOL
    ):
        return False
    rims = [e for e in face.Edges if isinstance(e.Curve, Part.Circle)]
    return (
        len(rims) == 2
        and len(face.Wires) == 1
        and all(e.isClosed() and read_axis(e.Curve).cross(pull).Length < TOL for e in rims)
        and all(isinstance(e.Curve, (Part.Circle, Part.Line)) for e in face.Edges)
    )


def _eligible(body, f, pull):
    if isinstance(f.Surface, Part.Cylinder):
        return _round(f, pull)
    if not isinstance(f.Surface, Part.Plane) or len(f.Wires) != 1:
        return False
    n = f.normalAt(0, 0)
    c = center_of_mass(f)
    return (
        abs(n.dot(pull)) <= TOL
        and all(n.dot(point(v) - c) <= TOL for v in body.Vertexes)
        and all(isinstance(e.Curve, Part.Line) for e in f.Edges)
    )


def _inside_wall(body, face, pull):
    # Keep All qualifying walls and existing projects on the exterior rule.
    return (isinstance(face.Surface, Part.Plane) and len(face.Wires) == 1
            and abs(face.normalAt(0, 0).dot(pull)) <= TOL
            and len(body.Shells) == 1
            and all(isinstance(f.Surface, Part.Plane) for f in body.Faces)
            and all(isinstance(e.Curve, Part.Line) for e in body.Edges))


def _pocket(body, settings, origin, normal, pull, method):
    """Reintersect planar supports locally without cutting across the opposite wall."""
    from modeling.surfaces import _sew

    planes = []
    for face in body.Faces:
        angle = next((a for f, a in settings if f.isSame(face)), None)
        if angle is None:
            anchor, n = center_of_mass(face), face.normalAt(0, 0)
        else:
            anchor, n, _ = _tilt(face, origin, normal, pull, angle, method)
        planes.append((face, anchor, n))

    moved = {}
    for face, _ in settings:
        for vertex in face.Vertexes:
            p = point(vertex)
            if tuple(p) in moved:
                continue
            neighbors = body.ancestorsOfType(vertex, Part.Face)
            sides = [(a, n) for f, a, n in planes if any(f.isSame(g) for g in neighbors)]
            if len(sides) != 3:
                raise ValueError("An inner corner must meet exactly three support planes")
            (a, x), (b, y), (c, z) = sides
            determinant = x.dot(y.cross(z))
            if abs(determinant) < TOL:
                raise ValueError("The draft would collapse an inner corner")
            delta = (y.cross(z) * x.dot(a - p) + z.cross(x) * y.dot(b - p)
                     + x.cross(y) * z.dot(c - p)) / determinant
            moved[tuple(p)] = p + delta

    patches = []
    for face, _, n in planes:
        wires = []
        for wire in face.Wires:
            points = [point(v) for v in wire.OrderedVertexes]
            new = [moved.get(tuple(p), p) for p in points]
            for i in range(len(points)):
                if (new[i] - new[i - 1]).dot(points[i] - points[i - 1]) <= TOL**2:
                    raise ValueError("The draft would invert a pocket edge")
            wires.append(Part.makePolygon([*new, new[0]]))
        patch = Part.makeFace(wires, "Part::FaceMakerBullseye")
        if len(patch.Faces) != 1 or len(patch.Wires) != len(wires):
            raise ValueError("The draft would cross an opening or an outside wall")
        patch = patch.Faces[0]
        if patch.normalAt(0, 0).dot(n) < 0:
            patch.reverse()
        patches.append(patch)
    result = solid(_sew(patches, solid=True))
    if len(result.Edges) != len(body.Edges) or len(result.Vertexes) != len(body.Vertexes):
        raise ValueError("Draft would merge or split neighboring walls")
    return result


def _tilt(face, origin, normal, pull, angle, method="Isocline"):
    """Solve the plane rotation that retains the hinge line and requested pull angle."""
    n = face.normalAt(0, 0)
    center = center_of_mass(face)
    u = normal - n * n.dot(normal)
    if u.Length <= TOL:
        raise ValueError("The stationary plane does not cut this wall")
    u.normalize()
    anchor = center + u * (normal.dot(origin - center) / normal.dot(u))
    component = u.dot(pull)
    if abs(component) < TOL:
        raise ValueError("The pull must cross the stationary edge")
    if method == "True Draft":
        # A ruling in the draw/side-normal plane makes the specified angle to draw.
        tilt = atan(tan(angle) / component)
    else:
        sine = sin(angle) / component
        if abs(sine) >= 1 - 1e-10:
            raise ValueError("The chosen angle is too large for this pull and stationary section")
        tilt = asin(sine)
    reach = max(-tan(tilt) * u.dot(point(vertex) - anchor) for vertex in face.Vertexes)
    return anchor, n * cos(tilt) + u * sin(tilt), reach


def _planar(body, settings, origin, normal, pull, method="Isocline", hinges=None):
    if any(not _eligible(body, face, pull) for face, _ in settings):
        if hinges:
            raise ValueError("Use independent edges on exterior walls only")
        return _pocket(body, settings, origin, normal, pull, method)
    planes = []
    expand = {}
    for i, (face, angle) in enumerate(settings):
        o, axis = hinges[i] if hinges else (origin, normal)
        anchor, n, reach = _tilt(face, o, axis, pull, angle, method)
        if reach > TOL:
            expand[face] = reach + 1e-5
        planes.append((anchor, n))
    result = solid(body.offsetFaces(expand)) if expand else body
    for anchor, n in planes:
        tool = panel(result, anchor, n).extrude(n * (bounds(result).DiagonalLength + 1))
        result = solid(result.cut(tool))
    if len(result.Faces) != len(body.Faces):
        raise ValueError("The taper would open, split or eliminate a neighboring wall")
    for anchor, n in planes:
        matches = [
            f
            for f in result.Faces
            if isinstance(f.Surface, Part.Plane)
            and (f.normalAt(0, 0) - n).Length < TOL
            and abs(n.dot(center_of_mass(f) - anchor)) < TOL
        ]
        if len(matches) != 1:
            raise ValueError("Could not maintain a unique wall through the stationary section")
    return result


def _circular(body, face, origin, pull, angle):
    """Exchange the cylindrical envelope for a frustum without filling other holes."""
    s = face.Surface
    start = read_center(s)
    center = start + pull * pull.dot(origin - start)
    bottom, top = sorted(
        pull.dot(location(e.Curve) - center) for e in face.Edges if isinstance(e.Curve, Part.Circle)
    )
    height = top - bottom
    if height <= TOL:
        raise ValueError("Choose a non-degenerate cylinder")
    u, U, v, V = face.ParameterRange
    uv = (u + U) / 2, (v + V) / 2
    sign = 1 if face.normalAt(*uv).dot(face.valueAt(*uv) - center) > 0 else -1
    r0, r1 = (s.Radius - sign * tan(angle) * h for h in (bottom, top))
    if min(r0, r1) <= TOL or abs(r0 - r1) <= TOL:
        raise ValueError("The draft collapses a circular wall or is too small")
    base = center + pull * bottom
    cone = Part.makeCone(r0, r1, height, base, pull)
    # Expand toward the required outermost radius first. Recutting the entire
    # interval preserves one conical support even when the taper crosses zero.
    growth = max((r0 - s.Radius) * sign, (r1 - s.Radius) * sign)
    extra = min(1e-5, min(r0, r1) / 4)
    expanded = solid(body.offsetFaces((face,), growth + extra)) if growth > TOL else body
    cutter = cone
    if sign > 0:
        envelope = Part.makeCylinder(max(s.Radius, r0, r1) + 2 * extra, height, base, pull)
        cutter = envelope.cut(cone)
    result = solid(expanded.cut(cutter).removeSplitter())
    if len(result.Faces) != len(body.Faces):
        raise ValueError("Circular draft would reach another edge or opening")
    return volume(result, body.Volume + sign * (cone.Volume - pi * s.Radius**2 * height))


def _find(body, original):
    selected = [f for f in body.Faces if _same(key(f), key(original))]
    if len(selected) != 1:
        raise ValueError("A wall support is missing or ambiguous on the parting side")
    return selected[0]


def _side(body, assignments, origin, normal, pull, side, method="Isocline"):
    planes = []
    rounds = []
    for face, angles in assignments:
        if abs(angles[side]) <= 1e-9:
            continue
        current = _find(body, face)
        if isinstance(face.Surface, Part.Cylinder):
            rounds.append((current, angles[side]))
        else:
            planes.append((current, angles[side]))
    if not planes and not rounds:
        return body, False
    result = _planar(body, planes, origin, normal, pull, method) if planes else body
    for face, angle in rounds:
        f = _find(result, face)
        if not _round(f, pull):
            raise ValueError("The selected cylinder is interrupted")
        result = _circular(result, f, origin, pull, angle)
    return result, True


def draft(body, faces, v, overrides, frames):
    origin, normal, pull = reference(body, v, frames)
    method = v.raw.get("draft_method", "Isocline")
    if method not in ("True Draft", "Isocline"):
        raise ValueError("Choose Isocline or True Draft")
    distance_tol = v.number("tolerance") if "tolerance" in v.raw else TOL
    if distance_tol < TOL:
        raise ValueError("Enter a distance tolerance of at least 0.0000001 mm")
    angle_tol = v.number("angle_tolerance", "angle") if "angle_tolerance" in v.raw else 1e-9
    if not 0 < angle_tol < pi / 2:
        raise ValueError("Enter a positive angle tolerance below 90 degrees")
    kind = v.raw["reference"]
    independent = v.raw.get("more_edges", [])
    if independent and (kind != "Edge" or not isinstance(independent, list)
                        or v.flag("parting") or v.raw.get("stations")):
        raise ValueError("Use separate straight edges with a continuous constant draft per wall")
    if v.flag("all_walls"):
        faces = [f for f in body.Faces if _eligible(body, f, pull)]
    if not faces:
        raise ValueError("Select faces to taper or choose all qualifying walls")
    if any(not any(f.isSame(selected) for selected in faces) for f, _ in overrides):
        raise ValueError("Each angle override needs a selected wall")
    parting = v.flag("parting")
    symmetric = v.flag("symmetric")
    if kind == "Tangent to Face":
        if overrides or parting or v.flag("all_walls"):
            raise ValueError("Select a tangent wall with one draft angle")
        angle = v.number("angle", "angle")
        if not angle_tol < abs(angle) < pi / 2 - angle_tol:
            raise ValueError("Choose a nonzero tangent angle within tolerance")
        return tangent_wall(body, faces, origin, normal, pull, angle, method)
    if independent and len(faces) != len(independent) + 1:
        raise ValueError("Choose one stationary edge per selected wall")
    local_planes = any(data.raw.get("stationary_plane") for _, data in overrides)
    if local_planes and (kind != "Plane" or parting):
        raise ValueError("Use a continuous Face draft for individual stationary planes")
    assignments, hinges = [], []
    for face in faces:
        if not _eligible(body, face, pull) and not _inside_wall(body, face, pull):
            raise ValueError(
                "Select polygonal walls parallel to the pull or complete cylinders on its axis"
            )
        if isinstance(face.Surface, Part.Cylinder) and normal.cross(pull).Length > TOL:
            raise ValueError("A circular wall requires the pull normal to its stationary plane")
        if independent:
            if not isinstance(face.Surface, Part.Plane):
                raise ValueError("Select planar walls for separate edge hinges")
            hinges.append(section_edge(body, v, pull, face))
        data = next((item for f, item in overrides if f.isSame(face)), v)
        if local_planes:
            if not isinstance(face.Surface, Part.Plane):
                raise ValueError("Separate stationary planes require exterior planar walls")
            key_ref = data.raw.get("stationary_plane")
            if key_ref:
                if key_ref not in v.raw.get("point_refs", ()) or key_ref not in frames:
                    raise ValueError("Choose an earlier stationary plane")
                ref = frames[key_ref]
                n = Vector(*ref.z)
                if abs(n.dot(pull)) <= TOL:
                    raise ValueError("The pull must cross each local stationary plane")
                hinges.append((Vector(*ref.o), n if n.dot(pull) > 0 else -n))
            else:
                hinges.append((origin, normal))
        anchor, axis = hinges[-1] if hinges else (origin, normal)
        heights = [axis.dot(point(vertex) - anchor) for vertex in face.Vertexes]
        if max(heights) - min(heights) <= distance_tol:
            raise ValueError("Wall height must exceed distance tolerance")
        if min(heights) > distance_tol or max(heights) < -distance_tol:
            raise ValueError("The stationary plane must meet every selected wall")
        angle = data.number("angle", "angle")
        back = data if "opposite_angle" in data.raw else v
        opposite = angle if symmetric or not parting else back.number("opposite_angle", "angle")
        if any(0 < abs(a) <= angle_tol for a in (angle, opposite)):
            raise ValueError("Draft angle must exceed angle tolerance")
        if any(abs(a) >= pi / 2 - max(1e-6, angle_tol) for a in (angle, opposite)):
            raise ValueError("Use angles strictly between −90 and +90 degrees")
        assignments.append((face, (angle, opposite)))
    if v.raw.get("stations"):
        if kind != "Edge" or parting or len(faces) != 1:
            raise ValueError("Choose one wall and one stationary edge for variable draft")
        return variable(body, faces[0], v, frames, pull, assignments[0][1][0], distance_tol, angle_tol)
    if independent or local_planes:
        if not any(angles[0] for _, angles in assignments):
            raise ValueError("Enter a nonzero angle for at least one wall")
        return _planar(body, [(f, angles[0]) for f, angles in assignments],
                       origin, normal, pull, method, hinges)
    if kind in ("Stationary and Parting", "Parting Edge"):
        return split_draft(body, v, frames, assignments, origin, normal, pull, method, distance_tol)
    changed = False
    if parting or kind == "Parting Face":
        if kind == "Parting Face":
            positions = [normal.dot(point(p) - origin) for p in body.Vertexes]
            if min(positions) >= -distance_tol or max(positions) <= distance_tol:
                raise ValueError("The parting plane must split the body")
        panel_face = panel(body, origin, normal)
        results = []
        for side, m in enumerate((1, -1)):
            axis = normal * m
            if max(axis.dot(point(p) - origin) for p in body.Vertexes) <= TOL:
                continue
            half = solid(body.common(panel_face.extrude(axis * (bounds(body).DiagonalLength + 1))))
            if side and not parting:
                results.append(half)
                continue
            piece, modified = _side(half, assignments, origin, axis, pull * m, side, method)
            results.append(piece)
            changed = changed or modified
        if not results:
            raise ValueError("The parting plane misses the body")
        result = (
            results[0] if len(results) == 1 else solid(results[0].fuse(results[1]).removeSplitter())
        )
    else:
        result, changed = _side(body, assignments, origin, normal, pull, 0, method)
    if not changed:
        raise ValueError("Enter a nonzero draft angle on a side containing material")
    return result
