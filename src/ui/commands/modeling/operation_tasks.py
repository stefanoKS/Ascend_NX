"""Select individual occurrences for promotion and parent-level cutting."""
from assembly import operations
from core.design import index
from ui.editor import label
from ui.task import Task


class OperationTask(Task):
    def __init__(self,w,kind,uid=None):
        super().__init__(w,kind,uid if kind=="assembly_cut" else None,apply=False)
        d=self.d
        graph=d.design
        p=graph[d.target]
        current=index(p.get("cuts",[])).get(self.uid,{})
        eligible={r["id"]:r for r in p["components"] if r["id"] in d.active.poses and not graph[r["definition"]]["components"]}
        self.eligible=eligible
        chosen=set(w.selected_ids())|{w.selected_id()}
        if kind!="assembly_cut":
            options=[("","Choose a component")]+[(cid,c["name"]) for cid,c in eligible.items()]
            self.field("component",w.selected_id(),options)
            if kind=="promote_body":
                self.field("name","").setPlaceholderText("Automatic definition name")
                self.field("follow_output",True,text="Follow later source machining")
                self.form.addRow(label("Create a linked body for this occurrence. Other uses of the original part stay unchanged."))
                self.form.addRow(label("Clear Follow to keep the selected source feature as the input. Edits to that feature still update this body."))
            else:
                self.form.addRow(label("Return this occurrence to the master definition. Remove any assembly cuts first."))
            return
        self.field("name",current.get("name","Assembly cut "+str(len(p.get("cuts",[]))+1)))
        cutters=[(k,r["name"]) for k,r in d.active.outputs.items() if d.active.shapes[k].Solids]
        default=w.selected_id() if w.selected_id() in dict(cutters) else cutters[-1][0] if cutters else ""
        self.field("tool",current.get("tool",default),[("","Choose a solid")]+cutters,text="Cutting body")
        self.field("construction",not current or "prior" in current,text="Hide and mark tool as construction")
        if not current:
            self.field("follow_output",True,text="New promotions follow later source machining")
        self.form.addRow(label("Target components","heading"))
        self.members={}
        for cid,c in eligible.items():
            part=d.model.parts[c["definition"]]
            bodies=[(k,r["name"]) for k,r in part.outputs.items() if part.shapes[k].Solids and not r.get("construction")]
            if not bodies:
                continue
            if current:
                selected=any(row["component"]==cid for row in current["targets"])
            else:
                selected=cid in chosen
            self.field(cid,selected,text=c["name"]).setEnabled(not current)
            self.members[cid]=[key for key,_ in bodies]
            if len(bodies)>1:
                self.field("body"+cid,"",[("","Choose output")]+bodies,text="Body")
        self.form.addRow(label("Only selected occurrences receive the cut. Their source definitions and all other uses remain unchanged."))

    def take(self,path):
        if self.kind=="assembly_cut" and path.partition(":")[0] in self.d.active.shapes:
            self.set_value("tool",path.partition(":")[0])
            return
        part=path.split("@")[0]
        if part.rpartition("/")[0]!=self.d.work:
            return
        cid=part.split("/")[-1]
        if self.kind=="assembly_cut":
            if not self.uid and cid in self.members:
                self.set_value(cid,not self.value(cid))
        elif cid in self.eligible:
            self.set_value("component",cid)

    def prepare(self):
        if self.kind=="promote_body":
            return operations.promote(self.d,self.value("component"),self.value("name").strip(),
                follow_output=self.value("follow_output"))
        if self.kind=="restore_component":
            return operations.restore(self.d,self.value("component"))
        targets={}
        for cid,choices in self.members.items():
            active=self.value(cid)
            key="body"+cid
            self.show_field(key,active and not self.uid)
            if active:
                targets[cid]=self.value(key) if key in self.fields else choices[0]
        return operations.cut(self.d,self.value("name"),self.value("tool"),targets,
                              construction=self.value("construction"),uid=self.uid,
                              follow_output=not self.uid and self.value("follow_output"))

    def status(self,c):
        if self.kind=="assembly_cut":
            return f"{sum(bool(self.value(k)) for k in self.members)} selected components · original parts preserved"
        return "Definition updated at the current location"
