"""Endpoint-preserving template deformation and tolerance-controlled reduction."""
from math import degrees,pi
import numpy as np
import Part
from FreeCAD import Rotation,Vector

from modeling.curves import wire
from modeling.refine import _rebuild,deviation
from modeling.sections import TOL,Inputs


def profile(shape):
    path=wire(shape)
    if path.isClosed() or path.Length<=TOL or len(path.Edges)>128:
        raise ValueError("Select an open chain of up to 128 edges")
    return path


def number_of_poles(shape):
    return sum(getattr(e.Curve,"NbPoles",2 if isinstance(e.Curve,Part.Line) else 3) for e in shape.Edges)


def degree_of(shape):
    return max(getattr(e.Curve,"Degree",1 if isinstance(e.Curve,Part.Line) else 2) for e in shape.Edges)


def metrics(shape):
    return f"degree {degree_of(shape)}, {number_of_poles(shape)} control points"


def sample(path,n=129):
    pts=np.asarray(path.discretize(Number=n),dtype=float)
    if pts.shape!=(n,3):
        raise ValueError("Cannot sample this chain")
    return pts


def segments(pts):
    dirs=np.diff(pts,axis=0)
    lengths=np.linalg.norm(dirs,axis=1)
    if np.min(lengths)<=TOL:
        raise ValueError("Split the curve at the coincident stations")
    return dirs/lengths[:,None]


def angular_error(a,b):
    dots=np.sum(segments(sample(a))*segments(sample(b)),axis=1).clip(-1,1)
    return float(np.arccos(dots.min()))


def optimize(source,v):
    path=profile(source)
    tolerance=v.positive("tolerance")
    angle=v.number("angle_tolerance","angle")
    if angle<=0 or angle>pi/2:
        raise ValueError("Use a tangent tolerance between 0° and 90°")
    maximum=v.count("pole_limit",3,64)
    degree=v.count("degree",2,8)
    preserve=v.flag("preserve_tangents")
    pts=sample(path)
    def eligible(candidate):
        if candidate.Length<=TOL or not candidate.isValid():
            return False
        if angular_error(path,candidate)>angle or deviation(path,candidate)>tolerance:
            return False
        try:
            candidate.check(True)
        except (RuntimeError,ValueError,Part.OCCError):
            return False
        return True
    # If all segments are collinear the exact line is preferable to a fit.
    if np.linalg.norm(pts[-1]-pts[0])>TOL:
        line=Part.Wire([Part.makeLine(Vector(*pts[0]),Vector(*pts[-1]))])
        if eligible(line) and (not preserve or angular_error(path,line)<1.e-6):
            return line
    if len(path.Edges)==1 and isinstance(path.Edges[0].Curve,(Part.Circle,Part.Ellipse)):
        return path
    start=max(degree+1,4 if preserve else 3)
    if maximum<start:
        raise ValueError(f"Use at least {start} poles with these constraints")
    # Increase complexity only until both sampled error limits are met.
    cap=min(maximum,number_of_poles(path))
    for count in range(start,cap+1):
        opts=Inputs(dict(degree=degree,pole_count=count,preserve_tangents=preserve),v.q)
        candidate=_rebuild(path,opts)
        if eligible(candidate):
            return candidate
    if len(path.Edges)==1 and number_of_poles(path)<=maximum and degree_of(path)<=degree:
        return path
    raise ValueError("No reduction meets both limits. Increase tolerances or keep the original curve")


def shape_like(source,template,v):
    path,other=profile(source),profile(template)
    amount=v.number("influence",None)
    limit=v.positive("max_deviation")
    if not 0<amount<=1:
        raise ValueError("Choose an influence greater than zero and at most one")
    n=v.count("intervals",12,256)+1
    src=sample(path,n)
    guide=sample(other,n)
    if v.flag("reverse_second"):
        guide=guide[::-1,:]
    delta=Vector(*(src[-1]-src[0]))
    ref=Vector(*(guide[-1]-guide[0]))
    if min(delta.Length,ref.Length)<=TOL:
        raise ValueError("Choose distinct endpoints on both profiles")
    align=Rotation(ref,delta)
    twist=Rotation(delta,degrees(v.number("twist","angle")))
    scale=delta.Length/ref.Length
    points=[]
    for before,after in zip(src,guide):
        point=twist.multVec(align.multVec(Vector(*(after-guide[0]))))*scale+Vector(*src[0])
        points.append(Vector(*before)*(1-amount)+point*amount)
    if any((a-b).Length<=TOL for a,b in zip(points,points[1:])):
        raise ValueError("The template collapses two stations. Adjust twist or influence")
    curve=Part.BSplineCurve()
    curve.interpolate(Points=points,Tolerance=1.e-8)
    out=Part.Wire([curve.toShape()])
    out.check(True)
    error=deviation(path,out)
    if error>limit:
        raise ValueError(f"Sampled deviation {error:.6g} mm exceeds the limit. Reduce influence")
    return out


def report(source,result):
    a,b=profile(source),profile(result)
    return f"Before · {metrics(a)}\nAfter · {metrics(b)}\nSampled deviation {deviation(a,b):.6g} mm   ·   tangent change {degrees(angular_error(a,b)):.5g}°"
