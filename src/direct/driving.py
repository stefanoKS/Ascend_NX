"""Drive wall positions and local cylinder axes in definition coordinates."""

from dataclasses import dataclass
from math import atan2, pi, remainder
from FreeCAD import Vector
import Part

from core.cad_values import axis, center, center_of_mass
from modeling.sections import TOL
from .details import detail, _wall
from .planes import normal, datum, planar_edit, shift_planes
from .reuse import repeat
from .seeds import cylinder_kind, resolve
from .face_edit import resize

OPERATIONS = ("linear_dimension", "radial_dimension", "angular_dimension")
ORIENTATIONS = ("Automatic", "Along axis")
SIZES = ("Radius", "Diameter")
ANGLES = ("Rotation", "From reference")


@dataclass(frozen=True)
class Span:
    fixed: Vector
    direction: Vector
    distance: float
    moving_wall: bool

    def end(self, value):
        return self.fixed + self.direction * value


def cylinder(f):
    if isinstance(f.Surface, Part.Plane):
        return None
    if not isinstance(f.Surface, Part.Cylinder) or cylinder_kind(f) not in ("Bore", "Outer"):
        raise ValueError("Pick a planar wall or complete cylindrical face")
    if abs(f.ParameterRange[1] - f.ParameterRange[0] - 2 * pi) > TOL:
        raise ValueError("Choose a cylindrical wall without a split")
    return axis(f.Surface)


def axis_point(f, direction):
    p = center(f.Surface)
    return p + direction * direction.dot(center_of_mass(f) - p)


def span(face, ref, values, frames):
    """A fixed point and a unit line. Cylinder centers are projected onto the same section."""
    a, b = cylinder(face), cylinder(ref)
    projected = values.raw.get("orientation", "Automatic")
    if projected not in ORIENTATIONS:
        raise ValueError("Choose the dimension orientation")
    guide = Vector(*datum(frames, values, "axis").z) if projected == "Along axis" else None
    p = axis_point(face, a) if a is not None else center_of_mass(face)
    if a is not None and b is not None:
        if a.cross(b).Length > TOL:
            raise ValueError("Choose parallel cylinder axes")
        fixed = axis_point(ref, b)
        fixed = fixed + b * b.dot(p - fixed)
        delta = p - fixed
        if guide is None:
            if delta.Length <= TOL:
                raise ValueError("Choose distinct axes to measure the spacing")
            line = delta / delta.Length
        else:
            if abs(guide.dot(a)) > TOL:
                raise ValueError("Choose a direction perpendicular to the cylinder axes")
            line = guide
        signed = delta.dot(line)
        # The witness on the moving wall's centerline keeps the transverse offset.
        fixed = p - line * signed
    else:
        wall = ref if a is not None else face
        n = normal(wall)
        if a is None and b is None:
            if n.cross(normal(ref)).Length > TOL:
                raise ValueError("Choose two parallel walls")
            origin = center_of_mass(ref)
        else:
            direction = a if a is not None else b
            if abs(n.dot(direction)) > TOL:
                raise ValueError("Choose an axis parallel to the selected wall")
            origin = axis_point(ref, b) if b is not None else center_of_mass(ref)
        if guide is not None and guide.cross(n).Length > TOL:
            raise ValueError("Use a direction normal to the wall")
        line = n if guide is None else guide
        signed = (p - origin).dot(line)
        fixed = origin if b is not None else p - line * signed
    if abs(signed) <= TOL and guide is None:
        raise ValueError("Choose a direction for a zero projected spacing")
    if signed < -TOL:
        line = -line
    return Span(fixed, line, abs(signed), a is None)


def selected(body, face, ref, v):
    others = v.raw.get("companions", [])
    if not isinstance(others, (list, tuple)) or len(others) > 255:
        raise ValueError("Choose at most 255 additional details")
    faces = [face]
    for key in others:
        item = resolve(body, key)
        if any(f.isSame(item) for f in faces) or (ref is not None and ref.isSame(item)):
            raise ValueError("Choose each moving detail once and exclude the fixed face")
        faces.append(item)
    return faces


def linear(body, face, ref, v, frames):
    s = span(face, ref, v, frames)
    shift = v.positive("distance") - s.distance
    group = selected(body, face, ref, v)
    if s.moving_wall:
        if len(group) > 1:
            raise ValueError("Select a bore or boss to move several details together")
        if abs(shift) <= TOL:
            return body
        delta = s.direction * shift
        result = shift_planes(body, [face], delta)
        if normal(face).dot(delta) * (result.Volume - body.Volume) <= 0:
            raise ValueError("The displacement would collapse or reverse the solid")
        return result
    for other in group:
        line = cylinder(other)
        if line is None or abs(line.dot(s.direction)) > TOL:
            raise ValueError("Additional details need axes perpendicular to the travel direction")
    if abs(shift) <= TOL:
        return body
    return repeat("group_faces", body, group, v, frames, s.direction * shift)


def signed_angle(face, ref, axis_frame):
    z = Vector(*axis_frame.z)
    n, r = normal(face), normal(ref)
    if max(abs(r.dot(z)), abs(n.dot(z))) > TOL:
        raise ValueError("Select an axis parallel to both planes")
    return atan2(z.dot(r.cross(n)), r.dot(n))


def angular(body, face, ref, v, frames):
    method = v.raw.get("angle_type", "Rotation")
    if method == "Rotation":
        return planar_edit("angular_dimension", body, face, None, v, frames)
    if method != "From reference" or ref is None:
        raise ValueError("Choose a fixed plane and a signed angle")
    current = signed_angle(face, ref, datum(frames, v, "axis"))
    target = v.number("angle", "angle")
    if abs(target) > pi + 1e-10:
        raise ValueError("Enter a signed reference angle from -180 to 180 degrees")
    turn = remainder(target - current, 2 * pi)
    if abs(turn) < 1e-10:
        return body
    if abs(turn) >= pi - 1e-10:
        raise ValueError("Choose a smaller rotation than a half turn")
    from modeling.sections import Inputs

    vals = Inputs({**v.raw, "angle": f"{turn:.17g} rad"}, v.q)
    return planar_edit("angular_dimension", body, face, None, vals, frames)


def radial(body, face, v):
    from modeling.sections import Inputs

    mode = v.raw.get("size_type", "Radius")
    if mode not in SIZES:
        raise ValueError("Choose radius or diameter")
    radius = v.positive("diameter") / 2 if mode == "Diameter" else v.positive("radius")
    group = selected(body, face, None, v)
    changed = []
    for wall in group:
        if cylinder(wall) is None:
            raise ValueError("Choose a complete cylindrical wall")
        if len(group) > 1 and cylinder_kind(wall) != "Bore":
            raise ValueError("Select only bores when sizing several cylinders")
        _wall(wall)
        if abs(wall.Surface.Radius - radius) > TOL:
            changed.append(wall)
    if not changed:
        return body
    vals = Inputs({"radius": f"{radius:.17g} mm", "diameter": f"{2 * radius:.17g} mm"}, v.q)
    if len(changed) == 1:
        return detail(body, changed[0], "radial_dimension", vals)
    return resize(body, changed, vals)
