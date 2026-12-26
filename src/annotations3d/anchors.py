"""Resolve annotation targets by occurrence, output identity and geometric support."""

from math import acos, degrees, pi
from dataclasses import dataclass
from FreeCAD import Vector
import Part
from core.frames import ABS, along, children, dot
from core.topology import all_planes, axis_reference, display_name
from direct.seeds import cylinder_kind
from modeling.sections import placed

MEASURES = ("Length X", "Length Y", "Length Z", "Diameter", "Radius", "Distance", "Angle")
PAIRS = ("Distance", "Angle")
PLANES = ("Screen", "Face", "XY", "YZ", "ZX")


def output(model, target):
    path, sep, fid = target.partition("@")
    if not sep or path not in model.world:
        raise ValueError("Occurrence is missing or suppressed")
    built = model.at(path)
    if fid not in built.outputs:
        raise ValueError("Output was replaced, consumed or suppressed")
    return built, fid, built.shapes[fid]


def supports(model, target):
    built, fid, shape = output(model, target)
    yield "Body", "Whole body", shape
    for name, _, face in all_planes(shape):
        yield name, display_name(name), face
    groups = {}
    for face in shape.Faces:
        s = face.Surface
        if isinstance(s, Part.Cylinder):
            try:
                key = axis_reference(built, fid, face)
            except ValueError:
                continue
            tag = cylinder_kind(face)
            groups.setdefault(f"{tag}:{key}", []).append(face)
    for key, faces in groups.items():
        if len(faces) != 1:
            continue
        face = faces[0]
        center = ", ".join(f"{v:.5g}" for v in face.CenterOfMass)
        label = f"{key.partition(':')[0]} Ø{2 * face.Surface.Radius:.5g} at ({center})"
        yield key, label, face


def pick(model, target, element):
    if not element:
        return "Body"
    shape = output(model, target)[2]
    if (
        element.startswith("Face")
        and element[4:].isdecimal()
        and 1 <= int(element[4:]) <= len(shape.Faces)
    ):
        face = shape.Faces[int(element[4:]) - 1]
        for key, _, candidate in supports(model, target):
            if key != "Body" and face.isSame(candidate):
                return key
    raise ValueError("Choose an unambiguous plane or cylindrical wall")


@dataclass
class Anchor:
    target: str
    shape: object
    point: tuple
    face_frame: object = None


def anchor(model, target, support):
    shape = next((s for key, _, s in supports(model, target) if key == support), None)
    if shape is None:
        raise ValueError("Face is missing or ambiguous. Select its support again")
    if support == "Body":
        return Anchor(target, shape, tuple(shape.optimalBoundingBox(False).Center))
    if isinstance(shape.Surface, Part.Plane):
        # A face centroid may lie inside a through hole, so project onto the trimmed face.
        pt = shape.CenterOfMass
        if not shape.isInside(pt, 1e-7, True):
            _, pairs, _ = shape.distToShape(Part.Vertex(pt))
            if not pairs:
                raise ValueError("Unable to locate a leader point on this plane")
            pt = pairs[0][0]
        p = tuple(pt)
        return Anchor(target, shape, p, along(p, tuple(shape.normalAt(0, 0))))
    u, v, w, h = shape.ParameterRange
    coords = (u + 0.25 * (v - u), (w + h) / 2)
    p = tuple(shape.valueAt(*coords))
    if not shape.isInside(Vector(*p), 1e-7, True):
        _, pairs, _ = shape.distToShape(Part.Vertex(Vector(*p)))
        if not pairs:
            raise ValueError("Unable to locate a leader point on this cylinder")
        p = tuple(pairs[0][0])
        coords = shape.Surface.parameter(Vector(*p))
    return Anchor(target, shape, p, along(p, tuple(shape.normalAt(*coords))))


def axes(a, plane):
    if plane == "Screen":
        return None
    if plane == "Face":
        if a.face_frame is None:
            raise ValueError("Choose a face to orient the annotation plane")
        return a.face_frame
    return children(ABS)[plane]


def _path(a):
    return a.target.partition("@")[0]


def _extreme(shape, central, axis, span, sign):
    """Touch a real extremum even when the centre of the bounding face is empty."""
    if shape.isInside(Vector(*central), 1e-7, True):
        return tuple(central)
    corner = list(central)
    corner[axis] += span * sign
    points = []
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        corner[(axis + 1) % 3] = central[(axis + 1) % 3] + a * span
        corner[(axis + 2) % 3] = central[(axis + 2) % 3] + b * span
        points.append(Vector(*corner))
    plane = Part.Face(Part.makePolygon(points + points[:1]))
    _, pairs, _ = shape.distToShape(plane)
    if not pairs or abs(pairs[0][0][axis] - central[axis]) > 1e-5:
        raise ValueError("Choose a feature with measurable extents on this axis")
    return tuple(pairs[0][0])


def measurement(model, a, mode, other=None):
    """Return nominal millimetres or degrees and witnesses in each target's local frame."""
    s = a.shape
    if mode in MEASURES[:3]:
        i = "XYZ".index(mode[-1])
        b = s.optimalBoundingBox(False)
        low = list(b.Center)
        high = list(low)
        widths = (b.XLength, b.YLength, b.ZLength)
        low[i] -= widths[i] / 2
        high[i] += widths[i] / 2
        span = max(1, *widths)
        return widths[i], [
            (a.target, _extreme(s, p, i, span, d)) for p, d in ((low, -1), (high, 1))
        ]
    if mode in ("Diameter", "Radius"):
        if not isinstance(getattr(s, "Surface", None), Part.Cylinder):
            raise ValueError("Choose a cylindrical face for a radial dimension")
        u, v, w, h = s.ParameterRange
        center = Vector(*a.point)
        axis = s.Surface.Axis
        projected = s.Surface.Center + axis * axis.dot(center - s.Surface.Center)
        second = projected
        if mode == "Diameter":
            if v - u < 2 * pi - 1e-6:
                raise ValueError("Use radius on a partial cylinder")
            second = projected * 2 - center
        return s.Surface.Radius * (2 if mode == "Diameter" else 1), [
            (a.target, a.point),
            (a.target, tuple(second)),
        ]
    if other is None:
        raise ValueError("Pick two references")
    f1 = model.world[_path(a)]
    f2 = model.world[_path(other)]
    if mode == "Angle":
        if not all(isinstance(getattr(x.shape, "Surface", None), Part.Plane) for x in (a, other)):
            raise ValueError("Select two planar face normals")
        cosine = dot(f1.vector(a.face_frame.z), f2.vector(other.face_frame.z))
        return degrees(acos(max(-1, min(1, cosine)))), [
            (a.target, a.point),
            (other.target, other.point),
        ]
    world1 = placed(a.shape.copy(), f1)
    world2 = placed(other.shape.copy(), f2)
    distance, pairs, _ = world1.distToShape(world2)
    if not pairs:
        raise ValueError("Distance has no valid witnesses")
    p, q = pairs[0]
    return distance, [
        (a.target, f1.local_point(tuple(p))),
        (other.target, f2.local_point(tuple(q))),
    ]
