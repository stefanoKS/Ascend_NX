"""Build a connected mixed path while retaining each selected source witness."""

import Part

from core.geometry_datums import edge_by_token
from modeling.curves import chain, wire, endpoint
from modeling.sections import TOL

JOIN = ("Keep segments", "Single spline", "Cubic", "Quintic")


def _picks(data, shapes):
    refs = data.get("sections")
    if not isinstance(refs, (tuple, list)) or not refs:
        raise ValueError("Select one or more curves or edges")
    keys = data.get("section_keys", [""] * len(refs))
    if (
        not isinstance(keys, (tuple, list))
        or len(keys) != len(refs)
        or not all(isinstance(k, str) for k in keys)
    ):
        raise ValueError("Select one support witness per row")
    if len(set(zip(refs, keys))) != len(refs):
        raise ValueError("A curve or edge cannot occur twice in the same path")
    flips = data.get("reversed_rows", [])
    if (
        not isinstance(flips, (tuple, list))
        or any(type(i) is not int or not 1 <= i <= len(refs) for i in flips)
        or len(set(flips)) != len(flips)
    ):
        raise ValueError("Choose distinct segment rows to reverse")
    paths = []
    for i, (uid, key) in enumerate(zip(refs, keys), 1):
        s = shapes.get(uid)
        if s is None:
            raise ValueError(f"Segment {i} needs an existing curve or edge")
        if key:
            try:
                s = edge_by_token(s, key, oriented=True)
            except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                raise ValueError(f"Segment {i} has a missing or ambiguous edge") from exc
        p = wire(s, f"Segment {i}")
        if p.isClosed() and len(refs) > 1:
            raise ValueError(f"Segment {i} is closed. Select a single edge or trim it first")
        if i in flips:
            p.reverse()
        paths.append(p)
    return paths


def _ends(path):
    edges = path.OrderedEdges
    return endpoint(edges[0])[0], endpoint(edges[-1], True)[0]


def _orient(paths, limit):
    # Preserve the user's ordering. Keep every feasible orientation until a
    # following segment resolves it. Multiple surviving solutions are ambiguous.
    ends = list(map(_ends, paths))
    options = [(0,), (1,)]
    for i in range(1, len(paths)):
        nxt = []
        for flip in (0, 1):
            valid = [
                o + (flip,)
                for o in options
                if (ends[i][flip] - ends[i - 1][1 - o[-1]]).Length <= limit
            ]
            nxt.extend(valid[:2])
        if not nxt:
            raise ValueError(
                f"Segment {i + 1} cannot connect to segment {i}. Reorder or change gap limits"
            )
        options = nxt
    if len(options) != 1:
        raise ValueError("Multiple directions are possible. Use manual row reversals")
    for path, flip in zip(paths, options[0]):
        if flip:
            path.reverse()


def _join(path, method):
    if method == "Keep segments":
        return path
    degree = {"Cubic": 3, "Quintic": 5}.get(method)
    result = None
    for i, e in enumerate(path.OrderedEdges, 1):
        support = e.toNurbs().Edges[0]
        c = support.Curve
        c.segment(*support.ParameterRange)
        if e.Orientation == "Reversed":
            c.reverse()
        if degree is not None:
            if c.Degree > degree:
                raise ValueError(f"Edge {i} needs degree {c.Degree}. Choose Single spline")
            c.increaseDegree(degree)
        if result is None:
            result = c
        elif not result.join(c):
            raise ValueError(f"Edge {i} cannot be joined exactly. Keep segments")
    s = result.toShape()
    if degree is not None and result.Degree != degree:
        raise ValueError("Choose Single spline for this combination of degrees")
    # A wire's aggregate property uses a different integration tolerance in
    # OCCT. Compare the trimmed curves directly, especially after STEP import.
    length = sum(e.Length for e in path.OrderedEdges)
    if abs(s.Length - length) > max(1e-6, 1e-6 * length):
        raise ValueError("Joined spline changed the total length. Keep segments")
    for e in path.OrderedEdges:
        for p in e.discretize(Number=7):
            if Part.Vertex(p).distToShape(s)[0] > 1e-6:
                raise ValueError("Joined spline missed a source point. Keep segments")
    return s


def build(v, shapes):
    paths = _picks(v.raw, shapes)
    method = v.raw.get("join_option", JOIN[0])
    if method not in JOIN:
        raise ValueError("Choose an available join option")
    bridge = v.flag("bridge_gaps")
    limit = v.positive("tolerance") if bridge else TOL
    if v.flag("auto_orient") and len(paths) > 1:
        if v.raw.get("reversed_rows"):
            raise ValueError("Use automatic direction or individual reversals")
        _orient(paths, limit)
    ordered = []

    def gap(a, b, label):
        length = (a - b).Length
        if length > limit:
            raise ValueError(f"{label} has a {length:.6g} mm gap. Check order and direction")
        if length > TOL:
            ordered.append(Part.makeLine(a, b))

    for i, path in enumerate(paths, 1):
        if ordered:
            gap(_ends(ordered[-1])[1], _ends(path)[0], f"Segment {i}")
        ordered.append(path)
    if v.flag("close_path"):
        gap(_ends(paths[-1])[1], _ends(paths[0])[0], "Closing segment")
    joined = chain(ordered)
    if v.flag("close_path") and not joined.isClosed():
        raise ValueError("The final connection is open. Use a smaller tolerance")
    if v.flag("reverse"):
        joined.reverse()
    return _join(joined, method)
