"""Slope contours relative to a chosen vector, with trimmed analytic intersections."""

from collections import defaultdict
from math import sin,cos,pi,tau,atan2,acos,asin,degrees,ceil

import Part
from FreeCAD import Vector,Base
from modeling.sections import TOL


def levels(v):
    a=v.number("angle","angle")
    if not -pi/2<a<pi/2:
        raise ValueError("Use an angle strictly between −90° and 90°")
    if not v.flag("range_angles"):
        return [a]
    b=v.number("end_angle","angle")
    step=v.number("interval","angle")
    if not -pi/2<b<pi/2 or b<=a or step<=0 or (b-a)/step>31+1e-7:
        raise ValueError("Choose increasing angles and a positive interval for up to 32 levels")
    return [a+step*i for i in range(32) if a+step*i<=b+1.e-10]


def trimmed(edge,face):
    if edge.isNull() or edge.Length<=TOL:
        return []
    return [e for e in edge.common(face).Edges if e.Length>TOL]


def analytic(face,axis,angle):
    surf=face.Surface
    a,b,c,d=face.ParameterRange
    if isinstance(surf,Part.Plane):
        raise ValueError("A plane has constant slope. Choose a curved face")
    if isinstance(surf,Part.Sphere):
        u,w=(a+b)/2,(c+d)/2
        sign=1 if face.normalAt(u,w).dot(face.valueAt(u,w)-surf.Center)>0 else -1
        center=surf.Center+axis*(sign*surf.Radius*sin(angle))
        return trimmed(Part.makeCircle(surf.Radius*cos(angle),center,axis),face)
    if not isinstance(surf,(Part.Cylinder,Part.Cone)):
        return None
    # For a surface of revolution with a straight generatrix the dot product
    # has one sinusoidal term in U and a constant axial projection.
    def component(t):
        return face.normalAt(t,(c+d)/2).dot(axis)
    constant=.5*(component(0)+component(pi))
    p,q=component(0)-constant,component(.5*pi)-constant
    amplitude=(p*p+q*q)**.5
    if amplitude<1.e-10:
        raise ValueError("This direction gives a constant slope on the face")
    ratio=(sin(angle)-constant)/amplitude
    if abs(ratio)>1+1e-10:
        return []
    shift=atan2(q,p)
    extra=acos(max(-1,min(ratio,1)))
    roots=[]
    for root in (shift+extra,shift-extra):
        t=root+tau*ceil((a-root-1e-8)/tau)
        if t<=b+1.e-8 and not any(abs(sin((x-t)/2))<1.e-8 for x in roots):
            roots.append(t)
    return [edge for t in roots for edge in trimmed(surf.uIso(t).toShape(c,d),face)]


def traces(face,axis,angle,n):
    """March a bounded UV lattice, joining roots by grid-edge identity."""
    a,b,c,d=face.ParameterRange
    level=sin(angle)
    def coords(i,j):
        return a+(b-a)*i/n,c+(d-c)*j/n
    def diff(p):
        return face.normalAt(*p).dot(axis)-level
    values={(i,j):diff(coords(i,j)) for i in range(n+1) for j in range(n+1)}
    if max(values.values())-min(values.values())<1.e-10:
        raise ValueError("This direction gives a constant slope on the face")
    roots={}
    graph=defaultdict(set)
    def cross(u,w):
        key=tuple(sorted((u,w)))
        if key in roots:
            return key
        if abs(values[u])<1.e-12 or abs(values[w])<1.e-12:
            knot=u if abs(values[u])<abs(values[w]) else w
            key=(knot,knot)
            roots[key]=coords(*knot)
            return key
        lo,hi=coords(*u),coords(*w)
        for _ in range(34):
            mid=tuple((x+y)*.5 for x,y in zip(lo,hi))
            if (diff(mid)>0)==(values[u]>0):
                lo=mid
            else:
                hi=mid
        roots[key]=mid
        return key
    for i in range(n):
        for j in range(n):
            corners=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            cuts=[cross(u,w) for u,w in zip(corners,[*corners[1:],corners[0]])
                  if (values[u]<-1e-12)!=(values[w]<-1e-12)]
            cuts=list(dict.fromkeys(cuts))
            if len(cuts)>2:
                raise ValueError("Ambiguous slope branch. Refine the sampling grid or adjust the angle")
            if len(cuts)==2:
                x,y=cuts
                graph[x].add(y)
                graph[y].add(x)
    if any(len(neighbors)>2 for neighbors in graph.values()):
        raise ValueError("A branch crosses a singularity. Split the face or choose a different slope")
    if len(graph)>4096:
        raise ValueError("Too many crossings. Split the face")
    out=[]
    while graph:
        current=next((k for k in graph if len(graph[k])==1),next(iter(graph)))
        pts=[]
        while True:
            pt=Base.Vector2d(*roots[current])
            if not pts or ((pts[-1].x-pt.x)**2+(pts[-1].y-pt.y)**2)**.5>1.e-10:
                pts.append(pt)
            if not graph[current]:
                del graph[current]
                break
            other=min(graph[current])
            graph[current].remove(other)
            graph[other].remove(current)
            if not graph[current]:
                del graph[current]
            current=other
        if len(pts)<2:
            continue
        if len(pts)==2:
            line=Part.Geom2d.Line2dSegment(*pts)
        else:
            line=Part.Geom2d.BSplineCurve2d()
            line.interpolate(Points=pts,Tolerance=1.e-10)
        out.extend(trimmed(line.toShape(face),face))
    return out


def error(face,axis,edges,angles):
    maximum=0.
    for edge in edges:
        for p in edge.discretize(Number=41):
            n=face.normalAt(*face.Surface.parameter(p))
            value=asin(max(-1,min(1,n.dot(axis))))
            maximum=max(maximum,min(abs(value-a) for a in angles))
    return maximum


def contours(face,v,frame):
    axis=Vector(*frame.z)
    angles=levels(v)
    n=v.count("intervals",12,96)
    bound=v.number("angle_tolerance","angle")
    if not 0<bound<=pi/36:
        raise ValueError("Use a slope tolerance above 0° and at most 5°")
    all_edges=[]
    for angle in angles:
        edges=analytic(face,axis,angle)
        if edges is None:
            edges=traces(face,axis,angle,n)
        if not edges:
            raise ValueError(f"No slope contour found at {degrees(angle):.6g}°. Check the face, direction or sampling")
        mismatch=error(face,axis,edges,[angle])
        if mismatch>bound:
            raise ValueError(f"Sampled error {degrees(mismatch):.5g}° exceeds tolerance. Increase intervals")
        all_edges.extend(edges)
    if len(all_edges)>256:
        raise ValueError("Too many separate branches. Select fewer levels")
    return all_edges[0] if len(all_edges)==1 else Part.makeCompound(all_edges)
