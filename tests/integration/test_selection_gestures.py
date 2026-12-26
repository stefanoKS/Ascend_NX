"""Mouse, keyboard, preview, multi-object selection and 3D bounds inside the CAD window."""
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLineEdit

from core.model import Document
from tests.mate_options.test_values import Panel
from ui.selection.area_pick import outline, pick_area
from ui.view import VIEWS


class SelectionGestures(Panel):
    def setUp(self):
        d=Document()
        self.addCleanup(d.close)
        self.a=d.create("block","Housing",length=30,width=20,height=10)
        self.b=d.create("block","Stop",length=10,width=10,height=20,x=50,y=5)
        self.show(d)
        self.w.resize(1450,867)
        self.v=self.w.view
        self.g=self.w.gestures
        self.picks=self.g.picks
        self.w.set_filter("solid")
        self.v.orient(VIEWS["Top"])
        self.flush()
        self.v.fit()
        self.flush()

    def flush(self):
        for _ in range(3):
            self.app.processEvents()

    def pixel(self,x,y):
        return self.v.project((x,y,0)).toPoint()

    def draw(self,points,check=None,remove=False):
        v=self.v
        mods=Qt.ShiftModifier if remove else Qt.NoModifier
        QTest.mousePress(v,Qt.LeftButton,mods,points[0])
        for pt in points[1:]:
            QTest.mouseMove(v,pt)
        if check:
            QTest.qWait(200)
            self.flush()
            check()
        QTest.mouseRelease(v,Qt.LeftButton,mods,points[-1])
        self.flush()

    def test_five_relations_are_distinct_for_partial_contained_and_excluded(self):
        def hits(lo,hi,rule):
            path=outline("select_rect",[QPointF(self.pixel(*lo)),QPointF(self.pixel(*hi))])
            return set(pick_area(self.w,path,rule))
        # A is entirely enclosed and B only partly enclosed.
        for rule,expect in (("Inside",{self.a}),("Crossing",{self.b}),("Outside",set()),
                            ("Inside/Crossing",{self.a,self.b}),("Outside/Crossing",{self.b})):
            self.assertEqual(hits((-1,-1),(55,21),rule),expect,rule)
        # A boundary wholly inside the projected face still crosses the filled object.
        self.assertEqual(hits((3,3),(8,10),"Crossing"),{self.a})
        self.assertEqual(hits((3,3),(8,10),"Outside"),{self.b})
        self.w.set_filter("edge")
        self.assertFalse(hits((3,3),(8,10),"Inside/Crossing"))
        self.assertEqual(len(hits((-1,-1),(31,21),"Inside")),12)

    def test_pause_preview_shift_remove_add_circle_and_escape(self):
        w,g=self.w,self.g
        before=self.d.depth,self.d.state()
        self.picks.apply([self.b])
        g.modes["select_rect"].trigger()
        g.rules["Inside"].trigger()
        points=[self.pixel(-1,21),self.pixel(31,-1)]
        def check():
            self.assertEqual(g.count,1)
            self.assertEqual(self.v.group_preview,((self.a,"candidate",(),()),))
            self.assertEqual(self.picks.current(),(self.b,))
        self.draw(points,check)
        self.assertFalse(self.v.group_preview)
        self.assertEqual(self.picks.current(),(self.b,self.a))
        self.draw(points,remove=True)
        self.assertEqual(self.picks.current(),(self.b,))
        g.modes["select_circle"].trigger()
        self.draw([self.pixel(15,10),self.pixel(35,10)])
        self.assertEqual(self.picks.current(),(self.b,self.a))
        QTest.keyClick(self.v,Qt.Key_Escape)
        self.assertEqual(g.mode,"select_pointer")
        self.assertEqual(self.picks.current(),(self.b,self.a))
        self.assertEqual((self.d.depth,self.d.state()),before)

    def test_lasso_and_click_polygon_and_abort_midway(self):
        w,g,v=self.w,self.g,self.v
        points=[self.pixel(*pt) for pt in [(-2,-1),(-3,21),(32,21),(32,-1)]]
        w.search("Lasso Multi-Select Gesture")
        self.assertEqual(g.mode,"select_lasso")
        self.draw(points+[points[0]])
        self.assertEqual(self.picks.current(),(self.a,))
        w.selection.clear.click()
        w.search("Select by Polygon")
        for pt in points[:2]:
            QTest.mouseClick(v,Qt.LeftButton,Qt.NoModifier,pt)
        QTest.keyClick(v,Qt.Key_Return)
        self.assertFalse(self.picks.current())
        QTest.keyClick(v,Qt.Key_Escape)
        self.assertFalse(g.isVisible() or v.group_preview)
        g.activate("select_polygon")
        for pt in points:
            QTest.mouseClick(v,Qt.LeftButton,Qt.NoModifier,pt)
        QTest.keyClick(v,Qt.Key_Return)
        self.assertEqual(self.picks.current(),(self.a,))
        w.set_filter("feature")
        g.activate("select_rect")
        self.assertEqual(g.mode,"select_pointer")
        self.assertIn("individually",w.prompt.text())

    def test_name_search_previews_and_dismisses_without_a_selection(self):
        w=self.w
        w.search("Name Selection")
        self.flush()
        entry=w.popup.findChild(QLineEdit)
        entry.setText("Hous*")
        self.assertEqual(w.view.group_preview,((self.a,"candidate",(),()),))
        w.popup.close()
        self.assertFalse(self.picks.current() or self.v.group_preview)
        w.search("Name Selection")
        self.flush()
        entry=w.popup.findChild(QLineEdit)
        entry.setText("stop")
        entry.returnPressed.emit()
        self.assertEqual(self.picks.current(),(self.b,))
        self.assertFalse(self.v.group_preview)

    def test_multiple_faces_preselect_pass_to_extract_then_undo(self):
        w,g=self.w,self.g
        w.set_filter("face")
        g.activate("select_rect")
        self.draw([self.pixel(-1,-1),self.pixel(31,21)])
        self.assertEqual(set(self.picks.current()),{f"{self.a}:Face{i}" for i in range(1,7)})
        w.command("extract_geometry")
        p=w.editor
        self.assertEqual(len(p.value("face")),6)
        self.assertTrue(p.change,p.feedback.text())
        old=self.d.depth
        shape=p.change.model.parts[self.d.target].shapes[p.change.uid]
        self.assertAlmostEqual(shape.Area,2200)
        self.click(p.ok)
        self.assertEqual(self.d.depth,old+1)
        w.command("undo")
        self.assertEqual(self.d.depth,old)
        self.assertEqual(set(self.d.active.outputs),{self.a,self.b})

    def test_active_face_and_edge_inputs_reject_other_body_atomically(self):
        w,g=self.w,self.g
        w.select(self.a+":Face1")
        w.command("extract_geometry")
        p=w.editor
        self.assertEqual(p.value("extract"),"Faces")
        original=p.value("face")
        g.activate("select_rect")
        self.draw([self.pixel(-1,-1),self.pixel(61,21)])
        self.assertEqual(p.value("face"),original)
        self.assertIn("one target",w.prompt.text())
        self.draw([self.pixel(-1,-1),self.pixel(31,21)])
        self.assertEqual(len(p.value("face")),6)
        self.draw([self.pixel(-1,-1),self.pixel(31,21)],remove=True)
        self.assertFalse(p.value("face"))
        self.assertFalse(p.ok.isEnabled())
        w.cancel()
        p=self.panel("chamfer",self.a)
        self.assertFalse(p.ok.isEnabled())
        g.activate("select_rect")
        self.draw([self.pixel(-1,-1),self.pixel(31,21)])
        self.assertEqual(len(p.value("edges")),12)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        w.selection.clear.click()
        self.assertFalse(p.value("edges"))
        self.assertFalse(p.ok.isEnabled())
        self.assertIs(p,w.editor)

    def test_box_handles_limit_rules_inverse_invalid_and_cancel(self):
        w,v,g=self.w,self.v,self.g
        before = self.d.depth,self.d.state()
        v.orient(VIEWS["Trimetric"])
        v.fit()
        w.command("select_box")
        self.flush()
        box=g.box
        self.assertEqual(len(box.grips),6)
        self.assertEqual(set(box.hits),{self.a,self.b})
        box.fields[1,0].setValue(13)
        self.assertEqual(box.hits,(self.a,))
        box.rule.setCurrentIndex(1)
        self.assertFalse(box.hits)
        box.rule.setCurrentIndex(0)
        box.invert.click()
        self.assertEqual(box.hits,(self.b,))
        box.invert.click()
        self.flush()
        pt,axis=box.grips[1,0]
        self.draw([pt.toPoint(),(pt+axis*9).toPoint()])
        self.assertAlmostEqual(box.fields[1,0].value(),22,delta=.25)
        self.assertEqual(box.hits,(self.a,))
        box.fields[0,0].setValue(26)
        self.assertFalse(box.hits or box.ok.isEnabled() or v.group_preview)
        QTest.keyClick(v,Qt.Key_Escape)
        self.assertIsNone(g.box)
        self.assertFalse(self.picks.current() or v.group_preview)
        w.search("3D Box Selection")
        box=g.box
        box.fields[1,0].setValue(40)
        box.ok.click()
        self.assertEqual(self.picks.current(),(self.a,))
        self.assertFalse(v.group_preview)
        self.assertEqual((self.d.depth,self.d.state()),before)

    def test_box_origin_uses_a_pick_and_only_current_geometry(self):
        w,v,g=self.w,self.v,self.g
        w.search("3D Box Selection")
        box=g.box
        box.pick.click()
        QTest.mouseClick(v,Qt.LeftButton,Qt.NoModifier,self.pixel(52,8))
        self.assertEqual(box.hits,(self.b,))
        self.assertFalse(box.pick.isChecked())
        self.assertAlmostEqual(box.fields[0,0].value(),50,places=4)
        self.d.create("block","Added",length=4,width=3,height=2)
        box.accept()
        self.assertIs(g.box,box)
        self.assertIn("reopen",box.note.text().lower())
        self.assertFalse(box.ok.isEnabled() or self.picks.current())
        g.stop()
