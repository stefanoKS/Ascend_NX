"""Analytic primitives with local coordinates, live datum inputs and circular edges."""

from dataclasses import dataclass
from math import pi, tan, hypot

import Part

from core.cad_values import axis, location
from core.frames import ABS, Frame, along, children, cross, dot, sub
from core.geometry_datums import edge_by_token
from core.rigid import pose, unpack
from .fields import DEFAULTS
from .sections import Inputs, TOL, placed


BLOCK = ("Origin and lengths", "Two points and height", "Diagonal points")
CONE = (
    "Diameters and height",
    "Diameters and half angle",
    "Base diameter, height and half angle",
    "Top diameter, height and half angle",
    "Two coaxial arcs",
)
CYLINDER = ("Axis, diameter and height", "Arc and height")
SPHERE = ("Center and diameter", "Arc")
METHODS = dict(block=BLOCK, cone=CONE, cylinder=CYLINDER, sphere=SPHERE)
_ARCS = (CONE[-1], CYLINDER[-1], SPHERE[-1])
_WORLD = {"ABS": ABS, **{"ABS." + key: f for key, f in children(ABS).items()}}


def _reference(raw, key, frames):
    value = raw.get(key)
    if value not in frames and value not in _WORLD:
        raise ValueError("Choose an available " + key.replace("_", " ") + " reference")
    return frames.get(value) or _WORLD[value]


def _arc(raw, source, edge, shapes):
    if not (key := raw.get(source)) or key not in shapes:
        raise ValueError("Choose a circular arc or circular edge")
    selected = edge_by_token(shapes[key], raw.get(edge, ""))
    curve = selected.Curve
    if not isinstance(curve, Part.Circle):
        raise ValueError("Select a circular edge or arc")
    return along(tuple(location(curve)), tuple(axis(curve))), curve.Radius * 2


def freeze(op, args, frames, shapes):
    """Capture input geometry as local pose values. Named dimensions stay editable."""
    args = dict(args)
    fixed = {}
    method = args.get("method", METHODS[op][0])
    if method in _ARCS:
        for name, edge in (("source", "arc_key"), ("second", "arc2_key")):
            if name == "second" and op != "cone":
                continue
            f, d = _arc(args, name, edge, shapes)
            fixed[name] = [pose(f), d]
            args.pop(name, None)
            args.pop(edge, None)
    else:
        args.setdefault("plane", "ABS.XY")
        for name in ("plane", "position", "end_ref", "direction"):
            if args.get(name):
                fixed[name] = pose(_reference(args, name, frames))
            args.pop(name, None)
    args["fixed_placement"] = fixed
    return args


def _shift(frame, point):
    return Frame(point, frame.x, frame.y, frame.z)


@dataclass(frozen=True)
class Size:
    base: Frame
    length: float = 0
    width: float = 0
    height: float = 0
    diameter: float = 0
    top: float = 0


def resolve(op, args, q, frames, shapes):
    raw = DEFAULTS[op] | args
    v = Inputs(raw, q)
    method = raw.get("method", METHODS[op][0])
    if method not in METHODS[op]:
        raise ValueError("Choose a valid construction method")
    fixed = raw.get("fixed_placement")
    if fixed is not None and (not isinstance(fixed, dict) or not fixed):
        raise ValueError("Invalid fixed placement")

    def ref(key):
        if fixed is None:
            return _reference(raw, key, frames)
        if key not in fixed:
            raise ValueError("Choose new associative inputs before changing construction")
        return unpack(fixed[key])

    def present(key):
        return key in fixed if fixed is not None else bool(raw.get(key))

    def circle(key, edge):
        if fixed is None:
            return _arc(raw, key, edge, shapes)
        if key not in fixed:
            raise ValueError("Select the missing arc in associative mode")
        f, diameter = fixed[key]
        if type(diameter) not in (float, int) or diameter <= TOL:
            raise ValueError("Invalid fixed diameter")
        return unpack(f), diameter

    reverse = v.flag("reverse")
    if method in _ARCS:
        base, d = circle("source", "arc_key")
        if method == CONE[-1]:
            end, top = circle("second", "arc2_key")
            delta = sub(end.o, base.o)
            if hypot(*cross(base.z, end.z)) > 1e-8 or hypot(*cross(base.z, delta)) > 1e-6:
                raise ValueError("The two arcs must be coaxial")
            h = dot(delta, base.z)
            if abs(h) <= TOL:
                raise ValueError("The arcs must lie on separate planes")
            if h < 0:
                base = base.reversed()
            _radii(d, top)
            return Size(base, height=abs(h), diameter=d, top=top)
        if op == "sphere":
            return Size(base, diameter=d)
        return Size(base.reversed() if reverse else base, height=v.positive("height"), diameter=d)

    plane = ref("plane")
    if present("direction"):
        plane = ref("direction")
    if present("position"):
        point = ref("position").o
        xyz = plane.local_point(point)
    else:
        xyz = tuple(v.number(k) for k in ("x", "y", "z"))
        point = plane.point(xyz)
    base = _shift(plane, point)
    if op == "block":
        if method == BLOCK[0]:
            size = [v.positive(k) for k in ("length", "width", "height")]
            start = list(xyz)
        else:
            diagonal = method == BLOCK[2]
            opposite = (
                plane.local_point(ref("end_ref").o)
                if present("end_ref")
                else tuple(v.number(k) for k in (("x2", "y2", "z2") if diagonal else ("x2", "y2")))
            )
            start = [min(a, b) for a, b in zip(xyz, opposite)]
            size = [abs(a - b) for a, b in zip(xyz, opposite)]
            if not diagonal:
                size = size[:2] + [v.positive("height")]
                start = start[:2] + [xyz[2]]
            if min(size) <= TOL:
                raise ValueError("Opposite corners must differ along each required axis")
        if reverse and method != BLOCK[2]:
            start[2] -= size[2]
        return Size(_shift(plane, plane.point(start)), *size)
    if op == "sphere":
        return Size(base, diameter=v.positive("diameter"))
    if reverse:
        base = base.reversed()
    if op == "cylinder":
        return Size(base, diameter=v.positive("diameter"), height=v.positive("height"))
    if method != CONE[3]:
        d = v.number("diameter")
    if method != CONE[2]:
        top = v.number("top_diameter")
    if method != CONE[1]:
        h = v.positive("height")
    if method != CONE[0]:
        angle = v.number("half_angle", "angle")
        if abs(angle) >= pi / 2 - 1e-9 or abs(angle) < 1e-9 or (method == CONE[1] and angle < 0):
            raise ValueError(
                "Use a nonzero half angle below 90°. For two diameters use a positive angle."
            )
        if method == CONE[1]:
            h = abs(d - top) / (2 * tan(angle))
            if h <= TOL:
                raise ValueError("Choose distinct cone diameters and a smaller half angle")
        elif method == CONE[2]:
            top = d - 2 * h * tan(angle)
        else:
            d = top + 2 * h * tan(angle)
    d = 0.0 if abs(d) < 1e-10 else d
    top = 0.0 if abs(top) < 1e-10 else top
    _radii(d, top)
    return Size(base, height=h, diameter=d, top=top)


def _radii(d, top):
    if min(d, top) < 0 or abs(d - top) <= 2 * TOL:
        raise ValueError("Choose distinct nonnegative cone diameters. Either end may be a point.")


def build(op, args, q, frames, shapes):
    from .kernel import _boolean

    s = resolve(op, args, q, frames, shapes)
    if op == "block":
        solid = Part.makeBox(s.length, s.width, s.height)
    elif op == "sphere":
        solid = Part.makeSphere(s.diameter / 2)
    elif op == "cylinder":
        solid = Part.makeCylinder(s.diameter / 2, s.height)
    else:
        solid = Part.makeCone(s.diameter / 2, s.top / 2, s.height)
    result = placed(solid, s.base)
    mode = args.get("boolean", "New")
    if mode == "New":
        return result
    target = shapes.get(args.get("target"))
    if target is None:
        raise ValueError("Select the target solid")
    return _boolean(target, result, mode)
