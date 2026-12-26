"""Stationary-edge laws, fillet reconstruction and ledges on prismatic stock."""

from math import pi, tan

import Part
from FreeCAD import Vector

from core.cad_values import axis, bounds, center_of_mass, point
from core.geometry_datums import edge_by_token
from direct.seeds import cylinder_kind
from modeling.sections import Inputs, TOL
from .solids import panel, solid, volume


def hinge(body, token, pull):
    edge = edge_by_token(body, token)
    if isinstance(edge.Curve, Part.Line):
        t = edge.tangentAt(edge.FirstParameter)
        normal = pull - t * t.dot(pull)
        if normal.Length <= TOL:
            raise ValueError("Select a stationary edge across the pull direction")
        return edge, normal.normalize()
    if isinstance(edge.Curve, Part.Circle) and axis(edge.Curve).cross(pull).Length <= TOL:
        return edge, Vector(pull)
    raise ValueError("Use a straight edge or a circle normal to the pull")


def section_edge(body, v, pull, face):
    seeds = [v.raw["edge_seed"], *v.raw["more_edges"]]
    if len(seeds) != len(set(seeds)):
        raise ValueError("Choose distinct stationary edges")
    matches = []
    for seed in seeds:
        edge, normal = hinge(body, seed, pull)
        if any(e.isSame(edge) for e in face.Edges):
            matches.append((center_of_mass(edge) + pull * v.number("offset"), normal))
    if len(matches) != 1:
        raise ValueError("Choose one stationary edge on each selected wall")
    return matches[0]


def stations(v, length, start, tangent, frames, default, distance_tol, angle_tol):
    rows = v.raw["stations"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise ValueError("Add between one and 64 variable draft points")
    resolved = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Choose a location and angle for each draft point")
        data = Inputs(row, v.q)
        kind = row.get("mode")
        if kind == "Percent":
            d = data.number("location", None) * length / 100
        elif kind == "Arc length":
            d = data.number("location")
        elif kind == "Point":
            key = row.get("location")
            if key not in v.raw.get("point_refs", []) or key not in frames:
                raise ValueError("Choose an earlier point on the edge")
            relative = Vector(*frames[key].o) - start
            if relative.cross(tangent).Length > distance_tol:
                raise ValueError("The draft point is off the stationary edge")
            d = relative.dot(tangent)
        else:
            raise ValueError("Choose percent, arc length or a point")
        if not -TOL <= d <= length + TOL:
            raise ValueError("The variable location is outside the stationary edge")
        angle = data.number("angle", "angle")
        if abs(angle) >= pi / 2 - angle_tol:
            raise ValueError("Variable angles must be strictly between -90 and +90 degrees")
        resolved.append((max(0, min(length, d)), angle))
    resolved.sort()
    if resolved[0][0] > TOL:
        resolved.insert(0, (0, default))
    if resolved[-1][0] < length - TOL:
        resolved.append((length, default))
    if any(b[0] - a[0] <= distance_tol for a, b in zip(resolved, resolved[1:])):
        raise ValueError("Variable locations coincide within distance tolerance")
    return resolved


def variable(body, face, v, frames, pull, angle, distance_tol, angle_tol):
    edge, normal = hinge(body, v.raw["edge_seed"], pull)
    if (not isinstance(face.Surface, Part.Plane) or not isinstance(edge.Curve, Part.Line)
            or not any(edge.isSame(e) for e in face.Edges) or len(face.Edges) != 4
            or len(face.Vertexes) != 4 or normal.cross(pull).Length > TOL
            or abs(v.number("offset")) > TOL):
        raise ValueError("Pick an unshifted straight end edge of a rectangular wall normal to pull")
    start, end = sorted((point(pt) for pt in edge.Vertexes), key=tuple)
    length = edge.Length
    tangent = (end - start) / length
    n = face.normalAt(0, 0)
    travel = 2 * pull.dot(center_of_mass(face) - start)
    if abs(travel) <= distance_tol or abs(n.dot(pull)) > TOL:
        raise ValueError("Use a rectangular wall parallel to the pull")
    if any(not any((point(pt) - corner).Length <= TOL for pt in face.Vertexes)
           for corner in (start + pull * travel, end + pull * travel)):
        raise ValueError("Use an edge across the full width of a rectangular wall")
    # Ensure a full-width strip can be subtracted without touching unrelated material.
    if any(n.dot(point(pt) - start) > TOL for pt in body.Vertexes):
        raise ValueError("Choose an exterior rectangular wall for variable draft")
    law = stations(v, length, start, tangent, frames, angle, distance_tol, angle_tol)
    reach = max(-travel * tan(a) for _, a in law)
    result = solid(body.offsetFaces((face,), reach + 1e-4)) if reach > TOL else body
    far = bounds(result).DiagonalLength + 1

    def wire(d, a):
        root = start + tangent * d
        tip = root + pull * travel
        return Part.makePolygon([root, tip - n * (travel * tan(a)), tip + n * far,
                                 root + n * far, root])

    removed = 0
    for (d0, a0), (d1, a1) in zip(law, law[1:]):
        tool = solid(Part.makeLoft([wire(d0, a0), wire(d1, a1)], True, True))
        result = solid(result.cut(tool))
        removed += (d1 - d0) * travel * abs(travel) * (tan(a0) + tan(a1)) / 4
    if all(abs(a) <= angle_tol for _, a in law):
        raise ValueError("Provide a nonzero draft angle")
    return volume(solid(result.removeSplitter()), body.Volume - removed)


def tangent_wall(body, faces, origin, normal, pull, angle, method):
    from .wall_draft import _find, _planar, _tilt
    from .wall_shell_lips import lips

    walls = [f for f in faces if isinstance(f.Surface, Part.Plane)
             and abs(f.normalAt(0, 0).dot(pull)) < TOL]
    if len(walls) != 1:
        raise ValueError("Select one straight wall touching a cylindrical round")
    wall = walls[0]
    rounds = [f for f in lips(body, wall) if cylinder_kind(f) == "Round"]
    if len(rounds) != 1:
        raise ValueError("Select a wall tangent to one convex quarter-round")
    blend = rounds[0]
    caps = [f for f in body.Faces if isinstance(f.Surface, Part.Plane) and not f.isSame(wall)
            and any(r.isSame(blend) for r in lips(body, f))]
    if len(caps) != 1 or any(not any(f.isSame(g) for g in (wall, blend, caps[0])) for f in faces):
        raise ValueError("Select only the tangent wall, its round and adjacent cap")
    heights = [normal.dot(point(pt) - origin) for pt in wall.Vertexes]
    if min(heights) > TOL or max(heights) < -TOL:
        raise ValueError("The stationary plane must meet the straight part of the tangent wall")
    sharp = solid(body.defeaturing([blend]))
    sharp_wall = _find(sharp, wall)
    if len(sharp.Faces) != len(body.Faces) - 1:
        raise ValueError("Cannot isolate the selected round")
    adjusted = _planar(sharp, [(sharp_wall, angle)], origin, normal, pull, method)
    _, n, _ = _tilt(sharp_wall, origin, normal, pull, angle, method)
    cap = _find(adjusted, caps[0])
    edges = [edge for edge in cap.Edges if any(
        isinstance(f.Surface, Part.Plane) and (f.normalAt(0, 0) - n).Length < TOL
        for f in adjusted.ancestorsOfType(edge, Part.Face))]
    if len(edges) != 1:
        raise ValueError("The tapered wall must intersect its cap along a single edge")
    result = solid(adjusted.makeFillet(blend.Surface.Radius, edges))
    new_rounds = lips(result, _find(result, caps[0]))
    sides = [f for f in result.Faces if isinstance(f.Surface, Part.Plane)
             and (f.normalAt(0, 0) - n).Length < TOL]
    if (len(result.Faces) != len(body.Faces) or len(sides) != 1 or not any(
            fillet.isSame(other) and abs(fillet.Surface.Radius - blend.Surface.Radius) < TOL
            for fillet in new_rounds for other in lips(result, sides[0]))):
        raise ValueError("The original blend radius cannot meet the drafted face")
    return result


def split_draft(body, v, frames, assignments, origin, normal, pull, method, tol):
    from .wall_draft import _side

    if v.raw["reference"] == "Parting Edge":
        edge, part_normal = hinge(body, v.raw["edge_seed"], pull)
        if part_normal.cross(pull).Length > TOL:
            raise ValueError("Select a parting edge normal to the draw direction")
        split = center_of_mass(edge)
    else:
        ref = frames.get(v.raw.get("end_plane"))
        if not ref:
            raise ValueError("Select a parting face or plane")
        if Vector(*ref.z).cross(normal).Length > TOL:
            raise ValueError("Choose parallel parting and stationary planes")
        offset = v.number("parting_offset") if "parting_offset" in v.raw else 0
        split = Vector(*ref.o) + pull * offset
    if normal.cross(pull).Length > TOL:
        raise ValueError("The stationary plane must be normal to the draw direction")
    heights = [pull.dot(point(pt) - split) for pt in body.Vertexes]
    if min(heights) >= -tol or max(heights) <= tol:
        raise ValueError("Parting reference must split the body")
    for face, _ in assignments:
        offsets = [pull.dot(point(pt) - split) for pt in face.Vertexes]
        if min(offsets) > tol or max(offsets) < -tol:
            raise ValueError("The parting reference must meet each selected wall")
    section = panel(body, split, pull)
    parts = []
    active = False
    sign = -1 if v.flag("reverse_side") else 1
    for side, multiplier in enumerate((sign, -sign)):
        axis = pull * multiplier
        half = solid(body.common(section.extrude(axis * (bounds(body).DiagonalLength + 1))))
        if not side or v.flag("parting"):
            half, changed = _side(half, assignments, origin, axis, axis, side, method)
            active |= changed
        parts.append(half)
    if not active:
        raise ValueError("Enter a nonzero draft angle on the selected side")
    return solid(parts[0].fuse(parts[1]).removeSplitter())
