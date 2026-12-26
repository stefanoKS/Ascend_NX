"""Exact bevels on a planar rim bounded by straight sides and cylindrical rounds."""

from math import degrees, pi

import Part

from core.cad_values import axis, location
from modeling.detail.edge_sections import distances
from modeling.sections import TOL


def rim_cutters(body, edges, values):
    """Construct adjoining wedge sectors using the same side on every segment."""
    if values.number("start_stop") or values.number("end_stop"):
        raise ValueError("Setbacks require straight edges")
    adjacent = [body.ancestorsOfType(e, Part.Face) for e in edges]
    if any(len(pair) != 2 for pair in adjacent):
        raise ValueError("Choose rim edges shared by two supports")
    caps = [face for face in adjacent[0] if isinstance(face.Surface, Part.Plane)
            and all(any(face.isSame(f) for f in pair) for pair in adjacent)]
    if len(caps) != 1:
        raise ValueError("Select edges along one planar rim")
    cap = caps[0]
    down = -cap.normalAt(0, 0)
    inset, depth = distances(values, pi / 2)
    area = inset * depth / 2
    tools = []
    for edge, pair in zip(edges, adjacent):
        side = next(f for f in pair if not f.isSame(cap))
        a = edge.valueAt(edge.FirstParameter)
        c = a + down * depth
        if isinstance(edge.Curve, Part.Line) and isinstance(side.Surface, Part.Plane):
            inward = -side.normalAt(0, 0)
            if abs(inward.dot(down)) > TOL:
                raise ValueError("A rounded rim requires right-angle side walls")
            section = Part.Face(Part.makePolygon([a, a + inward * inset, c, a]))
            tool = section.extrude(edge.valueAt(edge.LastParameter) - a)
            tools.append((tool, area * edge.Length))
        elif isinstance(edge.Curve, Part.Circle) and isinstance(side.Surface, Part.Cylinder):
            curve = edge.Curve
            if axis(curve).cross(down).Length > TOL or axis(side.Surface).cross(down).Length > TOL:
                raise ValueError("Choose a circular arc normal to its cylindrical wall")
            center = location(curve)
            u, ue, v, ve = side.ParameterRange
            uv = ((u + ue) / 2, (v + ve) / 2)
            sign = -1 if side.normalAt(*uv).dot(side.valueAt(*uv) - center) > 0 else 1
            if curve.Radius + sign * inset <= TOL:
                raise ValueError("The chamfer exceeds the corner radius")
            b = a + (a - center).normalize() * (sign * inset)
            sector = Part.Face(Part.makePolygon([a, b, c, a]))
            span = edge.LastParameter - edge.FirstParameter
            tool = sector.revolve(center, axis(curve), degrees(span))
            tools.append((tool, area * span * (curve.Radius + sign * inset / 3)))
        else:
            raise ValueError("Use straight sides and cylindrical arcs on the same planar rim")
    return tools
