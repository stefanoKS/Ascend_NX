"""Resolve a material entry from an actual 3D point. All distances are mm."""

from math import sqrt
import Part
from FreeCAD import Vector
from core.cad_values import point as vertex_point
from modeling.sections import TOL


def _face(body, point):
    faces = [f for f in body.Faces if f.isInside(point, TOL, True)]
    if len(faces) != 1:
        raise ValueError("Pick inside one face, away from edges and corners")
    face = faces[0]
    return face, face.normalAt(*face.Surface.parameter(point))


def _nearest(body, point, tolerance):
    candidates = []
    for face in body.Faces:
        distance, pairs, _ = face.distToShape(Part.Vertex(point))
        if distance <= tolerance:
            candidates.extend((distance, pair[0]) for pair in pairs)
    if not candidates:
        raise ValueError("No face within tolerance. Project the point or move it onto the stock")
    candidates.sort(key=lambda pair: pair[0])
    if len(candidates) > 1 and candidates[1][0] - candidates[0][0] <= TOL:
        raise ValueError("Ambiguous nearest face. Move the point away from the edge")
    return candidates[0][1]


def axis(v, plane, frames):
    if v.raw["hole_direction"] == "Along vector":
        frame = frames.get(v.raw["direction"])
        if not frame:
            raise ValueError("Select a direction axis")
        direction = Vector(*frame.z)
    else:
        direction = -Vector(*plane.z)
    return -direction if v.flag("reverse") else direction


def entry_at(body, v, plane, frames, point):
    direction = axis(v, plane, frames)
    span = body.BoundBox.DiagonalLength + 1
    if v.raw["hole_face"]:
        entry = point
    elif v.flag("project_point"):
        reach = (point - body.BoundBox.Center).Length + span
        hits = body.section(Part.makeLine(point - direction * span, point + direction * reach))
        forward = [vertex_point(t) for t in hits.Vertexes
                   if direction.dot(vertex_point(t) - point) >= -TOL]
        if not forward:
            raise ValueError("Projection misses the target. Check the point and direction")
        entry = min(forward, key=direction.dot)
    else:
        entry = _nearest(body, point, v.positive("tolerance"))
    face, normal = _face(body, entry)
    if v.raw["hole_direction"] == "Normal to face":
        if not v.flag("project_point") and v.flag("reverse"):
            raise ValueError("Reverse needs projection to select the opposite approach")
        direction = -normal
    if direction.dot(normal) >= -1e-6:
        raise ValueError("The axis must enter the target. Check Reverse and the point")
    return entry, direction, span, face, normal


def _extra(face, normal, direction, radius):
    cosine = abs(direction.dot(normal))
    if isinstance(face.Surface, Part.Plane):
        if cosine < 1e-6:
            raise ValueError("The hole axis grazes a face")
        return radius * sqrt(max(0, 1 - cosine**2)) / cosine
    if isinstance(face.Surface, (Part.Cylinder, Part.Sphere)) and cosine > 1 - 1e-8:
        if radius >= face.Surface.Radius - TOL:
            raise ValueError("Keep the bore smaller than the curved support")
        return radius
    raise ValueError("Choose a plane or a normal entry on a cylinder or sphere")


def thread_inset(face, normal, direction, major):
    """Depth from the tangent plane to the first complete root annulus."""
    if normal.dot(direction) > -1 + 1e-9:
        raise ValueError("Choose a normal direction for a threaded opening")
    surface = face.Surface
    if isinstance(surface, Part.Plane):
        return 0
    if not isinstance(surface, (Part.Cylinder, Part.Sphere)):
        raise ValueError("Choose a planar, cylindrical or spherical thread support")
    radius = surface.Radius
    if major >= radius - TOL:
        raise ValueError("The thread major diameter must be smaller than the curved support")
    # Both surfaces have the same limiting circular section. Use the stable
    # form of the sagitta and avoid exact tangency of the envelope with stock.
    return major**2 / (radius + sqrt(radius**2 - major**2)) + 1e-4


def exit_inset(body, point, direction, major):
    face, normal = _face(body, point)
    return thread_inset(face, normal, -direction, major)


def trim_crossings(body, v, s, levels, face, normal, threaded):
    """Planar skew crossings and radial cuts need extra cutter travel at the rims."""
    start = _extra(face, normal, s.direction, s.radius)
    end = 0
    through = abs(s.shoulder - levels[-1]) <= TOL
    if through:
        exit_face, n = _face(body, s.entry + s.direction * s.shoulder)
        end = _extra(exit_face, n, s.direction, s.radius)
    if start <= TOL and end <= TOL:
        return
    if (len(levels) != 1 or v.raw["style"] != "Simple" or v.raw["relief"]
            or v.number("start_chamfer") or v.number("end_chamfer")):
        raise ValueError("Use a simple unchamfered hole across one angled or curved wall")
    if threaded:
        # Clearance for the pilot only. Thread limits use the larger root
        # diameter and the exact envelope check in Thread.machine.
        start = thread_inset(face, normal, s.direction, s.radius)
        if through:
            end = thread_inset(exit_face, n, -s.direction, s.radius)
    if start + end >= s.shoulder - TOL:
        raise ValueError("Reduce diameter or increase depth for a complete cylindrical wall")
    segment = Part.makeLine(s.entry - s.direction * start, s.entry + s.direction * (s.shoulder + end))
    for other in body.Faces:
        if other.isSame(face) or through and other.isSame(exit_face):
            continue
        if segment.distToShape(other)[0] <= s.radius + TOL:
            raise ValueError("The bore reaches a side face. Reduce diameter or move the point")
    if not through:
        # Do not let a blind hole turn into a partial breakthrough at its rim.
        floor = s.entry + s.direction * s.shoulder
        disk = Part.Face(Part.Wire(Part.makeCircle(s.radius, floor, s.direction)))
        if any(disk.distToShape(f)[0] <= TOL for f in body.Faces):
            raise ValueError("The blind floor reaches a face. Reduce depth or diameter")
    s.approach = start + 1e-4 if start > TOL and v.flag("extend_start") else 0
    s.overrun = end + 1e-4 if end > TOL else 0
    s.clipped = True
