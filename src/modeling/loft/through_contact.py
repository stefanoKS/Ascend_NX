"""Curved support constraints for lofts and fitted networks, in part coordinates."""

from dataclasses import dataclass
from math import sin, pi

import numpy as np
from scipy.interpolate import BSpline
import Part
from FreeCAD import Vector

from core.geometry_datums import face_by_token, face_token
from modeling.sections import TOL

# Keep the feature owner before the dot for native dependency/version tracking.
MARK = ".face:"


def reference(owner, shape, sub):
    token = face_token(shape, sub)
    if not token or not face_by_token(shape, token).isSame(shape.getElement(sub)):
        raise ValueError("Select a uniquely identifiable support face")
    return owner + MARK + token


def resolve(ref, shapes, v, label, order):
    owner, _, token = ref.partition(MARK)
    if not token or owner not in shapes:
        raise ValueError(f"Reselect the {label.lower()} support face")
    face = face_by_token(shapes[owner], token)
    angle = v.number("tangent_tolerance", "angle")
    curvature = v.number("curvature_tolerance", None) if order > 1 else .01
    if not 0 < angle < pi/2 or curvature <= 0:
        raise ValueError("Use a tangent angle between 0 and 90 degrees and positive curvature tolerance")
    return Support(face, label, v.positive("position_tolerance"), sin(angle), curvature)


def _unit(a):
    length = np.linalg.norm(a)
    if length < 1e-10:
        raise ValueError("Choose a nonsingular support and a transverse flow")
    return a / length


@dataclass
class Support:
    face: object
    label: str
    distance: float
    angle: float
    curvature: float

    def station(self, point):
        p = Vector(*point)
        if self.face.distToShape(Part.Vertex(p))[0] > self.distance + 1e-7:
            raise ValueError(f"{self.label} boundary misses the selected face or its trim")
        s = self.face.Surface
        a, b = s.parameter(p)
        if (s.value(a, b)-p).Length > self.distance + 1e-7:
            raise ValueError("Cannot project the boundary onto the support")

        def derivative(i, j):
            return np.asarray(tuple(s.getDN(a, b, i, j)))

        jac = np.column_stack([derivative(1, 0), derivative(0, 1)])
        normal = _unit(np.cross(*jac.T))
        return jac, normal, derivative

    def jet(self, point, tangent, derivatives, flow="Not specified", axis=None, verify=False):
        """Lift a transverse curve into support UV, retaining free tangential rates.

        The normal components of acceleration and jerk follow from the chain
        rule. The last term in jerk includes the UV acceleration of the curve.
        """
        jac, n, dn = self.station(point)
        t = _unit(tangent)
        if abs(t @ n) > self.angle + 1e-10:
            raise ValueError(f"{self.label} runs across the support instead of along it")
        velocity = derivatives[0]
        rate = velocity - n * (velocity @ n)
        if flow != "Not specified":
            if flow == "Perpendicular":
                direction = np.cross(n, t)
            elif flow == "Isoparametric":
                direction = min(map(_unit, jac.T), key=lambda x: abs(t @ x))
            elif flow == "Vector" and axis and abs(n @ axis.z) < 1e-7:
                direction = np.array(axis.z)
            else:
                raise ValueError("Use a transverse tangent vector or perpendicular flow on curved faces")
            direction = _unit(direction)
            rate = direction * (rate @ direction)
        speed = np.linalg.norm(rate)
        if speed < TOL or np.linalg.norm(np.cross(t, rate)) < speed * 1e-7:
            raise ValueError("End tangent vanishes. Choose another support or flow")
        if verify and abs(_unit(np.cross(t, velocity)) @ n) < np.sqrt(1-self.angle**2)-1e-12:
            raise ValueError(f"{self.label} exceeds the support tangent tolerance")
        if len(derivatives) == 1:
            return [rate]
        inverse = np.linalg.pinv(jac)
        u, v = inverse @ rate
        uu, uv, vv = dn(2, 0), dn(1, 1), dn(0, 2)
        normal2 = u*u*uu + 2*u*v*uv + v*v*vv
        delta = (normal2 - derivatives[1]) @ n
        if verify and abs(delta)/speed**2 > self.curvature + 1e-9:
            raise ValueError(f"{self.label} exceeds the support curvature tolerance")
        accel = derivatives[1] + n*delta
        if len(derivatives) == 2:
            return [rate, accel]
        a, b = inverse @ (accel - normal2)
        normal3 = (u**3*dn(3, 0) + 3*u*u*v*dn(2, 1) + 3*u*v*v*dn(1, 2) + v**3*dn(0, 3)
                   + 3*(u*a*uu + (u*b+v*a)*uv + v*b*vv))
        delta = (normal3 - derivatives[2]) @ n
        if verify and abs(delta)/speed**3 > 1e-5:
            raise ValueError(f"{self.label} misses third-order contact. Refine the boundary")
        return [rate, accel, derivatives[2] + n*delta]


def _collocation(knots, degree):
    count = len(knots)-degree-1
    if count > 512:
        raise ValueError("Use up to 512 poles along a constrained boundary")
    grid = np.array([np.mean(knots[i+1:i+degree+1]) for i in range(count)])
    basis = BSpline(knots, np.eye(count), degree)
    return grid, basis(grid)


def _adjacent(face, base, positions, velocities, grid, tolerance):
    """Use side-edge rates at both corners of one complete, open boundary."""
    ends = [Vector(*positions[i]) for i in (0, -1)]
    def matches(edge):
        if edge.isSeam(face) or edge.isClosed():
            return False
        a, b = (edge.valueAt(u) for u in edge.ParameterRange)
        return any(max((a-x).Length, (b-y).Length) <= 1e-6 for x, y in (ends, ends[::-1]))
    edges = [e for e in face.Edges if matches(e)]
    if len(edges) != 1 or any(edges[0].distToShape(Part.Vertex(base.value(t)))[0] > tolerance
                              for t in grid):
        raise ValueError("Adjacent edges requires a complete, open support boundary")
    rates = []
    for p, i in zip(ends, (0, -1)):
        candidates = [edge.tangentAt(u) for edge in face.Edges
                      if not edge.isSame(edges[0]) and not edge.isSeam(face)
                      for u in edge.ParameterRange if (edge.valueAt(u)-p).Length <= 1e-6]
        if len(candidates) != 1:
            raise ValueError("Select a face with a unique side edge at each corner")
        direction = np.array(tuple(candidates[0]))
        rates.append(direction * (direction @ velocities[i]))
    return (1-grid[:, None])*rates[0] + grid[:, None]*rates[1]


def loft_end(base, data, i, nxt, sign, support, order, raw, frames):
    """Interpolate homogeneous derivative rows in the unchanged section basis."""
    grid, matrix = _collocation(base.KnotSequence, base.Degree)
    pts = matrix @ data[i]
    other = matrix @ data[nxt]
    positions = pts[:, :3] / pts[:, 3:]
    velocities = sign*(len(data)-1)*(other[:, :3] / other[:, 3:] - positions)
    flow = raw["flow"]
    if flow == "Adjacent edges":
        velocities = _adjacent(support.face, base, positions, velocities, grid, support.distance)
        flow = "Not specified"
    jets = [support.jet(p, np.array(tuple(base.getDN(x, 1))), [rate] + [np.zeros(3)]*(order-1),
                        flow, frames.get(raw["flow_axis"]))
            for x, p, rate in zip(grid, positions, velocities)]
    rows = []
    for d, values in enumerate(zip(*jets), 1):
        poles = np.zeros_like(pts)
        poles[:, :3] = np.linalg.solve(matrix, pts[:, 3:] * values)
        rows.append((d, poles))
    return rows


def _sample(surface, side, x, order):
    y = float(side % 2)
    def derivative(i, j):
        args = (x, y, i, j) if side < 2 else (y, x, j, i)
        return np.array(tuple(surface.getDN(*args)))
    point = surface.value(x, y) if side < 2 else surface.value(y, x)
    return point, derivative(1, 0), [derivative(0, k) for k in range(1, order+1)]


def verify(surface, side, support, order):
    knots = surface.getUKnots() if side < 2 else surface.getVKnots()
    samples = np.unique(np.r_[np.linspace(0, 1, 33), knots,
                              (np.array(knots[1:])+knots[:-1])/2])
    for x in samples:
        support.jet(*_sample(surface, side, x, order), verify=True)


def _adjust(surface, side, support, order):
    """Solve a clamped, nonrational network's outer rows for corrected derivatives."""
    along = (surface.UKnotSequence, surface.UDegree)
    across = (surface.VKnotSequence, surface.VDegree)
    if side >= 2:
        along, across = across, along
    grid, matrix = _collocation(*along)
    offsets = []
    for x in grid:
        p, t, rates = _sample(surface, side, x, order)
        offsets.append(np.asarray(support.jet(p, t, rates)) - rates)
    knots, degree = across
    n = len(knots)-degree-1
    end = side % 2
    indices = [n-1-k if end else k for k in range(1, order+1)]
    basis = BSpline(knots, np.eye(n)[:, indices], degree)
    weights = np.array([basis(end, nu=k) for k in range(1, order+1)])
    rhs = np.linalg.solve(matrix, np.reshape(offsets, (len(grid), -1)))
    changes = rhs.reshape(-1, order, 3).swapaxes(0, 1)
    delta = np.linalg.solve(weights, changes.reshape(order, -1))
    for a, row in zip(indices, delta.reshape(order, -1, 3)):
        for b, shift in enumerate(row):
            u, v = (b+1, a+1) if side < 2 else (a+1, b+1)
            surface.setPole(u, v, surface.getPole(u, v) + Vector(*shift))


def crossings(sections, paths, planes, v):
    """Reject incompatible rails even if a local edit could hide the mismatch."""
    from modeling.curves import wire
    from modeling.sweep.sweep_alignment import orient
    from modeling.sweep.sweep_network import _inputs

    guides = orient([wire(p, "Guide") for p in paths], v.raw["guides"], v.raw["guide_flips"])
    primary, cross, _ = _inputs(sections, guides, v)
    for side, (support, _) in enumerate(planes):
        if not isinstance(support, Support):
            continue
        for path in (cross if side < 2 else primary).paths:
            s = path.stations[-1 if side%2 else 0]
            _, normal, _ = support.station(path.at(s))
            if abs(normal @ path.at(s, tangent=True)) > support.angle + 1e-10:
                raise ValueError(f"{path.name} is not tangent to the selected support face")


def fitted(shape, planes, tolerance):
    """Local edits bounded by the convex hull of the pole displacements."""
    from modeling.surface.surface_fit import _guard
    from modeling.surfaces import _checked
    from .through_rebuild import verify_planes

    initial = shape.Faces[0].Surface
    sides = [(i, face, order) for i, (face, order) in enumerate(planes) if isinstance(face, Support)]
    if initial.isURational() or initial.isVRational():
        raise ValueError("Choose a nonrational fitted network")
    for distance in (.12, .04, .012, .004, .001):
        surface = initial.copy()
        for side, support, order in sides:
            insert = surface.insertVKnot if side < 2 else surface.insertUKnot
            degree = surface.VDegree if side < 2 else surface.UDegree
            if order >= degree:
                raise ValueError(f"Choose quintic for G{order} contact")
            for k in range(1, order+2):
                t = distance*k/(order+1)
                insert(1.-t if side%2 else t, 1, 1e-12, False)
        before = np.asarray(surface.getPoles())
        for side, support, order in sides:
            _adjust(surface, side, support, order)
        shift = np.max(np.linalg.norm(np.asarray(surface.getPoles())-before, axis=-1))
        if shift <= tolerance:
            verify_planes(surface, planes)
            _guard(surface, initial)
            return _checked(surface.toShape())
    raise ValueError("Support contact moves the fitted network beyond position tolerance")
