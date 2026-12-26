"""Datum operations using exact faces, edges, curves and earlier reference geometry."""

from core.geometry_datums import METHODS,EDGES,FACES,PLANES,choices,face_token,edge_token
from core.design import index
from core.dimension_inputs import declare,motions
from ui.parameters import dimension_inputs
from core.units import UNITS
from ui.editor import button,row,label
from ui.parameters.placement import PlacementControls
from ui.catalog import GEOMETRY_COMMANDS
from ui.task import Task


class GeometryTask(Task):
    def __init__(self,window,kind,uid=None):
        super().__init__(window,kind,uid)
        self.original_filter=window.filter.currentData()
        records=index(self.d.design[self.d.target]["features"])
        current=records.get(uid,{})
        self.original=current.get("args",{})
        self.datum=kind.split("_")[-1]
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
            if self.datum=="axis" and sub.startswith("Edge"):
                import Part
                edge=shapes[body].getElement(sub)
                if isinstance(edge.Curve,(Part.Circle,Part.Ellipse)):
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
        self.field("name",current.get("name",GEOMETRY_COMMANDS[kind]+" "+str(1+sum(r["op"]==kind for r in records.values()))))
        self.field("method",self.original.get("method",method),METHODS[kind])
        available=[("","Select feature")]+self.entries
        default=body if body in dict(self.entries) else self.entries[0][0] if self.entries else ""
        self.field("source",self.original.get("source",default),available)
        self.field("face","",[])
        self.field("edge","",[])
        self.field("second",self.original.get("second",""),available)
        self.field("edge2","",[],text="Second edge")
        self.form.addRow(row(button("Pick source",lambda:self.arm("source")),button("Pick second",lambda:self.arm("second"))))
        for k,value,label_text in (("plane","ABS.XY","Reference plane"),("end_plane","ABS.YZ","Second plane"),
                ("axis","ABS.X","X direction"),("origin","","Origin")):
            category={"end_plane":"plane","origin":"point"}.get(k,k)
            opts=window.frame_options(category,uid)
            if k=="origin":
                opts.insert(0,("","Plane origin"))
            if k=="plane" and method=="Intersection of planes" and sub.startswith("Face"):
                try:
                    value=window.face_support(selected)
                except ValueError:
                    pass
            self.field(k,self.original.get(k,value),opts,text=label_text)
        for k,value,title in (("fraction",.5,"Fraction"),("station",5,"Distance along"),
                ("last",False,"From end"),("u",.5,"U fraction"),("v",.5,"V fraction"),
                ("angle",45,"Angle"),("reverse",False,"Reverse direction"),("offset",0,"Normal offset")):
            self.field(k,self.original.get(k,value),text=title)
        self.placement=None
        if self.datum=="csys":
            self.placement=PlacementControls(self)
            self.placement.history=[[step] for step in self.original.get("motions",[])]
            self.form.addRow(self.placement)
        self.form.addRow(label("Pick a face or edge on an earlier feature. Fractions range from 0 to 1."))
        dimension_inputs.setup(self)
        self.update_choices(True)
        if sub and body in shapes:
            self.take(selected)
        self.use_filter()

    def use_filter(self):
        m=self.value("method")
        self.window.set_filter("face" if m in FACES else "edge" if m in EDGES else "all")

    def arm(self,key):
        self.active=key
        self.use_filter()
        self.window.display()
        self.window.prompt.setText("Select a face, edge or source in the work part")

    def update_choices(self,initial=False):
        m=self.value("method")
        for key,test in (("source",m in FACES|EDGES or m=="Body centroid"),
                        ("face",m in FACES),("edge",m in EDGES),("second",m=="Intersection"),
                        ("edge2",m=="Intersection"),("plane",m in PLANES),
                        ("end_plane",m in ("Intersection of planes","Two planes midway")),
                        ("axis",m=="Plane and direction"),("origin",m=="Plane and direction"),
                        ("u",m in ("Tangent to face","On face")),("v",m in ("Tangent to face","On face")),
                        ("angle",m=="At angle along edge"),("last",m in ("Endpoint","Along curve","Normal to curve","Curve tangent")),
                        ("fraction",m in ("Curve parameter","Normal to curve","Curve tangent")),
                        ("station",m=="Along curve"),("offset",self.datum in ("plane","csys")),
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
            elif box.count()==2:
                box.setCurrentIndex(1)
            box.blockSignals(False)

    def take(self,uid):
        body,_,sub=uid.partition(":")
        method=self.value("method")
        if self.active in ("plane","end_plane","axis","origin") or method in PLANES and method!="At angle along edge":
            ref=self.active if self.active in ("plane","end_plane","axis","origin") else "plane"
            try:
                key=self.window.face_support(uid) if sub.startswith("Face") else uid
                if self.set_value(ref,key):
                    self.active="end_plane" if ref=="plane" else ""
                    return
            except ValueError:
                pass
        if body not in dict(self.entries):
            return
        second=self.active in ("second","edge2") and method=="Intersection"
        source="second" if second else "source"
        self.set_value(source,body)
        shape=self.d.active.shapes[body]
        self.update_choices()
        try:
            if sub.startswith("Face") and method in FACES:
                if not self.set_value("face",face_token(shape,sub)):
                    raise ValueError("Choose a different support face")
            if sub.startswith("Edge") and method in EDGES:
                if not self.set_value("edge2" if second else "edge",edge_token(shape,sub)):
                    raise ValueError("Choose an unambiguous edge")
                if method=="Intersection":
                    self.active="second"
        except (ValueError,RuntimeError) as exc:
            self.invalid(exc)

    def prepare(self):
        self.update_choices()
        self.use_filter()
        args={k:self.value(k) for k,w in self.fields.items() if k!="name" and self.form.isRowVisible(w)}
        params=self.d.meta["parameters"]
        args,updated,self.assigned=declare(params,self.kind,args)
        if updated is not None:
            params=updated
        if self.placement:
            args["motions"]=motions(params,self.placement.motions())
        return self.d.plan_feature(self.kind,self.value("name"),args,self.uid,parameters=params)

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
        if self.placement:
            v=self.window.view
            v.triad=None
            if self.placement.automatic.isChecked():
                self.placement.triad.bind(change.model.parts[self.d.target].frames[change.uid],change.uid)
                v.triad=self.placement.triad
            v.update()

    def status(self,change):
        f=change.model.parts[self.d.target].frames[change.uid]
        xyz=", ".join(f"{n/UNITS[self.d.units][0]:.5g}" for n in f.o)
        return f"Origin ({xyz}) {self.d.units}"

    def dispose(self):
        self.window.view.triad=None
        self.window.set_filter(self.original_filter)
