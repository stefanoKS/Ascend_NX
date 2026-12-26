"""Inspect mate partners and reuse their placement on a second occurrence."""

from assembly.actions import reuse_constraints
from assembly.constraints.relations import in_parent,category
from core.design import index
from core.topology import display_name
from ui.editor import label
from ui.task import Task
from ui.commands.assembly.constraint_browser import RelatedTask as RelatedTask, direct_member


class ReuseTask(Task):
    def __init__(self,window,uid):
        super().__init__(window,"reuse_constraints",apply=False)
        self.part=self.d.design[self.d.target]
        self.cs={c["id"]:c for c in self.part["components"] if c["id"] in self.d.active.poses}
        self.mates=index(self.part["mates"])
        options=[(cid,c["name"]) for cid,c in self.cs.items()]
        self.field("source",uid if uid in self.cs else "",[("","Choose source")]+options)
        self.field("destination","",[("","Choose other use")]+options,text="Apply to")
        self.form.addRow(label("Reuse placement on another occurrence of the same definition. Select the new references below."))
        for key,m in self.mates.items():
            self.field("use_"+key,not m.get("suppressed"),text=m["name"])
            self.field("target_"+key,m["reference"],[("","Work part")]+options,text="Reference")
            for ref in ("remote","remote2","about"):
                if m.get(ref):
                    title={"remote":"Match","remote2":"Other side","about":"Reference axis"}[ref]
                    self.field(ref+key,"",[],text=title)
        self.owners={}

    def take(self,path):
        cid=direct_member(self.d,path)
        if cid not in self.cs:
            return
        if self.active.startswith("target_"):
            self.set_value(self.active,cid)
        else:
            self.set_value("source" if not self.value("source") else "destination",cid)

    def refs(self,cid,kind):
        pid=self.cs[cid]["definition"] if cid else self.d.target
        names={r["id"]:r["name"] for r in self.d.design[pid]["features"]}
        names.update({k:r["name"] for k,r in self.d.nodes.items()})
        for key in self.d.model.parts[pid].frames:
            if category(self.d.nodes,key)!=kind:
                continue
            uid,_,suffix=key.partition(".")
            yield key,names.get(uid,uid)+(" · "+display_name(suffix) if suffix else "")

    def prepare(self):
        source=self.value("source")
        dest=self.value("destination")
        mapping={}
        for key,m in self.mates.items():
            visible=m["moving"]==source
            self.show_field("use_"+key,visible)
            enabled=visible and self.value("use_"+key)
            self.show_field("target_"+key,enabled)
            parent=self.value("target_"+key)
            params={"reference":parent}
            for ref in ("remote","remote2","about"):
                if not m.get(ref):
                    continue
                k=ref+key
                self.show_field(k,enabled and m["kind"]!="Bond")
                if enabled and self.owners.get(k)!=parent:
                    box=self.fields[k]
                    box.blockSignals(True)
                    box.clear()
                    box.addItem("Choose reference","")
                    for option,title in self.refs(parent,category(self.d.nodes,m[ref])):
                        box.addItem(title,option)
                    if box.findData(m[ref])<0 and parent==m["reference"]:
                        try:
                            in_parent(self.d,parent,m[ref])
                        except (ValueError,KeyError):
                            pass
                        else:
                            box.addItem("Original · "+m[ref].split(".",1)[-1],m[ref])
                    box.setCurrentIndex(max(0,box.findData(m[ref])))
                    box.blockSignals(False)
                    self.owners[k]=parent
                params[ref]=self.value(k)
            if enabled:
                mapping[key]=params
        if not source or not dest:
            raise ValueError("Select two occurrences")
        return reuse_constraints(self.d,source,dest,mapping)

    def status(self,change):
        freedom=change.model.parts[self.d.target].freedom[change.uid]
        return f"Placement ready · {freedom} remaining degrees of freedom"
