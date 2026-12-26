"""Physical properties, analytic measurements and reversible inspection geometry."""

from math import acos, degrees, isfinite

import Part
from FreeCAD import Vector

from core.frames import add, dot, mul, sub
from .results import Result, BLUE, PINK, TEAL, AMBER


def bounds(shape):
    b = shape.optimalBoundingBox(False)
    return (b.XMin, b.YMin, b.ZMin), (b.XMax, b.YMax, b.ZMax)


def volume(shape):
    return sum(s.Volume for s in shape.Solids)


def single(shape, kind):
    options = getattr(shape, kind + "s")
    if len(options) != 1:
        raise ValueError("Select a single " + kind.lower() + ".")
    return options[0]


def analytic(shape):
    if shape.ShapeType == "Face" or (not shape.Solids and len(shape.Faces) == 1):
        return shape.Faces[0].Surface
    if not shape.Faces and len(shape.Edges) == 1:
        return shape.Edges[0].Curve


def direction(shape):
    obj = analytic(shape)
    if isinstance(obj, Part.Plane):
        return tuple(shape.Faces[0].normalAt(0, 0)), "normal"
    if isinstance(obj, Part.Line):
        edge = shape.Edges[0]
        v = edge.tangentAt(edge.FirstParameter)
        return tuple(v), "line"
    if isinstance(obj, (Part.Circle, Part.Cylinder, Part.Cone, Part.Ellipse)):
        return tuple(obj.Axis), "axis"
    return None, None


def mass_properties(pick, density=None):
    # The kernel's solid inertia tensor is centroidal, in the placed axes,
    # and uses unit volumetric density. Shift each part to the mass centroid.
    import numpy as np

    solids = pick.shape.Solids
    if not solids:
        raise ValueError("Select a solid body or an assembly containing solids.")
    densities = pick.densities if density is None else [density] * len(solids)
    if len(densities) != len(solids) or any(d <= 0 or not isfinite(d) for d in densities):
        raise ValueError("Enter a positive density in g/cm³.")
    if any(s.Volume <= 0 for s in solids):
        raise ValueError("Check orientation and volume of the selected solids.")
    rate = np.array(densities) / 1000
    masses = rate * np.array([s.Volume for s in solids])
    centers = np.array([tuple(s.CenterOfMass) for s in solids])
    center = np.average(centers, axis=0, weights=masses)
    inertia = np.zeros((3, 3))
    for s, r, m, c in zip(solids, rate, masses, centers):
        d = c - center
        tensor = np.array(s.MatrixOfInertia.A).reshape(4, 4)[:3, :3]
        inertia += r * tensor + m * (np.eye(3) * np.dot(d, d) - np.outer(d, d))
    principal, axes = np.linalg.eigh(inertia)
    out = Result()
    out.put("Mass", float(sum(masses)), "g")
    out.put("Center of gravity", tuple(center), "mm")
    out.put("Volume", volume(pick.shape), "mm³")
    out.put("Surface area", sum(s.Area for s in solids), "mm²")
    out.put("Solids", len(solids))
    if len(set(densities)) == 1:
        out.put("Density", densities[0], "g/cm³")
    else:
        out.put("Density", "Per body")
    out.put("Principal moments", tuple(principal), "g·mm²")
    for i, axis in enumerate("XYZ"):
        out.put("Inertia " + axis + " row", tuple(inertia[i]), "g·mm²")
        out.put("Principal axis " + str(i + 1), tuple(axes[:, i]))
    out.mark(center, "CG")
    out.notes.append(
        "Inertia about the center of gravity in displayed XYZ. Repeated solids count once per occurrence. Overlaps are included."
    )
    return out


def measure(pick):
    s = pick.shape
    out = Result()
    if s.ShapeType == "Vertex" or (len(s.Vertexes) == 1 and not s.Edges):
        p = tuple(s.Vertexes[0].Point)
        out.put("Position", p, "mm")
        out.mark(p, "Point")
        return out
    obj = analytic(s)
    if obj is not None:
        out.put("Geometry", type(obj).__name__)
        if isinstance(obj, (Part.Circle, Part.Cylinder, Part.Sphere)):
            out.put("Diameter", 2 * obj.Radius, "mm")
            out.put("Radius", obj.Radius, "mm")
            if isinstance(obj, Part.Circle):
                c = obj.Location
                p = s.Edges[0].valueAt(s.Edges[0].FirstParameter)
            elif isinstance(obj, Part.Cylinder):
                f = s.Faces[0]
                a, b, u, v = f.ParameterRange
                p = f.valueAt((a + b) / 2, (u + v) / 2)
                c = obj.Center + obj.Axis * obj.Axis.dot(p - obj.Center)
                out.put("Axial span", abs(v - u), "mm")
            else:
                c = obj.Center
                p = c + Vector(obj.Radius, 0, 0)
            out.put("Axis point" if isinstance(obj, Part.Cylinder) else "Center", tuple(c), "mm")
            out.line([2 * c - p, p])
            out.mark(c, "Ø")
        if isinstance(obj, Part.Ellipse):
            out.put("Major radius", obj.MajorRadius, "mm")
            out.put("Minor radius", obj.MinorRadius, "mm")
        vec, role = direction(s)
        if vec:
            out.put(role.capitalize() + " direction", vec)
    if s.Solids:
        out.put("Volume", volume(s), "mm³")
        out.put("Mass", mass_properties(pick).values["Mass"], "g")
    if s.Faces:
        out.put("Area", s.Area, "mm²")
    if s.Edges:
        out.put("Total edge length" if s.Faces else "Length", sum(e.Length for e in s.Edges), "mm")
    if not s.Faces and len(s.Edges) == 1:
        e = s.Edges[0]
        p, q = e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter)
        if not e.isClosed():
            out.put("Start", tuple(p), "mm")
            out.put("End", tuple(q), "mm")
            out.put("End − start", tuple(q - p), "mm")
        if isinstance(obj, Part.Circle):
            out.put("Sweep", degrees(e.Length / obj.Radius), "°")
    if s.ShapeType != "Vertex" and hasattr(s, "CenterOfMass"):
        out.put("Centroid", tuple(s.CenterOfMass), "mm")
    lo, hi = bounds(s)
    out.put("XYZ span", sub(hi, lo), "mm")
    out.put("Minimum XYZ", lo, "mm")
    out.put("Maximum XYZ", hi, "mm")
    out.trace(s)
    return out


def minimum_distance(first, second):
    a, b = first.shape, second.shape
    gap, points, _ = a.distToShape(b)
    if not points:
        raise ValueError("No closest points were found.")
    p, q = points[0]
    out = Result()
    out.put("Minimum distance", gap, "mm")
    out.put("Point A", tuple(p), "mm")
    out.put("Point B", tuple(q), "mm")
    out.put("B − A", tuple(q - p), "mm")
    x, first_role = direction(a)
    y, second_role = direction(b)
    if x and y:
        angle = degrees(acos(max(-1, min(1, dot(x, y)))))
        small = min(angle, 180 - angle)
        out.put(
            "Angle",
            90 - small if (first_role == "normal") != (second_role == "normal") else small,
            "°",
        )
        out.put("Directed angle", angle, "°")
        out.notes.append(
            f"Directed angle compares the first {first_role} with the second {second_role}."
        )
    out.mark(p, "A" if gap > 1e-7 else "A · B", BLUE)
    if gap > 1e-7:
        out.mark(q, "B", AMBER)
        out.line([p, q], PINK)
    if len(points) > 1:
        out.notes.append("Showing one of the closest point pairs.")
    return out


def compare(first, second):
    a, b = first.shape, second.shape
    if not a.Solids or not b.Solids:
        raise ValueError("Select two solids for material comparison.")
    removed = a.cut(b)
    added = b.cut(a)
    if any(s.isNull() or not s.isValid() for s in (removed, added)):
        raise ValueError("Check the selected solids. The difference is invalid.")
    out = Result()
    out.put("Added · teal", volume(added), "mm³")
    out.put("Removed · rose", volume(removed), "mm³")
    out.put("Net change", volume(b) - volume(a), "mm³")
    out.put("Volume A", volume(a), "mm³")
    out.put("Volume B", volume(b), "mm³")
    out.trace(removed, PINK)
    out.trace(added, TEAL)
    for s, name, color in ((removed, "Removed", PINK), (added, "Added", TEAL)):
        if s.Solids:
            out.mark(s.Solids[0].CenterOfMass, name, color)
    out.notes.append(
        "A is the baseline. Colored outlines show the exact Boolean differences at the displayed placements."
    )
    return out


def section(pick, frame, offset=0):
    shape = pick.shape
    if not shape.Faces:
        raise ValueError("Select a solid or sheet for the cross section.")
    box = shape.optimalBoundingBox(False)
    center = tuple(box.Center)
    # Center the cutting tool at the projection of the bounding-box center so
    # a distant datum origin cannot accidentally truncate a section.
    origin = add(center, mul(frame.z, offset - dot(sub(center, frame.o), frame.z)))
    span = box.DiagonalLength + 1
    corner = sub(origin, mul(add(frame.x, frame.y), span / 2))
    plane = Part.makePlane(span, span, Vector(*corner), Vector(*frame.z), Vector(*frame.x))
    cut = plane.common(shape) if shape.Solids else plane.section(shape)
    if cut.isNull() or not cut.Edges:
        raise ValueError("The plane misses the selected body. Adjust its offset.")
    out = Result()
    if cut.Faces:
        out.put("Section area", cut.Area, "mm²")
        out.put("Section centroid", tuple(cut.CenterOfMass), "mm")
        out.put("Regions", len(cut.Faces))
        out.mark(cut.CenterOfMass, "Section", AMBER)
    out.put("Boundary length", sum(e.Length for e in cut.Edges), "mm")
    out.put("Offset", offset, "mm")
    out.put("Plane normal", frame.z)
    out.trace(cut, AMBER)
    return out
