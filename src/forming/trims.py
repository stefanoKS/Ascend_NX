"""Trim loops, replacement boundary curves, mirrored seams and open sheet networks."""

from itertools import combinations
import numpy as np
from FreeCAD import Vector
import Part

from modeling.curves import wire
from modeling.surface.patches import _sheet
from modeling.picks import _sides, boundaries, boundary_rows
from modeling.surface.surface_jets import _boundary, _surface, _net
from modeling.sweep.sweep_profiles import _rail, _rail_net
from modeling.surfaces import _checked, _sew, free_edges
from modeling.surface.surface_fit import _guard
from modeling.sections import TOL
from .loft import _unify


def _islands(shape):
    shells = shape.Shells
    return shells + [f for f in shape.Faces if not shape.ancestorsOfType(f, Part.Shell)]


def gaps(result):
    parts = _islands(result)
    free = free_edges(result)
    text = f"{len(parts)} island(s) · {len(free)} free edges · {sum(e.Length for e in free):.6g} mm open"
    if 1 < len(parts) <= 20:
        pairs = (
            (a.distToShape(b)[0], i + 1, j + 1)
            for (i, a), (j, b) in combinations(enumerate(parts), 2)
        )
        distance, i, j = min(pairs)
        text += f"\nClosest islands {i} and {j} · {distance:.6g} mm gap"
    return text


def quilt(tools, v):
    if not 2 <= len(tools) <= 200:
        raise ValueError("Select 2–200 sheet bodies to quilt")
    faces = [f.copy() for t in tools for f in _sheet(t).Faces]
    tolerance = v.positive("tolerance")
    if tolerance > 0.05 * min(f.Length for f in faces):
        raise ValueError("Reduce tolerance relative to the patch perimeter")
    sheet = Part.makeCompound(faces)
    sheet.sewShape(tolerance)
    if len(sheet.Faces) != len(faces):
        raise ValueError("Quilting would delete or split a patch. Check coincident sheets")
    if sheet.getTolerance(1) > tolerance + TOL:
        raise ValueError("The quilt exceeds the requested sewing tolerance")
    islands = _islands(sheet)
    if len(islands) > 1 and not v.flag("allow_gaps"):
        raise ValueError(gaps(sheet) + ". Choose Allow gaps to inspect the separate islands")
    return _checked(islands[0] if len(islands) == 1 else sheet)


def _snip(face, guide, v):
    loop = wire(guide, "Snip guide")
    if not loop.isClosed():
        raise ValueError("Choose a closed trimming loop")
    loop.check(True)
    for edge in loop.Edges:
        for p in edge.discretize(Number=17):
            if face.distToShape(Part.Vertex(p))[0] > 1e-6:
                raise ValueError("The complete guide must lie on the retained sheet")
    if any(w.distToShape(loop)[0] <= 1e-6 for w in face.Wires):
        raise ValueError("Keep the snip clear of existing boundaries and trim loops")
    # General Fuse constructs the p-curves on the source, including curved surfaces.
    # Classify by the unchanged outer perimeter instead of wire or face order.
    split, _ = face.generalFuse([loop])
    regions = split.Faces
    if len(regions) != 2 or any(not f.isValid() or f.Area <= TOL for f in regions):
        raise ValueError("The loop does not divide the sheet into two connected portions")
    outside = v.raw["snip_keep"] == "Outside"
    choices = [f for f in regions if (f.OuterWire.distToShape(face.OuterWire)[0] < 1e-6) == outside]
    if len(choices) != 1:
        raise ValueError("The snip must leave one connected portion")
    result = choices[0]
    if outside and len(result.Wires) != len(face.Wires) + 1:
        raise ValueError("Snip would remove an earlier trim. Choose a separate region")
    return _checked(result)


def _side(face, v):
    keys = _sides(face)
    picked = boundary_rows(v)
    if not picked:
        side = v.raw["boundary_side"]
        return side, keys.get(side)
    if len(picked) != 1:
        raise ValueError("Choose one sheet boundary")
    e = boundaries(face, picked, v.q)[0]
    for name, edge in keys.items():
        if edge.isSame(e):
            return name, e
    # Side tokens need four edges. A point selection may also identify a side
    # of a perforated face, provided the entire edge has the same UV extreme.
    a, b, c, d = face.ParameterRange
    points = [face.Surface.parameter(p) for p in e.discretize(Number=13)]
    for name, idx, value in (("U min", 0, a), ("U max", 0, b), ("V min", 1, c), ("V max", 1, d)):
        if all(abs(p[idx] - value) < 1e-7 for p in points):
            return name, e
    raise ValueError("Select an outer U or V side")


def _trim(face, v, side):
    fraction = v.number("fraction", None)
    if not 1e-6 < fraction < 1 - 1e-6:
        raise ValueError("Use an inward fraction between zero and one")
    a, b, c, d = face.ParameterRange
    interval = [a, b, c, d]
    index = ("U min", "U max", "V min", "V max").index(side)
    interval[index] += ((b - a) if index < 2 else (d - c)) * fraction * (-1 if index % 2 else 1)
    patch = face.Surface.toShape(*interval)
    cut = face.common(patch)
    if (
        len(cut.Faces) != 1
        or cut.Area >= face.Area - TOL
        or len(cut.Faces[0].Wires) != len(face.Wires)
    ):
        raise ValueError("The new boundary would cross a trim or disconnect the sheet")
    return _checked(cut.Faces[0])


def _replace(face, edge, guide, v):
    if edge is None:
        raise ValueError("Choose one complete rectangular boundary for replacement")
    original = _boundary(face, edge)
    curve = _rail(guide)
    if (original.value(0, 1) - curve.value(1)).Length < (
        original.value(0, 1) - curve.value(0)
    ).Length:
        curve.reverse()
    if max((original.value(i, 1) - curve.value(i)).Length for i in (0, 1)) > 1e-6:
        raise ValueError("The new edge must connect both original endpoints")
    order = int(v.choice("continuity")[1])
    original.increaseDegree(original.UDegree, max(original.VDegree, 2 * order + 1))
    _unify([curve], [original])
    net = _net(original)
    replacement = _rail_net(curve)
    replacement *= net[0, -1, 3] / replacement[0, 3]
    if not np.allclose(replacement[[0, -1]], net[[0, -1], -1], rtol=1e-10, atol=1e-6):
        raise ValueError("The replacement has incompatible endpoint weights")
    delta = replacement - net[:, -1]
    if np.abs(delta).max() < TOL:
        raise ValueError("The new boundary must differ from the existing edge")
    net[:, -order - 1 :] += delta[:, None, :]
    s = _surface(original, net)
    _guard(s, original)
    if any((s.value(u, 1) - curve.value(u)).Length > 1e-6 for u in np.linspace(0, 1, 41)):
        raise ValueError("The new sheet did not match the entire curve")
    result = s.toShape()
    if s.normal(0.5, 0).dot(face.normalAt(*face.Surface.parameter(s.value(0.5, 0)))) < 0:
        result.reverse()
    return _checked(result)


def _symmetric(face, v, frame):
    p = Vector(*frame.o)
    n = Vector(*frame.z)
    tol = v.positive("tolerance")

    def distance(x):
        return (x - p).dot(n)

    edges = [e for e in face.Edges if all(abs(distance(q)) <= tol for q in e.discretize(Number=17))]
    if len(edges) != 1:
        raise ValueError("Choose a mirror plane containing just one full sheet boundary")
    s = _boundary(face, edges[0])
    s.increaseDegree(s.UDegree, max(3, s.VDegree))
    old = s.copy()
    for i in range(1, s.NbUPoles + 1):
        last = s.NbVPoles
        x = s.getPole(i, last)
        if abs(distance(x)) > tol:
            raise ValueError("The seam control points lie outside tolerance")
        end = x - n * distance(x)
        s.setPole(i, last, end)
        if v.flag("align"):
            near = s.getPole(i, last - 1)
            s.setPole(i, last - 1, end + n * distance(near))
    _guard(s, old)
    poles = [distance(q) for row in s.getPoles() for q in row]
    if min(poles) < -TOL and max(poles) > TOL:
        raise ValueError("The mirror plane cuts through the sheet")
    for t in np.linspace(0, 1, 17):
        if abs(s.normal(t, 1).dot(n)) > 1e-6:
            raise ValueError("Turn on Align to make the mirrored seam tangent")
    first = s.toShape()
    if s.normal(0.5, 0).dot(face.normalAt(*face.Surface.parameter(s.value(0.5, 0)))) < 0:
        first.reverse()
    second = first.mirror(p, n)
    return _sew([first, second.Faces[0]], False, 1e-6)


def edit(op, face, v, frames, shape):
    if op == "snip_surface":
        return _snip(face, shape("guide"), v)
    if op == "edge_symmetry":
        if v.raw["plane"] not in frames:
            raise ValueError("Choose the symmetry plane")
        return _symmetric(face, v, frames[v.raw["plane"]])
    side, edge = _side(face, v)
    if op == "edit_boundary":
        return _trim(face, v, side)
    return _replace(face, edge, shape("guide"), v)
