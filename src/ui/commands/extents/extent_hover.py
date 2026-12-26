"""Short-lived cursor queries on a single exact section partition."""

import Part
from FreeCAD import Vector

from core.cad_values import bounds
from modeling.sections import TOL


def _boxes(objects):
    for shape in objects:
        b = bounds(shape)
        yield b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax, shape


def _candidates(boxes, point, gap):
    x, y, z = point
    left, right, low, high, back, front = x-gap, x+gap, y-gap, y+gap, z-gap, z+gap
    for a, b, c, d, e, f, shape in boxes:
        if right >= a and left <= d and high >= b and low <= e and front >= c and back <= f:
            yield shape


class Hover:
    """Only skip distant entities. A click always rechecks the full partition."""

    def __init__(self, profile):
        self.profile = profile
        self.edges = tuple(_boxes(profile.boundary.Edges))
        self.cells = tuple(_boxes(profile.cells))
        self.verified = set()
        self.last = None

    def at(self, point, tolerance):
        try:
            v = Vector(*point)
            if (v - self.profile.project(v)).Length > TOL:
                return None
            if self.last:
                center, radius, face = self.last
                if (v-center).Length + tolerance + TOL < radius:
                    return face
            hits = [f for f in _candidates(self.cells, point, TOL) if f.isInside(v, TOL, True)]
            if len(hits) != 1:
                return None
            cell = hits[0]
            if id(cell) not in self.verified:
                confirmed = self.profile.pick(point, tolerance=tolerance)
                self.verified.add(id(confirmed))
                # A disk smaller than the nearest exact source edge cannot
                # cross a boundary, including overhanging divider segments.
                radius = self.profile.boundary.distToShape(Part.Vertex(v))[0]
                self.last = v, radius, confirmed
                return confirmed
            # Include open cutters, even those that don't bound a face.
            vertex = None
            for edge in _candidates(self.edges, point, tolerance + TOL):
                if vertex is None:
                    vertex = Part.Vertex(v)
                if edge.distToShape(vertex)[0] <= tolerance:
                    return None
            return cell
        except (Part.OCCError, RuntimeError, ValueError):
            return None
