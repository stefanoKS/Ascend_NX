"""Exercise datum creation, exact curve placement and transient viewport controls."""
from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import FreeCAD
import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.curve_station import station, station_frame, position_value
from core.frames import Frame
from core.model import Document
from core.units import Quantities
from .test_host import WindowCase


class Stations(TestCase):
    def test_trimmed_nonuniform_curve_uses_arc_length_not_parameter_or_chord(self):
        curve = Part.BezierCurve()
        curve.setPoles([FreeCAD.Vector(*p) for p in [(0,0,0),(1,0,0),(3,35,0),(100,18,0)]])
        edge = curve.toShape(.1,.92)
        q = Quantities("in",{})
        first,last = edge.ParameterRange
        half = station(edge,dict(location="Parameter %",percent=50),q,{})
        self.assertAlmostEqual(half,(first+last)/2)
        mid = station(edge,dict(location="Arc length %",percent=50),q,{})
        self.assertGreater(abs(half-mid),.025)
        self.assertAlmostEqual(edge.Curve.length(first,mid),edge.Length/2,places=5)
        for mode in ("Arc length %","Distance","Parameter","Parameter %","Fraction"):
            for last in (False,True):
                field,value = position_value(edge,mid,mode,last,25.4)
                self.assertAlmostEqual(station(edge,dict(location=mode,last=last,**{field:value}),q,{}),mid,places=6)
        t = station(edge,dict(location="Distance",station=.1,last=True),q,{})
        self.assertAlmostEqual(edge.Curve.length(t,edge.LastParameter),2.54,places=5)

    def test_normal_frenet_and_ambiguous_center(self):
        edge = Part.makeCircle(20)
        q = Quantities("mm",{})
        args = dict(method="Normal to curve",location="Arc length %",percent=25)
        point = (0,20,0)
        for mode,expected in [("Tangent",(-1,0,0)),("Normal",(0,-1,0)),("Binormal",(0,0,1))]:
            f = station_frame(edge,dict(args,curve_direction=mode),q,{})
            self.assertLess(dist(f.o,point),1e-6)
            self.assertLess(dist(f.z,expected),1e-6)
        f = station_frame(edge,dict(args,frenet=True),q,{})
        self.assertLess(dist(f.x,(0,-1,0)),1e-6)
        for loc,coordinate in [("Through point",(0,22,0)),("Nearest point",(0,0,7))]:
            with self.assertRaises(ValueError):
                station(edge,dict(location=loc,station_point="P"),q,{"P":Frame(coordinate)})
        self.assertAlmostEqual(station(edge,dict(location="Nearest point",station_point="P"),
                                       q,{"P":Frame((0,23,0))}),pi/2)
        with self.assertRaisesRegex(ValueError,"curvature"):
            station_frame(Part.makeLine((0,0,0),(10,0,0)),dict(args,curve_direction="Normal"),q,{})


class CurvedDatum(WindowCase):
    def setUp(self):
        super().setUp()
        self.line = self.d.create("curve_line","Rail",x=0,y=0,z=0,x2=80,y2=0,z2=0)
        self.point = self.d.create("geometry_point","Marker",method="Along curve",source=self.line,station=54)
        self.w.sync()
        self.w.select("")
        self.w.command("fit")
        self.pump()

    def origin(self, p):
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        return p.change.model.parts[self.d.target].frames[p.change.uid].o

    def test_methods_have_icons_and_switch_both_ways_without_commit(self):
        before = self.d.state(),self.d.depth
        for kind, method in (("axis","Curve tangent"),("csys","Normal to curve"),
                             ("point","Along curve"),("plane","Normal to curve")):
            with self.subTest(kind=kind):
                self.w.select("")
                p = self.open(kind)
                original = p.mode.currentText()
                p.name.setText("My support")
                icons = [p.mode.itemIcon(i) for i in range(p.mode.count())]
                self.assertGreaterEqual(len(icons),14)
                self.assertFalse(any(i.isNull() for i in icons))
                self.assertEqual(len({i.cacheKey() for i in icons}), len(icons))
                p.take(self.line)
                self.pump()
                p = self.w.editor
                self.assertEqual(p.kind,"geometry_"+kind)
                self.assertEqual(p.value("method"),method)
                self.assertEqual(p.value("name"),"My support")
                self.assertEqual(self.origin(p),(0,0,0))
                p.mode.setCurrentIndex(p.mode.findText(original))
                self.pump()
                self.assertEqual(self.w.editor.kind,kind)
                self.assertEqual(self.w.editor.name.text(),"My support")
                self.w.cancel()
                self.assertEqual((self.d.state(),self.d.depth),before)

    def test_pick_from_end_then_point_offset_edit_parent_save_reopen_and_undo(self):
        p = self.open("plane")
        box = p.mode
        box.setCurrentIndex(box.findText("Normal to curve"))
        self.pump()
        p = self.w.editor
        self.assertFalse(p.ok.isEnabled())
        self.w.select(self.line)
        p.set_value("station","12 mm")
        p.set_value("last",True)
        self.assertEqual(self.origin(p),(68,0,0))
        p.set_value("station","81 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(self.w.view.handle)
        p.set_value("station","12 mm")
        self.pump()
        v=self.w.view
        pos=v.project((54,0,0)).toPoint()
        QTest.mouseClick(v,Qt.LeftButton,pos=pos)
        self.pump()
        self.assertEqual(p.value("location"),"Through point")
        self.assertEqual(self.origin(p),(54,0,0))
        p.set_value("point_offset","-4 mm")
        self.assertEqual(self.origin(p),(50,0,0))
        self.assertEqual(p.change.model.parts[self.d.target].frames[p.change.uid].z,(1,0,0))
        uid = p.change.uid
        self.click(p.ok)
        self.d.revise(self.point,station=34)
        self.assertEqual(self.d.ref(uid).o,(30,0,0))
        with TemporaryDirectory() as folder:
            file = Path(folder)/"station.ascend"
            self.d.save(file)
            restored = Document.open(file)
            self.assertEqual(restored.ref(uid),self.d.ref(uid))
            restored.revise(self.point,station=33)
            self.assertEqual(restored.ref(uid).o,(29,0,0))
        self.d.undo()
        self.assertEqual(self.d.ref(uid).o,(50,0,0))

    def test_on_curve_orientation_reference_rejection_and_regeneration(self):
        before=self.d.state(),self.d.depth
        p=self.open("geometry_plane/Normal to curve")
        p.take(self.line)
        p.set_value("station","30 mm")
        p.set_value("axis","ABS.Z")
        for mode,expected in (("Normal to vector",(0,0,1)),("Parallel to vector",(1,0,0)),
                              ("Through axis",(0,1,0)),("Relative to object",(0,0,1))):
            p.set_value("curve_direction",mode)
            self.assertEqual(self.origin(p),(30,0,0))
            self.assertEqual(p.change.model.parts[self.d.target].frames[p.change.uid].z,expected)
            self.assertEqual(p.active,"plane" if mode=="Relative to object" else "axis")
        p.set_value("curve_direction","Parallel to vector")
        p.set_value("axis","ABS.X")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("curve_direction","Through axis")
        self.assertFalse(p.apply.isEnabled())
        self.assertEqual((self.d.state(),self.d.depth),before)
        p.set_value("axis","ABS.Z")
        uid=p.change.uid
        self.click(p.ok)
        self.d.revise(self.line,y=30,y2=30)
        f=self.d.ref(uid)
        self.assertAlmostEqual(f.z[0],-2**-.5)
        self.assertAlmostEqual(f.z[1],2**-.5)
        self.d.undo()
        self.assertEqual(self.d.ref(uid).z,(0,1,0))

    def test_curve_grip_drag_context_switch_reverses_without_jump_and_cancel(self):
        before = self.d.state(),self.d.depth
        p = self.open("geometry_plane/Normal to curve")
        p.take(self.line)
        p.set_value("station","20")
        self.pump()
        v = self.w.view
        v.repaint()
        pos = v.handle.center.toPoint()
        dest = v.project((44,0,0)).toPoint()
        QTest.mousePress(v,Qt.LeftButton,Qt.NoModifier,pos)
        self.assertIsNotNone(v.moving)
        QTest.mouseMove(v,dest,20)
        QTest.mouseRelease(v,Qt.LeftButton,Qt.NoModifier,dest)
        self.pump()
        x = self.origin(p)[0]
        self.assertAlmostEqual(x,44,delta=.4)
        self.assertIsNone(v.moving)
        for mode in ("Arc length %","Parameter %","Parameter","Distance","From end"):
            QTest.mouseClick(v,Qt.RightButton,Qt.NoModifier,v.handle.center.toPoint())
            self.pump()
            popup = p.station_menu
            self.assertTrue(popup.isVisible())
            action = next(a for a in popup.actions() if a.data()==mode or a.text()==mode)
            action.trigger()
            popup.close()
            self.pump()
            self.assertAlmostEqual(self.origin(p)[0],x,places=6)
        self.assertAlmostEqual(float(p.value("station")),80-x)
        p.set_value("station","Travel = 6 mm")
        self.assertEqual(self.origin(p),(74,0,0))
        self.assertIsNone(v.handle)
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),before)

    def test_fixed_frame_is_disconnected_from_source_and_persists(self):
        p = self.open("geometry_axis/Curve tangent")
        p.take(self.line)
        p.set_value("station","10 mm")
        p.set_value("last",True)
        p.set_value("associative",False)
        self.assertEqual(self.origin(p),(70,0,0))
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.nodes[uid]["mode"],"frozen")
        self.d.revise(self.line,x2=95)
        self.assertEqual(self.d.ref(uid).o,(70,0,0))
        with TemporaryDirectory() as directory:
            path = Path(directory)/"fixed.ascend"
            self.d.save(path)
            self.assertEqual(Document.open(path).ref(uid),self.d.ref(uid))
        with self.assertRaisesRegex(ValueError,"fixed placement"):
            self.d.prepare("axis","Illegal",uid,mode="frozen",fixed_frame=Frame((1,2,3)))
