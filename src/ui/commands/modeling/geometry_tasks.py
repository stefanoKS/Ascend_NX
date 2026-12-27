"""Datum operations using exact faces, edges, curves and earlier reference geometry."""

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QCheckBox,QSizePolicy
from core.geometry_datums import METHODS,EDGES,FACES,PLANES,EDGE_PAIRS,choices,face_token,edge_token,edge_by_token
from core.curve_station import LOCATIONS, DIRECTIONS, PLANE_DIRECTIONS, ON_CURVE
from core.design import index
from core.frames import ZERO
from core.options import TITLES
from core.dimension_inputs import declare,motions
from ui.parameters import dimension_inputs, datum_methods
from ui.parameters.curve_location import StationControl
from ui.parameters.plane_inference import PlaneHeight
from ui.selection.inference import front_details
from ui.parameters.reference_steps import ReferenceStep
from ui.selection.area_pick import marks
from core.units import LITERAL, UNITS
from ui.viewport.manipulator import Handle
from ui.editor import label
from ui.parameters.placement import PlacementControls
from ui.catalog import GEOMETRY_COMMANDS
from ui.task import Task


class GeometryTask(StationControl,Task):
    def __init__(self,window,kind,uid=None,*,route=""):
        super().__init__(window,kind,uid)
        self.steps={}
        self._applied_filter = None
        self.original_filter=window.filter.currentData()
        records=index(self.d.design[self.d.target]["features"])
        current=records.get(uid,{})
        self.original=current.get("args",{})
        self.datum=kind.split("_")[-1]
        opening=getattr(window,"_opening",None)
        from_plane=self.datum=="plane" and opening and opening[0] in ("plane","offsetplane")
        selected=window.view.selected if not uid else ""
        body,_,sub=selected.partition(":")
        self.entries=[]
        for key in records:
            if key==uid:
                break
            if key in self.d.active.shapes:
                self.entries.append((key,records[key]["name"]))
        self.entries.reverse()
        shapes=self.d.active.shapes
        self.last_sources={}
        defaults={"geometry_axis":"Linear edge","geometry_plane":"Normal to curve",
                  "geometry_point":"Midpoint","geometry_csys":"Normal to curve"}
        method=METHODS[kind][0]
        if body in shapes and (sub.startswith("Edge") or not shapes[body].Faces):
            method=defaults[kind]
            if from_plane and not sub and len(shapes[body].Edges)==1:
                import Part
                if isinstance(shapes[body].Edges[0].Curve,Part.Line):
                    method="Two Lines"
            elif self.datum in ("axis","plane") and sub.startswith("Edge"):
                import Part
                edge=shapes[body].getElement(sub)
                if self.datum=="plane":
                    if isinstance(edge.Curve,Part.Line):
                        method="Two Lines"
                elif isinstance(edge.Curve,(Part.Circle,Part.Ellipse)):
                    method="Circle axis"
                elif not isinstance(edge.Curve,Part.Line):
                    method="Curve tangent"
        if sub.startswith("Face") and body in shapes:
            import Part
            surface=shapes[body].getElement(sub).Surface
            if self.datum=="point":
                method="On face"
            elif self.datum=="axis" and isinstance(surface,Part.Plane):
                method="Intersection of planes"
            elif self.datum in ("plane","csys") and not isinstance(surface,Part.Plane):
                method="Tangent to face"
        if route in METHODS[kind]:
            method=route
        if route or uid or from_plane:
            self.heading.setText(("Edit " if uid else "")+TITLES[self.datum])
        default_name=(datum_methods.next_name(self.d,"plane") if from_plane else
                      GEOMETRY_COMMANDS[kind]+" "+str(1+sum(r["op"]==kind for r in records.values())))
        self.field("name",current.get("name",default_name))
        self.mode=self.field("method",self.original.get("method",method),METHODS[kind])
        datum_methods.setup(self,self.mode,geometry=True)
        for box in (self.fields["name"],self.mode):
            row,_=self.form.getWidgetPosition(box)
            old=self.form.takeRow(row)
            old.labelItem.widget().hide()
            old.labelItem.widget().deleteLater()
            self.form.insertRow(row,box)
        available=[("","Select feature")]+self.entries
        default=body if body in dict(self.entries) else self.entries[0][0] if self.entries and not route else ""
        self.field("source",self.original.get("source",default),available)
        self.field("face","",[])
        self.field("edge","",[])
        self.field("second",self.original.get("second",""),available)
        self.field("edge2","",[],text="Second edge")
        location = "Distance" if route in ON_CURVE or self.datum=="point" else "Fraction"
        self.field("location",self.original.get("location",location),LOCATIONS,text="Location")
        self.field("station_point",self.original.get("station_point",""),
                   [("","Select point")]+window.frame_options("point",uid),text="Point")
        self.field("point_offset",self.original.get("point_offset",0),text="Distance from point")
        self.field("percent",self.original.get("percent",50),text="Percent")
        self.field("parameter",self.original.get("parameter",0),text="Parameter")
        self.field("curve_direction",self.original.get("curve_direction","Tangent"),
                   DIRECTIONS + (PLANE_DIRECTIONS if self.datum=="plane" else ()),
                   text={"plane":"Plane normal","axis":"Axis direction","csys":"Z direction"}.get(self.datum,"Direction"))
        self.field("frenet",self.original.get("frenet",False),text="Use curve normal for X")
        for k,value,label_text in (("plane","ABS.XY","Reference plane"),("end_plane","ABS.YZ","Second plane"),
                ("axis","ABS.X","X direction"),("origin","","Origin")):
            category={"end_plane":"plane","origin":"point"}.get(k,k)
            opts=window.frame_options(category,uid)
            if k=="origin":
                opts.insert(0,("","Plane origin"))
            if k=="plane" and method=="Offset from datum":
                opts.insert(0,("","Select a reference"))
                value=selected if selected in dict(opts) else ""
            if k=="plane" and method=="Intersection of planes" and sub.startswith("Face"):
                try:
                    value=window.face_support(selected)
                except ValueError:
                    pass
            self.field(k,self.original.get(k,value),opts,text=label_text)
        for k,value,title in (("fraction",.5,"Fraction"),("station",0 if route else 5,"Distance · "+self.d.units),
                ("last",False,"From end"),("u",.5,"U fraction"),("v",.5,"V fraction"),
                ("angle",45,"Angle"),("reverse",False,"Reverse direction"),("offset",0,"Normal offset")):
            self.field(k,self.original.get(k,value),text=title)
        if self.datum=="plane":
            self.offset_height=PlaneHeight(self)
            self.offset_choice=QCheckBox("Offset")
            self.offset_choice.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
            self.offset_choice.setChecked("offset" in self.original)
            self.offset_choice.toggled.connect(self.input_changed)
            self.offset_choice.toggled.connect(self.show_offset)
            self.form.insertRow(self.form.getWidgetPosition(self.fields["offset"])[0],self.offset_choice)
        if not uid:
            self.field("associative",True,text="Associative")
        self.placement=None
        if self.datum=="csys":
            self.placement=PlacementControls(self)
            self.placement.history=[[step] for step in self.original.get("motions",[])]
            self.form.addRow(self.placement)
        self.hint=label("")
        self.hint.setWordWrap(True)
        self.form.addRow(self.hint)
        for key,title in (("source","Feature"),("face","Face"),("edge","Curve"),("second","Second"),
                          ("edge2","Curve 2"),("plane","Plane"),("end_plane","Plane 2"),
                          ("axis","X direction"),("origin","Origin"),("station_point","Point")):
            box=self.fields[key]
            position,_=self.form.getWidgetPosition(box)
            old=self.form.takeRow(position)
            old.labelItem.widget().hide()
            old.labelItem.widget().deleteLater()
            step=ReferenceStep(key,title,box,self.arm,self.clear_pick,required=key!="origin")
            self.steps[key]=step
            self.form.insertRow(position,step,box)
            box.activated.connect(lambda _,key=key:self.picked(key))
        dimension_inputs.setup(self)
        self.update_choices(True)
        if sub and body in shapes and (not route or sub.startswith("Edge") and method in EDGES
                                       or sub.startswith("Face") and method in FACES):
            self.take(selected)
        self.use_filter()

    def start(self):
        super().start()
        self.arm(self.first_pick())

    def show_offset(self, enabled):
        if enabled:
            self.offset_height.expand()
        else:
            self.offset_height.restore()

    def first_pick(self):
        method=self.value("method")
        if method=="Two Lines" and self.value("edge") and not self.value("edge2"):
            return "edge2"
        if method in ON_CURVE and self.value("location") in ("Through point","Nearest point") and self.value("edge"):
            return "station_point"
        if method in EDGES:
            return "edge"
        if method in FACES:
            return "face"
        if method in PLANES:
            return "plane"
        return "source"

    def selection_types(self,key):
        if key in ("origin","station_point"):
            return ("point",)
        if key in ("plane","end_plane"):
            return ("plane","face")
        if key=="axis":
            return ("axis","direction")
        if key in ("edge","edge2"):
            if self.value("method") in ON_CURVE:
                return ("curve","edge","feature","point")
            return ("curve","edge","feature")
        if key=="face":
            return ("face",)
        return ("feature","curve","edge","body","sheet","solid")

    def eventFilter(self,obj,event):
        if event.type() == QEvent.FocusIn:
            return False
        return super().eventFilter(obj,event)

    def use_filter(self):
        m=self.value("method")
        k=self.active
        kind=("point" if k in ("station_point","origin") else "all" if k in ("plane","end_plane","source","second")
              else "axis" if k=="axis" else "face" if m in FACES else "edge" if m in EDGES else "all")
        if m=="Offset from datum":
            kind="plane"
        if kind=="edge" and m in ON_CURVE and self.value("edge"):
            kind="station"
        if self._applied_filter != (m,k,kind):
            self._applied_filter=(m,k,kind)
            if kind=="station":
                self.window.filters.restore({"edge":set(),"point":set()})
            else:
                self.window.set_filter(kind)

    def graphics_candidates(self,candidates,pos):
        if self.value("method")=="Two Lines" and self.window.view.pick_filter=="edge":
            return front_details(self.window.view,pos,self.d.active.shapes)[0]
        if self.value("method") in ON_CURVE and self.active=="edge" and self.value("edge"):
            points=[uid for uid in candidates if self.fields["station_point"].findData(uid)>0]
            if points:
                return points
        return candidates

    def arm(self,key):
        self.active=key
        for field, step in self.steps.items():
            step.active(key==field)
        self.use_filter()
        if key in self.steps:
            self.window.prompt.setText(self.steps[key].pick.accessibleName())

    def clear_pick(self,key):
        box=self.fields[key]
        box.setCurrentIndex(box.findData(""))
        self.arm(key)

    def picked(self,key):
        method=self.value("method")
        if key=="source" and method in EDGES and not self.value("edge"):
            self.arm("edge")
        elif key=="source" and method in FACES:
            self.arm("face")
        elif key in ("source","edge") and method in EDGE_PAIRS:
            self.arm("edge2")
        elif key=="plane" and method in ("Two planes midway","Intersection of planes"):
            self.arm("end_plane")
        elif key=="plane" and method=="Plane and direction":
            self.arm("axis")
        elif key in ("source","edge") and method in ON_CURVE and self.value("location") in ("Through point","Nearest point"):
            self.arm("station_point")

    def input_changed(self,*args):
        if not self.building and self.sender() is self.mode:
            if datum_methods.change(self,self.value("method")):
                return
        super().input_changed(*args)
        if not self.building and self.sender() in (self.mode,self.fields["location"]):
            self.arm(self.first_pick())
        if not self.building and self.sender() is self.fields["curve_direction"] and self.datum=="plane":
            direction=self.value("curve_direction")
            self.arm(("plane" if direction=="Relative to object" else "axis") if direction in PLANE_DIRECTIONS
                     else self.first_pick())

    def update_choices(self,initial=False):
        m=self.value("method")
        curve=m in ON_CURVE
        location=self.value("location")
        point=curve and location in ("Through point","Nearest point")
        direction=self.value("curve_direction") if curve and self.datum=="plane" else ""
        extra_axis=direction in PLANE_DIRECTIONS and direction!="Relative to object"
        self.steps["axis"].setText("Vector" if extra_axis else "X direction")
        show_offset=self.datum in ("plane","csys")
        if self.datum=="plane":
            self.form.setRowVisible(self.offset_choice,m=="Two Lines")
            show_offset=m!="Two Lines" or self.offset_choice.isChecked()
            title="Distance" if m in ("Two Lines","Offset from datum","Planar face") else "Normal offset"
            self.form.labelForField(self.fields["offset"]).setText(title)
        for key,test in (("source",m in FACES|EDGES or m=="Body centroid"),
                        ("face",m in FACES),("edge",m in EDGES),("second",m in EDGE_PAIRS),
                        ("edge2",m in EDGE_PAIRS),("plane",m in PLANES or direction=="Relative to object"),
                        ("end_plane",m in ("Intersection of planes","Two planes midway")),
                        ("axis",m=="Plane and direction" or extra_axis),("origin",m=="Plane and direction"),
                        ("u",m in ("Tangent to face","On face")),("v",m in ("Tangent to face","On face")),
                        ("angle",m=="At angle along edge"),("last",m=="Endpoint" or curve and not point and location!="Parameter"),
                        ("fraction",m=="Curve parameter" or curve and location=="Fraction"),
                        ("station",curve and location=="Distance"),("location",curve),
                        ("parameter",curve and location=="Parameter"),("percent",curve and location.endswith("%")),
                        ("station_point",point),("point_offset",point),("curve_direction",curve and self.datum!="point"),
                        ("frenet",curve and self.datum=="csys" and self.value("curve_direction")=="Tangent"),
                        ("offset",show_offset),
                        ("reverse",self.datum!="point")):
            self.show_field(key,test)
        for owner,key in (("source","face"),("source","edge"),("second","edge2")):
            fid=self.value(owner)
            if self.last_sources.get(key)==fid or not self.form.isRowVisible(self.fields[key]):
                continue
            self.last_sources[key]=fid
            box=self.fields[key]
            box.blockSignals(True)
            box.clear()
            box.addItem("Choose "+("face" if key=="face" else "edge"),"")
            if fid in self.d.active.shapes:
                for token,name in choices(self.d.active.shapes[fid],key=="face"):
                    box.addItem(name,token)
            if initial and self.original.get(key):
                original=self.original[key]
                n=box.findData(original)
                if n<0:
                    box.addItem("Missing · reselect",original)
                    n=box.count()-1
                box.setCurrentIndex(n)
            elif box.count()==2 and len(self.d.active.shapes[fid].Faces if key=="face" else self.d.active.shapes[fid].Edges)==1:
                box.setCurrentIndex(1)
            box.blockSignals(False)
        for step in self.steps.values():
            step.sync()
        self.hint.setText("Pick a face or edge on an earlier feature." if not curve else
                          "Select a curve and a point. A signed distance shifts the station along the curve." if point else
                          "Select an edge or a single curve. From end measures back from its last point.")
        self.hint.setVisible(m not in ("Two Lines","Offset from datum"))
        if self.datum=="plane":
            self.mark_lines(m)
        if curve and self.value("source") in self.d.active.shapes and self.value("edge"):
            try:
                edge=edge_by_token(self.d.active.shapes[self.value("source")],self.value("edge"))
                length=edge.Length/UNITS[self.d.units][0]
                self.hint.setText(f"Length {length:.7g} {self.d.units}   ·   Parameter {edge.FirstParameter:.6g} – {edge.LastParameter:.6g}")
            except (ValueError,RuntimeError):
                pass

    def mark_lines(self,method):
        """Convert the current pair of exact tokens to transient display indices."""
        picked=[]
        if method=="Two Lines":
            for owner,slot in (("source","edge"),("second","edge2")):
                uid,token=self.value(owner),self.value(slot)
                shape=self.d.active.shapes.get(uid)
                if not token or shape is None:
                    continue
                try:
                    edge=edge_by_token(shape,token)
                    for index,candidate in enumerate(shape.Edges,1):
                        if candidate.isSame(edge):
                            picked.append(f"{uid}:Edge{index}")
                            break
                except (ValueError,RuntimeError):
                    # Model validation reports an unresolved edge. Never mark a substitute.
                    pass
        self.window.view.selection_marks=marks(self.window,picked)

    def take(self,uid):
        body,_,sub=uid.partition(":")
        method=self.value("method")
        if method in ON_CURVE and self.fields["station_point"].findData(uid)>0:
            if self.value("location") not in ("Through point","Nearest point"):
                self.set_value("location","Through point")
            self.set_value("station_point",uid)
            self.arm("station_point" if self.value("edge") else "edge")
            return
        if self.active in ("plane","end_plane","axis","origin") or method in PLANES and method!="At angle along edge":
            ref=self.active if self.active in ("plane","end_plane","axis","origin") else "plane"
            try:
                key=self.window.face_support(uid) if sub.startswith("Face") else uid
                if self.set_value(ref,key):
                    self.picked(ref)
                    return
            except ValueError:
                pass
        if body not in dict(self.entries):
            return
        second=self.active in ("second","edge2") and method in EDGE_PAIRS
        source="second" if second else "source"
        shape=self.d.active.shapes[body]
        try:
            if sub and method in FACES|EDGES:
                prefix="Face" if method in FACES else "Edge"
                count=len(shape.Faces if method in FACES else shape.Edges)
                if not sub.startswith(prefix) or not sub[4:].isdecimal() or not 1<=int(sub[4:])<=count:
                    raise ValueError("Select a compatible face or edge on the source")
            self.set_value(source,body)
            self.update_choices()
            if sub.startswith("Face") and method in FACES:
                if not self.set_value("face",face_token(shape,sub)):
                    raise ValueError("Choose a different support face")
            if sub.startswith("Edge") and method in EDGES:
                if not self.set_value("edge2" if second else "edge",edge_token(shape,sub)):
                    raise ValueError("Choose an unambiguous edge")
                self.picked("edge2" if second else "edge")
            elif not sub:
                if method in EDGES and len(shape.Edges)!=1:
                    self.clear_pick("edge2" if second else "edge")
                    raise ValueError("This feature has several edges. Pick the required edge")
                self.picked(source)
            if not self.building and not self.change:
                self.input_changed()
        except (ValueError,RuntimeError) as exc:
            self.invalid(exc)

    def prepare(self):
        self.update_choices()
        self.use_filter()
        args={k:self.value(k) for k,w in self.fields.items() if k not in ("name","associative") and self.form.isRowVisible(w)}
        if args["method"] in EDGES and (not args.get("edge") or args["method"] in EDGE_PAIRS and not args.get("edge2")):
            if args["method"]=="Two Lines":
                raise ValueError("Select two straight edges.")
            raise ValueError("Select a curve or a specific edge")
        if args["method"] in FACES and not args.get("face"):
            raise ValueError("Select a face")
        params=self.d.meta["parameters"]
        args,updated,self.assigned=declare(params,self.kind,args)
        if updated is not None:
            params=updated
        if self.placement:
            args["motions"]=motions(params,self.placement.motions())
        change=self.d.plan_feature(self.kind,self.value("name"),args,self.uid,parameters=params)
        self.curve_args=args
        if not self.uid and not self.value("associative"):
            frame=change.model.parts[self.d.target].frames[change.uid]
            return self.d.prepare(self.datum,self.value("name"),mode="frozen",fixed_frame=frame,parameters=params)
        return change

    def after_commit(self,uid,close):
        if not close:
            self.building=True
            for field,value in self.assigned.items():
                self.set_value(field,value)
            if self.placement:
                self.placement.clear()
                if self.uid:
                    saved=index(self.d.design[self.d.target]["features"])[uid]["args"]
                    self.placement.history=[[step] for step in saved.get("motions",[])]
                    self.placement.describe()
            self.building=False
        super().after_commit(uid,close)

    def preview(self,change):
        super().preview(change)
        self.bind_station(self.curve_args,change)
        if (self.datum=="plane" and self.value("method") in ("Planar face","Two Lines","Offset from datum")
                and "offset" in self.curve_args and LITERAL.fullmatch(self.fields["offset"].text())):
            frame=change.model.parts[self.d.target].frames[change.uid]
            distance=change.result.quantities.read(self.curve_args["offset"],"length")
            axis=frame.offset((0,0,-distance),ZERO)
            self.window.view.handle=Handle("translate",axis,distance)
        if self.placement:
            v=self.window.view
            v.triad=None
            if self.placement.automatic.isChecked():
                self.placement.triad.bind(change.model.parts[self.d.target].frames[change.uid],change.uid)
                v.triad=self.placement.triad
            v.update()

    def adjust(self,value):
        view=self.window.view
        if self.datum=="plane" and isinstance(view.moving or view.handle,Handle):
            self.set_value("offset",format(value/UNITS[self.d.units][0],".12g"))
        else:
            super().adjust(value)

    def status(self,change):
        f=change.model.parts[self.d.target].frames[change.uid]
        xyz=", ".join(f"{n/UNITS[self.d.units][0]:.5g}" for n in f.o)
        return f"Origin ({xyz}) {self.d.units}"

    def dispose(self):
        self.window.view.handle=None
        self.window.view.triad=None
        if self.datum=="plane":
            self.window.view.selection_marks=()
            self.offset_height.restore()
        self.window.set_filter(self.original_filter)
