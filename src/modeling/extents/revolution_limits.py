"""Angles from the section meridian to either radial datum limit."""

from math import atan2, degrees, pi, tau
from FreeCAD import Vector
import Part

from core.cad_values import center_of_mass
from core.feature_inputs import section_center
from core.frames import Frame
from core.topology import all_planes
from .extrusion_limits import projected
from modeling.limits import STOPS
from modeling.sections import TOL


def axis_frame(args, frames):
    """Resolve the direction and optional associative point for the sweep and its Axis."""
    axis = frames.get(args.get("axis", "ABS.Z"))
    if not axis:
        raise ValueError("Choose an axis or a plane normal")
    if not args.get("origin"):
        return axis
    point = frames.get(args["origin"])
    if not point:
        raise ValueError("Choose a point on the rotation axis")
    return Frame(point.o, axis.x, axis.y, axis.z)


def _radial(section, axis):
    pivot = Vector(*axis.o)
    direction = Vector(*axis.z)
    r = Vector(*section_center(section)) - pivot
    r = r - direction * r.dot(direction)
    if r.Length <= TOL:
        raise ValueError("The section must lie on one side of the revolution axis")
    r.normalize()
    t = direction.cross(r)
    # Use the whole trimmed curve. Checking vertices alone misses arcs that
    # cross the axis and splines that leave the selected meridian.
    low, high = projected(section, pivot, t)
    if max(abs(low), abs(high)) > 1e-6 or projected(section, pivot, r)[0] < -1e-6:
        raise ValueError("A selected angle requires a radial section on one side of the axis")
    return r, t


def _turn(n, r, t, sign):
    theta = (sign * atan2(-n.dot(r), n.dot(t))) % pi
    return pi if min(theta, pi - theta) < 1e-9 else theta


def _bounded(section, axis, faces, sign, solid, body=None):
    """Choose the actual radial half-plane and require complete cap coverage."""
    r, t = _radial(section, axis)
    z, pivot = Vector(*axis.z), Vector(*axis.o)
    source = section.copy().makeWires("Radial")
    if solid:
        if not all(w.isClosed() for w in source.Wires):
            raise ValueError("Close the section or choose Sheet before selecting the limit")
        source = Part.makeFace(source.Wires, "Part::FaceMakerBullseye")
    measure = "Area" if solid else "Length"
    candidates = []
    for face in faces:
        if not isinstance(face.Surface, Part.Plane):
            continue
        n = face.normalAt(0, 0)
        if abs(n.dot(z)) > 1e-8 or abs(n.dot(center_of_mass(face) - pivot)) > TOL:
            continue
        theta = _turn(n, r, t, sign)
        candidates.extend([(theta, face), (theta + pi, face)])
    for theta, face in sorted(candidates, key=lambda pair: pair[0]):
        cap = source.copy()
        cap.rotate(pivot, z, degrees(sign * theta))
        if getattr(cap.common(face), measure) <= TOL:
            continue
        if getattr(cap.cut(face), measure) > TOL:
            raise ValueError("The radial face only partly covers the section")
        if body is not None and body.Solids:
            sweep = source.revolve(pivot, z * sign, min(360, degrees(theta)))
            size = "Volume" if solid else "Area"
            overlap = getattr(sweep.common(body), size)
            if TOL < overlap < getattr(sweep, size) - TOL:
                raise ValueError("Another surface intervenes before the radial limit")
        return sign * theta
    raise ValueError("Choose a radial face containing the axis and covering the section")


def angles(v, section, axis, frames, shapes=None):
    raw = v.raw
    limit = raw["limit"]
    start_mode = raw["start_limit"]
    if limit not in STOPS or start_mode not in ("Value", "Until Selected"):
        raise ValueError("Choose angular limits for Revolve")

    def selected(key, offset, sign):
        ref = raw[key]
        owner, _, tag = ref.partition(".")
        body = (shapes or {}).get(owner)
        if body is not None and body.Faces and (not tag or v.flag("bounded_limits")):
            faces = ([face for name, _, face in all_planes(body) if name == tag]
                     if tag else body.Faces)
            theta = _bounded(section, axis, faces, sign, raw["output"] == "Solid",
                             None if tag else body)
            return theta + v.number(offset, "angle")
        plane = frames.get(ref)
        if not plane:
            raise ValueError("Choose a radial limiting plane")
        n = Vector(*plane.z)
        if (
            abs(n.dot(Vector(*axis.z))) > 1e-8
            or abs(n.dot(Vector(*plane.o) - Vector(*axis.o))) > TOL
        ):
            raise ValueError("The radial limit plane must contain the selected axis")
        r, t = _radial(section, axis)
        return sign * _turn(n, r, t, sign) + v.number(offset, "angle")

    if limit == "Symmetric":
        end = v.number("end", "angle") / 2
        return -end, end
    start = (
        v.number("start", "angle")
        if start_mode == "Value"
        else selected("start_ref", "start_offset", -1)
    )
    if limit == "Until Selected":
        end = selected("end_plane", "limit_offset", 1)
    else:
        end = v.number("end", "angle") + (start if limit == "From Start" else 0)
    if abs(end - start) > tau + 1e-12:
        raise ValueError("The two angles must span at most one turn")
    return start, end
