"""Selection windows and view picks for Region Boundary Faces."""

from FreeCAD import Vector
import Part
from core.cad_values import bounds,point
from core.units import UNITS
from detailing.face_regions import support,select_region
from modeling.sections import TOL
from ui.editor import button
from .selections import ObjectList


def mount(p):
    src = p.extraction
    values = src.get("tools",[])
    items = [(uid,label) for uid,label in p.options("path") if uid]
    p.region_curves = ObjectList(items,values)
    p.region_curves.list.setFixedHeight(54)
    p.field("tools",values,widget=p.region_curves,text="Boundaries")
    p.face_curves = button("Select Boundary Curves",lambda:arm(p,"tools"))
    p.form.addRow(p.face_curves)
    p.face_inside = button("Pick Inside Region",lambda:arm(p,"face_inside"))
    p.form.addRow(p.face_inside)
    value = src.get("region_point",["","",""])
    p.field("region_point",value,text="Inside XYZ")
    p.fields["region_point"].setPlaceholderText("Point on the selected face")
    p.boundary_sides = src.get("boundary_sides")
    p.boundary_key = _key(p)


def _key(p,coords=None):
    return (p.value("target"),tuple(p.value("face")),tuple(p.value("tools")),
            tuple(map(str,p.value("region_point") if coords is None else coords)))


def arm(p,key):
    p.active = key
    p.window.set_filter("curve" if key=="tools" else "face")
    p.collector.preview(False)
    p.window.prompt.setText("Select the curves on this face" if key=="tools"
                            else "Click inside an area, away from its boundary")


def arguments(p,on):
    for k in ("tools","region_point"):
        p.show_field(k,on)
    for button in (p.face_curves,p.face_inside):
        p.form.setRowVisible(button,on)
    if not on:
        return {}
    data = dict(tools=p.value("tools"),region_point=p.value("region_point"))
    if p.boundary_sides is not None and _key(p)==p.boundary_key:
        data["boundary_sides"] = p.boundary_sides
    return data


def take(p,uid):
    if p.value("extract")!="Region boundary faces" or p.active!="tools":
        return False
    if not p.region_curves.add(uid.partition(":")[0]):
        p.window.prompt.setText("Choose a new curve or sketch in the Work Part")
    return True


def _point(view,pos,face):
    # Intersect the finite B-rep with an orthographic pick line. This uses
    # the selected support even when the visible mesh is coarsely tessellated.
    x = (pos.x()-view.width()/2-view.pan.x())/view.scale
    y = (view.height()/2+view.pan.y()-pos.y())/view.scale
    origin = Vector(*view.focus)+Vector(*view.camera.vector((x,y,0)))
    direction = Vector(*view.camera.z)
    box = bounds(face)
    length = (origin-box.Center).Length+box.DiagonalLength+1
    ray = Part.makeLine(origin-direction*length,origin+direction*length)
    pts = [point(v) for v in face.section(ray).Vertexes]
    if not pts:
        raise ValueError("Click on the selected face or rotate the view")
    p = max(pts,key=direction.dot)
    return p


def place(p,pos):
    if p.active!="face_inside" or p.value("extract")!="Region boundary faces":
        return False
    try:
        p.collector.fresh()
        shape = p.d.active.shapes.get(p.value("target"))
        if shape is None:
            raise ValueError("Select the source body")
        face = support(shape,p.value("face"))
        anchor = _point(p.window.view,pos,face)
        scale = UNITS[p.d.units][0]
        coords = [f"{x/scale:.15g}" for x in anchor]
        data = dict(tools=p.value("tools"),region_point=coords,face=p.value("face"))
        cell,signature = select_region(shape,data,p.d.result.quantities,p.d.active.shapes)
        if any(e.distToShape(Part.Vertex(anchor))[0]<max(TOL,.65/p.window.view.scale)
               for e in cell.Edges):
            raise ValueError("Zoom in and pick away from the boundary")
        p.boundary_sides = signature
        p.boundary_key = _key(p,coords)
        p.set_value("region_point",coords)
        p.active = "face"
        p.collector.preview(True)
    except (Part.OCCError,ValueError,RuntimeError,IndexError,KeyError) as exc:
        p.window.prompt.setText(str(exc))
    return True
