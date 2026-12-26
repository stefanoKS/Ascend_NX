"""Reference-point clipping and face-normal alignment for part patterns."""

from itertools import product
from math import atan2, ceil, floor, hypot, pi, sqrt
from FreeCAD import Vector
import Part

from core.cad_values import bounds, point
from core.frames import Frame, add, cross, dot, mul, rotate, sub, unit
from core.geometry_datums import face_by_token
from modeling.curves import wire
from modeling.sections import TOL


def _support(shapes, key, kind, token=""):
    shape = shapes.get(key)
    if shape is None:
        raise ValueError("Choose the pattern boundary")
    if kind == "Face":
        if not shape.Faces:
            raise ValueError("Choose a boundary face or a sheet")
        return face_by_token(shape, token)
    loop = wire(shape, "Boundary")
    if not loop.isClosed():
        raise ValueError("Use a closed planar boundary curve")
    loop.check(True)
    face = Part.Face(loop)
    if not isinstance(face.Surface, Part.Plane) or not face.isValid():
        raise ValueError("Use a simple planar boundary curve")
    return face


class Boundary:
    def __init__(self, v, shapes, axis):
        raw = v.raw
        self.mode = raw["boundary"]
        if self.mode not in ("Face", "Curve", "Exclude"):
            raise ValueError("Select a boundary method")
        if raw["layout"] in ("General", "Reference", "Along Curve"):
            raise ValueError("This layout does not support a boundary")
        self.face = _support(shapes, raw.get("other"), self.mode, raw.get("face_key", ""))
        self.inner = (_support(shapes, raw["tool"], "Curve")
                      if raw.get("tool") and self.mode != "Exclude" else None)
        self.margin = v.number("margin") if "margin" in raw else 0.
        self.internal = v.flag("inner_margin")
        self.follow = v.flag("follow_face")
        if self.follow and self.mode != "Face":
            raise ValueError("Choose a face boundary to follow the surface")
        self.axis = axis
        self.projection = raw.get("projection", "Face normal")
        if self.projection not in ("Face normal", "Pattern normal", "Vector"):
            raise ValueError("Choose the projection direction")

    def grid(self, v, pivot):
        """Bound the lattice in its own plane before doing exact face tests."""
        if self.mode == "Exclude" or not isinstance(self.face.Surface, Part.Plane):
            raise ValueError("Simplified fill needs a planar face or boundary curve")
        style = v.raw.get("grid", "Square")
        if style not in ("Square", "Triangle", "Diamond"):
            raise ValueError("Choose a fill lattice")
        normal = tuple(self.face.normalAt(0, 0))
        dx = self.axis.z
        x = unit(sub(dx, mul(normal, dot(dx, normal))), "Direction in boundary plane")
        angle = v.number("rotation_angle", "angle") if "rotation_angle" in v.raw else 0.
        x = rotate(x, normal, angle + (pi/4 if style == "Diamond" else 0))
        y = cross(normal, x)
        pitch = v.positive("pitch")
        dy = pitch * (sqrt(3)/2 if style == "Triangle" else 1)
        box = bounds(self.face)
        corners = [sub(p, pivot) for p in product((box.XMin, box.XMax), (box.YMin, box.YMax),
                                                   (box.ZMin, box.ZMax))]
        def limits(axis, step):
            pad = max(-self.margin, 0)
            coords = [dot(axis, p) for p in corners]
            return range(floor((min(coords)-pad)/step)-1, ceil((max(coords)+pad)/step)+2)

        cols, rows = limits(x, pitch), limits(y, dy)
        if len(cols)*len(rows) > 12000:
            raise ValueError("Increase pitch to reduce the fill grid")
        entries = [(1, (0, 0, 0), 0)]
        for j in rows:
            for i in cols:
                if i == j == 0:
                    continue
                u = i + (0.5 if style == "Triangle" and j % 2 else 0.)
                delta = add(mul(x, u * pitch), mul(y, j * dy))
                xyz = add(pivot, delta)
                if not self._inside(self.face, self._project(self.face, xyz), self.margin):
                    continue
                if max(abs(i), abs(j)) >= 50000:
                    raise ValueError("Move the reference point closer to the fill region")
                # Reserve the same ID for a lattice site after a boundary edit.
                entries.append((10000000000 + (j+50000)*100000 + i+50000, delta, 0))
                if len(entries) > 1000:
                    raise ValueError("Use up to 1000 fill stations")
        if len(entries) < 2:
            raise ValueError("No copy fits inside the boundary")
        return len(entries), entries.__getitem__

    def radius_limit(self):
        if (self.mode == "Exclude" or not isinstance(self.face.Surface, Part.Plane)
                or abs(dot(tuple(self.face.normalAt(0, 0)), self.axis.z)) < 1-1e-8):
            raise ValueError("Use a planar fill boundary normal to the rotation axis")
        box = bounds(self.face)
        corners = product((box.XMin, box.XMax), (box.YMin, box.YMax), (box.ZMin, box.ZMax))
        # Only bound the candidate count here. Clipping still uses the exact face.
        return max(hypot(*cross(sub(p, self.axis.o), self.axis.z)) for p in corners) + max(-self.margin, 0)

    def _project(self, face, xyz, direction=None):
        seed = Vector(*xyz)
        if direction is not None:
            d = Vector(*direction)
            box = bounds(face)
            reach = (seed - Vector(box.XMin, box.YMin, box.ZMin)).Length + box.DiagonalLength + 1
            segment = Part.makeLine(seed - d*reach, seed + d*reach)
            hits = sorted(((point(v)-seed).Length, tuple(point(v)))
                          for v in face.section(segment).Vertexes)
            if not hits:
                return None
            if len(hits) > 1 and abs(hits[0][0] - hits[1][0]) <= TOL:
                raise ValueError("The boundary has two equally close projection hits")
            return hits[0][1]
        u, w = face.Surface.parameter(seed)
        return tuple(face.valueAt(u, w))

    def _inside(self, face, xyz, margin):
        probe = Part.Vertex(Vector(*xyz))
        inside = face.distToShape(probe)[0] <= TOL
        if abs(margin) <= TOL:
            return inside
        rim = face.OuterWire
        distance = rim.distToShape(probe)[0]
        if margin < 0 and not inside:
            return distance <= -margin + TOL
        if inside and self.internal:
            distance = min(w.distToShape(probe)[0] for w in face.Wires)
        return inside and distance + TOL >= margin

    def apply(self, frame, pivot, frames, raw):
        xyz = frame.point(pivot)
        direction = None
        if self.follow and self.projection == "Vector":
            vector = frames.get(raw.get("direction"))
            if not vector:
                raise ValueError("Select a projection vector")
            direction = vector.z
        elif self.follow and self.projection == "Pattern normal":
            direction = self.axis.z
            if raw["layout"] == "Linear":
                row = frames.get(raw["axis2"])
                if not row:
                    raise ValueError("Select a second direction to define the pattern plane")
                direction = unit(cross(direction, row.z), "Pattern plane normal")
        p = self._project(self.face, xyz, direction)
        if p is None:
            return None
        outside = self.mode == "Exclude"
        if self._inside(self.face, p, -self.margin if outside else self.margin) == outside:
            return None
        if self.inner and self._inside(self.inner, self._project(self.inner, xyz),
                                       -self.margin if self.internal else 0):
            return None
        if not self.follow:
            return frame
        u, w = self.face.Surface.parameter(Vector(*p))
        normal = tuple(self.face.normalAt(u, w))
        turn = cross(frame.z, normal)
        angle = atan2(hypot(*turn), dot(frame.z, normal))
        axis = unit(turn) if hypot(*turn) > TOL else frame.x
        oriented = Frame((0, 0, 0), *(rotate(vec, axis, angle) for vec in (frame.x, frame.y, frame.z)))
        return Frame(sub(p, oriented.vector(pivot)), oriented.x, oriented.y, oriented.z)
