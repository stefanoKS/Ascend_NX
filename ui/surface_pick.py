"""Turn a viewport hit into dimensionless coordinates on the exact supporting face."""
import FreeCAD
import Part
from PySide6.QtCore import QPointF
from core.geometry_datums import face_token
from curve_tools.surface import fractions


def locate(window,pos):
    view=window.view
    candidates=view.scene.hits(view,QPointF(pos),"Face")
    for uid in candidates:
        body,_,sub=uid.partition(":")
        if not sub.startswith("Face") or body not in window.doc.active.shapes:
            continue
        solid=window.doc.active.shapes[body]
        face=solid.getElement(sub)
        center=face.BoundBox.Center
        radius=face.BoundBox.DiagonalLength+1
        d=QPointF(pos)-view.project(tuple(center))
        base=center+FreeCAD.Vector(*view.camera.vector((d.x()/view.scale,-d.y()/view.scale,0)))
        direction=FreeCAD.Vector(*view.camera.z)
        hit=face.section(Part.makeLine(base-direction*radius,base+direction*radius))
        if hit.Vertexes:
            p=max((a.Point for a in hit.Vertexes),key=direction.dot)
            return body,face_token(solid,sub),*fractions(face,p)
    raise ValueError("Click inside a visible face of the work part")
