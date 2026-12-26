"""Editable labels for curve, surface, detail and direct-modeling parameter fields."""
from PySide6.QtWidgets import QLineEdit
from core.cad_values import bounds,center_of_mass,center as read_center
from core.frames import ABS,add,mul
from ui.catalog import caption

PARAMETERS=("diameter","bore","radius","top_diameter","thickness","distance","depth","width","height","length",
            "angle","major","minor","focal","taper","pitch","turns","count","factor","parameter","weight",
            "influence","limit_offset","head_depth","head_diameter")
CAPTIONS={"diameter":"Ø","bore":"Bore Ø","top_diameter":"Top Ø","radius":"R","head_diameter":"Head Ø",
          "head_depth":"Head depth","limit_offset":"Offset","major":"Major R","minor":"Minor R"}
LOCATIONS=((92,-51),(-100,55),(100,53),(-100,-51),(80,97))


def caption_for(key):
    return CAPTIONS.get(key,caption(key))


def additional(panel,model,uid,args,dims,q):
    op=panel.kind
    shape=model.shapes[uid]
    def val(key):
        return q.read(args.get(key,0),"length")
    plane=model.frames.get(args.get("plane"),ABS)
    anchor=tuple(read_center(bounds(shape)))
    if op in ("curve_circle","curve_arc","ellipse","parabola"):
        center=plane.point(tuple(val(k) for k in "xyz"))
        anchor=center
        if op in ("curve_circle","curve_arc"):
            dims["radius"]=(center,tuple(shape.Edges[0].valueAt(shape.Edges[0].FirstParameter)),64,-42)
        if op=="ellipse":
            for name,axis,x,y in (("major",plane.x,50,-42),("minor",plane.y,-54,42)):
                dims[name]=(center,add(center,mul(axis,val(name))),x,y)
    if op=="hole" and uid+".Axis" in model.anchors:
        center=model.anchors[uid+".Axis"].o
        anchor=center
        radius=val("diameter")/2
        dims["diameter"]=(add(center,mul(plane.x,-radius)),add(center,mul(plane.x,radius)),0,-60)
        if not args.get("position"):
            u=plane.local_point(center)
            ref=plane.point((0,0,u[2]))
            x=plane.point((u[0],0,u[2]))
            dims["x"]=(ref,x,0,68)
            dims["y"]=(x,center,-96,0)
    if op in ("pocket","slot_cut","boss"):
        anchor=plane.point((val("x"),val("y"),0))
    if args.get("target") and args.get("face") and isinstance(args.get("face"),str):
        from direct.seeds import resolve
        try:
            surf=resolve(model.shapes[args["target"]],args["face"])
            anchor=tuple(center_of_mass(surf))
            if op in ("move_face","replace_face","offset_region"):
                dims["distance"]=(anchor,add(anchor,mul(tuple(surf.normalAt(0,0)),val("distance"))),95,-40)
        except (ValueError,RuntimeError):
            pass
    order=PARAMETERS
    if op in ("move_body","copy_face","group_faces","surface_pole","curve_line","offset_3d"):
        order=("x","y","z","x2","y2","z2")+order
    if op in ("extrude","revolve"):
        order=("start","limit_offset")
    for key in order:
        field=panel.fields.get(key)
        if len(dims)>=5:
            break
        if key in dims or not isinstance(field,QLineEdit) or not panel.form.isRowVisible(field):
            continue
        if op in ("curve_line",) and args.get("end_ref" if key.endswith("2") else "start_ref"):
            continue
        dims[key]=(anchor,anchor,*LOCATIONS[len(dims)])
    return dims
