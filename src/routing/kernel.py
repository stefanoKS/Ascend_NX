"""Exact circular stock, individual conductors, jackets and end fittings."""

from math import isclose, pi

from core.frames import add, along, mul
from .geometry import solve


def wire(path):
    from FreeCAD import Vector
    import Part

    edges = []
    for span in path:
        a, b = Vector(*span.start), Vector(*span.end)
        edges.append(
            Part.Arc(a, Vector(*span.middle), b).toShape() if span.angle else Part.makeLine(a, b)
        )
    result = Part.Wire(edges)
    if result.isClosed() or not result.isValid():
        raise ValueError("Use a valid open route with distinct ports")
    check = result.Length
    if not isclose(check, sum(s.length for s in path), rel_tol=1e-7, abs_tol=1e-6):
        raise ValueError("The route lost its analytic bend length")
    return result


def _stock(path, diameter, bore, q):
    from modeling.kernel import build

    args = dict(guide="path", diameter=f"{diameter:.15g} mm", bore=f"{bore:.15g} mm")
    profile = wire(path)
    try:
        body = build("tube", args, q, {}, {"path": profile})
    except ValueError as exc:
        raise ValueError(f"Check route spacing and bend clearance · {exc}") from exc
    exact = pi * (diameter**2 - bore**2) / 4 * profile.Length
    if len(body.Solids) != 1 or not isclose(body.Volume, exact, rel_tol=2e-5, abs_tol=1e-6):
        raise ValueError("Check the run for crossings or overlapping stock")
    return body


def _fitting(route, kind, at_end):
    from FreeCAD import Vector
    import Part

    span = route.path[-1] if at_end else route.path[0]
    origin = span.end if at_end else span.start
    direction = mul(span.tangent, -1) if at_end else span.tangent
    p, v = Vector(*origin), Vector(*direction)
    outer, inner = route.fitting_diameter / 2, route.outside / 2
    length = route.fitting_length
    if kind == "Boot":
        part = Part.makeCone(outer, inner + (outer - inner) / 4, length, p, v)
    else:
        part = Part.makeCylinder(outer, length, p, v)
    part = part.cut(Part.makeCylinder(inner, length, p, v))
    if kind == "Flange":
        # A simple illustrative four-hole flange, scaled to the selected OD.
        frame = along(origin, direction)
        for u in (frame.x, frame.y):
            for sign in (-1, 1):
                start = add(origin, mul(u, sign * (outer + inner) / 2))
                bolt = Part.makeCylinder((outer - inner) / 5, length, Vector(*start), v)
                part = part.cut(bolt)
    if len(part.Solids) != 1 or not part.isValid():
        raise ValueError("Check the end fitting dimensions")
    return part.Solids[0]


def build(op, args, q, frames, shapes):
    import Part

    try:
        route = solve(op, args, q, frames)
        solids = []
        if route.jacket:
            solids.append(_stock(route.path, route.outside, route.outside - 2 * route.jacket, q))
        elif len(route.lanes) > 1:
            # Check the complete bundle envelope for self-collision before
            # accepting a set of individually valid wires with no jacket.
            _stock(route.path, route.outside, 0, q)
        for lane in route.lanes:
            solids.append(_stock(lane, route.diameter, route.bore, q))
        for at_end, kind in enumerate(route.fittings):
            if kind == "None":
                continue
            fitting = _fitting(route, kind, at_end)
            for body in solids:
                if body.BoundBox.intersect(fitting.BoundBox):
                    intersection = fitting.common(body)
                    if sum(s.Volume for s in intersection.Solids) > 1e-6:
                        raise ValueError("End fitting interferes with the run or the other fitting")
            solids.append(fitting)
        return solids[0] if len(solids) == 1 else Part.makeCompound(solids)
    except (TypeError, KeyError, RuntimeError, ArithmeticError, Part.OCCError) as exc:
        raise ValueError(f"Check route points, stock and bend dimensions · {exc}") from exc


def cut_layout(route):
    """Display-only straight stock for the cut list, in work-frame coordinates."""
    from FreeCAD import Vector
    import Part

    frame = route.frame
    pitch = route.outside * 1.4
    shapes = []
    sizes = [(length, route.diameter, route.bore) for length in route.cuts]
    if route.jacket:
        sizes.append((route.length, route.outside, route.outside - 2 * route.jacket))
    for i, (length, od, bore) in enumerate(sizes):
        p = Vector(*frame.point((0, i * pitch, 0)))
        v = Vector(*frame.x)
        shape = Part.makeCylinder(od / 2, length, p, v)
        if bore:
            shape = shape.cut(Part.makeCylinder(bore / 2, length, p, v))
        shapes.append(shape)
    return shapes
