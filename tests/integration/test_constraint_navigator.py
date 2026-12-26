"""Constraint Navigator follows the assembly scope without changing model state."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.actions import add_component, constrain
from assembly.components import loading
from assembly.motion import drive
from core.model import Document
from ui.shell.constraint_navigator import GROUPS, TITLES
from ui.shell.navigator_options import NAVIGATOR_JA
from ui.window import Window


class ConstraintGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        prefs = patch("ui.shell.navigator_options.profile_path",return_value=self.root/"quick.json")
        prefs.start()
        self.addCleanup(prefs.stop)
        self.w = None
        self.d = Document()
        self.addCleanup(self.close)

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def open(self):
        self.w = w = Window(self.d)
        w.resize(1420,900)
        w.show()
        w.activateWindow()
        self.pump()
        w.resources.show_page("constraints")
        self.pump()
        self.nav = w.resources.constraints
        self.tree = self.nav.tree
        return self.nav

    def close(self):
        if self.w is None:
            self.d.close()
            return
        if self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()
        self.w = None

    def test_queued_language_refresh_after_close_ignores_the_released_document(self):
        nav = self.open()
        self.w.appearance.apply("ja","dark")
        self.w.close()
        self.assertIsNone(self.d.host)
        nav.reload()
        self.pump()
        self.w.deleteLater()
        self.w = None

    def header(self, caption):
        QTest.mouseClick(self.tree.header().viewport(),Qt.RightButton,pos=QPoint(24,8))
        self.pump()
        menu = self.w.popup
        actions = {item.text():item for item in menu.actions()}
        self.assertIn(caption,actions)
        target = actions[caption]
        self.assertTrue(target.isEnabled())
        QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(target).center())
        self.pump()

    def cell(self, item, column=0, double=False):
        tree = self.tree
        tree.scrollToItem(item)
        self.pump()
        x = tree.header().sectionViewportPosition(column)+tree.columnWidth(column)//2
        pos = QPoint(x,tree.visualItemRect(item).center().y())
        self.assertIs(tree.itemAt(pos),item)
        QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=pos)
        if double:
            QTest.mouseDClick(tree.viewport(),Qt.LeftButton,pos=pos)
        self.pump()

    def component(self, name, fixed=False):
        return self.d.commit(add_component(self.d,name,fixed=fixed))

    def mate(self, kind, moving, reference="", **options):
        return self.d.commit(constrain(self.d,kind,moving,reference,**options))

    def top(self):
        return [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]

    def setup_rig(self):
        self.base = self.component("Plate",True)
        self.pin = self.component("Pin")
        self.guide = self.component("Guide")
        self.free = self.component("Spare")
        self.seat = self.mate("Bond",self.pin,self.base,name="Pin seat")
        self.slide = self.mate("Cylindrical",self.guide,self.base,name="Clocked guide",
                                distance=2,angle=30,distance_minimum=1,distance_maximum=8,
                                angle_minimum=-45,angle_maximum=60)
        return self.open()

    def test_right_click_modes_component_branch_edit_suppress_and_undo(self):
        nav = self.setup_rig()
        w,d = self.w,self.d
        initial = d.state(),d.depth
        self.assertEqual(nav.mode,GROUPS[0])
        self.assertEqual(self.top(),[nav.rows[self.seat],nav.rows[self.slide]])
        self.assertFalse(nav.rows[self.seat].isExpanded())
        self.assertFalse(nav.rows[self.seat].icon(0).isNull())
        self.assertEqual(nav.rows[self.seat].childCount(),2)
        self.header("Group by Components")
        self.assertEqual(len(self.top()),4)
        self.assertEqual(len(nav.rows),2)
        self.assertEqual(nav.members[self.free].childCount(),0)
        self.assertEqual(nav.members[self.base].text(1),"Fixed")
        self.assertEqual(nav.members[self.pin].text(1),"Fully Constrained")
        self.assertEqual(nav.members[self.free].text(1),"Unconstrained")
        self.assertEqual(nav.members[self.base].text(TITLES.index("Layer")),"1")
        self.cell(nav.members[self.pin])
        self.assertEqual(w.view.selected,self.pin)
        seat = nav.nodes["mate",self.pin,self.seat]
        twin = nav.nodes["mate",self.base,self.seat]
        self.assertEqual(seat.text(6),"Toward Fixed Geometry")
        self.assertEqual(twin.text(6),"Away from Fixed Geometry")
        nav.members[self.pin].setExpanded(True)
        self.cell(seat)
        self.assertEqual(w.view.selected,self.seat)
        self.assertIs(self.tree.currentItem(),seat)
        self.cell(seat,double=True)
        self.assertEqual(w.editor.uid,self.seat)
        w.cancel()
        self.assertEqual(initial,(d.state(),d.depth))
        self.cell(nav.nodes["mate",self.pin,self.seat],2)
        self.assertTrue(w.records[self.seat]["suppressed"])
        for endpoint in (self.pin,self.base):
            item = nav.nodes["mate",endpoint,self.seat]
            self.assertEqual(item.checkState(2),Qt.Checked)
            self.assertEqual(item.text(6),"Suppressed")
        self.assertNotIn(self.seat,nav.markers)
        self.header("Group by Component Status")
        self.assertIn("Constraints Suppressed",nav.members[self.pin].parent().text(0))
        self.header("Group by Constraint Status")
        self.assertEqual(len(self.top()),4)
        self.assertIn("Info (1)",nav.rows[self.seat].parent().text(0))
        self.assertIn("OK (1)",nav.rows[self.slide].parent().text(0))
        w.command("undo")
        self.assertEqual(d.state(),initial[0])
        self.assertIn("OK (2)",nav.rows[self.seat].parent().text(0))

    def test_cylindrical_columns_filters_profile_and_native_reopen(self):
        nav = self.setup_rig()
        before = self.d.state(),self.d.depth,self.w.view.camera
        values = {"Value":"2 mm","Second Value":"30 deg","Lower Limit":"1 mm","Upper Limit":"8 mm",
                  "Second Lower Limit":"-45 deg","Second Upper Limit":"60 deg",
                  "Loaded":"Yes","User Defined Name":"Clocked guide"}
        for column,expected in values.items():
            self.assertEqual(nav.rows[self.slide].text(TITLES.index(column)),expected,column)
        self.assertFalse(nav.rows[self.seat].text(TITLES.index("Value")))
        self.header("Second Upper Limit")
        self.header("Value")
        self.header("Group by Component Level")
        self.assertEqual(self.top()[0].childCount(),4)
        self.assertIn("Immediate Children",self.top()[0].text(0))
        self.assertFalse(self.tree.isColumnHidden(TITLES.index("Value")))
        self.header("Group by Inherited")
        self.assertEqual(self.top()[0].childCount(),2)
        self.assertIn("Work Part",self.top()[0].text(0))
        nav.types.setCurrentIndex(nav.types.findData("Cylindrical"))
        self.assertEqual(set(nav.rows),{self.slide})
        QTest.keyClicks(nav.query,"PLATE gu")
        self.assertEqual(set(nav.rows),{self.slide})
        QTest.keyClicks(nav.query,"vette")
        self.assertFalse(nav.rows)
        self.assertFalse(nav.markers)
        self.assertTrue(nav.all.isEnabled())
        nav.all.click()
        self.assertFalse(nav.query.text())
        self.assertEqual(len(nav.rows),2)
        self.assertEqual(before,(self.d.state(),self.d.depth,self.w.view.camera))
        path = self.root/"scoped.FCStd"
        self.d.save(path)
        self.close()
        self.d = Document.open(path)
        nav = self.open()
        self.assertEqual(nav.mode,"Group by Inherited")
        self.assertEqual(self.d.state(),before[0])
        self.assertFalse(nav.query.text())
        self.assertFalse(self.tree.isColumnHidden(TITLES.index("Second Upper Limit")))
        self.assertEqual(nav.rows[self.slide].text(TITLES.index("Second Value")),"30 deg")
        self.header("Reset Columns")
        self.assertTrue(self.tree.isColumnHidden(TITLES.index("Second Upper Limit")))
        self.header("Group by Constraints")
        self.assertEqual(self.top(),[nav.rows[self.seat],nav.rows[self.slide]])

    def test_driven_followers_and_unloaded_components_are_not_invented(self):
        source = self.component("Drive")
        target = self.component("Follower")
        motor = self.mate("Hinge",source)
        gear = self.mate("Hinge",target)
        self.d.commit(drive(self.d,motor,value=30,minimum=-30,maximum=90))
        self.d.commit(drive(self.d,gear,"Gear",source=motor,ratio=0.5))
        nav = self.open()
        before = self.d.state(),self.d.depth
        self.assertEqual(nav.rows[motor].text(TITLES.index("Driven")),"")
        self.assertEqual(nav.rows[motor].text(TITLES.index("User Defined Name")),"")
        self.assertEqual(nav.rows[motor].text(TITLES.index("Value")),"30 deg")
        self.assertEqual(nav.rows[motor].text(TITLES.index("Upper Limit")),"90 deg")
        self.assertEqual(nav.rows[gear].text(TITLES.index("Value")),"-15 deg")
        self.assertEqual(nav.rows[gear].text(TITLES.index("Driven")),"Angle")
        nav.filter.setCurrentIndex(nav.filter.findData("Driven"))
        self.assertEqual(set(nav.rows),{gear})
        nav.all.click()
        loading.install(self.d.model,{target})
        self.w.sync()
        self.header("Group by Component Status")
        self.assertEqual(nav.members[target].text(1),"Unloaded Geometry")
        self.assertEqual(nav.rows[gear].text(TITLES.index("Loaded")),"No")
        self.assertEqual(nav.rows[gear].text(TITLES.index("Alerts")),"Unloaded Geometry")
        self.assertEqual(self.d.model.unloaded,{target})
        self.assertEqual(before,(self.d.state(),self.d.depth))

    def test_numeric_header_order_is_reversible_and_does_not_edit_part(self):
        mids = []
        for value in (10,2,12):
            cid = self.component("Hub "+str(value))
            mids.append(self.mate("Cylindrical",cid,distance=value))
        nav = self.open()
        before = self.d.state(), self.d.depth
        self.header("Value")
        self.header("Status")
        self.header("Suppress")
        column = TITLES.index("Value")
        header = self.tree.header()
        for order in ((1,0,2),(2,0,1),(0,1,2)):
            x = header.sectionViewportPosition(column)+self.tree.columnWidth(column)//2
            QTest.mouseClick(header.viewport(),Qt.LeftButton,pos=QPoint(x,8))
            self.pump()
            self.assertEqual(self.top(),[nav.rows[mids[i]] for i in order])
        self.assertFalse(header.isSortIndicatorShown())
        self.assertEqual(before,(self.d.state(), self.d.depth))

    def test_nested_component_scope_is_not_mislabeled_as_inherited(self):
        parent = self.component("Stage")
        self.d.make_work_part(parent)
        frame = self.component("Frame",True)
        body = self.component("Shoe")
        mid = self.mate("Distance",body,frame,local="ABS.XY",remote="ABS.XY",distance="1 in")
        self.d.make_work_part("")
        path = parent+"/"+body
        nav = self.open()
        before = self.d.state(),self.d.depth
        nav.show_component(path)
        self.header("Group by Inherited")
        self.assertEqual(self.top()[0].text(0),"Owning Assembly (1)")
        self.assertEqual(nav.rows[mid].text(TITLES.index("Value")),"25.4 mm")
        self.header("Group by Components")
        self.assertEqual(self.top(),[nav.members[path]])
        self.assertEqual(nav.rows[mid].parent(),nav.members[path])
        nav.members[path].setExpanded(True)
        self.cell(nav.rows[mid],2)
        self.cell(nav.rows[mid],double=True)
        self.assertIsNone(self.w.editor)
        self.assertFalse(nav.local)
        self.assertEqual(self.d.work,"")
        QTest.mouseClick(nav.make_work,Qt.LeftButton)
        self.pump()
        self.assertTrue(nav.local)
        self.assertEqual(self.d.work,parent)
        self.assertEqual(set(nav.rows),{mid})
        self.assertEqual(nav.rows[mid].checkState(2),Qt.Unchecked)
        self.assertEqual(before,(self.d.state(),self.d.depth))

    def test_japanese_labels_keep_mode_ids_and_user_names(self):
        cid = self.component("Angle")
        mid = self.mate("Angle",cid,local="ABS.X",remote="ABS.X",about="ABS.Z",angle=45,name="Distance")
        nav = self.open()
        before = self.d.state(),self.d.depth
        self.w.appearance.apply("ja","dark")
        self.pump()
        self.header(NAVIGATOR_JA["Group by Components"])
        self.assertEqual(nav.mode,"Group by Components")
        self.assertEqual(nav.members[cid].text(0),"Angle")
        self.assertEqual(nav.rows[mid].text(0),"Distance")
        self.assertEqual(nav.rows[mid].text(1),NAVIGATOR_JA["Solved"])
        self.assertEqual(nav.rows[mid].text(TITLES.index("Value")),"45 deg")
        self.assertEqual(nav.rows[mid].text(TITLES.index("User Defined Name")),"Distance")
        self.w.appearance.apply("en","light")
        self.pump()
        self.assertEqual(nav.rows[mid].text(1),"Solved")
        self.assertEqual(before,(self.d.state(),self.d.depth))
