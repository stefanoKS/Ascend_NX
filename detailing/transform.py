"""Rigid frame transfer, fixed-point scaling and separate pattern instances."""

from math import degrees, remainder, tau

from FreeCAD import Vector
import Part

from core.rigid import compose, inverse
from modeling.sections import placed, TOL
from .solids import volume


def move(body, v, source, destination):
    v.flag("copy")
    delta = tuple(v.number(k) for k in ("x", "y", "z"))
    angles = tuple(v.number(k, "angle") for k in ("rx", "ry", "rz"))
    transform = compose(destination.offset(delta, angles), inverse(source))
    old = body.Volume
    return volume(placed(body, transform), old)


def scale(body, factor, frame):
    if factor <= TOL:
        raise ValueError("Choose a positive scale factor")
    expected = body.Volume * factor**3
    body.scale(factor, Vector(*frame.o))
    return volume(body, expected)


def _instances(count, skip):
    if isinstance(skip, str):
        skip = skip.split(",") if skip.strip() else []
    if not isinstance(skip, (list, tuple)):
        raise ValueError("List skipped instance numbers, separated by commas")
    suppressed = set()
    for value in skip:
        text = str(value).strip()
        if not text.isdecimal() or not 2 <= int(text) <= count or int(text) in suppressed:
            raise ValueError(
                f"Choose distinct skipped instances from 2 to {count}. Instance 1 is the seed"
            )
        suppressed.add(int(text))
    if len(suppressed) == count - 1:
        raise ValueError("Retain at least one instance beyond the seed")
    return [i for i in range(count) if i + 1 not in suppressed]


def pattern(items, axis, v):
    stations = _instances(v.count("count", maximum=1000), v.raw["skip"])
    if v.raw["layout"] == "Linear":
        pitch = v.number("pitch")
        if abs(pitch) <= TOL:
            raise ValueError("Enter a nonzero pitch")

        def place(shape, i):
            shape.translate(Vector(*axis.z) * (pitch * i))
    elif v.raw["layout"] == "Circular":
        angle = v.number("angle", "angle")
        if any(
            abs(remainder(angle * (i - j), tau)) < 1e-9 for i in stations for j in stations if j < i
        ):
            raise ValueError("The angle repeats a station. Change the count or pitch angle")

        def place(shape, i):
            shape.rotate(Vector(*axis.o), Vector(*axis.z), degrees(angle * i))
    else:
        raise ValueError("Choose Linear or Circular layout")
    copies = []
    for i in stations:
        for item in items:
            shape = item.copy()
            if i:
                place(shape, i)
            copies.append(shape)
    return Part.makeCompound(copies)
