"""Controlled cross sections and exact translational envelopes."""

from math import isclose, pi

from FreeCAD import Vector
import Part
import numpy as np

from core.frames import along
from modeling.curves import endpoint, parameter
from modeling.surface.network import _compatible, _edge, _segment
from modeling.surface.patches import _sheet, _single
from modeling.sections import TOL
from modeling.surface.surface_jets import _bezier_rows, _boundary, _face, _jets, _speed, _surface, _verify, from_net
from modeling.surfaces import _checked, _guide, _pipe
from modeling.surface.transitions import _edge as picked_side


def _rail(shape):
    edge = _edge(shape, "Boundary")
    lo, hi = edge.ParameterRange
    if edge.Orientation == "Reversed":
        lo, hi = hi, lo
    return _segment(edge, lo, hi)


def _rail_net(c):
    w = np.asarray(c.getWeights())[:, None]
    return np.concatenate((np.asarray(c.getPoles(), dtype=float) * w, w), axis=1)


def _section(first, second, axis, v):
    from modeling.surface.surface_fit import _guard

    a, b = _rail(first), _rail(second)
    if v.flag("reverse_second"):
        b.reverse()
    _compatible(a, b)
    first, last = _rail_net(a), _rail_net(b)
    if not np.allclose(first[:, 3], last[:, 3], rtol=1e-9, atol=1e-10):
        raise ValueError("Choose section rails with compatible rational weights")
    middle = (first + last) * 0.5
    middle[:, :3] += 2 * v.number("height") * np.asarray(axis.z) * middle[:, 3:]
    net = np.stack((first, middle, last), axis=1)
    support = from_net(net, a.getMultiplicities(), [3, 3], a.getKnots(), [0, 1], a.Degree, 2)
    _guard(support)
    for t in np.linspace(0, 1, 21):
        if (support.value(t, 0) - support.value(t, 1)).Length <= TOL:
            raise ValueError("Separate the rails or reverse the second direction")
    return _checked(support.toShape())


def _styled(target, guide, v):
    side = picked_side(_sheet(target), v)
    face = _single(target)
    support = _boundary(face, side)
    rail = _rail(guide)

    def fit(reverse):
        return sum(
            (support.value(i, 1) - rail.value(1 - i if reverse else i)).Length for i in (0, 1)
        )

    if (fit(True) < fit(False)) != v.flag("reverse_second"):
        rail.reverse()
    degree = max(support.UDegree, rail.Degree)
    rail.increaseDegree(degree)
    support.increaseDegree(degree, support.VDegree)
    for k, m in zip(support.getUKnots()[1:-1], support.getUMultiplicities()[1:-1]):
        rail.insertKnot(k, m, 1e-12, False)
    for k, m in zip(rail.getKnots()[1:-1], rail.getMultiplicities()[1:-1]):
        support.insertUKnot(k, m, 1e-12, False)
    if support.NbUPoles != rail.NbPoles or not np.allclose(
        rail.KnotSequence, support.UKnotSequence, atol=1e-11, rtol=0
    ):
        raise ValueError("Cannot align the guide with the selected side")
    continuity = v.choice("continuity")
    order = int(continuity[1])
    influence = v.number("influence", None)
    if influence <= 0:
        raise ValueError("Use a positive tangent influence")
    span = influence * (rail.value(0.5) - support.value(0.5, 1)).Length / _speed(support)
    rows = _bezier_rows(_jets(support, order), order + 1, span)
    net = np.stack([*rows, _rail_net(rail)], axis=1)
    surface = _surface(support, net, order + 1)
    _verify(surface, 0, support, continuity)
    for u in np.linspace(0, 1, 17):
        if (surface.value(u, 1) - rail.value(u)).Length > 1e-6:
            raise ValueError("The transition misses the guide")
    return _face(surface, face, 0)


def _straight(path):
    direction = endpoint(path.OrderedEdges[0])[1]
    return all(
        isinstance(e.Curve, Part.Line) and endpoint(e)[1].dot(direction) > 1 - 1e-10
        for e in path.OrderedEdges
    )


def _revolved(path, radii, solid):
    origin, axis = endpoint(path.OrderedEdges[0])
    radial = Vector(*along(tuple(origin), tuple(axis)).x)
    end = origin + axis * path.Length
    start, middle, finish = radii
    control = 2 * middle - 0.5 * (start + finish)
    p, q = origin + radial * start, end + radial * finish
    if abs(middle - control) < TOL:
        curve = Part.makeLine(p, q)
    else:
        denominator = start - 2 * control + finish
        t = (start - control) / denominator
        if 0 < t < 1 and start * (1 - t) ** 2 + 2 * control * t * (1 - t) + finish * t * t <= TOL:
            raise ValueError("The interpolated diameter would collapse on the guide")
        c = Part.BSplineCurve()
        c.buildFromPolesMultsKnots(
            [p, (origin + end) * 0.5 + radial * control, q], [3, 3], [0, 1], False, 2
        )
        curve = c.toShape()
    geometry = curve
    if solid:
        geometry = Part.Face(
            Part.Wire(
                [curve, Part.makeLine(q, end), Part.makeLine(end, origin), Part.makeLine(origin, p)]
            )
        )
    result = geometry.revolve(origin, axis, 360)
    if not solid:
        f = result.Faces[0]
        if f.normalAt(*f.Surface.parameter(p)).dot(radial) < 0:
            result.reverse()
    return _checked(result, solid)


def _station(path, distance):
    for e in path.OrderedEdges:
        if distance <= e.Length + TOL:
            u = parameter(e, distance)
            return e.valueAt(u), e.tangentAt(u) * (-1 if e.Orientation == "Reversed" else 1)
        distance -= e.Length
    raise ValueError("Could not resolve the final sweep station")


def _variable(guide, v):
    path = _guide(guide)
    if path.isClosed():
        raise ValueError("Select an open spine")
    radii = [v.positive(k) / 2 for k in ("diameter", "mid_diameter", "end_diameter")]
    solid = v.choice("output") == "Solid"
    tolerance = v.positive("tolerance")
    frenet = v.choice("orientation") == "Frenet"
    if _straight(path):
        return _revolved(path, radii, solid)
    for e in path.OrderedEdges:
        if any(
            e.curvatureAt(t) * max(radii) >= 1 - 1e-8 for t in np.linspace(*e.ParameterRange, 25)
        ):
            raise ValueError("Reduce the diameters to clear the local bend radius")
    profiles = []
    for i, r in enumerate(radii):
        center, tangent = _station(path, path.Length * i * 0.5)
        profiles.append(Part.Wire([Part.makeCircle(r, center, tangent)]))
    result = _pipe(path, profiles, solid, frenet)
    faces = result.Faces
    for j, ring in enumerate(profiles, 1):
        for p in ring.discretize(Number=33):
            if min(f.distToShape(Part.Vertex(p))[0] for f in faces) > tolerance + TOL:
                raise ValueError(
                    f"Sweep misses section {j}. Adjust the path, orientation or tolerance"
                )
    return result


def _envelope(target, guide):
    path = _guide(guide)
    if not _straight(path) or len(target.Solids) != 1:
        raise ValueError("Choose one solid and a straight translation guide")
    initial = target.Solids[0].copy()
    delta = endpoint(path.OrderedEdges[-1], True)[0] - endpoint(path.OrderedEdges[0])[0]
    if delta.Length <= TOL:
        raise ValueError("The guide has no translation")
    faces = initial.Faces
    end = initial.translated(delta)
    if len(faces) == 1 and isinstance(faces[0].Surface, Part.Sphere):
        s = faces[0].Surface
        if not isclose(initial.Volume, 4 * pi * s.Radius**3 / 3, rel_tol=1e-8):
            raise ValueError("Choose a complete sphere")
        # Use exact hemispheres aligned with travel. An oblique boolean
        # between two complete spheres and the cylinder can split the seams.
        pipe = Part.makeCylinder(s.Radius, delta.Length, s.Center, delta)
        first = Part.makeSphere(s.Radius, s.Center, delta, -90, 0, 360)
        last = Part.makeSphere(s.Radius, s.Center + delta, delta, 0, 90, 360)
        result = pipe.fuse((first, last))
    else:
        # Every material interval along travel grows from its forward end.
        # Extruding only forward faces retains concave pockets and through holes.
        additions = []
        for f in faces:
            if isinstance(f.Surface, Part.Plane):
                if f.normalAt(0, 0).dot(delta) > TOL:
                    additions.append(f.extrude(delta))
            elif not (
                isinstance(f.Surface, Part.Cylinder) and f.Surface.Axis.cross(delta).Length < TOL
            ):
                raise ValueError("Use planar walls, cylinders parallel to travel or one sphere")
        if not additions:
            raise ValueError("No forward travel faces")
        result = initial.fuse(tuple(additions))
    result = result.removeSplitter()
    if len(result.Solids) != 1 or result.Volume <= initial.Volume:
        raise ValueError("Translation did not produce one swept envelope")
    result = _checked(result.Solids[0], True)
    for part in (initial, end):
        if not isclose(result.common(part).Volume, part.Volume, rel_tol=1e-7, abs_tol=1e-6):
            raise ValueError("The envelope misses a terminal position")
    return result


def profile(op, v, shape, frame):
    if op == "section_surface":
        return _section(shape("section"), shape("second"), frame("axis"), v)
    if op == "styled_sweep":
        return _styled(shape("target"), shape("guide"), v)
    if op == "variational_sweep":
        return _variable(shape("guide"), v)
    return _envelope(shape("target"), shape("guide"))
