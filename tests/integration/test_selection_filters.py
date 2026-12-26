"""Drive the two synchronized filter surfaces and the actual viewport candidate list."""
from math import pi
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
import Part

from assembly.actions import add_component
from core import display
from core.frames import Frame
from core.model import Document
from tests.mate_options.test_values import Panel
from ui.selection.filtering import type_of_curve, type_of_surface, swatch
from ui.selection.picking import QuickPick
from ui.view import VIEWS

def geometry(d):
 block=d.create("block","Housing",length=30,width=20,height=10)
 pin=d.create("cylinder","Sleeve",x=43,y=16,height=18,diameter=12)
 face=d.create("extract_geometry","Lid",target=block,face="Top")
 line=d.create("curve_line","Segment",x=24,y=-8,x2=38,y2=-8,z2=0)
 circle=d.create("curve_circle","Bore",x=10,y=-8,radius=4)
 arc=d.create("curve_arc","Sweep",x=0,y=-6,radius=3,start=0,end=110)
 return block,pin,face,line,circle,arc


class ObjectTypes(Panel):
    def setUp(self):
        d=Document()
        self.addCleanup(d.close)
        self.block,self.pin,self.sheet,self.line,self.circle,self.arc = geometry(d)
        self.show(d)
        w=self.w
        w.resize(1460,840)
        self.f=w.filters
        self.picks=w.gestures.picks
        w.view.fit()
        self.app.processEvents()

    def filtered(self, kind, subtype=""):
        self.w.set_filter(kind)
        if subtype or not self.f.subtype.isHidden():
            index=self.f.subtype.findData(subtype)
            self.assertGreaterEqual(index,0,subtype)
            self.f.subtype.setCurrentIndex(index)
        return self.picks.visible()

    def test_body_sheet_faces_feature_and_exact_curve_types(self):
        p=self.pin
        for kind,subtype,expected in (
            ("body","solid",{self.block,p}), ("solid","single",{self.block,p}),
            ("solid","multiple",set()), ("solid","contains:Cylinder",{p}),
            ("body","sheet",{self.sheet}), ("sheet","Plane",{self.sheet}),
            ("sheet","Cylinder",set()), ("feature","block",{self.block}),
            ("feature","cylinder",{p}), ("feature","extract_geometry",{self.sheet}),
            ("curve","Circle",{self.circle}), ("curve","Arc",{self.arc}),
            ("curve","Line",{self.line}),
        ):
            with self.subTest(kind=kind,subtype=subtype):
                self.assertEqual(set(self.filtered(kind,subtype)),expected)
        faces=self.filtered("face","Cylinder")
        self.assertEqual(len(faces),1)
        self.assertTrue(faces[0].startswith(p+":Face"))
        self.assertEqual(len(self.filtered("face","Plane")),9)
        # Twelve on the block, four on the extracted sheet and one free line.
        self.assertEqual(len(self.filtered("edge","Line")),17)
        self.assertEqual(len(self.filtered("edge","Circle")),3)
        self.assertEqual(self.filtered("edge","Arc"),(self.arc+":Edge1",))
        self.assertEqual(self.filtered("edge","BSplineCurve"),())

    def test_additional_analytic_and_spline_classes(self):
        for constructor,args,expected in ((Part.makeCone,(4,2,6),"Cone"),
                                           (Part.makeSphere,(3,),"Sphere"),(Part.makeTorus,(6,2),"Torus")):
            self.assertIn(expected,{type_of_surface(f) for f in constructor(*args).Faces})
        nurbs=Part.makeCylinder(6,7).toNurbs()
        self.assertEqual({type_of_surface(f) for f in nurbs.Faces},{"BSplineSurface"})
        self.assertIn("BSplineCurve",{type_of_curve(e) for e in nurbs.Edges})

    def test_small_periodic_display_bound_preserves_the_original_shape(self):
        from ui.scene import _tessellate
        for shape in (Part.makeSphere(2),Part.makeTorus(6,1.5)):
            original = shape.Volume, shape.Faces[0].countTriangles()
            mesh = _tessellate(shape)
            self.assertGreater(len(mesh.triangles),100)
            self.assertLess(len(mesh.triangles),70000)
            self.assertEqual(set(mesh.faces),{1})
            self.assertEqual((shape.Volume,shape.Faces[0].countTriangles()),original)

    def test_synchronized_search_multiple_subtypes_and_reset(self):
        w,f=self.w,self.f
        w.filter_toggle.click()
        self.app.processEvents()
        self.assertIs(w.resources.stack.currentWidget(), f)
        f.search.setText("cyl")
        self.assertEqual({k for k,top in f.type_items.items() if not top.isHidden()},
                         {"solid","sheet","feature","face"})
        f.sub_items["face"]["Cylinder"].setCheckState(0,Qt.Checked)
        self.assertEqual(w.filter.currentData(),"face")
        self.assertEqual(f.subtype.currentData(),"Cylinder")
        f.search.clear()
        f.sub_items["curve"]["Line"].setCheckState(0,Qt.Checked)
        f.sub_items["curve"]["Arc"].setCheckState(0,Qt.Checked)
        self.assertEqual(w.filter.currentData(),"mixed")
        self.assertEqual(set(w.view.mixed_types),{"face","curve"})
        selected=self.picks.visible()
        self.assertEqual(len(selected),3)
        self.assertIn(self.arc,selected)
        self.assertIn(self.line,selected)
        w.select(self.block)
        old=f.snapshot()
        w.command("fillet")
        self.assertEqual(w.filter.currentData(),"edge")
        w.cancel()
        self.assertEqual(f.rules,old)
        self.assertEqual(w.filter.currentData(),"mixed")
        self.assertEqual(selected,self.picks.visible())
        f.sub_items["face"]["Cylinder"].setCheckState(0,Qt.Unchecked)
        self.assertEqual(w.filter.currentData(),"curve")
        self.assertEqual(f.subtype.currentText(),"Filtered subtypes")
        f.subtype.activated.emit(0)
        self.assertEqual(f.rules,{"curve":set()})
        self.assertEqual(len(self.picks.visible()),3)
        w.selection.reset.click()
        self.assertEqual(w.view.pick_filter,"all")
        self.assertFalse(f.rules)
        self.assertEqual(w.filter.findData("mixed"),-1)

    def test_color_transparency_layer_and_priority_in_narrow_view(self):
        d,w,f=self.d,self.w,self.f
        d.commit(display.layer(d,19,target=self.pin))
        d.commit(display.appearance(d,"@"+self.pin,[.2,.5,.85],55))
        w.sync()
        w.resources.show_page("selection")
        self.filtered("solid")
        before=d.state(),d.depth
        def check(box,code):
            item=next(box.item(i) for i in range(box.count()) if box.item(i).data(Qt.UserRole)==code)
            item.setCheckState(Qt.Checked)
        check(f.layer_list,19)
        self.assertEqual(self.picks.visible(),(self.pin,))
        check(f.color_list,swatch((.2,.5,.85)))
        f.opacity.setCurrentIndex(1)
        self.assertEqual(self.picks.visible(),())
        f.opacity.setCurrentIndex(2)
        self.assertEqual(self.picks.visible(),(self.pin,))
        w.resize(810,574)
        self.app.processEvents()
        self.assertFalse(w.selection.scope.isVisible() or w.selection.priority.isVisible())
        f.scope.setCurrentIndex(1)
        f.priority.setCurrentIndex(2)
        self.assertEqual(w.selection.scope.currentData(),"work")
        self.assertEqual(w.selection.priority.currentData(),"face")
        self.assertLess(w.selection.clear.geometry().right(),w.width())
        w.selection.reset.click()
        self.assertFalse(f.layers or f.colors or f.opacity.currentData())
        self.assertEqual((f.scope.currentIndex(),f.priority.currentIndex()),(0,0))
        self.assertEqual((d.state(),d.depth),before)

    def test_mouse_priority_and_quickpick_hover_category_and_keyword(self):
        w,v=self.w,self.w.view
        v.orient(VIEWS["Top"])
        v.fit()
        self.app.processEvents()
        point=v.project((14,9,10))
        w.selection.priority.setCurrentIndex(w.selection.priority.findData("face"))
        ids=v.candidates(point)
        self.assertIn(":Face",ids[0])
        self.assertIn(self.block,ids)
        before=v.selected
        QTest.mouseClick(v,Qt.LeftButton,Qt.NoModifier,point.toPoint())
        self.app.processEvents()
        m=w.popup
        self.assertIsInstance(m,QuickPick)
        self.addCleanup(m.close)
        first=m.candidates[0][0]
        m.hovered.emit(first)
        self.assertEqual(v.hover,first.data())
        self.assertEqual(v.selected,before)
        m.filter.setCurrentIndex(m.filter.findData("body"))
        m.search.setText("hous")
        self.assertEqual([a.data() for a,_ in m.candidates if a.isVisible()],[self.block])
        m.choose_unique()
        self.assertEqual(v.selected,self.block)
        self.assertFalse(v.hover)
        self.filtered("face","Cylinder")
        self.assertEqual(v.candidates(point),[])
        self.assertFalse(w.selection.accepts(self.block+":Face1000"))

    def test_name_and_add_remove_invert_work_on_visible_candidates_only(self):
        w,p=self.w,self.picks
        w.set_filter("solid")
        w.select("")
        self.assertEqual(p.by_name("Hous*"),(self.block,))
        self.assertEqual(p.by_name("eve"),(self.pin,))
        self.assertFalse(p.by_name("Segment"))
        w.selection.choose(self.block)
        w.selection.choose(self.pin)
        self.assertEqual(p.current(),(self.block,self.pin))
        self.assertEqual(set(w.selected_ids()),{self.block,self.pin})
        self.assertTrue(w.view.group_marks)
        w.selection.choose(self.block,True)
        self.assertEqual(p.current(),(self.pin,))
        p.invert()
        self.assertEqual(p.current(),(self.block,))
        w.gestures.add.setChecked(False)
        w.selection.choose(self.pin)
        self.assertEqual(p.current(),(self.pin,))
        w.selection.clear.click()
        self.assertEqual(p.current(),())
        w.view.setFocus()
        QTest.keyClick(w.view, Qt.Key_A, Qt.ControlModifier)
        self.assertEqual(set(p.current()),{self.block,self.pin})
        w.command("block")
        self.assertFalse(w.view.group_marks)
        w.cancel()
        w.select("")
        p.restore()
        self.assertEqual(set(p.current()),{self.block,self.pin})
        self.d.create("sphere","New sphere",diameter=4)
        w.sync()
        w.select("")
        p.restore()
        self.assertEqual(p.current(),())


class OccurrenceScope(Panel):
    def test_shared_geometry_retains_paths_while_scope_changes(self):
        d=Document()
        self.addCleanup(d.close)
        first=d.commit(add_component(d,"Left"))
        definition=d.model.owners[first]
        d.make_work_part(first)
        part=d.create("block","Base",length=6,width=5,height=4)
        child=d.commit(add_component(d,"Mounted",frame=Frame((0,0,8))))
        d.make_work_part(first+"/"+child)
        pin=d.create("cylinder","Pin",height=7,diameter=3)
        d.make_work_part("")
        second=d.commit(add_component(d,"Right",definition,
                                      frame=Frame((45,0,0)).offset((0,0,0),(0,0,pi/3))))
        d.make_work_part(first)
        self.show(d)
        w=self.w
        w.view.fit()
        self.app.processEvents()
        w.set_filter("solid")
        all_keys={part,first+"/"+child+"@"+pin,second+"@"+part,second+"/"+child+"@"+pin}
        self.assertEqual(set(w.gestures.picks.visible()),all_keys)
        w.selection.scope.setCurrentIndex(1)
        self.assertEqual(w.gestures.picks.visible(),(part,))
        w.selection.scope.setCurrentIndex(2)
        self.assertEqual(set(w.gestures.picks.visible()),{part,first+"/"+child+"@"+pin})
        w.set_filter("component")
        w.selection.scope.setCurrentIndex(0)
        w.gestures.picks.select_all()
        self.assertEqual(set(w.gestures.picks.current()),
                         {first,first+"/"+child,second,second+"/"+child})
        self.assertEqual(set(w.scene_ids),all_keys)
        self.assertEqual(d.work,first)
