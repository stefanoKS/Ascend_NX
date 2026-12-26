"""Rigid Move Object methods in definition coordinates. No geometry sampling for placement."""

from dataclasses import dataclass
from math import atan2, dist, hypot
import Part
from core.constructions import rotate_frame
from core.features import apply_motions
from core.frames import ABS, Frame, add, along, cross, dot, mul, sub, unit
from core.rigid import compose, inverse, unpack, pose
from modeling.sections import Inputs, placed

METHODS = (
    "Dynamic",
    "Delta XYZ",
    "Distance",
    "Angle",
    "Distance and angle",
    "Point to point",
    "Between points",
    "Rotate by three points",
    "Align axes",
    "CSYS to CSYS",
    "Radial distance",
    "Along curve",
)
PIVOTS = ("Object center", "Frame origin", "Point")
XYZ = ("x", "y", "z")
ROT = ("rx", "ry", "rz")
DELTAS = XYZ + ROT
DEFAULTS = dict(
    method="Dynamic",
    frame="ABS",
    destination="ABS",
    pivot="Object center",
    origin="",
    start_ref="",
    end_ref="",
    axis="ABS.Z",
    axis2="ABS.X",
    path="",
    reverse=False,
    distance=10,
    angle=30,
    follow=True,
    path_start=0,
    path_end=1,
    copy=False,
    count=1,
    distribution="Repeat",
    motions=[],
    targets=[],
    **dict.fromkeys(DELTAS, 0),
)
SEPARATE = {
    "Distance",
    "Angle",
    "Distance and angle",
    "Point to point",
    "Between points",
    "Rotate by three points",
    "Radial distance",
    "Along curve",
    "Delta XYZ",
}
COLUMNS = {
    "Dynamic": ("frame", "pivot", *DELTAS, "motions"),
    "Delta XYZ": ("frame", *XYZ),
    "Distance": ("axis", "distance", "reverse"),
    "Angle": ("axis", "angle", "reverse"),
    "Distance and angle": ("axis", "distance", "angle", "reverse"),
    "Point to point": ("start_ref", "end_ref"),
    "Between points": ("start_ref", "end_ref", "axis", "distance", "reverse"),
    "Rotate by three points": ("origin", "start_ref", "end_ref", "reverse"),
    "Align axes": ("axis", "axis2", "reverse"),
    "CSYS to CSYS": ("frame", "destination", *DELTAS),
    "Radial distance": ("axis", "distance", "reverse", "pivot"),
    "Along curve": ("path", "path_start", "path_end", "follow", "angle"),
}


def objects(args):
    more = args.get("targets", [])
    if not isinstance(more, (list, tuple)):
        raise ValueError("Select individual objects")
    keys = [args.get("target"), *more]
    if not all(isinstance(k, str) and k for k in keys) or len(keys) != len(set(keys)):
        raise ValueError("Select distinct objects to move")
    if len(keys) > 1000:
        raise ValueError("Select at most 1000 objects")
    return keys


def bounds_center(shapes):
    boxes = [s.optimalBoundingBox(False) for s in shapes]
    return tuple(
        (
            min(getattr(box, k + "Min") for box in boxes)
            + max(getattr(box, k + "Max") for box in boxes)
        )
        / 2
        for k in "XYZ"
    )


def _at(center, frame=ABS):
    return Frame(center, frame.x, frame.y, frame.z)


def _swing(frame, point, source, target):
    vec = cross(source, target)
    size = hypot(*vec)
    cosine = dot(source, target)
    if size < 1e-10:
        if cosine > 0:
            return frame
        raise ValueError("Opposite directions need an explicit rotation axis")
    return rotate_frame(frame, along(point, vec), atan2(size, cosine))


def _same(first, second):
    return (
        dist(first.o, second.o) < 1e-7
        and dist(first.x, second.x) < 1e-9
        and dist(first.y, second.y) < 1e-9
    )


@dataclass(frozen=True)
class Result:
    sources: list
    center: tuple
    base: Frame
    first: Frame
    placements: list

    def trace(self):
        return [self.center] + [f.point(self.center) for f in self.placements]


def compute(args, q, frames, shapes):
    """Compute one transform for the whole selection at each station."""
    d = {**DEFAULTS, **args}
    v = Inputs(d, q)
    keys = objects(d)
    if not all(k in shapes and not shapes[k].isNull() and shapes[k].Vertexes for k in keys):
        raise ValueError("Choose real earlier geometry from this Work Part")
    sources = [shapes[key] for key in keys]
    center = bounds_center(sources)
    method = d["method"]
    copies = v.flag("copy")
    n = v.count("count", 1, 1000) if copies else 1
    if n * len(keys) > 5000:
        raise ValueError("Use at most 5000 placed objects")
    if method == "Fixed":
        rows = d.get("transforms")
        if (
            not isinstance(rows, list)
            or not rows
            or len(rows) > 1000
            or (not copies and len(rows) != 1)
            or len(rows) * len(keys) > 5000
        ):
            raise ValueError("Invalid fixed Move Object placements")
        placements = [unpack(row) for row in rows]
        base = _at(center)
        return Result(sources, center, base, compose(placements[0], base), placements)
    if method not in METHODS:
        raise ValueError("Select a motion method")

    def ref(key):
        name = d.get(key)
        if not name:
            raise ValueError("Select " + key.replace("_", " "))
        if name == "ABS":
            return ABS
        if name not in frames:
            raise ValueError("Reselect the " + key.replace("_", " ") + " reference")
        return frames[name]

    def point(key):
        return ref(key).o

    def xyz(fields, kind):
        return tuple(v.number(k, kind) for k in fields)

    def pivot(frame):
        item = d["pivot"]
        if item == "Point":
            return point("origin")
        if item == "Frame origin":
            return frame.o
        if item == "Object center":
            return center
        raise ValueError("Select a pivot origin")

    spacing = d["distribution"] if n > 1 else "Repeat"
    if spacing not in ("Repeat", "Divide span") or (
        spacing == "Divide span" and method not in SEPARATE
    ):
        raise ValueError("Choose Repeat for this method")
    if method == "Along curve":
        from curve_tools.kernel import single_path, along_path

        path = shapes.get(d["path"])
        if path is None or path.Faces or not path.Edges or d["path"] in keys:
            raise ValueError("Select a separate, connected guide curve")
        wire = single_path(path)
        start, end = (v.number(key, None) for key in ("path_start", "path_end"))
        if not (0 <= start <= 1 and 0 <= end <= 1 and abs(end - start) > 1e-10):
            raise ValueError("Enter distinct start and end fractions from 0 to 1")
        p0, t0 = along_path(wire, wire.Length * start)
        if n > 1 and spacing != "Divide span":
            raise ValueError("Divide the span for multiple guide positions")

    base = _at(center)
    sign = -1 if "reverse" in COLUMNS[method] and v.flag("reverse") else 1
    if method in ("Dynamic", "Delta XYZ", "CSYS to CSYS"):
        base = ref("frame")
        if method == "Dynamic":
            base = _at(pivot(base), base)
        delta = xyz(XYZ, "length")
    if method in (
        "Distance",
        "Angle",
        "Distance and angle",
        "Between points",
        "Radial distance",
        "Align axes",
    ):
        axis = ref("axis")
    if method == "Rotate by three points":
        c = point("origin")
        a = unit(sub(point("start_ref"), c), "First ray")
        b = unit(sub(point("end_ref"), c), "Second ray")
        normal = cross(a, b)
        if hypot(*normal) < 1e-10:
            raise ValueError("Pick three noncollinear points")
        axis = along(c, normal)
        sweep = atan2(hypot(*normal), dot(a, b))
    if method == "Radial distance":
        anchor = pivot(ABS)
        r = sub(anchor, axis.o)
        direction = unit(sub(r, mul(axis.z, dot(r, axis.z))), "Choose a point off the axis")

    def destination(f):
        if method == "Dynamic":
            start_frame = base.offset(delta, xyz(ROT, "angle"))
            if any(step.get("axis") not in ("self.X", "self.Y", "self.Z") for step in d["motions"]):
                raise ValueError("Use local axes for the Dynamic handles")
            return apply_motions(start_frame, d["motions"], q, lambda key, _: frames[key], [])
        if method == "CSYS to CSYS":
            return ref("destination").offset(delta, xyz(ROT, "angle"))
        if method == "Align axes":
            target = ref("axis2")
            start_frame = _at(add(center, sub(target.o, axis.o)))
            return _swing(start_frame, target.o, axis.z, mul(target.z, sign))
        if method == "Delta XYZ":
            return _at(base.point(mul(delta, f)), base)
        if method == "Point to point":
            return _at(add(center, mul(sub(point("end_ref"), point("start_ref")), f)))
        if method == "Along curve":
            p, t = along_path(wire, wire.Length * (start + f * (end - start)))
            out = _at(add(center, tuple(p - p0)))
            if v.flag("follow"):
                out = _swing(out, tuple(p), tuple(t0), tuple(t))
            return rotate_frame(out, along(tuple(p), tuple(t)), f * v.number("angle", "angle"))
        if method == "Rotate by three points":
            return rotate_frame(base, axis, sweep * f * sign)
        if method == "Angle":
            return rotate_frame(base, axis, v.number("angle", "angle") * sign * f)
        offset = v.number("distance")
        if method == "Between points":
            offset += dist(point("start_ref"), point("end_ref"))
        vec = direction if method == "Radial distance" else axis.z
        result = _at(add(center, mul(vec, offset * f * sign)))
        if method == "Distance and angle":
            result = rotate_frame(result, axis, v.number("angle", "angle") * sign * f)
        return result

    placements = []
    initial = inverse(base)
    first = destination(1 / n if spacing == "Divide span" else 1)
    increment = compose(first, initial)
    for i in range(n):
        if i == 0:
            result = increment
        elif spacing == "Divide span":
            result = compose(destination((i + 1) / n), initial)
        else:
            result = compose(increment, placements[-1])
        if copies and (
            _same(result, ABS)
            or (i and spacing == "Divide span" and any(_same(result, x) for x in placements))
        ):
            raise ValueError("A copy would repeat a placement. Change the step or count.")
        placements.append(result)
    return Result(sources, center, base, first, placements)


def freeze(args, q, frames, shapes):
    r = compute(args, q, frames, shapes)
    return dict(
        method="Fixed",
        target=args["target"],
        targets=list(args.get("targets", [])),
        copy=args.get("copy", False),
        transforms=[pose(t) for t in r.placements],
    )


def build(args, q, frames, shapes):
    r = compute(args, q, frames, shapes)
    results = [placed(s.copy(), transform) for transform in r.placements for s in r.sources]
    return results[0] if len(results) == 1 else Part.makeCompound(results)
