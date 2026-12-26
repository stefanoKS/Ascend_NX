"""Rigid pattern stations in part coordinates. Station one always remains the seed."""

from dataclasses import dataclass
from math import tau, atan2, hypot, tan, sin, floor

from core.frames import ABS, Frame, add, sub, mul, rotate, dot, cross, unit
from core.rigid import compose, inverse
from detailing.transform import _instances
from modeling.sections import TOL
from .pattern_spacing import series, position, spiral, helix, SPACING as PART_SPACING

LAYOUTS = ("Linear", "Circular", "Along Curve", "Polygon", "Spiral", "Helix")
PART_LAYOUTS = (*LAYOUTS, "Axial")
SPACING = ("Pitch", "Span", "Fill")
ORIENT = ("Follow", "Fixed")
MODEL_LAYOUTS = (*PART_LAYOUTS, "General", "Reference")
MODEL_ORIENT = (*ORIENT, "Normal to Path", "CSYS to CSYS")
# Part-only controls. Keep the assembly options and stored defaults separate.
EXTRA = dict(
    spacing2="Pitch", span2=40, pitches="", pitches2="", reverse2=False,
    stagger_columns=False, frame_only=False,
    located=False, ref_x=0, ref_y=0, ref_z=0, frame="ABS", destination="ABS",
    point_refs=[], source="", second_path=False,
    boundary="None", other="", face_key="", tool="", margin=0, inner_margin=False,
    follow_face=False, projection="Face normal", direction="",
    deleted="", variances=[], increment=0, vary="None",
    location="Length", helix_method="Angular", spiral_method="Angular", turns=1,
    step_height=5, helix_span=30, path_pitch=5, side_method="Count", side_pitch=5,
    simplified=False, grid="Square", rotation_angle=0,
)
OPTIONS = dict(
    layout="Linear",
    axis="ABS.X",
    count=3,
    pitch=30,
    angle=90,
    skip="",
    spacing="Pitch",
    span=100,
    sweep_angle=180,
    orientation="Follow",
    axis2="ABS.Y",
    count2=1,
    pitch2=20,
    symmetric=False,
    symmetric2=False,
    stagger=False,
    path="",
    reverse=False,
    position="",
    per_side=1,
    radial_pitch=10,
    rise=10,
    overrides=[],
)


@dataclass(frozen=True)
class Station:
    number: int
    identity: int
    frame: Frame


def _edits(v, n, used):
    result = {}
    rows = v.raw["overrides"]
    if not isinstance(rows, (list, tuple)):
        raise ValueError("Enter one adjustment per row")
    for row in rows:
        if not isinstance(row, (tuple, list)) or len(row) != 5:
            raise ValueError("Enter instance, X, Y, Z, rotation on each adjustment row")
        uid = v.q.read(row[0], None)
        if not uid.is_integer() or not 2 <= uid <= n or uid - 1 not in used or uid in result:
            raise ValueError("Adjust each active instance once, excluding the seed")
        result[uid] = (
            tuple(v.q.read(value, "length") for value in row[1:4]),
            v.q.read(row[4], "angle"),
        )
    return result


def _linear(v, axis, frames, pivot):
    points = [dot(sub(_csys(frames, k).o, pivot), axis.z) for k in v.raw.get("point_refs", [])]
    x, y = series(v, points=points), series(v, second=True)
    n, rows = len(x), len(y)
    if rows * n > 1000:
        raise ValueError("Use up to 1000 stations")
    dx = mul(axis.z, -1 if v.flag("reverse") else 1)
    dy = (0, 0, 0)
    if rows > 1:
        axis2 = frames.get(v.raw["axis2"])
        if not axis2 or hypot(*cross(axis2.z, axis.z)) < 1e-7:
            raise ValueError("Choose an independent second direction")
        dy = mul(axis2.z, -1 if v.flag("reverse2") else 1)
    sx, sy = v.flag("symmetric"), v.flag("symmetric2")
    stagger, columns = v.flag("stagger"), v.flag("stagger_columns")
    if stagger and columns:
        raise ValueError("Stagger either rows or columns")
    if (sx and v.raw["spacing"] in ("List", "Points")) or (sy and v.raw.get("spacing2") == "List"):
        raise ValueError("Use uniform pitches with symmetry")

    def at(i):
        row, col = divmod(i, n)
        u, w = position(x, col, sx), position(y, row, sy)
        if stagger and (abs((row+1)//2) if sy else row) % 2:
            u += x[1] / 2
        if columns and col % 2 and rows > 1:
            w += y[1] / 2
        return 1000 * row + col + 1, add(mul(dx, u), mul(dy, w)), 0

    return rows * n, at, n


def _on_wire(wire, marker):
    import Part
    from FreeCAD import Vector

    probe = Part.Vertex(Vector(*marker))
    found = []
    offset = 0.
    for edge in wire.OrderedEdges:
        if edge.distToShape(probe)[0] <= TOL:
            curve = edge.Curve
            u = curve.parameter(Vector(*marker))
            if not edge.FirstParameter - TOL <= u <= edge.LastParameter + TOL:
                raise ValueError("Reselect an unambiguous point within the curve segment")
            length = abs(curve.length(edge.FirstParameter, u))
            found.append(offset + (edge.Length-length if edge.Orientation=="Reversed" else length))
        offset += edge.Length
    if not found or max(found)-min(found) > TOL:
        raise ValueError("Select a point lying on exactly one path station")
    return found[0]


def _along(v, axis, shapes, frames):
    from curve_tools.kernel import single_path, along_path

    source = shapes.get(v.raw["path"])
    if source is None or source.Faces or not source.Edges:
        raise ValueError("Choose a connected path curve")
    wire = single_path(source)
    points = []
    if v.raw["spacing"] == "Points":
        points = [_on_wire(wire, _csys(frames, k).o) for k in v.raw.get("point_refs", [])]
        if v.flag("reverse"):
            points = [wire.Length-d for d in points]
    positions = series(v, length=wire.Length, closed=wire.Length if wire.isClosed() else 0,
                       positive=True, points=points)
    n = len(positions)
    if max(positions) > wire.Length + TOL or wire.isClosed() and max(positions) > wire.Length - TOL:
        raise ValueError("Stations exceed the path or repeat its closed seam")
    reverse = v.flag("reverse")
    fixed = v.raw["orientation"] == "Fixed"
    normal = v.raw["orientation"] == "Normal to Path"
    if not fixed and not normal:
        from FreeCAD import Vector
        from modeling.extents.extrusion_limits import projected

        start, _ = along_path(wire, 0)
        lo, hi = projected(wire, start, Vector(*axis.z))
        if hi - lo > 1e-6:
            raise ValueError(
                "Follow needs a planar path and its normal axis. Use Fixed for 3D paths"
            )

    def sample(i):
        where = positions[i]
        x, t = along_path(wire, wire.Length - where if reverse else where)
        tangent = tuple(t)
        if not fixed and not normal and abs(dot(tangent, axis.z)) > 1e-7:
            raise ValueError("Choose the path normal as axis or use Fixed orientation")
        return tuple(x), tangent

    start, tangent = sample(0)
    y = series(v, second=True)
    row_axis = frames.get(v.raw["axis2"])
    if len(y) * n > 1000:
        raise ValueError("Use up to 1000 stations")
    other = None
    if len(y) > 1:
        if v.raw.get("second_path"):
            from curve_tools.kernel import single_path
            obj = shapes.get(v.raw.get("other"))
            if obj is None or obj.Faces or not obj.Edges:
                raise ValueError("Select a second connected curve")
            other = single_path(obj)
            if min(y) < 0 or max(y) > other.Length + TOL:
                raise ValueError("Row spacing exceeds the second path")
        elif not row_axis:
            raise ValueError("Choose a row direction")

    def path_frame(t):
        from core.frames import basis
        return basis((0, 0, 0), t, axis.z)

    def at(i):
        row, col = divmod(i, n)
        p, t = sample(col)
        a = atan2(dot(cross(tangent, t), axis.z), dot(tangent, t))
        if normal:
            a = compose(path_frame(t), inverse(path_frame(tangent)))
        shift = sub(p, start)
        if row and other is not None:
            def station(d):
                return tuple(along_path(other, other.Length-d if v.flag("reverse2") else d)[0])
            shift = add(shift, sub(station(y[row]), station(0)))
        elif row:
            shift = add(shift, mul(row_axis.z, y[row] * (-1 if v.flag("reverse2") else 1)))
        return 1000 * row + col + 1, shift, a

    return n * len(y), at


def _around(v, axis, pivot, fill=None):
    layout = v.raw["layout"]
    vec = sub(pivot, axis.o)
    radial = sub(vec, mul(axis.z, dot(vec, axis.z)))
    r = hypot(*radial)
    rise = 0
    if layout == "Polygon":
        n = v.count("count", minimum=3, maximum=1000)
    elif layout == "Spiral":
        if fill:
            from modeling.sections import Inputs
            turns = (fill.radius_limit() - r) / v.positive("radial_pitch")
            angles = spiral(Inputs(dict(v.raw, spiral_method="Turns", turns=turns), v.q), r)
        else:
            angles = spiral(v, r)
        n = len(angles)
    elif layout == "Helix":
        angles, rise = helix(v)
        n = len(angles)
    else:
        angles = series(v, angle=True, closed=tau if layout in ("Circular", "Axial") else 0)
        n = len(angles)
    rows = series(v, second=True) if layout in ("Circular", "Polygon", "Axial") else [0.]
    if fill and layout in ("Circular", "Polygon"):
        pitch = v.positive("pitch2")
        count = floor((fill.radius_limit() - r + TOL) / pitch)
        if count > 999:
            raise ValueError("Increase radial pitch to reduce the number of rings")
        rows = [pitch*i for i in range(max(count, 0)+1)]
    if n * len(rows) > 1000:
        raise ValueError("Use at most 1000 stations across all rings")
    sign = -1 if v.flag("reverse") else 1
    if layout in ("Circular", "Polygon", "Axial"):
        polygon = layout == "Polygon"
        axial = layout == "Axial"
        points = v.count("per_side", minimum=1, maximum=333) if polygon else 1
        by_pitch = polygon and v.raw.get("side_method") == "Pitch"
        if by_pitch:
            side_pitch = v.positive("side_pitch")
            side_length = 2*r*sin(tau/(2*n))
            if side_length < side_pitch - TOL:
                raise ValueError("Side pitch exceeds the polygon side")
            points = max(1, floor((side_length-TOL)/side_pitch)+1)
            if len(rows) > 1:
                raise ValueError("Use count per side for concentric polygons")
        if n * len(rows) * points > 1000:
            raise ValueError("Use at most 1000 stations across all rings")
        taper = v.q.read(v.raw.get("taper", 0), "angle") if axial else 0
        if abs(taper) >= tau / 4 - 1e-8:
            raise ValueError("Use a taper strictly between -90 and 90 degrees")
        if r < TOL and (polygon or (not axial and len(rows) > 1) or abs(taper) > TOL
                        or v.raw["orientation"] == "Fixed"):
            raise ValueError("Select an off-axis reference point")
        sym = v.flag("symmetric2")
        stagger = v.flag("stagger")

        def row_at(i):
            row, col = divmod(i, n * points)
            k = (row+1)//2 if sym else row
            offset = position(rows, row, sym) * (-1 if v.flag("reverse2") else 1)
            height = offset if axial else 0
            radius = r + (height * tan(taper) if axial else offset)
            if r >= TOL and radius <= TOL:
                raise ValueError("A pattern ring reaches or crosses the axis")
            scaled = mul(radial, radius / r) if r >= TOL else radial
            if polygon:
                side, pos = divmod(col, points)
                step = sign * tau / n
                a = side * step
                left = rotate(scaled, axis.z, a)
                right = rotate(scaled, axis.z, a + step)
                fraction = pos*side_pitch/side_length if by_pitch else pos/points
                dest = add(left, mul(sub(right, left), fraction))
                return row * 1000000 + pos * 1000 + side + 1, sub(dest, radial), a
            a = sign * (angles[col] + (angles[1] / 2 if stagger and k % 2 else 0))
            delta = sub(rotate(scaled, axis.z, a), radial)
            return row * 1000 + col + 1, add(delta, mul(axis.z, height)), a

        return n * points * len(rows), row_at

    grow = v.number("radial_pitch") if layout == "Spiral" else 0
    if layout == "Spiral" and (r < TOL or abs(grow) < TOL):
        raise ValueError("Choose a nonzero radial pitch and off-axis reference")
    if layout == "Helix" and abs(rise) < TOL:
        raise ValueError("Choose a nonzero rise per turn")

    def at(i):
        a = angles[i] * sign
        turns = abs(a) / tau
        if grow and r + grow * turns < TOL:
            raise ValueError("Spiral radius reaches the axis")
        offset = mul(unit(radial), grow * turns) if grow else (0, 0, 0)
        dest = rotate(add(radial, offset), axis.z, a)
        return i + 1, add(sub(dest, radial), mul(axis.z, rise * turns)), a

    return n, at


def reference_point(v, frames, pivot):
    if v.flag("located"):
        return tuple(v.number("ref_" + k) for k in "xyz")
    if v.raw["position"]:
        marker = frames.get(v.raw["position"])
        if not marker:
            raise ValueError("Choose a reference point")
        return marker.o
    return pivot


def _csys(frames, key):
    if key not in frames:
        raise ValueError("Choose an available coordinate system")
    return frames[key]


def _general(v, frames, pivot):
    points = v.raw.get("point_refs", [])
    if not isinstance(points, (list, tuple)) or not 1 <= len(points) <= 999:
        raise ValueError("Choose 1 to 999 destination points or coordinate systems")
    follow = v.raw["orientation"] == "Follow"
    start = _csys(frames, v.raw.get("frame", "ABS")) if follow else ABS

    def at(i):
        if i == 0:
            return 1, (0, 0, 0), 0
        end = _csys(frames, points[i-1])
        return i + 1, sub(end.o, pivot), compose(end, inverse(start)) if follow else 0

    return len(points)+1, at


def _frame(axis, pivot, delta, orientation, turn):
    def spin(u):
        if isinstance(orientation, Frame):
            return rotate(orientation.vector(u), axis.z, turn)
        return rotate(u, axis.z, orientation + turn)

    axes = tuple(spin(u) for u in (ABS.x, ABS.y, ABS.z))
    return Frame(add(delta, sub(pivot, spin(pivot))), *axes)


def stations(v, frames, shapes, pivot):
    raw = v.raw
    axis = frames.get(raw["axis"])
    if not axis:
        raise ValueError("Choose a pattern axis")
    pivot = reference_point(v, frames, pivot)
    layout = raw["layout"]
    orientation = raw["orientation"]
    if layout not in MODEL_LAYOUTS or raw["spacing"] not in PART_SPACING or orientation not in MODEL_ORIENT:
        raise ValueError("Choose valid pattern settings")
    if orientation == "Normal to Path" and layout != "Along Curve":
        raise ValueError("Normal to Path requires an Along Curve layout")
    reference = None
    boundary = None
    if raw.get("boundary", "None") != "None":
        from .pattern_regions import Boundary
        boundary = Boundary(v, shapes, axis)
    if v.flag("simplified"):
        if not boundary or layout not in ("Linear", "Circular", "Polygon", "Spiral") or v.flag("frame_only"):
            raise ValueError("Choose a supported fill layout and a boundary")
        if layout == "Linear":
            n, at = boundary.grid(v, pivot)
        else:
            n, at = _around(v, axis, pivot, boundary)
    elif layout == "Linear":
        n, at, cols = _linear(v, axis, frames, pivot)
    elif layout == "Along Curve":
        n, at = _along(v, axis, shapes, frames)
    elif layout == "General":
        n, at = _general(v, frames, pivot)
    elif layout == "Reference":
        reference = raw.get("_pattern", {}).get("reference")
        if not reference:
            raise ValueError("Choose an earlier pattern as a reference")
        n = len(reference)
    else:
        n, at = _around(v, axis, pivot)
    active = _instances(n, raw["skip"])
    if raw.get("deleted"):
        remaining = set(_instances(n, raw["deleted"]))
        if len(remaining | set(active)) != n:
            raise ValueError("A deleted station cannot also be suppressed")
        active = [i for i in active if i in remaining]
    if v.flag("frame_only"):
        if layout != "Linear":
            raise ValueError("Frame only requires a rectangular grid")
        active = [i for i in active if i < cols or i >= n-cols or i % cols in (0, cols-1)]
    overrides = _edits(v, n, set(active))
    result = []
    seen = {}
    for i in active:
        if reference:
            ref = reference[i]
            key, delta, a = ref.identity, sub(ref.frame.point(pivot), pivot), ref.frame
        else:
            key, delta, a = at(i)
            if orientation == "Fixed":
                a = 0
            elif i and orientation == "CSYS to CSYS":
                a = compose(_csys(frames, raw.get("destination")), inverse(_csys(frames, raw.get("frame"))))
        shift, turn = overrides.get(i+1, ((0, 0, 0), 0))
        frame = _frame(axis, pivot, add(delta, shift), a, turn)
        if boundary and i:
            frame = boundary.apply(frame, pivot, frames, raw)
            if frame is None:
                continue
        signature = tuple(round(x, 7) for row in (frame.o, frame.x, frame.y, frame.z) for x in row)
        if signature in seen:
            raise ValueError(f"Instance {i + 1} duplicates instance {seen[signature]}")
        seen[signature] = i + 1
        result.append(Station(i + 1, key, frame))
    if len(result) < 2:
        raise ValueError("Retain at least one copy beyond the seed inside the boundary")
    return result
