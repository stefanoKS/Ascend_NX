"""Support-parameter curves with explicit trim checks and cylindrical development."""
import math

import Part
from FreeCAD import Vector
from FreeCAD import Base

from core.geometry_datums import face_by_token
from modeling.sections import TOL
from .kernel import single_path


def parameter(face,u,v):
    if not (0<=u<=100 and 0<=v<=100):
        raise ValueError("Use 0 to 100 percent along U and V")
    a,b,c,d=face.ParameterRange
    values=(a+(b-a)*u/100,c+(d-c)*v/100)
    if not face.isPartOfDomain(*values):
        raise ValueError("The point lies outside the trimmed face")
    return values


def fractions(face,point):
    a,b,c,d=face.ParameterRange
    u,v=face.Surface.parameter(point)
    if face.Surface.isUPeriodic():
        u+=round(((a+b)/2-u)/math.tau)*math.tau
    if face.Surface.isVPeriodic():
        v+=round(((c+d)/2-v)/math.tau)*math.tau
    return tuple(max(0,min(100,f)) for f in (100*(u-a)/(b-a),100*(v-c)/(d-c)))


def near_period(uv,prev,surf):
    if prev is None:
        return uv
    x,y=uv
    if surf.isUPeriodic():
        x+=math.tau*round((prev[0]-x)/math.tau)
    if surf.isVPeriodic():
        y+=math.tau*round((prev[1]-y)/math.tau)
    return x,y


def checked_face_curve(edge,face):
    if edge.isNull() or not edge.isValid() or edge.Length<=TOL:
        raise ValueError("No usable curve on this face")
    if any(not face.isInside(p,5e-6,True) for p in edge.discretize(Number=51)):
        raise ValueError("The curve leaves the selected face or crosses an opening")
    # Trimming holes can lie between samples. Intersect with the bounded
    # face, checking the sum over all covered portions of the curve.
    covered=edge.common(face)
    if abs(covered.Length-edge.Length)>max(5.e-5,edge.Length*5.e-6):
        raise ValueError("Verify the face boundaries. The full curve does not fit")
    return edge


def on_face(face,coords):
    pts=[]
    for uv in coords:
        point=Base.Vector2d(*uv)
        if not pts or math.hypot(pts[-1].x-point.x,pts[-1].y-point.y)>TOL:
            pts.append(point)
    if len(pts)<2:
        raise ValueError("Select distinct points on the face")
    if len(pts)==2:
        curve=Part.Geom2d.Line2dSegment(*pts)
    else:
        curve=Part.Geom2d.BSplineCurve2d()
        curve.interpolate(Points=pts,Tolerance=1.e-9)
    return checked_face_curve(curve.toShape(face),face)


def geodesic(face,start,end):
    """Straight development for planes and cylinders. For other supports, minimize
    sampled squared chord lengths with fixed endpoints and a free interior chain.
    """
    surface=face.Surface
    if isinstance(surface,(Part.Cylinder,Part.Plane)):
        return on_face(face,[start,end])
    import numpy as np
    from scipy.optimize import minimize
    n=24
    a,b,c,d=face.ParameterRange
    scale=np.array([b-a,d-c])
    if not np.isfinite(scale).all() or min(scale)<1e-10:
        raise ValueError("Choose a finite, regular surface")
    uv=np.linspace(start,end,n+1)
    orig=uv[1:-1].copy()
    def energy(dx):
        uv[1:-1]=orig+dx.reshape((n-1,2))*scale
        p=np.array([tuple(face.valueAt(float(u),float(v))) for u,v in uv])
        v=p[1:]-p[:-1]
        deriv=2*(v[:-1]-v[1:])
        grad=np.empty_like(orig)
        for i,(u,v) in enumerate(uv[1:-1]):
            # Perturb in normalized parameter space for a well-scaled derivative.
            for k,(du,dv) in enumerate(((scale[0]*1e-6,0),(0,scale[1]*1e-6))):
                t=surface.value(u+du,v+dv)-surface.value(u-du,v-dv)
                grad[i,k]=np.dot(deriv[i],tuple(t))*5e5
        return float(np.sum((p[1:]-p[:-1])**2)),grad.ravel()
    result=minimize(energy,np.zeros(2*(n-1)),method="L-BFGS-B",jac=True,options={"maxiter":250,"ftol":1.e-12})
    if not result.success:
        raise ValueError("The sampled geodesic did not converge. Reduce the span")
    energy(result.x)
    return on_face(face,uv)


def uv_coords(v,face,key):
    return parameter(face,v.number("u_"+key,None),v.number("v_"+key,None))


def from_points(v,face):
    start=uv_coords(v,face,"start")
    kind=v.raw["curve_type"]
    surface=face.Surface
    a=face.valueAt(*start)
    if kind in ("Circle","Arc"):
        radius=v.positive("radius")
        lo,hi=(0.,math.tau) if kind=="Circle" else (v.number("start_angle","angle"),v.number("end_angle","angle"))
        if not TOL<hi-lo<=math.tau+TOL:
            raise ValueError("Use a positive arc sweep up to 360 degrees")
        if isinstance(surface,Part.Plane):
            cir=Part.Geom2d.Circle2d(Base.Vector2d(*start),radius)
            geom=cir if kind=="Circle" else Part.Geom2d.ArcOfCircle2d(cir,lo,hi)
            return checked_face_curve(geom.toShape(face),face)
        x=surface.tangent(*start)[0]
        y=face.normalAt(*start).cross(x)
        samples=[a+(x*math.cos(t)+y*math.sin(t))*radius for t in (lo+(hi-lo)*i/96 for i in range(97))]
    else:
        end=uv_coords(v,face,"end")
        if v.flag("short_seam"):
            end=near_period(end,start,surface)
        b=face.valueAt(*end)
        if kind=="Geodesic":
            return geodesic(face,start,end)
        if kind=="Spline":
            uv=[start]
            for row in v.raw["waypoints"]:
                if len(row)!=2:
                    raise ValueError("Use a U, V percentage pair for each spline station")
                pair=parameter(face,*(v.q.read(k,None) for k in row))
                uv.append(near_period(pair,uv[-1],surface) if v.flag("short_seam") else pair)
            uv.append(near_period(end,uv[-1],surface) if v.flag("short_seam") else end)
            return on_face(face,uv)
        if (b-a).Length<=TOL:
            raise ValueError("Select different points for the projection")
        if isinstance(surface,Part.Plane):
            return on_face(face,[start,end])
        samples=[a+(b-a)*(i/64) for i in range(65)]
    uv=[]
    for p in samples:
        value=surface.parameter(p)
        uv.append(near_period(value,uv[-1] if uv else start,surface))
    return on_face(face,uv)


def developed(v,face,plane,source):
    surf=face.Surface
    if not isinstance(surf,Part.Cylinder):
        raise ValueError("Pick a cylindrical face for wrap or unwrap")
    angle=v.number("seam","angle")
    station=v.number("station")
    radius=surf.Radius
    sign=-1 if v.flag("reverse") else 1
    outputs=[]
    prev=None
    wire=single_path(source)
    if v.raw["wrap_action"]=="Wrap":
        for e in wire.OrderedEdges:
            samples=e.discretize(Number=2 if isinstance(e.Curve,Part.Line) else 97)
            uv=[]
            for p in samples:
                x,y,z=plane.local_point(tuple(p))
                if abs(z)>1e-5:
                    raise ValueError("Source curves must lie in the selected development plane")
                uv.append((angle+sign*x/radius,station+y))
            if max(p[0] for p in uv)-min(p[0] for p in uv)>math.tau+TOL:
                raise ValueError("An edge must not exceed a full wrap")
            outputs.append(on_face(face,uv))
    else:
        for e in wire.OrderedEdges:
            points=[]
            samples=e.discretize(Number=97)
            if e.Orientation=="Reversed":
                samples.reverse()
            for p in samples:
                if not face.isInside(p,1e-5,True):
                    raise ValueError("Unwrap requires a curve on the selected face")
                u,z=near_period(surf.parameter(p),prev or (angle,station),surf)
                prev=(u,z)
                points.append(Vector(*plane.point(((u-angle)*sign*radius,z-station,0))))
            a,b=points[0],points[-1]
            if (a-b).Length>TOL and max((p-a).cross(b-a).Length for p in points)<1.e-6*(b-a).Length:
                outputs.append(Part.makeLine(a,b))
            else:
                spline=Part.BSplineCurve()
                spline.interpolate(points)
                outputs.append(spline.toShape())
    if not outputs:
        raise ValueError("No eligible edges")
    result=Part.Wire(Part.sortEdges(outputs)[0])
    if abs(result.Length-wire.Length)>max(1e-4,wire.Length*1e-5) or len(result.Edges)!=len(outputs):
        raise ValueError("The wrap failed its length or connectivity check")
    return result


def in_face_offset(v,face,source):
    dist=v.number("distance")*(-1 if v.flag("reverse") else 1)
    if abs(dist)<TOL:
        raise ValueError("Enter a nonzero offset")
    wire=single_path(source)
    if len(wire.Edges)!=1:
        raise ValueError("Choose a single smooth edge on the face")
    e=wire.Edges[0]
    surface=face.Surface
    uv=[]
    for i in range(81):
        t=e.LastParameter if i==80 else e.getParameterByLength(e.Length*(i/80))
        p=e.valueAt(t)
        if not face.isInside(p,1.e-5,True):
            raise ValueError("The source must lie on the selected support face")
        u,w=surface.parameter(p)
        normal=face.normalAt(u,w)
        delta=normal.cross(e.tangentAt(t))
        if delta.Length<1.e-9:
            raise ValueError("Curve tangent is undefined")
        delta.normalize()
        if isinstance(surface,Part.Cylinder):
            tu,tv=surface.tangent(u,w)
            here=u+dist*delta.dot(tu)/surface.Radius,w+dist*delta.dot(tv)
        else:
            here=surface.parameter(p+delta*dist)
        uv.append(near_period(here,uv[-1] if uv else None,surface))
    return on_face(face,uv)


def build_curve(op,v,frames,shapes):
    args=v.raw
    face=face_by_token(shapes[args["target"]],args["face"])
    if op=="curve_on_surface":
        return from_points(v,face)
    if op=="wrap_curve":
        return developed(v,face,frames[args["plane"]],shapes[args["source"]])
    if op=="offset_in_face":
        return in_face_offset(v,face,shapes[args["source"]])
    raise ValueError("Unknown curve on surface")
