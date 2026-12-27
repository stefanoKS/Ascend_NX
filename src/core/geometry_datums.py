"""Associative reference geometry that depends on earlier modeling operations.

A frame is derived from exact supports in the work definition before subsequent
features are regenerated. Display and selection indices are never persistent.
"""
import json
from .frames import Frame, ZERO, add, sub, mul, dot, cross, unit, along, children
from .cad_values import center_of_mass,axis as surface_axis,location as curve_location
from .features import apply_motions
from .topology import line_frame
from .curve_station import ON_CURVE, station_frame

METHODS={
    "geometry_plane":("Planar face","Tangent to face","Normal to curve","At angle along edge",
                      "Two planes midway","Two Lines","Offset from datum"),
    "geometry_axis":("Face axis","Linear edge","Circle axis","Curve tangent","Intersection of planes"),
    "geometry_point":("Endpoint","Midpoint","Arc center","Along curve","Curve parameter","Intersection","On face","Body centroid"),
    "geometry_csys":("Planar face","Tangent to face","Normal to curve","Face axis","Plane and direction"),
}
EDGE_PAIRS={"Intersection","Two Lines"}
EDGES={"Normal to curve","At angle along edge","Linear edge","Circle axis","Curve tangent",
       "Endpoint","Midpoint","Arc center","Along curve","Curve parameter",*EDGE_PAIRS}
FACES={"Planar face","Tangent to face","Face axis","On face"}
PLANES={"Intersection of planes","Two planes midway","Plane and direction","At angle along edge",
        "Offset from datum"}

def edge_token(shape,sub,*,follow_rim=False):
    from sketching.references import edge_key
    return json.dumps(edge_key(shape,sub,follow_rim=follow_rim),separators=(",",":"),sort_keys=True)


def edge_by_token(shape, token, *, oriented=False):
    from sketching.references import selected_edge
    if not token and len(shape.Edges)==1:
        return shape.Edges[0]
    if not token:
        raise ValueError("Select a specific curve or edge")
    return selected_edge(shape, json.loads(token), oriented=oriented)


def face_token(shape,sub):
    from direct.seeds import face_seed
    import Part
    surface=shape.getElement(sub).Surface
    if isinstance(surface,(Part.Cone,Part.Cylinder)) and sum(type(f.Surface) is type(surface) for f in shape.Faces)==1:
        return "Unique "+type(surface).__name__
    try:
        return face_seed(shape,sub)
    except ValueError:
        face=shape.getElement(sub)
        name=type(face.Surface).__name__
        if sum(type(f.Surface).__name__==name for f in shape.Faces)!=1:
            raise ValueError("This surface has no unique support. Choose another face.")
        return "Unique "+name


def face_by_token(shape,token):
    from direct.seeds import resolve
    if not token and len(shape.Faces)==1:
        return shape.Faces[0]
    if token.startswith("Unique "):
        faces=[f for f in shape.Faces if type(f.Surface).__name__==token.split(" ",1)[1]]
        if len(faces)!=1:
            raise ValueError("Missing or ambiguous surface. Reselect the face.")
        return faces[0]
    return resolve(shape,token)


def choices(shape,face=True):
    found=[]
    objects=shape.Faces if face else shape.Edges
    for n,item in enumerate(objects,1):
        sub=("Face" if face else "Edge")+str(n)
        try:
            key=face_token(shape,sub) if face else edge_token(shape,sub)
        except (ValueError,RuntimeError,AttributeError):
            continue
        geom=item.Surface if face else item.Curve
        label=type(geom).__name__
        if face and " " not in key:
            label=key
        found.append((key,f"{label} · {sub}"))
    return found


def plane_cross(a,b):
    z=cross(a.z,b.z)
    if dot(z,z)<1e-15:
        raise ValueError("The planes must intersect along one line")
    v=sub(mul(b.z,dot(a.o,a.z)),mul(a.z,dot(b.o,b.z)))
    point=mul(cross(v,z),1/dot(z,z))
    return along(point,z)


def plane_axis(f,z):
    x=unit(sub(z,mul(f.z,dot(f.z,z))),"Direction projected on plane")
    return Frame(f.o,x,cross(f.z,x),f.z)


def compute(args,q,frames,shapes):
    import Part
    method=args["method"]
    def value(key,kind="length",default=0):
        return q.read(args.get(key,default),kind)
    def fraction(key):
        v=value(key,None,.5)
        if not 0<=v<=1:
            raise ValueError("Use a fraction between zero and one")
        return v
    def frame(key):
        if not args.get(key) or args[key] not in frames:
            raise ValueError("Choose a valid "+key.replace("_"," "))
        return frames[args[key]]
    def shape(key):
        if not args.get(key) or args[key] not in shapes:
            raise ValueError("Select an earlier source feature")
        return shapes[args[key]]
    if method in FACES:
        face=face_by_token(shape("source"),args.get("face",""))
        surface=face.Surface
        if method=="Face axis":
            f=line_frame(surface)
            p=tuple(center_of_mass(face))
            return Frame(add(f.o,mul(f.z,dot(sub(p,f.o),f.z))),f.x,f.y,f.z)
        if method=="Planar face":
            if not isinstance(surface,Part.Plane):
                raise ValueError("Choose a planar face")
            center=tuple(center_of_mass(face))
            return along(center,tuple(face.normalAt(0,0)))
        u0,u1,v0,v1=face.ParameterRange
        u=u0+(u1-u0)*fraction("u")
        v=v0+(v1-v0)*fraction("v")
        p=face.valueAt(u,v)
        if face.distToShape(Part.Vertex(p))[0]>1e-6:
            raise ValueError("The UV point falls outside the trimmed face")
        f=along(tuple(p),tuple(face.normalAt(u,v)))
        return plane_axis(f,tuple(face.tangentAt(u,v)[0])) if method=="Tangent to face" else f
    if method in EDGES:
        edge=edge_by_token(shape("source"),args.get("edge",""))
        if method in ON_CURVE:
            return station_frame(edge,args,q,frames)
        first,last=edge.ParameterRange
        if method in ("Arc center","Circle axis"):
            curve=edge.Curve
            if not isinstance(curve,(Part.Circle,Part.Ellipse)):
                raise ValueError("Select a circular or elliptical edge")
            return along(tuple(curve_location(curve)),tuple(surface_axis(curve)))
        if method in EDGE_PAIRS:
            other=edge_by_token(shape("second"),args.get("edge2",""))
            if edge.isSame(other):
                raise ValueError("Choose two different edges")
            if method=="Two Lines":
                from .constructions import plane_axes
                def axis(line):
                    if not isinstance(line.Curve,Part.Line):
                        raise ValueError("Select two straight edges.")
                    t=line.FirstParameter
                    return along(tuple(line.valueAt(t)),tuple(line.tangentAt(t)))
                # Use the infinite supporting lines. Parallel distinct lines
                # define one plane, coincident and skew lines do not.
                return plane_axes(axis(edge),axis(other))
            intersection=edge.section(other)
            pts=[tuple(vertex.Point) for vertex in intersection.Vertexes]
            if len(pts)!=1 or intersection.Edges or edge.common(other).Edges:
                raise ValueError("Choose curves with one isolated intersection")
            return Frame(pts[0])
        if method in ("Linear edge","At angle along edge") and not isinstance(edge.Curve,Part.Line):
            raise ValueError("A straight edge is required")
        if method=="Endpoint":
            t=last if args.get("last") else first
        elif method=="Curve parameter":
            t=first+(last-first)*fraction("fraction")
        else:
            length=edge.Length
            step=length/2
            if args.get("last"):
                step=length-step
            t=edge.getParameterByLength(step)
        p=tuple(edge.valueAt(t))
        if method in ("Endpoint","Midpoint","Curve parameter"):
            return Frame(p)
        z=unit(tuple(edge.tangentAt(t)))
        if method=="At angle along edge":
            normal=frame("plane").z
            if abs(dot(z,normal))>1e-7:
                raise ValueError("Select a reference plane parallel to the edge")
            return Frame(p,z,cross(normal,z),normal).offset(ZERO,(value("angle","angle"),0,0))
        return along(p,z)
    if method=="Body centroid":
        body=shape("source")
        solids=body.Solids
        if not solids:
            raise ValueError("Select a solid body")
        total=sum(s.Volume for s in solids)
        c=tuple(sum(s.Volume*tuple(center_of_mass(s))[i] for s in solids)/total for i in range(3))
        return Frame(c)
    a=frame("plane")
    if method=="Offset from datum":
        # Unlike a pre-history datum, this support may follow a modeled face.
        # The signed normal offset is applied once in derive().
        return a
    if method=="Plane and direction":
        result=plane_axis(a,frame("axis").z)
        if args.get("origin"):
            origin=frame("origin").o
            return Frame(origin,result.x,result.y,result.z)
        return result
    b=frame("end_plane")
    if method=="Intersection of planes":
        return plane_cross(a,b)
    if method=="Two planes midway":
        from assembly.constraints.relations import middle
        return middle(a,b)
    raise ValueError("Choose a supported method")


def derive(built,rec,args,q):
    op=rec["op"]
    fid=rec["id"]
    kind=op.split("_")[-1]
    if args.get("method") not in METHODS[op]:
        raise ValueError("Choose a construction method")
    f=compute(args,q,built.frames,built.shapes)
    if args.get("reverse"):
        f=f.reversed()
    if "offset" in args:
        f=f.offset((0,0,q.read(args["offset"],"length")),ZERO)
    if args.get("motions"):
        f=apply_motions(f,args["motions"],q,lambda key,_:built.frames[key],[])
    built.frames[fid]=f
    if kind=="csys":
        built.frames.update({fid+"."+k:v for k,v in children(f).items()})
    built.geometry_datums[fid]={"kind":kind,"name":rec["name"]}
    built.versions[fid]=f
