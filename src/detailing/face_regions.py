"""Pick one cell of an exact face without splitting the parent body in history."""

from math import isfinite

from FreeCAD import Vector
import Part

from core.geometry_datums import face_by_token
from modeling.sections import TOL


def support(shape,tokens):
    if not isinstance(tokens,(list,tuple)) or len(tokens)!=1:
        raise ValueError("Select one supporting face")
    return face_by_token(shape,tokens[0])


def _geometry(face,owners,shapes):
    if not owners or len(set(owners))!=len(owners) or len(owners)>128:
        raise ValueError("Select the curves that bound the area")
    edges = []
    for fid in owners:
        source = shapes.get(fid)
        if source is None or source.Faces or not source.Edges:
            raise ValueError("Choose a sketch or curves lying on the selected face")
        for edge in source.Edges:
            lo,hi = edge.ParameterRange
            for p in (edge.valueAt(lo+(hi-lo)*i/8) for i in range(9)):
                uv = face.Surface.parameter(p)
                if (face.valueAt(*uv)-p).Length>5*TOL:
                    raise ValueError("Boundary curves must lie on the face surface. Project them first.")
            edges.append(edge)
    _,groups = face.generalFuse(edges)
    cells = [s for s in groups[0] if s.ShapeType=="Face"]
    if len(cells)<2 or abs(sum(c.Area for c in cells)-face.Area)>max(TOL,TOL*face.Area):
        raise ValueError("Curves must enclose an area or cross the face from one edge to another")
    return cells,groups[1:]


def select_region(target,raw,q,shapes):
    face = support(target,raw.get("face"))
    values = raw.get("region_point")
    if not isinstance(values,(list,tuple)) or len(values)!=3 or any(v=="" for v in values):
        raise ValueError("Pick inside the area bounded by the curves")
    pt = Vector(*(q.read(v,"length") for v in values))
    uv = face.Surface.parameter(pt)
    p = face.valueAt(*uv)
    if not all(isfinite(t) for t in p) or not face.isInside(p,TOL,True):
        raise ValueError("The region point is outside the selected face")
    cells,groups = _geometry(face,raw.get("tools",[]),shapes)
    matched = [s for s in cells if s.isInside(p,TOL,True)]
    if len(matched)!=1:
        raise ValueError("Pick away from the boundary between regions")
    cell, = matched
    if any(e.distToShape(Part.Vertex(p))[0]<=TOL for e in cell.Edges):
        raise ValueError("Choose a point strictly inside the region")
    # A point may survive a curve move while landing on its other side. Compare
    # the incidence and direction of every cutter instead of using a face index.
    signature = [sorted(e.Orientation==cut.Orientation for e in cell.Edges
                        for cut in group if cut.ShapeType=="Edge" and e.isSame(cut))
                 for group in groups]
    if "boundary_sides" in raw and signature!=raw["boundary_sides"]:
        raise ValueError("The boundary moved past the selection. Pick the intended region again.")
    if not cell.isValid() or cell.Area<=TOL*TOL:
        raise ValueError("The selected region is not a valid sheet")
    cell.check(True)
    return cell,signature
