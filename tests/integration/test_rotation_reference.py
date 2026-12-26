"""NX 2406 view shortcuts. Real press/move/release events drive the viewport."""
from math import dist
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.frames import ABS
from tests.command_windows.test_host import WindowCase


class Rotation(WindowCase):
    def setUp(self):
        super().setUp()
        self.uid=self.d.create("block","Brass plate",length=40,width=20,height=8)
        self.w.sync()
        self.w.select("")
        self.v=self.w.view
        self.nav=self.w.navigation
        self.v.orient(ABS)
        self.v.fit()
        self.pump()
        self.body=self.v.project((30,8,8)).toPoint()
        self.blank=QPoint(self.v.width()-29,41)
        self.snapshot=self.d.state(),self.d.depth
        self.nav.data["radial"]=True
        self.nav.data["delay"]=600

    def popup(self,pos,ctrl=False):
        QTest.mouseClick(self.v,Qt.RightButton,Qt.ControlModifier if ctrl else Qt.NoModifier,pos)
        self.pump()
        self.assertTrue(self.w.popup.isVisible())
        return {a.text():a for a in self.w.popup.actions()}

    def invoke(self,action):
        self.w.popup.close()
        action.trigger()
        self.pump()

    def test_hover_target_controls_background_menu_and_early_flick(self):
        v,w=self.v,self.w
        QTest.mouseClick(v,Qt.LeftButton,pos=self.body)
        self.assertEqual(v.selected,self.uid)
        menu=self.popup(self.blank)
        self.assertIn("Set Rotation Reference",menu)
        self.assertNotIn("Edit",menu)
        self.assertIn("Fit View to Selection",menu)
        w.popup.close()
        self.assertEqual(v.selected,self.uid)
        menu=self.popup(self.body)
        self.assertIn("Edit",menu)
        w.popup.close()
        self.assertNotIn("Edit",self.popup(self.body,True))
        w.popup.close()
        w.select("")
        QTest.mousePress(v,Qt.RightButton,pos=self.body)
        QTest.mouseRelease(v,Qt.RightButton,pos=self.body-QPoint(0,75))
        self.pump()
        self.assertEqual(w.editor.uid,self.uid)
        self.assertIsNone(QApplication.activePopupWidget())
        self.assertIsNone(self.nav.pending_context)
        self.assertFalse(self.nav.wheel.isVisible())
        w.cancel()
        self.assertEqual(self.snapshot,(self.d.state(),self.d.depth))

    def orbit(self,center,axis=None):
        v=self.v
        start=v.rect().center()
        for delta in (QPoint(26,8),QPoint(-18,31)):
            old=v.camera
            pixels=v.project(center)
            if axis:
                q=v.project(axis)
            QTest.mousePress(v,Qt.MiddleButton,pos=start)
            QTest.mouseMove(v,start+delta,12)
            QTest.mouseRelease(v,Qt.MiddleButton,pos=start+delta)
            self.pump()
            self.assertNotEqual(v.camera,old)
            self.assertLess((pixels-v.project(center)).manhattanLength(),.00001)
            if axis:
                self.assertLess((q-v.project(axis)).manhattanLength(),.00001)

    def test_point_on_plate_or_background_and_explicit_clear(self):
        menu=self.popup(self.blank)
        self.assertNotIn("Clear Rotation Reference",menu)
        self.invoke(menu["Set Rotation Reference"])
        self.assertEqual(self.nav.tool,"pivot_point")
        QTest.mouseClick(self.v,Qt.LeftButton,pos=self.body)
        point,axis=self.nav.rotation.current()
        self.assertIsNone(axis)
        self.assertAlmostEqual(point[2],8,places=5)
        self.assertEqual(self.nav.tool,"")
        self.orbit(point)
        self.invoke(self.popup(self.blank,True)["Clear Rotation Reference"])
        self.assertIsNone(self.nav.rotation.current())
        self.w.search("Set Rotation Reference")
        QTest.mouseClick(self.v,Qt.LeftButton,pos=self.blank)
        point,axis=self.nav.rotation.current()
        self.assertLess((self.v.project(point)-QPointF(self.blank)).manhattanLength(),.0001)
        self.assertIsNone(axis)
        self.assertEqual(self.snapshot,(self.d.state(),self.d.depth))

    def test_edge_axis_has_stable_projection_and_cancel_keeps_reference(self):
        v,w=self.v,self.w
        v.orient(ABS)
        self.pump()
        w.view_toolbar.rotation_options()
        menu=w.view_toolbar.rotate_menu
        next(a for a in menu.actions() if a.text()=="Set Rotation Axis").trigger()
        QTest.mouseClick(v,Qt.LeftButton,pos=self.blank)
        self.assertIsNone(self.nav.rotation.current())
        self.assertEqual(self.nav.tool,"pivot_axis")
        edge=v.project((24,20,8)).toPoint()
        QTest.mouseClick(v,Qt.LeftButton,pos=edge)
        point,axis=self.nav.rotation.current()
        self.assertAlmostEqual(abs(axis[0]),1)
        self.assertLess(dist(point,(24,20,8)),.4)
        self.orbit(point,(12,20,8))
        w.command("set_rotation_reference")
        QTest.keyClick(v,Qt.Key_Escape)
        self.assertEqual(self.nav.rotation.current(),(point,axis))
        w.command("clear_rotation_reference")
        self.assertIsNone(self.nav.rotation.current())
        self.assertEqual(self.snapshot,(self.d.state(),self.d.depth))

    def test_show_all_preserves_hidden_layer_mask(self):
        self.v.hidden_layers={9,12}
        self.v.hidden.add(self.uid)
        self.v.isolation=self.uid
        self.w.search("Show All")
        self.assertFalse(self.v.hidden)
        self.assertIsNone(self.v.isolation)
        self.assertEqual(self.v.hidden_layers,{9,12})
        self.assertEqual(self.snapshot,(self.d.state(),self.d.depth))
