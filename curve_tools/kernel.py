"""Work-part curves built with exact edges and explicitly bounded interpolation."""
import os
from pathlib import Path

import FreeCAD as App
import Part
from FreeCAD import Vector

from core.frames import Frame
from core.rigid import inverse
from modeling.sections import Inputs,TOL,placed


def single_path(shape):
    sets=Part.sortEdges(shape.Edges)
    if len(sets)!=1:
        raise ValueError("Choose one connected curve")
    wire=Part.Wire(sets[0])
    if not wire.isValid() or wire.Length<TOL:
        raise ValueError("Choose a non-degenerate path")
    return wire


def along_path(wire,s):
    if s < -TOL or s > wire.Length+TOL:
        raise ValueError("Text does not fit along this curve")
    for edge in wire.OrderedEdges:
        length=edge.Length
        if s<=length+TOL:
            reverse=edge.Orientation=="Reversed"
            where=max(0,min(s,length))
            t=edge.getParameterByLength(length-where if reverse else where)
            return edge.valueAt(t),edge.tangentAt(t)
        s-=length
    raise ValueError("Path length exceeded")


def text_outline(v,frame,shapes):
    text=v.raw["text"]
    if not isinstance(text,str) or not text.strip() or len(text)>160 or not text.isprintable():
        raise ValueError("Enter a single printable line of up to 160 characters")
    height=v.positive("height")
    track,baseline,lift=(v.number(k) for k in ("spacing","baseline","lift"))
    if track < -height/3:
        raise ValueError("Spacing would overlap adjacent characters")
    # Use only the pinned runtime's distributed open font. A design can never name a path.
    font=Path(App.getResourceDir())/"examples"/"osifont-lgpl3fe.ttf"
    if not font.is_file():
        raise ValueError("The osifont resource is missing from the runtime")
    glyphs=Part.makeWireString(text,str(font.parent)+os.sep,font.name,float(height),0.)
    if len(glyphs)!=len(text):
        raise ValueError("The lettering font does not support this string")
    path=v.raw.get("path","")
    wire=single_path(shapes[path]) if path else None
    output=[]
    for i,group in enumerate(glyphs):
        if not group:
            if not text[i].isspace():
                raise ValueError(f"Missing outline for {text[i]}")
            continue
        glyph=Part.makeCompound(group)
        mid=glyph.BoundBox.Center.x
        distance=baseline+mid+track*i
        reverse=v.flag("reverse")
        if wire:
            if distance-glyph.BoundBox.XLength/2 < -TOL or distance+glyph.BoundBox.XLength/2>wire.Length+TOL:
                raise ValueError("Text does not fit. Reduce height or change the start distance")
            pos,tan=along_path(wire,wire.Length-distance if reverse else distance)
            x=-tan if reverse else tan
            y=Vector(*frame.z).cross(x)
            if y.Length<TOL:
                raise ValueError("Choose a text normal transverse to the path tangent")
            y.normalize()
            local=Frame(tuple(pos),tuple(x),tuple(y),tuple(x.cross(y)))
            glyph.translate(Vector(-mid,lift,0))
        else:
            local=frame
            glyph.translate(Vector(baseline+track*i,lift,0))
            if reverse:
                glyph.rotate(Vector(baseline,lift,0),Vector(0,0,1),180)
        output.append(placed(glyph,local))
    if not output:
        raise ValueError("The text has no drawable characters")
    return Part.makeCompound(output)


def projected(v,frames,shapes):
    a,b=[shapes[v.raw[k]] for k in ("source","second")]
    pa,pb=[Vector(*frames[v.raw[k]].z) for k in ("axis","axis2")]
    sine=pa.cross(pb).Length
    if sine<1e-6:
        raise ValueError("Projection directions must be independent")
    extent=(a.BoundBox.Center-b.BoundBox.Center).Length+a.BoundBox.DiagonalLength+b.BoundBox.DiagonalLength
    length=2*extent/sine+1
    def curtain(s,axis):
        source=single_path(s).copy()
        source.translate(-length*axis)
        result=source.extrude(2*length*axis)
        if not result.Faces or not result.isValid() or any(f.Area<TOL for f in result.Faces):
            raise ValueError("A projection is degenerate along its axis")
        return result
    first,second=curtain(a,pa),curtain(b,pb)
    if first.common(second).Area>TOL:
        raise ValueError("Overlapping projections do not define a unique curve")
    result=first.section(second)
    if not result.Edges:
        raise ValueError("The two projected profiles do not intersect")
    return Part.makeCompound([Part.Wire(edges) for edges in Part.sortEdges(result.Edges)])


def shadow(s,frame,mode):
    # OCCT exact hidden-line calculation. Rotate into the requested local plane
    # first so that the projection basis cannot drift when its normal is edited.
    import TechDraw
    target=placed(s.copy(),inverse(frame))
    visible=TechDraw.projectEx(target,Vector(0,0,1))
    edges=[e for i in (0,1,3) if not visible[i].isNull() for e in visible[i].Edges if e.Length>TOL]
    if mode=="Outline":
        if not target.Solids:
            raise ValueError("Select Visible edges for an open sheet")
        # Only a boundary between occupied and free rays belongs to the shadow.
        # This drops visible sharp ridges while retaining through openings.
        z0,z1=target.BoundBox.ZMin-1,target.BoundBox.ZMax+1
        eps=max(TOL*20,target.BoundBox.DiagonalLength*1.e-6)
        def occupied(p):
            ray=Part.makeLine(Vector(p.x,p.y,z0),Vector(p.x,p.y,z1))
            return target.common(ray).Length>TOL
        def boundary(edge):
            point=edge.getParameterByLength(edge.Length*.5)
            pos=edge.valueAt(point)
            direction=Vector(0,0,1).cross(edge.tangentAt(point))*eps
            return occupied(pos+direction)!=occupied(pos-direction)
        edges=[e for e in edges if boundary(e)]
    if not edges:
        raise ValueError("No projected boundary in this direction")
    return placed(Part.makeCompound([Part.Wire(g) for g in Part.sortEdges(edges)]),frame)


def spine(v,shapes):
    points=[]
    for key in v.raw["sections"]:
        s=shapes[key]
        method=v.raw["center_method"]
        if method=="Box center":
            pt=s.BoundBox.Center
        elif method=="Curve centroid":
            pt=single_path(s).CenterOfMass
        else:
            wire=single_path(s)
            if not wire.isClosed():
                raise ValueError("Area centroid requires closed planar sections")
            face=Part.Face(wire)
            if not face.isValid() or face.Area<TOL:
                raise ValueError("A spine section is not a valid enclosed region")
            pt=face.CenterOfMass
        if points and (pt-points[-1]).Length<TOL:
            raise ValueError("Successive stations cannot coincide")
        points.append(pt)
    if len(points)<2:
        raise ValueError("Pick at least two sections in station order")
    if len(points)==2:
        return Part.makeLine(*points)
    curve=Part.BSplineCurve()
    curve.interpolate(points)
    return curve.toShape()


def build(op,args,q,frames,shapes):
    from .fields import CHOICES,DEFAULTS
    data={**DEFAULTS[op],**args}
    for key,choices in CHOICES.items():
        if key in data and data[key] not in choices:
            raise ValueError("Invalid option for "+key)
    v=Inputs(data,q)
    from .fields import SURFACE,CONTACT,NOTES
    if op in NOTES:
        for key in ("target","source","second"):
            if key in data and data[key] not in shapes:
                raise ValueError("Select "+key+" geometry in the work part")
        if "second" in data and data["second"]==data["source"]:
            raise ValueError("Select two different curves")
        if op in CONTACT:
            from .contact import derive
            return derive(op,v,shapes,frames)
        if op=="revolve_outline":
            from .outline import revolve_outline
            return revolve_outline(v,frames,shapes)
        from .optimize import optimize,shape_like
        if op=="shape_template":
            return shape_like(shapes[data["source"]],shapes[data["second"]],v)
        return optimize(shapes[data["source"]],v)
    if op in SURFACE:
        from .surface import build_curve
        return build_curve(op,v,frames,shapes)
    if op=="law_curve":
        from .laws import law_curve
        return law_curve(v,frames[data["frame"]])
    if op=="text_curve":
        return text_outline(v,frames[data["plane"]],shapes)
    if op=="shadow_curve":
        return shadow(shapes[data["target"]],frames[data["plane"]],data["projection_detail"])
    if op=="combined_projection":
        return projected(v,frames,shapes)
    if op=="spine_curve":
        return spine(v,shapes)
    raise ValueError("Unknown curve command")
