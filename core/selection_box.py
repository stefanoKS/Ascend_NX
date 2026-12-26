"""Exact axis-aligned 3D selection in Work Part millimetres.

Use the current scene mapping and an ordered iterable of eligible owner,
owner:FaceN or owner:EdgeN IDs. The caller owns visibility, filters, scope
and the document revision. Rebuild the candidates after a model change.
Both operations raise ValueError for an unresolved candidate or bad input.
"""

from collections.abc import Mapping
from math import isfinite
import re

import Part
from FreeCAD import Vector

from modeling.sections import TOL, placed
from .frames import Frame, triple

_Corner = tuple[float, float, float]


def _items(entries, ids):
    """Resolve each occurrence independently and preserve local topology order."""
    if not isinstance(entries, Mapping) or isinstance(ids, (str, bytes)):
        raise ValueError("Supply scene entries and a sequence of candidate IDs")
    try:
        candidates = iter(ids)
    except TypeError as exc:
        raise ValueError("Supply a sequence of candidate IDs") from exc

    seen = set()
    validated = set()
    topology = {}
    for uid in candidates:
        if not isinstance(uid, str) or not uid or uid != uid.strip():
            raise ValueError("Choose valid scene IDs")
        if uid in seen:
            continue
        seen.add(uid)
        owner, separator, detail = uid.partition(":")
        entry = entries.get(owner)
        if not owner or not isinstance(entry, Mapping) or entry.get("id", owner) != owner:
            raise ValueError(f"{uid} is no longer in this scene")
        shape, frame = entry.get("shape"), entry.get("frame")
        if not isinstance(frame, Frame):
            raise ValueError(f"{owner} needs a Work Part placement")
        if entry.get("approximate") or not isinstance(shape, Part.Shape) or shape.isNull():
            raise ValueError(f"{owner} needs exact geometry")
        try:
            if separator:
                match = re.fullmatch(r"(Face|Edge)([1-9][0-9]*)", detail)
                if not match:
                    raise ValueError(f"Choose a current face or edge on {owner}")
                kind, number = match.groups()
                key = id(shape), kind
                if key not in topology:
                    topology[key] = shape.Faces if kind == "Face" else shape.Edges
                index = int(number) - 1
                if index >= len(topology[key]):
                    raise ValueError(f"{uid} no longer exists")
                shape = topology[key][index]

            # Compose the occurrence frame with the shape's own placement.
            # Only the private topology gets a new Placement. Share the
            # immutable curves and surfaces and leave out triangulation.
            work = placed(shape.copy(False, False), frame)
            # Entries and topology lists keep these wrappers alive for the
            # entire query. Rigid placement preserves definition validity.
            if id(shape) not in validated:
                if not work.isValid():
                    raise ValueError(f"{uid} has invalid geometry")
                validated.add(id(shape))
            box = work.optimalBoundingBox(False)  # ignore display triangulation
            low = (box.XMin, box.YMin, box.ZMin)
            high = (box.XMax, box.YMax, box.ZMax)
            if not all(isfinite(a) and isfinite(b) and a <= b for a, b in zip(low, high)):
                raise ValueError(f"{uid} has no finite extent")
        except (Part.OCCError, RuntimeError, ArithmeticError, IndexError) as exc:
            raise ValueError(f"Cannot resolve exact geometry for {uid}") from exc
        yield uid, work, low, high


def bounds(entries, ids) -> tuple[_Corner, _Corner]:
    """Return tight (lowXYZ, highXYZ) tuples. Points and sheets may have zero spans."""
    low = high = None
    for _, _, a, b in _items(entries, ids):
        low = a if low is None else tuple(map(min, low, a))
        high = b if high is None else tuple(map(max, high, b))
    if low is None:
        raise ValueError("Choose geometry to determine the box bounds")
    return low, high


def _volume(low, high):
    try:
        low, high = triple(low), triple(high)
        spans = tuple(b - a for a, b in zip(low, high))
        if not all(isfinite(d) and d > TOL for d in spans):
            raise ValueError("Each box dimension must exceed 1e-7 mm")
        volume = Part.makeBox(*spans, Vector(*low))
        if not volume.isValid():
            raise ValueError("Choose a valid 3D box")
        return low, high, volume
    except (Part.OCCError, RuntimeError, ArithmeticError) as exc:
        raise ValueError("Choose finite, ordered 3D box corners") from exc


def _intersects(shape, volume, center):
    # Boundary distance includes tangencies and intersections of lower
    # dimension that a solid Boolean common can discard.
    distance = volume.distToShape(shape)[0]
    if not isfinite(distance):
        raise ValueError("Cannot determine the distance to the selection box")
    if distance <= TOL:
        return True
    # Compound owners may contain solids. A box wholly in their material
    # need not meet a single face of the compound.
    return any(solid.isInside(center, TOL, True) for solid in shape.Solids)


def select_box(entries, ids, low, high, *, crossing=True, invert=False) -> tuple[str, ...]:
    """Return distinct candidate IDs in first-seen order, without modifying the scene.

    Containment includes the boundary. Crossing also accepts partial overlap
    and contact to OCCT linear precision (1e-7 mm). Invert complements the
    chosen test only within ids. Supply two finite XYZ triples in mm.
    All three spans must exceed 1e-7 mm, including for point-only scenes.
    """
    if type(crossing) is not bool or type(invert) is not bool:
        raise ValueError("Use Boolean crossing and inversion options")
    low, high, volume = _volume(low, high)
    center = Vector(*(a + (b - a) / 2 for a, b in zip(low, high)))
    result = []
    for uid, shape, a, b in _items(entries, ids):
        # Exact axis extrema prove containment or separation. Overlapping
        # extents alone cannot establish a crossing, e.g. inside a bore.
        hit = all(lo - TOL <= x and y <= hi + TOL for lo, hi, x, y in zip(low, high, a, b))
        if crossing and not hit and all(
            x <= hi + TOL and y >= lo - TOL for lo, hi, x, y in zip(low, high, a, b)
        ):
            try:
                hit = _intersects(shape, volume, center)
            except (Part.OCCError, RuntimeError, ArithmeticError, IndexError) as exc:
                raise ValueError(f"Cannot determine the intersection with {uid}") from exc
        if hit != invert:
            result.append(uid)
    return tuple(result)
