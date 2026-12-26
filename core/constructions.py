"""Analytic datum constructions in part coordinates (mm and radians).

An axis follows its frame's Z direction. A plane uses Z as its directed
normal. Both extend infinitely, independent of the displayed patch.
"""

from math import hypot, isfinite, sumprod

from .frames import (
    EPS,
    Frame,
    add,
    along,
    basis,
    cross,
    dot,
    mul,
    rotate,
    sub,
    triple,
    unit,
)


def _length_tolerance(p, q):
    # Same absolute and part-scale limits as frames.between.
    return max(EPS, 1e-12 * max(hypot(*p), hypot(*q)))


def _stable_cross(u, v):
    # sumprod retains extra precision when the two products nearly cancel.
    # Otherwise a shallow crossing can appear skew after normalization.
    return tuple(sumprod((u[i], -u[j]), (v[j], v[i])) for i, j in ((1, 2), (2, 0), (0, 1)))


def orient(origin, first, second, pair):
    """Keep the first named axis fixed and project the second perpendicular to it."""
    if pair not in ("XY", "XZ", "YX", "YZ", "ZX", "ZY"):
        raise ValueError("Choose two different axes from X, Y and Z")
    i, j = pair
    u = unit(first, f"Primary {i} direction")
    v = unit(second, f"Secondary {j} direction")
    normal = unit(_stable_cross(u, v), f"{j} direction relative to {i}")
    axes = {i: u, j: unit(cross(normal, u))}
    # Rebuild the missing axis in cyclic order, including for reversed pairs.
    for missing, a, b in ("XYZ", "YZX", "ZXY"):
        if missing not in axes:
            axes[missing] = unit(cross(axes[a], axes[b]))
            break
    return Frame(triple(origin), axes["X"], axes["Y"], axes["Z"])


def plane_normal(origin, normal, hint=None):
    """A directed plane with an optional in-plane X reference."""
    if hint is None:
        return along(triple(origin), normal)
    return orient(origin, normal, hint, "ZX")


def project_point(p, plane):
    """Perpendicular foot on a plane."""
    p = triple(p)
    return sub(p, mul(plane.z, dot(sub(p, plane.o), plane.z)))


def closest_point(p, axis):
    """Perpendicular foot on a line."""
    return add(axis.o, mul(axis.z, dot(sub(triple(p), axis.o), axis.z)))


def intersect_line_plane(axis, plane):
    cosine = sumprod(axis.z, plane.z)
    if abs(cosine) <= EPS:
        raise ValueError("The axis is parallel to or lies in the plane")
    distance = sumprod(sub(plane.o, axis.o), plane.z) / cosine
    return add(axis.o, mul(axis.z, distance))


def _crossing(a, b, supports):
    direction = _stable_cross(a.z, b.z)
    sine = hypot(*direction)
    if sine <= EPS:
        raise ValueError(f"Parallel or coincident {supports} have no unique intersection")
    return mul(direction, 1 / sine), sine


def intersect_planes(a, b):
    """Anchor the intersection line at the point nearest the first plane's origin."""
    direction, sine = _crossing(a, b, "planes")
    # Stay in the first plane and travel perpendicular to the intersection.
    travel = cross(direction, a.z)
    distance = sumprod(sub(b.o, a.o), b.z) / sine
    origin = add(a.o, mul(travel, distance))
    if any(abs(sumprod(sub(origin, plane.o), plane.z)) > 1e-6 for plane in (a, b)):
        raise ValueError("Planes are too close to parallel to locate their intersection reliably")
    return basis(origin, a.z, travel)


def intersect_lines(a, b):
    normal, sine = _crossing(a, b, "axes")
    delta = sub(b.o, a.o)
    if abs(sumprod(delta, normal)) > _length_tolerance(a.o, b.o):
        raise ValueError("The axes are skew. Choose two coplanar axes")
    # Crossing the displacement with the second direction eliminates its parameter.
    distance = dot(_stable_cross(delta, b.z), normal) / sine
    return add(a.o, mul(a.z, distance))


def bisect_planes(a, b, alternate=False):
    """Bisect directed normals or give the unique midplane of parallel supports."""
    if hypot(*_stable_cross(a.z, b.z)) <= EPS:
        distance = dot(sub(b.o, a.o), a.z)
        if abs(distance) <= _length_tolerance(a.o, b.o):
            raise ValueError("Coincident planes have no unique bisector")
        return Frame(add(a.o, mul(a.z, distance / 2)), a.x, a.y, a.z)
    axis = intersect_planes(a, b)
    normal = sub(a.z, b.z) if alternate else add(a.z, b.z)
    return plane_normal(axis.o, normal, axis.z)


def plane_axis_point(axis, p):
    """Use the axis as X and point Y toward the off-axis point."""
    normal = _stable_cross(axis.z, sub(triple(p), axis.o))
    if hypot(*normal) <= _length_tolerance(axis.o, p):
        raise ValueError("Choose a point or parallel axis distinct from the first axis")
    return plane_normal(axis.o, normal, axis.z)


def plane_axes(a, b):
    """A plane through two distinct, coplanar axes."""
    if hypot(*_stable_cross(a.z, b.z)) <= EPS:
        return plane_axis_point(a, b.o)
    return orient(intersect_lines(a, b), a.z, b.z, "XY")


def rotate_frame(frame, axis, angle):
    """Rotate both position and orientation about the selected axis in part space."""
    if type(angle) not in (float, int) or not isfinite(angle):
        raise ValueError("Enter a finite rotation angle")

    def turn(vector):
        return rotate(vector, axis.z, angle)

    origin = add(axis.o, turn(sub(frame.o, axis.o)))
    return basis(origin, turn(frame.x), turn(frame.y))
