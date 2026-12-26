"""Bridge between the exact station parameters and the transient graphics control."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu
from core.curve_station import ON_CURVE, position_value, station
from core.geometry_datums import edge_by_token
from core.units import LITERAL, UNITS
from ui.viewport.curve_grip import CurveGrip


class StationControl:
    def bind_station(self, args, change):
        view = self.window.view
        view.handle = None
        if args["method"] not in ON_CURVE:
            return
        edge = edge_by_token(self.d.active.shapes[args["source"]],args["edge"])
        quantities = change.result.quantities
        frames = self.d.active.frames
        t = station(edge,args,quantities,frames)
        self.point_at = None
        if args.get("location") in ("Through point","Nearest point"):
            self.point_at = station(edge,dict(args,point_offset=0),quantities,frames)
        key, _ = self.coordinate(edge,t,self.value("location"),self.value("last"))
        # Preserve a named dimension or a formula. Editing it is a deliberate
        # input action, not a side effect of catching a grip beside a pick.
        if LITERAL.fullmatch(self.fields[key].text()) is None:
            self.hint.setText(self.hint.text()+"\nEdit the expression to move this station.")
            return
        view.handle = CurveGrip(edge,t)
        self.hint.setText(self.hint.text()+"\nDrag the orange point or right-click it for position options.")
        view.update()

    def coordinate(self, edge, t, location, last):
        return position_value(edge,t,location,last,UNITS[self.d.units][0],self.point_at)

    def adjust(self, parameter):
        view = self.window.view
        grip = view.moving or view.handle
        if self.window.editor is not self or not isinstance(grip,CurveGrip):
            return
        self.relocate(grip,parameter,self.value("location"),self.value("last"))

    def relocate(self, grip, parameter, location, last):
        if self.window.editor is not self:
            return
        key,value = self.coordinate(grip.edge,parameter,location,last)
        self.building = True
        try:
            self.set_value("location",location)
            self.set_value("last",last)
            self.set_value(key,format(value,".15g"))
        finally:
            self.building = False
        self.input_changed()

    def grip_menu(self, pos):
        view = self.window.view
        grip = view.handle
        if not isinstance(grip,CurveGrip) or not grip.hit(view.mapFromGlobal(pos)):
            return False
        popup = QMenu(view)
        popup.setAttribute(Qt.WA_DeleteOnClose)
        popup.setObjectName("curveGripOptions")
        popup.addSection("Curve location")
        self.station_menu = popup
        location = self.value("location")
        last = self.value("last")
        for label, mode in (("Arc Length","Distance"),("% Arc Length","Arc length %"),
                            ("Parameter","Parameter"),("% Parameter","Parameter %")):
            action = popup.addAction(label)
            action.setData(mode)
            action.setCheckable(True)
            action.setChecked(mode == location)
            action.triggered.connect(lambda _, m=mode: self.relocate(grip,grip.t,m,last))
        popup.addSeparator()
        flip = popup.addAction("From end")
        flip.setCheckable(True)
        flip.setChecked(last)
        flip.setEnabled(location not in ("Through point","Nearest point","Parameter"))
        flip.triggered.connect(lambda checked: self.relocate(grip,grip.t,location,checked))
        if self.datum != "point":
            reverse = popup.addAction("Reverse Direction")
            reverse.setCheckable(True)
            reverse.setChecked(self.value("reverse"))
            reverse.triggered.connect(lambda checked: self.set_value("reverse",checked))
        popup.popup(pos)
        return True
