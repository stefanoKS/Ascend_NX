"""Tangent blends in a developable chart and derived centerlines on analytic faces."""
from math import acos, pi, sin, tan

import Part
from FreeCAD import Base,Vector
import numpy as np

from core.geometry_datums import face_by_token
from modeling.sections import TOL
from .surface import checked_face_curve, near_period


def _segment(face,curve,scale,at):
    if len(curve.Edges)!=1 or curve.Faces:
        raise ValueError("Select a single straight segment in the developed face for each side")
    pts=[]
    for p in curve.Edges[0].discretize(Number=13):
        if not face.isInside(p,5e-6,True):
            raise ValueError("Both curves must lie on the selected face")
        uv=near_period(face.Surface.parameter(p),pts[-1] if pts else at,face.Surface)
        pts.append(uv)
    line=np.asarray(pts)*scale
    delta=line[-1]-line[0]
    length=np.linalg.norm(delta)
    if length<TOL:
        raise ValueError("Choose segments with distinct ends")
    offsets=line-line[0]
    along=offsets@(delta/length)
    if np.max(np.linalg.norm(offsets-np.outer(along,delta/length),axis=1))>1e-5 or np.min(np.diff(along))<=0:
        raise ValueError("Both sides must be straight in the developed sheet")
    return line[0],delta/length,length


def blend(face,v,shapes):
    surface=face.Surface
    if not isinstance(surface,(Part.Cylinder,Part.Plane)):
        raise ValueError("Choose a plane or cylinder for a constant developed radius")
    scale=np.array((surface.Radius if isinstance(surface,Part.Cylinder) else 1,1))
    radius=v.positive("radius")
    first,second=(shapes[v.raw[k]] for k in ("source","second"))
    a,u,size_a=_segment(face,first,scale,None)
    b,w,size_b=_segment(face,second,scale,tuple((a+u*size_a)/scale))
    m=np.column_stack((u,-w))
    if abs(np.linalg.det(m))<1e-7:
        raise ValueError("Parallel segments do not define a unique corner")
    ta,tb=np.linalg.solve(m,b-a)
    cross=a+ta*u
    def side(t,d,size,reverse):
        if t < -1e-6 or t>size+1e-6:
            raise ValueError("Extend the curves until they meet on the face")
        if (t>=size*.5)!=reverse:
            return -d,t
        return d,size-t
    u,la=side(ta,u,size_a,v.flag("reverse"))
    w,lb=side(tb,w,size_b,v.flag("reverse_second"))
    angle=acos(np.clip(u@w,-1.,1.))
    run=radius/tan(angle*.5)
    if run>=min(la,lb)-TOL:
        raise ValueError("Reduce the radius or reverse the retained side")
    start,end=cross+u*run,cross+w*run
    def vector(p):
        return Base.Vector2d(*map(float,p/scale))
    # A circular arc in the developed plane is a rational quadratic. Inverse
    # scaling in U preserves its weights for an isometric wrap on a cylinder.
    geom=Part.Geom2d.BSplineCurve2d()
    geom.buildFromPolesMultsKnots([vector(x) for x in (start,cross,end)],[3,3],[0.,1.],False,2,[1.,sin(angle/2),1.])
    arc=checked_face_curve(geom.toShape(face),face)
    if not v.flag("trim_curve"):
        return arc
    def span(p,q):
        return checked_face_curve(Part.Geom2d.Line2dSegment(vector(p),vector(q)).toShape(face),face)
    result=Part.Wire([span(cross+u*la,start),arc,span(end,cross+w*lb)])
    if not result.isValid():
        raise ValueError("Could not join the trimmed curves to the blend")
    return result


def axis_endpoints(face):
    surf=face.Surface
    if not isinstance(surf,(Part.Cylinder,Part.Cone,Part.Toroid,Part.Sphere)):
        raise ValueError("Choose a cylindrical, conical, spherical or toroidal surface")
    direction=surf.Axis
    a,b,c,d=face.ParameterRange
    values=[(face.valueAt(a,c+(d-c)*k/64)-surf.Center).dot(direction) for k in range(65)]
    # Include torus extrema even if they lie between the regular stations.
    if isinstance(surf,Part.Toroid):
        for k in range(-12,13):
            t=(k+.5)*pi
            if c<t<d:
                values.append((face.valueAt(a,t)-surf.Center).dot(direction))
    if max(values)-min(values)<TOL:
        raise ValueError("The section has no axial extent")
    return [surf.Center+direction*t for t in (min(values),max(values))]


def theoretical_corner(body,face):
    if not isinstance(face.Surface,Part.Cylinder):
        raise ValueError("Select a circular blend between two planar supports")
    supports=[]
    for f in body.Faces:
        if not isinstance(f.Surface,Part.Plane):
            continue
        if any(edge.isSame(other) and isinstance(edge.Curve,Part.Line) for edge in face.Edges for other in f.Edges):
            supports.append(f)
    if len(supports)!=2:
        raise ValueError("Select a single blend adjoining exactly two supporting planes")
    p,q=axis_endpoints(face)
    n=[f.normalAt(0,0) for f in supports]
    m=np.asarray([tuple(x) for x in (*n,face.Surface.Axis)])
    if abs(np.linalg.det(m))<1e-9:
        raise ValueError("Supports need a unique line of intersection")
    radius=face.Surface.Radius
    vals=[v.dot(f.CenterOfMass-p) for v,f in zip(n,supports)]
    if any(abs(abs(k)-radius)>1e-5 for k in vals):
        raise ValueError("The identified supports are not tangent to this blend")
    shift=Vector(*np.linalg.solve(m,[*vals,0]))
    return Part.makeLine(p+shift,q+shift)


def virtual(body,face,kind):
    if kind=="Rotation axis":
        return Part.makeLine(*axis_endpoints(face))
    if kind=="Virtual intersection":
        return theoretical_corner(body,face)
    if isinstance(face.Surface,Part.Cylinder):
        return Part.makeLine(*axis_endpoints(face))
    if not isinstance(face.Surface,Part.Toroid):
        raise ValueError("Select a cylindrical or toroidal blend")
    a,b,_,_=face.ParameterRange
    def center(t):
        return (face.valueAt(t,0)+face.valueAt(t,pi))*.5
    if b-a>2*pi-1e-7:
        return Part.makeCircle(face.Surface.MajorRadius,face.Surface.Center,face.Surface.Axis)
    return Part.Arc(center(a),center((a+b)/2),center(b)).toShape()


def derive(op,v,shapes,frames):
    body=shapes[v.raw["target"]]
    face=face_by_token(body,v.raw["face"])
    if op=="surface_fillet_curve":
        return blend(face,v,shapes)
    if op=="virtual_curve":
        return virtual(body,face,v.raw["virtual_type"])
    from .isocline import contours
    return contours(face,v,frames[v.raw["axis"]])
