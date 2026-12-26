"""Law Extension controls for the shared, floating part command window."""

from PySide6.QtWidgets import QPlainTextEdit

from core.geometry_datums import choices, face_token
from modeling.surface.extension_fit import METHODS
from modeling.surface.extension_law import TYPES
from modeling.surface.law_extension import OPTIONS
from ui.editor import button
from ui.selection.selections import ObjectList
from .law_art import LawChoice
from .law_stations import Stations
from .surface_picks import pick_row


_LAWS = {"length":("distance","end_distance"),
         "angle":("angle","end_angle"),
         "opposite":("opposite","opposite_end")}


def split(p):
    p.law_options = v = OPTIONS | p.args
    p.legacy_extension = bool(p.uid and "reference" not in p.original["args"])
    if not p.uid:
        shape = p.d.active.shapes.get(v["target"])
        if shape is not None and not shape.Faces:
            v["reference"] = "Vector"
    p.args = {k:v[k] for k in ("target","edges")}


def _arms(p, key):
    p.active = key
    if getattr(p,"collector",None):
        if not p.legacy_extension:
            p.collector.arm(key)
            return
        p.collector.update()
    kind = {"supports":"face","target":"all"}.get(key,"curve")
    p.window.set_filter(kind)
    p.window.display()
    p.window.prompt.setText({"supports":"Pick one or more reference faces",
                             "target":"Pick a curve, or select edges on one body"}.get(
                                 key,"Select a curve in the view or navigator"))


def _support_items(p):
    shapes = p.d.active.shapes
    items = {}
    for uid in reversed(p.eligible):
        if uid not in shapes or not shapes[uid].Faces:
            continue
        shape = shapes[uid]
        title = p.entries[uid]["name"]
        items[uid+"|"] = title+" · All faces"
        if len(shape.Faces)<=32:
            for token,caption in choices(shape):
                items[uid+"|"+token] = title+" · "+caption
    return items


def _mount_law(p,prefix):
    v = p.law_options
    start,end = _LAWS[prefix]
    def field(suffix,default,text,options=None,widget=None):
        k = prefix+"_"+suffix
        return p.field(k,v.get(k,default),options,text=text,widget=widget)
    field("law",None,"Law Type",widget=LawChoice(TYPES,v[prefix+"_law"],p.window.tabs.dark))
    p.field(start,v[start],text="Start")
    p.field(end,v.get(end+"_unlocked",v[end]),text="End")
    field("variable","t","Parameter").setToolTip("Local station from 0 to 1 along the selected curve")
    field("equation","15 deg * t" if prefix=="angle" else "3 mm + 5 mm * t","Function")
    field("curve","","Law Curve",p.options("path"))
    field("baseline","","Base Line",p.options("path"))
    field("reverse",False,"Reverse Law Curve")
    values = v.get(prefix+"_stations",[[0,v[start],"Linear"],[100,v[end]]])
    stations = Stations(values)
    field("stations",values,"Values",widget=stations)
    node = prefix+"_node"
    p.fields[node] = stations.value_box
    p.initial[node] = stations.value_box.text()
    stations.pick = button("Pick new location",lambda:pick_station(p,prefix))
    stations.layout().addWidget(stations.pick)
    stations.grid.currentCellChanged.connect(lambda *_:select_station(p,node))


def select_station(p,node):
    grip = getattr(p,"surface_grip",None)
    if grip and node in grip.grips:
        grip.select(node)


def pick_station(p,prefix):
    if not p.change:
        p.window.prompt.setText("Resolve the current preview before picking another station")
        return
    if p.law_picking==prefix:
        p.law_picking=""
        p.refresh()
        return
    p.law_picking=prefix
    if getattr(p,"collector",None):
        p.collector.update()
    p.window.display()
    p.window.prompt.setText("Pick an interior point along the base string")


def place(p,pos):
    if not p.law_picking:
        return False
    from math import degrees
    import Part
    from FreeCAD import Vector
    from core.units import UNITS
    from modeling.surface.law_extension import base_edges
    from modeling.surface.extension_law import law
    from modeling.curve.curve_limits import _station, nearest_on_view
    prefix=p.law_picking
    try:
        if not p.change or p.value(prefix+"_law")!="Multi-transition":
            p.law_picking=""
            raise ValueError("Select Multi-transition and resolve the current preview")
        q=p.change.result.quantities
        shapes=p.d.active.shapes
        args=p.proposed
        edges=base_edges(args,q,shapes)
        at=Vector(*nearest_on_view(Part.Wire(edges),p.window.view.project,pos))
        offset=0.
        distances=[]
        for edge in edges:
            if edge.distToShape(Part.Vertex(at))[0]<1.e-6:
                distances.append(offset+_station(edge,at))
            offset+=edge.Length
        if not distances or max(distances)-min(distances)>1.e-6:
            raise ValueError("Select an unambiguous interior location")
        t=distances[0]/offset
        field=prefix+"_stations"
        existing=[q.read(r[0],None)/100 for r in args[field]]
        if min(abs(t-f) for f in existing)<1.e-6:
            raise ValueError("There is already a station at this location")
        value=law(args,q,shapes,prefix)(t)
        val=degrees(value) if prefix=="angle" else value/UNITS[q.units][0]
        i=sum(x<t for x in existing)
        if not 0<i<len(existing):
            raise ValueError("Choose a location between the two ends")
        p.fields[field].insert_at(i,100*t,f"{val:.12g}")
        p.law_picking=""
        select_station(p,prefix+"_node")
        p.window.prompt.setText("Edit the new station value or drag its handle")
    except (KeyError,ValueError,RuntimeError,ArithmeticError,Part.OCCError) as exc:
        p.window.prompt.setText(str(exc))
    if getattr(p,"collector",None):
        p.collector.update()
    return True


def mount(p):
    p.law_picking=""
    v = p.law_options
    def field(k,text,choices=None):
        if k in ("reference", "side"):
            return p.field(k, v[k], text=text, widget=LawChoice(choices, v[k], p.window.tabs.dark))
        return p.field(k,v[k],choices,text=text)
    if p.legacy_extension:
        p.field("legacy_fit",True,text="Keep original boundary fit")
    reference = field("reference","Type",("Faces","Vector"))
    form = p.form
    type_row = form.takeRow(reference)
    form.insertRow(form.getWidgetPosition(p.fields["target"])[0],type_row.labelItem.widget(),reference)
    form.labelForField(p.fields["target"]).setText("Base Curve")
    p.fields["edges"].setFixedHeight(50)
    if isinstance(p.fields["edges"], QPlainTextEdit):
        p.fields["edges"].setTabChangesFocus(True)
    p.fields["edges"].setPlaceholderText("Pick edges, or leave blank for a free curve")
    p.fields["edges"].setToolTip("Use a side name or an XYZ point on each selected edge")
    p.law_curve_button = button("Select Curve",lambda:_arms(p,"target"))
    p.law_curve_step = pick_row(p,"target","Select Curve",p.law_curve_button,
                                lambda:_arms(p,"target"),values=p.fields["target"])
    form.insertRow(form.getWidgetPosition(p.fields["edges"])[0],p.law_curve_step)
    if not p.legacy_extension:
        field("reverse_base", "Reverse Curve").setToolTip(
            "Swap the start and end of the base curve for all laws. Reverse Direction changes the extension side.")
        p.fields["edges"].setToolTip(
            "Base edges in path order. Typing side names or positions replaces the collection rules.")
    keys = v["support_keys"] or [""]*len(v["tools"])
    selected = [uid+"|"+k for uid,k in zip(v["tools"],keys)]
    items = _support_items(p)
    for token in selected:
        if token not in items:
            owner,key = token.split("|",1)
            items[token] = p.entries.get(owner,{}).get("name","Missing")+" · "+key
    supports = ObjectList(list(items.items()),selected)
    supports.list.setFixedHeight(50)
    supports.menu.setToolTip("If empty, use the adjacent face of the base sheet")
    p.field("supports",selected,text="Reference",widget=supports)
    p.law_face_button = button("Select Face",lambda:_arms(p,"supports"))
    p.law_face_step = pick_row(p,"supports","Select Face",p.law_face_button,
                               lambda:_arms(p,"supports"),values=supports)
    form.addRow(p.law_face_step)
    axes = p.window.frame_options("axis",p.uid)
    field("direction","Vector",axes)
    field("reverse","Reverse Direction")
    field("reverse_normal","Reverse Face Normal")
    _mount_law(p,"length")
    _mount_law(p,"angle")
    field("correction","Angular Correction")
    field("side","Extension Side",("One-sided","Symmetric","Asymmetric"))
    _mount_law(p,"opposite")
    field("spine_method","Spine",("None","Curve","Vector"))
    field("axis","Spine Vector",axes)
    field("path","Spine Curve",p.options("path"))
    field("miter","Miter",("None","Sharp","Blend"))
    field("project","Project Curve onto Face")
    field("merge_faces","Merge Faces If Possible")
    field("lock_ends","Lock End Length and Angle Handles")
    field("join_source","Sew Extension to Source Sheet")
    field("fit_method","Method",METHODS)
    for k,title in (("min_degree","Minimum Degree"),("max_degree","Maximum Degree"),
                    ("degree","Degree"),("segments","Segments"),("max_segments","Maximum Segments"),
                    ("tolerance","Position (G0)"),("angle_tolerance","Tangent (G1)")):
        field(k,title)
    p.option_groups = [("reference","Type and Base Curve",True),
                       ("supports","Reference Direction",True),
                       ("length_law","Length Law",True),
                       ("angle_law","Angle Law",True),
                       ("side","Side Extension",True),
                       ("spine_method","Spine and Miter",v["spine_method"]!="None" or v["miter"]!="None"),
                       ("project","Settings",False),
                       ("fit_method","Advanced Curve Fit",v["fit_method"]!="Auto Fit")]


def take(p,uid):
    body,_,detail = uid.partition(":")
    if not p.legacy_extension and not getattr(p, "collector", None) and detail.startswith("Edge"):
        # The part panel forwards an existing edge before mounting its collector.
        if not p.uid:
            p.law_preselection = uid
        return True
    if p.active=="supports" or (detail.startswith("Face") and p.value("reference")=="Faces"
                              and p.active not in ("target","edges")):
        if body not in p.eligible or body not in p.d.active.shapes:
            p.window.prompt.setText("Choose an earlier supporting face in this work part")
            return True
        shape = p.d.active.shapes[body]
        if not shape.Faces or (detail and not detail.startswith("Face")):
            p.window.prompt.setText("Select a face or a supporting sheet")
            return True
        try:
            key = face_token(shape,detail) if detail else ""
            value = body+"|"+key
            box = p.fields["supports"]
            if value not in box.options:
                title = p.entries[body]["name"]+" · "+key
                box.options[value] = title
                box.menu.addItem(title,value)
            box.add(value)
        except ValueError as exc:
            p.window.prompt.setText(str(exc))
        return True
    if p.active in ("axis","direction","path") or str(p.active).endswith(("_curve","_baseline")):
        if p.active in p.fields:
            if not p.set_value(p.active,body):
                p.window.prompt.setText("Choose an eligible reference for this field")
            return True
    if not detail and body in p.eligible and body in p.d.active.shapes:
        if body!=p.value("target") and p.set_value("target",body):
            p.fields["edges"].clear()
        return True
    return False


def _law(p,args,prefix,enabled,legacy):
    start,end = _LAWS[prefix]
    mode = "Linear" if legacy else p.value(prefix+"_law")
    if p.law_picking==prefix and (not enabled or mode!="Multi-transition"):
        p.law_picking=""
    locked = not legacy and p.value("lock_ends")
    if enabled and locked and mode in ("Linear","Cubic"):
        # The inactive handle must not drive geometry or declare an expression.
        args[end+"_unlocked"] = p.value(end)
    for key,on in ((prefix+"_law",not legacy),(start,mode in ("Linear","Cubic","Constant")),
                   (end,mode in ("Linear","Cubic") and not locked),
                   (prefix+"_variable",mode=="By Equation"),(prefix+"_equation",mode=="By Equation"),
                   (prefix+"_curve",mode=="By Law Curve"),(prefix+"_baseline",mode=="By Law Curve"),
                   (prefix+"_reverse",mode=="By Law Curve"),(prefix+"_stations",mode=="Multi-transition")):
        p.show_field(key,enabled and on)
        if enabled and on:
            args[key] = p.value(key)
    p.form.labelForField(p.fields[start]).setText("Value" if mode=="Constant" else "Start")


def arguments(p,args):
    legacy = p.legacy_extension and p.value("legacy_fit")
    faces = p.value("reference")=="Faces"
    symmetric = p.value("side")!="One-sided"
    spine = p.value("spine_method")
    method = p.value("fit_method")
    auto = method=="Auto Fit"
    limited = auto or method=="Degree and Tolerance"
    show = {"reference":True,"direction":not faces,"reverse":True,"reverse_normal":faces,
            "correction":True,"side":True,"spine_method":True,"axis":spine=="Vector",
            "path":spine=="Curve","miter":True,"project":faces,"merge_faces":spine=="None",
            "lock_ends":True,"join_source":not symmetric,"fit_method":True,
            "min_degree":auto,"max_degree":auto,"degree":method.startswith("Degree"),
            "segments":method=="Degree and Segments","max_segments":limited,
            "tolerance":limited or faces or p.value("join_source") or p.value("miter")!="None",
            "angle_tolerance":limited}
    for k,on in show.items():
        p.show_field(k,on and not legacy)
        if on and not legacy:
            args[k] = p.value(k)
    p.show_field("supports",faces and not legacy)
    p.form.setRowVisible(p.law_face_step,faces and not legacy)
    if faces and not legacy:
        pairs = [s.split("|",1) for s in p.value("supports")]
        args.update(tools=[s[0] for s in pairs],support_keys=[s[1] for s in pairs])
    _law(p,args,"length",True,legacy)
    _law(p,args,"angle",not legacy,False)
    _law(p,args,"opposite",not legacy and p.value("side")=="Asymmetric",False)
    if not p.legacy_extension:
        p.collector.base_arguments(args)
        if p.value("reverse_base"):
            args["reverse_base"] = True
    return args
