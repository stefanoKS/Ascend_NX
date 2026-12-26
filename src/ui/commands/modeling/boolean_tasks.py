"""Multi-body operations and transient, pickable Unite partitions."""

from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QListWidget, QListWidgetItem,
                               QAbstractItemView)
from modeling.boolean_regions import partition,resolve,retained
from ui.editor import button,row
from ui.selection.selections import ObjectList


class RegionList(QWidget):
    changed = Signal()

    def __init__(self,values):
        super().__init__()
        self.cells = []
        self.key = None
        self.refs = values
        self.ids = {}
        self.issue = ""
        panel = QVBoxLayout(self)
        panel.setContentsMargins(0,0,0,0)
        self.list = box = QListWidget()
        box.setAccessibleName("Boolean regions and volumes in cubic millimetres")
        box.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        box.setFixedHeight(112)
        box.itemChanged.connect(self._changed)
        panel.addWidget(box)
        panel.addWidget(button("Clear Selection",lambda:self.set_value([])))

    def _changed(self,_):
        chosen = [i for i in range(self.list.count()) if self.list.item(i).checkState()==Qt.Checked]
        try:
            self.refs = [self.cells[i].witness() for i in chosen]
            self.issue = ""
        except ValueError as exc:
            self.issue = str(exc)
        self.changed.emit()

    def value(self):
        if self.issue:
            raise ValueError(self.issue)
        return self.refs

    def set_value(self,refs,*,notify=True):
        self.refs = refs
        self.issue = ""
        try:
            selected = resolve(self.cells,refs)
        except ValueError as exc:
            self.issue = str(exc)
            selected = set()
        with QSignalBlocker(self.list):
            for i in range(self.list.count()):
                self.list.item(i).setCheckState(Qt.Checked if i in selected else Qt.Unchecked)
        if notify:
            self.changed.emit()
        return not self.issue

    def load(self,args,shapes):
        key = (args["target"],args["tool"],*args.get("tools",[]))
        if self.key==key:
            return
        self.cells = []
        self.ids = {}
        self.key = None
        self.list.clear()
        self.cells = partition(args,shapes)
        with QSignalBlocker(self.list):
            for i,r in enumerate(self.cells):
                label = f"{r.role} {i+1}  ·  {r.solid.Volume:,.4g} mm³"
                item = QListWidgetItem(label,self.list)
                item.setFlags(item.flags()|Qt.ItemIsUserCheckable)
                self.ids[f"Region {i+1} ({r.role})"] = i
        self.key = key
        self.set_value(self.refs,notify=False)

    def toggle(self,label,remove=False):
        if label not in self.ids:
            return False
        idx = self.ids[label]
        box = self.list.item(idx)
        self.list.setCurrentItem(box)
        box.setCheckState(Qt.Unchecked if remove or box.checkState()==Qt.Checked else Qt.Checked)
        return True


def split(p):
    p.boolean_options = v = p.args
    p.args = {"boolean":v["boolean"]}
    if not p.uid:
        chosen = [uid for uid in p.window.selected_ids() if uid in p.eligible
                  and uid in p.d.active.shapes and p.d.active.shapes[uid].Faces]
        if len(chosen)>=2:
            v["target"],v["tool"],*extra = chosen
            v["tools"] = extra
    p.show_operands = False


def _arm(p,key):
    p.active = key
    p.show_operands = True
    p.window.set_filter("body")
    p.window.display()
    p.window.prompt.setText("Select a body in the view. Use Show Result to finish selecting.")


def _result(p):
    p.show_operands = False
    p.set_value("show_regions",False)
    p.refresh()


def _regions(p,on):
    if on:
        p.show_operands = False
        p.window.set_filter("body")
        if not p.building:
            p.refresh()


def mount(p):
    v = p.boolean_options
    sh = p.d.active.shapes
    eligible = [uid for uid in reversed(p.eligible) if uid in sh and sh[uid].Faces]
    eligible.sort(key=lambda uid:uid not in p.d.active.outputs)
    choices = [(uid,p.entries[uid]["name"]) for uid in eligible]

    def flag(key,label,default=False):
        return p.field(key,v.get(key,default),text=label)

    for key,name in (("target","Target"),("tool","Tool")):
        p.field(key,v.get(key,""),[("","Select Body"),*choices],text="Body")
        p.form.addRow(row(button("Select Body",lambda k=key:_arm(p,k)),
                          button("Clear",lambda k=key:p.set_value(k,""))))
        more = key+"s"
        initial = v.get(more,[])
        flag("more_"+more,"Additional "+name+" Bodies",bool(initial))
        p.field(more,initial,widget=ObjectList(choices,initial),text="Bodies")
        setattr(p,"add_"+more,button("Select More",lambda k=more:_arm(p,k)))
        p.form.addRow(getattr(p,"add_"+more))
    p.form.addRow(button("Show Result",lambda:_result(p)))
    flag("define_regions","Define Regions").toggled.connect(lambda on:_regions(p,on))
    flag("separate_regions","Separate Target and Tool Regions")
    for key in ("region","target","tool","shared"):
        name = "Body" if key=="region" else key.title()
        p.field(key+"_mode",v.get(key+"_mode","Remove"),("Remove","Keep"),text=name+" Regions")
    flag("show_regions","Select Regions in View",True).toggled.connect(lambda on:_regions(p,on))
    refs = v.get("regions",[])
    p.region_list = RegionList(refs)
    p.field("regions",refs,widget=p.region_list,text="Regions")
    flag("retain_target","Keep Target")
    flag("retain_tool","Keep Tool")
    flag("separate_groups","Allow Separate Groups",not p.uid)
    flag("reverse_cut","Reverse Sheet Cut")
    flag("convert_sew","Convert to Sew Feature")
    p.field("tolerance",v.get("tolerance","0.01 mm"),text="Sew Tolerance")
    p.option_groups = [("target","Target",True),("tool","Tool",True),
                       ("define_regions","Region",True),("retain_target","Settings",True)]


def take(p,uid):
    key = uid.partition(":")[0]
    if p.region_list.toggle(key):
        return True
    if key not in p.eligible or key not in p.d.active.shapes or not p.d.active.shapes[key].Faces:
        return False
    field = p.active
    if field not in ("target","targets","tool","tools"):
        field = "tool" if p.value("target") and not p.value("tool") else "target"
    if field in ("targets","tools") and not p.fields[field].isHidden():
        if not p.fields[field].add(key):
            p.window.prompt.setText("That body is already selected")
    elif field in ("target","tool"):
        p.set_value(field,key)
        if field=="target" and not p.value("tool"):
            p.active = "tool"
    return True


def arguments(p,args):
    mode = args["boolean"]
    sew = bool(p.uid and p.value("convert_sew"))
    unite = mode=="Unite" and not sew
    selecting = unite and p.value("define_regions")
    separate = selecting and p.value("separate_regions")
    args.update({k:p.value(k) for k in ("target","tool","retain_target","retain_tool")})
    for key,allowed in (("targets",mode!="Unite"),("tools",mode!="Intersect")):
        active = allowed and p.value("more_"+key)
        p.show_field("more_"+key,allowed)
        p.show_field(key,active)
        p.form.setRowVisible(getattr(p,"add_"+key),active)
        if active:
            args[key] = p.value(key)
    sheet_cut = mode=="Subtract" and not sew and any(
        k in p.d.active.shapes and not p.d.active.shapes[k].Solids
        for k in [args["tool"],*args.get("tools",[])])
    shown = dict(define_regions=unite,separate_regions=selecting,region_mode=selecting and not separate,
                 target_mode=separate,tool_mode=separate,shared_mode=separate,
                 regions=selecting,show_regions=selecting,separate_groups=unite and not selecting,
                 convert_sew=bool(p.uid),tolerance=sew,reverse_cut=sheet_cut)
    for k,on in shown.items():
        p.show_field(k,on)
        if on and k not in ("show_regions","regions"):
            args[k] = p.value(k)
    p.region_args = args
    if selecting:
        p.region_list.load(args,p.d.active.shapes)
        args["regions"] = p.region_list.value()
    return args


def review(p):
    return bool(not p.applied and not p.show_operands and hasattr(p,"region_list")
                and p.value("boolean")=="Unite" and p.value("define_regions")
                and not p.value("convert_sew") and p.value("show_regions") and p.region_list.ids)


def scene(p,entries):
    """Replace only the active operands. All other parts keep their poses and colors."""
    if p.applied:
        return entries
    data = getattr(p,"region_args",{})
    if p.show_operands and p.uid:
        previous = next((e for e in entries if e["id"]==p.uid),None)
        if previous:
            out = [e for e in entries if e is not previous]
            seen = {e["id"] for e in out}
            for uid in [data["target"],data["tool"],*data.get("tools",[]),*data.get("targets",[])]:
                if uid not in seen and uid in p.d.active.shapes:
                    out.append({**previous,"id":uid,"feature":uid,"shape":p.d.active.shapes[uid],
                                "preview":False,"pickable":True})
                    seen.add(uid)
            return out
    if not review(p) or not data.get("define_regions"):
        return entries
    group = p.region_list
    inputs = set([data["target"],data["tool"],*data.get("tools",[])])
    skip = inputs | {p.uid}
    scene = [e for e in entries if not(e["path"]==p.d.work and e["feature"] in skip)]
    selected = {i for i in range(group.list.count()) if group.list.item(i).checkState()==Qt.Checked}
    keep = set(retained(group.cells,data,selected))
    colors = {"Target":(.25,.55,.78),"Tool":(.23,.67,.58),"Shared":(.76,.66,.29)}
    for label,i in group.ids.items():
        cell = group.cells[i]
        color = colors[cell.role] if i in keep else (.9,.34,.27)
        scene.append(dict(id=label,path=p.d.work,feature=label,shape=cell.solid,
                          color=color,filter_color=color,preview=False,context=False,
                          opacity=1.0 if i in keep else .58,pickable=True))
    return scene
