"""Axis and spine helices with explicit origins, radial frames and pitch laws."""

from math import atan, ceil, cos, degrees, isfinite, pi, sin, tan

import Part
from FreeCAD import Vector, Rotation

from core.frames import Frame, along, cross, unit
from core.geometry_datums import edge_by_token
from modeling.curves import _helix, endpoint, parameter
from modeling.sections import Inputs, TOL

PATHS = ("Axis", "Spine")
SIZES = ("Radius", "Diameter")
SIZE_LAWS = ("Taper", "End size")
PITCH_LAWS = ("Constant", "Linear")
LENGTHS = ("Turns", "Height")
ORIENTATIONS = ("Transport", "Fixed up")
STEPS = 2048


def _frame(f, origin, direction, reverse):
    z = tuple(-n for n in f.z) if reverse else f.z
    x = direction or f.x
    if direction:
        y = unit(cross(z, direction), "Start direction relative to the helix axis")
        x = cross(y, z)
    else:
        y = cross(z, x)
    return Frame(tuple(origin), x, y, z)


def _guide(v, shapes):
    from modeling.surfaces import _guide as validate
    from modeling.sweep.sweep_options import segment

    data = v.raw
    shape = shapes.get(data.get("guide"))
    if shape is None:
        raise ValueError("Choose a spine curve or edge")
    if data.get("guide_key"):
        try:
            shape = edge_by_token(shape, data["guide_key"])
        except (ValueError, TypeError, AttributeError, KeyError, IndexError) as exc:
            raise ValueError("Reselect a unique spine edge") from exc
    path = validate(shape)
    if v.flag("reverse"):
        path.reverse()
    start = v.number("path_start", None) if "path_start" in data else 0
    end = v.number("path_end", None) if "path_end" in data else 100
    path = segment(path, start / 100, end / 100)
    if path.isClosed():
        raise ValueError("Choose an open interval of the spine")
    return path


def resolve(v, frames, shapes):
    data = v.raw

    def select(key, choices):
        val = data.get(key, choices[0])
        if val not in choices:
            raise ValueError("Choose a supported " + key.replace("_", " "))
        return val

    def frame(key):
        f = frames.get(data.get(key))
        if not f:
            raise ValueError("Choose a reference for " + key)
        return f

    spine = select("method", PATHS) == "Spine"
    guide = _guide(v, shapes) if spine else None
    direction = frame("direction").z if data.get("direction") else None
    fixed = spine and select("orientation", ORIENTATIONS) == "Fixed up"
    if fixed and not direction:
        raise ValueError("Choose a fixed radial direction")
    if spine:
        origin, z = endpoint(guide.OrderedEdges[0])
        f0 = along(tuple(origin), tuple(z))
        f = _frame(f0, origin, direction, False)
    else:
        f0 = frame("axis")
        origin = frame("origin").o if data.get("origin") else f0.o
        f = _frame(f0, origin, direction, v.flag("reverse"))
        start = v.number("start_offset") if "start_offset" in data else 0
        f = f.offset((0, 0, start), (0, 0, 0))

    by = select("length_by", ("Pitch", "Turns") if spine else LENGTHS)
    linear = select("pitch_law", PITCH_LAWS) == "Linear"
    if spine and by == "Turns":
        if linear:
            raise ValueError("Use pitch to drive a variable pitch spine")
        turns = v.number("turns", None)
        if not 0 < turns <= 10000:
            raise ValueError("Use positive turns up to 10000")
        height = guide.Length
        p0 = p1 = height / turns
    else:
        p0 = v.positive("pitch")
        p1 = v.positive("pitch2") if linear else p0
        mean = (p0 + p1) * 0.5
        if by == "Turns":
            turns = v.number("turns", None)
            height = turns * mean
        else:
            height = guide.Length if spine else v.positive("height")
            turns = height / mean
    if not 0 < turns <= 10000 or height <= TOL or min(p0, p1) <= TOL:
        raise ValueError("Use a positive pitch and up to 10000 turns")
    diameter = select("size_by", SIZES) == "Diameter"
    r0 = v.positive("diameter") / 2 if diameter else v.positive("radius")
    if select("size_law", SIZE_LAWS) == "End size":
        r1 = v.positive("end_diameter") / 2 if diameter else v.positive("end_radius")
    else:
        taper = v.number("taper", "angle")
        if abs(taper) >= pi / 2:
            raise ValueError("Choose a taper between -90 and 90 degrees")
        r1 = r0 + height * tan(taper)
    if min(r0, r1) <= TOL:
        raise ValueError("The helix must stay clear of its axis or spine")
    angle = v.number("start_angle", "angle") if "start_angle" in data else 0
    return dict(
        frame=f,
        guide=guide,
        fixed=direction if fixed else None,
        height=height,
        turns=turns,
        pitch=p0,
        pitch2=p1,
        radius=r0,
        end_radius=r1,
        angle=angle,
        left=v.flag("left"),
    )


def _sample(cfg, n):
    f = cfg["frame"]
    guide = cfg["guide"]
    fixed = cfg["fixed"]
    x, z = Vector(*f.x), Vector(*f.z)
    turns = cfg["turns"]
    p0, p1 = cfg["pitch"], cfg["pitch2"]
    edges = guide.OrderedEdges if guide else []
    i, offset = 0, 0.0
    for step in range(n + 1):
        t = step / n
        height = turns * t * (p0 + (p1 - p0) * t / 2)
        radius = cfg["radius"] + (cfg["end_radius"] - cfg["radius"]) * height / cfg["height"]
        angle = cfg["angle"] + (-1 if cfg["left"] else 1) * 2 * pi * turns * t
        if guide:
            while i < len(edges) - 1 and height > offset + edges[i].Length + TOL:
                offset += edges[i].Length
                i += 1
            edge = edges[i]
            u = parameter(edge, height - offset)
            origin = edge.valueAt(u)
            normal = edge.tangentAt(u) * (-1 if edge.Orientation == "Reversed" else 1)
            if edge.curvatureAt(u) * radius >= 1 - 1e-7:
                raise ValueError("Helix radius reaches the sampled spine bend center")
            if normal.dot(z) < -0.999999:
                raise ValueError("Reduce spine curvature per interval")
            x = Vector(*fixed) if fixed else Rotation(z, normal).multVec(x)
            y = normal.cross(x)
            if y.Length < 1e-7:
                raise ValueError("The radial direction became tangent to the spine")
            y.normalize()
            z = normal
            x = y.cross(z)
        else:
            origin = Vector(*f.point((0, 0, height)))
            y = Vector(*f.y)
        yield origin + x * (radius * cos(angle)) + y * (radius * sin(angle))


def _fit(cfg, tolerance):
    if tolerance <= TOL:
        raise ValueError("Use a fit tolerance above the modeling tolerance")
    count = max(32, ceil(cfg["turns"] * 12))
    while count <= STEPS:
        pts = list(_sample(cfg, 2 * count))
        curve = Part.BSplineCurve()
        curve.interpolate(
            Points=pts[::2], Parameters=[i / count for i in range(count + 1)], Tolerance=TOL
        )
        err = max((curve.value(i / (2 * count)) - p).Length for i, p in enumerate(pts))
        if isfinite(err) and err <= tolerance:
            return curve.toShape()
        count *= 2
    raise ValueError("More than 2048 fit spans required. Reduce turns or relax the fit tolerance")


def build(v, frames, shapes):
    cfg = resolve(v, frames, shapes)
    if cfg["guide"] or cfg["pitch2"] != cfg["pitch"]:
        return _fit(cfg, v.positive("tolerance") if "tolerance" in v.raw else 0.01)

    def mm(value):
        return f"{value:.16g} mm"

    incline = degrees(atan((cfg["end_radius"] - cfg["radius"]) / cfg["height"]))
    inputs = dict(
        radius=mm(cfg["radius"]),
        taper=incline,
        pitch=mm(cfg["pitch"]),
        turns=cfg["turns"],
        left=cfg["left"],
    )
    return _helix(Inputs(inputs, v.q), cfg["frame"].offset((0, 0, 0), (0, 0, cfg["angle"])))
