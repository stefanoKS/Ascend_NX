"""Edge and shared-face details, preserving whole-edge OCCT fillet and chamfer behavior."""

from math import pi, isclose
from itertools import combinations

import FreeCAD  # noqa: F401  Register the bundled Part module.
import Part

from core.cad_values import location, axis, bounds
from detailing.solids import solid
from direct.seeds import cylinder_kind
from machining.fields import DEFAULTS as MACHINING
from machining.finishing import selected
from .edge_selections import bind as bind
from .edge_sections import cutters, distances
from modeling.fields import DEFAULTS
from modeling.picks import picked_edges
from modeling.sections import Inputs, TOL

OPERATIONS = ("fillet", "chamfer", "face_blend")
COMMON = dict(reverse=False, start_stop=0, end_stop=0)
BLEND = dict(
    **COMMON, blend_type="Constant", end_radius=3, radius_points=[], interpolation="Smooth"
)
CHAMFER = dict(**COMMON, chamfer_type="Symmetric", distance2=2, angle=45)
CHOICES = {
    "blend_type": ("Constant", "Variable"),
    "interpolation": ("Smooth", "Linear"),
    "chamfer_type": ("Symmetric", "Two distances", "Distance and angle"),
}


def settings(op, args, q):
    template = DEFAULTS.get(op) or MACHINING[op]
    raw = {**template, **(CHAMFER if op == "chamfer" else BLEND), **args}
    return Inputs(raw, q)


def _standard(op, args, q, frames, shapes):
    if op == "face_blend":
        from machining.kernel import build
    else:
        from modeling.kernel import build
    return build(op, args, q, frames, shapes)


def selection(op, body, v):
    if op != "face_blend":
        return picked_edges(body, v.points("edges", 3))
    pair = selected(body, v)
    if len(pair) != 2:
        raise ValueError("Select two neighboring support faces")
    edges = [e for e in pair[0].Edges if any(e.isSame(other) for other in pair[1].Edges)]
    if len(edges) != 1:
        raise ValueError("The support faces must share one edge")
    return edges


def _ring(body, edge, v):
    if v.number("start_stop") or v.number("end_stop"):
        raise ValueError("Stop distances apply to straight edges only")
    faces = body.ancestorsOfType(edge, Part.Face)
    planes = [f for f in faces if isinstance(f.Surface, Part.Plane)]
    walls = [f for f in faces if isinstance(f.Surface, Part.Cylinder)]
    if len(planes) != 1 or len(walls) != 1:
        raise ValueError("Select a complete rim between a plane and a cylindrical wall")
    circle = edge.Curve
    o = location(circle)
    z = -planes[0].normalAt(0, 0)
    if z.cross(axis(circle)).Length > TOL:
        raise ValueError("Choose a rim normal to its cylindrical wall")
    sign = 1 if cylinder_kind(walls[0]) == "Bore" else -1
    radial, axial = distances(v, pi / 2)
    if sign < 0 and radial >= circle.Radius - TOL:
        raise ValueError("The first distance would erase the circular end")
    a = edge.valueAt(edge.FirstParameter)
    b = a + (a - o).normalize() * (radial * sign)
    c = a + z * axial
    section = Part.Face(Part.makePolygon([a, b, c, a]))
    return section.revolve(o, z, 360), pi * radial * axial * (circle.Radius + sign * radial / 3)


def _shared_corners(edges, tools):
    # Two straight chamfers ending at the same vertex remove a common wedge.
    # Verify their union instead of counting that wedge twice.
    pairs = list(zip(edges, tools))
    corners = False
    for (a, ta), (b, tb) in combinations(pairs, 2):
        if not bounds(ta).intersect(bounds(tb)):
            continue
        if any(u.isSame(v) for u in a.Vertexes for v in b.Vertexes):
            corners = True
        elif ta.common(tb).Volume > 1e-7:
            raise ValueError("Nonadjacent chamfers would cross")
    if not corners:
        raise ValueError("A chamfer breaks through the target wall")
    return tools[0].fuse(tools[1:]).Volume


def build(op, args, q, frames, shapes):
    v = settings(op, args, q)
    basic = (
        v.raw["chamfer_type"] == "Symmetric"
        if op == "chamfer"
        else v.raw["blend_type"] == "Constant"
    )
    if basic and not v.number("start_stop") and not v.number("end_stop"):
        return _standard(op, args, q, frames, shapes)
    if v.raw["target"] not in shapes:
        raise ValueError("Choose an input solid")
    body = solid(shapes[v.raw["target"]].copy())
    edges = selection(op, body, v)
    if not edges:
        raise ValueError("Pick one or more edges for these options")
    if len(edges) > 128:
        raise ValueError("Select up to 128 detail edges")
    rim = None
    if op == "chamfer" and any(isinstance(e.Curve, Part.Circle) and not e.isClosed() for e in edges):
        from detailing.tangent_chamfer import rim_cutters

        rim = rim_cutters(body, edges, v)
    tools = []
    removed = 0
    for i, edge in enumerate(edges, 1):
        try:
            circular = op == "chamfer" and isinstance(edge.Curve, Part.Circle) and edge.isClosed()
            pieces = ([rim[i - 1]] if rim else
                      [_ring(body, edge, v)] if circular else cutters(body, edge, op, v))
            for tool, expected in pieces:
                if not tool.isValid() or not isclose(
                    tool.Volume, expected, rel_tol=1e-7, abs_tol=1e-7
                ):
                    raise ValueError("Invalid cross-section or radius transition")
                removed += expected
                tools.append(tool)
        except ValueError as exc:
            raise ValueError(f"Edge {i} · {exc}") from exc
    result = solid(body.cut(tools).removeSplitter())
    if (
        op == "chamfer"
        and len(edges) > 1
        and not isclose(body.Volume - result.Volume, removed, rel_tol=1e-7, abs_tol=1e-6)
    ):
        removed = _shared_corners(edges, tools)
    if not isclose(body.Volume - result.Volume, removed, rel_tol=1e-7, abs_tol=1e-6):
        raise ValueError("The selected details overlap or break through an adjacent face")
    result.check(True)
    return result
