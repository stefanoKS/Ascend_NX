"""Outer radial profile of a solid relative to a rotation axis."""

from math import pi
from FreeCAD import Vector
import Part

from modeling.sections import TOL


def _axial_levels(shape,origin,z):
    heights=[(v.Point-origin).dot(z) for v in shape.Vertexes]
    # Include extrema on the finite face of a coaxial sphere, and periodic
    # boundaries used by imported revolutions with no vertex at a pole.
    for face in shape.Faces:
        s=face.Surface
        if isinstance(s,Part.Sphere):
            for side in (-1,1):
                p=s.Center+z*(side*s.Radius)
                if face.isInside(p,1.e-6,True):
                    heights.append((p-origin).dot(z))
    ordered=[]
    for h in sorted(heights):
        if not ordered or abs(ordered[-1]-h)>TOL:
            ordered.append(h)
    return ordered


def _axis_profile(shape,origin,z,radial):
    """Take an exact meridian when the entire body is coaxial turn geometry."""
    for f in shape.Faces:
        s=f.Surface
        if isinstance(s,Part.Plane):
            if abs(f.normalAt(0,0).dot(z))<1-1.e-9:
                return None
        elif not isinstance(s,(Part.Cylinder,Part.Cone,Part.Sphere,Part.Toroid)):
            return None
        elif (s.Center-origin).cross(z).Length>1.e-6 or (
            not isinstance(s,Part.Sphere) and abs(s.Axis.dot(z))<1-1.e-9
        ):
            return None
        elif f.ParameterRange[1]-f.ParameterRange[0]<2*pi-1.e-7:
            return None
    # Remove the interior walls by choosing face intervals whose normal
    # points radially outward. An undercut with multiple radial maxima is
    # handled by the multi-station method.
    pieces=[]
    for f in shape.Faces:
        s=f.Surface
        if isinstance(s,Part.Plane):
            continue
        a,b,c,d=f.ParameterRange
        u,t=(a+b)*.5,(c+d)*.5
        if f.normalAt(u,t).dot((f.valueAt(u,t)-origin)-z*((f.valueAt(u,t)-origin).dot(z)))<=0:
            continue
        if isinstance(s,Part.Toroid):
            return None
        def center(t):
            v=f.valueAt(u,t)-origin
            return v.dot(z),v.cross(z).Length
        h,r=center(c)
        k,w=center(d)
        if h>k:
            h,r,k,w=k,w,h,r
        if k-h<=TOL:
            continue
        p=origin+z*h+radial*r
        q=origin+z*k+radial*w
        if isinstance(s,Part.Sphere):
            m,radius=center(t)
            section=Part.Arc(p,origin+z*m+radial*radius,q).toShape()
        else:
            section=Part.makeLine(p,q)
        pieces.append((h,k,p,q,section))
    if not pieces:
        return None
    result=[]
    last=None
    for h,k,p,q,e in sorted(pieces,key=lambda row:row[0]):
        if last is not None:
            if abs(last[0]-h)>1.e-6:
                return None
            if (p-last[1]).Length>TOL:
                result.append(Part.makeLine(last[1],p))
        result.append(e)
        last=(k,q)
    return Part.Wire(result)


def sampled(body,origin,z,radial,tolerance,resolution):
    """Adaptive axial sections. Only regions between detected height breaks are interpolated."""
    levels=_axial_levels(body,origin,z)
    if len(levels)<2 or len(levels)>90:
        raise ValueError("Choose a body with 2 to 90 distinct axial stations")
    extent=body.BoundBox.DiagonalLength
    height=levels[-1]-levels[0]
    calls=0
    def radius(h):
        nonlocal calls
        calls+=1
        if calls>1200:
            raise ValueError("Section budget exceeded. Increase the tolerance or simplify the solid")
        center=body.BoundBox.Center
        normal_origin=center+z*(h-(center-origin).dot(z))
        surface=Part.Plane(normal_origin,z)
        cut=body.section(surface.toShape(-extent,extent,-extent,extent))
        if not cut.Edges:
            raise ValueError("Section missed the body. Check for radial overhangs or separate solids")
        def size(edge):
            if isinstance(edge.Curve,Part.Line):
                return max((p.Point-origin).cross(z).Length for p in edge.Vertexes)
            if isinstance(edge.Curve,Part.Circle) and edge.isClosed():
                return (edge.Curve.Center-origin).cross(z).Length+edge.Curve.Radius
            pts=edge.discretize(Deflection=tolerance*.25)
            return max((p-origin).cross(z).Length for p in pts)
        return max(size(e) for e in cut.Edges)
    result=[]
    def add(h,r):
        p=origin+z*h+radial*r
        if not result or (result[-1]-p).Length>1.e-6:
            result.append(p)
    def refine(h,k,r,w,depth):
        m=(h+k)/2
        x=radius(m)
        if abs(x-(r+w)/2)<=tolerance*.75:
            add(k,w)
        elif depth<11:
            refine(h,m,r,x,depth+1)
            refine(m,k,x,w,depth+1)
        else:
            raise ValueError("Abrupt profile change. Choose an axis with a continuous outer outline")
    eps=max(2.e-6,min(tolerance*.02,height*1.e-6))
    for a,b in zip(levels,levels[1:]):
        if b-a<8*eps:
            raise ValueError("Axial details are too small at the selected tolerance")
        steps=max(1,round(resolution*(b-a)/height))
        h,r=a,radius(a+eps)
        add(h,r)
        for i in range(1,steps+1):
            k=a+(b-a)*i/steps
            w=radius(k if i!=steps else b-eps)
            refine(h,k,r,w,0)
            h,r=k,w
    return Part.makePolygon(result)


def revolve_outline(v,frames,shapes):
    body=shapes[v.raw["target"]]
    if len(body.Solids)!=1:
        raise ValueError("Select one solid")
    frame=frames[v.raw["axis"]]
    origin,z=Vector(*frame.o),Vector(*frame.z)
    normal=Vector(*frames[v.raw["plane"]].z)
    if abs(normal.dot(z))>1.e-7:
        raise ValueError("Choose an outline plane whose normal is perpendicular to the rotation axis")
    radial=normal.cross(z)
    if v.flag("reverse"):
        radial=-radial
    tolerance=v.positive("tolerance")
    if tolerance<1.e-5:
        raise ValueError("Use a tolerance of at least 0.00001 mm")
    resolution=v.count("intervals",4,180)
    analytic=_axis_profile(body,origin,z,radial)
    if analytic is not None:
        return analytic
    return sampled(body,origin,z,radial,tolerance,resolution)
