"""Stable, geometry-derived mating references for base bodies and generated shapes.

Coordinates are local millimetres. An axis is a line, independent of the trim
stations, surface sense, seam and radius. Coincident coaxial walls share it.
Planar face supports carry orientation. Repeated coplanar patches are ambiguous.
"""
from math import dist
from .cad_values import axis,center as read_center,center_of_mass
from .frames import Frame, along, sub, mul, dot, unit, cross, ZERO


def label_number(n):
    return f"{n:.7g}" if abs(n)>5e-9 else "0"


def encode(values):
    return ",".join(f"{v:.9f}" if abs(v)>5e-10 else "0" for v in values)


def named_axis(child):
    return child=="Axis" or (child.startswith("Axis") and child[4:].isdigit())


def named_axes(built,fid):
    for key,frame in built.anchors.items():
        owner,_,child=key.partition(".")
        if owner==fid and named_axis(child):
            yield key,frame


def kind_of(key):
    child=key.partition(".")[2]
    if child=="CSYS":
        return "csys"
    if child.startswith("Point"):
        return "point"
    if named_axis(child) or child.startswith("Axis "):
        return "axis"
    return "plane"


def display_name(suffix):
    if suffix.startswith(("Axis ","Plane ")):
        label,values=suffix.split(" ",1)
        coords=[label_number(float(n)) for n in values.split(",")]
        if label=="Axis":
            return f"Axis at ({', '.join(coords[:3])}) along ({', '.join(coords[3:])})"
        return f"Plane ({', '.join(coords[:3])}) at {coords[3]}"
    return suffix


def line_frame(surface):
    import Part
    if not isinstance(surface,(Part.Cylinder,Part.Cone)):
        raise ValueError("Select a cylindrical or conical face")
    direction=unit(tuple(axis(surface)))
    if next(x for x in direction if abs(x)>1e-8)<0:
        direction=mul(direction,-1)
    center=tuple(read_center(surface))
    return along(sub(center,mul(direction,dot(center,direction))),direction)


def same_line(a,b):
    return dist(cross(a.z,b.z),ZERO)<1e-8 and dist(cross(sub(a.o,b.o),a.z),ZERO)<1e-6


def line_key(fid,frame):
    return fid+".Axis "+encode(frame.o+frame.z)


def axis_reference(built,fid,face):
    """Prefer named, driven feature axes that follow edits to their parameters."""
    f=line_frame(face.Surface)
    local=[k for k,axis in named_axes(built,fid) if same_line(f,axis)]
    if len(local)==1:
        return local[0]
    if len(local)>1:
        raise ValueError("Coincident named axes. Select the required axis explicitly")
    parents=set()
    remaining=[fid]
    while remaining:
        current=remaining.pop()
        if current in parents:
            continue
        parents.add(current)
        remaining.extend(built.parents.get(current,()))
    hits=[k for k,other in built.anchors.items() if named_axis(k.partition(".")[2])
          and k.partition(".")[0] in parents and same_line(f,other)]
    if len(hits)==1:
        return hits[0]
    key=line_key(fid,f)
    if key not in built.frames:
        raise ValueError("Choose a unique axis on this body")
    return key


def extra_planes(shape,principal):
    """Yield arbitrary inclined planes and interior step faces with unique support."""
    import Part
    known=[item[2] for item in principal]
    options={}
    for face in shape.Faces:
        if not isinstance(face.Surface,Part.Plane) or any(face.isSame(f) for f in known):
            continue
        normal=tuple(face.normalAt(0,0))
        shift=dot(normal,tuple(center_of_mass(face)))
        key="Plane "+encode((*normal,shift))
        options.setdefault(key,[]).append((along(mul(normal,shift),normal),face))
    for key,matches in options.items():
        if len(matches)==1:
            yield key,*matches[0]


def all_planes(shape):
    from .history import support_planes
    principal=list(support_planes(shape))
    yield from principal
    yield from extra_planes(shape,principal)


def add_supports(built,fid,shape):
    import Part
    driven=list(named_axes(built,fid))
    centers = {}
    for name,f,_ in all_planes(shape):
        built.frames[fid+"."+name]=f
    for face in shape.Faces:
        if isinstance(face.Surface, Part.Sphere):
            center=tuple(read_center(face.Surface))
            centers[encode(center)] = center
        if isinstance(face.Surface,(Part.Cylinder,Part.Cone)):
            frame=line_frame(face.Surface)
            if any(same_line(frame,axis) for _,axis in driven):
                continue
            built.anchors[line_key(fid,frame)]=frame
    for key,center in centers.items():
        suffix = "Point Sphere" if len(centers)==1 else "Point Sphere "+key
        built.anchors[fid+"."+suffix]=Frame(center)


def sphere_reference(state,fid,face):
    point=tuple(read_center(face.Surface))
    matches=[ref for ref,f in state.frames.items()
             if ref.startswith(fid+".Point Sphere") and dist(f.o,point)<1e-7]
    if len(matches)!=1:
        raise ValueError("Reselect a unique spherical center")
    return matches[0]
