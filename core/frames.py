"""Rigid reference frames. World positions in mm, computational angles in radians."""

from dataclasses import dataclass
from math import atan2, cos, degrees, hypot, isfinite, sin

ZERO = (0.0, 0.0, 0.0)
X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
EPS = 1e-9


def triple(v):
    if (
        not isinstance(v, (list, tuple))
        or len(v) != 3
        or not all(type(t) in (int, float) and isfinite(t) for t in v)
    ):
        raise ValueError("Expected three finite coordinates")
    return tuple(v)


def add(a, b):
    return triple(tuple(i + j for i, j in zip(a, b)))


def mul(a, s):
    return triple(tuple(i * s for i in a))


def sub(a, b):
    return add(a, mul(b, -1))


def dot(a, b):
    return sum(i * j for i, j in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(v, label="Direction", scale=1.0):
    n = hypot(*triple(v))
    if n <= max(EPS, scale * 1e-12) or not isfinite(n):
        raise ValueError(f"{label} is zero, coincident or too close to parallel")
    return mul(v, 1 / n)


def between(a, b, label):
    return unit(sub(b, a), label, max(hypot(*a), hypot(*b)))


def rotate(v, axis, radians):
    c = cos(radians)
    return add(add(mul(v, c), mul(cross(axis, v), sin(radians))), mul(axis, dot(v, axis) * (1 - c)))


@dataclass(frozen=True)
class Frame:
    o: tuple = ZERO
    x: tuple = X
    y: tuple = Y
    z: tuple = Z

    def __post_init__(self):
        for v in (self.o, self.x, self.y, self.z):
            triple(v)
        if (
            any(abs(hypot(*v) - 1) > EPS for v in (self.x, self.y, self.z))
            or abs(dot(self.x, self.y)) > EPS
            or hypot(*sub(cross(self.x, self.y), self.z)) > EPS
        ):
            raise ValueError("Frame must be orthonormal and right handed")

    def vector(self, local):
        i, j, k = triple(local)
        return add(add(mul(self.x, i), mul(self.y, j)), mul(self.z, k))

    def point(self, local):
        return add(self.o, self.vector(local))

    def local_vector(self, v):
        return tuple(dot(triple(v), a) for a in (self.x, self.y, self.z))

    def local_point(self, p):
        return self.local_vector(sub(triple(p), self.o))

    def offset(self, displacement, angles):
        # Fixed parent axes, X first, then Y, then Z.
        a = self.x
        b = self.y
        for axis, angle in zip((self.x, self.y, self.z), triple(angles)):
            a, b = rotate(a, axis, angle), rotate(b, axis, angle)
        return basis(self.point(displacement), a, b)

    def reversed(self):
        return Frame(self.o, self.x, mul(self.y, -1), mul(self.z, -1))

    def reflect(self, p):
        return sub(p, mul(self.z, 2 * dot(sub(p, self.o), self.z)))

    def plane_measure(self, other):
        sine = hypot(*cross(self.z, other.z))
        angle = degrees(atan2(sine, dot(self.z, other.z)))
        return (abs(dot(sub(self.o, other.o), self.z)) if sine <= EPS else 0.0, angle)


def basis(o, x, xy):
    x = unit(x, "X direction")
    z = unit(cross(x, unit(xy, "XY direction")), "XY direction relative to X")
    return Frame(triple(o), x, unit(cross(z, x)), z)


def along(o, z):
    z = unit(z)
    # Choose a well-conditioned perpendicular, even at the poles.
    x = unit(cross(min((Y, Z, X), key=lambda a: abs(dot(a, z))), z))
    return Frame(o, x, cross(z, x), z)


ABS = Frame()
SUBTYPES = {
    "O": "point",
    "X": "axis",
    "Y": "axis",
    "Z": "axis",
    "XY": "plane",
    "YZ": "plane",
    "ZX": "plane",
}


def children(f):
    x, y, z = f.x, f.y, f.z
    yz, zx = Frame(f.o, y, z, x), Frame(f.o, z, x, y)
    return {"O": Frame(f.o), "X": yz, "Y": zx, "Z": f, "XY": f, "YZ": yz, "ZX": zx}
