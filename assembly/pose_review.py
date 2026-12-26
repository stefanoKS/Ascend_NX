"""Compare solved rigid frames in one coordinate system."""

from math import acos, degrees, dist
from core.frames import dot


def difference(before, after):
    """Return translation in mm and turn in degrees, excluding solver roundoff."""
    shift = dist(before.o, after.o)
    basis = ((before.x, after.x), (before.y, after.y), (before.z, after.z))
    turned = any(dist(a, b) >= 1e-7 for a, b in basis)
    if shift < 1e-7 and not turned:
        return None
    cosine = (sum(dot(a, b) for a, b in basis) - 1) / 2
    return shift, degrees(acos(min(1.0, max(-1.0, cosine)))) if turned else 0.0
