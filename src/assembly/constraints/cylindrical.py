"""Independent travel and clocking coordinates of one cylindrical joint."""

from dataclasses import dataclass
from math import atan2, cos, hypot, pi, sin, tau

from core.frames import Frame, cross, dot, sub
from .constraint_refs import resolve


COORDINATES = ("distance", "angle")
FIELDS = tuple(key + suffix for key in COORDINATES for suffix in ("", "_minimum", "_maximum"))


def station(state, vector, center):
    """Keep the axis clocking, but measure travel at the selected point or rim."""
    if center is None:
        return vector
    if not isinstance(center, str) or not center:
        raise ValueError("Select a center on the joint axis")
    origin = resolve(state, center).o
    if hypot(*cross(sub(origin, vector.o), vector.z)) > 1e-7:
        raise ValueError("Select a center on the joint axis")
    return Frame(origin, vector.x, vector.y, vector.z)


def clocking(f, b):
    return atan2(dot(f.x, b.y), dot(f.x, b.x))


@dataclass(frozen=True)
class Travel:
    value: float | None
    minimum: float | None
    maximum: float | None
    angular: bool

    @property
    def bounded(self):
        return self.value is None and (self.minimum is not None or self.maximum is not None)

    def project(self, current):
        """Find the nearest admitted coordinate, including ranges crossing ±180°."""
        if self.value is not None:
            return self.value
        if self.angular and self.bounded:
            # No revolution counter is stored in a rigid pose. A single stop
            # uses the signed principal interval. Two stops define the branch.
            lo = -pi if self.minimum is None else self.minimum
            hi = pi if self.maximum is None else self.maximum
            current += tau * round(((lo + hi) * 0.5 - current) / tau)
            return max(lo, min(hi, current))
        if self.minimum is not None:
            current = max(self.minimum, current)
        if self.maximum is not None:
            current = min(self.maximum, current)
        return current

    def error(self, current, mobility):
        # At a single stop travel remains possible in the opposite direction.
        # Keep both scalar rows in the Jacobian to preserve per-relation indices.
        if mobility and self.value is None:
            return 0.0
        delta = current - self.project(current)
        return atan2(sin(delta), cos(delta)) if self.angular else delta


def _travel(record, q, key):
    angular = key == "angle"

    def read(field):
        if field not in record:
            return None
        try:
            return q.read(record[field], "angle" if angular else "length")
        except ValueError as exc:
            raise ValueError(field.replace("_", " ").capitalize() + " · " + str(exc)) from exc

    value, lo, hi = read(key), read(key + "_minimum"), read(key + "_maximum")
    if lo is not None and hi is not None:
        if lo > hi:
            raise ValueError(key.capitalize() + " lower limit exceeds its upper limit")
        if angular and hi - lo > tau + 1e-12:
            raise ValueError("Choose an angle range of at most one revolution")
        if lo == hi and value is None:
            value = lo
    elif angular and (lo is not None or hi is not None):
        limit = lo if lo is not None else hi
        if abs(limit) > pi:
            raise ValueError("Use two angle limits for travel outside −180° to 180°")
        if value is None and (lo == pi or hi == -pi):
            value = limit
    if value is not None and (
        lo is not None and value < lo - 1e-12 or hi is not None and value > hi + 1e-12
    ):
        raise ValueError(key.capitalize() + " driving value is outside the joint limits")
    return Travel(value, lo, hi, angular)


def travels(record, q):
    if record.get("lock") or record.get("motion") or record.get("about"):
        raise ValueError("Set the distance and angle on the cylindrical joint itself")
    return _travel(record, q, "angle"), _travel(record, q, "distance")


def row(record, q, a, b):
    angle, distance = travels(record, q)
    if angle.bounded or distance.bounded:
        return ("Cylindrical", a, b, angle, distance, False)
    # Exact equality cases reuse the existing rank and rigid-loop propagation.
    if angle.value is not None:
        kind = "Rigid" if distance.value is not None else "Slide"
    else:
        kind = "Hinge" if distance.value is not None else "Coaxial"
    return (kind, a, b, angle.value or 0.0, distance.value or 0.0, False)


def errors(f, b, angle, distance, mobility):
    delta = sub(f.o, b.o)
    return (
        *sub(f.z, b.z),
        *cross(delta, b.z),
        distance.error(dot(delta, b.z), mobility),
        angle.error(clocking(f, b), mobility),
    )
