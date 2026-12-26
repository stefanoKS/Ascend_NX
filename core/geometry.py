"""Construction rules on resolved, dimension-checked reference values."""

from math import cos, hypot, pi, sin

from .constructions import (
    bisect_planes,
    closest_point,
    intersect_line_plane,
    intersect_lines,
    intersect_planes,
    orient,
    plane_axes,
    plane_axis_point,
    plane_normal,
    project_point,
    rotate_frame,
)
from .frames import (
    ABS,
    Frame,
    add,
    along,
    basis,
    between,
    children,
    cross,
    dot,
    mul,
    sub,
    unit,
)


def translated(f, displacement):
    return Frame(add(f.o, displacement), f.x, f.y, f.z)


def signed(v, value, switch):
    return -v[value] if v.get(switch, False) else v[value]


def angle(v):
    return signed(v, "angle", "flip_angle")


def distance(v):
    return signed(v, "distance", "flip_distance")


def three(a, b, c):
    return basis(a.o, between(a.o, b.o, "Second point / X"), between(a.o, c.o, "Third point / XY"))


def crossing(v):
    return intersect_line_plane(intersect_planes(v["plane"], v["other"]), v["last"])


def offset_frame(parent, displacement, angles, sequence="XYZ", order="translate"):
    f = parent
    for k, t in zip(sequence, angles, strict=True):
        f = rotate_frame(f, children(parent)[k], t)
    reference = parent if order == "translate" else f
    return translated(f, reference.vector(displacement))


def coordinate_system(mode, v, captured):
    if mode in ("snapshot", "view"):
        return captured
    if mode == "offset":
        return offset_frame(v["parent"], v["offset"], v["angles"], v["sequence"], v["order"])
    if mode == "rotate":
        return rotate_frame(v["parent"], v["axis"], angle(v))
    if mode == "copy":
        return v["parent"]
    if mode == "at_point":
        parent = v["parent"]
        return Frame(v["origin"].o, parent.x, parent.y, parent.z)
    if mode == "vector":
        return translated(v["parent"], mul(unit(v["direction"]), distance(v)))
    if mode == "three":
        return three(v["origin"], v["x"], v["xy"])
    if mode == "planes":
        return orient(
            crossing(v),
            mul(v["plane"].z, -1 if v["flip_primary"] else 1),
            mul(v["other"].z, -1 if v["flip_secondary"] else 1),
            "XY",
        )
    if mode == "plane_dir":
        normal = mul(v["plane"].z, -1 if v["flip_z"] else 1)
        p = project_point(v["origin"].o, v["plane"])
        return orient(p, normal, mul(v["vx"], -1 if v["flip_primary"] else 1), "Z" + v["lateral"])
    pos = v["base"] if mode == "directions" else v["origin"].o
    return orient(
        pos,
        mul(v["vx"], -1 if v["flip_primary"] else 1),
        mul(v["vxy"], -1 if v["flip_secondary"] else 1),
        v["pair"],
    )


def datum_point(mode, v, captured):
    if mode == "xyz":
        return v["parent"].point(v["xyz"])
    if mode == "wcs":
        return captured.point(v["xyz"])
    if mode == "between":
        p, q = v["first"].o, v["second"].o
        between(p, q, "Second point")
        return add(p, mul(sub(q, p), v["fraction"] / 100))
    if mode == "planes":
        return crossing(v)
    if mode == "axes":
        return intersect_lines(v["axis"], v["line"])
    if mode == "axis_plane":
        return intersect_line_plane(v["axis"], v["plane"])
    if mode == "on_axis":
        return v["axis"].point((0, 0, distance(v)))
    p = v["source"].o
    if mode == "existing":
        return p
    if mode == "mirror":
        return v["plane"].reflect(p)
    if mode == "project":
        return project_point(p, v["plane"])
    if mode == "closest":
        return closest_point(p, v["axis"])
    if mode == "rotate":
        return rotate_frame(Frame(p), v["axis"], angle(v)).o
    if mode == "vector":
        return add(p, mul(unit(v["direction"]), distance(v)))
    if mode == "offset":
        delta = v["offset"]
    else:
        radius, lon = v["radius"], v["longitude"]
        if radius < 0:
            raise ValueError("Radius must be nonnegative")
        if mode == "spherical":
            t = v["polar"]
            z = radius * cos(t)
            radius *= sin(t)
        else:
            z = v["rise"]
        delta = (radius * cos(lon), radius * sin(lon), z)
    return add(p, v["relative"].vector(delta))


def datum_axis(mode, v, captured):
    if mode in ("principal", "work"):
        parent = captured if mode == "work" else v["parent"]
        return children(parent)[v["principal"]]
    if mode == "intersection":
        return intersect_planes(v["plane"], v["other"])
    if mode == "rotate":
        return rotate_frame(v["axis"], v["pivot"], angle(v))
    if mode == "offset":
        return translated(v["axis"], v["relative"].vector(v["offset"]))
    if mode == "existing":
        return v["axis"]
    p = v["first"].o
    if mode == "two":
        vec = between(p, v["second"].o, "Second point")
    elif mode == "normal":
        vec = v["plane"].z
    elif mode == "parallel":
        vec = v["axis"].z
    elif mode == "perpendicular":
        vec = unit(cross(unit(v["vx"]), unit(v["vxy"])), "Two reference directions")
    elif mode == "foot":
        vec = between(p, closest_point(p, v["axis"]), "Point must lie off the axis")
    else:
        vec = v["direction"]
    return along(p, vec)


def support(mode, v, captured):
    if mode in ("principal", "work"):
        return children(captured if mode == "work" else v["parent"])[v["which"]]
    if mode == "view":
        return captured
    if mode == "coefficients":
        ref = ABS if v["reference"] == "ABS" else captured
        n = unit(v["coeff"], "Plane coefficients")
        return plane_normal(ref.point(mul(n, v["constant"] / hypot(*v["coeff"]))), ref.vector(n))
    if mode == "three":
        return three(v["first"], v["second"], v["third"])
    if mode == "two":
        p = v["first"].o
        return plane_normal(p, between(p, v["second"].o, "Second point"))
    if mode == "normal":
        return plane_normal(v["first"].o, v["normal"])
    if mode == "axis_point":
        return plane_axis_point(v["axis"], v["first"].o)
    if mode == "axes":
        return plane_axes(v["axis"], v["line"])
    if mode == "perpendicular":
        return plane_normal(v["first"].o, v["axis"].z)
    p = v["plane"]
    if mode == "through":
        a = v["axis"]
        return plane_normal(a.o, cross(a.z, p.z), a.z)
    if mode == "coincident":
        return p
    if mode == "offset":
        return translated(p, mul(p.z, distance(v)))
    if mode == "parallel":
        return Frame(v["first"].o, p.x, p.y, p.z)
    if mode == "angle":
        a = v["axis"]
        if v["angle_type"] == "value":
            return rotate_frame(p, a, angle(v))
        if abs(dot(a.z, p.z)) > 1e-9:
            raise ValueError("Choose a rotation axis parallel to the source plane")
        base = Frame(a.o, p.x, p.y, p.z)
        if v["angle_type"] == "parallel":
            return base
        return rotate_frame(base, a, -pi / 2 if v["flip_angle"] else pi / 2)
    other = v["other"]
    if mode == "bisector":
        return bisect_planes(p, other, v["alternate"])
    if hypot(*cross(p.z, other.z)) > 1e-9:
        raise ValueError("Other plane must be parallel. Use Bisector for crossing planes")
    if mode == "series":
        return Frame(add(p.o, mul(sub(other.o, p.o), v["factor"])), other.x, other.y, other.z)
    return translated(p, mul(p.z, dot(sub(other.o, p.o), p.z) / 2))


def construct(kind, mode, values, captured):
    if mode == "frozen":
        return captured
    if kind == "csys":
        return coordinate_system(mode, values, captured)
    if kind == "point":
        return Frame(datum_point(mode, values, captured))
    if kind == "axis":
        return datum_axis(mode, values, captured)
    plane = support(mode, values, captured)
    if "lift" in values:
        plane = translated(plane, mul(plane.z, signed(values, "lift", "flip_lift")))
    return plane


def position_wcs(mode, v, current, view):
    if mode == "rotate":
        return rotate_frame(current, v["axis"], angle(v))
    if mode == "local":
        return rotate_frame(current, children(current)[v["principal"]], angle(v))
    if mode == "move":
        return current.offset(v["offset"], v["angles"])
    if mode == "vector":
        return translated(current, mul(unit(v["direction"]), distance(v)))
    if mode == "align":
        return v["parent"]
    if mode == "plane":
        return v["plane"]
    if mode == "reset":
        return ABS
    if mode == "view":
        return Frame(current.o, view.x, view.y, view.z)
    if mode == "origin":
        return Frame(v["origin"].o, current.x, current.y, current.z)
    if mode == "three":
        return three(v["origin"], v["x"], v["xy"])
    if mode == "orient":
        return orient(v["origin"].o, v["vx"], v["vxy"], v["pair"])
    axis = v["side"]
    other = {"x": "z", "y": "z", "z": "x"}[axis]
    return orient(current.o, v["direction"], getattr(current, other), (axis + other).upper())
