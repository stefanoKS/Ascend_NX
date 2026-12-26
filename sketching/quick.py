"""Trim or extend selected analytic sketch spans in the local plane, in mm."""

from dataclasses import dataclass
from math import atan2, cos, dist, sin, tau
import re

import Part
from FreeCAD import Vector

from modeling.sections import Inputs, TOL, _edges
from .extras import cut_corners, members
from .geometry import vertices
from .modify import in_part, local_element


@dataclass
class Edit:
    pieces: list
    highlight: list


def boundaries(solved, q):
    """Resolve construction geometry and dependent copies as finite cutters."""
    result = []
    elements = cut_corners(solved, q)
    for index, item in enumerate(elements):
        edges = []
        if item["type"] != "corner":
            for member in members(elements, index, q):
                edges.extend(_edges(member["type"], Inputs(member, q)))
        result.append(edges)
    return result


def _protect(args, index, kept, split):
    number = str(index+1)
    for item in args["elements"]:
        if item["type"] in ("pattern", "corner") and index+1 in (
            item["seed"], item["options"].get("boundary")
        ):
            raise ValueError("Edit the linked corner or pattern before changing its seed.")
    for record in args["relations"] + args["dimensions"]:
        refs = [k for k in record["refs"] if k.partition(".")[0] == number]
        if not refs:
            continue
        if all(r.partition(".")[2] in kept for r in refs):
            continue
        if not split and record["type"] in ("horizontal", "vertical", "parallel",
                                             "perpendicular", "angle", "radius", "diameter"):
            continue
        raise ValueError("Release the affected relation or dimension before changing this span.")


def _side(v, pick):
    chain = list(vertices(v))
    if v.get("closed", True):
        chain.append(chain[0])
    candidates = []
    for i, (a, b) in enumerate(zip(chain, chain[1:])):
        dx, dy = b[0]-a[0], b[1]-a[1]
        s = ((pick[0]-a[0])*dx+(pick[1]-a[1])*dy)/(dx*dx+dy*dy)
        t = max(0., min(s,1.))
        candidates.append((dist(pick, (a[0]+t*dx, a[1]+t*dy)),i))
    candidates.sort()
    if len(candidates)>1 and candidates[1][0]-candidates[0][0] < TOL:
        raise ValueError("Pick inside one side, away from a corner.")
    i = candidates[0][1]
    a, b = chain[i:i+2]
    return dict(type="line",x=a[0],y=a[1],x2=b[0],y2=b[1]), chain, i


def _intersections(guide, edges, station, extend_bound):
    locations = []
    for edge in edges:
        if (extend_bound and edge.ShapeType == "Edge" and
                isinstance(edge.Curve, (Part.Line, Part.LineSegment, Part.Circle))):
            hits = guide.Curve.intersectCC(edge.Curve)
            locations.extend(station((p.X,p.Y)) for p in hits)
            continue
        hit = guide.section(edge)
        if hit.Edges and guide.common(edge).Length > TOL:
            raise ValueError("Overlapping boundaries. Choose a different curve.")
        locations.extend(station(vertex.Point) for vertex in hit.Vertexes)
    cuts = []
    for s in sorted(locations):
        if not cuts or s-cuts[-1] > TOL:
            cuts.append(s)
    return cuts


def edit(args, solved, q, index, pick, extend, cutters, selected=(), extend_bound=False, cache=None):
    original = args["elements"][index]
    kind = original["type"]
    composite = kind in ("rectangle", "polygon", "polyline")
    if "link" in original or (not composite and kind not in ("line", "circle", "arc")):
        raise ValueError("Pick a line, arc, circle or straight-sided profile.")
    if index in selected:
        raise ValueError("Choose a target outside the selected boundaries.")
    if any(isinstance(text, str) and ("=" in text or
            set(re.findall(r"\b[^\W\d]\w*\b", text)) & q.values.keys())
            for key, text in original.items() if key != "type"):
        raise ValueError("Release the element's expressions before changing its shape.")
    all_edges = [e for j, edges in enumerate(cutters)
                 if j != index and (not selected or j in selected) for e in edges]
    if not all_edges and not composite:
        raise ValueError("Add a boundary crossing the selected curve.")
    v = local_element(solved[index], q)
    if composite:
        _protect(args, index, set(), True)
        v, chain, side = _side(v, pick)
        kind = "line"
        if extend and chain[0] == chain[-1]:
            raise ValueError("A closed profile has no end to extend.")
    center = v["x"], v["y"]
    line = kind == "line"
    circle = kind == "circle"
    if line:
        end = v["x2"], v["y2"]
        length = dist(center, end)
        dx, dy = (end[0]-center[0])/length, (end[1]-center[1])/length

        def at(s):
            return center[0]+dx*s, center[1]+dy*s

        def station(p):
            return (p[0]-center[0])*dx + (p[1]-center[1])*dy

        reach = length + 1
        if extend:
            for edge in all_edges:
                box = edge.BoundBox
                reach = max(reach, dist(center, (box.XMin,box.YMin)) + box.DiagonalLength + 1)
        guide = Part.makeLine(Vector(*at(-reach)), Vector(*at(reach)))
    else:
        if circle and extend:
            raise ValueError("A circle has no open end to extend.")
        radius = v["diameter"]/2 if circle else v["radius"]
        start = v.get("start", 0)
        sweep = v.get("end", tau)-start
        sign = 1 if sweep > 0 else -1
        length = abs(sweep) * radius
        period = tau * radius

        def at(s):
            angle = start + sign*s/radius
            return center[0]+radius*cos(angle), center[1]+radius*sin(angle)

        def station(p):
            angle = atan2(p[1]-center[1], p[0]-center[0])
            s = ((angle-start)*sign % tau) * radius
            return 0. if abs(s-period) < TOL else s

        guide = Part.makeCircle(radius, Vector(*center))

    # The controller discards the cache whenever the solved sketch changes.
    key = (index, side if composite else None, extend, extend_bound, frozenset(selected))
    if cache is None:
        cache = {}
    if key not in cache:
        cache[key] = _intersections(guide, all_edges, station, extend_bound)
    cuts = cache[key]
    cursor = station(pick)
    if not line and not circle and cursor > length and period-cursor < cursor-length:
        cursor -= period
    if circle:
        if len(cuts) < 2:
            raise ValueError("A circle needs two distinct intersections.")
        left = max((s for s in cuts if s < cursor), default=cuts[-1]-period)
        right = min((s for s in cuts if s >= cursor), default=cuts[0]+period)
        spans = [(right, left+period)]
    elif extend:
        if abs(cursor-length/2) < TOL:
            raise ValueError("Pick closer to the end to extend.")
        near_start = cursor < length/2
        if composite and ((near_start and side != 0) or (not near_start and side != len(chain)-2)):
            raise ValueError("Choose the open end of the path.")
        if any(abs(s-(0 if near_start else length)) < TOL for s in cuts):
            raise ValueError("The selected end already meets a boundary.")
        if not line:
            cuts = [s-period if near_start else s for s in cuts if s > length+TOL]
        candidates = [s for s in cuts if s < -TOL] if near_start else [s for s in cuts if s > length+TOL]
        if not candidates:
            raise ValueError("No boundary beyond the selected end.")
        left, right = (max(candidates), 0.) if near_start else (length, min(candidates))
        spans = [(left, length)] if near_start else [(0., right)]
    else:
        cuts = [s for s in cuts if TOL < s < length-TOL]
        if not cuts and not composite:
            raise ValueError("No internal intersection. Use Delete to remove the entire curve.")
        left = max((s for s in cuts if s < cursor), default=0.)
        right = min((s for s in cuts if s >= cursor), default=length)
        spans = [(a,b) for a,b in ((0.,left),(right,length)) if b-a > TOL]
    if not extend and any(abs(cursor-s) < TOL for s in cuts):
        raise ValueError("Pick inside a span, away from the intersection.")
    count = 1 if line else 64
    highlight = [at(left+(right-left)*i/count) for i in range(count+1)]
    construction = original.get("construction",False)
    if composite:
        if extend:
            chain[0 if near_start else -1] = at(left if near_start else right)
            paths = [chain]
        else:
            first, last = chain[:side+1], chain[side+1:]
            if left > TOL:
                first.append(at(left))
            if length-right > TOL:
                last.insert(0, at(right))
            paths = [last+first[1:]] if chain[0] == chain[-1] else [first,last]
        pieces = [in_part(dict(type="polyline", points=pts, closed=False), q, construction)
                  for pts in paths if len(pts)>1]
        if not pieces:
            raise ValueError("Use Delete to remove the entire path.")
        return Edit(pieces, highlight)
    kept = {"center"} if not line else set()
    if spans[0][0] == 0:
        kept.add("start")
    if spans[0][1] == length:
        kept.add("end")
    _protect(args, index, kept, len(spans)>1)
    pieces = []
    for a, b in spans:
        if line:
            x, y = at(a)
            x2, y2 = at(b)
            piece = dict(type="line", x=x, y=y, x2=x2, y2=y2)
        else:
            piece = dict(type="arc", x=center[0], y=center[1], radius=radius,
                         start=start+sign*a/radius, end=start+sign*b/radius)
        pieces.append(in_part(piece, q, construction))
    return Edit(pieces, highlight)
