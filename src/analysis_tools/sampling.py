"""Shape diagnostics and labeled samples on trimmed curves and surfaces."""

from collections import Counter
from math import acos, asin, degrees, dist, isfinite

from FreeCAD import Vector
import Part

from .properties import single
from .results import Result, BLUE, TEAL, PINK, AMBER, VIOLET


def examine(pick):
    shape = pick.shape
    out = Result()
    valid = shape.isValid()
    out.put("BRep", "Valid" if valid else "Invalid")
    try:
        shape.check(True)
        out.put("Boolean checks", "Passed")
    except (ValueError, RuntimeError, Part.OCCError) as exc:
        out.put("Boolean checks", "Issues found")
        out.notes.append(str(exc)[:420])
    invalid = []
    boundary = 0
    nonmanifold = 0
    inconsistent = 0
    for i, e in enumerate(shape.Edges, 1):
        if not e.isValid():
            invalid.append(i)
            continue
        if not shape.Faces or e.Length <= 1e-8:
            continue
        faces = shape.ancestorsOfType(e, Part.Face)
        if len(faces) == 1 and not e.isSeam(faces[0]):
            boundary += 1
            out.trace(e, AMBER)
        elif len(faces) > 2:
            nonmanifold += 1
            out.trace(e, PINK)
        elif len(faces) == 2:
            orders = [next(x.Orientation for x in face.Edges if x.isSame(e)) for face in faces]
            if orders[0] == orders[1]:
                inconsistent += 1
                out.trace(e, PINK)
    out.put("Invalid edges", len(invalid))
    if invalid:
        out.notes.append("Invalid edges " + ", ".join(map(str, invalid[:20])))
    out.put("Invalid faces", sum(not f.isValid() for f in shape.Faces))
    out.put("Open shells", sum(not shell.isClosed() for shell in shape.Shells))
    out.put("Free boundary edges", boundary)
    out.put("Non-manifold edges", nonmanifold)
    out.put("Orientation mismatches", inconsistent)
    out.put("Reversed solids", sum(s.Volume < 0 for s in shape.Solids))
    if boundary:
        out.notes.append("Amber outlines mark free boundaries. These can be intentional on sheets.")
    return out


def parameters(edge, n):
    if edge.Length <= 1e-9:
        raise ValueError("Choose an edge with nonzero length.")
    for j in range(n):
        if j in (0, n - 1):
            yield edge.FirstParameter if j == 0 else edge.LastParameter
        else:
            yield edge.getParameterByLength(edge.Length * j / (n - 1))


def curve_comb(pick, n=31):
    edge = single(pick.shape, "Edge")
    samples = []
    for param in parameters(edge, n):
        p = edge.valueAt(param)
        k = edge.curvatureAt(param)
        if not isfinite(k):
            continue
        samples.append((p, k, edge.normalAt(param) if k > 1e-12 else Vector()))
    if not samples:
        raise ValueError("No regular curve samples.")
    out = Result()
    low = min(a[1] for a in samples)
    high = max(a[1] for a in samples)
    out.put("Minimum curvature", low, "1/mm")
    out.put("Maximum curvature", high, "1/mm")
    if high > 1e-12:
        out.put("Smallest radius", 1 / high, "mm")
    out.put("Length", edge.Length, "mm")
    scale = edge.Length * 0.15 / high if high > 1e-12 else 0
    tips = []
    for p, k, norm in samples:
        tip = p + norm * (k * scale)
        out.line([p, tip], BLUE)
        tips.append(tip)
    out.line(tips, TEAL)
    out.notes.append(
        f"Sampled at {len(samples)} positions along the edge. The comb height is scaled for display."
    )
    return out


def surface_points(face, n):
    a, b, c, d = face.ParameterRange
    for i in range(n):
        for j in range(n):
            u, v = a + (b - a) * (i + 0.5) / n, c + (d - c) * (j + 0.5) / n
            p = face.valueAt(u, v)
            if face.isInside(p, 1e-7, True):
                yield p, u, v


def principal(face, u, v):
    orientation = -1 if face.Orientation == "Reversed" else 1
    # The surface parameterization ignores face reversal. Use positive values
    # for a convex patch when viewed from its outward normal.
    return sorted(-orientation * x for x in face.curvatureAt(u, v))


def face_map(pick, n=11, pull=None):
    f = single(pick.shape, "Face")
    out = Result()
    counts = Counter()
    values = []
    for p, u, v in surface_points(f, n):
        if pull is None:
            k1, k2 = principal(f, u, v)
            values.extend([k1, k2])
            if k1 < -1e-9 and k2 > 1e-9:
                label, color = "Saddle", VIOLET
            elif k1 < -1e-9:
                label, color = "Concave", PINK
            elif k2 > 1e-9:
                label, color = "Convex", TEAL
            else:
                label, color = "Flat", BLUE
        else:
            v = f.normalAt(u, v)
            angle = degrees(asin(min(1, max(-1, v.dot(Vector(*pull))))))
            values.append(angle)
            if abs(angle) < 1e-6:
                label, color = "Neutral", BLUE
            elif angle < 0:
                label, color = "Negative", PINK
            else:
                label, color = "Positive", TEAL
        counts[label] += 1
        out.mark(p, "", color)
    if not values:
        raise ValueError("The sample grid missed the trimmed face. Increase the sample count.")
    if pull is None:
        out.put("Minimum curvature", min(values), "1/mm")
        out.put("Maximum curvature", max(values), "1/mm")
        out.notes.append(
            "Convex is teal, concave rose, saddle violet and flat blue. Signs use the oriented face normal."
        )
    else:
        out.put("Minimum draft", min(values), "°")
        out.put("Maximum draft", max(values), "°")
        out.put("Pull direction", pull)
        out.notes.append(
            "Draft is zero parallel to pull. Positive is teal, negative rose and neutral blue."
        )
    for key, total in sorted(counts.items()):
        out.put(key + " samples", total)
    out.notes.append(
        f"{sum(counts.values())} interior samples on the trimmed face. Extrema are sampled."
    )
    return out


def deviation(first, second, n=31):
    """Two directed point-to-curve distances. Sampling does not bound the continuous maximum."""
    a, b = single(first.shape, "Edge"), single(second.shape, "Edge")
    out = Result()
    samples = []
    for source, target, color in ((a, b, BLUE), (b, a, AMBER)):
        for param in parameters(source, n):
            p = source.valueAt(param)
            gap, pairs, _ = Part.Vertex(p).distToShape(target)
            q = pairs[0][1]
            samples.append((gap, p, q))
            out.line([p, q], color)
    peak, p, q = max(samples, key=lambda row: row[0])
    out.put("Sampled maximum", peak, "mm")
    out.put("Mean", sum(g for g, _, _ in samples) / len(samples), "mm")
    out.put("Point on source", tuple(p), "mm")
    out.put("Closest on target", tuple(q), "mm")
    out.mark(p, "Peak", PINK)
    out.line([p, q], PINK)
    out.notes.append(
        f"Nearest points from {n} locations on each edge in both directions. Peaks can fall between samples."
    )
    return out


def continuity(first, second, n=15):
    a, b = single(first.shape, "Face"), single(second.shape, "Face")

    def boundaries(f):
        return [e for e in f.Edges if e.Length > 1e-8 and not e.isSeam(f)]

    ea, eb = boundaries(a), boundaries(b)
    if not ea or not eb:
        raise ValueError("Both faces need a boundary edge.")
    if len(ea) * len(eb) > 3000:
        raise ValueError("Choose faces with fewer boundary segments.")

    def samples(e, count):
        return [e.valueAt(t) for t in parameters(e, count)]

    def best(first, second):
        options = []
        for i, x in enumerate(first):
            for j, y in enumerate(second):
                for reverse in (False, True):
                    gap = max(
                        dist(tuple(p), tuple(q)) for p, q in zip(x, reversed(y) if reverse else y)
                    )
                    options.append((gap, i, j, reverse))
        options.sort()
        if (
            len(options) > 1
            and abs(options[1][0] - options[0][0]) < 1e-8
            and options[1][1:3] != options[0][1:3]
        ):
            raise ValueError(
                "Multiple boundary pairs are equally close. Select an unambiguous pair of faces."
            )
        return options[0][1:]

    i, j, reverse = best([samples(e, 5) for e in ea], [samples(e, 5) for e in eb])
    left, right = samples(ea[i], n), samples(eb[j], n)
    if reverse:
        right.reverse()
    gaps = []
    angles = []
    jumps = []
    for p, q in zip(left, right):
        u1, v1 = a.Surface.parameter(p)
        u2, v2 = b.Surface.parameter(q)
        x = a.normalAt(u1, v1)
        y = b.normalAt(u2, v2)
        gaps.append((p - q).Length)
        angles.append(degrees(acos(max(-1, min(1, x.dot(y))))))
        ca, cb = principal(a, u1, v1), principal(b, u2, v2)
        jumps.append(max(abs(x - y) for x, y in zip(ca, cb)))
    out = Result()
    out.put("Maximum seam gap", max(gaps), "mm")
    out.put("Maximum normal angle", max(angles), "°")
    out.put("Principal curvature jump", max(jumps), "1/mm")
    out.line(left, TEAL)
    out.line(right, AMBER)
    out.notes.append(
        f"Closest corresponding whole boundary edges at {n} equal arc-length samples. These values do not certify continuous G2 continuity."
    )
    return out
