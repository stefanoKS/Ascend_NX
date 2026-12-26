"""Resolve authoring choices to exact kernel inputs in the current definition."""

from itertools import product
from .cad_values import center_of_mass
from .frames import Frame,sub,dot,mul,cross,unit

LIMITS=("Value","Symmetric","Through All","Until Selected")


SKETCH_OFFSETS = ("plane_dx","plane_dy","plane_dz")
SKETCH_ROTATIONS = ("plane_rx","plane_ry","plane_rz")


def sketch_plane(args,frames,q=None):
    """Project the selected reference and origin, then position the local plane."""
    f=frames[args.get("plane","ABS.XY")]
    for key in ("flip_normal","vertical_reference","reverse_reference"):
        if not isinstance(args.get(key,False),bool):
            raise ValueError("Invalid sketch orientation flag")
    if args.get("flip_normal"):
        f=f.reversed()
    vertical=args.get("vertical_reference",False)
    if args.get("horizontal") or args.get("reverse_reference"):
        direction=f.y if vertical else f.x
        if args.get("horizontal"):
            direction=frames[args["horizontal"]].z
        if args.get("reverse_reference"):
            direction=mul(direction,-1)
        name="Vertical" if vertical else "Horizontal"
        vector=unit(cross(cross(f.z,direction),f.z),name+" direction projected on the sketch plane")
        x=cross(vector,f.z) if vertical else vector
        f=Frame(f.o,x,cross(f.z,x),f.z)
    if args.get("origin"):
        p=frames[args["origin"]].o
        origin=sub(p,mul(f.z,dot(sub(p,f.o),f.z)))
        f=Frame(origin,f.x,f.y,f.z)
    if any(k in args for k in (*SKETCH_OFFSETS,*SKETCH_ROTATIONS)):
        from .dimension_inputs import reference
        if q is None:
            raise ValueError("Sketch placement requires part quantities")
        def read(k,kind):
            try:
                # A feature-first preview may still carry the field declaration.
                return q.read(reference(args.get(k,0)),kind)
            except ValueError as exc:
                raise ValueError(f"Sketch plane {kind} {k[-1].upper()} · {exc}") from exc
        moves=tuple(read(k,"length") for k in SKETCH_OFFSETS)
        angles=tuple(read(k,"angle") for k in SKETCH_ROTATIONS)
        if any(moves) or any(angles):
            f=f.offset(moves,angles)
    return f


def section_source(ref,shapes):
    if ref in shapes:
        return shapes[ref]
    from .topology import all_planes
    import Part
    owner,_,name=ref.partition(".")
    if owner in shapes:
        for tag,f,face in all_planes(shapes[owner]):
            if name==tag:
                return Part.makeCompound(face.Wires)
    raise ValueError("Select a sketch, curve or unambiguous boundary")


def section_center(section):
    """Length-weighted center also works for disconnected wires and boundaries with holes."""
    edges = section.Edges
    total = sum(e.Length for e in edges)
    if total < 1e-9:
        raise ValueError("Choose a nonempty section")
    weighted=[(e.Length,tuple(center_of_mass(e))) for e in edges]
    return tuple(sum(length * c[i] for length,c in weighted) / total for i in range(3))


def section_plane(args,entries,frames,q=None):
    ref=args.get("section","")
    if ref in frames and ref.startswith("F") and "." in ref:
        return frames[ref]
    parent=entries.get(ref,{})
    if parent.get("op")=="sketch":
        return sketch_plane(parent["args"],frames,q)
    return frames[args.get("plane","ABS.XY")]


def extrude_inputs(args,plane,frames,shapes,q):
    section=section_source(args["section"],shapes)
    if args.get("direction"):
        plane=frames[args["direction"]]
    start=q.read(args.get("start",0),"length")
    end=q.read(args.get("end",10),"length")
    limit=args.get("limit","Value")
    offset=q.read(args.get("limit_offset",0),"length")
    refs=args.get("target")
    origin=section_center(section)
    if limit=="Symmetric":
        start,end=-end/2,end/2
    elif limit=="Through All":
        if refs not in shapes:
            raise ValueError("Select a target body to define the through extent")
        bb=shapes[refs].optimalBoundingBox(False)
        corners=product((bb.XMin,bb.XMax),(bb.YMin,bb.YMax),(bb.ZMin,bb.ZMax))
        bounds=[dot(sub(corner,origin),plane.z) for corner in corners]
        margin=max(1e-4,bb.DiagonalLength*1e-5)+offset
        if margin<0:
            raise ValueError("Through All allowance cannot be negative")
        start,end=min(bounds)-margin,max(bounds)+margin
    elif limit=="Until Selected":
        f=frames.get(args.get("end_plane"))
        if not f:
            raise ValueError("Choose the limiting face or datum plane")
        cosine=dot(f.z,plane.z)
        if abs(cosine)<1-1e-9:
            raise ValueError("The selected limit must be normal to the extrusion direction")
        end=dot(f.z,sub(f.o,origin))/cosine+offset
        if any(abs(dot(plane.z,sub(tuple(v.Point),origin)))>1e-6 for v in section.Vertexes):
            raise ValueError("Use a planar section parallel to the end support")
    elif limit!="Value":
        raise ValueError("Choose a valid end condition")
    args.update(start=f"{start:.16g} mm",end=f"{end:.16g} mm",plane="__extrusion")
    return {**frames,"__extrusion":plane},{**shapes,args["section"]:section}


def resolve_hole(args,frames):
    if not args.get("position"):
        return
    center=frames[args["position"]]
    local=frames[args.get("plane","ABS.XY")].local_point(center.o)
    args.update(x=f"{local[0]:.16g} mm",y=f"{local[1]:.16g} mm")


def point_anchors(built,fid,op,args,q,shape):
    if op in ("point_set","curve_point"):
        for i,v in enumerate(shape.Vertexes,1):
            built.frames[fid+".Point"+str(i)]=Frame(tuple(v.Point))
    elif op=="sketch":
        support=sketch_plane(args,built.frames,q)
        elements=built.sketches.get(fid,{}).get("elements",args["elements"])
        for i,element in enumerate(elements,1):
            if element["type"]=="sketch_point":
                loc=tuple(q.read(element[k],"length") for k in ("x","y"))
                suffix=str(element.get("anchor",i))
                key=fid+".Point"+suffix
                if not suffix.isalnum() or key in built.frames:
                    raise ValueError("Invalid or duplicate sketch point identity")
                built.frames[key]=Frame(support.point((*loc,0)))
