"""Finite wall pairs and explicit thickness from one oriented skin."""

import Part

from core.cad_values import axis, center, center_of_mass
from modeling.advanced import between, _support
from modeling.sections import Inputs, TOL
from modeling.surfaces import _checked


def _span(first, second):
    a, b = first.Surface, second.Surface
    if isinstance(a, Part.Plane) and isinstance(b, Part.Plane):
        n, m = first.normalAt(0, 0), second.normalAt(0, 0)
        if n.cross(m).Length <= TOL:
            return abs((center_of_mass(second) - center_of_mass(first)).dot(n))
    elif isinstance(a, Part.Cylinder) and isinstance(b, Part.Cylinder):
        if (
            axis(a).cross(axis(b)).Length <= TOL
            and axis(a).cross(center(a) - center(b)).Length <= TOL
        ):
            return abs(a.Radius - b.Radius)
    raise ValueError("Choose parallel planar faces or two full coaxial cylinders")


def _automatic(body, first, v):
    if len(body.Solids) != 1:
        raise ValueError("Automatic pairing needs a single solid")
    matches = []
    for face in body.Faces:
        if face.isSame(first):
            continue
        try:
            distance = _span(first, face)
            if distance <= TOL:
                continue
            if isinstance(first.Surface, Part.Plane):
                n = first.normalAt(0, 0)
                if (
                    n.dot(face.normalAt(0, 0)) > -1 + TOL
                    or n.dot(center_of_mass(face) - center_of_mass(first)) >= -TOL
                ):
                    continue
            elif first.Orientation == face.Orientation:
                continue
            # Check the actual bounded overlap. Parallel but disjoint supports are irrelevant.
            between(first, face, "mid_surface", Inputs({"override_thickness": False}, v.q))
        except ValueError:
            continue
        matches.append(face)
    if len(matches) != 1:
        raise ValueError("No unique opposing wall. Choose Pair and pick the second face.")
    return matches[0]


def mid(target, base, v):
    raw = v.raw
    first = _support(target, raw["face"])
    fraction = v.number("ratio", None) / 100
    if not 0 < fraction < 1:
        raise ValueError("Locate the sheet strictly between 0 and 100 percent")
    if raw["method"] == "From face":
        distance = v.positive("thickness") * fraction * (1 if v.flag("reverse") else -1)
        if isinstance(first.Surface, Part.Plane):
            return _checked(first.translated(first.normalAt(0, 0) * distance))
        if isinstance(first.Surface, Part.Cylinder):
            sign = -1 if first.Orientation == "Reversed" else 1
            if first.Surface.Radius + sign * distance <= TOL:
                raise ValueError("Thickness reaches the cylinder axis")
            result = first.makeOffsetShape(distance, TOL)
            if len(result.Faces) != 1 or not isinstance(result.Faces[0].Surface, Part.Cylinder):
                raise ValueError("Choose a cylindrical face with an uninterrupted offset")
            return _checked(result.Faces[0])
        raise ValueError("Offset a planar or cylindrical face")
    if raw["method"] == "Automatic":
        other = _automatic(target, first, v)
    elif raw["method"] == "Pair":
        other = _support(base, raw["face2"])
    else:
        raise ValueError("Choose Pair, Automatic or From face")
    span = _span(first, other)
    if span <= TOL:
        raise ValueError("Choose two separated faces")
    if v.flag("override_thickness"):
        span = v.positive("thickness")
    adjusted = Inputs(
        dict(override_thickness=True, thickness=f"{2 * fraction * span:.16g} mm"), v.q
    )
    return between(first, other, "mid_surface", adjusted)
