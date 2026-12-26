"""View-only rotation centers and axes, isolated by displayed part and Work Part."""
from types import SimpleNamespace
from PySide6.QtCore import QPointF
from core.frames import ZERO, add, basis, rotate, unit
from core.features import reference_type
from .curve_grip import CurveGrip


class RotationReference:
    def __init__(self, navigation):
        self.navigation = navigation
        self.w = navigation.window
        self.by_view = {}
        self.owner = None

    def key(self):
        if self.owner != self.w.doc.owner:
            self.by_view.clear()
            self.owner = self.w.doc.owner
        return self.w.display_root,self.w.doc.work

    def current(self):
        return self.by_view.get(self.key())

    def clear(self):
        self.navigation.abort()
        self.by_view.pop(self.key(),None)
        self.w.prompt.setText("Rotation reference cleared")

    def start(self, axis):
        self.navigation.abort()
        self.w.gestures.stop()
        self.navigation.set_tool("pivot_axis" if axis else "pivot_point")

    def menu(self, menu):
        from ui.style import icon
        dark = getattr(getattr(self.w, "tabs", None), "dark", False)
        menu.addAction(icon("set_rotation_reference", dark),"Set Rotation Reference",lambda:self.start(False))
        menu.addAction(icon("set_rotation_axis", dark),"Set Rotation Axis",lambda:self.start(True))
        if self.current() is not None:
            menu.addAction(icon("clear_rotation_reference", dark),"Clear Rotation Reference",self.clear)

    def point_at(self, pos):
        v = self.w.view
        for key in v.candidates(pos):
            if key in v.result.frames and reference_type(v.nodes,key) in ("point","csys"):
                return v.result.frames[key].o
        hit = v.scene.rotation_center(v,pos)
        if hit is not None:
            return hit
        # With no object under the cursor, use the plane through the view center.
        diff = pos-v.project(v.focus)
        return add(v.focus,v.camera.vector((diff.x()/v.scale,-diff.y()/v.scale,0)))

    def axis_at(self, pos):
        v = self.w.view
        for key in v.candidates(pos):
            if key in v.result.frames and reference_type(v.nodes,key)=="axis":
                f = v.result.frames[key]
                return f.o,f.z
        for key in v.scene.hits(v,pos,"edge"):
            uid,_,sub = key.partition(":")
            entry = self.w.scene_ids.get(uid)
            if entry is None or not sub.startswith("Edge"):
                continue
            edge = entry["shape"].getElement(sub)
            frame = entry["frame"]
            projector = SimpleNamespace(project=lambda p:v.project(frame.point(p)))
            t = CurveGrip.closest(edge,projector,pos)
            point = frame.point(tuple(edge.valueAt(t)))
            axis = unit(frame.vector(tuple(edge.tangentAt(t))))
            return point,axis
        raise ValueError("Select a visible datum axis, curve or edge")

    def choose(self, pos, axis):
        try:
            pos = QPointF(pos)
            pair = self.axis_at(pos) if axis else (self.point_at(pos),None)
        except (ValueError,RuntimeError,ArithmeticError) as exc:
            self.w.prompt.setText(str(exc))
            return False
        self.navigation.set_tool("")
        self.by_view[self.key()] = pair
        self.w.prompt.setText("Rotation axis set" if axis else "Rotation point set")
        return True

    def orbit(self, pivot, dx, dy):
        v = self.w.view
        pair = self.current()
        if not pair or pair[1] is None:
            v.orbit(pivot,dx,dy)
            return
        origin,axis = pair
        old = v.project(origin)
        # Horizontal or vertical motion turns the model about the chosen axis.
        angle = -.009*(dx if abs(dx)>=abs(dy) else dy)
        v.camera = basis(ZERO,rotate(v.camera.x,axis,angle),rotate(v.camera.y,axis,angle))
        v.pan += old-v.project(origin)
        v.update()
        v.changed.emit()
