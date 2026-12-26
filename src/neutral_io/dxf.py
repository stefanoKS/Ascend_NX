"""Model-space planar curve exchange in ASCII DXF."""

from math import atan2, degrees, isclose, isfinite

from core.frames import ABS
from core.rigid import inverse
from . import factor, input_path, staging

_CODES = {"in": 1, "ft": 2, "mm": 4, "cm": 5, "m": 6, "um": 13}


def _pairs(path):
    text = input_path(path).read_bytes().decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    if len(lines) % 2 or len(lines) > 2000000:
        raise ValueError("Expected a complete ASCII DXF profile")
    records = [(int(k), v.strip()) for k, v in zip(lines[::2], lines[1::2]) if k.strip() != "999"]
    if not records or records[-1] != (0, "EOF"):
        raise ValueError("Missing DXF end record")
    return records


def _units(records, selected):
    codes = []
    for i, pair in enumerate(records):
        if pair == (9, "$INSUNITS"):
            if i + 1 >= len(records) or records[i + 1][0] != 70:
                raise ValueError("Invalid DXF units header")
            codes.append(int(records[i + 1][1]))
    if len(set(codes)) > 1:
        raise ValueError("Conflicting DXF units")
    if not codes or not codes[0]:
        if not selected:
            raise ValueError("This DXF has no declared units. Choose the source length unit")
        return selected, True
    unit = {code: name for name, code in _CODES.items()}.get(codes[0])
    if not unit or selected and selected != unit:
        raise ValueError("Unsupported DXF units or selection conflicts with the file header")
    return unit, False


def _number(row, key, default=None):
    raw = row.get(key, default)
    if raw is None or not isfinite(float(raw)):
        raise ValueError(f"Missing or invalid DXF group {key}")
    return float(raw)


def _polyline(entry, values, scale, sign):
    import Part
    from FreeCAD import Vector

    if _number(entry, 38, 0) or _number(entry, 43, 0):
        raise ValueError("Use zero elevation and zero line widths")
    vertices = []
    for code, value in values:
        if code == 10:
            vertices.append({})
        if code in (10, 20, 40, 41, 42):
            if not vertices:
                raise ValueError("Incomplete DXF polyline vertex")
            vertices[-1][code] = value
    if len(vertices) < 2 or len(vertices) != _number(entry, 90):
        raise ValueError("DXF vertex count mismatch")
    pts = []
    for vertex in vertices:
        if _number(vertex, 40, 0) or _number(vertex, 41, 0):
            raise ValueError("Only zero-width polyline segments are supported")
        p = Vector(_number(vertex, 10) * sign, _number(vertex, 20), 0) * scale
        pts.append((p, sign * _number(vertex, 42, 0)))
    if int(_number(entry, 70, 0)) & 1:
        pts.append(pts[0])
    for (a, bulge), (b, _) in zip(pts, pts[1:]):
        chord = b - a
        if chord.Length <= 1e-7:
            raise ValueError("Repeated adjacent polyline vertices")
        if not bulge:
            yield Part.makeLine(a, b)
        else:
            mid = (a + b) * 0.5 + Vector(chord.y, -chord.x, 0) * (bulge / 2)
            yield Part.Arc(a, mid, b).toShape()


def _entity(kind, values, scale):
    import Part
    from FreeCAD import Vector

    row = dict(values)

    def n(key, default=0):
        return _number(row, key, default)

    if n(67) or row.get(410, "Model").lower() != "model":
        raise ValueError("Only model-space curve profiles can be transferred")
    if n(30) or n(31) or n(39) or n(210) or n(220) or abs(n(230, 1)) != 1:
        raise ValueError("Use planar DXF geometry at zero elevation")
    sign = n(230, 1)
    if kind == "LWPOLYLINE":
        yield from _polyline(row, values, scale, sign)
        return
    if kind not in ("LINE", "ARC", "CIRCLE"):
        raise ValueError(
            f"Unsupported DXF entity {kind}. Supply lines, circles, arcs or lightweight polylines"
        )
    point = Vector(_number(row, 10), _number(row, 20), 0) * scale
    if kind == "LINE":
        yield Part.makeLine(point, Vector(_number(row, 11), _number(row, 21), 0) * scale)
        return
    point.x *= sign
    radius = _number(row, 40) * scale
    if radius <= 1e-7:
        raise ValueError("Use positive DXF radii")
    if kind == "CIRCLE":
        yield Part.makeCircle(radius, point)
    else:
        start, end = _number(row, 50), _number(row, 51)
        sweep = (end - start) % 360
        if not sweep:
            raise ValueError("Use CIRCLE for a full-turn arc")
        if sign < 0:
            start = 180 - end
        start %= 360
        yield Part.makeCircle(radius, point, Vector(0, 0, 1), start, start + sweep)


def read(path, unit=None, frame=ABS):
    import Part
    from modeling.sections import placed

    records = _pairs(path)
    unit, assigned = _units(records, unit)
    scale = factor(unit)
    sections = [
        i
        for i in range(len(records) - 1)
        if records[i] == (0, "SECTION") and records[i + 1] == (2, "ENTITIES")
    ]
    if len(sections) != 1:
        raise ValueError("Select a DXF with a single entities section")
    i = sections[0] + 2
    edges = []
    while i < len(records) and records[i] != (0, "ENDSEC"):
        code, kind = records[i]
        if code != 0:
            raise ValueError("Malformed DXF entity")
        j = i + 1
        while j < len(records) and records[j][0] != 0:
            j += 1
        edges.extend(_entity(kind, records[i + 1 : j], scale))
        if len(edges) > 20000:
            raise ValueError("Choose a profile with at most 20,000 edges")
        i = j
    if not edges or i == len(records):
        raise ValueError("Missing or incomplete DXF profile")
    wires = [Part.Wire(group) for group in Part.sortEdges(edges)]
    result = wires[0] if len(wires) == 1 else Part.makeCompound(wires)
    if not result.isValid() or len(result.Edges) != len(edges):
        raise ValueError("Overlapping or ambiguous DXF curves")
    notes = ["Planar modeling curves only. Layer styling and annotation are excluded."]
    if assigned:
        notes.append("Units manually assigned for a unitless source.")
    return placed(result, frame), dict(
        format="DXF",
        units=unit,
        edges=len(edges),
        chains=len(wires),
        closed=sum(w.isClosed() for w in wires),
        length_mm=result.Length,
        warnings=notes,
    )


def write(path, shape, unit, frame=ABS):
    import Part
    from modeling.sections import placed

    scale = factor(unit)
    if shape.Faces or not shape.Edges:
        raise ValueError("Select modeling curves or a sketch")
    local = placed(shape.copy(), inverse(frame))
    box = local.optimalBoundingBox(False, False)
    if max(abs(box.ZMin), abs(box.ZMax)) > 1e-6:
        raise ValueError("Choose a plane containing the whole profile")
    tags = [
        (0, "SECTION"),
        (2, "HEADER"),
        (9, "$ACADVER"),
        (1, "AC1015"),
        (9, "$INSUNITS"),
        (70, _CODES[unit]),
        (0, "ENDSEC"),
        (0, "SECTION"),
        (2, "ENTITIES"),
    ]

    def point(p, n=0):
        return [(10 + n, p.x / scale), (20 + n, p.y / scale), (30 + n, 0)]

    for i, edge in enumerate(local.Edges, 256):
        a, b = (edge.valueAt(u) for u in edge.ParameterRange)
        curve = edge.Curve
        if isinstance(curve, Part.Line):
            kind = "LINE"
            body = [(100, "AcDbLine"), *point(a), *point(b, 1)]
        elif isinstance(curve, Part.Circle):
            kind = "CIRCLE" if edge.isClosed() else "ARC"
            body = [(100, "AcDbCircle"), *point(curve.Location), (40, curve.Radius / scale)]
            if kind == "ARC":
                ray = (a if curve.Axis.z > 0 else b) - curve.Location
                start = degrees(atan2(ray.y, ray.x)) % 360
                end = (start + degrees(edge.Length / curve.Radius)) % 360
                body.extend([(100, "AcDbArc"), (50, start), (51, end)])
        else:
            raise ValueError("DXF export supports exact lines, circular arcs and circles")
        tags.extend([(0, kind), (5, format(i, "X")), (100, "AcDbEntity"), (8, "0"), *body])
    tags.extend([(0, "ENDSEC"), (0, "EOF")])
    with staging(path, ".dxf") as stage:
        stage.write_text("".join(f"{code}\n{value}\n" for code, value in tags), encoding="ascii")
        back, report = read(stage, frame=frame)
        if len(back.Edges) != len(shape.Edges) or not isclose(
            back.Length, shape.Length, rel_tol=1e-8, abs_tol=1e-6
        ):
            raise ValueError("DXF length or curve count changed during transfer")
        for edge in shape.Edges:
            for t in (edge.FirstParameter, sum(edge.ParameterRange) / 2, edge.LastParameter):
                if back.distToShape(Part.Vertex(edge.valueAt(t)))[0] > 1e-6:
                    raise ValueError("A profile edge moved during transfer")
    return report
