"""Exact ply solids on planes and uncrossed constant-radius cylindrical patches."""

from math import cos, degrees, sin, tau
from FreeCAD import Vector
import Part

from core.cad_values import axis, center, center_of_mass, point
from core.frames import Frame, X, Y, cross, dot, mul, sub, unit
from core.rigid import inverse
from modeling.sections import placed
from .layup import EPS


def _direction(inputs, frames):
    key = inputs.raw["axis"]
    if not key:
        return None
    if key not in frames:
        raise ValueError("Reselect the rosette reference axis")
    return frames[key].z


def _profile(face, shape, n):
    if shape is None or shape.Faces or not shape.Edges:
        raise ValueError("Select a closed coplanar sketch or curve")
    wires = shape.copy().makeWires("Ply").Wires
    if not wires or any(not w.isClosed() for w in wires):
        raise ValueError("Close every ply boundary loop")
    profile = Part.makeFace(wires, "Part::FaceMakerBullseye")
    profile.check(True)
    if len(profile.Faces) != 1 or not isinstance(profile.Faces[0].Surface, Part.Plane):
        raise ValueError("Use a single planar boundary with optional holes")
    patch = profile.Faces[0]
    if (
        n.cross(patch.normalAt(0, 0)).Length > EPS
        or abs(n.dot(center_of_mass(patch) - center_of_mass(face))) > EPS
    ):
        raise ValueError("Place the ply boundary on the selected tool face")
    return _single(face.common(profile))


def _single(region):
    if region.isNull() or not region.isValid() or len(region.Faces) != 1 or region.Area <= EPS:
        raise ValueError("Ply boundary must cover one continuous region on the tool face")
    return region.Faces[0]


class Planar:
    kind = "Plane"

    def __init__(self, face, v, frames, shapes):
        if v.flag("sector"):
            raise ValueError("Use a cylindrical tool for angular coverage")
        n = face.normalAt(0, 0)
        if v.flag("reverse"):
            n = -n
        self.n = n
        boundary = v.raw["profile"]
        region = _profile(face, shapes.get(boundary), n) if boundary else face
        z = tuple(n)
        primary = _direction(v, frames) or (X if abs(dot(X, z)) < 0.99 else Y)
        x = unit(sub(primary, mul(z, dot(primary, z))), "In-plane rosette axis")
        self.frame = Frame(tuple(center_of_mass(region)), x, cross(z, x), z)
        self.region = placed(region.copy(), inverse(self.frame))
        self.bounds = self.region.optimalBoundingBox(False)
        self.rotation = v.number("rotation", "angle")

    def ply(self, spec, level):
        b = self.bounds
        trim = spec.offset
        region = self.region
        if trim:
            if b.XLength <= trim * 2 + EPS:
                raise ValueError("End trims consume the ply")
            box = Part.makeBox(
                b.XLength - 2 * trim, b.YLength + 2, 2, Vector(b.XMin + trim, b.YMin - 1, -1)
            )
            region = _single(region.common(box))
        low = placed(region.copy(), self.frame).translated(level * self.n)
        solid = low.extrude(spec.thickness * self.n)
        top = low.translated(spec.thickness * self.n)
        a = spec.angle + self.rotation
        direction = self.frame.vector((cos(a), sin(a), 0))
        box = region.optimalBoundingBox(False)
        start = tuple(point(low.Vertexes[0]))
        return dict(
            shape=solid,
            top=top,
            normal=tuple(self.n),
            direction=direction,
            start=start,
            end=tuple(Vector(*start) + spec.thickness * self.n),
            area=low.Area,
            length=box.XLength,
            width=box.YLength,
        )


class Cylindrical:
    kind = "Cylinder"

    def __init__(self, face, v, frames, shapes):
        if v.raw["profile"]:
            raise ValueError("Use angular limits on a cylindrical support")
        surface = face.Surface
        u0, u1, z0, z1 = face.ParameterRange
        self.radius = r = surface.Radius
        nominal = r * (z1 - z0) * (u1 - u0)
        if (
            len(face.Wires) != 1
            or nominal <= EPS
            or u1 - u0 > tau + EPS
            or abs(face.Area - nominal) > max(EPS, nominal * 1e-8)
        ):
            raise ValueError(
                "Use a cylindrical patch with straight ends, constant stations and no cutouts"
            )
        self.axis = axis(surface)
        self.origin = center(surface)
        self.start_u = u0
        self.sweep = u1 - u0
        self.z0, self.z1 = z0, z1
        self.face = face
        if v.flag("sector"):
            shift = v.number("start_angle", "angle")
            sweep = v.number("sweep_angle", "angle")
            if sweep <= EPS or sweep > tau + 1e-10:
                raise ValueError("Choose a coverage sweep up to one turn")
            if self.sweep < tau - EPS and (shift < -EPS or shift + sweep > self.sweep + EPS):
                raise ValueError("Angular coverage falls outside the selected cylinder")
            self.start_u = u0 + shift % tau
            self.sweep = sweep
        self.radial = self.radial_at(self.start_u)
        self.sign = 1 if face.normalAt(u0, z0).dot(self.radial_at(u0)) > 0 else -1
        if v.flag("reverse"):
            self.sign = -self.sign
        positive = face.tangentAt(u0, z0)[0]
        self.handed = 1 if self.axis.cross(self.radial_at(u0)).dot(positive) > 0 else -1
        ref = _direction(v, frames)
        if ref and self.axis.cross(Vector(*ref)).Length > EPS:
            raise ValueError(
                "Choose an axial rosette on a cylinder. Use spin to change the fiber angle"
            )
        self.rotation = v.number("rotation", "angle")

    def radial_at(self, u):
        vector = self.face.valueAt(u, self.z0) - self.origin
        return (vector - self.axis * vector.dot(self.axis)) / self.radius

    def ply(self, spec, level):
        lo, hi = self.z0 + spec.offset, self.z1 - spec.offset
        if hi - lo <= EPS:
            raise ValueError("End trims consume the ply")
        ra = self.radius + self.sign * level
        rb = ra + self.sign * spec.thickness
        if min(ra, rb) <= EPS:
            raise ValueError("Laminate reaches the cylinder axis")

        def point_at(z, r):
            return self.origin + self.axis * z + self.radial * r

        a, b, c, d = point_at(lo, ra), point_at(lo, rb), point_at(hi, rb), point_at(hi, ra)
        rectangle = Part.Face(Part.makePolygon([a, b, c, d, a]))
        solid = rectangle.revolve(
            self.origin, self.axis * self.handed, min(360, degrees(self.sweep))
        )
        direction_angle = spec.angle + self.rotation
        normal = self.sign * self.radial_at(self.start_u + self.sweep / 2)
        direction = self.axis * cos(direction_angle) + normal.cross(self.axis) * sin(
            direction_angle
        )
        length = hi - lo
        width = (ra + rb) / 2 * self.sweep
        return dict(
            shape=solid,
            normal=tuple(normal),
            direction=tuple(direction),
            area=length * width,
            length=length,
            width=width,
            start=tuple(a),
            end=tuple(b),
            cylinder=dict(
                axis=tuple(self.axis),
                origin=tuple(self.origin),
                radial=tuple(self.radial),
                handed=self.handed,
                sweep=self.sweep,
                lo=lo,
                hi=hi,
                radius=rb,
                sign=self.sign,
                angle=direction_angle,
            ),
        )
