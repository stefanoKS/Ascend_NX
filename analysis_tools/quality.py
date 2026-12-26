"""Read-only seam checks and sampled inward-normal wall distances."""

from math import acos, degrees, sqrt

import Part

from .results import Result, TEAL, PINK, AMBER
from .sampling import surface_points, parameters


def reflection_lines(pick, n, bands, rotation):
    shape = pick.shape
    if not shape.Faces:
        raise ValueError("Choose a sheet, solid or face to inspect reflections.")
    out = Result()
    out.reflection = (pick.uid, bands, rotation)
    angles = []
    breaks = 0
    for edge in shape.Edges:
        pair = shape.ancestorsOfType(edge, Part.Face)
        if len(pair) != 2 or edge.Length < 1e-7:
            continue
        values = []
        for t in list(parameters(edge, n + 2))[1:-1]:
            p = edge.valueAt(t)
            try:
                left, right = (f.normalAt(*f.Surface.parameter(p)) for f in pair)
            except (ValueError, RuntimeError, Part.OCCError):
                continue
            values.append(degrees(acos(min(1, abs(left.dot(right))))))
        if values:
            peak = max(values)
            angles.append(peak)
            if peak > 0.1:
                breaks += 1
                out.trace(edge, PINK)
    out.put("Inspected faces", len(shape.Faces))
    out.put("Shared boundaries", len(angles))
    out.put("Above 0.1°", breaks)
    if angles:
        out.put("Peak tangent-plane angle", max(angles), "°")
    out.notes.append(
        f"Pink marks tangent-plane breaks above 0.1° at {n} interior samples per shared edge. Open edges are skipped."
    )
    out.notes.append(
        "The moving stripes use display normals. Inspect continuity for numerical G1 and G2 comparisons."
    )
    return out


def _exit_test(solid, faces, eps, reach):
    """Precompute planar hits for frequent prismatic checks. Preserve trim loops."""
    if all(isinstance(f.Surface, Part.Plane) for f in faces):
        planes = [(f, f.CenterOfMass, f.normalAt(0, 0)) for f in faces]

        def exit_distance(p, direction):
            hits = []
            for face, origin, normal in planes:
                slope = direction.dot(normal)
                if slope <= 1e-10:
                    continue
                distance = (origin - p).dot(normal) / slope
                if distance > eps and face.isInside(p + direction * distance, eps, True):
                    hits.append(distance)
            return sorted(hits)
    else:

        def exit_distance(p, direction):
            line = Part.makeLine(p + direction * eps, p + direction * reach)
            section = solid.section(line)
            return sorted((vertex.Point - p).dot(direction) for vertex in section.Vertexes)

    return exit_distance


def wall_thickness(pick, n, threshold, start_face=None):
    if len(pick.shape.Solids) != 1 or not pick.shape.Solids[0].isClosed():
        raise ValueError("Choose a single closed solid for a wall thickness map.")
    if threshold <= 0:
        raise ValueError("Enter a positive thin-wall threshold.")
    solid = pick.shape.Solids[0]
    faces = solid.Faces
    if solid.Volume <= 0 or not solid.isValid():
        raise ValueError("Select a valid solid with outward face normals.")
    # Keep a bounded interactive sample budget even on highly detailed parts.
    if start_face is not None:
        if not 1 <= start_face <= len(pick.shape.Faces):
            raise ValueError("Select a face on the chosen solid.")
        selected = pick.shape.Faces[start_face - 1]
        if not any(selected.isSame(f) for f in faces):
            raise ValueError("Choose a face belonging to a closed solid.")
        samples = [(start_face, selected)]
    else:
        samples = list(enumerate(faces, 1))
        if len(samples) > 576:
            samples = [samples[i * len(samples) // 576] for i in range(576)]
    count = min(n, max(2, int(sqrt(2304 / len(samples)))))
    reach = solid.BoundBox.DiagonalLength * 1.1
    eps = max(1e-6, solid.getTolerance(1) * 2)
    exits = _exit_test(solid, faces, eps, reach)
    distances = []
    missed = 0
    for index, face in samples:
        for p, u, v in surface_points(face, count):
            try:
                inward = -face.normalAt(u, v)
                start = p + inward * eps
                if not solid.isInside(start, eps / 4, False):
                    missed += 1
                    continue
                # Tangential contacts are skipped. A real exit crosses from
                # material to empty space on the inward ray.
                for depth in exits(p, inward):
                    if depth > eps and not solid.isInside(
                        p + inward * (depth + eps), eps / 4, False
                    ):
                        distances.append((depth, index, p, p + inward * depth))
                        break
                else:
                    missed += 1
            except (ValueError, RuntimeError, Part.OCCError):
                missed += 1
    if not distances:
        raise ValueError("No interior normal rays reached an exit. Check trims or sampling.")
    out = Result()
    minimum, index, begin, end = min(distances, key=lambda x: x[0])
    out.put("Sampled minimum", minimum, "mm")
    out.put("Start face", f"Face{index}")
    out.put("From", tuple(begin), "mm")
    out.put("To", tuple(end), "mm")
    out.put("Threshold", threshold, "mm")
    out.put("Faces sampled", f"{len(samples)} of {len(faces)}")
    out.put("Below threshold", sum(d < threshold - 1e-7 for d, *_ in distances))
    out.put("Valid samples", len(distances))
    out.put("Skipped rays", missed)
    for depth, _, point, _ in distances:
        if depth < threshold - 1e-7:
            out.mark(point, "", PINK)
        elif depth < 1.2 * threshold:
            out.mark(point, "", AMBER)
        else:
            out.mark(point, "", TEAL)
    out.line([begin, end], PINK)
    out.mark(end, "Exit", PINK)
    out.mark(begin, "Min", PINK)
    out.notes.append(
        f"{count} × {count} UV grid per face, clipped to its trims. Inward normals stop at the first material exit. Thin areas between samples can be missed."
    )
    if len(samples) < len(faces) and start_face is None:
        out.notes.append(
            "Faces were subsampled for this display. Pick an individual face to examine its wall."
        )
    out.notes.append(
        "Pink is below threshold. Amber is within 20% above it. Teal is thicker. Markers include back faces."
    )
    return out
