"""Model-space dimensions on exact controllable rulings and signed normal offsets."""

from math import degrees
from PySide6.QtCore import QEvent,QObject
import Part

from core.frames import Frame,along,cross,unit,rotate
from core.units import UNITS
from modeling.kernel import _ABSOLUTE
from ui.viewport.manipulator import Handle
from ui.parameters.dimension_inputs import set_number


def _anchor(face):
    """An interior sample on the trimmed support, avoiding holes and singular poles."""
    a,b,c,d = face.ParameterRange
    for x in (.5,.25,.75,.125,.875):
        for y in (.5,.25,.75,.125,.875):
            u,v = a+(b-a)*x,c+(d-c)*y
            p = face.valueAt(u,v)
            if face.isInside(p,1e-7,False):
                n = face.normalAt(u,v)
                if n.Length>.99:
                    return p,n
    # A thin trimmed strip may omit the entire regular grid.
    for e in face.Edges:
        p = e.valueAt(sum(e.ParameterRange)/2)
        n = face.normalAt(*face.Surface.parameter(p))
        if n.Length>.99:
            return p,n
    raise ValueError("No on-surface direction at this selection")


class SurfaceGrip(QObject):
    def __init__(self,panel):
        super().__init__(panel)
        self.p = panel
        self.view = panel.window.view
        self.grips = {}
        self.focused = "distance"
        self.fields = {}

    def reset(self):
        self.grips.clear()
        self.view.handle = None
        self.view.update()

    def title(self,key,default):
        if self.p.kind=="thicken":
            first = "Thickness" if self.p.value("symmetric") else "Offset 1"
            return {"distance":first,"second_offset":"Offset 2"}.get(key,default)
        return {"distance":"Length","end_distance":"End length","angle":"Angle",
                "length_node":"Length","angle_node":"Angle","opposite_node":"Other side",
                "end_angle":"End angle","opposite":"Other side","opposite_end":"Other end"}.get(key,default)

    def connect_fields(self):
        for key in self.grips:
            box,edit,field = self.p.dimensions.boxes[key]
            if self.p.kind=="thicken" and key=="distance":
                box.layout().itemAt(0).widget().setText(self.title(key,"Thickness"))
            for box in (edit,field):
                if box not in self.fields:
                    box.installEventFilter(self)
                    self.fields[box] = key
        self.select(self.focused if self.focused in self.grips else next(iter(self.grips),None))

    def eventFilter(self,obj,event):
        if event.type()==QEvent.FocusIn and self.fields.get(obj) in self.grips:
            self.select(self.fields[obj])
        return False

    def select(self,key):
        if key is None:
            return
        self.focused = key
        self.view.handle = self.grips[key][0]
        self.view.update()

    def adjust(self,n):
        if self.focused not in self.grips:
            return
        handle,scale = self.grips[self.focused]
        value = degrees(n) if handle.kind=="rotate" else n*scale/UNITS[self.p.d.units][0]
        set_number(self.p,self.focused,value)

    def bind(self,args,model,dims,q):
        self.reset()
        try:
            if self.p.kind=="thicken":
                self.wall(args,model,dims,q)
            elif "reference" in args:
                self.extension(args,model,dims,q)
        except (Part.OCCError,ValueError,ArithmeticError,RuntimeError):
            # A display-only sample must never invalidate a valid feature.
            self.reset()

    def wall(self,args,model,dims,q):
        from modeling.sections import Inputs
        from modeling.surface.thicken import _source,sources,_regions,_limits
        sign = -1 if args.get("reverse") else 1
        if args.get("regions") or args.get("pierce"):
            v = Inputs(args,q)
            pairs = _regions(args,q,model.shapes,v.positive("tolerance"))
            main = _limits(v,sign)
            face = next((f for f,pair in pairs if pair==main),None)
            if face is None:
                dims.pop("distance",None)
                return
        else:
            face = _source(model.shapes,*sources(args)[0])[0]
        point,normal = _anchor(face)
        axis = along(tuple(point),tuple(normal*sign))
        sym = args.get("symmetric")
        for key,dx,dy in (("distance",100,-42),("second_offset",-95,54)):
            if key=="second_offset" and sym:
                continue
            offset = q.read(args.get(key,0),"length")/(2 if sym else 1)
            dims[key] = (axis.point((0,0,-offset)) if sym else axis.o,axis.point((0,0,offset)),dx,dy)
            self.grips[key] = Handle("translate",axis,offset),2 if sym else 1

    def extension(self,args,model,dims,q):
        from modeling.surface.law_extension import end_axes,station_axes
        frames = _ABSOLUTE | model.frames
        correction = q.read(args.get("correction",0),"angle")
        for i,(p,direction,u,v) in enumerate(end_axes(args,q,frames,model.shapes)):
            o = tuple(p)
            dx = 90 if i else -90
            for key,sign,dy in ((("distance","end_distance")[i],1,-44),
                                (("opposite","opposite_end")[i],-1,86)):
                if key in args:
                    length = q.read(args[key],"length")
                    axis = along(o,tuple(direction*sign))
                    dims[key] = (o,axis.point((0,0,length)),dx,dy)
                    self.grips[key] = Handle("translate",axis,length),1
            key = ("angle","end_angle")[i]
            if key in args:
                x,z = unit(tuple(u)),unit(tuple(u.cross(v)))
                x = rotate(x,z,correction)
                frame = Frame(o,x,cross(z,x),z)
                value = q.read(args[key],"angle")
                dims[key] = (o,o,dx,32)
                self.grips[key] = Handle("rotate",frame,value),1
        for prefix, dy in (("length",-54),("angle",24),("opposite",84)):
            field=prefix+"_stations"
            if field not in args or args.get(prefix+"_law")!="Multi-transition":
                continue
            index=self.p.fields[field].grid.currentRow()
            if not 0 <= index < len(args[field]):
                continue
            row=args[field][index]
            t=q.read(row[0],None)/100
            point,direction,u,v=station_axes(args,q,frames,model.shapes,t)
            o=tuple(point)
            key=prefix+"_node"
            dx=104 if t>=.5 else -104
            if prefix=="angle":
                z=unit(tuple(u.cross(v)))
                x=rotate(unit(tuple(u)),z,correction)
                frame=Frame(o,x,cross(z,x),z)
                self.grips[key]=Handle("rotate",frame,q.read(row[1],"angle")),1
                dims[key]=(o,o,dx,dy)
            else:
                value=q.read(row[1],"length")
                axis=along(o,tuple(-direction if prefix=="opposite" else direction))
                self.grips[key]=Handle("translate",axis,value),1
                dims[key]=(o,axis.point((0,0,value)),dx,dy)
